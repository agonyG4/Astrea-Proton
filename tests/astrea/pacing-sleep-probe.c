/* Native Linux pacing experiment; not a benchmark of Wine's NtDelayExecution. */
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <errno.h>

enum { SAMPLES = 60, RUNS = 3 };
static uint64_t ns_now(clockid_t clock)
{
    struct timespec ts;
    if (clock_gettime(clock, &ts))
        exit(1);
    return (uint64_t)ts.tv_sec * 1000000000ull + ts.tv_nsec;
}
static void sleep_ns(uint64_t ns)
{
    struct timespec ts = { .tv_sec = ns / 1000000000ull, .tv_nsec = ns % 1000000000ull };
    while (nanosleep(&ts, &ts))
        if (errno != EINTR)
            exit(1);
}
static int cmp(const void *a, const void *b)
{
    uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b;
    return (x > y) - (x < y);
}
int main(void)
{
    const unsigned rates[] = {30, 60, 165};
    for (unsigned run = 0; run < RUNS; run++)
        for (unsigned r = 0; r < sizeof(rates) / sizeof(*rates); r++)
            for (unsigned j = 0; j < 2; j++)
            {
                unsigned mode = (j + run) % 2;
                uint64_t interval = 1000000000ull / rates[r];
                uint64_t late[SAMPLES], cpu = 0, elapsed = 0;
                unsigned misses = 0;
                for (unsigned i = 0; i < SAMPLES; i++)
                {
                    uint64_t cpu_start = ns_now(CLOCK_THREAD_CPUTIME_ID);
                    uint64_t start = ns_now(CLOCK_MONOTONIC);
                    uint64_t deadline = start + interval, now = start;
                    /* Baseline is VKD3D native threshold; candidate is fixed 500 us. */
                    uint64_t threshold = mode ? 500000 : 1000000 + interval / 6;
                    while (deadline > now && deadline - now > threshold)
                    {
                        sleep_ns(deadline - now - threshold);
                        now = ns_now(CLOCK_MONOTONIC);
                    }
                    while (now < deadline)
                        now = ns_now(CLOCK_MONOTONIC);
                    late[i] = now - deadline;
                    misses += late[i] > 250000;
                    elapsed += now - start;
                    cpu += ns_now(CLOCK_THREAD_CPUTIME_ID) - cpu_start;
                }
                qsort(late,SAMPLES,sizeof(*late),cmp);
                printf("run=%u fps=%u mode=%u cpu_pct=%.6f p50_us=%.3f p95_us=%.3f max_us=%.3f misses=%u\n",
                        run+1,rates[r],mode,100.0*(double)cpu/elapsed,late[SAMPLES/2]/1000.0,
                        late[(SAMPLES*95+99)/100-1]/1000.0,late[SAMPLES-1]/1000.0,misses);
                fflush(stdout);
            }
    return 0;
}
