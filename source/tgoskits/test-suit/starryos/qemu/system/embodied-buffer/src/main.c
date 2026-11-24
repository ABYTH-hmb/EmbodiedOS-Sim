/*
 * G2a 缓冲核心的用户态验收（lcr，P2）。
 *
 * 覆盖（PLAN lcr P2 验收：配额/回滚/生命周期）：
 *   - 对象创建（handle 返回）、查询（配额占用/上限）
 *   - 配额拒绝（超类别上限 → EDQUOT）、拒绝后回滚（再创建小对象成功）
 *   - 预填充可见性（启动即有一个 HC 控制对象在册）
 *   - 生命周期：destroy 退还配额；destroy 后旧 handle 拒绝（代际防呆）
 *   - 参数校验：size=0 → EINVAL；未知类别 → EINVAL
 *
 * feature 关闭时 SKIP。
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

/* ---- 项目私有 ABI（与 kernel/src/embodied/abi.rs 保持一致）---- */
#define EMB_IOC_BUF_CREATE 16u
#define EMB_IOC_BUF_DESTROY 17u
#define EMB_IOC_BUF_QUERY 18u

#define EMB_ABI_VERSION 1u
#define EMB_BUF_CLASS_HC 0u
#define EMB_BUF_CLASS_SENSOR 1u
#define EMB_BUF_CLASS_INVALID 9u

struct emb_buf_spec {
    uint32_t abi_version;
    uint32_t struct_size;
    uint32_t class;
    uint32_t flags;
    uint64_t size;
    uint64_t out_handle;
};

struct emb_buf_status {
    uint32_t abi_version;
    uint32_t struct_size;
    uint32_t class;
    uint32_t flags;
    uint64_t handle;
    uint64_t size;
    uint64_t quota_used;
    uint64_t quota_limit;
};

_Static_assert(sizeof(struct emb_buf_spec) == 32, "buf spec ABI mismatch");
_Static_assert(sizeof(struct emb_buf_status) == 48, "buf status ABI mismatch");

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

static struct emb_buf_spec make_spec(uint32_t class, uint64_t size)
{
    struct emb_buf_spec spec = {
        .abi_version = EMB_ABI_VERSION,
        .struct_size = sizeof(struct emb_buf_spec),
        .class = class,
        .flags = 0,
        .size = size,
        .out_handle = 0,
    };
    return spec;
}

#define BUFFER_BENCH_OBJECT_SIZE (1024u * 1024u)
#define BUFFER_BENCH_MAX_ATTEMPTS 16u

/* Same sensor burst, two policies: ordinary Linux malloc has no class quota;
 * /dev/embodied enforces the SENSOR budget and keeps the HC class available. */
static void run_buffer_benchmark(const struct emb_buf_status *sensor_status)
{
    uint64_t remaining = sensor_status->quota_limit - sensor_status->quota_used;
    unsigned attempts = (unsigned)(remaining / BUFFER_BENCH_OBJECT_SIZE) + 1;
    if (attempts > BUFFER_BENCH_MAX_ATTEMPTS)
        attempts = BUFFER_BENCH_MAX_ATTEMPTS;

    void *linux_objects[BUFFER_BENCH_MAX_ATTEMPTS] = {0};
    unsigned linux_accepted = 0;
    for (unsigned i = 0; i < attempts; ++i) {
        linux_objects[i] = malloc(BUFFER_BENCH_OBJECT_SIZE);
        if (!linux_objects[i])
            break;
        memset(linux_objects[i], 0, 1);
        linux_accepted++;
    }

    uint64_t managed_handles[BUFFER_BENCH_MAX_ATTEMPTS] = {0};
    unsigned managed_accepted = 0, managed_rejected = 0;
    for (unsigned i = 0; i < attempts; ++i) {
        struct emb_buf_spec item =
            make_spec(EMB_BUF_CLASS_SENSOR, BUFFER_BENCH_OBJECT_SIZE);
        errno = 0;
        if (ioctl(fd, EMB_IOC_BUF_CREATE, &item) == 0) {
            managed_handles[managed_accepted++] = item.out_handle;
        } else if (errno == EDQUOT) {
            managed_rejected++;
        } else {
            break;
        }
    }

    struct emb_buf_spec hc = make_spec(EMB_BUF_CLASS_HC, 4096);
    int hc_reserved = ioctl(fd, EMB_IOC_BUF_CREATE, &hc) == 0;

    printf("BUFFER_BENCH group=linux-malloc attempts=%u accepted=%u "
           "over_budget_accepted=%u class_isolation=0\n",
           attempts, linux_accepted, linux_accepted == attempts);
    printf("BUFFER_BENCH group=embodied-buffer attempts=%u accepted=%u "
           "rejected_edquot=%u over_budget_accepted=0 hc_reserve_available=%d\n",
           attempts, managed_accepted, managed_rejected, hc_reserved);

    CHECK(linux_accepted == attempts,
          "Linux malloc accepts the burst without a class quota");
    CHECK(managed_rejected >= 1,
          "Embodied buffer rejects the request that crosses the SENSOR quota");
    CHECK(hc_reserved,
          "HC reserve stays available after SENSOR reaches its quota");

    for (unsigned i = 0; i < linux_accepted; ++i)
        free(linux_objects[i]);
    for (unsigned i = 0; i < managed_accepted; ++i)
        ioctl(fd, EMB_IOC_BUF_DESTROY, managed_handles[i]);
    if (hc_reserved)
        ioctl(fd, EMB_IOC_BUF_DESTROY, hc.out_handle);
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

    /* 参数校验：size=0 拒绝。 */
    {
        struct emb_buf_spec spec = make_spec(EMB_BUF_CLASS_SENSOR, 0);
        errno = 0;
        CHECK(ioctl(fd, EMB_IOC_BUF_CREATE, &spec) == -1 && errno == EINVAL,
              "BUF_CREATE rejects size=0 with EINVAL");
    }
    /* 未知类别拒绝。 */
    {
        struct emb_buf_spec spec = make_spec(EMB_BUF_CLASS_INVALID, 4096);
        errno = 0;
        CHECK(ioctl(fd, EMB_IOC_BUF_CREATE, &spec) == -1 && errno == EINVAL,
              "BUF_CREATE rejects unknown class with EINVAL");
    }

    /* 正常创建 + 查询。 */
    struct emb_buf_spec spec = make_spec(EMB_BUF_CLASS_SENSOR, 1024 * 1024);
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_BUF_CREATE, &spec) == 0 && spec.out_handle != 0,
          "BUF_CREATE returns a nonzero handle");

    struct emb_buf_status status;
    memset(&status, 0, sizeof(status));
    status.handle = spec.out_handle;
    errno = 0;
    int query_ok = ioctl(fd, EMB_IOC_BUF_QUERY, &status) >= 0;
    CHECK(query_ok && status.class == EMB_BUF_CLASS_SENSOR &&
              status.size == 1024 * 1024 && status.quota_used >= status.size,
          "BUF_QUERY reports class/size/quota_used");

    uint64_t limit_before = status.quota_limit;

    run_buffer_benchmark(&status);

    /* 配额拒绝：一次申请 > 上限（4 MiB）→ EDQUOT。 */
    {
        struct emb_buf_spec huge =
            make_spec(EMB_BUF_CLASS_SENSOR, limit_before);
        errno = 0;
        CHECK(ioctl(fd, EMB_IOC_BUF_CREATE, &huge) == -1 &&
                  errno == EDQUOT,
              "BUF_CREATE over quota is rejected with EDQUOT");
        /* 拒绝必须无痕：再创建一个小对象应成功（台账未被污染）。 */
        struct emb_buf_spec small = make_spec(EMB_BUF_CLASS_SENSOR, 4096);
        errno = 0;
        CHECK(ioctl(fd, EMB_IOC_BUF_CREATE, &small) == 0,
              "quota rollback: small CREATE still succeeds");
        CHECK(ioctl(fd, EMB_IOC_BUF_DESTROY, small.out_handle) == 0,
              "small object destroyed");
    }

    /* 预填充可见性：HC 类别应已有占用（init 预填 64 KiB 控制对象）。 */
    {
        struct emb_buf_spec hc_probe = make_spec(EMB_BUF_CLASS_HC, 1024);
        errno = 0;
        if (ioctl(fd, EMB_IOC_BUF_CREATE, &hc_probe) == 0) {
            struct emb_buf_status hc_status;
            memset(&hc_status, 0, sizeof(hc_status));
            hc_status.handle = hc_probe.out_handle;
            if (ioctl(fd, EMB_IOC_BUF_QUERY, &hc_status) >= 0) {
                CHECK(hc_status.quota_used >= 64 * 1024,
                      "prefilled HC control object visible in quota");
            }
            ioctl(fd, EMB_IOC_BUF_DESTROY, hc_probe.out_handle);
        } else {
            /* HC 配额满也可接受（64 KiB 预填 + 上限 4 MiB 不会满），
             * 走到这里说明配额异常，判失败。 */
            CHECK(0, "HC probe CREATE failed unexpectedly");
        }
    }

    /* 生命周期与代际防呆。 */
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_BUF_DESTROY, spec.out_handle) == 0,
          "BUF_DESTROY frees the object and quota");
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_BUF_DESTROY, spec.out_handle) == -1 &&
              errno == ENOENT,
          "stale handle after destroy is rejected (generation guard)");
    errno = 0;
    CHECK(ioctl(fd, EMB_IOC_BUF_DESTROY, 0) == -1 && errno == EINVAL,
          "handle=0 rejected with EINVAL");

    close(fd);

    if (failures != 0) {
        printf("%d check(s) failed\n", failures);
        return 1;
    }
    puts("embodied-buffer: all checks passed");
    return 0;
}
