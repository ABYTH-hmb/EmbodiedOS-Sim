from pathlib import Path
import sys

source, target = map(Path,sys.argv[1:])
s=source.read_text().replace("#include <stdbool.h>", "#include <stdbool.h>\n#include <stdatomic.h>\n#include <sys/syscall.h>")
start=s.index("static struct vision_snapshot latest_vision")
end=s.index("static void stop_vision",start)
s=s[:start]+'''struct vision_decision {
    struct edge_vision vision;
    const char *status;
    int source, allowed, turn;
    int64_t age;
};

static struct vision_decision check_vision(struct vision_worker *worker, const char *task,
                                           int device, bool gated, bool *camera_running)
{
    pthread_mutex_lock(&worker->lock);
    struct vision_snapshot snapshot = worker->latest;
    if (camera_running)
        *camera_running = worker->running;
    pthread_mutex_unlock(&worker->lock);
    struct vision_decision d = {.vision = snapshot.result, .source = snapshot.sequence,
                                .status = "vision_unavailable", .age = -1, .allowed = -1};
    if (!snapshot.captured_ns || strcmp(snapshot.task_id, task) != 0)
        return d;
    uint64_t checked = now_ns();
    d.status = d.vision.x < 0 ? "vision_missing" :
               (d.vision.turn_mrad == 0 ? "vision_aligned" : "vision_turn");
    if (gated) {
        _Alignas(8) struct vision_check check = {.captured_ns = snapshot.captured_ns};
        if (ioctl(device, EMB_IOC_VISION_CHECK, &check) != sizeof(check)) {
            d.status = "vision_gate_error";
        } else {
            checked = check.checked_ns;
            d.allowed = check.allowed != 0;
            if (!d.allowed)
                d.status = "vision_stale";
        }
    }
    if (checked >= snapshot.captured_ns)
        d.age = (int64_t)((checked - snapshot.captured_ns) / 1000000);
    if (strcmp(d.status, "vision_turn") == 0)
        d.turn = d.vision.turn_mrad;
    return d;
}

#include "periodic.inc"

'''+s[end:]
s=s.replace('bool gated = argc == 5 && strcmp', 'bool gated = argc >= 5 && strcmp',1)
s=s.replace('(argc == 5 && strcmp(argv[4], "--vision-dual")', '(argc >= 5 && strcmp(argv[4], "--vision-dual")',1)
s=s.replace('    pthread_t vision_thread;','''    struct periodic bench = {.vision = &worker, .device = device, .gated = gated,
        .absolute = argc >= 6 && strcmp(argv[5], "absolute") == 0,
        .deadline = argc >= 7 && strcmp(argv[6], "deadline") == 0};
    const bool benchmark = argc == 7 && split;
    bool periodic_started = false;
    pthread_t vision_thread;''',1)
s=s.replace('            bool managed_job =', '''            bool bench_stale = benchmark && strcmp(r.action, "bench_stale") == 0;
            if (bench_stale)
                poll_vision = true;
            bool managed_job =''',1)
start=s.index('            } else if (fresh && poll_vision) {')
end=s.index('            } else if (fresh && image_action',start)
s=s[:start]+'''            } else if (fresh && benchmark && strcmp(r.action, "bench_warm") == 0) {
                if (!periodic_started)
                    periodic_started = start_periodic(&bench, r.id);
                status = periodic_started ? "bench_warming" : "bench_failed";
            } else if (fresh && benchmark && strcmp(r.action, "bench_state") == 0) {
                status = atomic_load(&bench.failed) ? "bench_failed" :
                    (atomic_load(&bench.done) == HMB_JOBS ? "bench_done" :
                     (atomic_load(&bench.ready) ? "bench_ready" : "bench_warming"));
            } else if (fresh && benchmark && strcmp(r.action, "bench_record") == 0) {
                status = atomic_load(&bench.ready) && !atomic_load(&bench.failed) ?
                         "bench_recording" : "bench_failed";
                if (strcmp(status, "bench_recording") == 0)
                    atomic_store(&bench.record, true);
            } else if (fresh && poll_vision) {
                struct vision_decision d = {.status = "vision_unavailable", .age = -1, .allowed = -1};
                if (!bench_stale) {
                    d = check_vision(&worker, r.id, device, gated, NULL);
                } else if (atomic_load(&bench.done) == HMB_JOBS && strcmp(bench.task, r.id) == 0) {
                    for (unsigned i = 0; i < HMB_JOBS; ++i) {
                        const struct periodic_sample *sample = &bench.samples[i];
                        if (sample->camera_running && sample->decision.source == r.target_x &&
                            sample->decision.age > 1500) {
                            d = sample->decision;
                            break;
                        }
                    }
                }
                vision = d.vision;
                source_sequence = d.source;
                kernel_allowed = d.allowed;
                age_ms = d.age;
                status = d.status;
                x = d.turn;
                y = 0;
'''+s[end:]
s=s.replace('(r.x || r.y || r.target_x || r.target_y || r.blocked))', '(r.x || r.y || (!bench_stale && r.target_x) || r.target_y || r.blocked))',1)
s=s.replace('                if (split)\n                    stop_vision', '                if (periodic_started)\n                    finish_periodic(&bench);\n                if (split)\n                    stop_vision',1)
s=s.replace('    if (split)\n        stop_vision', '    if (periodic_started)\n        finish_periodic(&bench);\n    if (split)\n        stop_vision',1)
target.write_text(s)
