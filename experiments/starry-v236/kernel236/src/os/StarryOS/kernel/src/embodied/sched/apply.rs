//! Thin adapter from an admitted embodied profile to upstream EDF/CBS.

use ax_runtime::task::{
    sched::{DeadlineFlags, DeadlinePolicy, SchedulePolicy},
    thread::current::current_thread_handle,
};

use crate::embodied::abi::{AbiError, EmbProfileV1};

fn policy(profile: &EmbProfileV1) -> Result<SchedulePolicy, AbiError> {
    let deadline = DeadlinePolicy::new(
        profile.runtime_hi_ns,
        profile.deadline_ns,
        profile.period_ns,
        // Embodied registration is per thread.  Children must start from the
        // ordinary policy and explicitly register their own profile instead
        // of inheriting and double-charging the parent's reservation.
        DeadlineFlags::RESET_ON_FORK,
    )
    .map_err(|_| AbiError::SchedulerRejected)?;
    Ok(SchedulePolicy::deadline(deadline))
}

/// Apply the admitted HI reservation to the calling thread and return its old policy.
pub fn apply_current(profile: &EmbProfileV1) -> Result<SchedulePolicy, AbiError> {
    let current = current_thread_handle().map_err(|_| AbiError::SchedulerRejected)?;
    let original = current.base_policy();
    let reservation = policy(profile)?;
    stage_sensor(profile)?;
    current
        .set_policy(reservation)
        .map_err(|_| AbiError::SchedulerRejected)?;
    Ok(original)
}

/// Observe the actual server budget and thread CPU charge, without changing policy.
pub fn current_job_budget() -> Result<crate::embodied::abi::EmbJobBudget, AbiError> {
    let thread = current_thread_handle().map_err(|_| AbiError::SchedulerRejected)?;
    Ok(crate::embodied::abi::EmbJobBudget {
        charged_cpu_ns: thread
            .runtime()
            .map_err(|_| AbiError::SchedulerRejected)?
            .charged_runtime_ns(),
        cbs_exhaustions: thread
            .deadline_overruns()
            .map_err(|_| AbiError::SchedulerRejected)?,
    })
}

/// Restore the policy captured before the first REGISTER transaction.
pub fn restore_current(policy: SchedulePolicy) -> Result<(), AbiError> {
    current_thread_handle()
        .and_then(|current| current.set_policy(policy))
        .map_err(|_| AbiError::SchedulerRejected)
}

/// Choose an initial CPU only while this thread still has its ordinary policy.
/// Reopen the exact original mask before installing a Deadline reservation.
/// A later wakeup is still entirely under the upstream scheduler's control.
fn stage_sensor(profile: &EmbProfileV1) -> Result<(), AbiError> {
    use core::sync::atomic::Ordering::Relaxed;

    use ax_runtime::{
        hal::{cpu_num, percpu::this_cpu_id},
        task::sched::{CpuId, CpuSet},
    };

    use super::registry::SENSOR;
    if cpu_num() != 2 || profile.task_class != crate::embodied::abi::TASK_CLASS_SC {
        return Ok(());
    }
    let thread = current_thread_handle().map_err(|_| AbiError::SchedulerRejected)?;
    if !matches!(thread.base_policy(), SchedulePolicy::Fair { .. }) {
        return Ok(());
    }
    let original = thread.affinity().map_err(|_| AbiError::SchedulerRejected)?;
    if original != CpuSet::all(2) {
        return Ok(());
    }
    SENSOR.eligible.fetch_add(1, Relaxed);
    if this_cpu_id() == 0 {
        SENSOR.already.fetch_add(1, Relaxed);
        return Ok(());
    }
    let mut target = CpuSet::empty(2);
    target.insert(CpuId::new(0));
    // No MM, device, or registry lock is held across a scheduler safe point.
    if thread.set_affinity_and_wait(target.clone()).is_err() {
        SENSOR.skipped.fetch_add(1, Relaxed);
        return Ok(());
    }
    let landed = this_cpu_id();
    // A concurrent external setter owns its newer mask. Do not expand it.
    if let Ok(mask) = thread.affinity()
        && mask != target
    {
        SENSOR.skipped.fetch_add(1, Relaxed);
        return Ok(());
    }
    if thread.set_affinity_and_wait(original.clone()).is_err()
        || !matches!(thread.affinity(), Ok(mask) if mask == original)
    {
        SENSOR.failures.fetch_add(1, Relaxed);
        return Err(AbiError::SchedulerRejected);
    }
    SENSOR.restored.fetch_add(1, Relaxed);
    if landed == 0 {
        SENSOR.relocated.fetch_add(1, Relaxed);
    }
    Ok(())
}

use core::sync::atomic::AtomicU64;
pub(crate) static AI_ELIGIBLE: AtomicU64 = AtomicU64::new(0);
pub(crate) static AI_LOCAL: AtomicU64 = AtomicU64::new(0);
pub(crate) static AI_MOVED: AtomicU64 = AtomicU64::new(0);
pub(crate) static AI_RESTORED: AtomicU64 = AtomicU64::new(0);
pub(crate) static AI_FAILED: AtomicU64 = AtomicU64::new(0);

/// Give a real compute worker an initial placement opposite the sensor CPU.
/// The job is already timed. Do not pin the callback or change admission.
pub(crate) fn stage_compute() -> Result<(), AbiError> {
    use core::sync::atomic::Ordering::Relaxed;
    use ax_runtime::{
        hal::{cpu_num, percpu::this_cpu_id},
        task::sched::{CpuId, CpuSet},
    };
    if cpu_num() != 2 { return Ok(()); }
    let thread = current_thread_handle().map_err(|_| AbiError::SchedulerRejected)?;
    if !matches!(thread.base_policy(), SchedulePolicy::Fair { .. }) {
        return Ok(());
    }
    let original = thread.affinity().map_err(|_| AbiError::SchedulerRejected)?;
    if original != CpuSet::all(2) { return Ok(()); }
    AI_ELIGIBLE.fetch_add(1, Relaxed);
    if this_cpu_id() == 1 {
        AI_LOCAL.fetch_add(1, Relaxed);
        return Ok(());
    }
    let mut target = CpuSet::empty(2);
    target.insert(CpuId::new(1));
    if thread.set_affinity_and_wait(target.clone()).is_err() {
        AI_FAILED.fetch_add(1, Relaxed);
        return Err(AbiError::SchedulerRejected);
    }
    let landed = this_cpu_id();
    if let Ok(mask) = thread.affinity()
        && mask != target {
        // Do not overwrite a concurrent affinity change.
        AI_FAILED.fetch_add(1, Relaxed);
        return Err(AbiError::SchedulerRejected);
    }
    if thread.set_affinity_and_wait(original.clone()).is_err()
        || !matches!(thread.affinity(), Ok(mask) if mask == original) {
        AI_FAILED.fetch_add(1, Relaxed);
        return Err(AbiError::SchedulerRejected);
    }
    AI_RESTORED.fetch_add(1, Relaxed);
    if landed == 1 { AI_MOVED.fetch_add(1, Relaxed); }
    Ok(())
}
