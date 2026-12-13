"""Exercise extracted Reflex error paths and frame timing bounds."""
import os, subprocess, tempfile, shlex
from pathlib import Path
root=Path(__file__).resolve().parents[2]
source=Path(os.environ.get("ASTREA_SOURCE_ROOT",root))
lines=(root/"scripts/astrea-patches.sh").read_text().splitlines()
with tempfile.TemporaryDirectory() as directory:
    d=Path(directory)
    def compose(repo,base,keys):
        env=dict(os.environ,GIT_INDEX_FILE=str(d/(repo+"-index")))
        def git(*args):return subprocess.check_output(["git","-C",str(source/repo),*args],env=env,text=True)
        git("read-tree",base)
        for key in keys:
            value=next(x.split("=",1)[1] for x in lines if x.startswith(key+"="))
            for p in shlex.split(value[1:-1] if value.startswith("(") else value):
                git("apply","--cached","--whitespace=nowarn",str(root/p))
        tree=git("write-tree").strip()
        return lambda p:git("show",tree+":"+p)
    x=compose("dxvk","9e57fa0b2c5b495ba1c890017d659935e5f1df65",["dxvk"])
    v=compose("vkd3d-proton","0959f0e49d67d28d02f3dcc529435dfbeefb5d1c",["vkd","vkdtelemetry","vkdmemory","vkdvram"])
    def extract(text,begin,end):
        a=text.index(begin)
        return text[a:text.index(end,a)]
    dx=x("src/dxvk/dxvk_presenter.cpp")
    vk=v("libs/vkd3d/swapchain.c")
    sleep=extract(dx,"  void Presenter::latencySleep()","  uint32_t Presenter::getLatencyTimings(")
    target=extract(dx,"  PresenterTimingFeedback Presenter::computeFrameTargetTime(","  bool Presenter::waitUntilFrameTargetTime(")
    rates=extract(dx,"  static bool astreaValidFrameRate(","  void Presenter::setFrameRateLimit(")
    vrates=extract(vk,"static bool astrea_valid_frame_rate(","static void STDMETHODCALLTYPE dxgi_vk_swap_chain_SetTargetFrameRate(")
    vsleep=extract(vk,"void dxgi_vk_swap_chain_latency_sleep(","void dxgi_vk_swap_chain_set_latency_sleep_mode(")
    stats=extract(dx,"  PresenterLatencyInfo Presenter::queryLatencyStats()","  VkResult Presenter::recreateSwapChain()")
    fixture=r'''
#include <vulkan/vulkan.h>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cmath>
#include <initializer_list>
using std::isfinite;
#include <limits>
#include <chrono>
#include <mutex>
#include <cstring>
#include <string>
struct Logger { static void warn(const std::string&) {} };
namespace str { template<class T> std::string format(const char*, T) { return {}; } }
#define WARN(...) ((void)0)
#include <pthread.h>
struct Driver {
    VkResult sleep_result=VK_SUCCESS,wait_result=VK_SUCCESS;
    unsigned calls=0,waits=0;
    uint64_t accepted=0,last_request=0;
    VkDevice device(){return VK_NULL_HANDLE;}
    VkResult vkLatencySleepNV(VkDevice,VkSwapchainKHR,const VkLatencySleepInfoNV* info){
        ++calls;last_request=info->value;
        assert(info->value==accepted+1);
        if(sleep_result==VK_SUCCESS)accepted=info->value;
        return sleep_result;
    }
    VkResult vkWaitSemaphores(VkDevice,const VkSemaphoreWaitInfo* info,uint64_t){
        ++waits;
        assert(info->semaphoreCount==1 && *info->pValues==accepted);
        return wait_result;
    }
};
struct PresenterTimingFeedback{
    uint64_t frameId=0,presentTimeLocal=0,presentTimeHost=0;
};
struct PresenterLatencyInfo{
    uint64_t frameLatencyUs=0,sleepDurationUs=0,sleepCount=0;
};
namespace dxvk {
struct high_resolution_clock{
    static auto now(){return std::chrono::steady_clock::now();}
    static int64_t get_ticks(std::chrono::nanoseconds ns){return ns.count();}
    static int64_t get_frequency(){return 1000000000;}
};
}
struct MockDevice{
    struct Features{bool nvLowLatency2=true;};
    Features features(){return {};}
};
struct Presenter{
    std::mutex m_surfaceMutex;
    bool m_latencySleepSupported=true,m_latencySleepWarned=false;
    VkSemaphore m_latencySemaphore=reinterpret_cast<VkSemaphore>(1);
    VkSwapchainKHR m_swapchain=VK_NULL_HANDLE;
    uint64_t m_latencySleepSignalValue=0,m_latencySleepCounter=0,m_latencySleepDurationUs=0;
    Driver* m_vkd;
    MockDevice* m_device;
    VkLatencyTimingsFrameReportNV report{};
    struct Timing{uint64_t frameIntervalNs=16666667;PresenterTimingFeedback reference{10,100,200};}m_timingMode;
    VkResult createLatencySemaphore(){return VK_ERROR_UNKNOWN;}
    void latencySleep();
    PresenterTimingFeedback computeFrameTargetTime(uint64_t) const;
    PresenterLatencyInfo queryLatencyStats();
    uint32_t getLatencyTimings(uint32_t,VkLatencyTimingsFrameReportNV* out){*out=report;return 1;}
};
'''+sleep+target+rates+stats+r'''
struct vkd3d_vk_device_procs{Driver* driver;};
struct vkd3d_queue_timeline_trace_cookie{unsigned id;};
struct Trace{unsigned begin=0,end=0;};
struct Dev{vkd3d_vk_device_procs vk_procs;VkDevice vk_device=VK_NULL_HANDLE;Trace queue_timeline_trace;};
struct Queue{Dev* device;};
struct dxgi_vk_swap_chain{
    Queue* queue;
    struct Present{
        VkSemaphore low_latency_sem=reinterpret_cast<VkSemaphore>(1);
        uint64_t low_latency_sem_value=0;
        bool low_latency_sleep_warned=false;
        VkSwapchainKHR vk_swapchain=reinterpret_cast<VkSwapchainKHR>(1);
        pthread_mutex_t low_latency_swapchain_lock=PTHREAD_MUTEX_INITIALIZER;
    }present;
};
#define VK_CALL(x) vk_procs->driver->x
vkd3d_queue_timeline_trace_cookie vkd3d_queue_timeline_trace_register_low_latency_sleep(Trace* t,uint64_t){return {++t->begin};}
void vkd3d_queue_timeline_trace_complete_low_latency_sleep(Trace* t,vkd3d_queue_timeline_trace_cookie){++t->end;}
'''+vrates+vsleep+r'''
int main(){
    Driver dr;
    MockDevice dev;
    Presenter p{};p.m_vkd=&dr;p.m_device=&dev;
    p.m_latencySleepSupported=false;p.latencySleep();assert(!dr.calls);
    p.m_latencySleepSupported=true;
    dr.sleep_result=VK_ERROR_UNKNOWN;p.latencySleep();assert(dr.calls==1&&!dr.waits&&!p.m_latencySleepSignalValue);
    dr.sleep_result=VK_SUCCESS;dr.wait_result=VK_ERROR_DEVICE_LOST;
    p.latencySleep();assert(p.m_latencySleepSignalValue==1&&!p.m_latencySleepCounter&&dr.waits==1);
    dr.wait_result=VK_SUCCESS;p.latencySleep();assert(p.m_latencySleepSignalValue==2&&p.m_latencySleepCounter==1);
    Driver vdr;
    Dev vd{{&vdr},VK_NULL_HANDLE,{}};
    Queue q{&vd};
    dxgi_vk_swap_chain chain{&q,{}};
    auto swap=chain.present.vk_swapchain;
    chain.present.vk_swapchain=VK_NULL_HANDLE;
    dxgi_vk_swap_chain_latency_sleep(&chain);assert(!vdr.calls&&!chain.present.low_latency_sem_value);
    chain.present.vk_swapchain=swap;
    vdr.sleep_result=VK_ERROR_UNKNOWN;dxgi_vk_swap_chain_latency_sleep(&chain);
    assert(vdr.calls==1&&!vdr.waits&&!chain.present.low_latency_sem_value);
    vdr.sleep_result=VK_SUCCESS;vdr.wait_result=VK_ERROR_DEVICE_LOST;
    dxgi_vk_swap_chain_latency_sleep(&chain);assert(chain.present.low_latency_sem_value==1&&vdr.waits==1);
    vdr.wait_result=VK_SUCCESS;dxgi_vk_swap_chain_latency_sleep(&chain);
    assert(chain.present.low_latency_sem_value==2&&vd.queue_timeline_trace.begin==2&&vd.queue_timeline_trace.end==2);
    pthread_mutex_destroy(&chain.present.low_latency_swapchain_lock);
    puts("PASS Reflex request/wait failure, absent swapchain, accepted values and completion counts");
    for(double n:{0.,-0.,0.01,-0.01,24.,-60.,165.,10000.})assert(astreaValidFrameRate(n)&&astrea_valid_frame_rate(n));
    for(double n:{0.009,-0.009,10001.,-10001.,double(INFINITY),double(-INFINITY),double(NAN),1e-300,1e300})assert(!astreaValidFrameRate(n)&&!astrea_valid_frame_rate(n));
    assert(p.computeFrameTargetTime(9).frameId==0);
    assert(p.computeFrameTargetTime(10).presentTimeLocal==100);
    assert(p.computeFrameTargetTime(11).presentTimeLocal==16666767);
    assert(!p.computeFrameTargetTime(UINT64_MAX).frameId);
    p.m_timingMode.reference.presentTimeLocal=UINT64_MAX-1;
    assert(!p.computeFrameTargetTime(11).frameId);
    p.m_timingMode.reference.presentTimeLocal=100;
    p.m_timingMode.reference.presentTimeHost=UINT64_MAX-1;
    assert(!p.computeFrameTargetTime(11).frameId);
    p.report.presentID=1;p.report.inputSampleTimeUs=20;p.report.gpuRenderEndTimeUs=10;
    assert(!p.queryLatencyStats().frameLatencyUs);
    p.report.gpuRenderEndTimeUs=45;
    assert(p.queryLatencyStats().frameLatencyUs==25);
    p.report.inputSampleTimeUs=0;p.report.simStartTimeUs=5;
    assert(p.queryLatencyStats().frameLatencyUs==40);
    p.report.simStartTimeUs=0;
    assert(!p.queryLatencyStats().frameLatencyUs);
    puts("PASS frame rate bounds, stale frame IDs, timestamp overflow and invalid latency reports");
}
'''
    (d/"test.cpp").write_text(fixture)
    subprocess.run([os.environ.get("CXX","g++"),"-std=c++17","-O2","-Wall","-Wextra","-Werror","-Wno-missing-field-initializers","-fsanitize=undefined","-pthread","-I"+str(source/"vkd3d-proton/khronos/Vulkan-Headers/include"),str(d/"test.cpp"),"-o",str(d/"test")],check=True)
    subprocess.run([str(d/"test")],check=True,timeout=15)
