#define _GNU_SOURCE
#include "shared.h"
#include "cpu_work.h"
#include "embodied.h"
#include <errno.h>
#include <inttypes.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <time.h>

#ifndef CONTROLLER_SOURCE_SHA
#define CONTROLLER_SOURCE_SHA "unrecorded"
#endif

#define NS_PER_SECOND UINT64_C(1000000000)
#define START_DELAY_NS UINT64_C(100000000)
#define MAX_JOBS UINT64_C(100000)

struct config {
    uint64_t jobs;
    uint64_t period_ns;
    uint64_t work_ns;
};

struct sample {
    uint64_t release_ns;
    uint64_t start_ns;
    uint64_t finish_ns;
    uint64_t exec_ns;
    uint64_t job_seq;
    uint32_t mode;
};

static int timespec_ns(const struct timespec *value, uint64_t *ns)
{
    if (value->tv_sec < 0 || value->tv_nsec < 0 ||
        value->tv_nsec >= (long)NS_PER_SECOND ||
        (uint64_t)value->tv_sec >
            (UINT64_MAX - (uint64_t)value->tv_nsec) / NS_PER_SECOND) {
        fprintf(stderr, "wl-controller: clock value out of range\n");
        return -1;
    }
    *ns = (uint64_t)value->tv_sec * NS_PER_SECOND + (uint64_t)value->tv_nsec;
    return 0;
}

static int read_ns(clockid_t id, uint64_t *ns)
{
    struct timespec value;
    if (clock_gettime(id, &value) != 0) {
        fprintf(stderr, "wl-controller: %s clock: %s\n",
                id == CLOCK_THREAD_CPUTIME_ID ? "CPU" : "monotonic", strerror(errno));
        return -1;
    }
    return timespec_ns(&value, ns);
}

static int resolution_ns(clockid_t id, uint64_t *ns)
{
    struct timespec value;
    if (clock_getres(id, &value) != 0) {
        fprintf(stderr, "wl-controller: clock resolution: %s\n", strerror(errno));
        return -1;
    }
    return timespec_ns(&value, ns);
}

static void usage(FILE *stream)
{
    fprintf(stream, "Usage: wl-controller [--jobs N] [--period-ns N] [--work-ns N]\n"
            "Defaults: jobs=100 period-ns=10000000 work-ns=1000000; D=T.\n"
            "Limits: jobs=1..100000 period-ns=1..60000000000 work-ns=1..1000000000.\n"
            "  [--managed] [--ablate] [--ablate-buffer]\n"
            "Managed mode registers the thread as HC with /dev/embodied and brackets\n"
            "every job with JOB_BEGIN/JOB_END; --ablate sets ABLATION_SCHED_LINK.\n"
            "Defaults to unmanaged; still a CPU workload, not an actuator controller.\n");
}

static int positive_integer(const char *text, uint64_t *value)
{
    if (*text == '\0')
        return -1;
    for (const char *p = text; *p; ++p) {
        if (*p < '0' || *p > '9')
            return -1;
    }
    errno = 0;
    char *end;
    unsigned long long parsed = strtoull(text, &end, 10);
    if (errno == ERANGE || *end || parsed == 0 || parsed > UINT64_MAX)
        return -1;
    *value = (uint64_t)parsed;
    return 0;
}

static int parse_config(int argc, char **argv, struct config *config)
{
    for (int i = 1; i < argc; i += 2) {
        uint64_t *target;
        if (strcmp(argv[i], "--jobs") == 0)
            target = &config->jobs;
        else if (strcmp(argv[i], "--period-ns") == 0)
            target = &config->period_ns;
        else if (strcmp(argv[i], "--work-ns") == 0)
            target = &config->work_ns;
        else
            return -1;
        if (i + 1 >= argc || positive_integer(argv[i + 1], target) != 0)
            return -1;
    }
    if (config->jobs > MAX_JOBS || config->period_ns > 60 * NS_PER_SECOND ||
        config->work_ns > NS_PER_SECOND)
        return -1;
    return 0;
}

static int sleep_until(uint64_t release_ns)
{
    struct timespec target = {
        .tv_sec = (time_t)(release_ns / NS_PER_SECOND),
        .tv_nsec = (long)(release_ns % NS_PER_SECOND),
    };
    int status;
    do {
        status = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &target, NULL);
    } while (status == EINTR);
    if (status != 0) {
        fprintf(stderr, "wl-controller: absolute sleep: %s\n", strerror(status));
        return -1;
    }
    return 0;
}

static int cpu_work(uint64_t work_ns, uint64_t deadline, uint64_t *elapsed_ns, uint64_t *checksum)
{
    struct wl_cpu_budget budget = {.target_ns = work_ns, .deadline_ns = deadline};
    struct wl_cpu_result result = {0, *checksum};
    if (wl_run_cpu(&budget, &result) != 0) {
        perror("wl-controller: CPU work");
        return -1;
    }
    *elapsed_ns = result.elapsed_ns;
    *checksum = result.checksum;
    return 0;
}

/* --managed / --ablate are bare flags appended by wl-runner after the
 * positional peer arguments; strip them before the key/value parser runs. */
static void strip_bare_flags(int *argc, char **argv, int *managed, int *ablate,
                            int *ablate_buffer)
{
    int kept = 1;
    for (int i = 1; i < *argc; ++i) {
        if (strcmp(argv[i], "--managed") == 0) {
            *managed = 1;
            continue;
        }
        if (strcmp(argv[i], "--ablate") == 0) {
            *ablate = 1;
            continue;
        }
        if (strcmp(argv[i], "--ablate-buffer") == 0) {
            *ablate_buffer = 1;
            continue;
        }
        argv[kept++] = argv[i];
    }
    argv[kept] = NULL;
    *argc = kept;
}

int main(int argc, char **argv)
{
    struct wl_peer peer;
    char *peer_args[4];
    int peer_mode = argc >= 5 && strcmp(argv[1], "--peer") == 0;
    if (peer_mode) {
        peer_args[0] = argv[0]; peer_args[1] = argv[2]; peer_args[2] = argv[3]; peer_args[3] = argv[4];
        argc -= 4; argv += 4; argv[0] = peer_args[0];
    }
    int managed = 0, ablate = 0, ablate_buffer = 0;
    strip_bare_flags(&argc, argv, &managed, &ablate, &ablate_buffer);
    struct config config = {100, UINT64_C(10000000), UINT64_C(1000000)};
    if (argc == 2 && strcmp(argv[1], "--help") == 0) {
        usage(stdout);
        return 0;
    }
    if (parse_config(argc, argv, &config) != 0) {
        fprintf(stderr, "wl-controller: invalid arguments\n");
        usage(stderr);
        return 2;
    }
    uint64_t now, probe, mono_resolution, cpu_resolution;
    if (read_ns(CLOCK_MONOTONIC, &now) != 0 ||
        read_ns(CLOCK_THREAD_CPUTIME_ID, &probe) != 0 ||
        resolution_ns(CLOCK_MONOTONIC, &mono_resolution) != 0 ||
        resolution_ns(CLOCK_THREAD_CPUTIME_ID, &cpu_resolution) != 0)
        return 2;
    if (now > UINT64_MAX - START_DELAY_NS ||
        config.jobs > (UINT64_MAX - now - START_DELAY_NS) / config.period_ns) {
        fprintf(stderr, "wl-controller: release timeline overflows\n");
        return 2;
    }
    /* The bundled cross-libc sched_getscheduler wrapper is an ENOSYS stub. */
    int policy = (int)syscall(SYS_sched_getscheduler, (long)0);
    if (policy < 0) {
        fprintf(stderr, "wl-controller: scheduling policy: %s\n", strerror(errno));
        return 2;
    }
    struct sample *samples = calloc((size_t)config.jobs, sizeof(*samples));
    if (!samples) {
        fprintf(stderr, "wl-controller: sample allocation: %s\n", strerror(errno));
        return 2;
    }
    uint64_t epoch = now + START_DELAY_NS, deadline = 0;
    if (peer_mode) {
        if (wl_peer_open(&peer, 4, peer_args, 2) || wl_peer_start(&peer)) {
            free(samples);
            return 2;
        }
        epoch = atomic_load_explicit(&peer.shared->epoch_ns, memory_order_acquire);
        deadline = peer.shared->deadline_ns;
        policy = (int)syscall(SYS_sched_getscheduler, (long)0);
        if (policy < 0) {
            free(samples);
            (void)wl_peer_close(&peer);
            return 2;
        }
    }
    /* Managed mode: register this thread with the kernel profile registry so
     * JOB_BEGIN/JOB_END feed the admission ledger and the LO/HI mode machine.
     * runtime_lo is the nominal work, runtime_hi twice that, D == T. */
    int emb_enabled = 0;
    if (managed) {
        uint64_t hi = config.work_ns > UINT64_MAX / 2 ? config.work_ns : config.work_ns * 2;
        if (hi > config.period_ns)
            hi = config.period_ns;
        if (emb_open() != 0) {
            fprintf(stderr, "wl-controller: %s: %s\n", EMB_DEVICE_PATH, strerror(errno));
            free(samples);
            return 2;
        }
        uint32_t ablation_flags = 0;
        if (ablate)
            ablation_flags |= EMB_ABLATION_SCHED_LINK;
        if (ablate_buffer)
            ablation_flags |= EMB_ABLATION_BUFFER_POLICY;
        if (ablation_flags && emb_set_ablation(ablation_flags) != 0) {
            fprintf(stderr, "wl-controller: ablation: %s\n", strerror(errno));
            free(samples);
            return 2;
        }
        if (emb_register(EMB_CLASS_HC, config.work_ns, hi, config.period_ns,
                         config.period_ns) != 0) {
            fprintf(stderr, "wl-controller: register: %s\n", strerror(errno));
            free(samples);
            return 2;
        }
        emb_enabled = 1;
    }
    uint64_t count = 0, skipped = 0, late = 0, cpu_total = 0, checksum = 1;
    uint64_t k = 0;
    while (k < config.jobs) {
        struct sample *sample = &samples[count];
        sample->job_seq = k;
        sample->release_ns = epoch + k * config.period_ns;
        if (sleep_until(sample->release_ns) != 0 ||
            read_ns(CLOCK_MONOTONIC, &sample->start_ns) != 0)
            goto fail;
        if (emb_enabled && emb_job_begin() != 0) {
            fprintf(stderr, "wl-controller: job begin: %s\n", strerror(errno));
            goto fail;
        }
        if (cpu_work(config.work_ns, deadline, &sample->exec_ns, &checksum) != 0)
            goto fail;
        if (emb_enabled && emb_job_end() != 0) {
            fprintf(stderr, "wl-controller: job end: %s\n", strerror(errno));
            goto fail;
        }
        if (read_ns(CLOCK_MONOTONIC, &sample->finish_ns) != 0)
            goto fail;
        /* Sampled outside the measured window on purpose. */
        if (emb_enabled && emb_get_mode(&sample->mode) != 0) {
            fprintf(stderr, "wl-controller: get mode: %s\n", strerror(errno));
            goto fail;
        }
        if (sample->start_ns < sample->release_ns ||
            sample->finish_ns < sample->start_ns ||
            UINT64_MAX - cpu_total < sample->exec_ns) {
            fprintf(stderr, "wl-controller: invalid sample or CPU total overflow\n");
            free(samples);
            return 2;
        }
        late += sample->finish_ns > sample->release_ns + config.period_ns;
        cpu_total += sample->exec_ns;
        ++count;
        ++k;
        if (k < config.jobs) {
            uint64_t expired = (sample->finish_ns - epoch) / config.period_ns;
            uint64_t next = expired >= config.jobs - 1 ? config.jobs : expired + 1;
            if (next > k) {
                skipped += next - k;
                k = next;
            }
        }
    }
    /* Buffer all samples before printing to keep serial output out of the run. */
    printf("CONTROLLER_CONFIG planned=%" PRIu64 " period_ns=%" PRIu64
           " deadline_ns=%" PRIu64 " work_ns=%" PRIu64 " policy=%d"
           " mono_resolution_ns=%" PRIu64 " cpu_resolution_ns=%" PRIu64 " managed=%d ablation=%d source_sha256=%s\n",
           config.jobs, config.period_ns, config.period_ns, config.work_ns,
           policy, mono_resolution, cpu_resolution, managed, ablate, CONTROLLER_SOURCE_SHA);
    puts("release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag");
    for (uint64_t i = 0; i < count; ++i) {
        struct sample *sample = &samples[i];
        printf("%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64
               ",%s,%s,NA\n", sample->release_ns, sample->start_ns,
               sample->finish_ns, sample->exec_ns, sample->job_seq,
               emb_enabled ? "HC" : "unmanaged",
               emb_enabled ? emb_mode_name(sample->mode) : "NA");
    }
    printf("CONTROLLER_SUMMARY planned=%" PRIu64 " executed=%" PRIu64
           " skipped=%" PRIu64 " late=%" PRIu64 " cpu_total_ns=%" PRIu64
           " checksum=%" PRIu64 " managed=%d ablation=%d mode_final=%s\n",
           config.jobs, count, skipped, late, cpu_total, checksum, managed, ablate,
           emb_enabled && count > 0 ? emb_mode_name(samples[count - 1].mode) : "NA");
    if (emb_enabled)
        emb_dump("controller");
    free(samples);
    if (peer_mode && wl_peer_close(&peer))
        return 2;
    if (fflush(stdout) != 0) {
        fprintf(stderr, "wl-controller: output: %s\n", strerror(errno));
        return 2;
    }
    return 0;

fail:
    free(samples);
    if (peer_mode)
        (void)wl_peer_close(&peer);
    return 2;
}
