/*
 * G1a 注册准入闭环的用户态验收（hmb，P1）。
 *
 * 覆盖：版本握手、注册成功、重复注册（EEXIST）、非法画像（EINVAL）、
 * 注销成功、重复注销（ENOENT）、注销后观测面仍可用。
 *
 * embodied feature 关闭时 /dev/embodied 不存在：打印 SKIP 并以 0 退出，
 * 保证上游基线回归不受影响。
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

/* ---- 项目私有 ABI（与 kernel/src/embodied/abi.rs 保持一致）---- */
#define EMB_IOC_GET_VERSION 1u
#define EMB_IOC_GET_INFO 2u
#define EMB_IOC_REGISTER 3u
#define EMB_IOC_UNREGISTER 4u

#define EMB_ABI_VERSION 1u
#define EMB_TASK_CLASS_BE 3u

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

#define CHECK(condition, message) do { \
    if (condition) { \
        printf("PASS: %s\n", message); \
    } else { \
        printf("FAIL: %s (errno=%d: %s)\n", message, errno, strerror(errno)); \
        failures++; \
    } \
} while (0)

static struct emb_profile_v1 default_profile(void)
{
    struct emb_profile_v1 profile = {
        .abi_version = EMB_ABI_VERSION,
        .struct_size = sizeof(struct emb_profile_v1),
        .task_class = EMB_TASK_CLASS_BE,
        .flags = 0,
        .runtime_lo_ns = 1000000,   /* 1 ms */
        .runtime_hi_ns = 2000000,   /* 2 ms */
        .deadline_ns = 10000000,    /* 10 ms */
        .period_ns = 20000000,      /* 20 ms */
        .cpu = 0,
        .reserved0 = 0,
    };
    return profile;
}

int main(void)
{
    int fd = open("/dev/embodied", O_RDWR);
    if (fd < 0) {
        if (errno == ENOENT) {
            puts("SKIP: /dev/embodied absent (embodied feature disabled)");
            return 0;
        }
        printf("FAIL: open /dev/embodied (errno=%d: %s)\n", errno, strerror(errno));
        return 1;
    }

    /* 1. 版本握手 */
    uint64_t version = 0;
    errno = 0;
    /* 返回值约定：有输出的命令返回写回字节数（>=0），无输出的命令返回 0。 */
    CHECK(ioctl(fd, EMB_IOC_GET_VERSION, &version) >= 0 && version == EMB_ABI_VERSION,
          "GET_VERSION reports ABI v1");

    /* 2. 观测面 */
    struct emb_info_v1 info;
    memset(&info, 0, sizeof(info));
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_GET_INFO, &info) >= 0 && info.abi_version == EMB_ABI_VERSION,
          "GET_INFO returns a self-consistent snapshot");

    /* 3. 合法注册 */
    struct emb_profile_v1 profile = default_profile();
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_REGISTER, &profile) == 0, "REGISTER accepts a valid BE profile");

    /* 4. 重复注册必须被拒绝 */
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_REGISTER, &profile) == -1 && errno == EEXIST,
          "duplicate REGISTER is rejected with EEXIST");

    /* 5. 未知 flag 位必须拒绝，不做静默忽略 */
    profile = default_profile();
    profile.flags = 1;
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_REGISTER, &profile) == -1 && errno == EINVAL,
          "REGISTER rejects unknown flags with EINVAL");

    /* 6. 预算约束 lo <= hi <= deadline <= period 必须校验 */
    profile = default_profile();
    profile.runtime_lo_ns = 3000000; /* lo > hi */
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_REGISTER, &profile) == -1 && errno == EINVAL,
          "REGISTER rejects runtime_lo > runtime_hi with EINVAL");

    /* 7. 注销 */
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_UNREGISTER, 0) == 0, "UNREGISTER removes the registration");

    /* 8. 重复注销：幂等语义明确（ENOENT，不静默成功） */
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_UNREGISTER, 0) == -1 && errno == ENOENT,
          "duplicate UNREGISTER reports ENOENT");

    /* 9. 注销后观测面仍可用 */
    memset(&info, 0, sizeof(info));
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_GET_INFO, &info) >= 0, "GET_INFO still works after unregister");

    close(fd);

    if (failures != 0) {
        printf("%d check(s) failed\n", failures);
        return 1;
    }
    puts("embodied-sched: all registration checks passed");
    return 0;
}
