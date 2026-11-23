//! EmbodiedOS 内核管理层入口。feature `embodied` 关闭时本模块整体不编译。
//!
//! 本模块是三项创新点的宿主与命名空间：
//! - P0-P1（hmb）：面向具身负载的混合关键性调度准入（[`sched`]：profile / admission / mode）
//! - P1（lcr）：零拷贝实时缓冲与内存配额（[`buffer`]：object / pool / policy）
//! - P2（xmj）：AI job 与虚拟加速器资源仲裁（[`manager`] / [`accel`]，对应 docs/EmbodiedOS_完整实施方案.md §5）
//!
//! 当前（P0 骨架）包含：
//! - [`abi`]：用户态-内核稳定契约（ioctl 命令字与结构体布局）
//! - [`stats`]：全局计数器 + 快照，`/dev/embodied` 的最小可观测面
//!
//! 约定：本模块**不修改** `components/ax-task` 的运行队列与上游 EDF/CBS 实现；
//! 所有增量通过新增文件与对 `task/` 的只读桥接实现（答辩归因红线，见 NOTES.md）。
//!
//! 开关方式（见 NOTES.md）：
//! - 开启：`FEATURES="starry-kernel/embodied" cargo xtask starry build`
//! - 关闭：默认，即不带 FEATURES

pub mod abi;
pub mod accel;
pub mod buffer;
pub mod manager;
pub mod sched;
pub mod stats;

/// guest 设备路径使用的计数接口 re-export（`pseudofs/dev/embodied.rs` 调用）。
/// 注意：`account_completion` 目前无调用方，留在 `stats` 内（P2 accel 接入后由完成路径使用），
/// 在此 re-export 会触发 -D unused_imports。
pub use stats::{account_submission, snapshot};

/// 子系统初始化。P0 骨架期为空操作（见 manager.rs 注释）。
#[allow(dead_code)]
pub fn init() {
    manager::init();
    // sched/buffer/accel 的 init 由各 owner 在 P1/P2/P3 各自添加
}
