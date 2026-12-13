/* Read-only physical-device feature query with optional logical-device smoke test. */
#include <vulkan/vulkan.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(call) do { VkResult r = (call); if (r != VK_SUCCESS) { \
    fprintf(stderr, "%s: %d\n", #call, r); goto cleanup; } } while (0)

#ifdef ASTREA_OCCUPANCY_BENCH
#include "vulkan-occupancy-workload.h"
#endif

int main(void)
{
    VkApplicationInfo app = { .sType = VK_STRUCTURE_TYPE_APPLICATION_INFO, .apiVersion = VK_API_VERSION_1_2 };
    VkInstanceCreateInfo ci = { .sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &app };
    VkInstance instance = VK_NULL_HANDLE;
    VkDevice device = VK_NULL_HANDLE;
    VkCommandPool pool = VK_NULL_HANDLE;
    VkPhysicalDevice *devices = NULL;
    VkExtensionProperties *extensions = NULL;
    VkQueueFamilyProperties *queues = NULL;
    uint32_t count = 0, matches = 0, family = UINT32_MAX;
    VkPhysicalDevice physical = VK_NULL_HANDLE;
    VkPhysicalDeviceProperties props;
    VkPhysicalDeviceComputeOccupancyPriorityFeaturesNV occupancy = {
        .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_COMPUTE_OCCUPANCY_PRIORITY_FEATURES_NV };
    VkPhysicalDeviceShaderSMBuiltinsPropertiesNV sm = {
        .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SHADER_SM_BUILTINS_PROPERTIES_NV };
    VkPhysicalDeviceFeatures2 features = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2 };
    VkPhysicalDeviceProperties2 properties = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2 };
    VkBool32 has_occ = VK_FALSE, has_sm = VK_FALSE;
    int status = 1;

    CHECK(vkCreateInstance(&ci, NULL, &instance));
    CHECK(vkEnumeratePhysicalDevices(instance, &count, NULL));
    devices = calloc(count, sizeof(*devices));
    if (!devices) goto cleanup;
    CHECK(vkEnumeratePhysicalDevices(instance, &count, devices));
    for (uint32_t i = 0; i < count; ++i) {
        vkGetPhysicalDeviceProperties(devices[i], &props);
        if (props.vendorID == 0x10de && props.deviceID == 0x2489) {
            physical = devices[i];
            ++matches;
        }
    }
    if (matches != 1) {
        fprintf(stderr, "Expected exactly one GA104 10de:2489, found %u\n", matches);
        goto cleanup;
    }
    vkGetPhysicalDeviceProperties(physical, &props);
    CHECK(vkEnumerateDeviceExtensionProperties(physical, NULL, &count, NULL));
    extensions = calloc(count, sizeof(*extensions));
    if (!extensions) goto cleanup;
    CHECK(vkEnumerateDeviceExtensionProperties(physical, NULL, &count, extensions));
    for (uint32_t i = 0; i < count; ++i) {
        if (!strcmp(extensions[i].extensionName, VK_NV_COMPUTE_OCCUPANCY_PRIORITY_EXTENSION_NAME)) has_occ = VK_TRUE;
        if (!strcmp(extensions[i].extensionName, VK_NV_SHADER_SM_BUILTINS_EXTENSION_NAME)) has_sm = VK_TRUE;
    }
#ifdef ASTREA_OCCUPANCY_BENCH
    VkPhysicalDeviceTimelineSemaphoreFeatures timeline = { .sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_TIMELINE_SEMAPHORE_FEATURES };
    occupancy.pNext=&timeline;
#endif
    if (has_occ) features.pNext = &occupancy;
    if (has_sm) properties.pNext = &sm;
    vkGetPhysicalDeviceFeatures2(physical, &features);
    vkGetPhysicalDeviceProperties2(physical, &properties);
    printf("device=%s occupancy_extension=%u occupancy_feature=%u sm_properties=%u sm_count=%u warps_per_sm=%u\n",
        props.deviceName, has_occ, occupancy.computeOccupancyPriority, has_sm,
        sm.shaderSMCount, sm.shaderWarpsPerSM);
    if (!has_occ || !occupancy.computeOccupancyPriority) {
        puts("SKIP: occupancy feature unavailable");
        status = 0;
        goto cleanup;
    }
    vkGetPhysicalDeviceQueueFamilyProperties(physical, &count, NULL);
    queues = calloc(count, sizeof(*queues));
    if (!queues) goto cleanup;
    vkGetPhysicalDeviceQueueFamilyProperties(physical, &count, queues);
    for (uint32_t i = 0; i < count; ++i)
        if (queues[i].queueCount && (queues[i].queueFlags & VK_QUEUE_COMPUTE_BIT)) {
            family = i;
            if (!(queues[i].queueFlags & VK_QUEUE_GRAPHICS_BIT)) break;
        }
    if (family == UINT32_MAX) goto cleanup;
    float priorities[2] = {1.0f,1.0f};
    uint32_t queue_count=1;
#ifdef ASTREA_OCCUPANCY_BENCH
    if (!timeline.timelineSemaphore || queues[family].queueCount<2 || queues[family].timestampValidBits!=64) {
        fprintf(stderr,"Two-queue timestamp experiment unsupported.\n");
        goto cleanup;
    }
    queue_count=2;
#endif
    VkDeviceQueueCreateInfo qci = { .sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,
        .queueFamilyIndex = family, .queueCount = queue_count, .pQueuePriorities = priorities };
    const char *name = VK_NV_COMPUTE_OCCUPANCY_PRIORITY_EXTENSION_NAME;
    VkDeviceCreateInfo dci = { .sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,
        .pNext = &occupancy, .queueCreateInfoCount = 1, .pQueueCreateInfos = &qci,
        .enabledExtensionCount = 1, .ppEnabledExtensionNames = &name };
    CHECK(vkCreateDevice(physical, &dci, NULL, &device));
    PFN_vkCmdSetComputeOccupancyPriorityNV set_priority =
        (PFN_vkCmdSetComputeOccupancyPriorityNV)vkGetDeviceProcAddr(device, "vkCmdSetComputeOccupancyPriorityNV");
    if (!set_priority) goto cleanup;
    VkCommandPoolCreateInfo pci = { .sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,
        .queueFamilyIndex = family };
    CHECK(vkCreateCommandPool(device, &pci, NULL, &pool));
    VkCommandBufferAllocateInfo ai = { .sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,
        .commandPool = pool, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1 };
    VkCommandBuffer cmd;
    CHECK(vkAllocateCommandBuffers(device, &ai, &cmd));
    VkCommandBufferBeginInfo bi = { .sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO };
    CHECK(vkBeginCommandBuffer(cmd, &bi));
    VkComputeOccupancyPriorityParametersNV params = { .sType = VK_STRUCTURE_TYPE_COMPUTE_OCCUPANCY_PRIORITY_PARAMETERS_NV,
        .occupancyPriority = VK_COMPUTE_OCCUPANCY_PRIORITY_LOW_NV, .occupancyThrottling = 0.0f };
    set_priority(cmd, &params);
    params.occupancyPriority = VK_COMPUTE_OCCUPANCY_PRIORITY_NORMAL_NV;
    set_priority(cmd, &params);
    params.occupancyPriority = VK_COMPUTE_OCCUPANCY_PRIORITY_HIGH_NV;
    set_priority(cmd, &params);
    CHECK(vkEndCommandBuffer(cmd));
    printf("PASS: logical device and command recording, queue_family=%u (no GPU dispatch or submission)\n", family);
#ifdef ASTREA_OCCUPANCY_BENCH
    run_compute_experiment(physical,device,family,set_priority);
#endif
    status = 0;
cleanup:
    if (pool) vkDestroyCommandPool(device, pool, NULL);
    if (device) vkDestroyDevice(device, NULL);
    free(queues);
    free(extensions);
    free(devices);
    if (instance) vkDestroyInstance(instance, NULL);
    return status;
}
