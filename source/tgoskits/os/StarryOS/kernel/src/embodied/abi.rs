//! 用户态-内核 ABI（**稳定契约**）。
//!
//! 这是 guest 用户态程序（`apps/starry/embodied-runtime/`）与内核之间唯一允许的
//! 接口面。修改任何常量或结构体布局前必须：
//! 1. 递增 [`EMBODIED_ABI_VERSION`]；
//! 2. 同步更新 guest 测试程序（lcr 维护）与 `tools/bridge`（xmj 维护）；
//! 3. 在 commit message 中标注 `[abi]`。
//!
//! 结构体布局规则：`#[repr(C)]` + bytemuck 派生（与上游 mm/access.rs 一致），
//! 禁止引入带 padding 语义变化的字段重排。布局由文件末尾的编译期断言守卫：
//! 任何字段增删/重排导致 size 或 offset 变化都会**编译失败**，而不是运行时踩内存。

/// ABI 版本。guest 启动时先 GET_VERSION，不匹配即报错退出，防止误读内存。
pub const EMBODIED_ABI_VERSION: u64 = 1;

/// ioctl 命令字。白名单制：编号含义不再变动，只允许追加。
///
/// 返回值约定：成功时返回**写回用户态的字节数**（GET_VERSION=8、GET_INFO=32），
/// 无输出的命令（REGISTER/UNREGISTER）返回 0；失败返回 -1 并置 errno。
/// guest 侧一律用 `>= 0` 判定成功，不要写成 `== 0`。
///
/// 编号是项目私有 ABI（方案 §9.1），不与 Linux 通用 ioctl 的 _IOW 编码混用。
pub const IOC_GET_VERSION: u32 = 1;
pub const IOC_GET_INFO: u32 = 2;
/// 注册当前线程的负载画像。arg = `*const EmbProfileV1`（只读，56 字节）。
pub const IOC_REGISTER: u32 = 3;
/// 注销当前线程。arg 必须为 0。
pub const IOC_UNREGISTER: u32 = 4;
/// 周期边界重准入：以新画像替换当前线程的已注册画像。arg = `*const EmbProfileV1`。
pub const IOC_UPDATE: u32 = 5;
/// 声明当前线程一个 job 实例开始（计账边界）。arg 必须为 0。
pub const IOC_JOB_BEGIN: u32 = 6;
/// 声明当前线程 job 实例结束；内核据此计账并做过载检测。arg 必须为 0。
pub const IOC_JOB_END: u32 = 7;
/// 读回当前调度模式（u32：0=LO / 1=HI / 2=RECOVERING）。arg = `*mut u32`。
pub const IOC_GET_MODE: u32 = 8;
/// 设置消融开关（P4 对照实验）。arg = `*const u32`（位掩码，见 `ABLATION_*`）。
pub const IOC_SET_ABLATION: u32 = 9;
/// Current registered thread's reservation counters, sampled without resetting them.
pub const IOC_GET_JOB_BUDGET: u32 = 10;

/// All values refer only to the requesting thread and its current reservation.
#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
pub struct EmbJobBudget {
    pub charged_cpu_ns: u64,
    pub cbs_exhaustions: u64,
}

// ---- 缓冲子系统（owner: lcr），命令号 16..31 ----
/// 创建受管缓冲对象。arg = `*mut EmbBufSpec`（入参出参共用，out_handle 写回）。
pub const IOC_BUF_CREATE: u32 = 16;
/// 销毁缓冲对象并退还配额。arg = handle 值（非指针）。
pub const IOC_BUF_DESTROY: u32 = 17;
/// 查询缓冲对象与配额占用。arg = `*mut EmbBufStatus`。
pub const IOC_BUF_QUERY: u32 = 18;
/// v1.1 扩展（lcr）：读入 [`EmbBufAttach`]，写回作业租约号。
pub const IOC_BUF_ATTACH: u32 = 19;
/// v1.1 扩展（lcr）：租约号值参数，释放作业在途引用。
pub const IOC_BUF_DETACH: u32 = 20;
/// v1.1 扩展（lcr）：读入 [`EmbBufImport`]，把 memfd 纳入受管。
pub const IOC_BUF_IMPORT: u32 = 21;

// ---- 加速器子系统（owner: xmj），命令号 32..47 ----
/// 提交 AI job。arg = `*mut EmbAccSpec`（out_job_id 写回）。
pub const IOC_ACC_SUBMIT: u32 = 32;
/// 取消 job。QUEUED 直接取消；RUNNING 置取消请求，完成时转 CANCELED。arg = job_id 值。
pub const IOC_ACC_CANCEL: u32 = 33;
/// 查询 job 状态（软件后端惰性推进：查询时判定超时/完成）。arg = `*mut EmbAccStatus`。
pub const IOC_ACC_QUERY: u32 = 34;
/// Explicit worker lifecycle command, sharing the accelerator queue.
pub const IOC_ACC_WORKER_SUBMIT: u32 = 35;
/// Explicit worker lifecycle command, sharing the accelerator queue.
pub const IOC_ACC_WORKER_DONE: u32 = 36;
/// Explicit worker lifecycle command, sharing the accelerator queue.
pub const IOC_ACC_WORKER_FAIL: u32 = 37;
/// Explicit worker lifecycle command, sharing the accelerator queue.
pub const IOC_ACC_REAP: u32 = 38;
/// Check the age of a camera observation before forwarding a motion command.
pub const IOC_VISION_CHECK: u32 = 48;
/// A frame-consuming decision with bounded capture time and identifiable generation and sequence.
pub const IOC_VISION_FRAME_CHECK: u32 = 49;

/// Camera observation lifetime for the visual control loop.
pub const VISION_MAX_AGE_NS: u64 = 1_500_000_000;

#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
pub struct EmbVisionCheck {
    pub captured_ns: u64,
    pub checked_ns: u64,
    pub allowed: u64,
}

#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
pub struct EmbVisionFrameCheck {
    pub earliest_ns: u64,
    pub latest_ns: u64,
    pub generation: u64,
    pub sequence: u64,
    pub checked_ns: u64,
    pub allowed: u64,
}

/// Evaluate the original 1.5 second limit using the guest kernel monotonic clock.
pub fn vision_fresh(captured: u64, now: u64) -> bool {
    captured != 0 && now.checked_sub(captured).is_some_and(|age| age <= VISION_MAX_AGE_NS)
}

// ---- 消融开关位（IOC_SET_ABLATION 的入参）----
/// 关闭调度模式对 buffer/accel 的降级联动（C-S 对照：只有模式，没有联动）。
pub const ABLATION_SCHED_LINK: u32 = 1 << 0;

/// 消融位：关掉“受管内存在过载/降级时拒绝低关键新分配”这条策略，
/// 但保留调度联动与 AI 仲裁，用于 C-M 对照组。
pub const ABLATION_BUFFER_POLICY: u32 = 1 << 1;
/// 全部已定义位。未定义位由 set_ablation 拒绝，防止拼写错误静默生效。
pub const ABLATION_ACCEL_FIFO: u32 = 1 << 2;
/// Supported ablation mask.
pub const ABLATION_ALL: u32 = ABLATION_SCHED_LINK | ABLATION_BUFFER_POLICY | ABLATION_ACCEL_FIFO;

/// 全部 ABI 结构体的天然对齐（字段均为 u64）。
pub const ABI_ALIGN: usize = 8;

/// 单次提交负载上限（16 MiB）。超限在设备层直接拒绝，避免无界计数与后续
/// 缓冲配额统计失真。P1 的 memfd ring 单槽上限不得大于此值。
pub const MAX_SUBMISSION_BYTES: usize = 16 * 1024 * 1024;

/// `/dev/embodied` ioctl(IOC_GET_INFO) 返回的计数快照。
#[repr(C)]
#[derive(Debug, Clone, Copy, Default, bytemuck::NoUninit)]
pub struct EmbodiedInfo {
    /// 固定为 [`EMBODIED_ABI_VERSION`]，guest 用于自检。
    pub abi_version: u64,
    /// 累计提交次数。
    pub submissions: u64,
    /// 累计提交字节数。
    pub submission_bytes: u64,
    /// 累计完成次数。
    pub completions: u64,
}

/// 负载画像结构体长度（方案 §9.2 `emb_profile_v1`）。
pub const PROFILE_STRUCT_SIZE: u32 = 56;

/// 任务关键类别（内核显式校验，不使用未校验的 enum 直传）。
///
/// HC=0 / SC=1 / AI=2 / BE=3。当前校验只用到 HC（权限）与 BE（上界），
/// SC/AI 供 P1 后段的准入与计账逻辑使用，故暂标 allow(dead_code)。
pub const TASK_CLASS_HC: u32 = 0;
#[allow(dead_code)]
pub const TASK_CLASS_SC: u32 = 1;
#[allow(dead_code)]
pub const TASK_CLASS_AI: u32 = 2;
pub const TASK_CLASS_BE: u32 = 3;
/// 合法类别上界（含）。
pub const TASK_CLASS_MAX: u32 = TASK_CLASS_BE;

/// 负载画像 v1（**只读输入**，由 guest 用户态构造后经 IOC_REGISTER 提交）。
///
/// 语义：
/// - `runtime_lo_ns`：LO 模式预算（悲观执行时间）；`runtime_hi_ns`：HI 模式预算
/// - 约束链 `runtime_lo <= runtime_hi <= deadline <= period`，任一违反即 EINVAL
/// - `flags` / `reserved0` v1 必须为 0（未知位一律拒绝，不做静默忽略）
/// - `struct_size` 允许大于 v1（向前兼容的尾部扩展必须全零，由 guest 保证）
#[repr(C)]
#[derive(Debug, Clone, Copy, Default, bytemuck::NoUninit, bytemuck::AnyBitPattern)]
pub struct EmbProfileV1 {
    pub abi_version: u32,
    pub struct_size: u32,
    pub task_class: u32,
    pub flags: u32,
    pub runtime_lo_ns: u64,
    pub runtime_hi_ns: u64,
    pub deadline_ns: u64,
    pub period_ns: u64,
    pub cpu: u32,
    pub reserved0: u32,
}

impl EmbProfileV1 {
    /// 画像校验（全部为纯函数，可在 host 单测直接调用）。
    ///
    /// 顺序刻意从"结构完整性"到"语义合理性"：先确认版本/长度/保留位，
    /// 再看时间参数，保证错误码对 guest 有诊断价值。
    pub const fn validate(&self) -> Result<(), AbiError> {
        if self.abi_version != EMBODIED_ABI_VERSION as u32 {
            return Err(AbiError::ProfileVersionMismatch {
                found: self.abi_version,
            });
        }
        if self.struct_size < PROFILE_STRUCT_SIZE {
            return Err(AbiError::StructSizeTooSmall {
                found: self.struct_size,
            });
        }
        if self.flags != 0 {
            return Err(AbiError::UnsupportedFlags { found: self.flags });
        }
        if self.reserved0 != 0 {
            return Err(AbiError::ReservedNotZero);
        }
        if self.task_class > TASK_CLASS_MAX {
            return Err(AbiError::UnknownTaskClass {
                found: self.task_class,
            });
        }
        if self.period_ns == 0 {
            return Err(AbiError::InvalidPeriod);
        }
        if self.deadline_ns == 0 || self.deadline_ns > self.period_ns {
            return Err(AbiError::InvalidDeadline);
        }
        if self.runtime_lo_ns == 0
            || self.runtime_lo_ns > self.runtime_hi_ns
            || self.runtime_hi_ns > self.deadline_ns
        {
            return Err(AbiError::InvalidRuntime);
        }
        Ok(())
    }

    /// HC 类别标记（准入时用于权限判定）。
    pub const fn is_hard_critical(&self) -> bool {
        self.task_class == TASK_CLASS_HC
    }
}

// ---- 缓冲子系统 ABI（lcr）----

/// 缓冲类别上界（与任务类别共用 0..=3 编号：HC 控制 / 传感流 / 推理输入 / 背景）。
pub const BUF_CLASS_MAX: u32 = TASK_CLASS_MAX;

/// 缓冲创建入参（arg 指针，内核写回 `out_handle`）。32 字节。
#[repr(C)]
#[derive(Debug, Clone, Copy, Default, bytemuck::NoUninit, bytemuck::AnyBitPattern)]
pub struct EmbBufSpec {
    pub abi_version: u32,
    pub struct_size: u32,
    /// 0..=3，配额按类别记账。
    pub class: u32,
    /// v1 必须为 0。
    pub flags: u32,
    /// 期望大小（字节），0 或超 [`MAX_SUBMISSION_BYTES`] 拒绝。
    pub size: u64,
    /// 内核写回的 handle（id + generation 高位打包）。
    pub out_handle: u64,
}

/// 缓冲对象与配额状态查询出参。48 字节。
#[repr(C)]
#[derive(Debug, Clone, Copy, Default, bytemuck::NoUninit, bytemuck::AnyBitPattern)]
pub struct EmbBufStatus {
    pub abi_version: u32,
    pub struct_size: u32,
    pub class: u32,
    pub flags: u32,
    pub handle: u64,
    pub size: u64,
    /// 该类别当前已用配额（字节）。
    pub quota_used: u64,
    /// 该类别配额上限（字节）。
    pub quota_limit: u64,
}

// ---- 加速器子系统 ABI（xmj）----

/// job 状态编码（唯一终态：COMPLETED/CANCELED/EXPIRED/FAILED）。
#[allow(dead_code)]
pub const ACC_STATE_NEW: u32 = 0;
pub const ACC_STATE_QUEUED: u32 = 1;
pub const ACC_STATE_RUNNING: u32 = 2;
pub const ACC_STATE_COMPLETED: u32 = 3;
pub const ACC_STATE_CANCELED: u32 = 4;
pub const ACC_STATE_EXPIRED: u32 = 5;
pub const ACC_STATE_FAILED: u32 = 6;
/// 终态下界：`state >= ACC_TERMINAL_MIN` 即不可再迁移。
#[allow(dead_code)]
pub const ACC_TERMINAL_MIN: u32 = ACC_STATE_COMPLETED;

/// AI job 提交入参（内核写回 `out_job_id`）。40 字节。
#[repr(C)]
#[derive(Debug, Clone, Copy, Default, bytemuck::NoUninit, bytemuck::AnyBitPattern)]
pub struct EmbAccSpec {
    pub abi_version: u32,
    pub struct_size: u32,
    /// 受信关键性：0(HC) 最高，决定出队顺序。
    pub task_class: u32,
    /// v1 必须为 0。
    pub flags: u32,
    /// 相对截止期（从提交时刻计，超时未完成转 EXPIRED）。
    pub deadline_ns: u64,
    /// 软件后端的预计执行时长。
    pub duration_ns: u64,
    /// 内核写回的 job id（单调递增）。
    pub out_job_id: u64,
}

/// AI job 状态查询出参。40 字节。
#[repr(C)]
#[derive(Debug, Clone, Copy, Default, bytemuck::NoUninit, bytemuck::AnyBitPattern)]
pub struct EmbAccStatus {
    pub abi_version: u32,
    pub struct_size: u32,
    /// [`ACC_STATE_*`] 之一。
    pub state: u32,
    /// 位 0：RUNNING 期间收到取消请求。
    pub flags: u32,
    pub job_id: u64,
    pub submitted_ns: u64,
    /// 到达终态的单调时刻；未终态为 0。
    pub finished_ns: u64,
}

/// 作业租约请求（v1.1 扩展）：给对象登记一条"在途引用"。
///
/// 语义等价于"作业正在读这块数据"，因此即使 `BUF_DESTROY` 已摘台账，
/// 只要租约还在，页与配额就不回收；租约释放后才走最终销毁。
#[repr(C)]
#[derive(Debug, Clone, Copy, Default, bytemuck::NoUninit, bytemuck::AnyBitPattern)]
pub struct EmbBufAttach {
    /// 目标缓冲句柄（`BUF_CREATE`/`BUF_IMPORT` 的返回值）。
    pub handle: u64,
    /// 写回：租约号（`BUF_DETACH` 时原样传回）。
    pub out_lease: u64,
}

/// 受管导入请求（v1.1 扩展）：把一个已封好的 memfd 纳入配额与生命周期管理。
///
/// 导入不复制数据：页仍在用户自己的 memfd 里，用户照常用该 fd 做 `mmap`；
/// 内核只负责"这块内存值多少额度、谁拥有、何时失效、作业在途时不许回收"。
#[repr(C)]
#[derive(Debug, Clone, Copy, Default, bytemuck::NoUninit, bytemuck::AnyBitPattern)]
pub struct EmbBufImport {
    pub abi_version: u32,
    pub struct_size: u32,
    pub class: u32,
    pub flags: u32,
    /// 待导入 memfd 的 fd（同进程打开，且已加 `F_SEAL_SHRINK|F_SEAL_GROW`）。
    pub fd: u32,
    pub reserved: u32,
    /// 受管长度（页对齐，不得大于文件实际长度）。
    pub length: u64,
    /// 写回：受管句柄。
    pub out_handle: u64,
}

/// ioctl 命令分类（解码后的意图，设备层据此分发）。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum IoctlCommand {
    /// 写回 u64 版本号（guest 握手）。
    GetVersion,
    /// 写回 [`EmbodiedInfo`] 快照。
    GetInfo,
    /// 读入 [`EmbProfileV1`]，注册当前线程。
    Register,
    /// 注销当前线程（无参数）。
    Unregister,
    /// 读入 [`EmbProfileV1`]，替换当前线程画像并重走准入。
    Update,
    /// 计账边界：job 开始（无参数）。
    JobBegin,
    /// 计账边界：job 结束并做过载检测（无参数）。
    JobEnd,
    /// 写回当前调度模式（u32）。
    GetMode,
    /// 读入 [`EmbBufSpec`]，写回 handle（lcr）。
    BufCreate,
    /// handle 值参数：销毁缓冲并退还配额（lcr）。
    BufDestroy,
    /// 读入/写回 [`EmbBufStatus`]（lcr）。
    BufQuery,
    /// 读入/写回 [`EmbBufAttach`]，登记作业在途租约（lcr，v1.1）。
    BufAttach,
    /// 租约号值参数：释放作业在途租约（lcr，v1.1）。
    BufDetach,
    /// 读入/写回 [`EmbBufImport`]，把 memfd 纳入受管（lcr，v1.1）。
    BufImport,
    /// 读入 [`EmbAccSpec`]，写回 job id（xmj）。
    AccSubmit,
    /// job id 值参数：取消 job（xmj）。
    AccCancel,
    /// 读入/写回 [`EmbAccStatus`]，软件后端惰性推进（xmj）。
    AccQuery,
    /// Owner-operated worker lifecycle.
    AccWorkerSubmit,
    /// Owner-operated worker lifecycle.
    AccWorkerDone,
    /// Owner-operated worker lifecycle.
    AccWorkerFail,
    /// Owner-operated worker lifecycle.
    AccReap,
    /// 读入消融位图（hmb，P4 对照实验）。
    SetAblation,
    /// Read current CPU time and replenishable reservation exhaustion count.
    GetJobBudget,
    /// Check a visual motion candidate against the kernel monotonic clock.
    VisionCheck,
    /// Enforce freshness for one concrete frame before its consumption.
    VisionFrameCheck,
}

impl IoctlCommand {
    /// 该命令写回用户态的长度（字节）。ioctl 返回值与 arg 范围校验共用。
    pub const fn output_len(self) -> usize {
        match self {
            Self::GetVersion => core::mem::size_of::<u64>(),
            Self::GetInfo => core::mem::size_of::<EmbodiedInfo>(),
            Self::GetMode => core::mem::size_of::<u32>(),
            Self::GetJobBudget => core::mem::size_of::<EmbJobBudget>(),
            Self::BufQuery => core::mem::size_of::<EmbBufStatus>(),
            Self::AccQuery => core::mem::size_of::<EmbAccStatus>(),
            Self::VisionCheck => core::mem::size_of::<EmbVisionCheck>(),
            Self::VisionFrameCheck => core::mem::size_of::<EmbVisionFrameCheck>(),
            _ => 0,
        }
    }

    /// 该命令从用户态读入的长度（0 表示无指针输入）。
    pub const fn input_len(self) -> usize {
        match self {
            Self::Register | Self::Update => core::mem::size_of::<EmbProfileV1>(),
            Self::SetAblation => core::mem::size_of::<u32>(),
            Self::BufCreate => core::mem::size_of::<EmbBufSpec>(),
            Self::BufAttach => core::mem::size_of::<EmbBufAttach>(),
            Self::BufImport => core::mem::size_of::<EmbBufImport>(),
            Self::BufQuery => core::mem::size_of::<EmbBufStatus>(),
            Self::AccSubmit | Self::AccWorkerSubmit => core::mem::size_of::<EmbAccSpec>(),
            Self::AccQuery => core::mem::size_of::<EmbAccStatus>(),
            Self::VisionCheck => core::mem::size_of::<EmbVisionCheck>(),
            Self::VisionFrameCheck => core::mem::size_of::<EmbVisionFrameCheck>(),
            _ => 0,
        }
    }
}

/// 命令字解码。白名单外一律 `None`，设备层映射为 ENOTTY。
pub const fn decode_ioctl(cmd: u32) -> Option<IoctlCommand> {
    match cmd {
        IOC_GET_VERSION => Some(IoctlCommand::GetVersion),
        IOC_GET_INFO => Some(IoctlCommand::GetInfo),
        IOC_REGISTER => Some(IoctlCommand::Register),
        IOC_UNREGISTER => Some(IoctlCommand::Unregister),
        IOC_UPDATE => Some(IoctlCommand::Update),
        IOC_JOB_BEGIN => Some(IoctlCommand::JobBegin),
        IOC_JOB_END => Some(IoctlCommand::JobEnd),
        IOC_GET_MODE => Some(IoctlCommand::GetMode),
        IOC_GET_JOB_BUDGET => Some(IoctlCommand::GetJobBudget),
        IOC_BUF_CREATE => Some(IoctlCommand::BufCreate),
        IOC_BUF_DESTROY => Some(IoctlCommand::BufDestroy),
        IOC_BUF_QUERY => Some(IoctlCommand::BufQuery),
        IOC_BUF_ATTACH => Some(IoctlCommand::BufAttach),
        IOC_BUF_DETACH => Some(IoctlCommand::BufDetach),
        IOC_BUF_IMPORT => Some(IoctlCommand::BufImport),
        IOC_ACC_SUBMIT => Some(IoctlCommand::AccSubmit),
        IOC_ACC_CANCEL => Some(IoctlCommand::AccCancel),
        IOC_ACC_QUERY => Some(IoctlCommand::AccQuery),
        IOC_ACC_WORKER_SUBMIT => Some(IoctlCommand::AccWorkerSubmit),
        IOC_ACC_WORKER_DONE => Some(IoctlCommand::AccWorkerDone),
        IOC_ACC_WORKER_FAIL => Some(IoctlCommand::AccWorkerFail),
        IOC_ACC_REAP => Some(IoctlCommand::AccReap),
        IOC_VISION_CHECK => Some(IoctlCommand::VisionCheck),
        IOC_VISION_FRAME_CHECK => Some(IoctlCommand::VisionFrameCheck),
        IOC_SET_ABLATION => Some(IoctlCommand::SetAblation),
        _ => None,
    }
}

/// ABI 校验错误（设备层统一映射为 errno，见 `pseudofs/dev/embodied.rs`）。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AbiError {
    /// guest 期望的版本与内核不一致。
    VersionMismatch { found: u64 },
    /// ioctl 参数为空指针。
    NullArgument,
    /// ioctl 参数未按 [`ABI_ALIGN`] 对齐。
    MisalignedArgument,
    /// `arg + len` 溢出地址空间。
    ArgumentRangeOverflow,
    /// 单次提交超过 [`MAX_SUBMISSION_BYTES`]。
    PayloadTooLarge { len: usize },
    /// 计数快照自相矛盾（完成数 > 提交数等）。
    CounterInconsistent,
    /// 该命令不接受参数（如 UNREGISTER 传了非 0 arg）。
    UnexpectedArgument,
    /// 画像 `struct_size` 小于 v1 尺寸。
    StructSizeTooSmall { found: u32 },
    /// 画像出现 v1 未定义的 flag 位。
    UnsupportedFlags { found: u32 },
    /// 画像保留字段非 0。
    ReservedNotZero,
    /// 画像类别超出 0..=3。
    UnknownTaskClass { found: u32 },
    /// 周期为 0。
    InvalidPeriod,
    /// 截止期为 0 或大于周期。
    InvalidDeadline,
    /// 预算非法：lo == 0，或 lo > hi，或 hi > deadline。
    InvalidRuntime,
    /// 画像版本与内核不一致。
    ProfileVersionMismatch { found: u32 },
    /// 当前线程已注册。
    AlreadyRegistered,
    /// 当前线程未注册。
    NotRegistered,
    /// 注册表已满。
    CapacityExhausted,
    /// 无权注册该类别（HC 仅管理员）。
    PermissionDenied,
    /// 准入拒绝：Σ C/T 超出利用率上限（回滚后报告）。
    AdmissionDenied,
    /// 目标 fd 不是可用的 memfd（已关闭、非 memfd 或跨进程）。
    ImportNotManaged,
    /// memfd 缺少必需的 seal（`F_SEAL_SHRINK`/`F_SEAL_GROW`）。
    SealsMissing { found: u32 },
    /// 上游EDF/CBS策略构造或调度器准入失败。
    SchedulerRejected,
    /// JOB_END 无对应的 JOB_BEGIN。
    NoActiveJob,
    /// 缓冲 handle 不存在或代际过期。
    UnknownHandle,
    /// job id 不存在。
    UnknownJob,
    /// job 已在终态，不能再迁移/取消。
    AlreadyTerminal,
    /// 缓冲大小为 0 或超出上限。
    InvalidBufferSize,
}

/// 版本兼容判定：guest 握手与快照自检共用同一判据。
pub const fn is_compatible(version: u64) -> bool {
    version == EMBODIED_ABI_VERSION
}

/// ioctl 参数校验：非空、按 [`ABI_ALIGN`] 对齐、`addr + len` 不溢出。
///
/// 只做地址形态校验，真正的可写性由 `vm_write` 的可达性检查兜底
/// （两层校验都通过才写入，防止用户态传内核地址）。
pub const fn check_arg(arg: usize, len: usize) -> Result<(), AbiError> {
    if arg == 0 {
        return Err(AbiError::NullArgument);
    }
    if arg % ABI_ALIGN != 0 {
        return Err(AbiError::MisalignedArgument);
    }
    match arg.checked_add(len) {
        Some(_) => Ok(()),
        None => Err(AbiError::ArgumentRangeOverflow),
    }
}

/// 按命令语义校验 ioctl 参数：
/// - `UNREGISTER` 必须 arg == 0（拒绝"带垃圾参数的成功"）
/// - 其余命令的 arg 必须是非空、对齐、`arg + max(input, output)` 不溢出的用户指针
pub const fn check_ioctl_arg(cmd: IoctlCommand, arg: usize) -> Result<(), AbiError> {
    match cmd {
        // 值参数（非指针）：句柄 / job id，必须非 0。
        IoctlCommand::BufDestroy | IoctlCommand::BufDetach | IoctlCommand::AccCancel | IoctlCommand::AccWorkerDone | IoctlCommand::AccWorkerFail | IoctlCommand::AccReap => {
            if arg == 0 {
                return Err(AbiError::UnexpectedArgument);
            }
            Ok(())
        }
        // 无参数命令：必须 arg == 0。
        IoctlCommand::Unregister | IoctlCommand::JobBegin | IoctlCommand::JobEnd => {
            if arg != 0 {
                return Err(AbiError::UnexpectedArgument);
            }
            Ok(())
        }
        _ => {
            let input = cmd.input_len();
            let output = cmd.output_len();
            let len = if input > output { input } else { output };
            check_arg(arg, len)
        }
    }
}

impl EmbodiedInfo {
    /// 快照自检：版本匹配 + 计数单调性自洽。
    ///
    /// 由设备层在写回用户态前调用。P1/P2 各 owner 更新计数后必须保持
    /// 这些不变式，否则该次 GET_INFO 返回 EINVAL（宁可失败也不吐脏数据）。
    pub const fn validate(&self) -> Result<(), AbiError> {
        if !is_compatible(self.abi_version) {
            return Err(AbiError::VersionMismatch {
                found: self.abi_version,
            });
        }
        // 没有提交就不可能有完成；完成数不得超过提交数。
        if self.completions > self.submissions {
            return Err(AbiError::CounterInconsistent);
        }
        // 有提交必有字节（零字节提交在 guest 侧被禁止，见 MAX_SUBMISSION_BYTES 校验）。
        if self.submissions == 0 && self.submission_bytes != 0 {
            return Err(AbiError::CounterInconsistent);
        }
        Ok(())
    }
}

// ---- 编译期布局守卫（ABI 冻结的机器检查）----
// 任何字段增删/重排都会让下列断言失败，编译即终止；改这里必须同步递增
// EMBODIED_ABI_VERSION 并通知 lcr/xmj。
const _: () = {
    use core::mem::{align_of, offset_of, size_of};

    assert!(size_of::<EmbodiedInfo>() == 32);
    assert!(align_of::<EmbodiedInfo>() == 8);
    assert!(offset_of!(EmbodiedInfo, abi_version) == 0);
    assert!(offset_of!(EmbodiedInfo, submissions) == 8);
    assert!(offset_of!(EmbodiedInfo, submission_bytes) == 16);
    assert!(offset_of!(EmbodiedInfo, completions) == 24);

    // 画像 v1 布局（C 侧 _Static_assert(sizeof == 56) 必须与此一致）。
    assert!(size_of::<EmbProfileV1>() == PROFILE_STRUCT_SIZE as usize);
    assert!(align_of::<EmbProfileV1>() == 8);
    assert!(offset_of!(EmbProfileV1, abi_version) == 0);
    assert!(offset_of!(EmbProfileV1, struct_size) == 4);
    assert!(offset_of!(EmbProfileV1, task_class) == 8);
    assert!(offset_of!(EmbProfileV1, flags) == 12);
    assert!(offset_of!(EmbProfileV1, runtime_lo_ns) == 16);
    assert!(offset_of!(EmbProfileV1, runtime_hi_ns) == 24);
    assert!(offset_of!(EmbProfileV1, deadline_ns) == 32);
    assert!(offset_of!(EmbProfileV1, period_ns) == 40);
    assert!(offset_of!(EmbProfileV1, cpu) == 48);
    assert!(offset_of!(EmbProfileV1, reserved0) == 52);

    // 缓冲/加速器 ABI 布局。
    assert!(size_of::<EmbVisionFrameCheck>() == 48);
    assert!(size_of::<EmbBufSpec>() == 32);
    assert!(offset_of!(EmbBufSpec, out_handle) == 24);
    assert!(size_of::<EmbBufStatus>() == 48);
    assert!(offset_of!(EmbBufStatus, quota_used) == 32);
    assert!(size_of::<EmbAccSpec>() == 40);
    assert!(offset_of!(EmbAccSpec, out_job_id) == 32);
    assert!(size_of::<EmbAccStatus>() == 40);
    assert!(offset_of!(EmbAccStatus, finished_ns) == 32);

    // v1.1 扩展（导入/租约）布局。
    assert!(size_of::<EmbBufAttach>() == 16);
    assert!(offset_of!(EmbBufAttach, out_lease) == 8);
    assert!(size_of::<EmbBufImport>() == 40);
    assert!(offset_of!(EmbBufImport, fd) == 16);
    assert!(offset_of!(EmbBufImport, length) == 24);
    assert!(offset_of!(EmbBufImport, out_handle) == 32);

    // 命令字不得重复、不得为 0（0 在部分驱动约定里表示无效命令）。
    assert!(IOC_GET_VERSION != 0 && IOC_GET_INFO != 0);
    assert!(IOC_REGISTER != 0 && IOC_UNREGISTER != 0);
    assert!(IOC_GET_VERSION != IOC_GET_INFO);
    assert!(IOC_REGISTER != IOC_UNREGISTER);
};
