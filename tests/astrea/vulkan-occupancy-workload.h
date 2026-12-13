/* Included only by the opt-in native compute experiment. */
#include <time.h>
#include "occupancy_spv.h"
#define REQUIRE(call) do { VkResult vr = (call); if (vr != VK_SUCCESS) { \
    fprintf(stderr, "%s failed: %d\n", #call, vr); exit(1); } } while (0)

static uint32_t expected_value(uint32_t id)
{
    uint32_t x = id + 1;
    for (uint32_t i = 0; i < 1024; ++i) {
        x ^= x << 13;
        x ^= x >> 17;
        x ^= x << 5;
        x += i;
    }
    return x;
}

static void run_compute_experiment(VkPhysicalDevice physical, VkDevice device,
        uint32_t family, PFN_vkCmdSetComputeOccupancyPriorityNV set_priority)
{
    enum { ITEMS = 65536, TRIALS = 5 };
    VkPhysicalDeviceMemoryProperties memprops;
    VkPhysicalDeviceProperties props;
    vkGetPhysicalDeviceMemoryProperties(physical, &memprops);
    vkGetPhysicalDeviceProperties(physical, &props);
    VkQueue queue[2];
    VkBuffer buffer[2];
    VkDeviceMemory memory[2];
    uint32_t *mapped[2];
    VkCommandBuffer cmd[2];
    VkFence fence[2];
    VkDescriptorSet sets[2];
    VkCommandPool pool;
    VkQueryPool queries;
    VkSemaphore gate;
    VkShaderModule shader;
    VkDescriptorSetLayout set_layout;
    VkDescriptorPool descriptor_pool;
    VkPipelineLayout layout;
    VkPipeline pipeline;

    VkDescriptorSetLayoutBinding binding = { .binding=0, .descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,
        .descriptorCount=1, .stageFlags=VK_SHADER_STAGE_COMPUTE_BIT };
    VkDescriptorSetLayoutCreateInfo sl = { .sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,
        .bindingCount=1, .pBindings=&binding };
    REQUIRE(vkCreateDescriptorSetLayout(device, &sl, NULL, &set_layout));
    VkDescriptorPoolSize ds = { VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 2 };
    VkDescriptorPoolCreateInfo dp = { .sType=VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,
        .maxSets=2, .poolSizeCount=1, .pPoolSizes=&ds };
    REQUIRE(vkCreateDescriptorPool(device, &dp, NULL, &descriptor_pool));
    VkDescriptorSetLayout layouts[2] = {set_layout,set_layout};
    VkDescriptorSetAllocateInfo da = { .sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,
        .descriptorPool=descriptor_pool, .descriptorSetCount=2, .pSetLayouts=layouts };
    REQUIRE(vkAllocateDescriptorSets(device,&da,sets));
    VkPipelineLayoutCreateInfo pl = { .sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,
        .setLayoutCount=1, .pSetLayouts=&set_layout };
    REQUIRE(vkCreatePipelineLayout(device,&pl,NULL,&layout));
    VkShaderModuleCreateInfo sm = { .sType=VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,
        .codeSize=sizeof(occupancy_spv), .pCode=occupancy_spv };
    REQUIRE(vkCreateShaderModule(device,&sm,NULL,&shader));
    VkComputePipelineCreateInfo cp = { .sType=VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,
        .layout=layout, .stage={ .sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,
        .stage=VK_SHADER_STAGE_COMPUTE_BIT, .module=shader, .pName="main" } };
    REQUIRE(vkCreateComputePipelines(device,VK_NULL_HANDLE,1,&cp,NULL,&pipeline));
    VkCommandPoolCreateInfo pc = { .sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,
        .queueFamilyIndex=family };
    REQUIRE(vkCreateCommandPool(device,&pc,NULL,&pool));
    VkCommandBufferAllocateInfo ca = { .sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,
        .commandPool=pool,.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY,.commandBufferCount=2 };
    REQUIRE(vkAllocateCommandBuffers(device,&ca,cmd));
    VkQueryPoolCreateInfo qp = { .sType=VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO,
        .queryType=VK_QUERY_TYPE_TIMESTAMP,.queryCount=4 };
    REQUIRE(vkCreateQueryPool(device,&qp,NULL,&queries));
    VkSemaphoreTypeCreateInfo st = { .sType=VK_STRUCTURE_TYPE_SEMAPHORE_TYPE_CREATE_INFO,
        .semaphoreType=VK_SEMAPHORE_TYPE_TIMELINE,.initialValue=0 };
    VkSemaphoreCreateInfo sc = { .sType=VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO,.pNext=&st };
    REQUIRE(vkCreateSemaphore(device,&sc,NULL,&gate));
    for(unsigned i=0;i<2;i++){
        vkGetDeviceQueue(device,family,i,&queue[i]);
        VkBufferCreateInfo bc = { .sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,
            .size=ITEMS*sizeof(uint32_t),.usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT,
            .sharingMode=VK_SHARING_MODE_EXCLUSIVE };
        REQUIRE(vkCreateBuffer(device,&bc,NULL,&buffer[i]));
        VkMemoryRequirements req;
        vkGetBufferMemoryRequirements(device,buffer[i],&req);
        uint32_t type=UINT32_MAX;
        for(uint32_t j=0;j<memprops.memoryTypeCount;j++){
            VkMemoryPropertyFlags flags=memprops.memoryTypes[j].propertyFlags;
            if ((req.memoryTypeBits&(1u<<j)) &&
                (flags&(VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT))==
                (VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)){type=j;break;}
        }
        if(type==UINT32_MAX){fprintf(stderr,"No coherent host-visible memory\n");exit(1);}
        VkMemoryAllocateInfo ma = { .sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,
            .allocationSize=req.size,.memoryTypeIndex=type };
        REQUIRE(vkAllocateMemory(device,&ma,NULL,&memory[i]));
        REQUIRE(vkBindBufferMemory(device,buffer[i],memory[i],0));
        void *ptr=NULL;
        REQUIRE(vkMapMemory(device,memory[i],0,VK_WHOLE_SIZE,0,&ptr));
        mapped[i]=ptr;
        VkDescriptorBufferInfo db = { .buffer=buffer[i],.offset=0,.range=bc.size };
        VkWriteDescriptorSet w = { .sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,
            .dstSet=sets[i],.dstBinding=0,.descriptorCount=1,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,
            .pBufferInfo=&db };
        vkUpdateDescriptorSets(device,1,&w,0,NULL);
        VkFenceCreateInfo fc = { .sType=VK_STRUCTURE_TYPE_FENCE_CREATE_INFO };
        REQUIRE(vkCreateFence(device,&fc,NULL,&fence[i]));
    }
    const float levels[3]={0.5f,0.25f,0.75f};
    for(unsigned trial=0;trial<1+TRIALS*3;trial++){
        unsigned mode=trial?(trial-1)%3:0;
        uint64_t value=trial+1;
        REQUIRE(vkResetCommandPool(device,pool,0));
        REQUIRE(vkResetFences(device,2,fence));
        for(unsigned i=0;i<2;i++){
            memset(mapped[i],0,ITEMS*sizeof(uint32_t));
            VkCommandBufferBeginInfo cb={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO,
                .flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
            REQUIRE(vkBeginCommandBuffer(cmd[i],&cb));
            vkCmdResetQueryPool(cmd[i],queries,2*i,2);
            VkComputeOccupancyPriorityParametersNV params={
                .sType=VK_STRUCTURE_TYPE_COMPUTE_OCCUPANCY_PRIORITY_PARAMETERS_NV,
                .occupancyPriority=i?levels[mode]:0.5f,.occupancyThrottling=0.0f};
            set_priority(cmd[i],&params);
            vkCmdBindPipeline(cmd[i],VK_PIPELINE_BIND_POINT_COMPUTE,pipeline);
            vkCmdBindDescriptorSets(cmd[i],VK_PIPELINE_BIND_POINT_COMPUTE,layout,0,1,&sets[i],0,NULL);
            vkCmdWriteTimestamp(cmd[i],VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,queries,2*i);
            vkCmdDispatch(cmd[i],ITEMS/64,1,1);
            vkCmdWriteTimestamp(cmd[i],VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,queries,2*i+1);
            VkMemoryBarrier mb={.sType=VK_STRUCTURE_TYPE_MEMORY_BARRIER,
                .srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT,.dstAccessMask=VK_ACCESS_HOST_READ_BIT};
            vkCmdPipelineBarrier(cmd[i],VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_HOST_BIT,
                0,1,&mb,0,NULL,0,NULL);
            REQUIRE(vkEndCommandBuffer(cmd[i]));
        }
        for(unsigned j=0;j<2;j++){
            unsigned i=(j+trial)%2;
            VkPipelineStageFlags stage=VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT;
            VkTimelineSemaphoreSubmitInfo ti={.sType=VK_STRUCTURE_TYPE_TIMELINE_SEMAPHORE_SUBMIT_INFO,
                .waitSemaphoreValueCount=1,.pWaitSemaphoreValues=&value};
            VkSubmitInfo si={.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO,.pNext=&ti,
                .waitSemaphoreCount=1,.pWaitSemaphores=&gate,.pWaitDstStageMask=&stage,
                .commandBufferCount=1,.pCommandBuffers=&cmd[i]};
            VkResult result=vkQueueSubmit(queue[i],1,&si,fence[i]);
            if(result!=VK_SUCCESS){
                /* Release a previously queued waiter on failure. */
                VkSemaphoreSignalInfo release={.sType=VK_STRUCTURE_TYPE_SEMAPHORE_SIGNAL_INFO,.semaphore=gate,.value=value};
                if(j) vkSignalSemaphore(device,&release);
                fprintf(stderr,"vkQueueSubmit failed: %d\n",result);
                exit(1);
            }
        }
        VkSemaphoreSignalInfo sig={.sType=VK_STRUCTURE_TYPE_SEMAPHORE_SIGNAL_INFO,.semaphore=gate,.value=value};
        struct timespec before, after;
        if (clock_gettime(CLOCK_MONOTONIC,&before)) exit(1);
        REQUIRE(vkSignalSemaphore(device,&sig));
        REQUIRE(vkWaitForFences(device,2,fence,VK_TRUE,10000000000ull));
        if (clock_gettime(CLOCK_MONOTONIC,&after)) exit(1);
        double host_ms=(after.tv_sec-before.tv_sec)*1000.0+(after.tv_nsec-before.tv_nsec)/1e6;
        uint64_t stamps[4];
        REQUIRE(vkGetQueryPoolResults(device,queries,0,4,sizeof(stamps),stamps,sizeof(uint64_t),VK_QUERY_RESULT_64_BIT));
        for(unsigned i=0;i<2;i++)
            for(unsigned j=0;j<ITEMS;j+=997)
                if(mapped[i][j]!=expected_value(j)){fprintf(stderr,"Compute result mismatch\n");exit(1);}
        if(trial)
            printf("mode=%u trial=%u queue0_ms=%.6f queue1_ms=%.6f host_ms=%.6f\n",mode,trial,
                (stamps[1]-stamps[0])*props.limits.timestampPeriod/1e6,
                (stamps[3]-stamps[2])*props.limits.timestampPeriod/1e6,host_ms);
    }
    puts("PASS 15 paired compute trials plus warmup; sampled outputs verified");
    for(unsigned i=0;i<2;i++){
        vkDestroyFence(device,fence[i],NULL);
        vkUnmapMemory(device,memory[i]);
        vkDestroyBuffer(device,buffer[i],NULL);
        vkFreeMemory(device,memory[i],NULL);
    }
    vkDestroySemaphore(device,gate,NULL);
    vkDestroyQueryPool(device,queries,NULL);
    vkDestroyCommandPool(device,pool,NULL);
    vkDestroyPipeline(device,pipeline,NULL);
    vkDestroyShaderModule(device,shader,NULL);
    vkDestroyPipelineLayout(device,layout,NULL);
    vkDestroyDescriptorPool(device,descriptor_pool,NULL);
    vkDestroyDescriptorSetLayout(device,set_layout,NULL);
}
