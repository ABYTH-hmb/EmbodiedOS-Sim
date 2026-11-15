//! 用户态-内核 ABI（**稳定契约**）。
//!
//! 这是 guest 用户态程序（`apps/starry/embodied-runtime/`）与内核之间唯一允许的
//! 接口面。修改任何常量或结构体布局前必须：
//! 1. 递增 [`EMBODIED_ABI_VERSION`]；
//! 2. 同步更新 guest 测试程序（lcr 维护）与 `tools/bridge`（xmj 维护）；
//! 3. 在 commit message 中标注 `[abi]`。
//!
//! 结构体布局规则：`#[repr(C)]` + bytemuck 派生（与上游 mm/access.rs 一致），
//! 禁止引入带 padding 语义变化的字段重排。

/// ABI 版本。guest 启动时先 GET_VERSION，不匹配即报错退出，防止误读内存。
pub const EMBODIED_ABI_VERSION: u64 = 1;

/// ioctl 命令字。P1 协议冻结后编号含义不再变动，只允许追加。
pub const IOC_GET_VERSION: u32 = 1;
pub const IOC_GET_INFO: u32 = 2;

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
