/*
 * G2b 加速器核心的用户态验收（xmj，P1-P2）。
 *
 * 覆盖（PLAN xmj P1/P2 验收）：
 *   - 排序规则：受信关键性 → 类内 deadline → 提交序号（完成顺序断言）
 *   - 有界队列满（EDQUOT/容量拒绝）
 *   - 取消语义：QUEUED 直达 CANCELED；RUNNING 置请求位完成转 CANCELED
 *   - 唯一终态：终态后重复操作拒绝；QUERY 幂等
 *   - EXPIRED：排队超截止期
 *
 * feature 关闭时 SKIP。
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

/* ---- 项目私有 ABI（与 kernel/src/embodied/abi.rs 保持一致）---- */
#define EMB_IOC_ACC_SUBMIT 32u
#define EMB_IOC_ACC_CANCEL 33u
#define EMB_IOC_ACC_QUERY 34u

#define EMB_ABI_VERSION 1u
#define ACC_CLASS_HC 0u
#define ACC_CLASS_SC 1u
#define ACC_CLASS_BE 3u

#define ACC_STATE_NEW 0u
#define ACC_STATE_QUEUED 1u
#define ACC_STATE_RUNNING 2u
#define ACC_STATE_COMPLETED 3u
#define ACC_STATE_CANCELED 4u
#define ACC_STATE_EXPIRED 5u
#define ACC_STATE_FAILED 6u

struct emb_acc_spec {
    uint32_t abi_version;
    uint32_t struct_size;
    uint32_t task_class;
    uint32_t flags;
    uint64_t deadline_ns;
    uint64_t duration_ns;
    uint64_t out_job_id;
};

struct emb_acc_status {
    uint32_t abi_version;
    uint32_t struct_size;
    uint32_t state;
    uint32_t flags;
    uint64_t job_id;
    uint64_t submitted_ns;
    uint64_t finished_ns;
};

_Static_assert(sizeof(struct emb_acc_spec) == 40, "acc spec ABI mismatch");
_Static_assert(sizeof(struct emb_acc_status) == 40, "acc status ABI mismatch");

static int failures;
static int fd;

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

static struct emb_acc_spec make_spec(uint32_t class, uint64_t deadline_ms,
                                     uint64_t duration_ms)
{
    struct emb_acc_spec spec = {
        .abi_version = EMB_ABI_VERSION,
        .struct_size = sizeof(struct emb_acc_spec),
        .task_class = class,
        .flags = 0,
        .deadline_ns = deadline_ms * 1000000ull,
        .duration_ns = duration_ms * 1000000ull,
        .out_job_id = 0,
    };
    return spec;
}

/* 轮询直到 job 到终态（软件后端是惰性推进，QUERY 驱动状态机）。 */
static int wait_terminal(uint64_t job_id, struct emb_acc_status *status,
                         int max_rounds)
{
    memset(status, 0, sizeof(*status));
    status->job_id = job_id;
    for (int i = 0; i < max_rounds; i++) {
        if (ioctl(fd, EMB_IOC_ACC_QUERY, status) < 0) {
            return -1;
        }
        if (status->state >= ACC_STATE_COMPLETED) {
            return 0;
        }
        usleep(10000);
    }
    return -2;
}

static uint64_t monotonic_ns(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0)
        return 0;
    return (uint64_t)now.tv_sec * 1000000000ull + (uint64_t)now.tv_nsec;
}

/* One software accelerator slot. Linux baseline is a normal FIFO worker;
 * managed mode uses the same BE/SC/HC submissions with criticality ordering. */
static void run_accel_benchmark(void)
{
    const uint64_t duration_ms[] = {500, 250, 20};
    const uint64_t deadline_ms[] = {2000, 1500, 700};
    const uint32_t classes[] = {ACC_CLASS_BE, ACC_CLASS_SC, ACC_CLASS_HC};
    uint64_t linux_response[3] = {0};
    uint64_t start = monotonic_ns();
    for (unsigned i = 0; i < 3; ++i) {
        usleep((useconds_t)(duration_ms[i] * 1000));
        linux_response[i] = monotonic_ns() - start;
    }
    unsigned linux_misses = 0;
    for (unsigned i = 0; i < 3; ++i)
        linux_misses += linux_response[i] > deadline_ms[i] * 1000000ull;

    struct emb_acc_spec jobs[3];
    int submitted = 1;
    for (unsigned i = 0; i < 3; ++i) {
        jobs[i] = make_spec(classes[i], deadline_ms[i], duration_ms[i]);
        if (ioctl(fd, EMB_IOC_ACC_SUBMIT, &jobs[i]) != 0)
            submitted = 0;
    }
    CHECK(submitted, "accel benchmark submits the matched BE/SC/HC workload");
    if (!submitted)
        return;

    struct emb_acc_status status[3];
    int completed = 1;
    for (unsigned i = 0; i < 3; ++i)
        if (wait_terminal(jobs[i].out_job_id, &status[i], 5000) != 0 ||
            status[i].state != ACC_STATE_COMPLETED)
            completed = 0;
    CHECK(completed, "accel benchmark reaches three completed terminal states");
    if (!completed)
        return;

    uint64_t managed_response[3];
    unsigned managed_misses = 0;
    for (unsigned i = 0; i < 3; ++i) {
        managed_response[i] = status[i].finished_ns - status[i].submitted_ns;
        managed_misses += managed_response[i] > deadline_ms[i] * 1000000ull;
    }
    int priority_order = status[0].finished_ns < status[2].finished_ns &&
                         status[2].finished_ns < status[1].finished_ns;

    printf("ACCEL_BENCH group=linux-fifo jobs=3 misses=%u "
           "hc_response_ns=%llu sc_response_ns=%llu order=BE-SC-HC\n",
           linux_misses, (unsigned long long)linux_response[2],
           (unsigned long long)linux_response[1]);
    printf("ACCEL_BENCH group=embodied-priority jobs=3 misses=%u "
           "hc_response_ns=%llu sc_response_ns=%llu order=%s\n",
           managed_misses, (unsigned long long)managed_response[2],
           (unsigned long long)managed_response[1],
           priority_order ? "BE-HC-SC" : "unexpected");

    CHECK(linux_response[2] > deadline_ms[2] * 1000000ull,
          "Linux FIFO makes the HC job miss its matched deadline");
    CHECK(managed_response[2] <= deadline_ms[2] * 1000000ull,
          "Embodied priority queue keeps the HC job within deadline");
    CHECK(priority_order, "Embodied queue runs HC before earlier SC work");
}

/* 参数校验：deadline=0 拒绝、未知类别拒绝。 */
static void test_param_validation(void)
{
    {
        struct emb_acc_spec spec = make_spec(ACC_CLASS_BE, 0, 10);
        errno = 0;
        CHECK(ioctl(fd, EMB_IOC_ACC_SUBMIT, &spec) == -1 && errno == EINVAL,
              "ACC_SUBMIT rejects deadline=0 with EINVAL");
    }
    {
        struct emb_acc_spec spec = make_spec(9u, 100, 10);
        errno = 0;
        CHECK(ioctl(fd, EMB_IOC_ACC_SUBMIT, &spec) == -1 && errno == EINVAL,
              "ACC_SUBMIT rejects unknown class with EINVAL");
    }
}

/* 排序：BE 长任务先占槽，SC 先提交、HC 后提交；完成顺序必须
 * A(BE,先占槽) → HC → SC（槽释放后 HC 关键性优先）。 */
static void test_ordering(void)
{
    struct emb_acc_spec a = make_spec(ACC_CLASS_BE, 2000, 500);
    struct emb_acc_spec sc = make_spec(ACC_CLASS_SC, 2000, 50);
    struct emb_acc_spec hc = make_spec(ACC_CLASS_HC, 2000, 50);
    errno = 0;
    int ok = ioctl(fd, EMB_IOC_ACC_SUBMIT, &a) == 0 &&
             ioctl(fd, EMB_IOC_ACC_SUBMIT, &sc) == 0 &&
             ioctl(fd, EMB_IOC_ACC_SUBMIT, &hc) == 0;
    CHECK(ok, "three jobs submitted (BE long, SC, HC)");
    if (!ok) {
        return;
    }

    struct emb_acc_status sa, ssc, shc;
    CHECK(wait_terminal(a.out_job_id, &sa, 5000) == 0,
          "job A (BE long) reaches a terminal state");
    CHECK(wait_terminal(sc.out_job_id, &ssc, 5000) == 0,
          "job SC reaches a terminal state");
    CHECK(wait_terminal(hc.out_job_id, &shc, 5000) == 0,
          "job HC reaches a terminal state");

    CHECK(sa.state == ACC_STATE_COMPLETED &&
              ssc.state == ACC_STATE_COMPLETED &&
              shc.state == ACC_STATE_COMPLETED,
          "all three jobs COMPLETED (not EXPIRED/CANCELED)");

    /* HC 的完成时刻必须早于 SC（同一 deadline 档，关键性优先）；
     * 而 BE 占槽在前，完成最早。 */
    CHECK(sa.finished_ns < shc.finished_ns &&
              shc.finished_ns < ssc.finished_ns,
          "completion order A(BE) < HC < SC (criticality ordering)");
}

/* 取消：QUEUED 直达 CANCELED；终态重复取消拒绝。 */
static void test_cancel_queued(void)
{
    /* 占住执行槽：一个 300ms 的 BE 任务。 */
    struct emb_acc_spec blocker = make_spec(ACC_CLASS_BE, 5000, 300);
    struct emb_acc_spec victim = make_spec(ACC_CLASS_SC, 5000, 50);
    if (ioctl(fd, EMB_IOC_ACC_SUBMIT, &blocker) != 0 ||
        ioctl(fd, EMB_IOC_ACC_SUBMIT, &victim) != 0) {
        CHECK(0, "cancel test setup: submit failed");
        return;
    }
    /* victim 应处于 QUEUED（执行槽被 blocker 占住）。 */
    struct emb_acc_status sv;
    memset(&sv, 0, sizeof(sv));
    sv.job_id = victim.out_job_id;
    ioctl(fd, EMB_IOC_ACC_QUERY, &sv);
    CHECK(sv.state == ACC_STATE_QUEUED, "victim is QUEUED while slot busy");

    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_ACC_CANCEL, victim.out_job_id) == 0,
          "CANCEL on QUEUED job succeeds");
    struct emb_acc_status after;
    memset(&after, 0, sizeof(after));
    after.job_id = victim.out_job_id;
    CHECK(ioctl(fd, EMB_IOC_ACC_QUERY, &after) >= 0 &&
              after.state == ACC_STATE_CANCELED,
          "victim state is CANCELED");

    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_ACC_CANCEL, victim.out_job_id) == -1 &&
              errno == EINVAL,
          "CANCEL on terminal job rejected with EINVAL");

    /* 清理 blocker。 */
    struct emb_acc_status sb;
    wait_terminal(blocker.out_job_id, &sb, 5000);
}

/* RUNNING 期间取消：完成时去重转 CANCELED。 */
static void test_cancel_running(void)
{
    struct emb_acc_spec job = make_spec(ACC_CLASS_BE, 5000, 400);
    if (ioctl(fd, EMB_IOC_ACC_SUBMIT, &job) != 0) {
        CHECK(0, "running-cancel setup: submit failed");
        return;
    }
    struct emb_acc_status s;
    memset(&s, 0, sizeof(s));
    s.job_id = job.out_job_id;
    /* 等它进 RUNNING。 */
    int running = 0;
    for (int i = 0; i < 100; i++) {
        ioctl(fd, EMB_IOC_ACC_QUERY, &s);
        if (s.state == ACC_STATE_RUNNING) {
            running = 1;
            break;
        }
        usleep(5000);
    }
    CHECK(running, "job reaches RUNNING");
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_ACC_CANCEL, job.out_job_id) == 0,
          "CANCEL on RUNNING job is accepted (cancel-requested)");
    CHECK(wait_terminal(job.out_job_id, &s, 5000) == 0 &&
              s.state == ACC_STATE_CANCELED,
          "RUNNING cancel-requested job completes as CANCELED");
}

/* 唯一终态：EXPIRED 后不能再迁移；QUERY 幂等。 */
static void test_unique_terminal(void)
{
    struct emb_acc_spec job = make_spec(ACC_CLASS_BE, 50, 10000);
    /* deadline 50ms < duration 10s：必然 EXPIRED（运行中超期）。 */
    CHECK(ioctl(fd, EMB_IOC_ACC_SUBMIT, &job) == 0,
          "expire-test job submitted (deadline < duration)");
    struct emb_acc_status s;
    CHECK(wait_terminal(job.out_job_id, &s, 5000) == 0,
          "expire-test job reaches a terminal state");
    CHECK(s.state == ACC_STATE_EXPIRED,
          "job that overruns its deadline is EXPIRED");
    struct emb_acc_status again;
    memset(&again, 0, sizeof(again));
    again.job_id = job.out_job_id;
    CHECK(ioctl(fd, EMB_IOC_ACC_QUERY, &again) >= 0 &&
              again.state == ACC_STATE_EXPIRED &&
              again.finished_ns == s.finished_ns,
          "QUERY is idempotent on a terminal job (unique terminal state)");
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_ACC_CANCEL, job.out_job_id) == -1 &&
              errno == EINVAL,
          "no state transition after terminal state");
}

/* 队列满：提交 32 个 1s 任务把队列填满，第 33 个拒绝。 */
static void test_bounded_queue(void)
{
    uint64_t ids[40];
    int submitted = 0;
    int rejected = 0;
    for (int i = 0; i < 40; i++) {
        struct emb_acc_spec spec = make_spec(ACC_CLASS_BE, 60000, 1000);
        if (ioctl(fd, EMB_IOC_ACC_SUBMIT, &spec) == 0) {
            ids[submitted++] = spec.out_job_id;
        } else if (errno == EDQUOT) {
            rejected++;
        } else {
            printf("FAIL: bounded queue unexpected errno=%d at %d\n", errno,
                   i);
            failures++;
            break;
        }
    }
    CHECK(rejected >= 1 && submitted >= 1,
          "bounded queue rejects beyond capacity with EDQUOT");
    /* 清理：全部取消（QUEUED 直达 CANCELED；RUNNING 的请求取消）。 */
    for (int i = 0; i < submitted; i++) {
        ioctl(fd, EMB_IOC_ACC_CANCEL, ids[i]);
    }
    /* 等所有 RUNNING 槽空出（时长 1s，最多两轮）。 */
    usleep(1100000);
    for (int i = 0; i < submitted; i++) {
        ioctl(fd, EMB_IOC_ACC_CANCEL, ids[i]);
    }
    usleep(1100000);
    for (int i = 0; i < submitted; i++) {
        ioctl(fd, EMB_IOC_ACC_CANCEL, ids[i]);
    }
}

/* 未知 job id 查询/取消拒绝。 */
static void test_unknown_job(void)
{
    struct emb_acc_status s;
    memset(&s, 0, sizeof(s));
    s.job_id = 0xDEADBEEFull;
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_ACC_QUERY, &s) == -1 && errno == ENOENT,
          "QUERY of unknown job id reports ENOENT");
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_ACC_CANCEL, 0xDEADBEEFull) == -1 &&
              errno == ENOENT,
          "CANCEL of unknown job id reports ENOENT");
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_ACC_CANCEL, 0) == -1 && errno == EINVAL,
          "CANCEL with job_id=0 rejected with EINVAL");
}

int main(void)
{
    fd = open("/dev/embodied", O_RDWR);
    if (fd < 0) {
        if (errno == ENOENT) {
            puts("SKIP: /dev/embodied absent (embodied feature disabled)");
            return 0;
        }
        printf("FAIL: open /dev/embodied (errno=%d: %s)\n", errno,
               strerror(errno));
        return 1;
    }

    test_param_validation();
    run_accel_benchmark();
    test_ordering();
    test_cancel_queued();
    test_cancel_running();
    test_unique_terminal();
    test_unknown_job();
    test_bounded_queue();

    close(fd);

    if (failures != 0) {
        printf("%d check(s) failed\n", failures);
        return 1;
    }
    puts("embodied-accel: all checks passed");
    return 0;
}
