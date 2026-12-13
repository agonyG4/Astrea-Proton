"""Exercise actual descriptor range traversal and block reset with mock data."""
import os, subprocess, tempfile, shlex, re
from pathlib import Path
root=Path(__file__).resolve().parents[2]
source=Path(os.environ.get("ASTREA_SOURCE_ROOT",root))
script=(root/"scripts/astrea-patches.sh").read_text().splitlines()
with tempfile.TemporaryDirectory() as directory:
    d=Path(directory)
    def compose(repo,base,keys):
        env=dict(os.environ,GIT_INDEX_FILE=str(d/(repo+"-index")))
        def git(*args):return subprocess.check_output(["git","-C",str(source/repo),*args],env=env,text=True)
        git("read-tree",base)
        for k in keys:
            value=next(x.split("=",1)[1] for x in script if x.startswith(k+"="))
            for p in shlex.split(value[1:-1] if value.startswith("(") else value):
                git("apply","--cached","--whitespace=nowarn",str(root/p))
        tree=git("write-tree").strip()
        return lambda p:git("show",tree+":"+p)
    v=compose("vkd3d-proton","0959f0e49d67d28d02f3dcc529435dfbeefb5d1c",["vkd","vkdtelemetry","vkdmemory","vkdvram"])
    x=compose("dxvk","9e57fa0b2c5b495ba1c890017d659935e5f1df65",["dxvk"])
    text=v("libs/vkd3d/device.c")
    a=text.index("static inline D3D12_CPU_DESCRIPTOR_HANDLE d3d12_advance_cpu_descriptor_handle(")
    b=text.index("static inline void d3d12_device_copy_descriptors_cbv_srv_uav_sampler",a)
    advance=text[a:b]
    a=text.index("static inline void d3d12_device_copy_descriptors(")
    b=text.index("static void STDMETHODCALLTYPE d3d12_device_CopyDescriptors(",a)
    copy=text[a:b]
    variants=re.findall(r'static void STDMETHODCALLTYPE d3d12_device_CopyDescriptorsSimple_[a-z0-9_]+\([^{}]+?\n\{(.*?)(?=\n\})',text,re.S)
    assert len(variants)==9 and all("if (!descriptor_count)\n        return;" in b for b in variants)
    text=x("src/dxvk/dxvk_descriptor_worker.cpp")
    a=text.index("    std::fill_n(block.descriptors.begin()")
    b=text.index("\n  }",a)
    reset=text[a:b]
    fixture=r'''
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>
#include <cstddef>
using UINT=unsigned;
using SIZE_T=size_t;
struct D3D12_CPU_DESCRIPTOR_HANDLE { size_t ptr; };
enum D3D12_DESCRIPTOR_HEAP_TYPE { D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV, D3D12_DESCRIPTOR_HEAP_TYPE_SAMPLER, D3D12_DESCRIPTOR_HEAP_TYPE_RTV, D3D12_DESCRIPTOR_HEAP_TYPE_DSV };
struct d3d12_device {};
unsigned d3d12_device_get_descriptor_handle_increment_size(d3d12_device*,D3D12_DESCRIPTOR_HEAP_TYPE){return 8;}
using std::min;
#define ERR(...) std::abort()
std::vector<std::pair<size_t,size_t>> copies;
void record(size_t dst,size_t src,unsigned n){
    assert(n>0 && dst && src);
    for(unsigned i=0;i<n;i++)copies.emplace_back(dst+8*i,src+8*i);
}
void d3d12_desc_copy(size_t dst,size_t src,unsigned n,D3D12_DESCRIPTOR_HEAP_TYPE,d3d12_device*){record(dst,src,n);}
size_t d3d12_rtv_desc_from_cpu_handle(D3D12_CPU_DESCRIPTOR_HANDLE h){return h.ptr;}
void d3d12_rtv_desc_copy(size_t dst,size_t src,unsigned n){record(dst,src,n);}
'''+advance+copy+r'''
struct DxvkDescriptorCopyBuffer {uint64_t gpuAddress=0;uint32_t size=0;uint16_t indexInSet=0,descriptorType=0;};
struct DxvkDescriptorCopyRange {const void* layout=nullptr;void* descriptorMemory=nullptr;uint32_t descriptorCount=0,bufferCount=0;};
struct Block {
    size_t descriptorCount=0,bufferCount=0,rangeCount=0;
    std::array<const int*,4096> descriptors{};
    std::array<DxvkDescriptorCopyBuffer,4096> buffers{};
    std::array<DxvkDescriptorCopyRange,256> ranges{};
};
void resetBlock(Block& block){
'''+reset+r'''
}
int main(){
    std::mt19937 rng(10400);
    d3d12_device device;
    for(unsigned i=0;i<20000;i++){
        std::vector<D3D12_CPU_DESCRIPTOR_HANDLE> dh,sh;
        std::vector<unsigned> ds,ss;
        std::vector<size_t> dflat,sflat;
        unsigned nd=rng()%16,ns=rng()%16;
        bool implicitD=(rng()%4==0),implicitS=(rng()%4==0);
        for(unsigned j=0;j<nd;j++){
            unsigned n=implicitD?1:rng()%8;size_t p=n?0x1000+j*128:0;
            dh.push_back({p});ds.push_back(n);
            for(unsigned k=0;k<n;k++)dflat.push_back(p+k*8);
        }
        for(unsigned j=0;j<ns;j++){
            unsigned n=implicitS?1:rng()%8;size_t p=n?0x10000+j*128:0;
            sh.push_back({p});ss.push_back(n);
            for(unsigned k=0;k<n;k++)sflat.push_back(p+k*8);
        }
        copies.clear();
        d3d12_device_copy_descriptors(&device,nd,dh.data(),implicitD?nullptr:ds.data(),ns,sh.data(),implicitS?nullptr:ss.data(),D3D12_DESCRIPTOR_HEAP_TYPE(i%4));
        assert(copies.size()==std::min(dflat.size(),sflat.size()));
        for(size_t j=0;j<copies.size();j++)assert(copies[j]==std::make_pair(dflat[j],sflat[j]));
    }
    if(sizeof(size_t)==8)assert(d3d12_advance_cpu_descriptor_handle({1},256,1u<<24).ptr==4294967297ull);
    puts("PASS 20000 descriptor-range cases, 4 heap types, null sizes and wide offsets");
    Block block;
    int sentinel=42;
    uint64_t touched=0,full=0;
    for(unsigned i=0;i<10000;i++){
        block.descriptorCount=rng()%4097;
        block.bufferCount=rng()%(block.descriptorCount+1);
        block.rangeCount=rng()%257;
        std::fill_n(block.descriptors.begin(),block.descriptorCount,&sentinel);
        std::fill_n(block.buffers.begin(),block.bufferCount,DxvkDescriptorCopyBuffer{123,32,1,2});
        std::fill_n(block.ranges.begin(),block.rangeCount,DxvkDescriptorCopyRange{&sentinel,&sentinel,2,1});
        touched+=block.descriptorCount*sizeof(block.descriptors[0])+block.bufferCount*sizeof(block.buffers[0])+block.rangeCount*sizeof(block.ranges[0]);
        full+=sizeof(block.descriptors)+sizeof(block.buffers)+sizeof(block.ranges);
        resetBlock(block);
        assert(!block.descriptorCount&&!block.bufferCount&&!block.rangeCount);
        for(auto p:block.descriptors)assert(!p);
        for(auto b:block.buffers)assert(!b.gpuAddress&&!b.size&&!b.indexInSet&&!b.descriptorType);
        for(auto r:block.ranges)assert(!r.layout&&!r.descriptorMemory&&!r.descriptorCount&&!r.bufferCount);
    }
    printf("PASS 10000 block reuses; %llu vs %llu logical array bytes cleared\n",(unsigned long long)touched,(unsigned long long)full);
}
'''
    (d/"test.cpp").write_text(fixture)
    subprocess.run([os.environ.get("CXX","g++"),"-std=c++17","-O2","-Wall","-Wextra","-Werror",str(d/"test.cpp"),"-o",str(d/"test")],check=True)
    subprocess.run([str(d/"test")],check=True,timeout=30)
