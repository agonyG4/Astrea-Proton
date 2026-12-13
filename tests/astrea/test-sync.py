"""Native concurrency fixture using patched locks and queue transitions."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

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
    print("DXVK_SYNC_AUDIT_TREE="+tree,flush=True)
    def read(p):return git("show",tree+":"+p)
    def strip(s):return "\n".join(x for x in s.splitlines() if not x.startswith(("#include","#pragma once")))+"\n"
    def part(s,a,b):
        start=s.index(a)
        return s[start:s.index(b,start)]
    preamble=r'''
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <thread>
#include <mutex>
#include <vector>
#include <queue>
#include <condition_variable>
#include <utility>
#include <array>
#include <immintrin.h>
#define DXVK_ARCH_X86 1
#define likely(x) (x)
#define unlikely(x) (x)
namespace dxvk {
using mutex=std::mutex;
constexpr size_t CACHE_LINE_SIZE=64;
namespace this_thread {
void yield(){std::this_thread::yield();}
uint32_t get_id(){static std::atomic<uint32_t> next{1};thread_local uint32_t id=next++;return id;}
}
}
'''
    lock_sources="".join(strip(read("src/util/sync/"+p)) for p in
        ("sync_spinlock.h","sync_ticketlock.h","sync_recursive.h","sync_recursive.cpp","sync_scoped.h","sync_scoped.cpp"))
    queue=read("src/dxvk/dxvk_queue.cpp")
    submit=part(queue,"  void DxvkSubmissionQueue::submit(","  void DxvkSubmissionQueue::synchronizeSubmission(")
    sync=part(queue,"  void DxvkSubmissionQueue::synchronize()","  void DxvkSubmissionQueue::lockDeviceQueue()")
    forward=part(queue,"          const bool wake = m_finishQueue.empty();","        } else {\n          Logger::err")
    retire=part(queue,"        m_submitQueue.pop();","      }\n\n      // Good time")
    finish=part(queue,"      m_finishQueue.pop();","      lock.unlock();\n\n      // Free")
    fixture=preamble+lock_sources+r'''
template<class Lock> void exercise(Lock& lock) {
    unsigned count=0;
    std::atomic<int> inside{0};
    std::vector<std::thread> workers;
    for(unsigned t=0;t<12;t++)workers.emplace_back([&,t]{
        for(unsigned i=0;i<12000;i++){
            if ((i+t)%3 || !lock.try_lock())lock.lock();
            assert(inside.fetch_add(1)==0);
            ++count;
            assert(inside.fetch_sub(1)==1);
            lock.unlock();
        }
    });
    for(auto& t:workers)t.join();
    assert(count==144000);
}
struct DxvkSubmitInfo {unsigned id=0;};
struct DxvkPresentInfo {unsigned id=0;};
struct DxvkSubmitEntry {uint64_t timeline=0;DxvkSubmitInfo submit;DxvkPresentInfo present;};
struct Cond {
    std::condition_variable cv;
    unsigned notifications=0;
    template<class L,class P>void wait(L& lock,P pred){cv.wait(lock,pred);}
    void notify_one(){++notifications;cv.notify_one();}
    void notify_all(){++notifications;cv.notify_all();}
};
class DxvkSubmissionQueue {
public:
    static constexpr size_t MaxNumQueuedCommandBuffers=8;
    std::mutex m_mutex;
    Cond m_finishCond,m_submitCond,m_appendCond,m_finishReadyCond;
    std::queue<DxvkSubmitEntry> m_submitQueue,m_finishQueue;
    bool stopped=false;
    unsigned processed=0,finished=0,failed=0;
    std::vector<unsigned> seen;
    explicit DxvkSubmissionQueue(unsigned n):seen(n,0){}
    void submit(DxvkSubmitInfo,uint64_t);
    void present(DxvkPresentInfo);
    void synchronize();
    void waitForIdle();
    void submit_worker(bool all_fail){
        for(;;){
            std::unique_lock lock(m_mutex);
            m_appendCond.wait(lock,[&]{return stopped||!m_submitQueue.empty();});
            if(stopped)return;
            auto entry=m_submitQueue.front();
            lock.unlock();
            if(entry.submit.id%17==0)std::this_thread::yield();
            lock.lock();
            bool doForward=!all_fail && entry.submit.id%11!=0;
            ++processed;
            if(doForward){
'''+forward+r'''
            }else{
                ++failed;
                ++seen.at(entry.submit.id);
            }
'''+retire+r'''
        }
    }
    void finish_worker(){
        for(;;){
            std::unique_lock lock(m_mutex);
            m_finishReadyCond.wait(lock,[&]{return stopped||!m_finishQueue.empty();});
            if(stopped)return;
            auto entry=m_finishQueue.front();
            lock.unlock();
            if(entry.submit.id%13==0)std::this_thread::yield();
            lock.lock();
            ++finished;
            ++seen.at(entry.submit.id);
'''+finish+r'''
        }
    }
    void stop(){
        std::lock_guard lock(m_mutex);
        stopped=true;
        m_appendCond.notify_all();
        m_submitCond.notify_all();
        m_finishReadyCond.notify_all();
    }
};
namespace dxvk {
using ::DxvkSubmissionQueue;
}
'''+submit+sync+r'''
void queue_test(bool all_fail) {
    constexpr unsigned n=40000;
    DxvkSubmissionQueue q(n);
    std::thread a([&]{q.submit_worker(all_fail);});
    std::thread b([&]{q.finish_worker();});
    std::vector<std::thread> producers;
    for(unsigned t=0;t<4;t++)producers.emplace_back([&,t]{
        for(unsigned i=t;i<n;i+=4)q.submit({i},i+1);
    });
    for(auto& p:producers)p.join();
    std::thread idle1([&]{q.waitForIdle();});
    std::thread idle2([&]{q.synchronize();});
    idle1.join();idle2.join();
    assert(q.processed==n && q.finished+q.failed==n);
    for(auto count:q.seen)assert(count==1);
    printf("PASS queue %s: %u processed, %u failed, %u worker notifications\n",
        all_fail?"failure-only":"mixed",n,q.failed,q.m_appendCond.notifications+q.m_finishReadyCond.notifications);
    q.stop();a.join();b.join();
}
int main(){
    dxvk::sync::Spinlock spin;exercise(spin);
    dxvk::sync::TicketLock ticket;exercise(ticket);
    dxvk::sync::RecursiveSpinlock recursive;exercise(recursive);
    recursive.lock();assert(recursive.try_lock());recursive.unlock();recursive.unlock();
    dxvk::sync::ScopedDeviceLock scoped(true);
    unsigned count=0;
    std::atomic<int> inside{0};
    std::vector<std::thread> threads;
    for(unsigned t=0;t<12;t++)threads.emplace_back([&]{
        for(unsigned i=0;i<12000;i++){
            auto a=scoped.acquire();
            auto moved=std::move(a);
            dxvk::sync::ScopedDeviceGuard assigned;
            assigned=std::move(moved);
            auto* self=&assigned;
            assigned=std::move(*self);
            auto nested=scoped.acquire();
            assert(inside.fetch_add(1)==0);
            ++count;
            assert(inside.fetch_sub(1)==1);
        }
    });
    for(auto& t:threads)t.join();
    assert(count==144000);
    puts("PASS 576000 critical sections, recursive ownership and guard moves");
    queue_test(false);queue_test(true);
}
'''
    (d/"test.cpp").write_text(fixture)
    subprocess.run([os.environ.get("CXX","g++"),"-std=c++17","-O2","-Wall","-Wextra","-Werror","-pthread",str(d/"test.cpp"),"-o",str(d/"test")],check=True)
    for _ in range(3):
        subprocess.run([str(d/"test")],check=True,timeout=60)
