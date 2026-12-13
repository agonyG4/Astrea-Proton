#!/usr/bin/env python3
"""Read-only Vulkan capability snapshot, never changes device policy."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

FEATURES = {
    "VkPhysicalDeviceDescriptorHeapFeaturesEXT": ("descriptorHeap",),
    "VkPhysicalDeviceDescriptorBufferFeaturesEXT": ("descriptorBuffer",),
    "VkPhysicalDeviceDeviceGeneratedCommandsFeaturesEXT": ("deviceGeneratedCommands",),
    "VkPhysicalDevicePageableDeviceLocalMemoryFeaturesEXT": ("pageableDeviceLocalMemory",),
    "VkPhysicalDeviceMemoryPriorityFeaturesEXT": ("memoryPriority",),
    "VkPhysicalDeviceVulkan12Features": ("shaderFloat16", "shaderInt8", "bufferDeviceAddress", "timelineSemaphore"),
    "VkPhysicalDeviceVulkan13Features": ("synchronization2",),
    "VkPhysicalDeviceRawAccessChainsFeaturesNV": ("shaderRawAccessChains",),
    "VkPhysicalDeviceRayTracingPipelineFeaturesKHR": ("rayTracingPipeline",),
    "VkPhysicalDeviceRayQueryFeaturesKHR": ("rayQuery",),
    "VkPhysicalDeviceAccelerationStructureFeaturesKHR": ("accelerationStructure",),
    "VkPhysicalDeviceShaderSMBuiltinsFeaturesNV": ("shaderSMBuiltins",),
}
PROPERTIES = {
    "VkPhysicalDeviceVulkan11Properties": ("subgroupSize",),
    "VkPhysicalDeviceVulkan13Properties": ("minSubgroupSize", "maxSubgroupSize", "maxComputeWorkgroupSubgroups"),
    "VkPhysicalDeviceDescriptorHeapPropertiesEXT": ("maxResourceHeapSize", "minResourceHeapReservedRange", "maxSamplerHeapSize"),
    "VkPhysicalDeviceDescriptorBufferPropertiesEXT": ("descriptorBufferOffsetAlignment", "uniformBufferDescriptorSize", "robustStorageBufferDescriptorSize"),
    "VkPhysicalDeviceShaderSMBuiltinsPropertiesNV": ("shaderSMCount", "shaderWarpsPerSM"),
    "VkPhysicalDevicePCIBusInfoPropertiesEXT": ("pciDomain", "pciBus", "pciDevice", "pciFunction"),
}
def select_fields(source, wanted):
    return {key: source.get(struct, {}).get(key)
            for struct, keys in wanted.items() for key in keys}

def parse(profile, index):
    device = profile["capabilities"]["device"]
    props = device["properties"]
    core = props["VkPhysicalDeviceProperties"]
    limits = core.get("limits", {})
    identity = {key: core[key] for key in ("deviceName", "vendorID", "deviceID", "apiVersion", "driverVersion")}
    driver = props.get("VkPhysicalDeviceVulkan12Properties", {})
    queues = []
    for i, family in enumerate(device["queueFamiliesProperties"]):
        q = family["VkQueueFamilyProperties"]
        queues.append({"index": i, **{k: q[k] for k in ("queueFlags", "queueCount", "minImageTransferGranularity", "timestampValidBits")}})
    return {
        "schema": 1, "gpu_index": index, "identity": identity,
        "driver": {k: driver.get(k) for k in ("driverID", "driverName", "driverInfo")},
        "properties": select_fields(props, PROPERTIES),
        "features": select_fields(device["features"], FEATURES),
        "limits": {k: limits.get(k) for k in ("maxComputeSharedMemorySize", "maxComputeWorkGroupInvocations", "maxMemoryAllocationCount")},
        "queue_families": queues,
        "extensions": {k: v for k, v in device["extensions"].items()
                       if k.startswith(("VK_NV_", "VK_EXT_descriptor_", "VK_EXT_memory_", "VK_EXT_pageable_", "VK_KHR_ray_", "VK_KHR_acceleration_", "VK_EXT_device_generated_", "VK_KHR_present_", "VK_KHR_video_"))},
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gpu-index", type=int, default=0)
    parser.add_argument("--profile", type=Path, help="read an existing Vulkan Profiles JSON instead of probing")
    args = parser.parse_args()
    if args.gpu_index < 0:
        parser.error("GPU index must be nonnegative")
    if args.profile:
        result = parse(json.loads(args.profile.read_text()), args.gpu_index)
        result["source"] = "provided-profile"
        result["gpu_index"] = None  # file does not establish enumeration index
    else:
        with tempfile.TemporaryDirectory() as work:
            subprocess.run(["vulkaninfo", "--json="+str(args.gpu_index)],
                           cwd=work, check=True, timeout=45, stdout=subprocess.DEVNULL)
            files = list(Path(work).glob("VP_*.json"))
            if len(files) != 1:
                raise RuntimeError("Expected exactly one Vulkan Profiles output")
            result = parse(json.loads(files[0].read_text()), args.gpu_index)
            result["source"] = "vulkaninfo"
    print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
