#define _GNU_SOURCE
#include "libembodied.h"

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

#define EMB_DUMP_BYTES 4096u

/* 进程内单例设备 fd。libembodied 不做线程安全的打开/关闭竞争：P1 阶段所有
 * 使用者都在主线程或 fork 前的父进程里打开。 */
static int g_fd = -1;

_Static_assert(sizeof(struct emb_profile_v1) == 56,
               "emb_profile_v1 must stay in lockstep with kernel abi.rs");
_Static_assert(sizeof(struct emb_buf_spec) == 32,
               "emb_buf_spec must stay in lockstep with kernel abi.rs");
_Static_assert(sizeof(struct emb_buf_status) == 48,
               "emb_buf_status must stay in lockstep with kernel abi.rs");
_Static_assert(sizeof(struct emb_buf_attach) == 16,
               "emb_buf_attach must stay in lockstep with kernel abi.rs");
_Static_assert(sizeof(struct emb_buf_import) == 40,
               "emb_buf_import must stay in lockstep with kernel abi.rs");
_Static_assert(sizeof(struct emb_acc_spec) == 40,
               "emb_acc_spec must stay in lockstep with kernel abi.rs");
_Static_assert(sizeof(struct emb_acc_status) == 40,
               "emb_acc_status must stay in lockstep with kernel abi.rs");

static int emb_check(void)
{
    if (g_fd < 0) {
        errno = EBADF;
        return -1;
    }
    return 0;
}

int emb_open(void)
{
    if (g_fd >= 0)
        return 0;
    g_fd = open(EMB_DEVICE_PATH, O_RDWR | O_CLOEXEC);
    return g_fd < 0 ? -1 : 0;
}

int emb_close(void)
{
    if (g_fd < 0)
        return 0;
    int rc = close(g_fd);
    g_fd = -1;
    return rc;
}

int emb_fd(void)
{
    return g_fd;
}

int emb_negotiate(uint32_t *kernel_version)
{
    if (emb_check() != 0)
        return -1;
    /* GET_VERSION 回写 u64，成功时 ioctl 返回 8（不是 0）。 */
    _Alignas(EMB_ABI_ALIGN) uint64_t version = 0;
    if (ioctl(g_fd, (unsigned long)EMB_IOC_GET_VERSION, &version) < 0)
        return -1;
    if (kernel_version != NULL)
        *kernel_version = (uint32_t)version;
    if (version != (uint64_t)EMB_ABI_VERSION) {
        errno = EPROTO;
        return -1;
    }
    return 0;
}

const char *emb_errno_name(int error)
{
    switch (error) {
    case 0:
        return "OK";
    case EPERM:
        return "EPERM";
    case ENOENT:
        return "ENOENT";
    case EBADF:
        return "EBADF";
    case EINVAL:
        return "EINVAL";
    case EACCES:
        return "EACCES";
    case EDQUOT:
        return "EDQUOT";
    case ENODEV:
        return "ENODEV";
    case ENOTTY:
        return "ENOTTY";
    case EPROTO:
        return "EPROTO";
    case EFAULT:
        return "EFAULT";
    case EBUSY:
        return "EBUSY";
    case ETIMEDOUT:
        return "ETIMEDOUT";
    default:
        return "EOTHER";
    }
}

const char *emb_task_class_name(uint32_t task_class)
{
    switch (task_class) {
    case EMB_CLASS_HC:
        return "HC";
    case EMB_CLASS_SC:
        return "SC";
    case EMB_CLASS_AI:
        return "AI";
    case EMB_CLASS_BE:
        return "BE";
    default:
        return "NA";
    }
}

const char *emb_mode_name(uint32_t mode)
{
    switch (mode) {
    case EMB_MODE_LO:
        return "LO";
    case EMB_MODE_HI:
        return "HI";
    case EMB_MODE_RECOVERING:
        return "RECOVERING";
    default:
        return "NA";
    }
}

int emb_register(uint32_t task_class, uint64_t runtime_lo_ns, uint64_t runtime_hi_ns,
                 uint64_t deadline_ns, uint64_t period_ns)
{
    if (emb_check() != 0)
        return -1;
    _Alignas(EMB_ABI_ALIGN) struct emb_profile_v1 profile;
    memset(&profile, 0, sizeof profile);
    profile.abi_version = EMB_ABI_VERSION;
    profile.struct_size = (uint32_t)sizeof profile;
    profile.task_class = task_class;
    profile.flags = 0;
    profile.runtime_lo_ns = runtime_lo_ns;
    profile.runtime_hi_ns = runtime_hi_ns;
    profile.deadline_ns = deadline_ns;
    profile.period_ns = period_ns;
    profile.cpu = 0;
    profile.reserved0 = 0;
    return ioctl(g_fd, (unsigned long)EMB_IOC_REGISTER, &profile);
}

int emb_unregister(void)
{
    if (emb_check() != 0)
        return -1;
    return ioctl(g_fd, (unsigned long)EMB_IOC_UNREGISTER, 0UL);
}

int emb_set_ablation(uint32_t flags)
{
    if (emb_check() != 0)
        return -1;
    _Alignas(EMB_ABI_ALIGN) uint32_t value = flags;
    return ioctl(g_fd, (unsigned long)EMB_IOC_SET_ABLATION, &value);
}

int emb_job_begin(void)
{
    if (emb_check() != 0)
        return -1;
    return ioctl(g_fd, (unsigned long)EMB_IOC_JOB_BEGIN, 0UL);
}

int emb_job_end(void)
{
    if (emb_check() != 0)
        return -1;
    return ioctl(g_fd, (unsigned long)EMB_IOC_JOB_END, 0UL);
}

int emb_get_job_budget(struct emb_job_budget *sample)
{
    if (emb_check() != 0) return -1;
    if (sample == NULL) { errno = EINVAL; return -1; }
    _Alignas(EMB_ABI_ALIGN) struct emb_job_budget value = {0};
    if (ioctl(g_fd, (unsigned long)EMB_IOC_GET_JOB_BUDGET, &value) < 0) return -1;
    *sample = value;
    return 0;
}

int emb_get_mode(uint32_t *mode)
{
    if (emb_check() != 0)
        return -1;
    if (mode == NULL) {
        errno = EINVAL;
        return -1;
    }
    _Alignas(EMB_ABI_ALIGN) uint32_t value = 0;
    /* GET_MODE 回写 4 字节，成功时返回 4；只有负值才是错误。 */
    if (ioctl(g_fd, (unsigned long)EMB_IOC_GET_MODE, &value) < 0)
        return -1;
    *mode = value;
    return 0;
}

int emb_buf_create(uint32_t task_class, uint64_t size, uint64_t *handle)
{
    if (emb_check() != 0)
        return -1;
    if (handle == NULL) {
        errno = EINVAL;
        return -1;
    }
    _Alignas(EMB_ABI_ALIGN) struct emb_buf_spec spec;
    memset(&spec, 0, sizeof spec);
    spec.abi_version = EMB_ABI_VERSION;
    spec.struct_size = (uint32_t)sizeof spec;
    spec.task_class = task_class;
    spec.flags = 0;
    spec.size = size;
    spec.out_handle = 0;
    if (ioctl(g_fd, (unsigned long)EMB_IOC_BUF_CREATE, &spec) != 0)
        return -1;
    *handle = spec.out_handle;
    return 0;
}

int emb_buf_destroy(uint64_t handle)
{
    if (emb_check() != 0)
        return -1;
    /* 值参数：内核要求非 0。 */
    return ioctl(g_fd, (unsigned long)EMB_IOC_BUF_DESTROY, (unsigned long)handle);
}

int emb_buf_query(uint64_t handle, struct emb_buf_status *status)
{
    if (emb_check() != 0)
        return -1;
    if (status == NULL) {
        errno = EINVAL;
        return -1;
    }
    _Alignas(EMB_ABI_ALIGN) struct emb_buf_status value;
    memset(&value, 0, sizeof value);
    value.abi_version = EMB_ABI_VERSION;
    value.struct_size = (uint32_t)sizeof value;
    value.handle = handle;
    /* BUF_QUERY 回写 48 字节，成功时返回 48；只有负值才是错误。 */
    if (ioctl(g_fd, (unsigned long)EMB_IOC_BUF_QUERY, &value) < 0)
        return -1;
    *status = value;
    return 0;
}

int emb_buf_import(int fd, uint32_t task_class, uint64_t length, uint64_t *handle)
{
    if (emb_check() != 0)
        return -1;
    if (handle == NULL || fd < 0) {
        errno = EINVAL;
        return -1;
    }
    _Alignas(EMB_ABI_ALIGN) struct emb_buf_import spec;
    memset(&spec, 0, sizeof spec);
    spec.abi_version = EMB_ABI_VERSION;
    spec.struct_size = (uint32_t)sizeof spec;
    spec.task_class = task_class;
    spec.flags = 0;
    spec.fd = fd;
    spec.reserved = 0;
    spec.length = length;
    spec.out_handle = 0;
    if (ioctl(g_fd, (unsigned long)EMB_IOC_BUF_IMPORT, &spec) != 0)
        return -1;
    *handle = spec.out_handle;
    return 0;
}

int emb_buf_attach(uint64_t handle, uint64_t *lease)
{
    if (emb_check() != 0)
        return -1;
    if (lease == NULL) {
        errno = EINVAL;
        return -1;
    }
    _Alignas(EMB_ABI_ALIGN) struct emb_buf_attach attach;
    attach.handle = handle;
    attach.out_lease = 0;
    if (ioctl(g_fd, (unsigned long)EMB_IOC_BUF_ATTACH, &attach) != 0)
        return -1;
    *lease = attach.out_lease;
    return 0;
}

int emb_buf_detach(uint64_t lease)
{
    if (emb_check() != 0)
        return -1;
    /* 值参数：内核要求非 0。 */
    return ioctl(g_fd, (unsigned long)EMB_IOC_BUF_DETACH, (unsigned long)lease);
}

void emb_dump(const char *tag)
{
    if (g_fd < 0)
        return;
    char buffer[EMB_DUMP_BYTES];
    ssize_t total = pread(g_fd, buffer, sizeof buffer - 1, 0);
    if (total <= 0)
        return;
    buffer[(size_t)total] = '\0';
    const char *name = tag != NULL ? tag : "-";
    char *line = buffer;
    while (*line != '\0') {
        char *end = strchr(line, '\n');
        if (end != NULL)
            *end = '\0';
        if (*line != '\0')
            printf("EMB_COUNTER %s %s\n", name, line);
        if (end == NULL)
            break;
        line = end + 1;
    }
}

static int submit_acc(unsigned long command, uint32_t task_class, uint64_t deadline_ns, uint64_t duration_ns,
                   uint64_t *job_id)
{
    if (emb_check() != 0)
        return -1;
    _Alignas(EMB_ABI_ALIGN) struct emb_acc_spec spec;

    memset(&spec, 0, sizeof(spec));
    spec.abi_version = EMB_ABI_VERSION;
    spec.struct_size = (uint32_t)sizeof(spec);
    spec.task_class = task_class;
    spec.deadline_ns = deadline_ns;
    spec.duration_ns = duration_ns;
    if (ioctl(g_fd, command, &spec) < 0)
        return -1;
    if (job_id != NULL)
        *job_id = spec.out_job_id;
    return 0;
}

int emb_acc_submit(uint32_t task_class, uint64_t deadline_ns, uint64_t duration_ns,
                   uint64_t *job_id)
{
    return submit_acc(EMB_IOC_ACC_SUBMIT, task_class, deadline_ns, duration_ns, job_id);
}

int emb_acc_worker_submit(uint32_t task_class, uint64_t deadline_ns, uint64_t *job_id)
{
    if (job_id == NULL) { errno = EINVAL; return -1; }
    return submit_acc(EMB_IOC_ACC_WORKER_SUBMIT, task_class, deadline_ns, 0, job_id);
}

int emb_acc_worker_finish(uint64_t job_id, int succeeded)
{
    if (emb_check() != 0) return -1;
    return ioctl(g_fd, (unsigned long)(succeeded ? EMB_IOC_ACC_WORKER_DONE : EMB_IOC_ACC_WORKER_FAIL),
                 (unsigned long)job_id);
}

int emb_acc_reap(uint64_t job_id)
{
    if (emb_check() != 0) return -1;
    return ioctl(g_fd, (unsigned long)EMB_IOC_ACC_REAP, (unsigned long)job_id);
}

int emb_acc_cancel(uint64_t job_id)
{
    if (emb_check() != 0)
        return -1;
    if (ioctl(g_fd, (unsigned long)EMB_IOC_ACC_CANCEL, (unsigned long)job_id) < 0)
        return -1;
    return 0;
}

int emb_acc_query(uint64_t job_id, struct emb_acc_status *status)
{
    if (status == NULL) {
        errno = EINVAL;
        return -1;
    }
    if (emb_check() != 0)
        return -1;
    memset(status, 0, sizeof(*status));
    status->abi_version = EMB_ABI_VERSION;
    status->struct_size = (uint32_t)sizeof(*status);
    status->job_id = job_id;
    if (ioctl(g_fd, (unsigned long)EMB_IOC_ACC_QUERY, status) < 0)
        return -1;
    return 0;
}
