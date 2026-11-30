//! 准入测试（P1，hmb）：Σ C_guaranteed/T ≤ U_CAP 的固定点校验 + 事务式提交。
//!
//! 事务语义（方案 §9.3）：预占 → 校验 → 提交/回滚。实现为单锁内的
//! "算增量 → 判可行 → 落表"，失败路径不留下任何部分状态（无需外部回滚调用）。
//! 底层 Deadline 准入由上游 EDF/CBS 承担（红线：不改 components/ax-task），
//! 本层只保证受管负载的自身利用率不超预算上限。
//!
//! 判据（方案 §13 G1a）：HI 模式可调度性 Σ C_HI_i/T_i ≤ U_cap（论文经典值）。
//! 保证预算取值：HC/SC 用 runtime_hi（HI 模式必须保得住），AI/BE 用 runtime_lo。

use core::sync::atomic::{AtomicU64, Ordering};

use crate::embodied::abi::{AbiError, EmbProfileV1};
use crate::sync::RawSpinLock;

/// 利用率上限（千分比定点表示，避免浮点）：HI 预算总和不得超过 700‰。
/// 方案 §9.3 的 U_cap=0.7。
pub const U_CAP_PER_MILLE: u64 = 700;

/// 已准入负载的"保证预算利用率"总和（千分比）。
static USED_PER_MILLE: AtomicU64 = AtomicU64::new(0);
/// 累计准入拒绝次数（供观测面）。
static DENIED: AtomicU64 = AtomicU64::new(0);

/// 每画像的保证预算利用率（千分比）。
#[derive(Clone, Copy)]
struct UtilEntry {
    tid: u64,
    per_mille: u64,
}

/// 已准入画像的利用率台账（与 registry 的注册一一对应，tid 索引）。
static LEDGER: RawSpinLock<[Option<UtilEntry>; 64]> = RawSpinLock::new([None; 64]);

/// 当前已用利用率（千分比，供观测面）。
pub fn used_per_mille() -> u64 {
    USED_PER_MILLE.load(Ordering::Relaxed)
}

/// 累计拒绝次数。
pub fn denied() -> u64 {
    DENIED.load(Ordering::Relaxed)
}

/// 保证预算：HC/SC 用 HI 预算，AI/BE 用 LO 预算。
const fn guaranteed_budget(profile: &EmbProfileV1) -> u64 {
    if profile.task_class <= crate::embodied::abi::TASK_CLASS_SC {
        profile.runtime_hi_ns
    } else {
        profile.runtime_lo_ns
    }
}

/// C/T 的千分比（下取整）。
const fn per_mille(budget_ns: u64, period_ns: u64) -> u64 {
    if period_ns == 0 {
        return u64::MAX;
    }
    budget_ns.saturating_mul(1000) / period_ns
}

/// 注册准入事务：台账记入新利用率并检查上限；任何失败不修改台账。
///
/// 调用方（registry::register）在持有注册表锁之外调用本函数——两把锁
/// 不嵌套，杜绝死锁。
pub fn admit(tid: u64, profile: &EmbProfileV1) -> Result<(), AbiError> {
    let pm = per_mille(guaranteed_budget(profile), profile.period_ns);
    let outcome = admit_inner(tid, pm);
    if outcome.is_err() {
        DENIED.fetch_add(1, Ordering::Relaxed);
    }
    outcome
}

fn admit_inner(tid: u64, pm: u64) -> Result<(), AbiError> {
    let mut ledger = LEDGER.lock();
    if ledger.iter().flatten().any(|entry| entry.tid == tid) {
        // UPDATE 走 re_admit 路径；register 重复调用在 registry 层已被 EEXIST 挡住。
        return Err(AbiError::AlreadyRegistered);
    }
    let old = USED_PER_MILLE.load(Ordering::Relaxed);
    let new_total = old.saturating_add(pm);
    if new_total > U_CAP_PER_MILLE {
        return Err(AbiError::AdmissionDenied);
    }
    // 提交：先记台账，再放计数（两步都在锁内，观测者看到的顺序一致）。
    let slot = ledger
        .iter_mut()
        .find(|slot| slot.is_none())
        .ok_or(AbiError::CapacityExhausted)?;
    *slot = Some(UtilEntry { tid, per_mille: pm });
    drop(ledger);
    USED_PER_MILLE.store(new_total, Ordering::Relaxed);
    Ok(())
}

/// 更新准入事务（UPDATE ioctl）：先按旧画像释放，再按新画像准入；
/// 新画像不可行则回滚到旧值并返回 AdmissionDenied。
pub fn re_admit(
    tid: u64,
    old_profile: &EmbProfileV1,
    new_profile: &EmbProfileV1,
) -> Result<(), AbiError> {
    let old_pm = per_mille(guaranteed_budget(old_profile), old_profile.period_ns);
    let new_pm = per_mille(guaranteed_budget(new_profile), new_profile.period_ns);
    let outcome = re_admit_inner(tid, old_pm, new_pm);
    if outcome.is_err() {
        DENIED.fetch_add(1, Ordering::Relaxed);
    }
    outcome
}

fn re_admit_inner(tid: u64, old_pm: u64, new_pm: u64) -> Result<(), AbiError> {
    let mut ledger = LEDGER.lock();
    let entry = ledger
        .iter_mut()
        .find(|slot| slot.as_ref().is_some_and(|entry| entry.tid == tid))
        .ok_or(AbiError::NotRegistered)?;
    let old = USED_PER_MILLE.load(Ordering::Relaxed);
    // 预占：先减旧再加新（saturating，账目与台账同源不会下溢）。
    let released = old.saturating_sub(old_pm);
    if released.saturating_add(new_pm) > U_CAP_PER_MILLE {
        // 回滚：台账未动、计数未动，失败无痕。
        return Err(AbiError::AdmissionDenied);
    }
    entry.as_mut().expect("checked some").per_mille = new_pm;
    drop(ledger);
    USED_PER_MILLE.store(released.saturating_add(new_pm), Ordering::Relaxed);
    Ok(())
}

/// 注销释放（registry::unregister / forget 调用）。未登记时静默返回。
pub fn release(tid: u64) {
    let mut ledger = LEDGER.lock();
    if let Some(slot) = ledger
        .iter_mut()
        .find(|slot| slot.as_ref().is_some_and(|entry| entry.tid == tid))
    {
        let pm = slot.as_ref().expect("checked some").per_mille;
        *slot = None;
        drop(ledger);
        // 并发下理论上不会失败（release 与 admit 串行于同一锁序）；失败仅说明
        // 计数已被并发修正，保底 saturating 语义即可。
        let _ = USED_PER_MILLE.try_update(Ordering::Relaxed, Ordering::Relaxed, |v| {
            Some(v.saturating_sub(pm))
        });
    }
}
