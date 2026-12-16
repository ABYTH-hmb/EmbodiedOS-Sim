//! AI job 与虚拟加速器资源仲裁（owner：xmj，P2）。
//!
//! v1 范围（方案 §10.4 的及格线）：job 状态机（唯一终态）、有界队列、
//! 稳定排序（受信关键性 → 类内 deadline → 提交序号）、软件定时后端
//! （惰性推进：SUBMIT/CANCEL/QUERY 时按单调时钟推进状态，不引入定时器中断）。
//!
//! 各子模块：[`job`] 状态机与唯一终态；[`queue`] 有界队列与排序；
//! [`backend`] 后端 trait；[`software`] 软件定时后端。

pub mod backend;
pub mod job;
pub mod queue;
pub mod software;

use crate::embodied::abi::{
    AbiError, ACC_STATE_CANCELED, ACC_STATE_COMPLETED, ACC_STATE_EXPIRED, ACC_STATE_FAILED,
};

/// 提交 AI job（设备层入口）。容量检查 + 参数校验 + 入队 + 驱动一次状态机。
pub fn submit(owner: u64, real_worker: bool, task_class: u32, deadline_ns: u64, duration_ns: u64) -> Result<(u64, u64), AbiError> {
    if task_class > crate::embodied::abi::TASK_CLASS_MAX {
        return Err(AbiError::UnknownTaskClass {
            found: task_class,
        });
    }
    if deadline_ns == 0 {
        return Err(AbiError::InvalidDeadline);
    }
    // 降级联动：HI 下只接受 HC/SC 作业，RECOVERING 下拒绝 BE。
    if !crate::embodied::manager::class_allowed(task_class) {
        return Err(AbiError::AdmissionDenied);
    }
    let (id, submitted_ns) = software::submit_new(owner, real_worker, task_class, deadline_ns, duration_ns)?;
    software::drive();
    Ok((id, submitted_ns))
}

/// 取消 job：QUEUED 直达 CANCELED；RUNNING 置请求位（完成时去重转 CANCELED）；
/// 终态拒绝（AlreadyTerminal）。
pub fn cancel(owner: u64, job_id: u64) -> Result<(), AbiError> {
    software::drive();
    let mut jobs = queue::JOBS.lock();
    let slot = jobs
        .iter_mut()
        .find(|slot| slot.as_ref().is_some_and(|job| job.id == job_id))
        .ok_or(AbiError::UnknownJob)?;
    let job = slot.as_mut().expect("checked some");
    if job.real_worker && job.owner != owner {
        return Err(AbiError::PermissionDenied);
    }
    job.cancel()
}

/// 查询 job 状态（先驱动一次状态机，保证"查到即最新"）。
/// 返回 (state, cancel_requested, submitted_ns, finished_ns)。
pub fn query(job_id: u64) -> Result<(u32, bool, u64, u64), AbiError> {
    software::drive();
    let jobs = queue::JOBS.lock();
    let job = jobs
        .iter()
        .flatten()
        .find(|job| job.id == job_id)
        .ok_or(AbiError::UnknownJob)?;
    Ok((
        job.state,
        job.cancel_requested,
        job.submitted_ns,
        job.finished_ns,
    ))
}

/// 终态计数（观测面）。
pub fn terminal_count() -> u64 {
    let jobs = queue::JOBS.lock();
    jobs.iter()
        .flatten()
        .filter(|job| {
            matches!(
                job.state,
                ACC_STATE_COMPLETED | ACC_STATE_CANCELED | ACC_STATE_EXPIRED | ACC_STATE_FAILED
            )
        })
        .count() as u64 + RETIRED.load(Ordering::Relaxed)
}


use core::sync::atomic::{AtomicU64, Ordering};
use crate::embodied::abi::{ACC_STATE_RUNNING, ACC_TERMINAL_MIN};

static RETIRED: AtomicU64 = AtomicU64::new(0);
pub(super) static WORKER_GRANTS: AtomicU64 = AtomicU64::new(0);
static WORKER_FINISHES: AtomicU64 = AtomicU64::new(0);

/// Native grants, owner finish acknowledgements and currently occupied slots.
pub fn usage() -> (u64, u64, usize) {
    let used = queue::JOBS.lock().iter().flatten().count();
    (WORKER_GRANTS.load(Ordering::Relaxed), WORKER_FINISHES.load(Ordering::Relaxed), used)
}

/// A real callback holds the running slot until it returns or its thread exits.
pub fn finish(owner: u64, id: u64, succeeded: bool) -> Result<(), AbiError> {
    let mut jobs = queue::JOBS.lock();
    let job = jobs.iter_mut().flatten().find(|j| j.id == id).ok_or(AbiError::UnknownJob)?;
    if job.owner != owner || !job.real_worker {
        return Err(AbiError::PermissionDenied);
    }
    if job.state != ACC_STATE_RUNNING {
        return Err(AbiError::NoActiveJob);
    }
    let now = software::now_ns();
    job.state = if job.cancel_requested {
        ACC_STATE_CANCELED
    } else if now > job.submitted_ns.saturating_add(job.deadline_ns) {
        ACC_STATE_EXPIRED
    } else if succeeded {
        ACC_STATE_COMPLETED
    } else {
        ACC_STATE_FAILED
    };
    job.finished_ns = now;
    WORKER_FINISHES.fetch_add(1, Ordering::Relaxed);
    drop(jobs);
    software::drive();
    Ok(())
}

/// Release a terminal handle; the cumulative terminal metric survives retirement.
pub fn reap(owner: u64, id: u64) -> Result<(), AbiError> {
    let mut jobs = queue::JOBS.lock();
    let slot = jobs.iter_mut().find(|s| s.is_some_and(|j| j.id == id)).ok_or(AbiError::UnknownJob)?;
    let job = slot.as_ref().expect("located job");
    if job.owner != owner { return Err(AbiError::PermissionDenied); }
    if job.state < ACC_TERMINAL_MIN { return Err(AbiError::NoActiveJob); }
    *slot = None;
    RETIRED.fetch_add(1, Ordering::Relaxed);
    Ok(())
}

/// Remove a submission whose handle could not be returned, or jobs of an exiting owner.
pub fn forget(owner: u64, id: Option<u64>) {
    let mut jobs = queue::JOBS.lock();
    let mut removed = 0;
    for slot in jobs.iter_mut() {
        if slot.is_some_and(|j| j.owner == owner && id.is_none_or(|n| n == j.id)) {
            *slot = None;
            removed += 1;
        }
    }
    if removed > 0 {
        RETIRED.fetch_add(removed, Ordering::Relaxed);
        drop(jobs);
        software::drive();
    }
}
