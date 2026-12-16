/* EmbodiedOS 管理设备的用户态 ABI 定义（guest 侧唯一真源）。
 *
 * 与内核 os/StarryOS/kernel/src/embodied/abi.rs 一一对应：命令号、结构体布局、
 * 对齐要求都不能自行改动，改动必须两端同时进行。本文件只放"数据形状"，
 * 不放任何系统调用逻辑；逻辑在 libembodied.c。
 *
 * 命名约定：kernel 端结构体叫 EmbProfileV1/EmbBufSpec/...，这里是
 * emb_profile_v1/emb_buf_spec/...，字段顺序与宽度完全一致。
 */
#ifndef LIBEMBODIED_UAPI_H
#define LIBEMBODIED_UAPI_H

#include <stdint.h>

#define EMB_DEVICE_PATH "/dev/embodied"

/* ABI 版本：内核创建设备时导出 u64，双方必须一致才继续用。 */
#define EMB_ABI_VERSION 1u
/* 内核 check_ioctl_arg 要求参数指针 8 字节对齐且非空，所有载荷按此对齐。 */
#define EMB_ABI_ALIGN 8u

/* 命令号分区（与 abi.rs 一致）：
 *   1-9  调度画像与作业计账
 *   16-18 缓冲对象（创建/销毁/查询）
 *   19-21 缓冲对象扩展（作业租约挂载/释放、memfd 受管导入）
 *   32-34 加速作业（xmj 负责） */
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
    EMB_IOC_GET_JOB_BUDGET = 10,
    EMB_IOC_BUF_CREATE = 16,
    EMB_IOC_BUF_DESTROY = 17,
    EMB_IOC_BUF_QUERY = 18,
    EMB_IOC_BUF_ATTACH = 19,
    EMB_IOC_BUF_DETACH = 20,
    EMB_IOC_BUF_IMPORT = 21,
    EMB_IOC_ACC_SUBMIT = 32,
    EMB_IOC_ACC_CANCEL = 33,
    EMB_IOC_ACC_QUERY = 34,
    EMB_IOC_ACC_WORKER_SUBMIT = 35,
    EMB_IOC_ACC_WORKER_DONE = 36,
    EMB_IOC_ACC_WORKER_FAIL = 37,
    EMB_IOC_ACC_REAP = 38,
    EMB_IOC_VISION_CHECK = 48,
    EMB_IOC_VISION_FRAME_CHECK = 49,
};

struct emb_vision_frame_check {
    uint64_t earliest_ns, latest_ns, generation, sequence, checked_ns, allowed;
};

struct emb_job_budget { uint64_t charged_cpu_ns; uint64_t cbs_exhaustions; };

/* 四类任务关键性。HC 注册需要 euid 0；BE 在 HI 模式会被拒绝新分配。 */
enum emb_task_class {
    EMB_CLASS_HC = 0,
    EMB_CLASS_SC = 1,
    EMB_CLASS_AI = 2,
    EMB_CLASS_BE = 3,
};

/* 全局过载模式：LO 正常、HI 过载、RECOVERING 半恢复（降级仍生效）。 */
enum emb_mode {
    EMB_MODE_LO = 0,
    EMB_MODE_HI = 1,
    EMB_MODE_RECOVERING = 2,
};

/* 消融位：打开后"sched 联动"在观测面上被隐藏，用于 CS 对照。 */
#define EMB_ABLATION_SCHED_LINK 1u

/* 消融位：关掉受管内存策略里的“过载拒绝低关键新分配”，用于 C-M 对照。 */
#define EMB_ABLATION_BUFFER_POLICY 2u
#define EMB_ABLATION_ACCEL_FIFO 4u

/* EmbProfileV1：56 字节。period/deadline 用绝对纳秒，runtime_lo<=runtime_hi<=deadline。 */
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

/* EmbBufSpec：32 字节。内核分配页，并把句柄写回 out_handle。 */
struct emb_buf_spec {
    uint32_t abi_version;
    uint32_t struct_size;
    uint32_t task_class;
    uint32_t flags;
    uint64_t size;
    uint64_t out_handle;
};

/* EmbBufStatus：48 字节，由 BUF_QUERY 回填。 */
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

/* EmbBufAttach：16 字节，BUF_ATTACH 的入参与回写。作业租约用它把"在途引用"
 * 挂到对象上：租约存在期间，即使 BUF_DESTROY 已摘台账，页与额度也不回收。 */
struct emb_buf_attach {
    uint64_t handle;
    uint64_t out_lease;
};

/* EmbBufImport：40 字节，BUF_IMPORT 的入参与回写。
 *
 * 语义是"受管导入"而不是"复制"：数据页始终在调用者的 memfd 里，内核只登记
 * 类别、owner、长度与配额，并把这个 memfd 钉住（持有引用），使对象在
 * BUF_DESTROY 之前不会消失。为保证内核保存的长度不会被用户事后改大改小，
 * 导入要求 memfd 已锁定 F_SEAL_SHRINK|F_SEAL_GROW。 */
struct emb_buf_import {
    uint32_t abi_version;
    uint32_t struct_size;
    uint32_t task_class;
    uint32_t flags;
    int32_t fd;
    uint32_t reserved;
    uint64_t length;
    uint64_t out_handle;
};


/* 加速作业状态机（xmj 负责的后端在 v1 是软件模拟，但门控与终态语义已在内核）。 */
enum emb_acc_state {
    EMB_ACC_STATE_NEW = 0,
    EMB_ACC_STATE_QUEUED = 1,
    EMB_ACC_STATE_RUNNING = 2,
    EMB_ACC_STATE_COMPLETED = 3,
    EMB_ACC_STATE_CANCELED = 4,
    EMB_ACC_STATE_EXPIRED = 5,
    EMB_ACC_STATE_FAILED = 6,
};

/* EmbAccSpec：40 字节。提交时内核写回 out_job_id。 */
struct emb_acc_spec {
    uint32_t abi_version;
    uint32_t struct_size;
    uint32_t task_class;
    uint32_t flags;
    uint64_t deadline_ns;
    uint64_t duration_ns;
    uint64_t out_job_id;
};

/* EmbAccStatus：40 字节，由 ACC_QUERY 回填。 */
struct emb_acc_status {
    uint32_t abi_version;
    uint32_t struct_size;
    uint32_t state;
    uint32_t flags;
    uint64_t job_id;
    uint64_t submitted_ns;
    uint64_t finished_ns;
};
#endif
