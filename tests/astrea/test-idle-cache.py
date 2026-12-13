"""Compile the actual FreeList implementation from the composed DXVK patch."""
import os
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[2]
source=Path(os.environ.get("ASTREA_SOURCE_ROOT",root))
with tempfile.TemporaryDirectory() as directory:
    d=Path(directory)
    env=dict(os.environ,GIT_INDEX_FILE=str(d/"index"))
    def git(*args):
        return subprocess.check_output(["git","-C",str(source/"dxvk"),*args],env=env,text=True)
    git("read-tree","9e57fa0b2c5b495ba1c890017d659935e5f1df65")
    for p in [root/"patches/astrea/ge/dxvk/dxvk-preserve-swapchain-on-acquire-backpressure.patch",
              *sorted((root/"patches/astrea/cpu").glob("*.patch")),
              root/"patches/astrea/telemetry/0001-dxvk-counter-snapshots.patch",
              root/"patches/astrea/telemetry/0003-dxvk-memory-budget.patch",
              *sorted((root/"patches/astrea/vram").glob("*dxvk*.patch")),
              root/"patches/astrea/ram/0001-dxvk-reclaim-idle-partial-cache.patch"]:
        git("apply","--cached","--whitespace=nowarn",str(p))
    tree=git("write-tree").strip()
    text=git("show",tree+":src/dxvk/dxvk_memory.h")
    start=text.index("    struct FreeList {",text.index("class DxvkSharedAllocationCache"))
    end=text.index("    struct List {",start)
    fixture="""#include <chrono>
#include <cstdint>
#include <cassert>
#include <utility>
using high_resolution_clock=std::chrono::steady_clock;
struct DxvkResourceAllocation { int id; };
"""+text[start:end]+"""
int main() {
  using std::chrono::seconds;
  using std::chrono::milliseconds;
  auto t=high_resolution_clock::time_point(seconds(10));
  DxvkResourceAllocation a{1}, b{2};
  FreeList l;
  l.capacity=8;
  assert(!l.detachIdle(t));
  l.head=&a;l.size=1;
  assert(!l.detachIdle(t));
  assert(!l.detachIdle(t+milliseconds(1999)));
  assert(l.head==&a && l.size==1);
  l.head=&b;l.size=2;l.idleSince={};
  assert(!l.detachIdle(t+seconds(2)));
  assert(!l.detachIdle(t+seconds(3)));
  assert(l.detachIdle(t+seconds(4))==&b);
  assert(!l.head && l.size==0 && l.capacity==8);
  assert(!l.detachIdle(t+seconds(10)));
  l.head=&a;l.size=1;
  assert(!l.detachIdle(t+seconds(10)));
  assert(l.detachIdle(t+seconds(12))==&a);
}
"""
    (d/"test.cpp").write_text(fixture)
    subprocess.run([os.environ.get("CXX","g++"),"-std=c++17","-O2","-Wall","-Wextra","-Werror",str(d/"test.cpp"),"-o",str(d/"test")],check=True)
    subprocess.run([str(d/"test")],check=True)
    print("PASS idle partial cache state transitions")
