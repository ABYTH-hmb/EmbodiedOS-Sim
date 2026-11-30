#define _GNU_SOURCE
#include "shared.h"
#include "cpu_work.h"
#include <errno.h>
#include <inttypes.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#ifndef BACKGROUND_SOURCE_SHA
#define BACKGROUND_SOURCE_SHA "unknown"
#endif
static volatile sig_atomic_t signal_stop;
static void request_stop(int signo) { (void)signo; signal_stop = 1; }

static int parse_number(const char *text, uint64_t *value)
{
    uint64_t v = 0;
    if (!*text)
        return -1;
    for (const char *p = text; *p; ++p) {
        if (*p < '0' || *p > '9' || v > (UINT64_MAX - (unsigned)(*p - '0')) / 10)
            return -1;
        v = v * 10 + (unsigned)(*p - '0');
    }
    *value = v;
    return 0;
}

static int stopped(const _Atomic unsigned *stop)
{
    return signal_stop || (stop && atomic_load_explicit(stop, memory_order_acquire));
}

int main(int argc, char **argv)
{
    uint64_t bytes = 1048576, work = 1000000, period = 10000000, cycles_limit = 32, timeout_ms = 3000;
    struct wl_peer peer;
    int peer_mode = argc == 5 && !strcmp(argv[1], "--peer");
    if (peer_mode) {
        char *args[] = {argv[0], argv[2], argv[3], argv[4]};
        if (wl_peer_open(&peer, 4, args, 3)) {
            perror("background: peer");
            return 1;
        }
        bytes = peer.shared->config.background_memory_bytes;
        work = peer.shared->config.background_work_ns;
        period = peer.shared->config.background_period_ns;
        cycles_limit = peer.shared->config.background_cycles;
    } else {
        for (int i = 1; i < argc; i += 2) {
            if (!strcmp(argv[i], "--help")) {
                puts("wl-background [--memory-bytes 0..33554432] [--work-ns 1..10000000]\n"
                     " [--period-ns 1..1000000000] [--cycles 1..1000] [--timeout-ms 100..30000]");
                return 0;
            }
            uint64_t value;
            if (i + 1 >= argc || parse_number(argv[i + 1], &value))
                goto invalid;
            if (!strcmp(argv[i], "--memory-bytes")) bytes = value;
            else if (!strcmp(argv[i], "--work-ns")) work = value;
            else if (!strcmp(argv[i], "--period-ns")) period = value;
            else if (!strcmp(argv[i], "--cycles")) cycles_limit = value;
            else if (!strcmp(argv[i], "--timeout-ms")) timeout_ms = value;
            else goto invalid;
        }
    }
    if (bytes > WL_BACKGROUND_MAX_BYTES || !work || work > UINT64_C(10000000) || work > period ||
        period > UINT64_C(1000000000) || !cycles_limit || cycles_limit > 1000 || timeout_ms < 100 || timeout_ms > 30000)
        goto invalid;
    if (signal(SIGTERM, request_stop) == SIG_ERR || signal(SIGINT, request_stop) == SIG_ERR) {
        perror("background: signal");
        return 1;
    }
    unsigned char *memory = bytes ? calloc(1, (size_t)bytes) : NULL;
    if (bytes && !memory) {
        perror("background: memory");
        return 1;
    }
    /* One fixed allocation, first-touch before READY. This is not mlock or an RSS cap. */
    volatile unsigned char *touch = memory;
    for (size_t i = 0; i < (size_t)bytes; i += 4096)
        touch[i] = 0;
    if (bytes)
        touch[bytes - 1] = 0;
    printf("BACKGROUND_CONFIG memory_bytes=%" PRIu64 " memory_cap_bytes=%" PRIu64
           " work_ns=%" PRIu64 " period_ns=%" PRIu64 " cycles_limit=%" PRIu64 " source_sha256=%s\n",
           bytes, WL_BACKGROUND_MAX_BYTES, work, period, cycles_limit, BACKGROUND_SOURCE_SHA);
    puts("BACKGROUND_READY");
    if (fflush(stdout)) {
        free(memory);
        return 1;
    }
    uint64_t now = wl_now(), epoch = now + WL_START_MARGIN_NS;
    uint64_t deadline = now + timeout_ms * UINT64_C(1000000);
    int failed = !now;
    const _Atomic unsigned *stop = NULL;
    if (peer_mode) {
        failed = wl_peer_start(&peer);
        epoch = atomic_load_explicit(&peer.shared->epoch_ns, memory_order_acquire);
        deadline = peer.shared->deadline_ns;
        stop = &peer.shared->stop_background;
    }
    unsigned cycles = 0, partial = 0;
    uint64_t cpu_total = 0;
    struct wl_cpu_result cpu = {0, 1};
    for (uint64_t k = 0; !failed && k < cycles_limit && !stopped(stop); ++k) {
        uint64_t release = epoch + k * period;
        for (;;) {
            now = wl_now();
            if (!now || now >= deadline) { failed = 1; break; }
            if (stopped(stop) || now >= release)
                break;
            /* Poll only until the next millisecond so stop does not wait a full period. */
            if (wl_pause(release < deadline ? release : deadline)) {
                if (wl_now() >= release && release < deadline)
                    break;
                failed = 1;
                break;
            }
        }
        if (failed || stopped(stop))
            break;
        struct wl_cpu_budget budget = {work, deadline, stop, &signal_stop, memory, (size_t)bytes};
        int status = wl_run_cpu(&budget, &cpu);
        if (status < 0) { perror("background: CPU work"); failed = 1; break; }
        cpu_total += cpu.elapsed_ns;
        if (status == 1) { partial = 1; break; }
        ++cycles;
    }
    int stop_seen = stopped(stop);
    free(memory);
    if (peer_mode && wl_peer_close(&peer))
        failed = 1;
    printf("BACKGROUND_SUMMARY result=%s cycles=%u partial_cycles=%u memory_bytes=%" PRIu64
           " cpu_total_ns=%" PRIu64 " stop_requested=%d checksum=%" PRIu64 "\n",
           failed ? "failed" : "ok", cycles, partial, bytes, cpu_total, stop_seen, cpu.checksum);
    if (fflush(stdout) || ferror(stdout))
        failed = 1;
    return failed ? 1 : 0;
invalid:
    fprintf(stderr, "background: invalid arguments\n");
    return 2;
}
