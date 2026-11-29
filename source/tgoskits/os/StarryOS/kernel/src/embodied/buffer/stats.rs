//! 配额占用统计（lcr）：每类已用字节 + 事务式增减 + 生命周期观测计数。
//!
//! checked_add / commit 的两段式调用约定：先 checked 预检（不改状态），
//! 后 commit 提交。这样调用方可以在预检与提交之间做其他校验，
//! 失败路径绝不污染台账。

use core::sync::atomic::{AtomicU64, Ordering};

use crate::embodied::abi::{AbiError, BUF_CLASS_MAX};
use crate::sync::RawSpinLock;

/// 每类已用字节。
static USED: RawSpinLock<[u64; (BUF_CLASS_MAX + 1) as usize]> =
    RawSpinLock::new([0_u64; (BUF_CLASS_MAX + 1) as usize]);

/// 配额拒绝次数（观测面）。
static QUOTA_REJECTS: AtomicU64 = AtomicU64::new(0);

/// 处于 CLOSING 的对象数（已摘台账、但仍有映射/租约持有页与配额）。
static CLOSING_OBJECTS: AtomicU64 = AtomicU64::new(0);

/// 处于 CLOSING 的字节数（与 [`CLOSING_OBJECTS`] 同步增减）。
static CLOSING_BYTES: AtomicU64 = AtomicU64::new(0);

/// 累计成功导入的 memfd 数量（观测面；只增不减）。
static IMPORTED_OBJECTS: AtomicU64 = AtomicU64::new(0);

/// 当前有效的作业租约数量（观测面；登记 +1、释放 -1）。
static JOB_LEASES: AtomicU64 = AtomicU64::new(0);

/// 某类当前已用字节。
pub fn used(class: u32) -> u64 {
    let table = USED.lock();
    table[(class as usize) % table.len()]
}

/// 配额拒绝次数。
pub fn quota_rejects() -> u64 {
    QUOTA_REJECTS.load(Ordering::Relaxed)
}

/// 记录一次降级联动拒绝（与配额不足共用同一个观测计数器）。
pub fn note_quota_reject() {
    QUOTA_REJECTS.fetch_add(1, Ordering::Relaxed);
}

/// 进入 CLOSING：对象已摘台账，但页与配额要等最后一个映射/租约释放才归还。
pub fn note_closing(size: u64) {
    CLOSING_OBJECTS.fetch_add(1, Ordering::Relaxed);
    CLOSING_BYTES.fetch_add(size, Ordering::Relaxed);
}

/// 离开 CLOSING（最终销毁）：saturating 防下界，避免异常路径把计数减成负数。
pub fn note_closing_release(size: u64) {
    let _ = CLOSING_OBJECTS.try_update(Ordering::Relaxed, Ordering::Relaxed, |value| {
        Some(value.saturating_sub(1))
    });
    let _ = CLOSING_BYTES.try_update(Ordering::Relaxed, Ordering::Relaxed, |value| {
        Some(value.saturating_sub(size))
    });
}

/// CLOSING 对象数（观测面）。
pub fn closing_objects() -> u64 {
    CLOSING_OBJECTS.load(Ordering::Relaxed)
}

/// CLOSING 字节数（观测面）。
pub fn closing_bytes() -> u64 {
    CLOSING_BYTES.load(Ordering::Relaxed)
}

/// 记录一次成功的受管导入（累计值）。
pub fn note_import() {
    IMPORTED_OBJECTS.fetch_add(1, Ordering::Relaxed);
}

/// 累计导入次数（观测面）。
pub fn imported_objects() -> u64 {
    IMPORTED_OBJECTS.load(Ordering::Relaxed)
}

/// 登记一条作业租约。
pub fn note_lease_acquire() {
    JOB_LEASES.fetch_add(1, Ordering::Relaxed);
}

/// 释放一条作业租约（saturating 防下界）。
pub fn note_lease_release() {
    let _ = JOB_LEASES.try_update(Ordering::Relaxed, Ordering::Relaxed, |value| {
        Some(value.saturating_sub(1))
    });
}

/// 当前作业租约数（观测面）。
pub fn job_leases() -> u64 {
    JOB_LEASES.load(Ordering::Relaxed)
}

/// 配额预检：类别内 checked_add 不超上限且全局不超上限。
/// 不修改任何状态；通过后调用 [`commit_add`] 提交。
pub fn checked_add(class: u32, size: u64) -> Result<(), AbiError> {
    let idx = (class as usize) % USED.lock().len();
    let used_table = USED.lock();
    let class_used = used_table[idx];
    let new_class = class_used
        .checked_add(size)
        .ok_or(AbiError::InvalidBufferSize)?;
    if new_class > crate::embodied::buffer::policy::limit_of(class) {
        QUOTA_REJECTS.fetch_add(1, Ordering::Relaxed);
        return Err(AbiError::AdmissionDenied);
    }
    let global = used_table.iter().sum::<u64>();
    let new_global = global
        .checked_add(size)
        .ok_or(AbiError::InvalidBufferSize)?;
    if new_global > crate::embodied::buffer::policy::GLOBAL_LIMIT {
        QUOTA_REJECTS.fetch_add(1, Ordering::Relaxed);
        return Err(AbiError::AdmissionDenied);
    }
    Ok(())
}

/// 提交一次配额记账（与 [`checked_add`] 成对）。
pub fn commit_add(class: u32, size: u64) {
    let idx = (class as usize) % USED.lock().len();
    let mut used_table = USED.lock();
    used_table[idx] = used_table[idx].saturating_add(size);
    let value = used_table[idx];
    let mut peak_table = PEAK.lock();
    let peak_idx = (class as usize) % peak_table.len();
    if value > peak_table[peak_idx] {
        peak_table[peak_idx] = value;
    }
    drop(peak_table);
    drop(used_table);
}

/// 退还配额（destroy 路径；saturating 下界保护）。
pub fn commit_sub(class: u32, size: u64) {
    let idx = (class as usize) % USED.lock().len();
    let mut used_table = USED.lock();
    used_table[idx] = used_table[idx].saturating_sub(size);
}

// ---------------------------------------------------------------------------
// owner 维度配额（项 8）：单个受管线程的累计占用，与类别配额正交。
// ---------------------------------------------------------------------------

/// owner 用量表槽位数量。
pub const OWNER_SLOTS: usize = 32;

/// `(owner, bytes)` 表；`owner == 0` 表示空槽位。
static OWNER_USED: RawSpinLock<[(u64, u64); OWNER_SLOTS]> =
    RawSpinLock::new([(0_u64, 0_u64); OWNER_SLOTS]);

/// 每类历史峰值字节数（项 13）。
static PEAK: RawSpinLock<[u64; (BUF_CLASS_MAX + 1) as usize]> =
    RawSpinLock::new([0_u64; (BUF_CLASS_MAX + 1) as usize]);

/// 因 owner 配额被拒的次数（项 13）。
static REJECT_OWNER: AtomicU64 = AtomicU64::new(0);

/// 因对象表/页分配等资源限制被拒的次数（项 13）。
static REJECT_CAPACITY: AtomicU64 = AtomicU64::new(0);

/// 已提交后又回滚的次数（项 13；当前实现的预检不落账，此处为扩展位）。
static ROLLBACKS: AtomicU64 = AtomicU64::new(0);

/// 某 owner 当前占用的字节数。
///
/// 目前只作为观测/排查用的只读入口（文本观测面按类别计量，不按 owner
/// 逐行导出，否则 owner 号会把输出撑成不定长）；保留它是为了让后续
/// 的 owner 级观测和用例断言有统一入口。
#[allow(dead_code)]
pub fn owner_used(owner: u64) -> u64 {
    let table = OWNER_USED.lock();
    table
        .iter()
        .find(|(slot_owner, _)| *slot_owner == owner)
        .map_or(0, |(_, used)| *used)
}

/// 某 owner 的配额预检：不修改状态；通过后调用 [`owner_commit_add`]。
pub fn owner_checked_add(owner: u64, size: u64) -> Result<(), AbiError> {
    let limit = crate::embodied::buffer::policy::owner_limit();
    let table = OWNER_USED.lock();
    let mut free_slot = None;
    let mut current = 0_u64;
    for (index, (slot_owner, slot_used)) in table.iter().enumerate() {
        if *slot_owner == owner {
            current = *slot_used;
            free_slot = Some(index);
            break;
        }
        if *slot_owner == 0 && free_slot.is_none() {
            free_slot = Some(index);
        }
    }
    drop(table);
    if free_slot.is_none() {
        REJECT_CAPACITY.fetch_add(1, Ordering::Relaxed);
        return Err(AbiError::CapacityExhausted);
    }
    let new_used = current
        .checked_add(size)
        .ok_or(AbiError::InvalidBufferSize)?;
    if new_used > limit {
        REJECT_OWNER.fetch_add(1, Ordering::Relaxed);
        return Err(AbiError::AdmissionDenied);
    }
    Ok(())
}

/// 提交一次 owner 记账（与 [`owner_checked_add`] 成对）。
pub fn owner_commit_add(owner: u64, size: u64) {
    let mut table = OWNER_USED.lock();
    if let Some((_, used)) = table.iter_mut().find(|(slot_owner, _)| *slot_owner == owner) {
        *used = used.saturating_add(size);
        return;
    }
    if let Some(slot) = table.iter_mut().find(|(slot_owner, _)| *slot_owner == 0) {
        slot.0 = owner;
        slot.1 = size;
    }
}

/// 退还某 owner 的记账（最终销毁路径；占用归零时释放槽位）。
pub fn owner_commit_sub(owner: u64, size: u64) {
    let mut table = OWNER_USED.lock();
    if let Some(slot) = table.iter_mut().find(|(slot_owner, _)| *slot_owner == owner) {
        slot.1 = slot.1.saturating_sub(size);
        if slot.1 == 0 {
            slot.0 = 0;
        }
    }
}

/// 某类历史峰值字节数。
pub fn peak(class: u32) -> u64 {
    let table = PEAK.lock();
    table[(class as usize) % table.len()]
}

/// 因 owner 配额被拒的次数。
pub fn reject_owner() -> u64 {
    REJECT_OWNER.load(Ordering::Relaxed)
}

/// 因资源限制被拒的次数。
pub fn reject_capacity() -> u64 {
    REJECT_CAPACITY.load(Ordering::Relaxed)
}

/// 记录一次资源类拒绝。
pub fn note_reject_capacity() {
    REJECT_CAPACITY.fetch_add(1, Ordering::Relaxed);
}

/// 回滚次数（观测面）。
pub fn rollbacks() -> u64 {
    ROLLBACKS.load(Ordering::Relaxed)
}

/// 记录一次回滚（预检已过、提交前失败）。
pub fn note_rollback() {
    ROLLBACKS.fetch_add(1, Ordering::Relaxed);
}
