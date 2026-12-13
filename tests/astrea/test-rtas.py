"""Test extracted RTAS scratch tracker against linear reference and OOM."""
import os, subprocess, tempfile, shlex
from pathlib import Path
root=Path(__file__).resolve().parents[2]
source=Path(os.environ.get("ASTREA_SOURCE_ROOT",root))
with tempfile.TemporaryDirectory() as directory:
    d=Path(directory)
    env=dict(os.environ,GIT_INDEX_FILE=str(d/"index"))
    def git(*args):
        return subprocess.check_output(["git","-C",str(source/"vkd3d-proton"),*args],env=env,text=True)
    git("read-tree","0959f0e49d67d28d02f3dcc529435dfbeefb5d1c")
    lines=(root/"scripts/astrea-patches.sh").read_text().splitlines()
    for k in ["vkd","vkdtelemetry","vkdmemory","vkdvram"]:
        value=next(x.split("=",1)[1] for x in lines if x.startswith(k+"="))
        for p in shlex.split(value[1:-1] if value.startswith("(") else value):
            git("apply","--cached","--whitespace=nowarn",str(root/p))
    tree=git("write-tree").strip()
    text=git("show",tree+":libs/vkd3d/command.c")
    a=text.index("enum astrea_rtas_scratch_result\n")
    b=text.index("static bool d3d12_command_list_allocate_rtas_build_info(",a)
    tracker=text[a:b]
    fixture=r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <random>
#include <algorithm>
using VkDeviceAddress=uint64_t;
using VkDeviceSize=uint64_t;
struct Range {uint64_t va_start,va_end;};
struct Build {uint32_t geometryCount;};
struct d3d12_rtas_batch_state {
    Range* scratch_usage=nullptr;
    size_t scratch_usage_count=0,scratch_usage_size=0;
    Build* build_infos=nullptr;
    size_t build_info_count=0,geometry_info_count=0;
};
struct d3d12_command_list {d3d12_rtas_batch_state rtas_batch; size_t flushed=0;};
bool fail_reserve=false;
#define WARN(...) ((void)0)
bool vkd3d_array_reserve(void** p,size_t* capacity,size_t n,size_t size){
    if(fail_reserve)return false;
    if(n<=*capacity)return true;
    size_t cap=std::max(n,*capacity*2);
    void* ptr=std::realloc(*p,cap*size);
    if(!ptr)return false;
    *p=ptr;*capacity=cap;return true;
}
void d3d12_command_list_flush_rtas_batch(d3d12_command_list* list){
    auto& b=list->rtas_batch;
    size_t count=0;
    for(size_t i=0;i<b.build_info_count;i++)count+=b.build_infos[i].geometryCount;
    assert(count==b.geometry_info_count);
    list->flushed++;
    b.build_info_count=b.geometry_info_count=b.scratch_usage_count=0;
}
'''+tracker+r'''
int main(){
    d3d12_command_list list;
    auto& b=list.rtas_batch;
    std::vector<Build> builds(8192);
    b.build_infos=builds.data();
    std::mt19937_64 rng(3060);
    std::vector<Range> reference;
    size_t overlaps=0, errors=0;
    for(unsigned i=0;i<250000;i++){
        uint64_t start=rng()%262144,size=rng()%64;
        if(i%200==0){start=UINT64_MAX-4;size=8;}
        fail_reserve=(i%127==0);
        if(b.build_info_count==builds.size()){
            d3d12_command_list_flush_rtas_batch(&list);reference.clear();
        }
        uint32_t geom=1+rng()%8;
        b.build_infos[b.build_info_count++]={geom};
        b.geometry_info_count+=geom;
        bool overflow=size>UINT64_MAX-start;
        bool hazard=false;
        if(!overflow&&size)
            for(auto r:reference)if(start<r.va_end&&r.va_start<start+size)hazard=true;
        auto expected=overflow?ASTREA_RTAS_SCRATCH_ERROR:hazard?ASTREA_RTAS_SCRATCH_RESTART:
            (size&&fail_reserve)?ASTREA_RTAS_SCRATCH_ERROR:ASTREA_RTAS_SCRATCH_OK;
        auto result=d3d12_command_list_register_rtas_scratch_range(&list,start,size);
        assert(result==expected);
        if(result==ASTREA_RTAS_SCRATCH_ERROR){
            --b.build_info_count;b.geometry_info_count-=geom;++errors;
        }else if(result==ASTREA_RTAS_SCRATCH_RESTART){
            reference.clear();++overlaps;
        }else if(size)reference.push_back({start,start+size});
        assert(b.scratch_usage_count==reference.size());
        for(size_t j=1;j<b.scratch_usage_count;j++)assert(b.scratch_usage[j-1].va_end<=b.scratch_usage[j].va_start);
    }
    d3d12_command_list_flush_rtas_batch(&list);
    fail_reserve=false;
    for(unsigned i=0;i<4096;i++){
        b.build_infos[b.build_info_count++]={1};++b.geometry_info_count;
        assert(d3d12_command_list_register_rtas_scratch_range(&list,i*64,64)==ASTREA_RTAS_SCRATCH_OK);
    }
    assert(b.scratch_usage_count==4096);
    std::free(b.scratch_usage);
    printf("PASS 250000 randomized scratch cases, %zu overlaps, %zu errors; 4096 monotonic ranges\n",overlaps,errors);
}
'''
    (d/"test.cpp").write_text(fixture)
    subprocess.run([os.environ.get("CXX","g++"),"-std=c++17","-O2","-Wall","-Wextra","-Werror","-fsanitize=undefined",str(d/"test.cpp"),"-o",str(d/"test")],check=True)
    subprocess.run([str(d/"test")],check=True,timeout=30)
