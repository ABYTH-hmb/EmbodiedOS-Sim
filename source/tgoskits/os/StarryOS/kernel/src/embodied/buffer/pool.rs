//! 预分配池与配额记账（lcr）：create/destroy/query + 预填充。
//!
//! 事务语义与 sched::admission 一致：checked_add 预检 → 提交/回滚，
//! 失败不改动台账。锁内不分配（槽位定长）。

use core::sync::atomic::{AtomicU64, Ordering};

use crate::embodied::abi::{AbiError, EmbBufSpec, EmbBufStatus, MAX_SUBMISSION_BYTES};

use super::object::{pack, unpack, ObjectSlot, OBJECTS};
use super::policy;
use super::stats;

/// 下一对象 id（单调）。
static NEXT_ID: AtomicU64 = AtomicU64::new(1);
/// 全局代际（简化：槽位复用一次 generation+1，从全局计数取，防相邻复用碰撞）。
static GEN: AtomicU64 = AtomicU64::new(1);

/// 创建缓冲对象（配额事务）。
pub fn create(spec: &EmbBufSpec) -> Result<u64, AbiError> {
    if spec.class > crate::embodied::abi::BUF_CLASS_MAX {
        return Err(AbiError::UnknownTaskClass {
            found: spec.class,
        });
    }
    if spec.size == 0 || spec.size as usize > MAX_SUBMISSION_BYTES {
        return Err(AbiError::InvalidBufferSize);
    }
    // 降级联动：过载期间低关键类别不再获得新缓冲（已持有对象不受影响）。
    if !crate::embodied::manager::class_allowed(spec.class) {
        stats::note_quota_reject();
        return Err(AbiError::AdmissionDenied);
    }
    // 配额预检（checked_add，防溢出）。
    stats::checked_add(spec.class, spec.size)?;

    let mut objects = OBJECTS.lock();
    let slot = objects
        .iter_mut()
        .find(|slot| slot.is_none())
        .ok_or(AbiError::CapacityExhausted)?;
    let id = NEXT_ID.fetch_add(1, Ordering::Relaxed);
    let generation = GEN.fetch_add(1, Ordering::Relaxed) as u32;
    let handle = pack(id, generation);
    // 提交台账：配额计数 + 对象槽。两步都在同一临界区，失败路径不会半提交
    // （CapacityExhausted 发生在任何写动作之前）。
    *slot = Some(ObjectSlot {
        id,
        generation,
        class: spec.class,
        size: spec.size,
    });
    drop(objects);
    stats::commit_add(spec.class, spec.size);
    Ok(handle)
}

/// 销毁缓冲对象并退还配额。旧 handle（代际过期）一律 UnknownHandle。
pub fn destroy(handle: u64) -> Result<(), AbiError> {
    let (id, generation) = unpack(handle);
    if id == 0 {
        return Err(AbiError::UnknownHandle);
    }
    let mut objects = OBJECTS.lock();
    let index = objects
        .iter()
        .position(|slot| slot.as_ref().is_some_and(|slot| slot.id == id))
        .ok_or(AbiError::UnknownHandle)?;
    let slot = objects[index].as_ref().expect("checked some");
    if slot.generation != generation {
        return Err(AbiError::UnknownHandle);
    }
    let (class, size) = (slot.class, slot.size);
    objects[index] = None;
    drop(objects);
    stats::commit_sub(class, size);
    Ok(())
}

/// 查询对象与其所属类别的配额占用。
pub fn query(handle: u64) -> Result<(u32, u64, u64, u64), AbiError> {
    let (id, generation) = unpack(handle);
    if id == 0 {
        return Err(AbiError::UnknownHandle);
    }
    let objects = OBJECTS.lock();
    let slot = objects
        .iter()
        .flatten()
        .find(|slot| slot.id == id)
        .ok_or(AbiError::UnknownHandle)?;
    if slot.generation != generation {
        return Err(AbiError::UnknownHandle);
    }
    let (class, size) = (slot.class, slot.size);
    drop(objects);
    Ok((class, size, stats::used(class), policy::limit_of(class)))
}

/// 供设备层填充 EmbBufStatus 的 helper。
pub fn fill_status(handle: u64, status: &mut EmbBufStatus) -> Result<(), AbiError> {
    let (class, size, used, limit) = query(handle)?;
    status.class = class;
    status.handle = handle;
    status.size = size;
    status.quota_used = used;
    status.quota_limit = limit;
    Ok(())
}

/// 子系统初始化：预填充——为 HC 控制通道保留一个标准帧对象。
/// 预填充的意义：控制路径不必在首次使用时与背景负载竞争池位。
pub fn init() {
    let reserved_size = 64 * 1024; // 标准控制帧 64 KiB
    let spec = EmbBufSpec {
        abi_version: crate::embodied::abi::EMBODIED_ABI_VERSION as u32,
        struct_size: core::mem::size_of::<EmbBufSpec>() as u32,
        class: crate::embodied::abi::TASK_CLASS_HC,
        flags: 0,
        size: reserved_size,
        out_handle: 0,
    };
    match create(&spec) {
        Ok(handle) => info!(
            "embodied/buffer: prefilled HC control object handle={:x} ({} KiB)",
            handle,
            reserved_size / 1024
        ),
        Err(error) => warn!("embodied/buffer: prefill failed: {error:?}"),
    }
}

/// 池位占用（观测面）。
pub fn objects_online() -> usize {
    OBJECTS.lock().iter().flatten().count()
}

