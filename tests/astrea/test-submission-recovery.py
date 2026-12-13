"""Exercise actual DXVK driver-idle recovery with injected return codes."""
import os
from pathlib import Path
import subprocess
import tempfile
import shlex

root=Path(__file__).resolve().parents[2]
source=Path(os.environ.get("ASTREA_SOURCE_ROOT",root))
with tempfile.TemporaryDirectory() as directory:
    d=Path(directory)
    env=dict(os.environ,GIT_INDEX_FILE=str(d/"index"))
    def git(*args):
        return subprocess.check_output(["git","-C",str(source/"dxvk"),*args],env=env,text=True)
    git("read-tree","9e57fa0b2c5b495ba1c890017d659935e5f1df65")
    line=next(x for x in (root/"scripts/astrea-patches.sh").read_text().splitlines() if x.startswith("dxvk=("))
    for p in shlex.split(line[len("dxvk=("):-1]):
        git("apply","--cached","--whitespace=nowarn",str(root/p))
    tree=git("write-tree").strip()
    text=git("show",tree+":src/dxvk/dxvk_queue.cpp")
    a=text.index("  void DxvkSubmissionQueue::recordError(")
    b=text.index("  void DxvkSubmissionQueue::submitCmdLists()",a)
    actual=text[a:b]
    # Both workers must avoid the public method that waits for their own queue.
    assert "m_device->waitForIdle()" not in text
    assert text.count("recoverDeviceIdle();")==2
    fixture=r'''
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <mutex>
#include <thread>
#include <vector>
using VkResult=int;
constexpr VkResult VK_SUCCESS=0,VK_ERROR_OUT_OF_HOST_MEMORY=-1,
    VK_ERROR_OUT_OF_DEVICE_MEMORY=-2,VK_ERROR_DEVICE_LOST=-4;
struct Logger { static void err(int){} };
namespace str { int format(const char*,int value){return value;} }
struct Driver {
    std::vector<VkResult> results;
    unsigned calls=0;
    bool locked=false;
    int device(){return 1;}
    VkResult vkDeviceWaitIdle(int d){
        assert(d==1 && locked);
        assert(calls<results.size());
        return results[calls++];
    }
};
struct Device {
    Driver driver;
    Driver* vkd(){return &driver;}
};
struct DxvkSubmissionQueue {
    Device* m_device;
    std::atomic<VkResult> m_lastError{VK_SUCCESS};
    std::mutex m_mutex,m_mutexQueue;
    unsigned locks=0,unlocks=0;
    explicit DxvkSubmissionQueue(Device* d):m_device(d){}
    void lockDeviceQueue(){
        m_mutexQueue.lock();assert(!m_device->driver.locked);
        m_device->driver.locked=true;++locks;
    }
    void unlockDeviceQueue(){
        assert(m_device->driver.locked);
        m_device->driver.locked=false;++unlocks;m_mutexQueue.unlock();
    }
    void recordError(VkResult status);
    VkResult recoverDeviceIdle();
};
'''+actual+r'''
int main(){
    for(auto responses : std::vector<std::vector<VkResult>>{
        {VK_SUCCESS}, {VK_ERROR_DEVICE_LOST},
        {VK_ERROR_OUT_OF_HOST_MEMORY,VK_SUCCESS},
        {VK_ERROR_OUT_OF_DEVICE_MEMORY,VK_ERROR_OUT_OF_HOST_MEMORY,VK_ERROR_DEVICE_LOST}}){
        Device d;d.driver.results=responses;
        DxvkSubmissionQueue q(&d);
        q.recordError(VK_ERROR_OUT_OF_DEVICE_MEMORY);
        // A different thread can own the internal queue lock. The worker
        // recovery must complete without attempting to acquire that lock.
        std::unique_lock internal(q.m_mutex);
        std::thread t([&]{assert(q.recoverDeviceIdle()==responses.back());});
        t.join();
        assert(q.locks==1 && q.unlocks==1 && d.driver.calls==responses.size());
        assert(q.m_lastError==(responses.back()==VK_ERROR_DEVICE_LOST
            ?VK_ERROR_DEVICE_LOST:VK_ERROR_OUT_OF_DEVICE_MEMORY));
        q.recordError(VK_ERROR_DEVICE_LOST);
        std::vector<std::thread> contenders;
        for(unsigned i=0;i<12;i++)contenders.emplace_back([&]{
            for(unsigned j=0;j<20000;j++)q.recordError(VK_ERROR_OUT_OF_HOST_MEMORY);
        });
        for(auto& thread:contenders)thread.join();
        assert(q.m_lastError==VK_ERROR_DEVICE_LOST);
    }
    puts("PASS four driver recovery paths and sticky device loss");
}
'''
    (d/"test.cpp").write_text(fixture)
    subprocess.run([os.environ.get("CXX","g++"),"-std=c++17","-O2","-Wall","-Wextra","-Werror","-pthread",str(d/"test.cpp"),"-o",str(d/"test")],check=True)
    subprocess.run([str(d/"test")],check=True,timeout=20)
