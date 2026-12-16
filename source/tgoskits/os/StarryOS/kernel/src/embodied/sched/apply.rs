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
    current
        .set_policy(policy(profile)?)
        .map_err(|_| AbiError::SchedulerRejected)?;
    Ok(original)
}

/// Observe the actual server budget and thread CPU charge, without changing policy.
pub fn current_job_budget() -> Result<crate::embodied::abi::EmbJobBudget, AbiError> {
    let thread = current_thread_handle().map_err(|_| AbiError::SchedulerRejected)?;
    Ok(crate::embodied::abi::EmbJobBudget {
        charged_cpu_ns: thread.runtime().map_err(|_| AbiError::SchedulerRejected)?.charged_runtime_ns(),
        cbs_exhaustions: thread.deadline_overruns().map_err(|_| AbiError::SchedulerRejected)?,
    })
}

/// Restore the policy captured before the first REGISTER transaction.
pub fn restore_current(policy: SchedulePolicy) -> Result<(), AbiError> {
    current_thread_handle()
        .and_then(|current| current.set_policy(policy))
        .map_err(|_| AbiError::SchedulerRejected)
}
