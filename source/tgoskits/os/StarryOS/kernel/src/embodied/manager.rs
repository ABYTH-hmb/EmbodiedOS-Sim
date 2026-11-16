//! embodied 子系统生命周期管理（初始化 / 快照聚合）。
//!
//! P0 骨架期 init 为空操作：计数器均为零初始化 static，设备注册由
//! `pseudofs/dev/mod.rs` 在文件系统构建期完成。P1 起 sched/buffer/accel
//! 各自的 init 在此按 owner 顺序挂接（顺序：buffer → sched → accel，
//! 保证 sched 的准入能看到 buffer 的配额）。

/// 子系统初始化。设备注册时调用（P2 起）。
#[allow(dead_code)]
pub fn init() {
    // buffer 预填充（lcr）：HC 控制对象保留。
    super::buffer::pool::init();
    // accel（xmj）：软件后端零初始化即可，无预填充。
}
