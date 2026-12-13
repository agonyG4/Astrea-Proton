"""Exercise actual transfer overlap and scratch allocation with boundary values."""
import os, subprocess, tempfile, shlex
from pathlib import Path
root=Path(__file__).resolve().parents[2]
source=Path(os.environ.get("ASTREA_SOURCE_ROOT",root))
script=(root/"scripts/astrea-patches.sh").read_text().splitlines()
with tempfile.TemporaryDirectory() as directory:
    d=Path(directory)
    env=dict(os.environ,GIT_INDEX_FILE=str(d/"index"))
    def git(*args):
        return subprocess.check_output(["git","-C",str(source/"vkd3d-proton"),*args],env=env,text=True)
    git("read-tree","0959f0e49d67d28d02f3dcc529435dfbeefb5d1c")
    for k in ["vkd","vkdtelemetry","vkdmemory","vkdvram"]:
        value=next(x.split("=",1)[1] for x in script if x.startswith(k+"="))
        for p in shlex.split(value[1:-1] if value.startswith("(") else value):
            git("apply","--cached","--whitespace=nowarn",str(root/p))
    tree=git("write-tree").strip()
    def extract(path,a,b):
        s=git("show",tree+":"+path)
        start=s.index(a)
        return s[start:s.index(b,start)]
    overlap=extract("libs/vkd3d/memory.c","static bool astrea_transfer_buffer_overlaps(","static bool vkd3d_memory_transfer_queue_transfer_overlaps(")
    scratch=extract("libs/vkd3d/command.c","bool d3d12_command_allocator_allocate_scratch_memory(","static struct vkd3d_query_pool *d3d12_command_allocator_get_active_query_pool_from_type_index(")
    cmd=git("show",tree+":libs/vkd3d/command.c")
    assert cmd.count("(VkDeviceSize)max_command_count * signature->state_template.dgc.stride")==3
    assert "FAILED(hr = d3d12_command_allocator_allocate_scratch_memory" not in cmd
    header=git("show","0959f0e49d67d28d02f3dcc529435dfbeefb5d1c:include/private/vkd3d_common.h")
    align=header[header.index("static inline uint64_t align64("):header.index("static inline size_t align(")]
    fixture=r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <algorithm>
#include <cstddef>
using VkDeviceSize=uint64_t;
using VkDeviceAddress=uint64_t;
using VkBuffer=uint64_t;
enum vkd3d_scratch_pool_kind { STORAGE };
struct vkd3d_scratch_buffer {
    struct {
        struct { uint32_t vk_memory_type; } device_allocation;
        struct { uint64_t size,vk_buffer,va; } resource;
        uint64_t offset;
        void* cpu_address;
    } allocation;
    uint64_t offset;
};
struct d3d12_command_allocator_scratch_pool {
    vkd3d_scratch_buffer* scratch_buffers;
    size_t scratch_buffers_size,scratch_buffer_count;
};
struct d3d12_command_allocator {
    d3d12_command_allocator_scratch_pool scratch_pools[1];
    void* device;
};
struct vkd3d_scratch_allocation {uint64_t buffer,offset,va;void* host_ptr;};
#define ERR(...) ((void)0)
#define FAILED(hr) ((hr)<0)
bool vkd3d_array_reserve(void**,size_t*,size_t,size_t){return false;}
int d3d12_device_get_scratch_buffer(void*,vkd3d_scratch_pool_kind,uint64_t,uint32_t,vkd3d_scratch_buffer*){return -1;}
void* void_ptr_offset(void* p,uint64_t o){return static_cast<char*>(p)+o;}
'''+align+overlap+scratch+r'''
int main(){
    std::mt19937_64 rng(3060);
    for(unsigned i=0;i<500000;i++){
        uint64_t a=rng(),b=rng(),as=rng(),bs=rng();
        if(i%4==0){b=a;as=i%32;bs=i%17;}
        if(i%4==1){a=UINT64_MAX-i%64;b=UINT64_MAX-i%41;}
        using wide=unsigned __int128;
        bool expected=as&&bs&&wide(a)+as>b&&wide(b)+bs>a;
        assert(astrea_transfer_buffer_overlaps(a,as,b,bs)==expected);
    }
    puts("PASS 500000 overlap cases including endpoint overflow");
    for(unsigned i=0;i<100000;i++){
        uint64_t cap=rng(),offset=rng(),size=rng(),alignment=1ull<<(rng()%64);
        if(i%3==0){cap=8192;offset=rng()%8193;size=rng()%8193;alignment=1ull<<(rng()%12);}
        if(i%5==0)alignment=0;
        if(i%7==0)alignment=3;
        vkd3d_scratch_buffer block{};
        block.allocation.resource={cap,1,0};
        block.offset=offset;
        d3d12_command_allocator allocator{{{&block,1,1}},nullptr};
        vkd3d_scratch_allocation out{};
        using wide=unsigned __int128;
        bool expected=false;
        wide end=0;
        if(alignment&&!(alignment&(alignment-1))){
            wide a=alignment;
            wide start=(wide(offset)+a-1)&~(a-1);
            wide length=(wide(size)+a-1)&~(a-1);
            end=start+length;
            expected=end<=cap;
        }
        bool ok=d3d12_command_allocator_allocate_scratch_memory(&allocator,STORAGE,size,alignment,1,&out);
        assert(ok==expected);
        if(ok)assert(block.offset==end);
        else assert(block.offset==offset);
    }
    puts("PASS 100000 scratch reuse and rejected-allocation cases");
}
'''
    (d/"test.cpp").write_text(fixture)
    subprocess.run([os.environ.get("CXX","g++"),"-std=c++17","-O2","-Wall","-Wextra","-Werror","-fsanitize=undefined",str(d/"test.cpp"),"-o",str(d/"test")],check=True)
    subprocess.run([str(d/"test")],check=True,timeout=30)
