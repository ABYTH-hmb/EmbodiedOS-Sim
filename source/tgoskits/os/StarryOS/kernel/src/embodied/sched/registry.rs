//! 注册表（P1，hmb）：按调度器线程 id 保存**已准入**的负载画像。
//!
//! 语义边界（方案 §9.1 / §9.2）：
//! - 只允许"当前线程"注册自己，不接受任意 tid（防止提权把别的线程变成 HC）；
//! - HC 类别需要管理员权限（euid == 0）；
//! - 重复注册返回 AlreadyRegistered，重复注销返回 NotRegistered（幂等语义明确：
//!   调用方重试不会产生第二条注册）。
//!
//! 锁粒度：单把自旋锁保护定长表，临界区内**不分配内存、不做模型计算**，
//! 只有查表/写槽位；准入判定（Deadline 可行性）在 P1 后段接入，届时在锁外算好
//! 再进来提交，避免长临界区。

use core::sync::atomic::{AtomicU64, Ordering};

use crate::embodied::abi::{AbiError, EmbProfileV1};
use crate::sync::RawSpinLock;

/// 注册表容量。定长不扩容：容量耗尽优于在锁内分配。
pub const MAX_REGISTRATIONS: usize = 64;

#[derive(Clone, Copy)]
struct Entry {
    tid: u64,
    profile: EmbProfileV1,
}

const EMPTY: Option<Entry> = None;

/// 已注册线程表（槽位为空 = 未注册）。
static TABLE: RawSpinLock<[Option<Entry>; MAX_REGISTRATIONS]> =
    RawSpinLock::new([EMPTY; MAX_REGISTRATIONS]);

/// 当前在线注册数（供 /dev/embodied 文本面观测）。
static ONLINE: AtomicU64 = AtomicU64::new(0);
/// 累计被拒绝的注册次数（权限/重复/容量/参数）。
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
pub fn register(tid: u64, profile: &EmbProfileV1, privileged: bool) -> Result<(), AbiError> {
    let outcome = register_inner(tid, profile, privileged);
    if outcome.is_err() {
        REJECTED.fetch_add(1, Ordering::Relaxed);
    }
    outcome
}

fn register_inner(tid: u64, profile: &EmbProfileV1, privileged: bool) -> Result<(), AbiError> {
    // 防御性复校验：设备层已校验过，这里保证任何内部调用方也绕不过去。
    profile.validate()?;
    if profile.is_hard_critical() && !privileged {
        return Err(AbiError::PermissionDenied);
    }

    let mut table = TABLE.lock();
    if table.iter().flatten().any(|entry| entry.tid == tid) {
        return Err(AbiError::AlreadyRegistered);
    }
    let slot = table
        .iter_mut()
        .find(|slot| slot.is_none())
        .ok_or(AbiError::CapacityExhausted)?;
    *slot = Some(Entry {
        tid,
        profile: *profile,
    });
    drop(table);
    ONLINE.fetch_add(1, Ordering::Relaxed);
    Ok(())
}

/// 注销当前线程。未注册返回 NotRegistered（调用方可据此区分"重复注销"）。
pub fn unregister(tid: u64) -> Result<(), AbiError> {
    let mut table = TABLE.lock();
    let entry = table
        .iter_mut()
        .find(|slot| slot.as_ref().is_some_and(|entry| entry.tid == tid))
        .ok_or(AbiError::NotRegistered)?;
    *entry = None;
    drop(table);
    ONLINE.fetch_sub(1, Ordering::Relaxed);
    Ok(())
}

/// 查询某线程的画像（P1 后段调度决策与退出清理使用）。
#[allow(dead_code)]
pub fn profile_of(tid: u64) -> Option<EmbProfileV1> {
    TABLE
        .lock()
        .iter()
        .flatten()
        .find(|entry| entry.tid == tid)
        .map(|entry| entry.profile)
}

/// 清空某线程的注册（进程退出路径调用；未注册时静默返回）。
///
/// 与 `unregister` 的区别：退出清理不产生错误、不计入拒绝统计。
#[allow(dead_code)]
pub fn forget(tid: u64) {
    let mut table = TABLE.lock();
    if let Some(slot) = table
        .iter_mut()
        .find(|slot| slot.as_ref().is_some_and(|entry| entry.tid == tid))
    {
        *slot = None;
        drop(table);
        ONLINE.fetch_sub(1, Ordering::Relaxed);
    }
}
