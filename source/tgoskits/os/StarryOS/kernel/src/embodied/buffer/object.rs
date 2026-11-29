//! 缓冲对象表（lcr）：handle = id | (generation << 32)。
//!
//! 对象有两种来源，生命周期规则一致：
//!
//! - **内核分配**（`BUF_CREATE`）：对象持有真实内核页，`mmap` 把这些页直接映射给
//!   用户态；页由 `Arc` 引用计数管理——台账槽位一份、每个用户映射一份、每条作业
//!   租约一份，最后一个引用消失时才归还页并退还配额。
//! - **受管导入**（`BUF_IMPORT`）：数据页仍在用户自己的 memfd 里（用户照常用该 fd
//!   做 `mmap`），内核不复制、不重新映射，只持有 memfd 引用并登记配额；因此"导入"
//!   得到的是**准入与生命周期**，不是第二份数据。
//!
//! generation 防呆：槽位复用后 generation+1，旧 handle 一律 `UnknownHandle`，
//! 杜绝"A 销毁后用旧句柄误操作 B"以及"旧映射指到新对象"。
//!
//! 生命周期两态（方案 §4.3）：
//! - `LIVE`：在对象表里有槽位，可被 `mmap` 新建映射、可被 `BUF_QUERY` 查询；
//! - `CLOSING`：已 `BUF_DESTROY` 或 owner 线程退出，槽位已摘除（新请求一律
//!   `UnknownHandle`），但只要还有映射/租约持有它就继续占用页与配额；最后一个
//!   引用消失时进入唯一一次最终销毁（[`BufCore::drop`]：还页 + 退配额 + 关账）。

use alloc::sync::Arc;
use alloc::vec::Vec;
use core::sync::atomic::{AtomicBool, Ordering};

use ax_memory_addr::{PAGE_SIZE_4K, PhysAddr};

use crate::file::memfd::Memfd;
use crate::sync::RawSpinLock;

/// 对象表容量（定长；锁内不分配）。
pub const MAX_OBJECTS: usize = 64;

/// 受管缓冲对象的核心状态。
///
/// 由对象表槽位、每个用户映射、每条作业租约各持有一个 `Arc`；最后一个引用释放时
/// [`Drop`] 负责把页交还帧分配器并从配额台账里扣除。因此"销毁"与"回收"是分开的：
/// `BUF_DESTROY` 只把对象推进 `CLOSING` 并摘台账，资源在最后一个引用解除后才真正归还。
pub(crate) struct BufCore {
    /// 纯 id 部分（1 起，永不复用）。
    pub(crate) id: u64,
    pub(crate) generation: u32,
    pub(crate) class: u32,
    /// 受管长度（= 计入配额的字节数；导入时由调用者声明并对齐到页）。
    pub(crate) size: u64,
    /// 创建者调度器身份（`UserTaskRef::id()`），线程退出时按它回收。
    pub(crate) owner: u64,
    /// 内核分配的物理页（受管导入时为空——数据页在用户 memfd 里）。
    pub(crate) pages: Vec<PhysAddr>,
    /// 受管导入时持有 memfd 引用：对象存活期间禁止 memfd 被彻底释放。
    #[allow(dead_code)]
    pub(crate) backing: Option<Arc<Memfd>>,
    /// `CLOSING` 标志：置位后拒绝新映射与新租约，但资源继续计账直到最后一个引用消失。
    pub(crate) closing: AtomicBool,
}

impl BufCore {
    /// 页数（= 映射长度上界 / 4 KiB）。
    pub(crate) fn page_count(&self) -> usize {
        self.pages.len()
    }

    /// 是否已进入 `CLOSING`（只读快照）。
    pub(crate) fn is_closing(&self) -> bool {
        self.closing.load(Ordering::Acquire)
    }

    /// 进入 `CLOSING`：此后新映射/新租约被拒，但既有映射与在途引用不受影响。
    pub(crate) fn mark_closing(&self) {
        self.closing.store(true, Ordering::Release);
    }
}

impl Drop for BufCore {
    fn drop(&mut self) {
        for page in &self.pages {
            crate::mm::dealloc_frame(*page, PAGE_SIZE_4K);
        }
        // 关账顺序：先销 CLOSING 计数，再退配额（两者都是原子/短锁，无锁序嵌套）。
        crate::embodied::buffer::stats::note_closing_release(self.size);
        crate::embodied::buffer::stats::commit_sub(self.class, self.size);
        crate::embodied::buffer::stats::owner_commit_sub(self.owner, self.size);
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
