//! 预分配池与配额记账（lcr）：create/destroy/query/mmap/退出回收 + 预填充。
//!
//! 事务语义与 sched::admission 一致：`stats::checked_add` 预检 → 分配/提交，
//! 失败不改动台账；页分配一律在锁外进行，失败路径就地归还已分配的页。
//!
//! 与 hmb 骨架的差别（P3 增量）：对象不再只是"字节数台账"，而是持有真实内核页，
//! 并通过 [`map_for_user`] 交给 `DeviceOps::mmap` 直接映射给用户态；页与配额在
//! 最后一个引用（台账槽位或任一用户映射）消失时统一回收。

use alloc::sync::Arc;
use alloc::vec::Vec;
use core::any::Any;
use core::sync::atomic::{AtomicBool, AtomicU64, Ordering};

use ax_memory_addr::{PAGE_SIZE_4K, PhysAddr};

use crate::embodied::abi::{AbiError, EmbBufSpec, EmbBufStatus, MAX_SUBMISSION_BYTES};

use super::object::{pack, unpack, BufCore, OBJECTS};
use super::policy;
use super::stats;

/// 下一对象 id（单调，永不复用）。
static NEXT_ID: AtomicU64 = AtomicU64::new(1);
/// 全局代际（槽位复用一次 generation+1，防相邻复用碰撞）。
static GEN: AtomicU64 = AtomicU64::new(1);

/// 用户映射随 VMA 存活的持有凭证。
///
/// 它把 `Arc<BufCore>` 塞进 `DeviceMmap::PhysicalPages` 的 retain 槽位；内核在
/// `munmap`/地址空间销毁时丢弃该 retain，最后一个凭证消失即触发 [`BufCore::drop`]
/// （还页 + 退配额）。这就是"最后一个映射释放后才真正销毁"的实现点。
pub(crate) struct MappingAnchor {
    /// 只为持有引用：映射解除时随凭证一起 drop，无需读取。
    #[allow(dead_code)]
    core: Arc<BufCore>,
}

impl MappingAnchor {
    fn new(core: Arc<BufCore>) -> Self {
        Self { core }
    }
}

fn release_pages(pages: &[PhysAddr]) {
    for page in pages {
        crate::mm::dealloc_frame(*page, PAGE_SIZE_4K);
    }
}

/// 在对象表里按 id 定位并校验代际，返回槽位下标。
fn live_index(objects: &[Option<Arc<BufCore>>], id: u64, generation: u32) -> Result<usize, AbiError> {
    objects
        .iter()
        .position(|slot| {
            slot.as_ref()
                .is_some_and(|core| core.id == id && core.generation == generation)
        })
        .ok_or(AbiError::UnknownHandle)
}

/// 创建缓冲对象（配额事务 + 页分配）。`owner` 为创建者的调度器身份。
pub fn create(spec: &EmbBufSpec, owner: u64) -> Result<u64, AbiError> {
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
    // 配额预检（checked_add，防溢出；不修改状态）。
    stats::checked_add(spec.class, spec.size)?;

    // 页分配在锁外：失败时配额尚未提交，天然回滚。
    let count = (spec.size as usize).div_ceil(PAGE_SIZE_4K);
    let mut pages = Vec::with_capacity(count);
    for _ in 0..count {
        match crate::mm::alloc_frame(true, PAGE_SIZE_4K) {
            Ok(page) => pages.push(page),
            Err(_) => {
                release_pages(&pages);
                stats::note_quota_reject();
                return Err(AbiError::CapacityExhausted);
            }
        }
    }

    let mut objects = OBJECTS.lock();
    let Some(slot_index) = objects.iter().position(|slot| slot.is_none()) else {
        drop(objects);
        release_pages(&pages);
        return Err(AbiError::CapacityExhausted);
    };
    let id = NEXT_ID.fetch_add(1, Ordering::Relaxed);
    let generation = GEN.fetch_add(1, Ordering::Relaxed) as u32;
    objects[slot_index] = Some(Arc::new(BufCore {
        id,
        generation,
        class: spec.class,
        size: spec.size,
        owner,
        pages,
        closing: AtomicBool::new(false),
    }));
    drop(objects);
    // 提交台账（与 checked_add 成对）。页已就位，此后失败路径只剩引用计数。
    stats::commit_add(spec.class, spec.size);
    Ok(pack(id, generation))
}

/// 销毁缓冲对象并归还配额。旧 handle（代际过期）一律 UnknownHandle。
///
/// 只摘台账引用；若此刻仍有用户映射（`Arc` 强引用 > 1），页与配额延迟到最后
/// 一个映射解除时回收，映射看到的仍是原对象、不会被新对象复用。
pub fn destroy(handle: u64) -> Result<(), AbiError> {
    let (id, generation) = unpack(handle);
    if id == 0 {
        return Err(AbiError::UnknownHandle);
    }
    let removed = {
        let mut objects = OBJECTS.lock();
        let index = live_index(&objects[..], id, generation)?;
        let removed = objects[index].take();
        if let Some(core) = &removed {
            // 先进 CLOSING（此后新映射一律被拒），再摘台账；
            // 页与配额在锁外、最后一个映射释放时才归还。
            core.mark_closing();
            stats::note_closing(core.size);
        }
        removed
    };
    // 锁外释放：可能是最后一个引用，会触发还页与退配额。
    drop(removed);
    Ok(())
}

/// 为 `mmap` 准备页列表与保留凭证。`length` 被对象大小截断。
///
/// 返回 `(pages, retain)` 直接对应 `DeviceMmap::PhysicalPages` 的两个字段；
/// `None` 表示句柄无效/代际过期（设备层据此回 `DeviceMmap::None`，内核随后
/// 回落到 file_mmap 检查并以 ENOENT/ENODEV 失败）。
///
/// `handle` 由设备层从 mmap 的 `offset >> 12` 还原（mmap 要求 offset 页对齐，
/// 而句柄的低 12 位是 id，故用户态传入 `handle << 12`）。
pub fn map_for_user(handle: u64, length: u64) -> Option<(Vec<PhysAddr>, Arc<dyn Any + Send + Sync>)> {
    let (id, generation) = unpack(handle);
    if id == 0 || length == 0 {
        return None;
    }
    let core = {
        let objects = OBJECTS.lock();
        objects
            .iter()
            .flatten()
            .find(|core| core.id == id && core.generation == generation)
            .cloned()?
    };
    if core.is_closing() {
        // CLOSING：不再接受新映射；既有映射继续持有引用，到期自然回收。
        return None;
    }
    let wanted_pages = (length.min(core.size) as usize).div_ceil(PAGE_SIZE_4K);
    let pages = core.pages.get(..wanted_pages.min(core.page_count()))?.to_vec();
    Some((
        pages,
        Arc::new(MappingAnchor::new(core)) as Arc<dyn Any + Send + Sync>,
    ))
}

/// 线程退出回收：摘掉该线程持有的全部对象（映射仍在时延迟到解除后回收）。
pub fn forget_owner(owner: u64) -> usize {
    let mut removed = Vec::new();
    {
        let mut objects = OBJECTS.lock();
        for slot in objects.iter_mut() {
            if slot.as_ref().is_some_and(|core| core.owner == owner) {
                if let Some(core) = slot.take() {
                    core.mark_closing();
                    stats::note_closing(core.size);
                    removed.push(core);
                }
            }
        }
    }
    let count = removed.len();
    drop(removed);
    count
}

/// 查询对象与其所属类别的配额占用。
pub fn query(handle: u64) -> Result<(u32, u64, u64, u64), AbiError> {
    let (id, generation) = unpack(handle);
    if id == 0 {
        return Err(AbiError::UnknownHandle);
    }
    let (class, size) = {
        let objects = OBJECTS.lock();
        let slot = objects
            .iter()
            .flatten()
            .find(|slot| slot.id == id)
            .ok_or(AbiError::UnknownHandle)?;
        if slot.generation != generation {
            return Err(AbiError::UnknownHandle);
        }
        (slot.class, slot.size)
    };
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
    match create(&spec, 0) {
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
