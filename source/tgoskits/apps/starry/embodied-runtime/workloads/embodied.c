#define _GNU_SOURCE
#include "embodied.h"

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

#define EMB_DUMP_BYTES 4096u

static int g_fd = -1;

_Static_assert(sizeof(struct emb_profile_v1) == 56,
               "emb_profile_v1 must stay in lockstep with kernel abi.rs");
_Static_assert(sizeof(struct emb_buf_spec) == 32,
               "emb_buf_spec must stay in lockstep with kernel abi.rs");
_Static_assert(sizeof(struct emb_buf_status) == 48,
               "emb_buf_status must stay in lockstep with kernel abi.rs");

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

int emb_fd(void)
{
    return g_fd;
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
    /* The kernel copies the payload with an 8-byte alignment requirement. */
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

int emb_get_mode(uint32_t *mode)
{
    if (emb_check() != 0)
        return -1;
    if (mode == NULL) {
        errno = EINVAL;
        return -1;
    }
    _Alignas(EMB_ABI_ALIGN) uint32_t value = 0;
    /* 内核 ioctl 返回写回字节数（GET_MODE 为 4），只有负值才是错误。 */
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
