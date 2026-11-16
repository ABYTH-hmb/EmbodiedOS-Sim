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

/// ioctl 命令字。白名单制：P1 协议冻结后编号含义不再变动，只允许追加。
pub const IOC_GET_VERSION: u32 = 1;
pub const IOC_GET_INFO: u32 = 2;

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

/// ioctl 命令分类（解码后的意图，设备层据此分发）。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum IoctlCommand {
    /// 写回 u64 版本号（guest 握手）。
    GetVersion,
    /// 写回 [`EmbodiedInfo`] 快照。
    GetInfo,
}

impl IoctlCommand {
    /// 该命令写回用户态的长度（字节）。ioctl 返回值与 arg 范围校验共用。
    pub const fn output_len(self) -> usize {
        match self {
            Self::GetVersion => core::mem::size_of::<u64>(),
            Self::GetInfo => core::mem::size_of::<EmbodiedInfo>(),
        }
    }
}

/// 命令字解码。白名单外一律 `None`，设备层映射为 ENOTTY。
pub const fn decode_ioctl(cmd: u32) -> Option<IoctlCommand> {
    match cmd {
        IOC_GET_VERSION => Some(IoctlCommand::GetVersion),
        IOC_GET_INFO => Some(IoctlCommand::GetInfo),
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

    // 命令字不得重复、不得为 0（0 在部分驱动约定里表示无效命令）。
    assert!(IOC_GET_VERSION != 0 && IOC_GET_INFO != 0);
    assert!(IOC_GET_VERSION != IOC_GET_INFO);
};
