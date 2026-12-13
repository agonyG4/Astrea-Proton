"""Native tests of extracted VKD3D FIFO and DXVK signal tracker."""
import os, subprocess, tempfile, shlex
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
    text=v("libs/vkd3d/command.c")
    a=text.index("void d3d12_command_queue_add_submission_locked(")
    enqueue=text[a:text.index("\nstatic void d3d12_command_queue_add_submission(",a)]
    a=text.index("        submission = queue->submissions[queue->submissions_head];")
    pop=text[a:text.index("\n        pthread_mutex_unlock",a)]
    a=text.index("            queue->queue_drain_count++;")
    drain=text[a:text.index("\n            pthread_mutex_unlock",a)]
    text=x("src/dxvk/dxvk_signal.cpp")
    a=text.index("  void DxvkSignalTracker::add(")
    signal=text[a:text.index("\n  void DxvkSignalTracker::reset()",a)]
    mem=subprocess.check_output(["git","-C",str(source/"vkd3d-proton"),"show","0959f0e49d67d28d02f3dcc529435dfbeefb5d1c:libs/vkd3d-common/memory.c"],text=True)
    reserve=mem[mem.index("bool vkd3d_array_reserve("):]
    fixture=r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <vector>
#include <random>
#include <thread>
#include <pthread.h>
struct d3d12_command_queue_submission { uint64_t id; uint64_t payload[7]; };
struct d3d12_command_queue {
    d3d12_command_queue_submission* submissions=nullptr;
    size_t submissions_head=0,submissions_count=0,submissions_size=0;
    unsigned inflight_submissions=0;
    uint64_t drain_count=0,queue_drain_count=0;
    pthread_cond_t queue_cond=PTHREAD_COND_INITIALIZER;
    pthread_mutex_t queue_lock=PTHREAD_MUTEX_INITIALIZER;
};
#define ERR(...) std::fprintf(stderr,__VA_ARGS__)
#define vkd3d_memory_order_relaxed 0
void vkd3d_atomic_uint32_increment(unsigned* value,int){++*value;}
#define vkd3d_realloc std::realloc
#define max(a,b) ((a)>(b)?(a):(b))
'''+reserve+r'''
#undef max
'''+enqueue+r'''
d3d12_command_queue_submission dequeue(d3d12_command_queue* queue){
    assert(queue->submissions_count);
    d3d12_command_queue_submission submission;
'''+pop+r'''
    --queue->inflight_submissions;
    return submission;
}
void complete_drain(d3d12_command_queue* queue){
'''+drain+r'''
}
void cleanup(d3d12_command_queue& q){
    std::free(q.submissions);
    pthread_cond_destroy(&q.queue_cond);
    pthread_mutex_destroy(&q.queue_lock);
}
template<class T> using Rc=T*;
namespace sync {
struct Signal{
    std::vector<uint64_t> values;
    void signal(uint64_t value){
        assert(values.empty()||value>=values.back());
        values.push_back(value);
    }
};
}
struct DxvkSignalTracker{
    std::vector<std::pair<Rc<sync::Signal>,uint64_t>> m_signals;
    void add(const Rc<sync::Signal>&,uint64_t);
    void notify();
};
'''+signal+r'''
void concurrent(){
    d3d12_command_queue q;
    std::vector<unsigned> seen(40000);
    std::vector<uint64_t> expected;
    uint64_t consumed=0;
    std::thread consumer([&]{
        for(;;){
            pthread_mutex_lock(&q.queue_lock);
            while(!q.submissions_count)pthread_cond_wait(&q.queue_cond,&q.queue_lock);
            auto sub=dequeue(&q);
            assert(consumed<expected.size() && expected[consumed++]==sub.id);
            if(!sub.id)complete_drain(&q);
            pthread_mutex_unlock(&q.queue_lock);
            if(sub.id==UINT64_MAX)break;
            if(sub.id)++seen.at(sub.id-1);
        }
    });
    std::vector<std::thread> producers;
    for(unsigned t=0;t<4;t++)producers.emplace_back([&,t]{
        for(unsigned i=t;i<40000;i+=4){
            pthread_mutex_lock(&q.queue_lock);
            d3d12_command_queue_submission sub{};
            sub.id=i+1;
            expected.push_back(sub.id);
            d3d12_command_queue_add_submission_locked(&q,&sub);
            if(i%100<4){
                sub.id=0;
                auto ticket=++q.drain_count;
                expected.push_back(0);
                d3d12_command_queue_add_submission_locked(&q,&sub);
                while(q.queue_drain_count<ticket)pthread_cond_wait(&q.queue_cond,&q.queue_lock);
            }
            pthread_mutex_unlock(&q.queue_lock);
        }
    });
    for(auto& p:producers)p.join();
    pthread_mutex_lock(&q.queue_lock);
    d3d12_command_queue_submission stop{};
    stop.id=UINT64_MAX;
    expected.push_back(stop.id);
    d3d12_command_queue_add_submission_locked(&q,&stop);
    pthread_mutex_unlock(&q.queue_lock);
    consumer.join();
    for(auto n:seen)assert(n==1);
    assert(consumed==expected.size());
    assert(q.drain_count==1600 && q.queue_drain_count==1600);
    assert(!q.submissions_count && !q.inflight_submissions);
    cleanup(q);
    puts("PASS 40000 concurrent entries and 1600 drain tickets");
}
int main(){
    d3d12_command_queue q;
    std::deque<uint64_t> ref;
    std::mt19937 rng(10400);
    uint64_t id=0,operations=0,growths=0,moved=0,old_moved=0;
    auto push=[&]{
        d3d12_command_queue_submission sub{};
        sub.id=++id;sub.payload[0]=id^0xabcdef;
        auto cap=q.submissions_size,head=q.submissions_head;
        d3d12_command_queue_add_submission_locked(&q,&sub);
        ref.push_back(id);
        if(q.submissions_size!=cap){growths++;moved+=head;}
        operations++;
    };
    auto pull=[&]{
        auto sub=dequeue(&q);
        assert(sub.id==ref.front() && sub.payload[0]==(sub.id^0xabcdef));
        ref.pop_front();old_moved+=ref.size();operations++;
    };
    for(unsigned i=0;i<1000000;i++){
        if(ref.empty()||(ref.size()<4096&&(rng()%100)<52))push();
        else pull();
        assert(q.submissions_count==ref.size());
        assert(q.inflight_submissions==ref.size());
        assert(!q.submissions_size||!(q.submissions_size&(q.submissions_size-1)));
    }
    while(!ref.empty())pull();
    assert(!q.submissions_head && !q.inflight_submissions && moved>0);
    cleanup(q);
    printf("PASS %llu ring operations, %llu growths, %llu explicit copies vs %llu legacy dequeue copies\n",
        (unsigned long long)operations,(unsigned long long)growths,
        (unsigned long long)moved,(unsigned long long)old_moved);
    sync::Signal a,b;
    DxvkSignalTracker tracker;
    for(unsigned i=0;i<10000;i++){tracker.add(&a,i);tracker.add(&b,10000-i);}
    assert(tracker.m_signals.size()==2);
    tracker.notify();
    assert(a.values==std::vector<uint64_t>{9999} && b.values==std::vector<uint64_t>{10000});
    puts("PASS 20000 signal additions reduced to two monotonic notifications");
    for(unsigned i=0;i<3;i++)concurrent();
}
'''
    (d/"test.cpp").write_text(fixture)
    subprocess.run([os.environ.get("CXX","g++"),"-std=c++17","-O2","-Wall","-Wextra","-Werror","-pthread",str(d/"test.cpp"),"-o",str(d/"test")],check=True)
    subprocess.run([str(d/"test")],check=True,timeout=30)
