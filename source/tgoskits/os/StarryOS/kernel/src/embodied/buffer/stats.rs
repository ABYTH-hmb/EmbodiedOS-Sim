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
    drop(used_table);
}

/// 退还配额（destroy 路径；saturating 下界保护）。
pub fn commit_sub(class: u32, size: u64) {
    let idx = (class as usize) % USED.lock().len();
    let mut used_table = USED.lock();
    used_table[idx] = used_table[idx].saturating_sub(size);
}
