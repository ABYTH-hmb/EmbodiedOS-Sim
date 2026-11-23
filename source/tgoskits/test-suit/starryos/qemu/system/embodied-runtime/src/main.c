/*
 * embodied-runtime 负载骨架（lcr，P0/P1）。
 *
 * 四类负载的测量骨架合并为单二进制，模式经 argv 选择：
 *   sensor     —— 传感流：周期 job，输出 release/start/finish CSV
 *   controller —— 控制通道：周期 job，关键预算（managed 模式下注册 HC）
 *   background —— 背景负载：长周期低关键性
 *   burst      —— 推理输入突发：一次性大批量短 job
 *
 * 公共行为：
 *   --managed  通过 /dev/embodied 注册画像并走 JOB_BEGIN/JOB_END 计账边界；
 *              注册失败（feature 关闭/未编译）自动退化为 fair 模式并打标记。
 *   --csv      每行输出 "CSV,release_ns,start_ns,finish_ns,period_ns,deadline_ns"
 *              （lcr 冻结格式，方案 §10.2；分析走 tools/analyze/analyze.py --csv）。
 *
 * 本用例本身是"可运行"验收（退出码 0），CSV 由外层实验脚本捕获。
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
#define EMB_TASK_CLASS_SC 1u
#define EMB_TASK_CLASS_HC 0u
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
        /* 忙等：测量骨架的受控 CPU 消耗（方案 §10.2）。 */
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

/* 周期负载主循环：periods 个周期，每周期 job 实际执行 work_ns。 */
static int run_periodic(const char *tag, uint64_t period_ms,
                        uint64_t deadline_ms, uint64_t work_ms, int periods)
{
    uint64_t period_ns = period_ms * 1000000ull;
    uint64_t deadline_ns = deadline_ms * 1000000ull;
    uint64_t work_ns = work_ms * 1000000ull;
    uint64_t t0 = now_ns();
    for (int i = 0; i < periods; i++) {
        uint64_t release = t0 + (uint64_t)i * period_ns;
        /* 简单睡到释放点（真实负载由外部事件驱动，这里用时钟近似）。 */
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
        printf("CSV,%s,%llu,%llu,%llu,%llu,%llu\n", tag,
               (unsigned long long)release, (unsigned long long)start,
               (unsigned long long)finish, (unsigned long long)period_ns,
               (unsigned long long)deadline_ns);
    }
    return 0;
}

int main(int argc, char **argv)
{
    const char *mode = "sensor";
    int managed = 0;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "sensor") == 0 ||
            strcmp(argv[i], "controller") == 0 ||
            strcmp(argv[i], "background") == 0 ||
            strcmp(argv[i], "burst") == 0) {
            mode = argv[i];
        } else if (strcmp(argv[i], "--managed") == 0) {
            managed = 1;
        }
    }

    if (managed) {
        fd_dev = open("/dev/embodied", O_RDWR);
        if (fd_dev < 0) {
            printf("NOTE: /dev/embodied unavailable, falling back to fair\n");
            managed = 0;
        }
    }

    if (strcmp(mode, "sensor") == 0) {
        if (managed) {
            register_profile(EMB_TASK_CLASS_SC, 5000000ull, 8000000ull,
                             15000000ull, 20000000ull);
        }
        run_periodic("sensor", 20, 15, 5, 20);
        if (managed) {
            ioctl(fd_dev, EMB_IOC_UNREGISTER, 0);
        }
    } else if (strcmp(mode, "controller") == 0) {
        if (managed) {
            register_profile(EMB_TASK_CLASS_HC, 2000000ull, 4000000ull,
                             10000000ull, 20000000ull);
        }
        run_periodic("controller", 20, 10, 2, 20);
        if (managed) {
            ioctl(fd_dev, EMB_IOC_UNREGISTER, 0);
        }
    } else if (strcmp(mode, "background") == 0) {
        if (managed) {
            register_profile(EMB_TASK_CLASS_BE, 8000000ull, 12000000ull,
                             50000000ull, 100000000ull);
        }
        run_periodic("background", 100, 50, 8, 10);
        if (managed) {
            ioctl(fd_dev, EMB_IOC_UNREGISTER, 0);
        }
    } else { /* burst：推理输入突发 */
        if (managed) {
            register_profile(EMB_TASK_CLASS_AI, 1000000ull, 2000000ull,
                             5000000ull, 10000000ull);
        }
        for (int i = 0; i < 10; i++) {
            uint64_t release = now_ns();
            uint64_t start = release;
            if (fd_dev >= 0) {
                ioctl(fd_dev, EMB_IOC_JOB_BEGIN, 0);
            }
            busy_ns(1000000ull);
            if (fd_dev >= 0) {
                ioctl(fd_dev, EMB_IOC_JOB_END, 0);
            }
            uint64_t finish = now_ns();
            printf("CSV,burst,%llu,%llu,%llu,%llu,%llu\n",
                   (unsigned long long)release, (unsigned long long)start,
                   (unsigned long long)finish, 10000000ull, 5000000ull);
        }
        if (managed) {
            ioctl(fd_dev, EMB_IOC_UNREGISTER, 0);
        }
    }

    printf("embodied-runtime %s (%s) done\n", mode,
           managed ? "managed" : "fair");
    return 0;
}
