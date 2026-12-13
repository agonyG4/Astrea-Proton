"""Inject failures into actual DXVK command-list submission control flow."""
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
    text=git("show",tree+":src/dxvk/dxvk_cmdlist.cpp")
    a=text.index("  VkResult DxvkCommandList::submit(")
    b=text.index("  void DxvkCommandList::init()",a)
    actual=text[a:b]
    fixture=r'''
#include <array>
#include <vector>
#include <cstdint>
#include <cassert>
#include <cstdio>
#include <cstddef>
using VkResult=int;
using VkSemaphore=unsigned;
constexpr VkResult VK_SUCCESS=0, VK_ERROR_OUT_OF_DEVICE_MEMORY=-2, VK_ERROR_DEVICE_LOST=-4;
constexpr unsigned VK_PIPELINE_STAGE_2_TOP_OF_PIPE_BIT=1, VK_PIPELINE_STAGE_2_BOTTOM_OF_PIPE_BIT=2;
enum class DxvkCmdBuffer:unsigned { ExecBuffer, InitBuffer, InitBarriers, SdmaBuffer, SdmaBarriers, Count };
struct DxvkTimelineSemaphores { unsigned graphics=1, transfer=2; };
struct DxvkTimelineSemaphoreValues { uint64_t graphics=10, transfer=20; };
struct Queue { unsigned queueHandle; };
struct DxvkDevice {
    struct Queues { Queue graphics{1},transfer{2},sparse{3}; } q;
    bool dedicated=true;
    unsigned calls=0,fail_at=0;
    VkResult error=VK_ERROR_OUT_OF_DEVICE_MEMORY;
    DxvkTimelineSemaphoreValues accepted;
    const Queues& queues(){return q;}
    bool hasDedicatedTransferQueue(){return dedicated;}
};
struct Submission {
    struct Signal {unsigned sem;uint64_t val;};
    std::vector<Signal> signals;
    std::vector<Signal> waits;
    unsigned buffers=0;
    void reset(){signals.clear();waits.clear();buffers=0;}
    void waitSemaphore(unsigned s,uint64_t v,unsigned=0){waits.push_back({s,v});}
    void signalSemaphore(unsigned s,uint64_t v,unsigned=0){signals.push_back({s,v});}
    void executeCommandBuffer(unsigned b){assert(b);buffers++;}
    bool isEmpty()const{return !buffers&&signals.empty()&&waits.empty();}
    VkResult submit(DxvkDevice* d,unsigned queue){
        assert(queue>=1&&queue<=3);
        ++d->calls;
        if(d->calls==d->fail_at){reset();return d->error;}
        for(auto s:waits){
            if(s.sem==1)assert(s.val<=d->accepted.graphics);
            if(s.sem==2)assert(s.val<=d->accepted.transfer);
        }
        for(auto s:signals){
            if(s.sem==1){assert(s.val==d->accepted.graphics+1);d->accepted.graphics=s.val;}
            if(s.sem==2){assert(s.val==d->accepted.transfer+1);d->accepted.transfer=s.val;}
        }
        reset();return VK_SUCCESS;
    }
};
struct DxvkCommandList {
    struct Command {
        std::array<unsigned,5> cmdBuffers{1,2,3,4,5};
        bool sparseBind=true,execCommands=true,syncSdma=true;
        unsigned sparseCmd=0;
    };
    struct Fence { unsigned handle()const{return 9;} };
    struct FencePair { Fence* fence;uint64_t value; };
    struct DescriptorSync {void synchronize(){};} m_descriptorSync;
    struct Wsi {unsigned acquire=0,present=0;} m_wsiSemaphores;
    DxvkDevice* m_device;
    Submission m_commandSubmission;
    std::vector<Command> m_cmdSubmissions;
    std::vector<Submission> m_cmdSparseBinds;
    std::vector<FencePair> m_waitSemaphores,m_signalSemaphores;
    VkResult submit(const DxvkTimelineSemaphores&,DxvkTimelineSemaphoreValues&);
};
'''+actual+r'''
unsigned run(unsigned count,bool dedicated,bool sparse,bool wsi,bool sync,
             unsigned fail_at,VkResult error) {
    DxvkDevice d;
    d.dedicated=dedicated;d.fail_at=fail_at;d.error=error;
    DxvkTimelineSemaphoreValues timelines;
    DxvkCommandList c{};
    c.m_device=&d;
    c.m_wsiSemaphores={wsi?3u:0u,wsi?4u:0u};
    c.m_cmdSubmissions.resize(count);
    c.m_cmdSparseBinds.resize(count);
    for(unsigned i=0;i<count;i++){
        auto& cmd=c.m_cmdSubmissions[i];
        cmd.sparseBind=sparse;cmd.sparseCmd=i;
        cmd.syncSdma=sync&&dedicated;
        if(!dedicated){cmd.cmdBuffers[3]=0;cmd.cmdBuffers[4]=0;}
    }
    auto status=c.submit({},timelines);
    assert(status==(fail_at?error:VK_SUCCESS));
    assert(timelines.graphics==d.accepted.graphics);
    assert(timelines.transfer==d.accepted.transfer);
    if(fail_at)assert(d.calls==fail_at);
    return d.calls;
}
int main(){
    unsigned scenarios=0;
    for(unsigned n=1;n<=4;n++)
        for(unsigned mask=0;mask<16;mask++){
            unsigned calls=run(n,mask&1,mask&2,mask&4,mask&8,0,0);
            ++scenarios;
            for(unsigned fail=1;fail<=calls;fail++)
                for(int error:{VK_ERROR_OUT_OF_DEVICE_MEMORY,VK_ERROR_DEVICE_LOST}){
                    run(n,mask&1,mask&2,mask&4,mask&8,fail,error);
                    ++scenarios;
                }
        }
    printf("PASS %u submission scenarios with injected driver failures\n",scenarios);
}
'''
    (d/"test.cpp").write_text(fixture)
    subprocess.run([os.environ.get("CXX","g++"),"-std=c++17","-O2","-Wall","-Wextra","-Werror","-pthread",str(d/"test.cpp"),"-o",str(d/"test")],check=True)
    subprocess.run([str(d/"test")],check=True,timeout=30)
