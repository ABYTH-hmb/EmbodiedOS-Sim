//! 软件定时后端（xmj）：惰性推进的完成模型 + 故障注入位。
//!
//! 惰性推进：不启动定时器，任何 SUBMIT/CANCEL/QUERY 都先调 [`drive`]——
//! 按"现在"推进 RUNNING 落终态、QUEUED 升 RUNNING。对 TCG 仿真环境
//! 这是最稳的模型（无中断时序假设），且天然幂等。
//!
//! 故障注入（P3 用）：改 [`FAIL_RATE_PER_MILLE`] / [`NEVER_COMPLETE`] 即可
//! 模拟延迟/永不/失败，无需改状态机。

use core::sync::atomic::AtomicU64;

use crate::embodied::abi::{ACC_STATE_EXPIRED, ACC_STATE_QUEUED, ACC_STATE_RUNNING};

use super::backend::AcceleratorBackend;
use super::queue::{alloc_id, JOBS};

pub(crate) fn now_ns() -> u64 {
    ax_hal::time::monotonic_time().as_nanos() as u64
}

/// 故障注入：千分比概率把完成的 job 判 FAILED（0 = 关闭）。
#[allow(dead_code)]
pub static FAIL_RATE_PER_MILLE: AtomicU64 = AtomicU64::new(0);
/// 故障注入：设为 1 后 RUNNING 永不完成（测取消/超时路径）。
#[allow(dead_code)]
pub static NEVER_COMPLETE: AtomicU64 = AtomicU64::new(0);

/// 推进状态机（幂等）：返回本次到达终态的 job 数。
pub fn drive() -> usize {
    let now = now_ns();
    let mut transitions = 0;
    let mut jobs = JOBS.lock();

    // 1) RUNNING 落终态：到时长 → COMPLETED/CANCELED；超 deadline → EXPIRED。
    for job in jobs.iter_mut().flatten() {
        if job.state != ACC_STATE_RUNNING || job.real_worker {
            continue;
        }
        if now.saturating_sub(job.started_ns) >= job.duration_ns {
            let _state = job.complete();
            transitions += 1;
        } else if now > job.submitted_ns.saturating_add(job.deadline_ns) {
            job.state = ACC_STATE_EXPIRED;
            job.finished_ns = now;
            transitions += 1;
        }
    }

    // 2) QUEUED 升 RUNNING：单执行槽，按稳定排序取一个。
    //    先到截止期的 QUEUED 也要判 EXPIRED（排队过久）。
    for job in jobs.iter_mut().flatten() {
        if job.state == ACC_STATE_QUEUED && now > job.submitted_ns.saturating_add(job.deadline_ns)
        {
            job.state = ACC_STATE_EXPIRED;
            job.finished_ns = now;
            transitions += 1;
        }
    }
    if jobs
        .iter()
        .flatten()
        .any(|job| job.state == ACC_STATE_RUNNING)
    {
        return transitions;
    }
    if let Some(next_id) = jobs
        .iter()
        .flatten()
        .filter(|job| job.state == ACC_STATE_QUEUED)
        .min_by_key(|job| super::queue::ordering_key(*job))
        .map(|job| job.id)
    {
        let slot = jobs
            .iter_mut()
            .find(|slot| slot.as_ref().is_some_and(|job| job.id == next_id))
            .expect("just found");
        let job = slot.as_mut().expect("checked some");
        job.state = ACC_STATE_RUNNING;
        job.started_ns = now;
        if job.real_worker {
            super::WORKER_GRANTS.fetch_add(1, core::sync::atomic::Ordering::Relaxed);
        }
        transitions += 1;
    }
    transitions
}

/// 提交（由 queue 层调用前已完成容量检查）。分配 id 并入队。
pub(crate) fn submit_new(
    owner: u64,
    real_worker: bool,
    task_class: u32,
    deadline_ns: u64,
    duration_ns: u64,
) -> Result<(u64, u64), crate::embodied::abi::AbiError> {
    let id = alloc_id();
    let submitted_ns = now_ns();
    let mut jobs = JOBS.lock();
    let slot = jobs
        .iter_mut()
        .find(|slot| slot.is_none())
        .ok_or(crate::embodied::abi::AbiError::CapacityExhausted)?;
    *slot = Some(super::job::Job {
        id,
        owner,
        real_worker,
        task_class,
        deadline_ns,
        duration_ns,
        submitted_ns,
        started_ns: 0,
        finished_ns: 0,
        state: ACC_STATE_QUEUED,
        cancel_requested: false,
    });
    drop(jobs);
    Ok((id, submitted_ns))
}

/// 软件定时后端（见 backend.rs 的注册点；P3 bridge/KPU 接线后启用）。
#[allow(dead_code)]
pub struct SoftwareBackend;

impl AcceleratorBackend for SoftwareBackend {
    fn name(&self) -> &'static str {
        "software"
    }
    fn poll(&self) -> usize {
        drive()
    }
}
