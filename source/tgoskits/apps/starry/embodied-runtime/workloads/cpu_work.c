#define _GNU_SOURCE
#include "cpu_work.h"
#include <errno.h>
#include <stdio.h>
#include <time.h>

static int read_clock(clockid_t clock, uint64_t *value)
{
    struct timespec ts;
    if (clock_gettime(clock, &ts)) {
        perror(clock == CLOCK_THREAD_CPUTIME_ID ? "cpu-work: CPU clock" : "cpu-work: wall clock");
        return -1;
    }
    if (ts.tv_sec < 0 || ts.tv_nsec < 0 || ts.tv_nsec >= 1000000000L ||
        (uint64_t)ts.tv_sec > (UINT64_MAX - (uint64_t)ts.tv_nsec) / UINT64_C(1000000000)) {
        errno = EOVERFLOW;
        return -1;
    }
    *value = (uint64_t)ts.tv_sec * UINT64_C(1000000000) + (uint64_t)ts.tv_nsec;
    return 0;
}

int wl_run_cpu(const struct wl_cpu_budget *b, struct wl_cpu_result *r)
{
    if (!b->target_ns || b->target_ns > UINT64_C(1000000000) || (b->memory_bytes && !b->memory)) {
        errno = EINVAL;
        return -1;
    }
    uint64_t begin_cpu, begin_wall, cpu, wall;
    if (read_clock(CLOCK_THREAD_CPUTIME_ID, &begin_cpu) || read_clock(CLOCK_MONOTONIC, &begin_wall))
        return -1;
    uint64_t allowance = b->target_ns * UINT64_C(100) + UINT64_C(1000000000);
    uint64_t deadline = begin_wall > UINT64_MAX - allowance ? UINT64_MAX : begin_wall + allowance;
    if (b->deadline_ns && b->deadline_ns < deadline)
        deadline = b->deadline_ns;
    if (begin_wall >= deadline) {
        errno = ETIMEDOUT;
        return -1;
    }
    volatile uint64_t state = r->checksum;
    unsigned polls = 0;
    for (;;) {
        int stopped = (b->stop && atomic_load_explicit(b->stop, memory_order_acquire)) ||
                      (b->signal_stop && *b->signal_stop);
        if (!stopped) {
            /* Small chunks reduce end-of-budget overshoot; CPU sampling costs count. */
            for (unsigned i = 0; i < 32; ++i)
                state = state * UINT64_C(6364136223846793005) + 1;
            if (b->memory_bytes) {
                size_t index = (size_t)(state % b->memory_bytes);
                b->memory[index] ^= (unsigned char)state;
            }
        }
        if (read_clock(CLOCK_THREAD_CPUTIME_ID, &cpu))
            return -1;
        if (cpu < begin_cpu) {
            errno = EIO;
            return -1;
        }
        uint64_t elapsed = cpu - begin_cpu;
        if (stopped || elapsed >= b->target_ns || (++polls & 31u) == 0) {
            if (read_clock(CLOCK_MONOTONIC, &wall))
                return -1;
            if (wall < begin_wall || wall >= deadline) {
                errno = ETIMEDOUT;
                return -1;
            }
        }
        if (stopped || elapsed >= b->target_ns) {
            r->elapsed_ns = elapsed;
            r->checksum = state;
            return stopped ? 1 : 0;
        }
    }
}
