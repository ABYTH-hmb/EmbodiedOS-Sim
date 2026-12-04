//! 零拷贝实时缓冲与内存配额（owner：lcr，P2 核心）。
//!
//! 本模块实现受管缓冲对象的**内核侧对象与数据面**：配额（四类，checked_add
//! 防溢出）、定长池（锁内不分配）、handle 生命周期（id + generation 防呆），
//! 以及 P3 增量——对象持有真实内核页，经 `DeviceOps::mmap` 直接映射给用户态，
//! 零拷贝且不经过 memfd/管道；页与配额按引用计数在最后一个映射释放时回收。
//!
//! 各子模块：[`object`] 对象表与 handle 打包；[`pool`] 预分配池与预填充；
//! [`policy`] 四类配额；[`stats`] 占用统计。

pub mod object;
pub mod policy;
pub mod pool;
pub mod stats;
