/*
 * P3 三模块联动闭环（hmb）：过载 -> HI -> buffer/accel 拒绝低关键请求
 * -> 分级恢复 -> LO -> 重新放行；再用消融开关验证 C-S 对照组。
 *
 * 这条用例是答辩演示链路的内核侧对应物：
 *   调度模式变化必须能被下游（缓冲、加速器）真实感知并改变准入结果，
 *   否则"C 组优于 A 组"就无从归因——这正是消融位要证明的边界。
 *
 * embodied feature 关闭时 /dev/embodied 不存在：打印 SKIP 并以 0 退出。
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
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
#define EMB_IOC_SET_ABLATION 9u
#define EMB_IOC_BUF_CREATE 16u
#define EMB_IOC_BUF_DESTROY 17u
#define EMB_IOC_BUF_QUERY 18u
#define EMB_IOC_ACC_SUBMIT 32u
#define EMB_IOC_ACC_CANCEL 33u
#define EMB_IOC_ACC_QUERY 34u

#define EMB_ABI_VERSION 1u

#define MODE_LO 0u
#define MODE_HI 1u
#define MODE_RECOVERING 2u

/* 消融位：关闭调度模式对下游的联动（C-S 组）。 */
#define ABLATION_SCHED_LINK (1u << 0)

#define CLASS_HC 0u
#define CLASS_BE 3u

/* 与内核常量对齐：每级恢复窗口 4。 */
#define RECOVERY_WINDOW 4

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

struct emb_buf_spec {
    uint32_t abi_version;
    uint32_t struct_size;
    uint32_t class;
    uint32_t flags;
    uint64_t size;
    uint64_t out_handle;
};

struct emb_acc_spec {
    uint32_t abi_version;
    uint32_t struct_size;
    uint32_t task_class;
    uint32_t flags;
    uint64_t deadline_ns;
    uint64_t duration_ns;
    uint64_t out_job_id;
};

_Static_assert(sizeof(struct emb_profile_v1) == 56, "profile ABI mismatch");
_Static_assert(sizeof(struct emb_buf_spec) == 32, "buf spec ABI mismatch");
_Static_assert(sizeof(struct emb_acc_spec) == 40, "acc spec ABI mismatch");

static int failures;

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

/* 文本观测面某个 key 的十进制值；取不到返回 0。 */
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

static uint32_t get_mode(int fd)
{
    uint32_t mode = 0xFFFFFFFFu;
    if (ioctl(fd, EMB_IOC_GET_MODE, &mode) < 0) {
        return 0xFFFFFFFFu;
    }
    return mode;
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

/* 建一个缓冲对象；成功时把 handle 写回 *out。 */
static int create_buf(int fd, uint32_t cls, uint64_t size, uint64_t *out)
{
    struct emb_buf_spec spec;
    memset(&spec, 0, sizeof(spec));
    spec.abi_version = EMB_ABI_VERSION;
    spec.struct_size = (uint32_t)sizeof(spec);
    spec.class = cls;
    spec.size = size;
    int rc = ioctl(fd, EMB_IOC_BUF_CREATE, &spec);
    if (rc == 0 && out != NULL) {
        *out = spec.out_handle;
    }
    return rc;
}

/* 提交一个加速作业（1ms 时长、5s 截止，不会瞬时过期）。 */
static int submit_job(int fd, uint32_t cls)
{
    struct emb_acc_spec spec;
    memset(&spec, 0, sizeof(spec));
    spec.abi_version = EMB_ABI_VERSION;
    spec.struct_size = (uint32_t)sizeof(spec);
    spec.task_class = cls;
    spec.deadline_ns = 5000000000ull;
    spec.duration_ns = 1000000ull;
    return ioctl(fd, EMB_IOC_ACC_SUBMIT, &spec);
}

/* 跑一个 in-budget job（画像 hi 预算 20ms，这里 5ms）。 */
static int run_short_job(int fd)
{
    if (ioctl(fd, EMB_IOC_JOB_BEGIN, 0) != 0) {
        return -1;
    }
    busy_ms(2);
    return ioctl(fd, EMB_IOC_JOB_END, 0);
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

    /* ---------- 0) 显式清零消融位：完整 C 组 ---------- */
    _Alignas(8) uint32_t ablate = 0;
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_SET_ABLATION, &ablate) == 0,
          "ablation cleared: full C group");

    /* ---------- 1) LO 基线：低关键请求应当放行 ---------- */
    uint64_t lo_handle = 0;
    errno = 0;
    CHECK(create_buf(fd, CLASS_BE, 4096, &lo_handle) == 0,
          "BE buffer accepted in LO");
    errno = 0;
    CHECK(submit_job(fd, CLASS_BE) == 0, "BE job accepted in LO");

    /* ---------- 2) 注册 BE 画像并注入过载 ---------- */
    struct emb_profile_v1 profile;
    memset(&profile, 0, sizeof(profile));
    profile.abi_version = EMB_ABI_VERSION;
    profile.struct_size = (uint32_t)sizeof(profile);
    profile.task_class = CLASS_BE;
    /* TCG 下 guest 忙等会被放大（实测约 2.4 倍），预算按 100ms 给足余量。 */
    profile.runtime_lo_ns = 10000000ull;   /* 10ms */
    profile.runtime_hi_ns = 100000000ull;  /* 100ms */
    profile.deadline_ns = 300000000ull;    /* 300ms */
    profile.period_ns = 500000000ull;      /* 500ms */
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_REGISTER, &profile) == 0, "BE profile registered");

    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_JOB_BEGIN, 0) == 0, "overload job begin");
    busy_ms(150);
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_JOB_END, 0) == 0, "overload job end");
    CHECK(get_mode(fd) == MODE_HI, "overload drives mode to HI");
    CHECK(text_u64("degrade_level") == 2,
          "degrade_level reads 2 in HI (linkage active)");

    /* ---------- 3) HI 下低关键请求被拒，高关键仍放行 ---------- */
    errno = 0;
    CHECK(create_buf(fd, CLASS_BE, 4096, NULL) == -1 && errno == EDQUOT,
          "BE buffer rejected in HI with EDQUOT");
    errno = 0;
    CHECK(submit_job(fd, CLASS_BE) == -1 && errno == EDQUOT,
          "BE job rejected in HI with EDQUOT");
    errno = 0;
    CHECK(submit_job(fd, CLASS_HC) == 0, "HC job still accepted in HI");

    /* ---------- 4) 分级恢复：两个窗口 ---------- */
    int ok_first = 0;
    for (int i = 0; i < RECOVERY_WINDOW; i++) {
        if (run_short_job(fd) == 0) {
            ok_first++;
        }
    }
    CHECK(ok_first == RECOVERY_WINDOW, "first recovery window runs cleanly");
    CHECK(get_mode(fd) == MODE_RECOVERING,
          "first window enters RECOVERING (graded recovery)");

    int ok_second = 0;
    for (int i = 0; i < RECOVERY_WINDOW; i++) {
        if (run_short_job(fd) == 0) {
            ok_second++;
        }
    }
    CHECK(ok_second == RECOVERY_WINDOW, "second recovery window runs cleanly");
    CHECK(get_mode(fd) == MODE_LO, "second window returns mode to LO");
    CHECK(text_u64("degrade_level") == 0, "degrade_level back to 0 in LO");

    /* ---------- 5) 恢复后重新放行 ---------- */
    errno = 0;
    CHECK(submit_job(fd, CLASS_BE) == 0, "BE job accepted again in LO");

    /* ---------- 6) 消融对照：C-S 组（模式照切，下游看不见）---------- */
    ablate = ABLATION_SCHED_LINK;
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_SET_ABLATION, &ablate) == 0,
          "ablation bit SCHED_LINK set");

    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_JOB_BEGIN, 0) == 0, "ablation overload begin");
    busy_ms(150);
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_JOB_END, 0) == 0, "ablation overload end");
    CHECK(get_mode(fd) == MODE_HI, "mode still switches to HI under ablation");
    CHECK(text_u64("degrade_level") == 0,
          "ablation hides degrade_level (C-S group has no linkage)");
    errno = 0;
    CHECK(submit_job(fd, CLASS_BE) == 0,
          "BE job accepted under ablation (linkage disabled)");

    /* ---------- 7) 收尾：关消融、注销、释放对象 ---------- */
    ablate = 0;
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_SET_ABLATION, &ablate) == 0,
          "ablation cleared at the end");
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_UNREGISTER, 0) == 0, "unregister at the end");
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_BUF_DESTROY, (unsigned long)lo_handle) == 0,
          "LO buffer destroyed at the end");

    close(fd);

    if (failures != 0) {
        printf("%d check(s) failed\n", failures);
        return 1;
    }
    puts("embodied-e2e: all linkage checks passed");
    return 0;
}
