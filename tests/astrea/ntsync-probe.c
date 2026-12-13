/* Host kernel ABI smoke test using the exact pinned Wine header. */
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>
#include "ntsync_tmp.h"

static int device;
static uint64_t now_ns(void)
{
    struct timespec ts;
    assert(!clock_gettime(CLOCK_MONOTONIC, &ts));
    return (uint64_t)ts.tv_sec * 1000000000ull + ts.tv_nsec;
}

static int event_create(unsigned manual, unsigned signaled)
{
    struct ntsync_event_args args = {manual, signaled};
    int fd = ioctl(device, NTSYNC_IOC_CREATE_EVENT, &args);
    assert(fd >= 0);
    return fd;
}

static void event_set(int fd)
{
    uint32_t previous;
    assert(!ioctl(fd, NTSYNC_IOC_EVENT_SET, &previous));
}

static int wait_objects(int *fds, unsigned count, unsigned all, unsigned owner,
        uint64_t timeout_ns, unsigned *index)
{
    struct ntsync_wait_args args = {0};
    int rc;
    args.timeout = now_ns() + timeout_ns;
    args.objs = (uintptr_t)fds;
    args.count = count;
    args.owner = owner;
    args.index = ~0u;
    do { rc = ioctl(device, all ? NTSYNC_IOC_WAIT_ALL : NTSYNC_IOC_WAIT_ANY, &args); }
    while (rc < 0 && errno == EINTR);
    if (index) *index = args.index;
    return rc < 0 ? errno : 0;
}

static void wait_event(int fd)
{
    assert(!wait_objects(&fd, 1, 0, 1, 5000000000ull, NULL));
}

struct pingpong { int ping, pong; unsigned rounds; };
static void *worker(void *data)
{
    struct pingpong *p = data;
    for (unsigned i = 0; i < p->rounds; ++i)
    {
        wait_event(p->ping);
        event_set(p->pong);
    }
    return NULL;
}

int main(void)
{
    device = open("/dev/ntsync", O_RDONLY | O_CLOEXEC);
    if (device < 0)
    {
        perror("open /dev/ntsync");
        return 2;
    }

    int automatic = event_create(0, 0);
    int manual = event_create(1, 0);
    unsigned index;
    uint32_t previous;
    assert(wait_objects(&automatic, 1, 0, 1, 0, NULL) == ETIMEDOUT);
    event_set(automatic);
    wait_event(automatic);
    assert(wait_objects(&automatic, 1, 0, 1, 0, NULL) == ETIMEDOUT);
    event_set(manual);
    wait_event(manual);
    wait_event(manual);
    assert(!ioctl(manual, NTSYNC_IOC_EVENT_RESET, &previous));
    assert(wait_objects(&manual, 1, 0, 1, 0, NULL) == ETIMEDOUT);
    puts("PASS manual/automatic events and timeout");

    struct ntsync_sem_args sem_args = {0, 2};
    int sem = ioctl(device, NTSYNC_IOC_CREATE_SEM, &sem_args);
    assert(sem >= 0);
    uint32_t release = 2;
    assert(!ioctl(sem, NTSYNC_IOC_SEM_RELEASE, &release) && release == 0);
    assert(!wait_objects(&sem, 1, 0, 1, 0, NULL));
    assert(!wait_objects(&sem, 1, 0, 1, 0, NULL));
    assert(wait_objects(&sem, 1, 0, 1, 0, NULL) == ETIMEDOUT);
    puts("PASS semaphore count and consumption");

    int fds[] = {automatic, manual};
    event_set(automatic);
    assert(wait_objects(fds, 2, 1, 1, 0, NULL) == ETIMEDOUT);
    event_set(manual);
    assert(!wait_objects(fds, 2, 1, 1, 0, NULL));
    assert(wait_objects(&automatic, 1, 0, 1, 0, NULL) == ETIMEDOUT);
    assert(!wait_objects(fds, 2, 0, 1, 0, &index) && index == 1);
    puts("PASS WaitAll atomicity and WaitAny selection");

    struct ntsync_mutex_args mutex_args = {0, 0};
    int mutex = ioctl(device, NTSYNC_IOC_CREATE_MUTEX, &mutex_args);
    assert(mutex >= 0);
    assert(!wait_objects(&mutex, 1, 0, 11, 0, NULL));
    assert(!wait_objects(&mutex, 1, 0, 11, 0, NULL));
    assert(wait_objects(&mutex, 1, 0, 12, 0, NULL) == ETIMEDOUT);
    mutex_args.owner = 11;
    assert(!ioctl(mutex, NTSYNC_IOC_MUTEX_UNLOCK, &mutex_args));
    assert(!ioctl(mutex, NTSYNC_IOC_MUTEX_UNLOCK, &mutex_args));
    assert(!wait_objects(&mutex, 1, 0, 12, 0, NULL));
    uint32_t owner = 12;
    assert(!ioctl(mutex, NTSYNC_IOC_MUTEX_KILL, &owner));
    assert(wait_objects(&mutex, 1, 0, 13, 0, &index) == EOWNERDEAD && index == 0);
    mutex_args.owner = 13;
    assert(!ioctl(mutex, NTSYNC_IOC_MUTEX_UNLOCK, &mutex_args));
    puts("PASS recursive and abandoned mutex");

    struct pingpong p = {event_create(0, 0), event_create(0, 0), 10000};
    pthread_t thread;
    assert(!pthread_create(&thread, NULL, worker, &p));
    uint64_t start = now_ns();
    for (unsigned i = 0; i < p.rounds; ++i)
    {
        event_set(p.ping);
        wait_event(p.pong);
    }
    assert(!pthread_join(thread, NULL));
    printf("PASS %u cross-thread round trips (%.3f us/round trip, descriptive only)\n",
            p.rounds, (double)(now_ns()-start)/p.rounds/1000.0);
    close(p.ping); close(p.pong);
    close(mutex); close(sem); close(manual); close(automatic); close(device);
    return 0;
}
