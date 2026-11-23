//! 零拷贝实时缓冲与内存配额（owner：lcr，P2 核心）。
//!
//! 本模块实现受管缓冲对象的**内核侧台账**：配额（四类，checked_add 防溢出）、
//! 预分配池（定长槽位，锁内不分配）、handle 生命周期（id + generation 防呆）。
//! v1 的对象是"字节数台账"——不触碰用户页（零拷贝数据路径仍走 guest 的
//! memfd 共享内存）；本模块负责的是**准入与记账**，这正是答辩增量的边界。
//!
//! 各子模块：[`object`] 对象表与 handle 打包；[`pool`] 预分配池与预填充；
//! [`policy`] 四类配额；[`stats`] 占用统计。

pub mod object;
pub mod policy;
pub mod pool;
pub mod stats;
