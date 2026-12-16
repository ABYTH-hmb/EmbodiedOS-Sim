/* libembodied：guest 侧访问 /dev/embodied 的唯一入口。
 *
 * 约定（与内核 abi.rs 的 ioctl 语义严格对应）：
 *   1) 内核成功时返回"写回的字节数"（GET_VERSION=8、GET_MODE=4、
 *      BUF_QUERY=48、GET_INFO=32），其余命令返回 0。因此判错一律用 `< 0`，
 *      不能用 `!= 0`。
 *   2) 参数指针必须 8 字节对齐且非空（check_ioctl_arg 会直接 EFAULT/EINVAL）。
 *   3) 未知命令返回 ENOTTY —— 这正好可以用来探测扩展命令是否存在。
 *   4) HC 类别注册要求 euid 0；BE 在 HI 模式会被拒 EDQUOT。
 *
 * 本头文件不含实现，所有函数在 libembodied.c 里；设备 fd 进程内单例
 * （emb_open 幂等，emb_close 关闭）。
 */
#ifndef LIBEMBODIED_H
#define LIBEMBODIED_H

#include "embodied_uapi.h"

/* 打开 /dev/embodied（幂等）。返回 0 成功；-1 且 errno=ENOENT 表示内核未编译
 * embodied 特性。 */
int emb_open(void);
int emb_close(void);
/* 当前进程持有的设备 fd，未打开时为 -1。 */
int emb_fd(void);

/* 版本协商：读内核 GET_VERSION 并比对 EMB_ABI_VERSION。
 *   kernel_version 可为 NULL。
 * 返回 0 表示一致；-1 且 errno=EPROTO 表示内核与用户态 ABI 版本不匹配
 * （此时任何后续命令都可能返回 ENOTTY/EINVAL，应停止使用设备）；
 * -1 且其它 errno 表示设备不可用。 */
int emb_negotiate(uint32_t *kernel_version);

/* 名称与诊断。 */
const char *emb_task_class_name(uint32_t task_class);
const char *emb_mode_name(uint32_t mode);
/* 把 errno 值翻译成稳定的短名（报告里打印用，避免各平台 strerror 文案差异）。 */
const char *emb_errno_name(int error);

/* 调度画像与作业计账。tid 由内核取调用线程自身。 */
int emb_register(uint32_t task_class, uint64_t runtime_lo_ns, uint64_t runtime_hi_ns,
                 uint64_t deadline_ns, uint64_t period_ns);
int emb_unregister(void);
int emb_set_ablation(uint32_t flags);
int emb_job_begin(void);
int emb_job_end(void);
int emb_get_job_budget(struct emb_job_budget *sample);
int emb_get_mode(uint32_t *mode);

/* 内核分配页的受管缓冲。句柄既标识对象也是 mmap 的偏移来源：
 *   mmap(NULL, size, PROT_READ|PROT_WRITE, MAP_SHARED, emb_fd(), handle << 12)
 * BUF_DESTROY 之后既有映射仍可读写，页与配额等最后一个引用消失才回账。 */
int emb_buf_create(uint32_t task_class, uint64_t size, uint64_t *handle);
int emb_buf_destroy(uint64_t handle);
int emb_buf_query(uint64_t handle, struct emb_buf_status *status);

/* 受管导入：把已 seal 的 memfd 纳入配额与生命周期（不复制数据）。
 * 失败 errno：EACCES(13) 表示 seal 不全；EINVAL 表示长度/类别/flags 不合法或 fd 不是
 * memfd；EDQUOT 表示类别或全局额度不足。 */
int emb_buf_import(int fd, uint32_t task_class, uint64_t length, uint64_t *handle);

/* 作业租约：为对象登记/释放一条在途引用。租约号由内核分配，用户只保管号码。
 * attach 失败 errno=ENOENT 表示句柄无效或对象已进入 CLOSING。 */
int emb_buf_attach(uint64_t handle, uint64_t *lease);
int emb_buf_detach(uint64_t lease);

/* 打印设备文本观测面（24 行 key value），每行加前缀 "EMB_COUNTER <tag> "。 */
void emb_dump(const char *tag);


/* 加速作业：提交/查询/取消（命令号 32/33/34，与 abi.rs 对应）。
 * v1 后端是软件模拟：duration_ns 到了才算完成，超 deadline 转 EXPIRED。
 * 提交受与缓冲相同的降级门控：HI 时低关键类（BE）返回 EDQUOT。 */
int emb_acc_submit(uint32_t task_class, uint64_t deadline_ns, uint64_t duration_ns,
                   uint64_t *job_id);
int emb_acc_worker_submit(uint32_t task_class, uint64_t deadline_ns, uint64_t *job_id);
int emb_acc_worker_finish(uint64_t job_id, int succeeded);
int emb_acc_reap(uint64_t job_id);
int emb_acc_cancel(uint64_t job_id);
int emb_acc_query(uint64_t job_id, struct emb_acc_status *status);
#endif
