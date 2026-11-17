#ifndef WL_CPU_WORK_H
#define WL_CPU_WORK_H
#include <signal.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
struct wl_cpu_budget {
    uint64_t target_ns, deadline_ns;
    const _Atomic unsigned *stop;
    const volatile sig_atomic_t *signal_stop;
    unsigned char *memory;
    size_t memory_bytes;
};
struct wl_cpu_result { uint64_t elapsed_ns, checksum; };
/* 0 completed, 1 stopped, -1 clock/deadline error. Never substitutes wall time. */
int wl_run_cpu(const struct wl_cpu_budget *budget, struct wl_cpu_result *result);
#endif
