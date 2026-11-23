/*
 * embodied-runtime 负载骨架（lcr，P0/P1）。
 *
 * 四类负载合并为单二进制，模式经 argv 选择：
 *   sensor / controller / background / burst
 * 不带参数时运行整套冒烟序列（fair + managed + 过载观测），用于合并树的验收。
 *
 * 公共行为：
 *   --managed  通过 /dev/embodied 注册画像并走 JOB_BEGIN/JOB_END 计账边界；
 *              设备缺失或注册失败会明确报错并以非 0 退出。
 *   --csv      每行输出 "CSV,<tag>,release_ns,start_ns,finish_ns,period_ns,deadline_ns"
 *              （lcr 冻结格式，方案 §10.2）。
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
#define EMB_IOC_GET_MODE 8u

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
        /* 忙等：受控 CPU 消耗，测量骨架用。 */
    }
}

static int fd_dev = -1;

static const char *class_name(uint32_t cls)
{
    switch (cls) {
    case EMB_TASK_CLASS_HC: return "HC";
    case EMB_TASK_CLASS_SC: return "SC";
    case EMB_TASK_CLASS_AI: return "AI";
    case EMB_TASK_CLASS_BE: return "BE";
    default: return "NA";
    }
}

static int register_profile(uint32_t cls, uint64_t lo, uint64_t hi,
                            uint64_t deadline, uint64_t period)
{
    _Alignas(8) struct emb_profile_v1 profile;
    memset(&profile, 0, sizeof profile);
    profile.abi_version = EMB_ABI_VERSION;
    profile.struct_size = (uint32_t)sizeof profile;
    profile.task_class = cls;
    profile.runtime_lo_ns = lo;
    profile.runtime_hi_ns = hi;
    profile.deadline_ns = deadline;
    profile.period_ns = period;
    if (ioctl(fd_dev, EMB_IOC_REGISTER, &profile) != 0) {
        printf("REGISTER_FAILED class=%s errno=%d\n", class_name(cls), errno);
        return -1;
    }
    return 0;
}

/* 周期负载主循环：periods 个周期，每周期 job 实际执行 work_ns。 */
static int run_periodic(const char *tag, uint64_t period_ms, uint64_t deadline_ms,
                        uint64_t work_ms, int periods, int use_device)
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
        if (use_device && ioctl(fd_dev, EMB_IOC_JOB_BEGIN, 0) != 0) {
            printf("JOB_BEGIN_FAILED tag=%s\n", tag);
            return -1;
        }
        busy_ns(work_ns);
        if (use_device && ioctl(fd_dev, EMB_IOC_JOB_END, 0) != 0) {
            printf("JOB_END_FAILED tag=%s\n", tag);
            return -1;
        }
        uint64_t finish = now_ns();
        printf("CSV,%s,%llu,%llu,%llu,%llu,%llu\n", tag,
               (unsigned long long)release, (unsigned long long)start,
               (unsigned long long)finish, (unsigned long long)period_ns,
               (unsigned long long)deadline_ns);
    }
    return 0;
}

static int read_mode(uint32_t *mode)
{
    _Alignas(8) uint32_t value = 0;
    /* 设备层 ioctl 成功时返回写回字节数（u32 = 4），不是 0。 */
    if (ioctl(fd_dev, EMB_IOC_GET_MODE, &value) < 0)
        return -1;
    *mode = value;
    return 0;
}

static void dump_counters(void)
{
    char buffer[4096];
    ssize_t total = pread(fd_dev, buffer, sizeof buffer - 1, 0);
    if (total <= 0) {
        printf("COUNTER_DUMP_FAILED errno=%d\n", errno);
        return;
    }
    buffer[(size_t)total] = '\0';
    char *line = buffer;
    while (*line != '\0') {
        char *end = strchr(line, '\n');
        if (end != NULL)
            *end = '\0';
        if (*line != '\0')
            printf("EMB_COUNTER %s\n", line);
        if (end == NULL)
            break;
        line = end + 1;
    }
}

/* 一次 managed 运行：注册 -> 周期 job -> 读模式 -> 注销。 */
static int managed_case(const char *tag, uint32_t cls, uint64_t lo, uint64_t hi,
                        uint64_t period_ms, uint64_t work_ms, int periods,
                        uint32_t expect_mode)
{
    uint64_t period_ns = period_ms * 1000000ull;
    if (register_profile(cls, lo, hi, period_ns, period_ns) != 0)
        return -1;
    printf("MANAGED_REGISTER_OK class=%s tag=%s\n", class_name(cls), tag);
    if (run_periodic(tag, period_ms, period_ms, work_ms, periods, 1) != 0) {
        (void)ioctl(fd_dev, EMB_IOC_UNREGISTER, 0);
        return -1;
    }
    uint32_t mode = 0;
    if (read_mode(&mode) != 0) {
        printf("GET_MODE_FAILED tag=%s errno=%d\n", tag, errno);
        (void)ioctl(fd_dev, EMB_IOC_UNREGISTER, 0);
        return -1;
    }
    printf("MODE_OBSERVED tag=%s mode=%u expected=%u\n", tag, mode, expect_mode);
    if (ioctl(fd_dev, EMB_IOC_UNREGISTER, 0) != 0) {
        printf("UNREGISTER_FAILED tag=%s\n", tag);
        return -1;
    }
    if (mode != expect_mode) {
        printf("MODE_MISMATCH tag=%s got=%u want=%u\n", tag, mode, expect_mode);
        return -1;
    }
    return 0;
}

static int suite(void)
{
    printf("RUNTIME_SUITE_BEGIN euid=%u\n", (unsigned)geteuid());
    if (run_periodic("sensor", 20, 15, 5, 20, 0) != 0)
        return 1;
    if (run_periodic("controller", 20, 10, 2, 20, 0) != 0)
        return 1;
    fd_dev = open("/dev/embodied", O_RDWR);
    if (fd_dev < 0) {
        printf("DEVICE_MISSING path=/dev/embodied errno=%d\n", errno);
        return 1;
    }
    /* 预算内：HC 画像 hi=4ms，工作 2ms，模式应停在 LO。 */
    if (managed_case("controller-lo", EMB_TASK_CLASS_HC, 2000000ull, 4000000ull,
                     20, 2, 10, 0) != 0)
        return 1;
    /* 过载：hi=1ms 但每 job 实际 ~2ms，模式应升到 HI。 */
    if (managed_case("controller-hi", EMB_TASK_CLASS_HC, 500000ull, 1000000ull,
                     20, 2, 5, 1) != 0)
        return 1;
    /* 另一个类别：BE 画像只占 lo 预算，验证多类共存与两级恢复。
     * 上一步把全局模式推到 HI；连续 4 个好 job 进 RECOVERING，再 4 个回 LO。
     * 因此这里跑 10 个周期，结束时应回到 LO。 */
    if (managed_case("background-be", EMB_TASK_CLASS_BE, 8000000ull, 12000000ull,
                     50, 8, 10, 0) != 0)
        return 1;
    dump_counters();
    printf("RUNTIME_SUITE_PASSED\n");
    return 0;
}

int main(int argc, char **argv)
{
    const char *mode = NULL;
    int managed = 0;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "sensor") == 0 || strcmp(argv[i], "controller") == 0 ||
            strcmp(argv[i], "background") == 0 || strcmp(argv[i], "burst") == 0) {
            mode = argv[i];
        } else if (strcmp(argv[i], "--managed") == 0) {
            managed = 1;
        }
    }

    if (mode == NULL)
        return suite();

    if (managed) {
        fd_dev = open("/dev/embodied", O_RDWR);
        if (fd_dev < 0) {
            printf("DEVICE_MISSING path=/dev/embodied errno=%d\n", errno);
            return 1;
        }
    }

    if (strcmp(mode, "sensor") == 0) {
        if (managed && register_profile(EMB_TASK_CLASS_SC, 5000000ull, 8000000ull,
                                        15000000ull, 20000000ull) != 0)
            return 1;
        if (run_periodic("sensor", 20, 15, 5, 20, managed) != 0)
            return 1;
    } else if (strcmp(mode, "controller") == 0) {
        if (managed && register_profile(EMB_TASK_CLASS_HC, 2000000ull, 4000000ull,
                                        10000000ull, 20000000ull) != 0)
            return 1;
        if (run_periodic("controller", 20, 10, 2, 20, managed) != 0)
            return 1;
    } else if (strcmp(mode, "background") == 0) {
        if (managed && register_profile(EMB_TASK_CLASS_BE, 8000000ull, 12000000ull,
                                        50000000ull, 100000000ull) != 0)
            return 1;
        if (run_periodic("background", 100, 50, 8, 10, managed) != 0)
            return 1;
    } else { /* burst：推理输入突发 */
        if (managed && register_profile(EMB_TASK_CLASS_AI, 1000000ull, 2000000ull,
                                        5000000ull, 10000000ull) != 0)
            return 1;
        for (int i = 0; i < 10; i++) {
            uint64_t release = now_ns();
            uint64_t start = release;
            if (managed && ioctl(fd_dev, EMB_IOC_JOB_BEGIN, 0) != 0)
                return 1;
            busy_ns(1000000ull);
            if (managed && ioctl(fd_dev, EMB_IOC_JOB_END, 0) != 0)
                return 1;
            uint64_t finish = now_ns();
            printf("CSV,burst,%llu,%llu,%llu,%llu,%llu\n",
                   (unsigned long long)release, (unsigned long long)start,
                   (unsigned long long)finish, 10000000ull, 5000000ull);
        }
    }

    if (managed && ioctl(fd_dev, EMB_IOC_UNREGISTER, 0) != 0)
        return 1;
    printf("embodied-runtime %s (%s) done\n", mode, managed ? "managed" : "fair");
    return 0;
}
