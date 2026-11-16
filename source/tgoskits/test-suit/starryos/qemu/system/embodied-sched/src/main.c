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
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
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

int main(void)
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

    close(fd);

    if (failures != 0) {
        printf("%d check(s) failed\n", failures);
        return 1;
    }
    puts("embodied-sched: all checks passed");
    return 0;
}
