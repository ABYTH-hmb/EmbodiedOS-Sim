#define _GNU_SOURCE
#include "vision.h"

#include <errno.h>
#include <inttypes.h>
#include <pthread.h>
#include <sched.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum {
    PERIOD_US = 10000,
    DEADLINE_US = 5000,
    MAX_AGE_US = 50000,
    SAMPLES = 200,
};

struct probe {
    unsigned vision_core;
    atomic_int observed_vision_core;
    atomic_bool stop;
    atomic_bool pause;
    atomic_uint_fast64_t latest;
    unsigned frames;
};

static uint64_t now_us(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) {
        perror("clock_gettime");
        exit(EXIT_FAILURE);
    }
    return (uint64_t)ts.tv_sec * UINT64_C(1000000) + (uint64_t)ts.tv_nsec / 1000;
}

static void wait_until(uint64_t deadline)
{
    for (;;) {
        uint64_t now = now_us();
        if (now >= deadline)
            return;
        uint64_t remaining = deadline - now;
        struct timespec delay = {
            .tv_sec = (time_t)(remaining / 1000000),
            .tv_nsec = (long)(remaining % 1000000) * 1000,
        };
        if (nanosleep(&delay, NULL) != 0 && errno != EINTR) {
            perror("nanosleep");
            exit(EXIT_FAILURE);
        }
    }
}

static void wait_until_absolute(uint64_t deadline)
{
    struct timespec target = {
        .tv_sec = (time_t)(deadline / 1000000),
        .tv_nsec = (long)(deadline % 1000000) * 1000,
    };
    int error;
    do {
        error = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &target, NULL);
    } while (error == EINTR);
    if (error != 0) {
        fprintf(stderr, "clock_nanosleep: %s\n", strerror(error));
        exit(EXIT_FAILURE);
    }
}

static bool pin_to(unsigned core)
{
    cpu_set_t mask;
    CPU_ZERO(&mask);
    CPU_SET(core, &mask);
    if (sched_setaffinity(0, sizeof(mask), &mask) == 0 && sched_getcpu() == (int)core)
        return true;
    perror("vision-control affinity");
    return false;
}

static void *vision_worker(void *arg)
{
    struct probe *probe = arg;
    bool pinned = pin_to(probe->vision_core);
    atomic_store(&probe->observed_vision_core, pinned ? sched_getcpu() : -2);
    if (!pinned)
        return NULL;

    uint8_t frame[EDGE_IMAGE_BYTES] = {0};
    for (int y = 40; y < 60; y++) {
        for (int x = 40; x < 60; x++)
            frame[(y * EDGE_IMAGE_WIDTH + x) * 3 + 1] = 120;
    }
    while (!atomic_load(&probe->stop)) {
        if (atomic_load(&probe->pause)) {
            wait_until(now_us() + 1000);
            continue;
        }
        uint64_t captured = now_us();
        struct edge_vision target = edge_find_target(frame);
        if (target.matches != 400 || sched_getcpu() != (int)probe->vision_core)
            break;
        /* Publish capture time and turn as one coherent, nonblocking snapshot. */
        atomic_store(&probe->latest, (captured << 16) | (uint16_t)target.turn_mrad);
        probe->frames++;
    }
    return NULL;
}

static int compare_u64(const void *left, const void *right)
{
    uint64_t a = *(const uint64_t *)left, b = *(const uint64_t *)right;
    return (a > b) - (a < b);
}

static bool run(unsigned vision_core, bool absolute, unsigned guard_us)
{
    struct probe probe = {.vision_core = vision_core};
    atomic_init(&probe.observed_vision_core, -1);
    if (!atomic_is_lock_free(&probe.latest)) {
        fputs("result snapshot is not lock-free\n", stderr);
        return false;
    }

    pthread_t thread;
    int rc = pthread_create(&thread, NULL, vision_worker, &probe);
    if (rc != 0) {
        fprintf(stderr, "pthread_create: %d\n", rc);
        return false;
    }

    uint64_t ready_by = now_us() + 1000000;
    while (atomic_load(&probe.latest) == 0 && atomic_load(&probe.observed_vision_core) != -2
           && now_us() < ready_by)
        wait_until(now_us() + 1000);

    uint64_t response[SAMPLES], wake[SAMPLES], work[SAMPLES];
    uint64_t worst_response = 0, worst_wake = 0, worst_work = 0;
    unsigned late = 0, healthy_stale = 0, stale = 0, turns = 0;
    bool correct_core = sched_getcpu() == 0;
    uint64_t next_release = now_us() + PERIOD_US;
    for (unsigned i = 0; i < SAMPLES; i++, next_release += PERIOD_US) {
        if (i == SAMPLES - 20)
            atomic_store(&probe.pause, true);
        if (absolute)
            wait_until_absolute(next_release - guard_us);
        else
            wait_until(next_release);
        if (guard_us)
            while (now_us() < next_release) {
                /* Keep this vCPU available for the final part of the release window. */
            }
        uint64_t awake = now_us();
        uint64_t snapshot = atomic_load(&probe.latest);
        uint64_t read_at = now_us();
        uint64_t capture = snapshot >> 16;
        int16_t turn = 0;
        if (capture && read_at - capture <= MAX_AGE_US)
            turn = (int16_t)snapshot;
        if (turn == 0) {
            if (i < SAMPLES - 20)
                healthy_stale++;
            else
                stale++;
        } else {
            turns++;
        }
        uint64_t finished = now_us();
        wake[i] = awake > next_release ? awake - next_release : 0;
        work[i] = finished - awake;
        response[i] = finished > next_release ? finished - next_release : 0;
        if (response[i] > worst_response) {
            worst_response = response[i];
            worst_wake = wake[i];
            worst_work = work[i];
        }
        late += response[i] > DEADLINE_US;
        correct_core = correct_core && sched_getcpu() == 0;
    }
    atomic_store(&probe.stop, true);
    rc = pthread_join(thread, NULL);
    if (rc != 0) {
        fprintf(stderr, "pthread_join: %d\n", rc);
        exit(EXIT_FAILURE);
    }

    qsort(response, SAMPLES, sizeof(response[0]), compare_u64);
    qsort(wake, SAMPLES, sizeof(wake[0]), compare_u64);
    qsort(work, SAMPLES, sizeof(work[0]), compare_u64);
    const size_t p99 = SAMPLES * 99 / 100 - 1;
    int observed = atomic_load(&probe.observed_vision_core);
    printf("VISION_CONTROL control_cpu=0 vision_cpu=%d samples=%d deadline_us=%d "
           "p95_us=%" PRIu64 " p99_us=%" PRIu64 " max_us=%" PRIu64
           " wake_p99_us=%" PRIu64 " work_p99_us=%" PRIu64
           " worst_wake_us=%" PRIu64 " worst_work_us=%" PRIu64
           " absolute=%d guard_us=%u misses=%u frames=%u healthy_stale=%u pause_hold=%u turns=%u\n",
           observed, SAMPLES, DEADLINE_US, response[SAMPLES * 95 / 100 - 1],
           response[p99], response[SAMPLES - 1], wake[p99], work[p99], worst_wake, worst_work,
           absolute, guard_us, late, probe.frames, healthy_stale, stale, turns);
    return correct_core && observed == (int)vision_core && probe.frames > 0 && turns > 0
        && stale > 0;
}

int main(int argc, char **argv)
{
    bool guard = argc == 3 && strcmp(argv[2], "guard") == 0;
    bool absolute = guard || (argc == 3 && strcmp(argv[2], "absolute") == 0);
    bool shared = argc >= 2 && strcmp(argv[1], "shared") == 0;
    bool split = argc >= 2 && strcmp(argv[1], "split") == 0;
    if (argc > 3 || (argc > 1 && !shared && !split) || (argc == 3 && !absolute)) {
        fputs("usage: vision-control-probe [shared|split [absolute|guard]]\n", stderr);
        return EXIT_FAILURE;
    }
    if (!pin_to(0))
        return EXIT_FAILURE;
    if ((!split && !run(0, absolute, guard ? 2000 : 0)) || (!shared && !run(1, absolute, guard ? 2000 : 0)))
        return EXIT_FAILURE;
    puts("VISION_CONTROL_PASSED");
    return EXIT_SUCCESS;
}
