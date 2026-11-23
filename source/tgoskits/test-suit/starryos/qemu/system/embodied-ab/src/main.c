/*
 * embodied-ab：G0 标准 3 的 A/B 两组基线数据采集（hmb）。
 *
 * 测试运行器不传命令行参数，所以本用例在单次运行内部完成整组矩阵：
 *   A 组（fair）    ：不注册画像，纯被动计时；
 *   B 组（managed） ：每类负载先 REGISTER 画像，JOB_BEGIN/JOB_END 包住工作段。
 * 每行输出 "CSV,<group>,<tag>,release_ns,start_ns,finish_ns,period_ns,deadline_ns"，
 * 与 tools/analyze/analyze.py --csv 的冻结格式兼容（多一列 group 前缀）。
 *
 * 画像预算按 QEMU-TCG 时序膨胀放宽（实测 10ms 忙等计到 23.7ms，约 ×2.4）：
 * 取 hi ≥ work×2.5 且 ΣC/T ≤ U_CAP=700‰，避免误触 LO->HI 污染基线。
 * 特性关闭时 /dev/embodied 不存在，managed 组自动退化为 fair 并打 NOTE 标记。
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

#define EMB_IOC_REGISTER 3u
#define EMB_IOC_UNREGISTER 4u
#define EMB_IOC_JOB_BEGIN 6u
#define EMB_IOC_JOB_END 7u

#define EMB_ABI_VERSION 1u
#define EMB_TASK_CLASS_HC 0u
#define EMB_TASK_CLASS_SC 1u
#define EMB_TASK_CLASS_AI 2u
#define EMB_TASK_CLASS_BE 3u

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

static uint64_t now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec;
}

static void busy_ns(uint64_t ns)
{
    uint64_t target = now_ns() + ns;
    while (now_ns() < target) {
    }
}

static int fd_dev = -1;

static int register_profile(uint32_t class, uint64_t lo, uint64_t hi,
                            uint64_t deadline, uint64_t period)
{
    struct emb_profile_v1 profile = {
        .abi_version = EMB_ABI_VERSION,
        .struct_size = sizeof(profile),
        .task_class = class,
        .flags = 0,
        .runtime_lo_ns = lo,
        .runtime_hi_ns = hi,
        .deadline_ns = deadline,
        .period_ns = period,
        .cpu = 0,
        .reserved0 = 0,
    };
    return ioctl(fd_dev, EMB_IOC_REGISTER, &profile);
}

static void emit(const char *group, const char *tag, uint64_t release,
                 uint64_t start, uint64_t finish, uint64_t period_ns,
                 uint64_t deadline_ns)
{
    printf("CSV,%s,%s,%llu,%llu,%llu,%llu,%llu\n", group, tag,
           (unsigned long long)release, (unsigned long long)start,
           (unsigned long long)finish, (unsigned long long)period_ns,
           (unsigned long long)deadline_ns);
}

/* 周期负载：periods 个周期，每周期忙等 work_ms，睡到释放点。 */
static void run_periodic(const char *group, const char *tag,
                         uint64_t period_ms, uint64_t deadline_ms,
                         uint64_t work_ms, int periods)
{
    uint64_t period_ns = period_ms * 1000000ull;
    uint64_t deadline_ns = deadline_ms * 1000000ull;
    uint64_t work_ns = work_ms * 1000000ull;
    uint64_t t0 = now_ns();
    for (int i = 0; i < periods; i++) {
        uint64_t release = t0 + (uint64_t)i * period_ns;
        while (now_ns() < release) {
        }
        uint64_t start = now_ns();
        if (fd_dev >= 0) {
            ioctl(fd_dev, EMB_IOC_JOB_BEGIN, 0);
        }
        busy_ns(work_ns);
        if (fd_dev >= 0) {
            ioctl(fd_dev, EMB_IOC_JOB_END, 0);
        }
        uint64_t finish = now_ns();
        emit(group, tag, release, start, finish, period_ns, deadline_ns);
    }
}

/* 画像按 (class, work) 预设：hi ≥ work×2.5（TCG 余量），ΣC/T ≤ 700‰。 */
static void register_for(const char *tag)
{
    int rc;
    if (strcmp(tag, "sensor") == 0) {
        rc = register_profile(EMB_TASK_CLASS_SC, 5000000ull, 15000000ull,
                              30000000ull, 40000000ull);
    } else if (strcmp(tag, "controller") == 0) {
        rc = register_profile(EMB_TASK_CLASS_HC, 2000000ull, 8000000ull,
                              20000000ull, 40000000ull);
    } else if (strcmp(tag, "background") == 0) {
        rc = register_profile(EMB_TASK_CLASS_BE, 8000000ull, 25000000ull,
                              100000000ull, 200000000ull);
    } else { /* burst */
        rc = register_profile(EMB_TASK_CLASS_AI, 1000000ull, 10000000ull,
                              20000000ull, 50000000ull);
    }
    if (rc != 0) {
        printf("NOTE: register %s failed (errno=%d), rows stay fair-shaped\n",
               tag, errno);
    }
}

static void run_workload(const char *group, const char *tag, int managed)
{
    if (managed && fd_dev >= 0) {
        register_for(tag);
    }
    if (strcmp(tag, "sensor") == 0) {
        run_periodic(group, tag, 40, 30, 5, 15);
    } else if (strcmp(tag, "controller") == 0) {
        run_periodic(group, tag, 40, 20, 2, 15);
    } else if (strcmp(tag, "background") == 0) {
        run_periodic(group, tag, 200, 100, 8, 6);
    } else { /* burst：10 个 1ms 短 job，无周期节拍 */
        for (int i = 0; i < 10; i++) {
            uint64_t release = now_ns();
            if (fd_dev >= 0) {
                ioctl(fd_dev, EMB_IOC_JOB_BEGIN, 0);
            }
            busy_ns(1000000ull);
            if (fd_dev >= 0) {
                ioctl(fd_dev, EMB_IOC_JOB_END, 0);
            }
            emit(group, tag, release, release, now_ns(), 50000000ull,
                 20000000ull);
        }
    }
    if (managed && fd_dev >= 0) {
        ioctl(fd_dev, EMB_IOC_UNREGISTER, 0);
    }
}

int main(void)
{
    fd_dev = open("/dev/embodied", O_RDWR);
    if (fd_dev < 0) {
        printf("NOTE: /dev/embodied unavailable, B group degrades to fair\n");
        fd_dev = -1;
    }

    const char *tags[4] = { "sensor", "controller", "background", "burst" };
    for (int g = 0; g < 2; g++) {
        const char *group = (g == 0) ? "A-fair" : "B-managed";
        printf("AB,group,%s,begin\n", group);
        for (int t = 0; t < 4; t++) {
            run_workload(group, tags[t], g == 1);
        }
        printf("AB,group,%s,end\n", group);
    }

    if (fd_dev >= 0) {
        close(fd_dev);
    }
    printf("embodied-ab: collection done\n");
    return 0;
}
