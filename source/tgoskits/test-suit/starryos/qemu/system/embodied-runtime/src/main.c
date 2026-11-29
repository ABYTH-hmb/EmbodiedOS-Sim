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
#include <sys/mman.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#include "libembodied.h"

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
    case EMB_CLASS_HC: return "HC";
    case EMB_CLASS_SC: return "SC";
    case EMB_CLASS_AI: return "AI";
    case EMB_CLASS_BE: return "BE";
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

/* ---- 受管缓冲数据面用例（P3）---- */

#define BUFFER_CASE_SIZE 8192ull
#define BUFFER_KEEP_SIZE 4096ull
#define BUFFER_CHILD_SIZE 65536ull

/* 从文本观测面里取单个计数器（"key value" 行，key 后跟一个空格）。 */
static int counter_value(const char *key, uint64_t *out)
{
    char buf[4096];
    ssize_t n = pread(fd_dev, buf, sizeof buf - 1, 0);
    if (n <= 0)
        return -1;
    buf[n] = '\0';
    size_t key_len = strlen(key);
    for (char *line = buf; line && *line;) {
        if (strncmp(line, key, key_len) == 0 && line[key_len] == ' ') {
            *out = strtoull(line + key_len + 1, NULL, 10);
            return 0;
        }
        line = strchr(line, '\n');
        if (line)
            line++;
    }
    return -1;
}

static int buf_create(uint32_t cls, uint64_t size, uint64_t *handle)
{
    _Alignas(8) struct emb_buf_spec spec;
    memset(&spec, 0, sizeof spec);
    spec.abi_version = EMB_ABI_VERSION;
    spec.struct_size = (uint32_t)sizeof spec;
    spec.task_class = cls;
    spec.size = size;
    if (ioctl(fd_dev, EMB_IOC_BUF_CREATE, &spec) != 0)
        return -1;
    *handle = spec.out_handle;
    return 0;
}

static int buf_query(uint64_t handle, struct emb_buf_status *status)
{
    _Alignas(8) struct emb_buf_status value;
    memset(&value, 0, sizeof value);
    value.abi_version = EMB_ABI_VERSION;
    value.struct_size = (uint32_t)sizeof value;
    value.handle = handle;
    if (ioctl(fd_dev, EMB_IOC_BUF_QUERY, &value) < 0)
        return -1;
    *status = value;
    return 0;
}

static int buf_query_used(uint64_t handle, uint64_t *used, uint64_t *limit)
{
    struct emb_buf_status status;
    if (buf_query(handle, &status) != 0)
        return -1;
    *used = status.quota_used;
    *limit = status.quota_limit;
    return 0;
}

static void fill_pattern(unsigned char *ptr, size_t size)
{
    for (size_t i = 0; i < size; i++)
        ptr[i] = (unsigned char)((i * 7u + 3u) & 0xFFu);
}

static int check_pattern(const unsigned char *ptr, size_t size)
{
    for (size_t i = 0; i < size; i++) {
        if (ptr[i] != (unsigned char)((i * 7u + 3u) & 0xFFu))
            return -1;
    }
    return 0;
}

/* 分配 -> 映射 -> 写读 -> destroy 后映射仍可读 -> munmap 后配额回收 ->
 * 旧句柄映射被拒 -> 超额申请被拒。 */
static int buffer_case(void)
{
    uint64_t keep = 0;
    uint64_t mapped = 0;
    uint64_t used = 0;
    uint64_t limit = 0;
    size_t size = (size_t)BUFFER_CASE_SIZE;

    if (buf_create(EMB_CLASS_HC, BUFFER_KEEP_SIZE, &keep) != 0) {
        printf("BUFFER_CREATE_FAILED tag=keep errno=%d\n", errno);
        return 1;
    }
    if (buf_query_used(keep, &used, &limit) != 0) {
        printf("BUFFER_QUERY_FAILED tag=keep errno=%d\n", errno);
        return 1;
    }
    uint64_t base = used;
    printf("BUFFER_ACCOUNTING_BASE used=%llu limit=%llu\n",
           (unsigned long long)used, (unsigned long long)limit);

    if (buf_create(EMB_CLASS_HC, BUFFER_CASE_SIZE, &mapped) != 0) {
        printf("BUFFER_CREATE_FAILED tag=mapped errno=%d\n", errno);
        return 1;
    }
    if (buf_query_used(keep, &used, &limit) != 0) {
        printf("BUFFER_QUERY_FAILED tag=keep errno=%d\n", errno);
        return 1;
    }
    if (used != base + BUFFER_CASE_SIZE) {
        printf("BUFFER_ACCOUNTING_MISMATCH used=%llu expected=%llu\n",
               (unsigned long long)used,
               (unsigned long long)(base + BUFFER_CASE_SIZE));
        return 1;
    }
    printf("BUFFER_ACCOUNTING_CHARGED used=%llu\n", (unsigned long long)used);

    void *ptr = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, fd_dev,
                     (off_t)(mapped << 12));
    if (ptr == MAP_FAILED) {
        printf("BUFFER_MMAP_FAILED errno=%d\n", errno);
        return 1;
    }
    printf("BUFFER_MAPPED handle=%llu offset=%llu\n",
           (unsigned long long)mapped,
           (unsigned long long)(mapped << 12));
    fill_pattern(ptr, size);
    if (check_pattern(ptr, size) != 0) {
        printf("BUFFER_PATTERN_MISMATCH\n");
        return 1;
    }
    printf("BUFFER_PATTERN_OK bytes=%zu\n", size);

    if (ioctl(fd_dev, EMB_IOC_BUF_DESTROY, (unsigned long)mapped) != 0) {
        printf("BUFFER_DESTROY_FAILED errno=%d\n", errno);
        return 1;
    }
    if (buf_query_used(keep, &used, &limit) != 0) {
        printf("BUFFER_QUERY_FAILED tag=keep errno=%d\n", errno);
        return 1;
    }
    if (used != base + BUFFER_CASE_SIZE) {
        printf("BUFFER_RECLAIM_EARLY used=%llu expected=%llu\n",
               (unsigned long long)used,
               (unsigned long long)(base + BUFFER_CASE_SIZE));
        return 1;
    }
    printf("BUFFER_RECLAIM_DEFERRED used=%llu\n", (unsigned long long)used);

    /* CLOSING：destroy 只摘台账不还页，页与配额必须继续计账。 */
    uint64_t closing_objects = 0;
    uint64_t closing_bytes = 0;
    if (counter_value("buffer_closing_objects", &closing_objects) != 0 ||
        counter_value("buffer_closing_bytes", &closing_bytes) != 0) {
        printf("BUFFER_CLOSING_UNREADABLE\n");
        return 1;
    }
    if (closing_objects != 1 || closing_bytes < BUFFER_CASE_SIZE) {
        printf("BUFFER_CLOSING_NOT_ACCOUNTED objects=%llu bytes=%llu\n",
               (unsigned long long)closing_objects,
               (unsigned long long)closing_bytes);
        return 1;
    }
    printf("BUFFER_CLOSING_ACCOUNTED objects=%llu bytes=%llu\n",
           (unsigned long long)closing_objects,
           (unsigned long long)closing_bytes);

    if (check_pattern(ptr, size) != 0) {
        printf("BUFFER_MAPPING_LOST\n");
        return 1;
    }
    printf("BUFFER_MAPPING_SURVIVES_DESTROY\n");

    if (munmap(ptr, size) != 0) {
        printf("BUFFER_MUNMAP_FAILED errno=%d\n", errno);
        return 1;
    }
    if (buf_query_used(keep, &used, &limit) != 0) {
        printf("BUFFER_QUERY_FAILED tag=keep errno=%d\n", errno);
        return 1;
    }
    if (used != base) {
        printf("BUFFER_RECLAIM_PENDING used=%llu expected=%llu\n",
               (unsigned long long)used, (unsigned long long)base);
        return 1;
    }
    printf("BUFFER_PAGES_RECLAIMED used=%llu\n", (unsigned long long)used);

    /* 最后一个映射解除：CLOSING 计数必须回零（唯一一次最终销毁已完成）。 */
    if (counter_value("buffer_closing_objects", &closing_objects) != 0 ||
        closing_objects != 0) {
        printf("BUFFER_CLOSING_LEAKED objects=%llu\n",
               (unsigned long long)closing_objects);
        return 1;
    }
    printf("BUFFER_CLOSING_RELEASED objects=%llu\n",
           (unsigned long long)closing_objects);

    void *stale = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, fd_dev,
                       (off_t)(mapped << 12));
    if (stale != MAP_FAILED) {
        (void)munmap(stale, size);
        printf("BUFFER_STALE_HANDLE_ACCEPTED\n");
        return 1;
    }
    printf("BUFFER_STALE_HANDLE_REJECTED errno=%d\n", errno);

    uint64_t big = 0;
    if (buf_create(EMB_CLASS_HC, limit, &big) == 0) {
        (void)ioctl(fd_dev, EMB_IOC_BUF_DESTROY, (unsigned long)big);
        printf("BUFFER_QUOTA_NOT_ENFORCED size=%llu\n",
               (unsigned long long)limit);
        return 1;
    }
    printf("BUFFER_QUOTA_ENFORCED errno=%d size=%llu\n", errno,
           (unsigned long long)limit);

    if (ioctl(fd_dev, EMB_IOC_BUF_DESTROY, (unsigned long)keep) != 0) {
        printf("BUFFER_DESTROY_FAILED tag=keep errno=%d\n", errno);
        return 1;
    }
    return 0;
}

/* 负向与回滚用例：非法入参、超额申请、旧句柄、重复销毁都必须被拒，
 * 且每次失败之后配额台账与调用前完全一致（"二阶段失败不污染账本"）。 */
static int buffer_negative_case(void)
{
    uint64_t probe = 0;
    uint64_t used = 0;
    uint64_t limit = 0;
    _Alignas(8) struct emb_buf_spec spec;
    struct emb_buf_status status;
    int rc;

    if (buf_create(EMB_CLASS_SC, BUFFER_KEEP_SIZE, &probe) != 0) {
        printf("BUFFER_NEG_SETUP_FAILED errno=%d\n", errno);
        return 1;
    }
    if (buf_query_used(probe, &used, &limit) != 0) {
        printf("BUFFER_NEG_QUERY_FAILED errno=%d\n", errno);
        return 1;
    }
    uint64_t before = used;

    /* 1) 未知类别：EINVAL，不得建立对象。 */
    memset(&spec, 0, sizeof spec);
    spec.abi_version = EMB_ABI_VERSION;
    spec.struct_size = (uint32_t)sizeof spec;
    spec.task_class = 9;
    spec.size = BUFFER_KEEP_SIZE;
    rc = ioctl(fd_dev, EMB_IOC_BUF_CREATE, &spec);
    if (rc != -1 || errno != EINVAL) {
        printf("BUFFER_NEG_CLASS_ACCEPTED rc=%d errno=%d\n", rc, errno);
        return 1;
    }
    printf("BUFFER_NEG_CLASS rejected errno=%d\n", errno);

    /* 2) size=0：EINVAL。 */
    spec.task_class = EMB_CLASS_SC;
    spec.size = 0;
    rc = ioctl(fd_dev, EMB_IOC_BUF_CREATE, &spec);
    if (rc != -1 || errno != EINVAL) {
        printf("BUFFER_NEG_ZERO_ACCEPTED rc=%d errno=%d\n", rc, errno);
        return 1;
    }
    printf("BUFFER_NEG_ZERO rejected errno=%d\n", errno);

    /* 3) 申请整个类别上限：EDQUOT（配额已部分占用）。 */
    spec.size = limit;
    rc = ioctl(fd_dev, EMB_IOC_BUF_CREATE, &spec);
    if (rc != -1 || errno != EDQUOT) {
        printf("BUFFER_NEG_OVER_ACCEPTED rc=%d errno=%d\n", rc, errno);
        return 1;
    }
    printf("BUFFER_NEG_OVER rejected errno=%d size=%llu\n", errno,
           (unsigned long long)limit);

    /* 三次失败都不得改动台账。 */
    if (buf_query_used(probe, &used, &limit) != 0 || used != before) {
        printf("BUFFER_NEG_LEDGER_DIRTY used=%llu expected=%llu\n",
               (unsigned long long)used, (unsigned long long)before);
        return 1;
    }
    printf("BUFFER_NEG_LEDGER_STABLE used=%llu\n", (unsigned long long)used);

    /* 4) 未知句柄销毁：ENOENT，且不得影响在位对象。 */
    rc = ioctl(fd_dev, EMB_IOC_BUF_DESTROY, (unsigned long)0xdeadbeefULL);
    if (rc != -1 || errno != ENOENT) {
        printf("BUFFER_NEG_STALE_DESTROY_ACCEPTED rc=%d errno=%d\n", rc, errno);
        return 1;
    }
    printf("BUFFER_NEG_STALE_DESTROY rejected errno=%d\n", errno);

    /* 5) 正常销毁后：查询与重复销毁都必须 ENOENT。 */
    if (ioctl(fd_dev, EMB_IOC_BUF_DESTROY, (unsigned long)probe) != 0) {
        printf("BUFFER_NEG_DESTROY_FAILED errno=%d\n", errno);
        return 1;
    }
    memset(&status, 0, sizeof status);
    status.abi_version = EMB_ABI_VERSION;
    status.struct_size = (uint32_t)sizeof status;
    status.handle = probe;
    rc = ioctl(fd_dev, EMB_IOC_BUF_QUERY, &status);
    if (rc != -1 || errno != ENOENT) {
        printf("BUFFER_NEG_QUERY_STALE_ACCEPTED rc=%d errno=%d\n", rc, errno);
        return 1;
    }
    printf("BUFFER_NEG_QUERY_STALE rejected errno=%d\n", errno);

    rc = ioctl(fd_dev, EMB_IOC_BUF_DESTROY, (unsigned long)probe);
    if (rc != -1 || errno != ENOENT) {
        printf("BUFFER_NEG_DOUBLE_DESTROY_ACCEPTED rc=%d errno=%d\n", rc, errno);
        return 1;
    }
    printf("BUFFER_NEG_DOUBLE_DESTROY rejected errno=%d\n", errno);

    /* 6) 已销毁句柄不得再映射。 */
    void *stale = mmap(NULL, BUFFER_KEEP_SIZE, PROT_READ | PROT_WRITE, MAP_SHARED,
                       fd_dev, (off_t)(probe << 12));
    if (stale != MAP_FAILED) {
        (void)munmap(stale, BUFFER_KEEP_SIZE);
        printf("BUFFER_NEG_STALE_MMAP_ACCEPTED\n");
        return 1;
    }
    printf("BUFFER_NEG_STALE_MMAP rejected errno=%d\n", errno);

    /* 7) 账本回到销毁后的水位；同尺寸重建应恰好回到 before（槽位复用不收额外费）。 */
    uint64_t reused = 0;
    if (buf_create(EMB_CLASS_SC, BUFFER_KEEP_SIZE, &reused) != 0) {
        printf("BUFFER_NEG_REUSE_FAILED errno=%d\n", errno);
        return 1;
    }
    if (buf_query_used(reused, &used, &limit) != 0 || used != before) {
        printf("BUFFER_NEG_REUSE_LEDGER_MISMATCH used=%llu expected=%llu\n",
               (unsigned long long)used, (unsigned long long)before);
        return 1;
    }
    printf("BUFFER_NEG_REUSE_LEDGER_OK used=%llu\n", (unsigned long long)used);
    if (ioctl(fd_dev, EMB_IOC_BUF_DESTROY, (unsigned long)reused) != 0) {
        printf("BUFFER_NEG_CLEANUP_FAILED errno=%d\n", errno);
        return 1;
    }
    return 0;
}

/* 子进程创建对象后直接退出：退出钩子必须按调度器身份回收其对象与配额。 */
static int exit_reclaim_case(void)
{
    uint64_t scratch = 0;
    uint64_t used = 0;
    uint64_t limit = 0;

    if (buf_create(EMB_CLASS_HC, BUFFER_KEEP_SIZE, &scratch) != 0) {
        printf("BUFFER_CREATE_FAILED tag=scratch errno=%d\n", errno);
        return 1;
    }
    if (buf_query_used(scratch, &used, &limit) != 0) {
        printf("BUFFER_QUERY_FAILED tag=scratch errno=%d\n", errno);
        return 1;
    }
    uint64_t before = used;

    pid_t pid = fork();
    if (pid < 0) {
        printf("BUFFER_FORK_FAILED errno=%d\n", errno);
        return 1;
    }
    if (pid == 0) {
        uint64_t handle = 0;
        if (buf_create(EMB_CLASS_HC, BUFFER_CHILD_SIZE, &handle) != 0)
            _exit(2);
        /* 故意不 destroy：验证线程退出时的回收路径。 */
        _exit(0);
    }

    int status = 0;
    if (waitpid(pid, &status, 0) != pid) {
        printf("BUFFER_WAIT_FAILED errno=%d\n", errno);
        return 1;
    }

    uint64_t after = before;
    int reclaimed = 0;
    for (int i = 0; i < 200; i++) {
        if (buf_query_used(scratch, &used, &limit) != 0)
            break;
        after = used;
        if (after == before) {
            reclaimed = 1;
            break;
        }
        struct timespec pause = {0, 2000000};
        (void)nanosleep(&pause, NULL);
    }
    printf("BUFFER_EXIT_RECLAIM before=%llu after=%llu reclaimed=%d\n",
           (unsigned long long)before, (unsigned long long)after, reclaimed);

    (void)ioctl(fd_dev, EMB_IOC_BUF_DESTROY, (unsigned long)scratch);
    if (!reclaimed) {
        printf("BUFFER_EXIT_RECLAIM_FAILED\n");
        return 1;
    }
    return 0;
}

/* P1 扩展：版本协商、受管导入（memfd + seal）、作业租约持有期保护。
 *
 * 与 buffer_case 的区别：buffer_case 测的是内核分配页的对象；这里测的是
 * "数据页还在用户 memfd 里、内核只登记配额与生命周期"的那条路径，以及
 * 一个作业正在读这块数据时不能回收对象的那条引用链。 */
static int make_sealed_memfd(uint64_t size, int seals)
{
    int fd = (int)syscall(SYS_memfd_create, "lcr-p1-import", (unsigned)MFD_ALLOW_SEALING);
    if (fd < 0)
        return -1;
    if (ftruncate(fd, (off_t)size) != 0) {
        close(fd);
        return -1;
    }
    if (seals != 0 && fcntl(fd, F_ADD_SEALS, seals) != 0) {
        close(fd);
        return -1;
    }
    return fd;
}

static int p1_extension_case(void)
{
    uint32_t kernel_version = 0;
    struct emb_buf_status status;
    uint64_t probe = 0;
    uint64_t imported = 0;
    uint64_t again = 0;
    uint64_t lease = 0;
    int error = 0;

    if (fd_dev < 0) {
        printf("P1_EXT_DEVICE_MISSING\n");
        return 1;
    }
    if (emb_open() != 0) {
        printf("P1_EXT_OPEN_FAILED errno=%s\n", emb_errno_name(errno));
        return 1;
    }
    if (emb_negotiate(&kernel_version) != 0) {
        printf("EMB_NEGOTIATE_FAILED errno=%s\n", emb_errno_name(errno));
        return 1;
    }
    printf("EMB_NEGOTIATE kernel=%u guest=%u ok=1\n", (unsigned)kernel_version,
           (unsigned)EMB_ABI_VERSION);

    /* 基线水位：先建一个 SC 小对象，查询它所属类别的配额用量。 */
    if (emb_buf_create(EMB_CLASS_SC, BUFFER_KEEP_SIZE, &probe) != 0) {
        printf("P1_EXT_PROBE_FAILED errno=%s\n", emb_errno_name(errno));
        return 1;
    }
    if (emb_buf_query(probe, &status) != 0) {
        printf("P1_EXT_PROBE_QUERY_FAILED errno=%s\n", emb_errno_name(errno));
        return 1;
    }
    uint64_t base = status.quota_used;
    uint64_t limit = status.quota_limit;

    /* 1) 正常导入：16384 字节、已锁 SHINK/GROW seal 的 memfd。 */
    int mfd = make_sealed_memfd(16384, F_SEAL_SHRINK | F_SEAL_GROW);
    if (mfd < 0) {
        printf("P1_EXT_MEMFD_FAILED errno=%s\n", emb_errno_name(errno));
        return 1;
    }
    if (emb_buf_import(mfd, EMB_CLASS_SC, 16384, &imported) != 0) {
        printf("BUFFER_IMPORT_FAILED errno=%s\n", emb_errno_name(errno));
        return 1;
    }
    if (emb_buf_query(imported, &status) != 0) {
        printf("BUFFER_IMPORT_QUERY_FAILED errno=%s\n", emb_errno_name(errno));
        return 1;
    }
    printf("BUFFER_IMPORT_OK class=%s size=%llu used=%llu limit=%llu\n",
           emb_task_class_name(status.class), (unsigned long long)status.size,
           (unsigned long long)status.quota_used, (unsigned long long)status.quota_limit);
    if (status.size != 16384 || status.quota_used != base + 16384) {
        printf("BUFFER_IMPORT_ACCOUNTING_MISMATCH size=%llu used=%llu base=%llu\n",
               (unsigned long long)status.size, (unsigned long long)status.quota_used,
               (unsigned long long)base);
        return 1;
    }

    /* 2) 导入对象没有内核页：映射必须被拒（数据页在用户 memfd 里）。 */
    void *mapped = mmap(NULL, 16384, PROT_READ | PROT_WRITE, MAP_SHARED, emb_fd(),
                        (off_t)(imported << 12));
    if (mapped != MAP_FAILED) {
        (void)munmap(mapped, 16384);
        printf("BUFFER_IMPORT_MMAP_ACCEPTED\n");
        return 1;
    }
    error = errno;
    printf("BUFFER_IMPORT_MMAP_REJECTED errno=%s\n", emb_errno_name(error));

    /* 3) 作业租约：作业在读数据期间，销毁只摘台账、不回收。 */
    if (emb_buf_attach(imported, &lease) != 0) {
        printf("BUFFER_IMPORT_ATTACH_FAILED errno=%s\n", emb_errno_name(errno));
        return 1;
    }
    printf("BUFFER_IMPORT_LEASE_ACQUIRED lease=%llu\n", (unsigned long long)lease);
    if (emb_buf_destroy(imported) != 0) {
        printf("BUFFER_IMPORT_DESTROY_FAILED errno=%s\n", emb_errno_name(errno));
        return 1;
    }
    if (emb_buf_attach(imported, &again) == 0) {
        printf("BUFFER_IMPORT_ATTACH_CLOSED_ACCEPTED\n");
        return 1;
    }
    error = errno;
    printf("BUFFER_IMPORT_ATTACH_CLOSED errno=%s\n", emb_errno_name(error));
    if (emb_buf_query(imported, &status) == 0) {
        printf("BUFFER_IMPORT_QUERY_CLOSED_ACCEPTED\n");
        return 1;
    }
    error = errno;
    printf("BUFFER_IMPORT_QUERY_CLOSED errno=%s\n", emb_errno_name(error));

    uint64_t closing_bytes = 0;
    if (counter_value("buffer_closing_bytes", &closing_bytes) != 0 ||
        closing_bytes < 16384) {
        printf("BUFFER_IMPORT_LEASE_NOT_ACCOUNTED closing_bytes=%llu\n",
               (unsigned long long)closing_bytes);
        return 1;
    }
    printf("BUFFER_IMPORT_LEASE_HELD closing_bytes=%llu\n",
           (unsigned long long)closing_bytes);

    if (emb_buf_detach(lease) != 0) {
        printf("BUFFER_IMPORT_DETACH_FAILED errno=%s\n", emb_errno_name(errno));
        return 1;
    }
    if (emb_buf_detach(lease) == 0) {
        printf("BUFFER_IMPORT_DOUBLE_DETACH_ACCEPTED\n");
        return 1;
    }
    error = errno;
    printf("BUFFER_IMPORT_DOUBLE_DETACH errno=%s\n", emb_errno_name(error));
    printf("BUFFER_IMPORT_LEASE_RELEASED\n");

    /* 4) 负向：缺 seal、坏 fd、超额。三者都不得改动账本。 */
    int unsealed = make_sealed_memfd(BUFFER_KEEP_SIZE, 0);
    if (unsealed < 0) {
        printf("P1_EXT_UNSEALED_FAILED errno=%s\n", emb_errno_name(errno));
        return 1;
    }
    if (emb_buf_import(unsealed, EMB_CLASS_SC, BUFFER_KEEP_SIZE, &again) == 0) {
        printf("BUFFER_IMPORT_SEAL_ACCEPTED\n");
        return 1;
    }
    error = errno;
    printf("BUFFER_IMPORT_SEAL_MISSING errno=%s(%d)\n", emb_errno_name(error), error);

    if (emb_buf_import(9999, EMB_CLASS_SC, BUFFER_KEEP_SIZE, &again) == 0) {
        printf("BUFFER_IMPORT_BADFD_ACCEPTED\n");
        return 1;
    }
    error = errno;
    printf("BUFFER_IMPORT_BAD_FD errno=%s(%d)\n", emb_errno_name(error), error);

    int big = make_sealed_memfd(limit, F_SEAL_SHRINK | F_SEAL_GROW);
    if (big >= 0) {
        if (emb_buf_import(big, EMB_CLASS_SC, limit, &again) == 0) {
            printf("BUFFER_IMPORT_QUOTA_ACCEPTED\n");
            return 1;
        }
        error = errno;
        printf("BUFFER_IMPORT_QUOTA errno=%s size=%llu\n", emb_errno_name(error),
               (unsigned long long)limit);
        close(big);
    }

    /* 5) 账本必须回到导入前的水位。 */
    if (emb_buf_query(probe, &status) != 0 || status.quota_used != base) {
        printf("BUFFER_IMPORT_LEDGER_DIRTY used=%llu expected=%llu\n",
               (unsigned long long)status.quota_used, (unsigned long long)base);
        return 1;
    }
    printf("BUFFER_IMPORT_LEDGER_STABLE used=%llu\n", (unsigned long long)status.quota_used);

    close(unsealed);
    close(mfd);
    if (emb_buf_destroy(probe) != 0) {
        printf("P1_EXT_PROBE_DESTROY_FAILED errno=%s\n", emb_errno_name(errno));
        return 1;
    }
    return 0;
}

/* 关键性门控（P3）：HI 模式下拒绝低关键类别的新分配，高关键仍可分配。
 * 依赖上一步 controller-hi 已把全局模式推到 HI；本函数不运行任何受管 job，
 * 因此模式不会在断言期间自行恢复。 */
static int hi_rejection_case(void)
{
    uint32_t mode = 0;
    uint64_t rejects_before = 0;
    uint64_t rejects_after = 0;
    uint64_t handle = 0;

    if (read_mode(&mode) != 0) {
        printf("HI_GATE_MODE_FAILED errno=%d\n", errno);
        return 1;
    }
    if (counter_value("buffer_quota_rejects", &rejects_before) != 0) {
        printf("HI_GATE_COUNTER_FAILED\n");
        return 1;
    }
    printf("HI_GATE_MODE mode=%u rejects_before=%llu\n", mode,
           (unsigned long long)rejects_before);
    if (mode != 1u) {
        printf("HI_GATE_MODE_UNEXPECTED mode=%u want=1\n", mode);
        return 1;
    }

    /* 低关键（Background）申请必须被拒：EDQUOT = "Disk quota exceeded"，
     * 内核把「准入拒绝」统一映射成这个错误码（与内存配额超限同一个码）。 */
    if (buf_create(EMB_CLASS_BE, 4096ull, &handle) == 0) {
        printf("HI_GATE_BE_ACCEPTED handle=%llu\n", (unsigned long long)handle);
        (void)ioctl(fd_dev, EMB_IOC_BUF_DESTROY, (unsigned long)handle);
        return 1;
    }
    int be_errno = errno;
    printf("HI_GATE_BE_REJECTED errno=%s(%d)\n", emb_errno_name(be_errno), be_errno);
    if (be_errno != EDQUOT) {
        printf("HI_GATE_BE_WRONG_ERRNO errno=%d want=%d\n", be_errno, EDQUOT);
        return 1;
    }

    /* 高关键（CriticalControl）必须仍被接受：降级不能把关键路径一起关掉。 */
    if (buf_create(EMB_CLASS_HC, 4096ull, &handle) != 0) {
        printf("HI_GATE_HC_REJECTED errno=%s(%d)\n", emb_errno_name(errno), errno);
        return 1;
    }
    printf("HI_GATE_HC_ACCEPTED handle=%llu\n", (unsigned long long)handle);
    /* 用 fd_dev 原始 ioctl 而不是 libembodied：suite 此时还没调用 emb_open()，
     * libembodied 的 g_fd 仍是 -1，会直接被它判成 EBADF。 */
    if (ioctl(fd_dev, EMB_IOC_BUF_DESTROY, (unsigned long)handle) != 0) {
        printf("HI_GATE_HC_DESTROY_FAILED errno=%s\n", emb_errno_name(errno));
        return 1;
    }

    if (counter_value("buffer_quota_rejects", &rejects_after) != 0) {
        printf("HI_GATE_COUNTER_AFTER_FAILED\n");
        return 1;
    }
    printf("HI_GATE_REJECT_COUNTER before=%llu after=%llu\n",
           (unsigned long long)rejects_before, (unsigned long long)rejects_after);
    if (rejects_after != rejects_before + 1) {
        printf("HI_GATE_REJECT_COUNTER_MISMATCH before=%llu after=%llu\n",
               (unsigned long long)rejects_before, (unsigned long long)rejects_after);
        return 1;
    }

    /* 12/10：AI 作业提交走同一个 class_allowed 门控，HI 下低关键类必须被拒；
     * 同时验证作业状态机（QUEUED -> RUNNING -> CANCELED 与"终态只进不出"）。 */
    {
        _Alignas(EMB_ABI_ALIGN) struct emb_acc_spec spec;
        _Alignas(EMB_ABI_ALIGN) struct emb_acc_status status;
        uint64_t long_job = 0;
        uint64_t queued_job = 0;

        memset(&spec, 0, sizeof(spec));
        spec.abi_version = EMB_ABI_VERSION;
        spec.struct_size = (uint32_t)sizeof(spec);
        spec.task_class = EMB_CLASS_BE;
        spec.deadline_ns = 50000000ull;
        spec.duration_ns = 1000000ull;
        if (ioctl(fd_dev, EMB_IOC_ACC_SUBMIT, (unsigned long)&spec) == 0) {
            printf("HI_GATE_ACC_BE_ACCEPTED job=%llu\n",
                   (unsigned long long)spec.out_job_id);
            return 1;
        }
        printf("HI_GATE_ACC_BE_REJECTED errno=%s(%d)\n", emb_errno_name(errno), errno);
        if (errno != EDQUOT) {
            return 1;
        }

        /* 长作业占住唯一执行槽，状态应为 RUNNING。 */
        memset(&spec, 0, sizeof(spec));
        spec.abi_version = EMB_ABI_VERSION;
        spec.struct_size = (uint32_t)sizeof(spec);
        spec.task_class = EMB_CLASS_HC;
        spec.deadline_ns = 5000000000ull;
        spec.duration_ns = 5000000000ull;
        if (ioctl(fd_dev, EMB_IOC_ACC_SUBMIT, (unsigned long)&spec) != 0) {
            printf("HI_GATE_ACC_HC_REJECTED errno=%s(%d)\n", emb_errno_name(errno), errno);
            return 1;
        }
        long_job = spec.out_job_id;
        printf("HI_GATE_ACC_HC_ACCEPTED job=%llu\n", (unsigned long long)long_job);

        memset(&status, 0, sizeof(status));
        status.abi_version = EMB_ABI_VERSION;
        status.struct_size = (uint32_t)sizeof(status);
        status.job_id = long_job;
        if (ioctl(fd_dev, EMB_IOC_ACC_QUERY, (unsigned long)&status) < 0) {
            printf("HI_GATE_ACC_QUERY_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
            return 1;
        }
        printf("HI_GATE_ACC_QUERY job=%llu state=%u flags=%u\n",
               (unsigned long long)long_job, status.state, status.flags);
        if (status.state != 2u) {
            printf("HI_GATE_ACC_NOT_RUNNING state=%u\n", status.state);
            return 1;
        }

        /* 第二个作业在队列里等（单执行槽），取消它应直达 CANCELED。 */
        memset(&spec, 0, sizeof(spec));
        spec.abi_version = EMB_ABI_VERSION;
        spec.struct_size = (uint32_t)sizeof(spec);
        spec.task_class = EMB_CLASS_HC;
        spec.deadline_ns = 60000000000ull;
        spec.duration_ns = 1000000000ull;
        if (ioctl(fd_dev, EMB_IOC_ACC_SUBMIT, (unsigned long)&spec) != 0) {
            printf("HI_GATE_ACC_QUEUED_SUBMIT_FAILED errno=%s(%d)\n",
                   emb_errno_name(errno), errno);
            return 1;
        }
        queued_job = spec.out_job_id;
        memset(&status, 0, sizeof(status));
        status.abi_version = EMB_ABI_VERSION;
        status.struct_size = (uint32_t)sizeof(status);
        status.job_id = queued_job;
        if (ioctl(fd_dev, EMB_IOC_ACC_QUERY, (unsigned long)&status) < 0) {
            printf("HI_GATE_ACC_QUEUED_QUERY_FAILED errno=%s(%d)\n",
                   emb_errno_name(errno), errno);
            return 1;
        }
        printf("HI_GATE_ACC_QUEUED job=%llu state=%u\n",
               (unsigned long long)queued_job, status.state);
        if (status.state != 1u) {
            printf("HI_GATE_ACC_NOT_QUEUED state=%u\n", status.state);
            return 1;
        }

        if (ioctl(fd_dev, EMB_IOC_ACC_CANCEL, (unsigned long)queued_job) != 0) {
            printf("HI_GATE_ACC_CANCEL_FAILED errno=%s(%d)\n", emb_errno_name(errno), errno);
            return 1;
        }
        memset(&status, 0, sizeof(status));
        status.abi_version = EMB_ABI_VERSION;
        status.struct_size = (uint32_t)sizeof(status);
        status.job_id = queued_job;
        if (ioctl(fd_dev, EMB_IOC_ACC_QUERY, (unsigned long)&status) < 0) {
            printf("HI_GATE_ACC_CANCELED_QUERY_FAILED errno=%s(%d)\n",
                   emb_errno_name(errno), errno);
            return 1;
        }
        printf("HI_GATE_ACC_CANCELED job=%llu state=%u\n",
               (unsigned long long)queued_job, status.state);
        if (status.state != 4u) {
            printf("HI_GATE_ACC_NOT_CANCELED state=%u\n", status.state);
            return 1;
        }

        /* 终态只进不出：再取消一次必须被拒（AlreadyTerminal -> EINVAL）。 */
        if (ioctl(fd_dev, EMB_IOC_ACC_CANCEL, (unsigned long)queued_job) == 0) {
            printf("HI_GATE_ACC_DOUBLE_CANCEL_ACCEPTED\n");
            return 1;
        }
        printf("HI_GATE_ACC_DOUBLE_CANCEL_REJECTED errno=%s(%d)\n",
               emb_errno_name(errno), errno);
        if (errno != EINVAL) {
            return 1;
        }

        /* RUNNING 作业的取消是"请求位"，完成时才落 CANCELED。 */
        if (ioctl(fd_dev, EMB_IOC_ACC_CANCEL, (unsigned long)long_job) != 0) {
            printf("HI_GATE_ACC_RUNNING_CANCEL_FAILED errno=%s(%d)\n",
                   emb_errno_name(errno), errno);
            return 1;
        }
        memset(&status, 0, sizeof(status));
        status.abi_version = EMB_ABI_VERSION;
        status.struct_size = (uint32_t)sizeof(status);
        status.job_id = long_job;
        if (ioctl(fd_dev, EMB_IOC_ACC_QUERY, (unsigned long)&status) < 0) {
            printf("HI_GATE_ACC_REQUEST_QUERY_FAILED errno=%s(%d)\n",
                   emb_errno_name(errno), errno);
            return 1;
        }
        printf("HI_GATE_ACC_CANCEL_REQUESTED job=%llu state=%u flags=%u\n",
               (unsigned long long)long_job, status.state, status.flags);
        if (status.flags != 1u) {
            printf("HI_GATE_ACC_REQUEST_FLAG_MISSING flags=%u\n", status.flags);
            return 1;
        }
        printf("HI_GATE_ACC_PASSED\n");
    }

    printf("HI_GATE_PASSED\n");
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
    if (managed_case("controller-lo", EMB_CLASS_HC, 2000000ull, 4000000ull,
                     20, 2, 10, 0) != 0)
        return 1;
    /* 过载：hi=1ms 但每 job 实际 ~2ms，模式应升到 HI。 */
    if (managed_case("controller-hi", EMB_CLASS_HC, 500000ull, 1000000ull,
                     20, 2, 5, 1) != 0)
        return 1;
    /* 关键性门控：HI 下拒绝低关键新分配（依赖上一步把模式推到 HI）。 */
    if (hi_rejection_case() != 0)
        return 1;
    /* 另一个类别：BE 画像只占 lo 预算，验证多类共存与两级恢复。
     * 上一步把全局模式推到 HI；连续 4 个好 job 进 RECOVERING，再 4 个回 LO。
     * 因此这里跑 10 个周期，结束时应回到 LO。 */
    if (managed_case("background-be", EMB_CLASS_BE, 8000000ull, 12000000ull,
                     50, 8, 10, 0) != 0)
        return 1;
    /* 受管缓冲数据面：分配/映射/写读/延迟回收/代际失效/配额拒绝。 */
    if (buffer_case() != 0)
        return 1;
    /* 负向与回滚：非法入参/超额/旧句柄/重复销毁被拒，且账本不变。 */
    if (buffer_negative_case() != 0)
        return 1;
    /* 线程退出回收：子进程建对象后退出，配额必须回到原值。 */
    if (exit_reclaim_case() != 0)
        return 1;
    /* P1 扩展：版本协商 / 受管导入（memfd+seal）/ 作业租约。 */
    if (p1_extension_case() != 0)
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
        if (managed && register_profile(EMB_CLASS_SC, 5000000ull, 8000000ull,
                                        15000000ull, 20000000ull) != 0)
            return 1;
        if (run_periodic("sensor", 20, 15, 5, 20, managed) != 0)
            return 1;
    } else if (strcmp(mode, "controller") == 0) {
        if (managed && register_profile(EMB_CLASS_HC, 2000000ull, 4000000ull,
                                        10000000ull, 20000000ull) != 0)
            return 1;
        if (run_periodic("controller", 20, 10, 2, 20, managed) != 0)
            return 1;
    } else if (strcmp(mode, "background") == 0) {
        if (managed && register_profile(EMB_CLASS_BE, 8000000ull, 12000000ull,
                                        50000000ull, 100000000ull) != 0)
            return 1;
        if (run_periodic("background", 100, 50, 8, 10, managed) != 0)
            return 1;
    } else { /* burst：推理输入突发 */
        if (managed && register_profile(EMB_CLASS_AI, 1000000ull, 2000000ull,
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
