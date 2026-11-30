//! 配额策略（lcr）：四类缓冲的字节配额上限。
//!
//! 类别编号与任务类别对齐（0=HC 控制 / 1=传感流 / 2=推理输入 / 3=背景）。
//! 上限用千字节级常量，总配额 ≤ [`crate::embodied::abi::MAX_SUBMISSION_BYTES`]，
//! 防止台账无界增长。

use crate::embodied::abi::BUF_CLASS_MAX;

/// 每类配额上限（字节）。v1 等分 4 MiB；后续实验按负载画像调参。
pub const QUOTA_LIMITS: [u64; (BUF_CLASS_MAX + 1) as usize] = [
    4 * 1024 * 1024, // HC 控制通道：低时延优先，配额保底
    4 * 1024 * 1024, // 传感流：帧率敏感
    4 * 1024 * 1024, // 推理输入：批量大
    4 * 1024 * 1024, // 背景：可被挤占
];

/// 全局配额上限（所有类合计）。
pub const GLOBAL_LIMIT: u64 = 16 * 1024 * 1024;

/// 查某类配额上限。降级期间按 [`crate::embodied::manager::quota_scale_per_mille`]
/// 收紧（HI 500‰ / RECOVERING 750‰），正常期为满额。
pub fn limit_of(class: u32) -> u64 {
    let base = QUOTA_LIMITS[class as usize % QUOTA_LIMITS.len()];
    base.saturating_mul(crate::embodied::manager::quota_scale_per_mille()) / 1000
}

/// 单个 owner（一个受管线程）能占用的字节上限。
///
/// 与类别上限正交：类别上限约束"某一类合计"，owner 上限约束"某一个任务"，
/// 防止单个任务把整类额度吃光，也让"谁占了多少"可以单独追责。
pub const OWNER_LIMIT: u64 = 2 * 1024 * 1024;

/// 查单个 owner 的当前上限（降级期间同样按千分比收紧）。
pub fn owner_limit() -> u64 {
    OWNER_LIMIT.saturating_mul(crate::embodied::manager::quota_scale_per_mille()) / 1000
}

