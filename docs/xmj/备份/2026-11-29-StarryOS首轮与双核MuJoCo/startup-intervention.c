/*
 * G1a/G1b 注册准入闭环的用户态验收（hmb，P1-P2）。
 *
 * 覆盖：
 *   P1（G1a）：版本握手、注册成功、重复注册（EEXIST）、非法画像（EINVAL）、
 *              注销成功、重复注销（ENOENT）、HC 权限（root 可过权限检查）、
 *              UPDATE 重准入（成功/拒绝回滚）、超额准入（EDQUOT，并发）、
 *              并发注册压测（pthread 多线程同时注册/注销）。
 *   P2（G1b）：JOB_BEGIN/JOB_END 计账、过载注入触发 HI（内核有 warn 日志）、
 *              分级提档（HI -> RECOVERING -> LO，每级一个窗口）、
 *              三元时延（检测/切换/恢复）从文本观测面导出、GET_MODE 观测。
 *
 * embodied feature 关闭时 /dev/embodied 不存在：打印 SKIP 并以 0 退出，
 * 保证上游基线回归不受影响。
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

/* ---- 项目私有 ABI（与 kernel/src/embodied/abi.rs 保持一致）---- */
#define EMB_IOC_GET_VERSION 1u
#define EMB_IOC_GET_INFO 2u
#define EMB_IOC_REGISTER 3u
#define EMB_IOC_UNREGISTER 4u
#define EMB_IOC_UPDATE 5u
#define EMB_IOC_JOB_BEGIN 6u
#define EMB_IOC_JOB_END 7u
#define EMB_IOC_GET_MODE 8u

#define EMB_ABI_VERSION 1u
#define EMB_TASK_CLASS_HC 0u
#define EMB_TASK_CLASS_BE 3u

#define MODE_LO 0u
#define MODE_HI 1u
#define MODE_RECOVERING 2u

/* 与内核常量对齐：恢复窗口 4、准入上限 700‰。 */
#define RECOVERY_WINDOW 4

struct emb_info_v1 {
    uint64_t abi_version;
    uint64_t submissions;
    uint64_t submission_bytes;
    uint64_t completions;
};

struct emb_profile_v1 {
    uint32_t abi_version;
    uint32_t struct_size;
    uint32_t task_class;
    uint32_t flags;
    uint64_t runtime_lo_ns;
    uint64_t runtime_hi_ns;
    uint64_t deadline_ns;
    uint64_t period_ns;
    uint32_t cpu;
    uint32_t reserved0;
};

_Static_assert(sizeof(struct emb_profile_v1) == 56, "profile ABI mismatch");
_Static_assert(sizeof(struct emb_info_v1) == 32, "info ABI mismatch");

static int failures;
static int fd_shared;

#define CHECK(condition, message)                                              \
    do {                                                                       \
        if (condition) {                                                       \
            printf("PASS: %s\n", message);                                     \
        } else {                                                               \
            printf("FAIL: %s (errno=%d: %s)\n", message, errno,                \
                   strerror(errno));                                           \
            failures++;                                                        \
        }                                                                      \
    } while (0)

static struct emb_profile_v1 make_profile(uint32_t task_class, uint64_t lo,
                                          uint64_t hi, uint64_t deadline,
                                          uint64_t period)
{
    struct emb_profile_v1 profile = {
        .abi_version = EMB_ABI_VERSION,
        .struct_size = sizeof(struct emb_profile_v1),
        .task_class = task_class,
        .flags = 0,
        .runtime_lo_ns = lo,
        .runtime_hi_ns = hi,
        .deadline_ns = deadline,
        .period_ns = period,
        .cpu = 0,
        .reserved0 = 0,
    };
    return profile;
}

static void busy_ms(uint64_t ms)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    uint64_t start = (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec;
    uint64_t target = start + ms * 1000000ull;
    for (;;) {
        clock_gettime(CLOCK_MONOTONIC, &ts);
        uint64_t now =
            (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec;
        if (now >= target) {
            return;
        }
    }
}

static uint32_t get_mode(int fd)
{
    uint32_t mode = 0xFFFFFFFFu;
    if (ioctl(fd, EMB_IOC_GET_MODE, &mode) < 0) {
        return 0xFFFFFFFFu;
    }
    return mode;
}

/* 文本观测面某个 key 的十进制值（key 后跟空格）；取不到返回 0。 */
static uint64_t text_u64(const char *key)
{
    int f = open("/dev/embodied", O_RDONLY);
    if (f < 0) {
        return 0;
    }
    char buf[2048];
    ssize_t n = read(f, buf, sizeof(buf) - 1);
    close(f);
    if (n <= 0) {
        return 0;
    }
    buf[n] = '\0';
    const char *p = strstr(buf, key);
    if (p == NULL) {
        return 0;
    }
    p += strlen(key);
    while (*p == ' ') {
        p++;
    }
    return strtoull(p, NULL, 10);
}

/* 连跑 count 个 5ms 的 in-budget job（该画像 hi 预算 20ms），返回成功数。 */
static int run_budget_jobs(int fd, int count)
{
    int ok = 0;
    for (int i = 0; i < count; i++) {
        errno = 0;
        int begin_ok = ioctl(fd, EMB_IOC_JOB_BEGIN, 0) == 0;
        busy_ms(2);
        int end_ok = ioctl(fd, EMB_IOC_JOB_END, 0) == 0;
        if (!begin_ok || !end_ok) {
            printf("FAIL: recovery job %d (begin=%d end=%d errno=%d)\n", i,
                   begin_ok, end_ok, errno);
            failures++;
        } else {
            ok++;
        }
    }
    return ok;
}

/* ---- 并发压测：每线程循环 REGISTER/UNREGISTER 自己（tid 互不相同）---- */
#define N_THREADS 8

struct thread_arg {
    int index;
    int iterations;
};

static int thread_outcome[N_THREADS];

static void *concurrent_worker(void *raw)
{
    struct thread_arg *arg = raw;
    struct emb_profile_v1 profile =
        make_profile(EMB_TASK_CLASS_BE, 1000000ull, 2000000ull, 10000000ull,
                     20000000ull); /* 10‰ each，8 线程全部准入无压力 */
    for (int i = 0; i < arg->iterations; i++) {
        if (ioctl(fd_shared, EMB_IOC_REGISTER, &profile) < 0) {
            thread_outcome[arg->index] = -errno;
            return NULL;
        }
        if (ioctl(fd_shared, EMB_IOC_UNREGISTER, 0) < 0) {
            thread_outcome[arg->index] = -errno;
            return NULL;
        }
    }
    thread_outcome[arg->index] = arg->iterations;
    return NULL;
}

/* ---- 超额准入 worker：BE 300‰，barrier 保证两次注册都发生在任何注销之前 ---- */
static pthread_barrier_t heavy_barrier;
static int heavy_outcome[2]; /* 0=已注册成功待注销; <0=-errno; >0=已注销 */

static void *heavy_worker(void *raw)
{
    int index = *(int *)raw;
    struct emb_profile_v1 profile =
        make_profile(EMB_TASK_CLASS_BE, 30000000ull, 30000000ull, 40000000ull,
                     100000000ull); /* 300‰ */
    if (ioctl(fd_shared, EMB_IOC_REGISTER, &profile) < 0) {
        heavy_outcome[index] = -errno;
        pthread_barrier_wait(&heavy_barrier);
        return NULL;
    }
    heavy_outcome[index] = 0;
    /* 两次注册都已完成后才允许注销（隔离"串行注册-注销"假阳性）。 */
    pthread_barrier_wait(&heavy_barrier);
    if (ioctl(fd_shared, EMB_IOC_UNREGISTER, 0) < 0) {
        heavy_outcome[index] = -errno;
    } else {
        heavy_outcome[index] = 1;
    }
    return NULL;
}

/* ---- 调度微基准：同一负载只切换 Fair 与 Embodied->EDF/CBS ---- */
#define BENCH_BACKGROUND_THREADS 8
#define BENCH_JOBS 30
#define BENCH_ROUNDS 4
#define BENCH_SAMPLES (BENCH_JOBS * BENCH_ROUNDS)
#define BENCH_PERIOD_NS UINT64_C(20000000)
#define BENCH_DEADLINE_NS UINT64_C(10000000)
#define BENCH_WORK_NS UINT64_C(8000000)

struct bench_result {
    uint64_t response[BENCH_SAMPLES];
    uint64_t jitter[BENCH_SAMPLES];
    unsigned samples;
    unsigned misses;
    int failed;
    uint64_t entry, pinned, configured, released, epoch, first_sleep, first_wake;
};

struct bench_controller_arg {
    int managed;
    uint64_t epoch;
    atomic_int *start;
    atomic_int *stop;
    struct bench_result *result;
};

struct bench_background_arg {
    atomic_int *start;
    atomic_int *stop;
};

struct bench_sched_attr {
    uint32_t size;
    uint32_t policy;
    uint64_t flags;
    int32_t nice;
    uint32_t priority;
    uint64_t runtime;
    uint64_t deadline;
    uint64_t period;
    uint32_t util_min;
    uint32_t util_max;
};

static int observed_policy(void)
{
    struct bench_sched_attr attr = {.size = sizeof(attr)};
    if (syscall(SYS_sched_getattr, 0, &attr, sizeof(attr), 0) != 0)
        return -1;
    return (int)attr.policy;
}

static uint64_t monotonic_ns(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0)
        return 0;
    return (uint64_t)ts.tv_sec * UINT64_C(1000000000) + (uint64_t)ts.tv_nsec;
}

static int sleep_until(uint64_t deadline)
{
    struct timespec target = {
        .tv_sec = (time_t)(deadline / UINT64_C(1000000000)),
        .tv_nsec = (long)(deadline % UINT64_C(1000000000)),
    };
    int rc;
    do {
        rc = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &target, NULL);
    } while (rc == EINTR);
    return rc;
}

static int burn_thread_cpu(uint64_t duration)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts) != 0)
        return -1;
    uint64_t start = (uint64_t)ts.tv_sec * UINT64_C(1000000000) +
                     (uint64_t)ts.tv_nsec;
    volatile uint64_t value = start | 1u;
    for (;;) {
        for (unsigned i = 0; i < 4096; ++i)
            value = value * UINT64_C(6364136223846793005) + 1u;
        if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts) != 0)
            return -1;
        uint64_t now = (uint64_t)ts.tv_sec * UINT64_C(1000000000) +
                       (uint64_t)ts.tv_nsec;
        if (now - start >= duration)
            break;
    }
    return value == 0 ? -1 : 0;
}

static int use_relative_timer;
static int park_background, ready_epoch;
static atomic_int controller_configured;
static uint64_t parent_before_bg, parent_after_bg, parent_before_ctl, parent_after_ctl, parent_release;
static int control_cpu;
static int background_cpu = 1;

static void pin_hmb_cpu(int cpu)
{
    cpu_set_t set;
    CPU_ZERO(&set);
    CPU_SET(cpu, &set);
    if (sched_setaffinity(0, sizeof(set), &set) != 0 || sched_getcpu() != cpu) {
        printf("HMB_DUAL_ERROR stage=affinity cpu=%d errno=%d\n", cpu, errno);
        exit(EXIT_FAILURE);
    }
}

static int sleep_relative_hmb(uint64_t deadline)
{
    for (;;) {
        uint64_t now = monotonic_ns();
        if (!now || now >= deadline)
            return now ? 0 : EIO;
        uint64_t remaining = deadline - now;
        struct timespec wait = {
            .tv_sec = (time_t)(remaining / UINT64_C(1000000000)),
            .tv_nsec = (long)(remaining % UINT64_C(1000000000)),
        };
        if (nanosleep(&wait, NULL) != 0 && errno != EINTR)
            return errno;
    }
}

static void *bench_background(void *raw)
{
    struct bench_background_arg *arg = raw;
    pin_hmb_cpu(background_cpu);
    while (atomic_load(arg->start) == 0 && atomic_load(arg->stop) == 0) {
        if (park_background)
            nanosleep(&(struct timespec){.tv_nsec = 4000000}, NULL);
        else
            sched_yield();
    }
    volatile uint64_t value = 1;
    while (atomic_load(arg->stop) == 0) {
        for (unsigned i = 0; i < 16384; ++i)
            value = value * UINT64_C(2862933555777941757) + 3037000493u;
    }
    return value == 0 ? (void *)1 : NULL;
}

static void *bench_controller(void *raw)
{
    struct bench_controller_arg *arg = raw;
    struct bench_result *result = arg->result;
    result->entry = monotonic_ns();
    pin_hmb_cpu(control_cpu);
    result->pinned = monotonic_ns();
    int registered = 0;
    if (arg->managed == 2) {
        struct bench_sched_attr native = {.size = sizeof(native), .policy = 6, .flags = 1,
            .runtime = UINT64_C(9000000), .deadline = BENCH_DEADLINE_NS, .period = BENCH_PERIOD_NS};
        struct bench_sched_attr actual = {.size = sizeof(actual)};
        if (syscall(SYS_sched_setattr, 0, &native, 0) != 0 ||
            syscall(SYS_sched_getattr, 0, &actual, sizeof(actual), 0) != 0 ||
            actual.policy != native.policy || actual.runtime != native.runtime ||
            actual.deadline != native.deadline || actual.period != native.period ||
            actual.flags != native.flags) {
            printf("HMB_MATCHED_ERROR stage=native_deadline errno=%d policy=%u runtime=%" PRIu64
                   " deadline=%" PRIu64 " period=%" PRIu64 " flags=%" PRIu64 "\n", errno,
                   actual.policy, actual.runtime, actual.deadline, actual.period, actual.flags);
            result->failed = 1;
        }
    } else if (arg->managed == 1) {
        /* Reuse the parameter set exercised by the UPDATE correctness test.
         * This isolates policy behavior from unsupported-parameter failures. */
        struct emb_profile_v1 profile =
            make_profile(EMB_TASK_CLASS_BE, UINT64_C(5000000),
                         UINT64_C(9000000), BENCH_DEADLINE_NS,
                         BENCH_PERIOD_NS);
        int registered_policy = -1;
        if (ioctl(fd_shared, EMB_IOC_REGISTER, &profile) != 0 ||
            (registered_policy = observed_policy()) != 6) {
            printf("SCHED_BENCH_ERROR stage=managed_register errno=%d policy=%d\n",
                   errno, registered_policy);
            result->failed = 1;
        } else {
            registered = 1;
        }
    } else if (observed_policy() != SCHED_OTHER) {
        printf("SCHED_BENCH_ERROR stage=fair_policy errno=%d policy=%d\n",
               errno, observed_policy());
        result->failed = 1;
    }
    result->configured = monotonic_ns();
    atomic_store(&controller_configured, 1);
    while (atomic_load(arg->start) == 0 && atomic_load(arg->stop) == 0)
        sched_yield();
    result->released = monotonic_ns();
    result->epoch = arg->epoch;
    for (unsigned job = 0; job < BENCH_JOBS && !result->failed; ++job) {
        uint64_t release = arg->epoch + (uint64_t)job * BENCH_PERIOD_NS;
        if (job == 0) result->first_sleep = monotonic_ns();
        if ((use_relative_timer ? sleep_relative_hmb(release) : sleep_until(release)) != 0) {
            printf("SCHED_BENCH_ERROR stage=sleep managed=%d errno=%d\n",
                   arg->managed, errno);
            result->failed = 1;
            break;
        }
        uint64_t start = monotonic_ns();
        if (job == 0) result->first_wake = start;
        if (!start || burn_thread_cpu(BENCH_WORK_NS) != 0) {
            printf("SCHED_BENCH_ERROR stage=work managed=%d errno=%d\n",
                   arg->managed, errno);
            result->failed = 1;
            break;
        }
        uint64_t finish = monotonic_ns();
        if (finish < start || start < release) {
            printf("SCHED_BENCH_ERROR stage=clock managed=%d release=%" PRIu64
                   " start=%" PRIu64 " finish=%" PRIu64 "\n",
                   arg->managed, release, start, finish);
            result->failed = 1;
            break;
        }
        result->jitter[result->samples] = start - release;
        result->response[result->samples] = finish - release;
        result->misses += finish > release + BENCH_DEADLINE_NS;
        result->samples++;
    }
    if (registered && ioctl(fd_shared, EMB_IOC_UNREGISTER, 0) != 0) {
        printf("SCHED_BENCH_ERROR stage=managed_unregister errno=%d\n", errno);
        result->failed = 1;
    }
    atomic_store(arg->stop, result->failed ? 2 : 1);
    return NULL;
}

static int run_bench_group(int managed, struct bench_result *result)
{
    atomic_int start = 0;
    atomic_int stop = 0;
    pthread_t controller;
    pthread_t backgrounds[BENCH_BACKGROUND_THREADS];
    struct bench_background_arg background_arg = {&start, &stop};
    struct bench_controller_arg controller_arg = {
        .managed = managed,
        .epoch = monotonic_ns() + UINT64_C(200000000),
        .start = &start,
        .stop = &stop,
        .result = result,
    };
    if (!controller_arg.epoch)
        return -1;
    atomic_store(&controller_configured, 0);
    parent_before_bg = monotonic_ns();
    unsigned created = 0;
    for (; created < BENCH_BACKGROUND_THREADS; ++created) {
        int create_error = pthread_create(&backgrounds[created], NULL,
                                          bench_background, &background_arg);
        if (create_error != 0) {
            printf("SCHED_BENCH_ERROR stage=create_background index=%u error=%d\n",
                   created, create_error);
            break;
        }
    }
    int controller_error = 0;
    parent_after_bg = monotonic_ns();
    parent_before_ctl = monotonic_ns();
    if (created == BENCH_BACKGROUND_THREADS)
        controller_error = pthread_create(&controller, NULL, bench_controller,
                                          &controller_arg);
    parent_after_ctl = monotonic_ns();
    if (created != BENCH_BACKGROUND_THREADS || controller_error != 0) {
        if (controller_error != 0)
            printf("SCHED_BENCH_ERROR stage=create_controller error=%d\n",
                   controller_error);
        atomic_store(&stop, 2);
        atomic_store(&start, 1);
        for (unsigned i = 0; i < created; ++i)
            pthread_join(backgrounds[i], NULL);
        return -1;
    }
    if (ready_epoch) {
        while (!atomic_load(&controller_configured))
            nanosleep(&(struct timespec){.tv_nsec = 4000000}, NULL);
        controller_arg.epoch = monotonic_ns() + UINT64_C(200000000);
    }
    parent_release = monotonic_ns();
    atomic_store(&start, 1);
    pthread_join(controller, NULL);
    for (unsigned i = 0; i < BENCH_BACKGROUND_THREADS; ++i)
        pthread_join(backgrounds[i], NULL);
    int final_stop = atomic_load(&stop);
    if (result->failed || final_stop != 1)
        printf("SCHED_BENCH_ERROR stage=group_done managed=%d failed=%d stop=%d samples=%u\n",
               managed, result->failed, final_stop, result->samples);
    return result->failed || final_stop != 1 ? -1 : 0;
}

static int compare_u64(const void *left, const void *right)
{
    uint64_t a = *(const uint64_t *)left;
    uint64_t b = *(const uint64_t *)right;
    return (a > b) - (a < b);
}

static uint64_t percentile(uint64_t *values, unsigned count, unsigned percent)
{
    qsort(values, count, sizeof(*values), compare_u64);
    unsigned index = (count * percent + 99u) / 100u;
    if (index == 0)
        index = 1;
    return values[index - 1];
}

static int run_scheduler_benchmark(void)
{
    struct bench_result fair = {0}, managed = {0};
    for (unsigned round = 0; round < BENCH_ROUNDS; ++round) {
        struct bench_result first = {0}, second = {0};
        int first_managed = round & 1u;
        if (run_bench_group(first_managed, &first) != 0 ||
            run_bench_group(!first_managed, &second) != 0)
            return -1;
        struct bench_result *fair_run = first_managed ? &second : &first;
        struct bench_result *managed_run = first_managed ? &first : &second;
        if (fair.samples + fair_run->samples > BENCH_SAMPLES ||
            managed.samples + managed_run->samples > BENCH_SAMPLES)
            return -1;
        memcpy(fair.response + fair.samples, fair_run->response,
               fair_run->samples * sizeof(uint64_t));
        memcpy(fair.jitter + fair.samples, fair_run->jitter,
               fair_run->samples * sizeof(uint64_t));
        fair.samples += fair_run->samples;
        fair.misses += fair_run->misses;
        memcpy(managed.response + managed.samples, managed_run->response,
               managed_run->samples * sizeof(uint64_t));
        memcpy(managed.jitter + managed.samples, managed_run->jitter,
               managed_run->samples * sizeof(uint64_t));
        managed.samples += managed_run->samples;
        managed.misses += managed_run->misses;
    }
    if (fair.samples != BENCH_SAMPLES || managed.samples != BENCH_SAMPLES)
        return -1;
    printf("SCHED_BENCH group=linux-fair samples=%u misses=%u response_p95_ns=%" PRIu64
           " response_p99_ns=%" PRIu64 " jitter_p99_ns=%" PRIu64 "\n",
           fair.samples, fair.misses,
           percentile(fair.response, fair.samples, 95),
           percentile(fair.response, fair.samples, 99),
           percentile(fair.jitter, fair.samples, 99));
    printf("SCHED_BENCH group=embodied-edf-cbs samples=%u misses=%u response_p95_ns=%" PRIu64
           " response_p99_ns=%" PRIu64 " jitter_p99_ns=%" PRIu64 "\n",
           managed.samples, managed.misses,
           percentile(managed.response, managed.samples, 95),
           percentile(managed.response, managed.samples, 99),
           percentile(managed.jitter, managed.samples, 99));
    return 0;
}

int hmb_full_main(void)
{
    int fd = open("/dev/embodied", O_RDWR);
    if (fd < 0) {
        if (errno == ENOENT) {
            puts("SKIP: /dev/embodied absent (embodied feature disabled)");
            return 0;
        }
        printf("FAIL: open /dev/embodied (errno=%d: %s)\n", errno,
               strerror(errno));
        return 1;
    }
    fd_shared = fd;

    /* ---------- 基础 ABI ---------- */
    uint64_t version = 0;
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_GET_VERSION, &version) >= 0 &&
              version == EMB_ABI_VERSION,
          "GET_VERSION reports ABI v1");

    struct emb_info_v1 info;
    memset(&info, 0, sizeof(info));
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_GET_INFO, &info) >= 0 &&
              info.abi_version == EMB_ABI_VERSION,
          "GET_INFO returns a self-consistent snapshot");

    /* ---------- 注册/注销核心语义 ---------- */
    struct emb_profile_v1 profile =
        make_profile(EMB_TASK_CLASS_BE, 1000000ull, 2000000ull, 10000000ull,
                     20000000ull); /* 50‰ */
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_REGISTER, &profile) == 0,
          "REGISTER accepts a valid BE profile");

    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_REGISTER, &profile) == -1 && errno == EEXIST,
          "duplicate REGISTER is rejected with EEXIST");

    {
        struct emb_profile_v1 bad_flags =
            make_profile(EMB_TASK_CLASS_BE, 1000000ull, 2000000ull,
                         10000000ull, 20000000ull);
        bad_flags.flags = 1;
        errno = 0;
        CHECK(ioctl(fd, EMB_IOC_REGISTER, &bad_flags) == -1 &&
                  errno == EINVAL,
              "REGISTER rejects unknown flags with EINVAL");
    }
    {
        struct emb_profile_v1 inverted =
            make_profile(EMB_TASK_CLASS_BE, 3000000ull, 2000000ull,
                         10000000ull, 20000000ull);
        errno = 0;
        CHECK(ioctl(fd, EMB_IOC_REGISTER, &inverted) == -1 &&
                  errno == EINVAL,
              "REGISTER rejects runtime_lo > runtime_hi with EINVAL");
    }
    {
        /* HC 权限检查在重复检查之前：root（euid=0）过权限，然后撞 EEXIST。
         * 若权限判定翻转，此处会变成 EPERM，测试即失败。 */
        struct emb_profile_v1 hc =
            make_profile(EMB_TASK_CLASS_HC, 1000000ull, 2000000ull,
                         10000000ull, 20000000ull);
        errno = 0;
        CHECK(ioctl(fd, EMB_IOC_REGISTER, &hc) == -1 && errno == EEXIST,
              "HC REGISTER while registered reports EEXIST (root passes authz)");
    }

    /* ---------- UPDATE 重准入 ---------- */
    {
        struct emb_profile_v1 bigger =
            make_profile(EMB_TASK_CLASS_BE, 5000000ull, 8000000ull,
                         10000000ull, 20000000ull); /* 250‰ */
        errno = 0;
        CHECK(ioctl(fd, EMB_IOC_UPDATE, &bigger) == 0,
              "UPDATE re-admits a bigger budget");
    }
    {
        struct emb_profile_v1 broken =
            make_profile(EMB_TASK_CLASS_BE, 9000000ull, 3000000ull,
                         10000000ull, 20000000ull);
        errno = 0;
        CHECK(ioctl(fd, EMB_IOC_UPDATE, &broken) == -1 && errno == EINVAL,
              "UPDATE rejects an invalid profile with EINVAL");
    }
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_UPDATE, &profile) == 0,
          "UPDATE back to the original profile succeeds");

    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_UNREGISTER, 0) == 0,
          "UNREGISTER removes the registration");
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_UNREGISTER, 0) == -1 && errno == ENOENT,
          "duplicate UNREGISTER reports ENOENT");

    /* ---------- P2：JOB 计账与 LO/HI 状态机 ---------- */
    {
        struct emb_profile_v1 overload =
            make_profile(EMB_TASK_CLASS_BE, 10000000ull, 100000000ull,
                         300000000ull, 500000000ull); /* lo=10ms hi=100ms */
        errno = 0;
        CHECK(ioctl(fd, EMB_IOC_REGISTER, &overload) == 0,
              "REGISTER for the overload test");
    }

    CHECK(get_mode(fd) == MODE_LO, "initial mode is LO");

    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_JOB_BEGIN, 0) == 0, "JOB_BEGIN (in budget)");
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_JOB_BEGIN, 0) == -1 && errno == EINVAL,
          "duplicate JOB_BEGIN rejected while a job is active");
    /* TCG 下 guest 忙等会被放大（实测 10ms 报成 23.7ms），留足余量。 */
    busy_ms(5);
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_JOB_END, 0) == 0, "JOB_END (in budget)");
    CHECK(get_mode(fd) == MODE_LO, "mode stays LO after in-budget job");

    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_JOB_BEGIN, 0) == 0, "JOB_BEGIN (overrun)");
    busy_ms(150);
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_JOB_END, 0) == 0, "JOB_END (overrun)");
    CHECK(get_mode(fd) == MODE_HI, "overload detection switches LO->HI");

    int ok_first = run_budget_jobs(fd, RECOVERY_WINDOW);
    CHECK(ok_first == RECOVERY_WINDOW, "first recovery window runs cleanly");
    CHECK(get_mode(fd) == MODE_RECOVERING,
          "first window enters RECOVERING (graded, not a direct jump to LO)");

    int ok_second = run_budget_jobs(fd, RECOVERY_WINDOW);
    CHECK(ok_second == RECOVERY_WINDOW, "second recovery window runs cleanly");
    CHECK(get_mode(fd) == MODE_LO, "second window returns mode to LO");

    /* 三元时延：检测滞后与恢复总时长必须可从文本面导出且非零。 */
    uint64_t detect_lag = text_u64("detect_latency_ns");
    uint64_t recovery_total = text_u64("recovery_latency_ns");
    CHECK(detect_lag > 0, "detect_latency_ns exported on the text surface");
    CHECK(recovery_total > 0,
          "recovery_latency_ns exported on the text surface");
    CHECK(text_u64("last_excess_per_mille") > 0,
          "last_excess_per_mille exported after an overload");

    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_UNREGISTER, 0) == 0,
          "UNREGISTER after the overload test");
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_JOB_BEGIN, 0) == -1 && errno == ENOENT,
          "JOB_BEGIN without registration reports ENOENT");

    /* ---------- 超额准入（主线程 300‰ + 两个并发 worker）---------- */
    {
        struct emb_profile_v1 heavy =
            make_profile(EMB_TASK_CLASS_BE, 30000000ull, 30000000ull,
                         40000000ull, 100000000ull);
        errno = 0;
        CHECK(ioctl(fd, EMB_IOC_REGISTER, &heavy) == 0,
              "heavy profile #1 admitted (300 per mille)");
    }
    {
        int idx1 = 0, idx2 = 1;
        if (pthread_barrier_init(&heavy_barrier, NULL, 2) != 0) {
            printf("FAIL: barrier_init\n");
            failures++;
        } else {
            pthread_t p1, p2;
            int c1 = pthread_create(&p1, NULL, heavy_worker, &idx1);
            int c2 = pthread_create(&p2, NULL, heavy_worker, &idx2);
            if (c1 != 0 || c2 != 0) {
                printf("FAIL: pthread_create (%d,%d)\n", c1, c2);
                failures++;
            } else {
                pthread_join(p1, NULL);
                pthread_join(p2, NULL);
                int admitted = (heavy_outcome[0] >= 0) +
                               (heavy_outcome[1] >= 0);
                int denied = (heavy_outcome[0] == -EDQUOT) +
                             (heavy_outcome[1] == -EDQUOT);
                if (!(admitted + denied == 2 && admitted >= 1 &&
                      denied >= 1)) {
                    printf("FAIL detail: o1=%d o2=%d (EDQUOT=%d)\n",
                           heavy_outcome[0], heavy_outcome[1], EDQUOT);
                }
                CHECK(admitted + denied == 2 && admitted >= 1 &&
                          denied >= 1,
                      "concurrent over-capacity REGISTER is capped by U_CAP");
            }
            pthread_barrier_destroy(&heavy_barrier);
        }
    }
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_UNREGISTER, 0) == 0,
          "heavy profile #1 unregistered");

    /* ---------- 并发注册压测（8 线程 x 50 轮）---------- */
    {
        pthread_t workers[N_THREADS];
        struct thread_arg args[N_THREADS];
        int concurrency_ok = 1;
        for (int i = 0; i < N_THREADS; i++) {
            args[i].index = i;
            args[i].iterations = 50;
            thread_outcome[i] = 0;
            if (pthread_create(&workers[i], NULL, concurrent_worker,
                               &args[i]) != 0) {
                concurrency_ok = 0;
            }
        }
        for (int i = 0; i < N_THREADS; i++) {
            pthread_join(workers[i], NULL);
            if (thread_outcome[i] != 50) {
                concurrency_ok = 0;
                printf("  thread %d outcome=%d\n", i, thread_outcome[i]);
            }
        }
        CHECK(concurrency_ok,
              "8-thread concurrent REGISTER/UNREGISTER stress passes");
    }

    memset(&info, 0, sizeof(info));
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_GET_INFO, &info) >= 0,
          "GET_INFO still works after all tests");

    errno = 0;
    CHECK(run_scheduler_benchmark() == 0,
          "matched Fair versus Embodied EDF/CBS benchmark completes");

    close(fd);

    if (failures != 0) {
        printf("%d check(s) failed\n", failures);
        return 1;
    }
    puts("embodied-sched: all checks passed");
    return 0;
}

int main(int argc, char **argv)
{
    if (argc == 4 && strcmp(argv[3], "relative") == 0) use_relative_timer = 1;
    else if (argc == 4 && strcmp(argv[3], "park") == 0) park_background = 1;
    else if (argc == 4 && strcmp(argv[3], "ready") == 0) ready_epoch = 1;
    else if (argc != 3)
        return EXIT_FAILURE;
    if (strcmp(argv[1], "single") == 0) {
        background_cpu = 0;
    } else if (strcmp(argv[1], "host") == 0) {
        control_cpu = 10;
        background_cpu = 14;
    } else if (strcmp(argv[1], "split") != 0) {
        return EXIT_FAILURE;
    }
    int policy;
    if (strcmp(argv[2], "fair") == 0) {
        policy = 0;
    } else if (strcmp(argv[2], "managed") == 0) {
        policy = 1;
        fd_shared = open("/dev/embodied", O_RDONLY);
        if (fd_shared < 0) {
            perror("/dev/embodied");
            return EXIT_FAILURE;
        }
    } else if (strcmp(argv[2], "deadline") == 0) {
        policy = 2;
    } else {
        return EXIT_FAILURE;
    }
    struct bench_result result = {0};
    if (run_bench_group(policy, &result) != 0 || result.samples != BENCH_JOBS)
        return EXIT_FAILURE;
    printf("STARTUP_PARENT %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 "\n",
           parent_before_bg, parent_after_bg, parent_before_ctl, parent_after_ctl, parent_release);
    printf("STARTUP %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 "\n", result.entry, result.pinned, result.configured, result.released, result.epoch, result.first_sleep, result.first_wake);
    for (unsigned i = 0; i < result.samples; ++i)
        printf("HMB_DUAL_SAMPLE %u %" PRIu64 " %" PRIu64 "\n",
               i + 1, result.response[i], result.jitter[i]);
    printf("HMB_DUAL_PASSED samples=%u misses=%u\n", result.samples, result.misses);
    return EXIT_SUCCESS;
}
