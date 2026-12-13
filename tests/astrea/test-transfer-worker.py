"""Exercise actual patched transfer worker with mock resource and semaphore operations."""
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
        return subprocess.check_output(["git","-C",str(source/"vkd3d-proton"),*args],env=env,text=True)
    git("read-tree","0959f0e49d67d28d02f3dcc529435dfbeefb5d1c")
    for p in [*sorted((root/"patches/astrea/vram").glob("*vkd3d*.patch")),
              *sorted((root/"patches/astrea/ram").glob("*vkd3d*.patch"))]:
        git("apply","--cached","--whitespace=nowarn",str(p))
    tree=git("write-tree").strip()
    text=git("show",tree+":libs/vkd3d/memory.c")
    begin=text.index("static void *vkd3d_memory_transfer_queue_run_thread(")
    end=text.index("void vkd3d_memory_transfer_queue_cleanup(",begin)
    worker=text[begin:end]
    fixture=r'''#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#include <stdio.h>
#include <pthread.h>
#include <stdatomic.h>
#include <time.h>
typedef uint64_t UINT64;
struct d3d12_resource { atomic_uint refs; };
struct vkd3d_memory_transfer_tracked_resource {
    struct d3d12_resource *resource;
    UINT64 semaphore_value;
};
struct vkd3d_memory_transfer_queue {
    pthread_mutex_t mutex;
    pthread_cond_t cond;
    pthread_t thread;
    struct vkd3d_memory_transfer_tracked_resource *tracked_resources;
    size_t tracked_resource_size, tracked_resource_count;
    bool astrea_stop;
};
static atomic_uint released, acquired, frees, attempts;
static atomic_bool fail_alloc;
static void vkd3d_acquire_tracked_resource(struct d3d12_resource *r) {
    atomic_fetch_add(&r->refs,1);atomic_fetch_add(&acquired,1);
}
static void vkd3d_release_tracked_resource(struct d3d12_resource *r) {
    assert(atomic_fetch_sub(&r->refs,1)>0);atomic_fetch_add(&released,1);
}
static bool vkd3d_memory_transfer_queue_wait_semaphore(struct vkd3d_memory_transfer_queue *q, uint64_t value, uint64_t timeout) {
    (void)q;assert(value==1 && timeout==UINT64_MAX);return true;
}
static bool vkd3d_array_reserve(void **p,size_t *cap,size_t n,size_t size) {
    atomic_fetch_add(&attempts,1);
    if(n<=*cap)return true;
    if(atomic_load(&fail_alloc))return false;
    size_t c=*cap?*cap:4;while(c<n)c*=2;
    void *a=realloc(*p,c*size);assert(a);*p=a;*cap=c;return true;
}
static void vkd3d_free(void *p) {if(p)atomic_fetch_add(&frees,1);free(p);}
#define ERR(...) abort()
'''+worker+r'''
static struct d3d12_resource res;
static void batch(struct vkd3d_memory_transfer_queue *q,unsigned n) {
    pthread_mutex_lock(&q->mutex);
    for(unsigned i=0;i<n;i++)vkd3d_memory_transfer_queue_track_resource_locked(q,&res,1);
    pthread_mutex_unlock(&q->mutex);
}
static void wait_released(unsigned n) {
    struct timespec delay={0,1000000};
    for(unsigned i=0;atomic_load(&released)<n;i++){assert(i<10000);nanosleep(&delay,NULL);}
}
static void *producer(void *p) {
    for(unsigned i=0;i<2000;i++)batch(p,5);
    return NULL;
}
static void init(struct vkd3d_memory_transfer_queue *q) {
    *q=(struct vkd3d_memory_transfer_queue){0};
    assert(!pthread_mutex_init(&q->mutex,NULL));
    assert(!pthread_cond_init(&q->cond,NULL));
    assert(!pthread_create(&q->thread,NULL,vkd3d_memory_transfer_queue_run_thread,q));
}
static void stop(struct vkd3d_memory_transfer_queue *q) {
    unsigned before=atomic_load(&attempts);
    atomic_store(&fail_alloc,true);
    astrea_stop_transfer_worker(q);
    assert(!pthread_join(q->thread,NULL));
    assert(atomic_load(&attempts)==before);
    vkd3d_free(q->tracked_resources);
    assert(!pthread_cond_destroy(&q->cond));
    assert(!pthread_mutex_destroy(&q->mutex));
    atomic_store(&fail_alloc,false);
}
int main(void) {
    struct vkd3d_memory_transfer_queue q;
    init(&q);
    unsigned total=0;
    // Populate both alternating arrays above the reclamation threshold.
    for(unsigned i=0;i<2;i++){batch(&q,131072);total+=131072;wait_released(total);}
    for(unsigned i=0;i<16;i++){batch(&q,1);wait_released(++total);}
    // Observe reclamation before shutdown, not merely final cleanup.
    assert(atomic_load(&frees)>0);
    pthread_t producers[4];
    for(unsigned i=0;i<4;i++)assert(!pthread_create(&producers[i],NULL,producer,&q));
    for(unsigned i=0;i<4;i++)assert(!pthread_join(producers[i],NULL));
    total+=40000;
    stop(&q);
    assert(atomic_load(&released)==total && atomic_load(&acquired)==total);
    assert(!atomic_load(&res.refs));
    // Idle shutdown must also work with allocations unavailable.
    init(&q);stop(&q);
    printf("PASS %u resource entries, drain and idle shutdown, %u freed arrays\n",total,atomic_load(&frees));
}
'''
    (d/"test.c").write_text(fixture)
    subprocess.run([os.environ.get("CC","cc"),"-std=c11","-O2","-Wall","-Wextra","-Werror","-pthread",str(d/"test.c"),"-o",str(d/"test")],check=True)
    for _ in range(3):
        subprocess.run([str(d/"test")],check=True,timeout=30)
