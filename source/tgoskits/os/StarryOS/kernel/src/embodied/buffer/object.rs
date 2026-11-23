//! 缓冲对象表（lcr）：handle = id | (generation << 32)。
//!
//! generation 防呆：destroy 后槽位复用时 generation+1，旧 handle 一律
//! UnknownHandle，杜绝"A 销毁后用旧句柄误操作 B"。

use crate::sync::RawSpinLock;

/// 对象表容量（定长）。
pub const MAX_OBJECTS: usize = 64;

#[derive(Clone, Copy)]
pub(crate) struct ObjectSlot {
    /// 纯 id 部分（1 起，0 表示空槽）。
    pub(crate) id: u64,
    pub(crate) generation: u32,
    pub(crate) class: u32,
    pub(crate) size: u64,
}

pub(crate) static OBJECTS: RawSpinLock<[Option<ObjectSlot>; MAX_OBJECTS]> =
    RawSpinLock::new([None; MAX_OBJECTS]);

/// 打包 handle。
pub(crate) const fn pack(id: u64, generation: u32) -> u64 {
    id | ((generation as u64) << 32)
}

/// 拆 handle（返回 (id, generation)）。
pub(crate) const fn unpack(handle: u64) -> (u64, u32) {
    (handle & 0xFFFF_FFFF, (handle >> 32) as u32)
}
