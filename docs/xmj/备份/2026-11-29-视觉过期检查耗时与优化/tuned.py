from pathlib import Path
import sys
out=Path(sys.argv[1])
s=(out/"loop-agent.c").read_text()
s=s.replace('bool ioctl_called;','bool ioctl_called, cached_denial;',1)
s=s.replace('int device, bool gated, bool *camera_running)', 'int device, bool gated, struct edge_vision_expiry *expiry,\n                                           bool *camera_running)',1)
s=s.replace('    if (gated) {\n        _Alignas', '''    if (gated && expiry && edge_vision_expiry_matches(expiry, snapshot.captured_ns, snapshot.sequence)) {
        d.allowed = 0;
        d.status = "vision_stale";
        d.cached_denial = true;
    } else if (gated) {
        _Alignas''',1)
s=s.replace('''            if (!d.allowed)
                d.status = "vision_stale";''','''            if (!d.allowed) {
                d.status = "vision_stale";
                if (expiry)
                    edge_vision_remember_denial(expiry, snapshot.captured_ns, snapshot.sequence, checked);
            }''',1)
s=s.replace('#include "periodic.inc"','#include "tuned-periodic.inc"',1)
s=s.replace('.deadline = argc >= 7 && strcmp(argv[6], "deadline") == 0};\n    const bool benchmark = argc == 7 && split;',
'''.fifo = argc >= 7 && strcmp(argv[6], "fifo") == 0,
        .cache = argc >= 8 && strcmp(argv[7], "cache") == 0};
    struct edge_vision_expiry network_expiry = {0};
    const bool benchmark = argc == 8 && split;''',1)
s=s.replace('d = check_vision(&worker, r.id, device, gated, NULL);',
            'd = check_vision(&worker, r.id, device, gated, bench.cache ? &network_expiry : NULL, NULL);')
(out/"tuned-agent.c").write_text(s)
p=(out/"periodic.inc").read_text()
p=p.replace('release, start, compute_start, compute_end, finish;', 'release, start, compute_start, compute_end, cpu_work, finish;')
p=p.replace('bool gated, absolute, deadline;', 'bool gated, absolute, fifo, cache;')
start=p.index('struct native_attr')
end=p.index('static int sleep_until_periodic',start)
p=p[:start]+'''static bool periodic_policy(bool fifo)
{
    struct sched_param requested = {.sched_priority = fifo ? 1 : 0};
    struct sched_param actual = {0};
    int policy = fifo ? SCHED_FIFO : SCHED_OTHER;
    if ((fifo && sched_setscheduler(0, policy, &requested) != 0) ||
        sched_getscheduler(0) != policy || sched_getparam(0, &actual) != 0 ||
        actual.sched_priority != requested.sched_priority) {
        printf("HMB_POLICY_ERROR errno=%d requested=%d\\n", errno, policy);
        return false;
    }
    printf("HMB_NATIVE policy=%d priority=%d cpu=%d\\n", policy, actual.sched_priority, sched_getcpu());
    return true;
}

'''+p[end:]
p=p.replace('static void periodic_work(void)', 'static uint64_t periodic_work(void)')
p=p.replace('    do {\n        for (unsigned i = 0; i < 4096;', '    uint64_t elapsed;\n    do {\n        for (unsigned i = 0; i < 4096;',1)
p=p.replace('    } while (cpu_time() - start < HMB_WORK);', '        elapsed = cpu_time() - start;\n    } while (elapsed < HMB_WORK);\n    return elapsed;',1)
p=p.replace('periodic_policy(bench->deadline)', 'periodic_policy(bench->fifo)',1)
p=p.replace('    unsigned completed = 0, warm = 0;', '    unsigned completed = 0, warm = 0;\n    struct edge_vision_expiry expiry = {0};',1)
p=p.replace('        periodic_work();','        sample.cpu_work = periodic_work();',1)
p=p.replace('        sample.decision = check_vision(bench->vision, bench->task, bench->device, bench->gated,\n                                       &sample.camera_running);',
'''        sample.decision = check_vision(bench->vision, bench->task, bench->device, bench->gated,
                                       bench->cache ? &expiry : NULL, &sample.camera_running);''')
p=p.replace('''        printf("HMB_STAGE''','''        printf("HMB_ACCOUNT %d %" PRIu64 " %d\\n", i + 1, sample->cpu_work, d->cached_denial);
        printf("HMB_STAGE''',1)
(out/"tuned-periodic.inc").write_text(p)
