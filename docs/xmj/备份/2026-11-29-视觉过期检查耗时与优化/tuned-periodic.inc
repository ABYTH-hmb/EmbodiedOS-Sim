#define HMB_WARM_JOBS 50
#define HMB_JOBS 120
#define HMB_BG 8
#define HMB_PERIOD UINT64_C(20000000)
#define HMB_DEADLINE UINT64_C(10000000)
#define HMB_RUNTIME UINT64_C(9000000)
#define HMB_WORK UINT64_C(8000000)

struct periodic_sample {
    uint64_t release, start, compute_start, compute_end, cpu_work, finish;
    int cpu;
    bool camera_running;
    struct vision_decision decision;
};

struct periodic {
    struct vision_worker *vision;
    int device;
    bool gated, absolute, fifo, cache;
    char task[33];
    pthread_t control, background[HMB_BG];
    atomic_int ready, done, failed, background_ready;
    atomic_bool record, stop;
    struct periodic_sample samples[HMB_JOBS];
};

static bool periodic_policy(bool fifo)
{
    struct sched_param requested = {.sched_priority = fifo ? 1 : 0};
    struct sched_param actual = {0};
    int policy = fifo ? SCHED_FIFO : SCHED_OTHER;
    if ((fifo && sched_setscheduler(0, policy, &requested) != 0) ||
        sched_getscheduler(0) != policy || sched_getparam(0, &actual) != 0 ||
        actual.sched_priority != requested.sched_priority) {
        printf("HMB_POLICY_ERROR errno=%d requested=%d\n", errno, policy);
        return false;
    }
    printf("HMB_NATIVE policy=%d priority=%d cpu=%d\n", policy, actual.sched_priority, sched_getcpu());
    return true;
}

static int sleep_until_periodic(uint64_t release, bool absolute)
{
    for (;;) {
        uint64_t now = now_ns();
        if (now >= release)
            return 0;
        uint64_t interval = absolute ? release : release - now;
        struct timespec target = {.tv_sec = interval / UINT64_C(1000000000),
                                  .tv_nsec = interval % UINT64_C(1000000000)};
        int rc = absolute ? clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &target, NULL) :
                 (nanosleep(&target, NULL) == 0 ? 0 : errno);
        if (!rc || rc != EINTR)
            return rc;
    }
}

static uint64_t cpu_time(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts) != 0) {
        perror("CLOCK_THREAD_CPUTIME_ID");
        exit(EXIT_FAILURE);
    }
    return (uint64_t)ts.tv_sec * UINT64_C(1000000000) + ts.tv_nsec;
}

static uint64_t periodic_work(void)
{
    uint64_t start = cpu_time();
    volatile uint64_t value = start | 1u;
    uint64_t elapsed;
    do {
        for (unsigned i = 0; i < 4096; ++i)
            value = value * UINT64_C(6364136223846793005) + 1u;
        elapsed = cpu_time() - start;
    } while (elapsed < HMB_WORK);
    return elapsed;
}

static void *periodic_background(void *opaque)
{
    struct periodic *bench = opaque;
    if (!pin_cpu(1) || sched_getscheduler(0) != SCHED_OTHER) {
        atomic_store(&bench->failed, 1);
        return NULL;
    }
    atomic_fetch_add(&bench->background_ready, 1);
    volatile uint64_t value = 1;
    while (!atomic_load(&bench->stop)) {
        for (unsigned i = 0; i < 16384; ++i)
            value = value * UINT64_C(2862933555777941757) + 3037000493u;
    }
    return NULL;
}

static void *periodic_control(void *opaque)
{
    struct periodic *bench = opaque;
    if (!pin_cpu(0) || !periodic_policy(bench->fifo)) {
        atomic_store(&bench->failed, 1);
        return NULL;
    }
    for (unsigned retry = 0; atomic_load(&bench->background_ready) != HMB_BG; ++retry) {
        if (retry == 250 || atomic_load(&bench->stop) || atomic_load(&bench->failed)) {
            atomic_store(&bench->failed, 1);
            return NULL;
        }
        nanosleep(&(struct timespec){.tv_nsec = 4000000}, NULL);
    }
    uint64_t release = now_ns() + 3 * HMB_PERIOD;
    unsigned completed = 0, warm = 0;
    struct edge_vision_expiry expiry = {0};
    for (; !atomic_load(&bench->stop); release += HMB_PERIOD) {
        if (sleep_until_periodic(release, bench->absolute) != 0) {
            atomic_store(&bench->failed, 1);
            return NULL;
        }
        bool record = atomic_load(&bench->record) && completed < HMB_JOBS;
        struct periodic_sample sample = {.release = release, .start = now_ns(), .cpu = sched_getcpu()};
        sample.compute_start = now_ns();
        sample.cpu_work = periodic_work();
        sample.compute_end = now_ns();
        sample.decision = check_vision(bench->vision, bench->task, bench->device, bench->gated,
                                       bench->cache ? &expiry : NULL, &sample.camera_running);
        sample.finish = now_ns();
        if (sample.cpu != 0 || sample.start < sample.release || sample.finish < sample.start) {
            atomic_store(&bench->failed, 1);
            return NULL;
        }
        if (warm < HMB_WARM_JOBS && ++warm == HMB_WARM_JOBS)
            atomic_store(&bench->ready, 1);
        if (record) {
            bench->samples[completed++] = sample;
            atomic_store(&bench->done, (int)completed);
        }
    }
    return NULL;
}

static bool start_periodic(struct periodic *bench, const char *task)
{
    memcpy(bench->task, task, sizeof(bench->task));
    unsigned started = 0;
    for (; started < HMB_BG; ++started) {
        if (pthread_create(&bench->background[started], NULL, periodic_background, bench) != 0)
            break;
    }
    if (started == HMB_BG && pthread_create(&bench->control, NULL, periodic_control, bench) == 0)
        return true;
    atomic_store(&bench->stop, true);
    for (unsigned i = 0; i < started; ++i)
        pthread_join(bench->background[i], NULL);
    return false;
}

static void finish_periodic(struct periodic *bench)
{
    atomic_store(&bench->stop, true);
    pthread_join(bench->control, NULL);
    for (unsigned i = 0; i < HMB_BG; ++i)
        pthread_join(bench->background[i], NULL);
    int count = atomic_load(&bench->done);
    for (int i = 0; i < count; ++i) {
        const struct periodic_sample *sample = &bench->samples[i];
        const struct vision_decision *d = &sample->decision;
        printf("HMB_ACCOUNT %d %" PRIu64 " %d\n", i + 1, sample->cpu_work, d->cached_denial);
        printf("HMB_STAGE %d %" PRIu64 " %" PRIu64 " %" PRIu64 " %d %" PRIu64
               " %" PRIu64 " %" PRIu64 "\n", i + 1, sample->compute_start, sample->compute_end,
               d->snapshot_ns, d->ioctl_called, d->ioctl_ns, d->ioctl_before_ns, d->ioctl_after_ns);
        printf("HMB_LOOP %d %" PRIu64 " %" PRIu64 " %" PRIu64 " %d %d %d %" PRId64
               " %d %d %s\n", i + 1, sample->release, sample->start, sample->finish, sample->cpu,
               sample->camera_running, d->source, d->age, d->allowed, d->turn, d->status);
    }
    printf("HMB_DONE samples=%d failed=%d background=%d warm=%d\n", count,
           atomic_load(&bench->failed), atomic_load(&bench->background_ready),
           atomic_load(&bench->ready) ? HMB_WARM_JOBS : 0);
}
