#ifndef EMBODIED_NATIVE_SCHED_H
#define EMBODIED_NATIVE_SCHED_H
#include <stdint.h>
struct wl_config;
struct wl_sched_observed {
    unsigned policy, cpu, affinity_count;
    uint64_t runtime_ns, deadline_ns, period_ns;
};
/* Configure only the calling peer, before publishing READY. No fallback. */
int wl_native_schedule(const struct wl_config *config, unsigned role, struct wl_sched_observed *observed);
#endif
