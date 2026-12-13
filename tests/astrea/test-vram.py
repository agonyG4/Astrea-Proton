#!/usr/bin/env python3
"""Compile extracted candidate allocator functions against small test fixtures."""
import os
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[2]
source=Path(os.environ.get("ASTREA_SOURCE_ROOT",root))
def git(repo,*args,env=None):
    return subprocess.check_output(["git","-C",str(source/repo),*args],env=env,text=True)
def tree(repo,base,patches,index):
    env=dict(os.environ,GIT_INDEX_FILE=str(index))
    git(repo,"read-tree",base,env=env)
    for p in patches:
        git(repo,"apply","--cached","--whitespace=nowarn",str(root/p),env=env)
    return git(repo,"write-tree",env=env).strip()
def extract(text,start,end):
    a=text.index(start)
    b=text.index(end,a)
    return text[a:b]
with tempfile.TemporaryDirectory() as directory:
    d=Path(directory)
    dx=tree("dxvk","9e57fa0b2c5b495ba1c890017d659935e5f1df65",
        ["patches/astrea/ge/dxvk/dxvk-preserve-swapchain-on-acquire-backpressure.patch",
         *[str(p.relative_to(root)) for p in sorted((root/"patches/astrea/cpu").glob("*.patch"))],
         "patches/astrea/telemetry/0001-dxvk-counter-snapshots.patch",
         "patches/astrea/telemetry/0003-dxvk-memory-budget.patch",
         *[str(p.relative_to(root)) for p in sorted((root/"patches/astrea/vram").glob("*dxvk*.patch"))]],d/"dx-index")
    vk=tree("vkd3d-proton","0959f0e49d67d28d02f3dcc529435dfbeefb5d1c",
        [str(p.relative_to(root)) for p in sorted((root/"patches/astrea/vram").glob("*vkd3d*.patch"))],d/"vk-index")
    text=git("dxvk","show",dx+":src/dxvk/dxvk_memory.cpp")
    helper=extract(text,"  static constexpr bool astreaFitsBudget(","  DxvkDeviceMemory DxvkMemoryAllocator::allocateDeviceMemory(")
    (d/"budget.cpp").write_text("""#include <cstdint>
#include <cassert>
using VkDeviceSize = uint64_t;
"""+helper+"""
int main() {
    const auto m=UINT64_MAX;
    assert(astreaFitsBudget(0,0,0));
    assert(astreaFitsBudget(5,5,10));
    assert(!astreaFitsBudget(6,5,10));
    assert(!astreaFitsBudget(1,m,m));
    assert(astreaFitsBudget(m-1,1,m));
    assert(!astreaFitsBudget(m,1,m));
    assert(!astreaFitsBudget(0,m,m-1));
    for(uint64_t b=0;b<64;b++)
      for(uint64_t a=0;a<80;a++)
        for(uint64_t s=0;s<80;s++)
          assert(astreaFitsBudget(a,s,b)==(a+s<=b));
}
""")
    text=git("vkd3d-proton","show",vk+":libs/vkd3d/memory.c")
    retry=extract(text,"static bool astrea_chunk_retry_size(","static HRESULT vkd3d_memory_allocator_try_add_chunk(")
    allocate=extract(text,"static HRESULT vkd3d_memory_chunk_allocate_range(","static size_t vkd3d_memory_chunk_find_range(")
    # The actual selection, range splitting and coalescing code runs with
    # fixed-capacity mock metadata and no driver allocations.
    free=extract(text,"static size_t vkd3d_memory_chunk_find_range(","static bool vkd3d_memory_chunk_is_free(")
    (d/"range.c").write_text("""#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <assert.h>
#include <string.h>
typedef uint64_t VkDeviceSize;
typedef int HRESULT;
#define S_OK 0
#define E_OUTOFMEMORY (-1)
#define VKD3D_VA_BLOCK_SIZE (1ull<<21)
#define max(a,b) ((a)>(b)?(a):(b))
#define align(a,b) (((a)+(b)-1)&~((b)-1))
typedef struct { VkDeviceSize size,alignment; } VkMemoryRequirements;
struct vkd3d_memory_chunk;
struct vkd3d_memory_allocation { VkDeviceSize offset; struct {VkDeviceSize size;} resource; struct vkd3d_memory_chunk *chunk; };
struct vkd3d_memory_free_range {VkDeviceSize offset,length;};
struct vkd3d_memory_chunk {struct vkd3d_memory_allocation allocation; struct vkd3d_memory_free_range free_ranges[512]; size_t free_ranges_count;};
static void vkd3d_memory_allocation_slice(struct vkd3d_memory_allocation *a,const struct vkd3d_memory_allocation *b,VkDeviceSize o,VkDeviceSize s) {
  (void)b; a->offset=o; a->resource.size=s;
}
static void vkd3d_memory_chunk_insert_range(struct vkd3d_memory_chunk *c,size_t i,VkDeviceSize o,VkDeviceSize l) {
  assert(c->free_ranges_count<512 && i<=c->free_ranges_count);
  memmove(c->free_ranges+i+1,c->free_ranges+i,(c->free_ranges_count-i)*sizeof(*c->free_ranges));
  c->free_ranges[i]=(struct vkd3d_memory_free_range){o,l};c->free_ranges_count++;
}
static void vkd3d_memory_chunk_remove_range(struct vkd3d_memory_chunk *c,size_t i) {
  assert(i<c->free_ranges_count);
  memmove(c->free_ranges+i,c->free_ranges+i+1,(--c->free_ranges_count-i)*sizeof(*c->free_ranges));
}
"""+retry+allocate+free+"""
static uint32_t rnd=123456789;
static uint32_t next_random(void){rnd=rnd*1664525u+1013904223u;return rnd;}
static void stress(bool best){
  struct vkd3d_memory_chunk c={0};
  struct vkd3d_memory_allocation live[128]={0};
  c.allocation.resource.size=4096;
  vkd3d_memory_chunk_insert_range(&c,0,0,4096);
  for(unsigned i=0;i<100000;i++){
    unsigned k=(next_random()>>16)%128;
    if(live[k].resource.size){
      vkd3d_memory_chunk_free_range(&c,&live[k]);live[k].resource.size=0;
    }else{
      VkMemoryRequirements req={1+(next_random()>>16)%128,1u<<((next_random()>>16)%6)};
      if(vkd3d_memory_chunk_allocate_range(&c,&req,&live[k],best)==S_OK){
        assert(live[k].offset%req.alignment==0 && live[k].offset+req.size<=4096);
      }
    }
    unsigned char map[4096]={0};
    for(unsigned j=0;j<128;j++)
      for(uint64_t p=live[j].offset;p<live[j].offset+live[j].resource.size;p++){assert(p<4096&&!map[p]);map[p]=1;}
    for(size_t j=0;j<c.free_ranges_count;j++){
      if(j)assert(c.free_ranges[j-1].offset+c.free_ranges[j-1].length<c.free_ranges[j].offset);
      for(uint64_t p=c.free_ranges[j].offset;p<c.free_ranges[j].offset+c.free_ranges[j].length;p++){assert(p<4096&&!map[p]);map[p]=1;}
    }
    for(unsigned j=0;j<4096;j++)assert(map[j]);
  }
  for(unsigned k=0;k<128;k++)if(live[k].resource.size)vkd3d_memory_chunk_free_range(&c,&live[k]);
  assert(c.free_ranges_count==1 && c.free_ranges[0].offset==0 && c.free_ranges[0].length==4096);
}
int main(void){
  VkDeviceSize size=32ull<<20,next;
  unsigned count=0;
  while(astrea_chunk_retry_size(size,1,&next)){size=next;count++;}
  assert(count==4 && size==VKD3D_VA_BLOCK_SIZE);
  assert(!astrea_chunk_retry_size(8ull<<20,7ull<<20,&next));
  stress(false);stress(true);
  return 0;
}
""")
    for name,compiler,standard in [("budget.cpp",os.environ.get("CXX","g++"),"c++17"),("range.c",os.environ.get("CC","cc"),"c11")]:
        subprocess.run([compiler,"-std="+standard,"-O2","-Wall","-Wextra","-Werror",str(d/name),"-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],check=True,timeout=60)
        print("PASS",name,flush=True)
