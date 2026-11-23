//! 零拷贝实时缓冲与内存配额（owner：lcr，P1）。
//!
//! 各子模块：[`object`] 缓冲对象与在途引用计数；[`pool`] memfd SPSC ring 池；
//! [`policy`] 配额与回收策略；[`stats`] 缓冲统计（并入 embodied::stats 快照）。
