//! 注册表（P1，hmb）：按调度器线程 id 保存**已准入**的负载画像。
//!
//! 语义边界（方案 §9.1 / §9.2）：
//! - 只允许"当前线程"注册自己，不接受任意 tid（防止提权把别的线程变成 HC）；
//! - HC 类别需要管理员权限（euid == 0）；
//! - 重复注册返回 AlreadyRegistered，重复注销返回 NotRegistered（幂等语义明确：
//!   调用方重试不会产生第二条注册）。
//! - REGISTER/UPDATE 都走 [`super::admission`] 的利用率准入事务：
//!   预占 → 校验 → 提交/回滚，失败不留任何部分状态。
//!
//! 锁粒度：单把自旋锁保护定长表，临界区内**不分配内存、不做模型计算**；
//! 准入判定在注册表锁外完成（两把锁不嵌套，杜绝死锁）。

use core::sync::atomic::{AtomicU64, Ordering};

use ax_runtime::task::sched::SchedulePolicy;

use crate::embodied::abi::{AbiError, EmbProfileV1};
use crate::sync::RawSpinLock;

/// 注册表容量。定长不扩容：容量耗尽优于在锁内分配。
pub const MAX_REGISTRATIONS: usize = 64;

#[derive(Clone, Copy)]
struct Entry {
    tid: u64,
    profile: EmbProfileV1,
    original_policy: SchedulePolicy,
    original_reset_on_fork: bool,
}

const EMPTY: Option<Entry> = None;

/// 已注册线程表（槽位为空 = 未注册）。
static TABLE: RawSpinLock<[Option<Entry>; MAX_REGISTRATIONS]> =
    RawSpinLock::new([EMPTY; MAX_REGISTRATIONS]);

/// 当前在线注册数（供 /dev/embodied 文本面观测）。
static ONLINE: AtomicU64 = AtomicU64::new(0);
/// 累计被拒绝的注册/更新次数（权限/重复/容量/参数/准入）。
static REJECTED: AtomicU64 = AtomicU64::new(0);

/// 当前在线注册数。
pub fn online() -> u64 {
    ONLINE.load(Ordering::Relaxed)
}

/// 累计拒绝次数。
pub fn rejected() -> u64 {
    REJECTED.load(Ordering::Relaxed)
}

/// 注册当前线程。`tid` 必须是调用者自己的调度器线程 id。
pub fn register(
    tid: u64,
    profile: &EmbProfileV1,
    privileged: bool,
    original_reset_on_fork: bool,
) -> Result<(), AbiError> {
    let outcome = register_inner(tid, profile, privileged, original_reset_on_fork);
    if outcome.is_err() {
        REJECTED.fetch_add(1, Ordering::Relaxed);
    }
    outcome
}

fn register_inner(
    tid: u64,
    profile: &EmbProfileV1,
    privileged: bool,
    original_reset_on_fork: bool,
) -> Result<(), AbiError> {
    // 防御性复校验：设备层已校验过，这里保证任何内部调用方也绕不过去。
    profile.validate()?;
    if profile.is_hard_critical() && !privileged {
        return Err(AbiError::PermissionDenied);
    }
    {
        let table = TABLE.lock();
        if table.iter().flatten().any(|entry| entry.tid == tid) {
            return Err(AbiError::AlreadyRegistered);
        }
    }
    // 准入事务（注册表锁外；拒绝时无痕）。
    super::admission::admit(tid, profile)?;
    let original_policy = match super::apply::apply_current(profile) {
        Ok(policy) => policy,
        Err(error) => {
            super::admission::release(tid);
            return Err(error);
        }
    };
    let inserted = insert(tid, profile, original_policy, original_reset_on_fork);
    if inserted.is_err() {
        let _ = super::apply::restore_current(original_policy);
        // 容量耗尽等注册表侧失败：回滚准入台账。
        super::admission::release(tid);
    }
    inserted
}

fn insert(
    tid: u64,
    profile: &EmbProfileV1,
    original_policy: SchedulePolicy,
    original_reset_on_fork: bool,
) -> Result<(), AbiError> {
    let mut table = TABLE.lock();
    let slot = table
        .iter_mut()
        .find(|slot| slot.is_none())
        .ok_or(AbiError::CapacityExhausted)?;
    *slot = Some(Entry {
        tid,
        profile: *profile,
        original_policy,
        original_reset_on_fork,
    });
    drop(table);
    ONLINE.fetch_add(1, Ordering::Relaxed);
    Ok(())
}

/// 周期边界重准入（UPDATE ioctl）：新画像校验 → 权限 → 准入事务（失败回滚到旧画像）。
pub fn update_profile(
    tid: u64,
    new_profile: &EmbProfileV1,
    privileged: bool,
) -> Result<(), AbiError> {
    let outcome = update_inner(tid, new_profile, privileged);
    if outcome.is_err() {
        REJECTED.fetch_add(1, Ordering::Relaxed);
    }
    outcome
}

fn update_inner(tid: u64, new_profile: &EmbProfileV1, privileged: bool) -> Result<(), AbiError> {
    new_profile.validate()?;
    if new_profile.is_hard_critical() && !privileged {
        return Err(AbiError::PermissionDenied);
    }
    let old_profile = {
        let table = TABLE.lock();
        table
            .iter()
            .flatten()
            .find(|entry| entry.tid == tid)
            .map(|entry| entry.profile)
            .ok_or(AbiError::NotRegistered)?
    };
    // 准入事务：旧预算释放 + 新预算预占一步完成，失败回滚台账（画像不动）。
    super::admission::re_admit(tid, &old_profile, new_profile)?;
    if let Err(error) = super::apply::apply_current(new_profile) {
        let rolled_back = super::admission::re_admit(tid, new_profile, &old_profile);
        debug_assert!(
            rolled_back.is_ok(),
            "old admitted profile must remain restorable"
        );
        return Err(error);
    }
    let mut table = TABLE.lock();
    let entry = table
        .iter_mut()
        .flatten()
        .find(|entry| entry.tid == tid)
        .expect("checked just above");
    entry.profile = *new_profile;
    Ok(())
}

/// 注销当前线程。未注册返回 NotRegistered（调用方可据此区分"重复注销"）。
pub fn unregister(tid: u64) -> Result<bool, AbiError> {
    let (original_policy, original_reset_on_fork) = {
        let table = TABLE.lock();
        table
            .iter()
            .flatten()
            .find(|entry| entry.tid == tid)
            .map(|entry| (entry.original_policy, entry.original_reset_on_fork))
            .ok_or(AbiError::NotRegistered)?
    };
    super::apply::restore_current(original_policy)?;
    let mut table = TABLE.lock();
    let entry = table
        .iter_mut()
        .find(|slot| slot.as_ref().is_some_and(|entry| entry.tid == tid))
        .ok_or(AbiError::NotRegistered)?;
    super::accounting::release(tid);
    *entry = None;
    drop(table);
    super::admission::release(tid);
    ONLINE.fetch_sub(1, Ordering::Relaxed);
    Ok(original_reset_on_fork)
}

/// 查询某线程的画像（计账/调度决策与测试使用）。
pub fn profile_of(tid: u64) -> Option<EmbProfileV1> {
    TABLE
        .lock()
        .iter()
        .flatten()
        .find(|entry| entry.tid == tid)
        .map(|entry| entry.profile)
}

/// Whether ordinary scheduler syscalls must be rejected for this managed thread.
pub fn is_managed(tid: u64) -> bool {
    TABLE.lock().iter().flatten().any(|entry| entry.tid == tid)
}

/// 清空某线程的注册（进程退出路径调用；未注册时静默返回）。
///
/// 与 `unregister` 的区别：退出清理不产生错误、不计入拒绝统计。
pub fn forget(tid: u64) {
    let mut table = TABLE.lock();
    if let Some(slot) = table
        .iter_mut()
        .find(|slot| slot.as_ref().is_some_and(|entry| entry.tid == tid))
    {
        super::accounting::release(tid);
        *slot = None;
        drop(table);
        super::admission::release(tid);
        ONLINE.fetch_sub(1, Ordering::Relaxed);
    }
}
