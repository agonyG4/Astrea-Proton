
#include <vulkan/vulkan.h>
#include <cassert>
#include <chrono>
#include <mutex>
#include <cstring>
#include <pthread.h>
#include <string>
#include <cstdint>
static int warnings;
struct Logger { static void warn(std::string) { ++warnings; } };
namespace str { template<class T> std::string format(const char*,T){return {};}}
namespace dxvk {using high_resolution_clock=std::chrono::steady_clock;}
struct Mock {
 VkResult sleep_result=VK_SUCCESS,wait_result=VK_SUCCESS;
 int sleeps=0,waits=0;
 uint64_t expected=1,last=0;
 VkDevice device(){return VK_NULL_HANDLE;}
 VkResult vkLatencySleepNV(VkDevice,VkSwapchainKHR,const VkLatencySleepInfoNV* i){
  ++sleeps;assert(i->value==expected);
  if(sleep_result==VK_SUCCESS){last=i->value;++expected;}
  return sleep_result;
 }
 VkResult vkWaitSemaphores(VkDevice,const VkSemaphoreWaitInfo* i,uint64_t timeout){
  ++waits;assert(*i->pValues==last && timeout==UINT64_MAX);return wait_result;
 }
};
struct Presenter {
 Mock* m_vkd;
 std::mutex m_surfaceMutex;
 bool m_latencySleepSupported=true,m_latencySleepWarned=false;
 VkSemaphore m_latencySemaphore=VK_NULL_HANDLE;
 VkSwapchainKHR m_swapchain=VK_NULL_HANDLE;
 uint64_t m_latencySleepSignalValue=0,m_latencySleepCounter=0,m_latencySleepDurationUs=0;
 VkResult createLatencySemaphore(){m_latencySemaphore=(VkSemaphore)1;return VK_SUCCESS;}
 void latencySleep();
};
  void Presenter::latencySleep() {
    std::unique_lock lock(m_surfaceMutex);

    if (!m_latencySleepSupported)
      return;

    if (!m_latencySemaphore && createLatencySemaphore() != VK_SUCCESS)
      return;

    VkLatencySleepInfoNV info = { VK_STRUCTURE_TYPE_LATENCY_SLEEP_INFO_NV };
    info.signalSemaphore = m_latencySemaphore;
    info.value = m_latencySleepSignalValue + 1u;

    VkResult vr = m_vkd->vkLatencySleepNV(m_vkd->device(), m_swapchain, &info);
    if (vr != VK_SUCCESS) {
      if (!m_latencySleepWarned)
        Logger::warn(str::format("Presenter: vkLatencySleepNV failed: ", vr));
      m_latencySleepWarned = true;
      return;
    }

    // Reserve the accepted value before releasing the surface lock.
    // Never wait for a signal that the driver rejected.
    m_latencySleepSignalValue = info.value;
    lock.unlock();

    VkSemaphoreWaitInfo waitInfo = { VK_STRUCTURE_TYPE_SEMAPHORE_WAIT_INFO };
    waitInfo.semaphoreCount = 1;
    waitInfo.pSemaphores = &info.signalSemaphore;
    waitInfo.pValues = &info.value;

    auto t0 = dxvk::high_resolution_clock::now();
    vr = m_vkd->vkWaitSemaphores(m_vkd->device(), &waitInfo, ~0ull);
    auto t1 = dxvk::high_resolution_clock::now();

    lock.lock();

    if (vr == VK_SUCCESS) {
      m_latencySleepWarned = false;
      m_latencySleepCounter += 1u;
      m_latencySleepDurationUs += std::chrono::duration_cast<std::chrono::microseconds>(t1 - t0).count();
    } else {
      if (!m_latencySleepWarned)
        Logger::warn(str::format("Presenter: latency semaphore wait failed: ", vr));
      m_latencySleepWarned = true;
    }
  }



#define WARN(...) (++warnings)
#define VK_CALL(expr) vk_procs->expr
struct vkd3d_vk_device_procs {
 Mock* m;
 VkResult vkLatencySleepNV(VkDevice d,VkSwapchainKHR s,const VkLatencySleepInfoNV* i) const {return m->vkLatencySleepNV(d,s,i);}
 VkResult vkWaitSemaphores(VkDevice d,const VkSemaphoreWaitInfo* i,uint64_t t) const {return m->vkWaitSemaphores(d,i,t);}
};
struct vkd3d_queue_timeline_trace_cookie {uint64_t value;};
static vkd3d_queue_timeline_trace_cookie vkd3d_queue_timeline_trace_register_low_latency_sleep(int*,uint64_t value){return {value};}
static void vkd3d_queue_timeline_trace_complete_low_latency_sleep(int*,vkd3d_queue_timeline_trace_cookie){}
struct Device {vkd3d_vk_device_procs vk_procs;VkDevice vk_device=VK_NULL_HANDLE;int queue_timeline_trace=0;};
struct Queue {Device* device;};
struct dxgi_vk_swap_chain {
 Queue* queue;
 struct {VkSemaphore low_latency_sem=(VkSemaphore)1;uint64_t low_latency_sem_value=0;
 pthread_mutex_t low_latency_swapchain_lock=PTHREAD_MUTEX_INITIALIZER;
 VkSwapchainKHR vk_swapchain=(VkSwapchainKHR)1;bool low_latency_sleep_warned=false;} present;
};
void dxgi_vk_swap_chain_latency_sleep(struct dxgi_vk_swap_chain *chain)
{
    const struct vkd3d_vk_device_procs *vk_procs = &chain->queue->device->vk_procs;
    struct vkd3d_queue_timeline_trace_cookie cookie;
    VkLatencySleepInfoNV latency_sleep_info;
    VkSemaphoreWaitInfo sem_wait_info;
    bool should_sleep = false;

    memset(&latency_sleep_info, 0, sizeof(latency_sleep_info));
    latency_sleep_info.sType = VK_STRUCTURE_TYPE_LATENCY_SLEEP_INFO_NV;
    latency_sleep_info.pNext = NULL;
    latency_sleep_info.signalSemaphore = chain->present.low_latency_sem;
    pthread_mutex_lock(&chain->present.low_latency_swapchain_lock);

    /* Reserve the value only after the driver accepts the sleep. */
    latency_sleep_info.value = chain->present.low_latency_sem_value + 1;

    if (chain->present.vk_swapchain)
    {
        VkResult vr = VK_CALL(vkLatencySleepNV(chain->queue->device->vk_device,
                chain->present.vk_swapchain, &latency_sleep_info));
        if (vr == VK_SUCCESS)
        {
            chain->present.low_latency_sem_value = latency_sleep_info.value;
            should_sleep = true;
            chain->present.low_latency_sleep_warned = false;
        }
        else
        {
            if (!chain->present.low_latency_sleep_warned)
                WARN("vkLatencySleepNV failed, vr %d.\n", vr);
            chain->present.low_latency_sleep_warned = true;
        }
    }

    pthread_mutex_unlock(&chain->present.low_latency_swapchain_lock);

    if (should_sleep)
    {
        memset(&sem_wait_info, 0, sizeof(sem_wait_info));
        sem_wait_info.sType = VK_STRUCTURE_TYPE_SEMAPHORE_WAIT_INFO;
        sem_wait_info.pNext = NULL;
        sem_wait_info.flags = 0;
        sem_wait_info.semaphoreCount = 1;
        sem_wait_info.pSemaphores = &chain->present.low_latency_sem;
        sem_wait_info.pValues = &latency_sleep_info.value;

        cookie = vkd3d_queue_timeline_trace_register_low_latency_sleep(
                &chain->queue->device->queue_timeline_trace, latency_sleep_info.value);
        VK_CALL(vkWaitSemaphores(chain->queue->device->vk_device, &sem_wait_info, UINT64_MAX));
        vkd3d_queue_timeline_trace_complete_low_latency_sleep(
                &chain->queue->device->queue_timeline_trace, cookie);
    }
}


int main(){
 Mock m;Presenter p;p.m_vkd=&m;
 m.sleep_result=VK_ERROR_UNKNOWN;p.latencySleep();p.latencySleep();
 assert(m.waits==0 && p.m_latencySleepSignalValue==0 && warnings==1);
 m.sleep_result=VK_SUCCESS;p.latencySleep();
 assert(m.waits==1 && p.m_latencySleepSignalValue==1 && p.m_latencySleepCounter==1);
 m.wait_result=VK_ERROR_DEVICE_LOST;p.latencySleep();p.latencySleep();
 assert(p.m_latencySleepCounter==1 && p.m_latencySleepSignalValue==3 && warnings==2);
 m.wait_result=VK_SUCCESS;p.latencySleep();
 assert(p.m_latencySleepCounter==2 && p.m_latencySleepSignalValue==4);
 m.sleep_result=VK_ERROR_UNKNOWN;p.latencySleep();assert(warnings==3);
 Mock v;Device d{{&v}};Queue q{&d};dxgi_vk_swap_chain chain{&q};
 v.sleep_result=VK_ERROR_UNKNOWN;
 dxgi_vk_swap_chain_latency_sleep(&chain);dxgi_vk_swap_chain_latency_sleep(&chain);
 assert(v.waits==0 && chain.present.low_latency_sem_value==0 && warnings==4);
 v.sleep_result=VK_SUCCESS;dxgi_vk_swap_chain_latency_sleep(&chain);
 assert(v.waits==1 && chain.present.low_latency_sem_value==1);
 chain.present.vk_swapchain=VK_NULL_HANDLE;dxgi_vk_swap_chain_latency_sleep(&chain);
 assert(v.sleeps==3 && v.waits==1 && chain.present.low_latency_sem_value==1);
 chain.present.vk_swapchain=(VkSwapchainKHR)1;v.sleep_result=VK_ERROR_UNKNOWN;
 dxgi_vk_swap_chain_latency_sleep(&chain);assert(warnings==5);
}
