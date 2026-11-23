//! 缓冲对象表（lcr）：handle = id | (generation << 32)。
//!
//! P3 起对象持有**真实内核页**：`BUF_CREATE` 在配额内分配页，`mmap` 把这些页
//! 直接映射给用户态（零拷贝，不经管道/`read` 中转）；生命周期由 `Arc` 引用计数
//! 统一管理——台账槽位一份、每个用户映射一份，最后一个引用消失时才归还页并
//! 退还配额（mmap 后 destroy / 进程退出仍在映射中，都属于"延迟回收"）。
//!
//! generation 防呆：槽位复用后 generation+1，旧 handle 一律 `UnknownHandle`，
//! 杜绝"A 销毁后用旧句柄误操作 B"以及"旧映射指到新对象"。

use alloc::sync::Arc;
use alloc::vec::Vec;

use ax_memory_addr::{PAGE_SIZE_4K, PhysAddr};

use crate::sync::RawSpinLock;

/// 对象表容量（定长；锁内不分配）。
pub const MAX_OBJECTS: usize = 64;

/// 受管缓冲对象的核心状态。
///
/// 由对象表槽位与每个用户映射各持有一个 `Arc`；最后一个引用释放时 [`Drop`]
/// 负责把页交还帧分配器并从配额台账里扣除。因此"销毁"与"回收"是分开的：
/// `BUF_DESTROY` 只摘台账，页在最后一个映射解除后才真正归还。
pub(crate) struct BufCore {
    /// 纯 id 部分（1 起，永不复用）。
    pub(crate) id: u64,
    pub(crate) generation: u32,
    pub(crate) class: u32,
    pub(crate) size: u64,
    /// 创建者调度器身份（`UserTaskRef::id()`），线程退出时按它回收。
    pub(crate) owner: u64,
    /// 内核分配的物理页，长度 = ceil(size / 4 KiB)。
    pub(crate) pages: Vec<PhysAddr>,
}

impl BufCore {
    /// 页数（= 映射长度上界 / 4 KiB）。
    pub(crate) fn page_count(&self) -> usize {
        self.pages.len()
    }
}

impl Drop for BufCore {
    fn drop(&mut self) {
        for page in &self.pages {
            crate::mm::dealloc_frame(*page, PAGE_SIZE_4K);
        }
        crate::embodied::buffer::stats::commit_sub(self.class, self.size);
    }
}

pub(crate) static OBJECTS: RawSpinLock<[Option<Arc<BufCore>>; MAX_OBJECTS]> =
    RawSpinLock::new([const { None }; MAX_OBJECTS]);

/// 打包 handle。
pub(crate) const fn pack(id: u64, generation: u32) -> u64 {
    id | ((generation as u64) << 32)
}

/// 拆 handle（返回 (id, generation)）。
pub(crate) const fn unpack(handle: u64) -> (u64, u32) {
    (handle & 0xFFFF_FFFF, (handle >> 32) as u32)
}
