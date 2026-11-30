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
pub fn submit(task_class: u32, deadline_ns: u64, duration_ns: u64) -> Result<(u64, u64), AbiError> {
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
    let jobs = queue::JOBS.lock();
    if jobs.iter().all(|slot| slot.is_some()) {
        return Err(AbiError::CapacityExhausted);
    }
    drop(jobs);
    let (id, submitted_ns) = software::submit_new(task_class, deadline_ns, duration_ns);
    software::drive();
    Ok((id, submitted_ns))
}

/// 取消 job：QUEUED 直达 CANCELED；RUNNING 置请求位（完成时去重转 CANCELED）；
/// 终态拒绝（AlreadyTerminal）。
pub fn cancel(job_id: u64) -> Result<(), AbiError> {
    software::drive();
    let mut jobs = queue::JOBS.lock();
    let slot = jobs
        .iter_mut()
        .find(|slot| slot.as_ref().is_some_and(|job| job.id == job_id))
        .ok_or(AbiError::UnknownJob)?;
    slot.as_mut().expect("checked some").cancel()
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
        .count() as u64
}

