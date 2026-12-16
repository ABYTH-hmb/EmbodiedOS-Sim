//! 有界队列与稳定排序（xmj）：受信关键性 → 类内 deadline → 提交序号。
//!
//! 排序即选择：单执行槽模型下，"下一个运行谁"由 [`pick_next`] 在 QUEUED
//! 集合上按三元组取最小值决定。提交 id 单调递增，天然充当稳定序（同
//! 关键性同 deadline 时先到先得）。

use core::sync::atomic::{AtomicU64, Ordering};

use crate::sync::RawSpinLock;

use super::job::Job;

/// 队列容量（含在运行项；定长，锁内不分配）。
pub const MAX_JOBS: usize = 32;

pub(crate) static JOBS: RawSpinLock<[Option<Job>; MAX_JOBS]> = RawSpinLock::new([None; MAX_JOBS]);

/// 下一 job id（单调，充当提交序号）。
static NEXT_ID: AtomicU64 = AtomicU64::new(1);

/// 分配提交序号。
pub(crate) fn alloc_id() -> u64 {
    NEXT_ID.fetch_add(1, Ordering::Relaxed)
}

/// 稳定排序比较键：(关键性升序=HC 最先, deadline 升序, 提交序号升序)。
pub(crate) fn ordering_key(job: &Job) -> (u32, u64, u64) {
    if crate::embodied::manager::ablation() & crate::embodied::abi::ABLATION_ACCEL_FIFO != 0 {
        (0, 0, job.id)
    } else {
        (job.task_class, job.submitted_ns.saturating_add(job.deadline_ns), job.id)
    }
}

