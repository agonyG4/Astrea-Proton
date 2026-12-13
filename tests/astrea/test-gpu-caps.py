"""Check capability snapshot parsing without a physical GPU."""
import runpy
import unittest
from pathlib import Path
parse=runpy.run_path(str(Path(__file__).resolve().parents[2]/"scripts/astrea-gpu-caps.py"))["parse"]

class CapabilityTests(unittest.TestCase):
    def setUp(self):
        self.device={"extensions":{"VK_NV_raw_access_chains":1},
            "features":{"VkPhysicalDeviceDescriptorHeapFeaturesEXT":{"descriptorHeap":False}},
            "properties":{"VkPhysicalDeviceProperties":{"deviceName":"fixture","vendorID":1,"deviceID":2,"apiVersion":3,"driverVersion":4},
                "VkPhysicalDeviceVulkan11Properties":{"subgroupSize":32}},
            "queueFamiliesProperties":[{"VkQueueFamilyProperties":{"queueFlags":["VK_QUEUE_TRANSFER_BIT"],"queueCount":2,"minImageTransferGranularity":{"width":1,"height":1,"depth":1},"timestampValidBits":64}}]}
        self.profile={"capabilities":{"device":self.device}}
    def test_identity(self):
        result=parse(self.profile,7)
        self.assertEqual(result["gpu_index"],7)
        self.assertEqual(result["identity"]["deviceName"],"fixture")
        self.assertEqual(result["queue_families"][0]["queueCount"],2)
    def test_unknown_is_not_false(self):
        result=parse(self.profile,0)
        self.assertIs(result["features"]["descriptorHeap"],False)
        self.assertIsNone(result["features"]["descriptorBuffer"])
        self.assertIsNone(result["features"]["shaderRawAccessChains"])
        self.assertEqual(result["extensions"]["VK_NV_raw_access_chains"],1)
    def test_no_cross_device_merge(self):
        self.profile["capabilities"]["other"]={"features":{"VkPhysicalDeviceDescriptorHeapFeaturesEXT":{"descriptorHeap":True}}}
        self.assertIs(parse(self.profile,0)["features"]["descriptorHeap"],False)

if __name__=="__main__":
    unittest.main()
