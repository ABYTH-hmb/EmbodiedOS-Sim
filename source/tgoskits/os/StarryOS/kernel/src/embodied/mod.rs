//! EmbodiedOS 子系统（比赛增量模块，上游 TGOSKits 无此目录）。
//!
//! 本模块是三项创新点的宿主与命名空间：
//! - P0-P1（hmb）：面向具身负载的混合关键性调度准入（profile / admission / mode）
//! - P1（lcr）：零拷贝实时缓冲与内存配额（buffer）
//! - P2（xmj）：AI job 与虚拟加速器资源仲裁（manager / accel，对应 docs/EmbodiedOS_完整实施方案.md §5）
//!
//! 当前（P0 骨架）只包含：
//! - [`abi`]：用户态-内核稳定契约（ioctl 命令字与结构体布局）
//! - 全局计数器 + [`snapshot`]：/dev/embodied 的最小可观测面
//!
//! 约定：本模块**不修改** `components/ax-task` 的运行队列与上游 EDF/CBS 实现；
//! 所有增量通过新增文件与对 `task/` 的只读桥接实现（答辩归因红线，见 NOTES.md）。

pub mod abi;

use core::sync::atomic::{AtomicU64, Ordering};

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
