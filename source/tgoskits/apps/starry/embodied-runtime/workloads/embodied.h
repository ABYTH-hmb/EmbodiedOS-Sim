/* Guest-side binding for the EmbodiedOS management device (/dev/embodied).
 *
 * The structures and command numbers mirror the kernel UAPI in
 * os/StarryOS/kernel/src/embodied/abi.rs. Keep both sides in lockstep: every
 * field, size and alignment here is checked against the kernel at compile time
 * there and at run time through ENOTTY/EINVAL.
 */
#ifndef WL_EMBODIED_H
#define WL_EMBODIED_H

#include <stdint.h>

#define EMB_DEVICE_PATH "/dev/embodied"

#define EMB_ABI_VERSION 1u
/* The kernel rejects unaligned ioctl payloads; every argument is 8-byte
 * aligned (abi.rs: check_ioctl_arg). */
#define EMB_ABI_ALIGN 8u

enum emb_ioctl {
    EMB_IOC_GET_VERSION = 1,
    EMB_IOC_GET_INFO = 2,
    EMB_IOC_REGISTER = 3,
    EMB_IOC_UNREGISTER = 4,
    EMB_IOC_UPDATE = 5,
    EMB_IOC_JOB_BEGIN = 6,
    EMB_IOC_JOB_END = 7,
    EMB_IOC_GET_MODE = 8,
    EMB_IOC_SET_ABLATION = 9,
    EMB_IOC_BUF_CREATE = 16,
    EMB_IOC_BUF_DESTROY = 17,
    EMB_IOC_BUF_QUERY = 18,
};

enum emb_task_class {
    EMB_CLASS_HC = 0,
    EMB_CLASS_SC = 1,
    EMB_CLASS_AI = 2,
    EMB_CLASS_BE = 3,
};

enum emb_mode {
    EMB_MODE_LO = 0,
    EMB_MODE_HI = 1,
    EMB_MODE_RECOVERING = 2,
};

#define EMB_ABLATION_SCHED_LINK 1u

/* EmbProfileV1: 56 bytes, must match abi.rs. */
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

/* EmbBufSpec: 32 bytes. The kernel writes the issued handle back into
 * out_handle and allocates the backing pages itself (P3 data plane). */
struct emb_buf_spec {
    uint32_t abi_version;
    uint32_t struct_size;
    uint32_t task_class;
    uint32_t flags;
    uint64_t size;
    uint64_t out_handle;
};

/* EmbBufStatus: 48 bytes, filled by BUF_QUERY. */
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

/* Opens /dev/embodied once per process. Returns 0 on success, -1 with errno
 * set otherwise (ENOENT means the kernel feature is compiled out). */
int emb_open(void);
/* FD of the open device, or -1. */
int emb_fd(void);
const char *emb_task_class_name(uint32_t task_class);
const char *emb_mode_name(uint32_t mode);

/* Registers the calling thread with its profile. tid is implicit (the kernel
 * uses the caller). HC requires euid 0. */
int emb_register(uint32_t task_class, uint64_t runtime_lo_ns, uint64_t runtime_hi_ns,
                 uint64_t deadline_ns, uint64_t period_ns);
int emb_unregister(void);
int emb_set_ablation(uint32_t flags);
int emb_job_begin(void);
int emb_job_end(void);
int emb_get_mode(uint32_t *mode);

/* Managed buffer: the returned handle is both the object identity and the mmap
 * offset, shifted left by 12 (mmap requires a page-aligned offset while the
 * low bits of the handle carry the object id). Map it with
 *   mmap(NULL, size, PROT_READ|PROT_WRITE, MAP_SHARED, emb_fd(), handle << 12)
 * The mapping stays valid after BUF_DESTROY until munmap: pages and quota are
 * released when the last reference (table slot or mapping) goes away. */
int emb_buf_create(uint32_t task_class, uint64_t size, uint64_t *handle);
int emb_buf_destroy(uint64_t handle);
int emb_buf_query(uint64_t handle, struct emb_buf_status *status);

/* Prints the device's textual observation surface, one line per counter,
 * prefixed with "EMB_COUNTER <tag> ". */
void emb_dump(const char *tag);

#endif
