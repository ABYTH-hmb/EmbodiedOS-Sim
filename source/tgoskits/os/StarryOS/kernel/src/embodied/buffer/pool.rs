//! 预分配池与配额记账（lcr）：create/import/destroy/query/mmap/租约/退出回收 + 预填充。
//!
//! 事务语义与 sched::admission 一致：`stats::checked_add` 预检 → 分配/提交，
//! 失败不改动台账；页分配一律在锁外进行，失败路径就地归还已分配的页。
//!
//! 两种来源共用同一套生命周期：
//! - `create`：内核分配页，`mmap` 时经 [`map_for_user`] 把页直接映射给用户态；
//! - `import`：把一个已封好 seal 的 memfd 纳入配额与生命周期（数据页仍归用户），
//!   内核只持有 memfd 引用并登记额度——这是"受管"，不是"复制"。
//!
//! 作业租约（[`attach_job`]/[`detach_job`]）给对象加一条在途引用：作业读这块数据
//! 期间，即使 `BUF_DESTROY` 已摘台账，页/额度也不会被回收。

use alloc::sync::Arc;
use alloc::vec::Vec;
use core::any::Any;
use core::sync::atomic::{AtomicBool, AtomicU64, Ordering};

use ax_memory_addr::{PAGE_SIZE_4K, PhysAddr};

use crate::sync::RawSpinLock;

use crate::embodied::abi::{
    AbiError, EmbBufImport, EmbBufSpec, EmbBufStatus, MAX_SUBMISSION_BYTES,
};
use crate::file::FileLike;
use crate::file::memfd::{Memfd, F_SEAL_GROW, F_SEAL_SHRINK};

use super::object::{pack, unpack, BufCore, OBJECTS};
use super::policy;
use super::stats;

/// 下一对象 id（单调，永不复用）。
static NEXT_ID: AtomicU64 = AtomicU64::new(1);
/// 全局代际（槽位复用一次 generation+1，防相邻复用碰撞）。
static GEN: AtomicU64 = AtomicU64::new(1);

/// 作业租约表容量（定长；与对象表同量级）。
pub const MAX_LEASES: usize = 64;
/// 下一租约号（0 保留给"无效"）。
static NEXT_LEASE: AtomicU64 = AtomicU64::new(1);

/// 租约表：`(租约号, 对象)`。租约号由内核分配，用户只保管号码。
static LEASES: RawSpinLock<[Option<(u64, Arc<BufCore>)>; MAX_LEASES]> =
    RawSpinLock::new([const { None }; MAX_LEASES]);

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
fn live_index(
    objects: &[Option<Arc<BufCore>>],
    id: u64,
    generation: u32,
) -> Result<usize, AbiError> {
    objects
        .iter()
        .position(|slot| {
            slot.as_ref()
                .is_some_and(|core| core.id == id && core.generation == generation)
        })
        .ok_or(AbiError::UnknownHandle)
}

/// 按句柄找活对象（只读快照，返回克隆的 `Arc`）。
fn live_core(handle: u64) -> Result<Arc<BufCore>, AbiError> {
    let (id, generation) = unpack(handle);
    if id == 0 {
        return Err(AbiError::UnknownHandle);
    }
    let objects = OBJECTS.lock();
    objects
        .iter()
        .flatten()
        .find(|core| core.id == id && core.generation == generation)
        .cloned()
        .ok_or(AbiError::UnknownHandle)
}

/// CM 只豁免后台缓冲的模式拒收。类别与申请者配额仍由 checked_add 检查。
fn buffer_class_allowed(class: u32) -> bool {
    use crate::embodied::{abi, manager};

    manager::class_allowed(class)
        || (class == abi::TASK_CLASS_BE && manager::ablation() & abi::ABLATION_BUFFER_POLICY != 0)
}

/// 把一个新对象提交进台账（调用方已完成配额预检与资源准备）。
fn install(
    class: u32,
    size: u64,
    owner: u64,
    pages: Vec<PhysAddr>,
    backing: Option<Arc<Memfd>>,
) -> Result<u64, AbiError> {
    let mut objects = OBJECTS.lock();
    let Some(slot_index) = objects.iter().position(|slot| slot.is_none()) else {
        drop(objects);
        release_pages(&pages);
        stats::note_reject_capacity();
        return Err(AbiError::CapacityExhausted);
    };
    let id = NEXT_ID.fetch_add(1, Ordering::Relaxed);
    let generation = GEN.fetch_add(1, Ordering::Relaxed) as u32;
    objects[slot_index] = Some(Arc::new(BufCore {
        id,
        generation,
        class,
        size,
        owner,
        pages,
        backing,
        closing: AtomicBool::new(false),
    }));
    drop(objects);
    // 提交台账（与 checked_add 成对）。资源已就位，此后失败路径只剩引用计数。
    stats::commit_add(class, size);
    stats::owner_commit_add(owner, size);
    Ok(pack(id, generation))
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
    if !buffer_class_allowed(spec.class) {
        stats::note_quota_reject();
        return Err(AbiError::AdmissionDenied);
    }
    // owner 维度预检：单个受管线程不能把整类额度吃光。
    stats::owner_checked_add(owner, spec.size)?;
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
                stats::note_reject_capacity();
                return Err(AbiError::CapacityExhausted);
            }
        }
    }
    install(spec.class, spec.size, owner, pages, None)
}

/// 受管导入：把一个 memfd 纳入配额与生命周期（不复制数据）。
///
/// 校验顺序与方案 §4.2 一致：结构体版本/长度 → flags/reserved → 类别 → 长度
/// （页对齐、非零、不超全局上限）→ 解析真实 memfd → seal 必须同时含
/// `F_SEAL_SHRINK` 与 `F_SEAL_GROW`（否则用户还能改大小，"受管长度"就不可信）→
/// 长度不得大于文件实际大小 → 降级联动 → 配额预检 → 提交。
///
/// 任何一步失败都直接返回错误，配额与对象表保持原样（回滚天然成立：
/// 失败路径没提交过任何东西）。
pub fn import(spec: &EmbBufImport, owner: u64) -> Result<u64, AbiError> {
    let expect_size = core::mem::size_of::<EmbBufImport>() as u32;
    if spec.struct_size != expect_size {
        return Err(AbiError::StructSizeTooSmall {
            found: spec.struct_size,
        });
    }
    if spec.flags != 0 {
        return Err(AbiError::UnsupportedFlags { found: spec.flags });
    }
    if spec.reserved != 0 {
        return Err(AbiError::ReservedNotZero);
    }
    if spec.class > crate::embodied::abi::BUF_CLASS_MAX {
        return Err(AbiError::UnknownTaskClass {
            found: spec.class,
        });
    }
    if spec.length == 0
        || spec.length > MAX_SUBMISSION_BYTES as u64
        || spec.length % PAGE_SIZE_4K as u64 != 0
    {
        return Err(AbiError::InvalidBufferSize);
    }
    // fd 解析：只接受 memfd（普通文件没有 seal 语义，会被 downcast 拒绝）。
    let memfd = <Memfd as FileLike>::from_fd(spec.fd as i32).map_err(|_| AbiError::ImportNotManaged)?;
    let seals = memfd.get_seals();
    let required = F_SEAL_SHRINK | F_SEAL_GROW;
    if seals & required != required {
        return Err(AbiError::SealsMissing { found: seals });
    }
    let file_len = memfd
        .inner()
        .inner()
        .backend()
        .map_err(|_| AbiError::ImportNotManaged)?
        .location()
        .len()
        .map_err(|_| AbiError::ImportNotManaged)?;
    if spec.length > file_len {
        return Err(AbiError::InvalidBufferSize);
    }
    if !buffer_class_allowed(spec.class) {
        stats::note_quota_reject();
        return Err(AbiError::AdmissionDenied);
    }
    stats::owner_checked_add(owner, spec.length)?;
    stats::checked_add(spec.class, spec.length)?;
    let handle = install(spec.class, spec.length, owner, Vec::new(), Some(memfd)).map_err(
        |err| {
            // 预检已经通过、提交前失败：这是一次真实回滚，单独计数。
            stats::note_rollback();
            err
        },
    )?;
    stats::note_import();
    Ok(handle)
}

/// 销毁缓冲对象并归还配额。旧 handle（代际过期）一律 UnknownHandle。
///
/// 只摘台账引用；若此刻仍有用户映射或作业租约持有它，页与配额延迟到最后
/// 一个引用解除时回收，映射看到的仍是原对象、不会被新对象复用。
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
            // 先进 CLOSING（此后新映射/新租约一律被拒），再摘台账；
            // 页与配额在锁外、最后一个引用释放时才归还。
            core.mark_closing();
            stats::note_closing(core.size);
        }
        removed
    };
    // 锁外释放：可能是最后一个引用，会触发还页与退配额。
    drop(removed);
    Ok(())
}

/// 登记一条作业租约：作业在途期间禁止回收该对象。
///
/// 只能对 `LIVE` 对象登记（`CLOSING` 已摘台账，视为无效句柄）；租约本身由内核
/// 保存对象引用，因此即使随后 `BUF_DESTROY`，资源也留到租约释放。
pub fn attach_job(handle: u64) -> Result<u64, AbiError> {
    let core = live_core(handle)?;
    if core.is_closing() {
        return Err(AbiError::UnknownHandle);
    }
    let lease = NEXT_LEASE.fetch_add(1, Ordering::Relaxed);
    if lease == 0 {
        return Err(AbiError::CapacityExhausted);
    }
    let mut leases = LEASES.lock();
    let Some(slot) = leases.iter().position(|entry| entry.is_none()) else {
        drop(leases);
        return Err(AbiError::CapacityExhausted);
    };
    leases[slot] = Some((lease, core));
    drop(leases);
    stats::note_lease_acquire();
    Ok(lease)
}

/// 释放作业租约（幂等性由"号码不存在即 UnknownHandle"保证，重复释放会报错）。
pub fn detach_job(lease: u64) -> Result<(), AbiError> {
    if lease == 0 {
        return Err(AbiError::UnknownHandle);
    }
    let removed = {
        let mut leases = LEASES.lock();
        let index = leases
            .iter()
            .position(|entry| entry.as_ref().is_some_and(|(id, _)| *id == lease))
            .ok_or(AbiError::UnknownHandle)?;
        leases[index].take()
    };
    drop(removed);
    stats::note_lease_release();
    Ok(())
}

/// 当前有效租约数（观测面）。
pub fn job_leases() -> u64 {
    stats::job_leases()
}

/// 为 `mmap` 准备页列表与保留凭证。`length` 被对象大小截断。
///
/// 返回 `(pages, retain)` 直接对应 `DeviceMmap::PhysicalPages` 的两个字段；
/// `None` 表示句柄无效/代际过期（设备层据此回 `DeviceMmap::None`）。
/// 受管导入的对象没有内核页（数据在用户 memfd 里），同样返回 `None`。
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
    if core.pages.is_empty() {
        // 受管导入：数据页在用户的 memfd 里，用户用原 fd 映射即可。
        return None;
    }
    let wanted_pages = (length.min(core.size) as usize).div_ceil(PAGE_SIZE_4K);
    let pages = core.pages.get(..wanted_pages.min(core.page_count()))?.to_vec();
    Some((
        pages,
        Arc::new(MappingAnchor::new(core)) as Arc<dyn Any + Send + Sync>,
    ))
}

/// 线程退出回收：摘掉该线程持有的全部对象与租约（映射仍在时延迟到解除后回收）。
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
    // 租约也按 owner 回收：否则 owner 已退出、租约却永远钉住对象。
    let mut leases_removed = Vec::new();
    {
        let mut leases = LEASES.lock();
        for slot in leases.iter_mut() {
            if slot.as_ref().is_some_and(|(_, core)| core.owner == owner) {
                if let Some(entry) = slot.take() {
                    leases_removed.push(entry);
                }
            }
        }
    }
    let lease_count = leases_removed.len();
    drop(leases_removed);
    for _ in 0..lease_count {
        stats::note_lease_release();
    }
    let count = removed.len();
    drop(removed);
    count
}

/// 查询对象与其所属类别的配额占用。
pub fn query(handle: u64) -> Result<(u32, u64, u64, u64), AbiError> {
    let core = live_core(handle)?;
    Ok((
        core.class,
        core.size,
        stats::used(core.class),
        policy::limit_of(core.class),
    ))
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
