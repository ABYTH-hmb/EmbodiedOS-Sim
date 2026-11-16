//! 全局计数器与快照（`/dev/embodied` 可观测面的数据源）。
//!
//! 骨架期只做计数；P1（hmb 准入 / lcr 缓冲配额）落位后，对应 owner 把
//! 自己的统计并入本文件或通过 [`snapshot`] 聚合，保持 guest 读到的
//! [`abi::EmbodiedInfo`] 布局不变（ABI 冻结规则见 abi.rs）。

use core::sync::atomic::{AtomicU64, Ordering};

use super::abi;

/// 累计提交的 job 次数（由 /dev/embodied 写路径驱动；P1 将替换为完整准入事务）。
static SUBMISSION_COUNT: AtomicU64 = AtomicU64::new(0);
/// 累计提交的负载字节数（骨架期观测值，后续用于带宽配额统计）。
static SUBMISSION_BYTES: AtomicU64 = AtomicU64::new(0);
/// 累计完成的 job 次数（P2 接入 accel 后由完成路径驱动）。
static COMPLETION_COUNT: AtomicU64 = AtomicU64::new(0);

/// 记录一次提交。`bytes` 为本次写入 /dev/embodied 的负载长度。
pub fn account_submission(bytes: u64) {
    SUBMISSION_COUNT.fetch_add(1, Ordering::Relaxed);
    SUBMISSION_BYTES.fetch_add(bytes, Ordering::Relaxed);
}

/// 记录一次完成。P2 由 accel 完成回调调用；骨架期无调用方。
#[allow(dead_code)]
pub fn account_completion() {
    COMPLETION_COUNT.fetch_add(1, Ordering::Relaxed);
}

/// 生成当前计数快照（ioctl GET_INFO 与 /dev/embodied 文本读共用的数据源）。
pub fn snapshot() -> abi::EmbodiedInfo {
    abi::EmbodiedInfo {
        abi_version: abi::EMBODIED_ABI_VERSION,
        submissions: SUBMISSION_COUNT.load(Ordering::Relaxed),
        submission_bytes: SUBMISSION_BYTES.load(Ordering::Relaxed),
        completions: COMPLETION_COUNT.load(Ordering::Relaxed),
    }
}
