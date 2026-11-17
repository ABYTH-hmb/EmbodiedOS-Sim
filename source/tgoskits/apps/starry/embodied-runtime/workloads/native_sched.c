#define _GNU_SOURCE
#include "native_sched.h"
#include "shared.h"
#include <errno.h>
#include <sched.h>
#include <stddef.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

/* Linux v6.12 sched_attr v1; zeroed optional utilization clamps. */
struct wl_sched_attr {
    uint32_t size, policy;
    uint64_t flags;
    int32_t nice;
    uint32_t priority;
    uint64_t runtime, deadline, period;
    uint32_t util_min, util_max;
};
_Static_assert(sizeof(struct wl_sched_attr) == 56, "sched_attr v1 ABI");
_Static_assert(offsetof(struct wl_sched_attr, runtime) == 24, "sched_attr runtime ABI");

int wl_native_schedule(const struct wl_config *c, unsigned role, struct wl_sched_observed *out)
{
    if (!c->baseline)
        return 0;
    cpu_set_t mask;
    CPU_ZERO(&mask);
    if (c->cpu >= CPU_SETSIZE) { errno = EINVAL; return -1; }
    CPU_SET(c->cpu, &mask);
    if (syscall(SYS_sched_setaffinity, 0, sizeof(mask), &mask) != 0)
        return -1;
    unsigned policy = c->baseline == 2 && (role == 1 || role == 2) ? 6 : 0;
    struct wl_sched_attr attr = {.size=sizeof(attr), .policy=policy};
    if (policy == 6) {
        attr.runtime = c->runtime_hi_ns;
        attr.deadline = attr.period = UINT64_C(10000000);
    }
    if (syscall(SYS_sched_setattr, 0, &attr, 0) != 0)
        return -1;
    memset(&attr, 0, sizeof(attr));
    if (syscall(SYS_sched_getattr, 0, &attr, sizeof(attr), 0) != 0)
        return -1;
    CPU_ZERO(&mask);
    if (syscall(SYS_sched_getaffinity, 0, sizeof(mask), &mask) <= 0)
        return -1;
    unsigned count = (unsigned)CPU_COUNT(&mask);
    if (attr.policy != policy || attr.flags || attr.nice || attr.priority ||
        count != 1 || !CPU_ISSET(c->cpu, &mask) ||
        (policy == 6 && (attr.runtime != c->runtime_hi_ns || attr.deadline != UINT64_C(10000000) ||
                         attr.period != UINT64_C(10000000)))) {
        errno = EPROTO;
        return -1;
    }
    *out = (struct wl_sched_observed){attr.policy, c->cpu, count, attr.runtime, attr.deadline, attr.period};
    return 0;
}
