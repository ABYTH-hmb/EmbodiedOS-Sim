//! embodied 子系统生命周期管理（初始化 / 快照聚合 / 降级策略总线）。
//!
//! 这里是三个子系统唯一的"策略汇合点"：调度模式（LO/HI/RECOVERING）由
//! [`crate::embodied::sched::mode`] 产出，buffer 与 accel 在各自入口调用
//! [`class_allowed`] / [`quota_scale_per_mille`] 消费它，避免 buffer/accel
//! 直接依赖 sched 内部实现（也避免三者互相 import 成环）。
//!
//! 消融开关（P4 对照实验）：打开 `ABLATION_SCHED_LINK` 后，本模块对所有
//! 下游恒报"正常"，等价于 C-S 组（只有调度模式、没有联动降级）。

use core::sync::atomic::{AtomicU32, Ordering};

use super::abi::{self, AbiError};
use super::sched::mode;

/// 消融位图（IOC_SET_ABLATION 的入参）。
static ABLATION: AtomicU32 = AtomicU32::new(0);

/// 设置消融位。未知位直接拒绝，避免拼写错误静默生效（C 组跑成 C-S 组）。
pub fn set_ablation(flags: u32) -> Result<(), AbiError> {
    if flags & !abi::ABLATION_ALL != 0 {
        return Err(AbiError::UnsupportedFlags { found: flags });
    }
    ABLATION.store(flags, Ordering::Relaxed);
    Ok(())
}

/// 当前消融位图。
pub fn ablation() -> u32 {
    ABLATION.load(Ordering::Relaxed)
}

/// 降级等级：0 = 正常，1 = 半恢复（RECOVERING），2 = 全面降级（HI）。
/// 消融位打开时恒为 0——对照实验里下游看不到调度模式的变化。
pub fn degrade_level() -> u32 {
    if ABLATION.load(Ordering::Relaxed) & abi::ABLATION_SCHED_LINK != 0 {
        return 0;
    }
    match mode::current() {
        mode::MODE_HI => 2,
        mode::MODE_RECOVERING => 1,
        _ => 0,
    }
}

/// 类级准入：降级时只放行高关键类别。
/// - 等级 2（HI）：只放行 HC(0) / SC(1)，AI(2) 与 BE(3) 拒绝；
/// - 等级 1（RECOVERING）：放行 HC/SC/AI，只收紧 BE。
pub fn class_allowed(task_class: u32) -> bool {
    match degrade_level() {
        2 => task_class <= abi::TASK_CLASS_SC,
        1 => task_class != abi::TASK_CLASS_BE,
        _ => true,
    }
}

/// 缓冲配额的缩放系数（千分比）：HI 压到 500‰，RECOVERING 750‰。
pub fn quota_scale_per_mille() -> u64 {
    match degrade_level() {
        2 => 500,
        1 => 750,
        _ => 1000,
    }
}

/// 子系统初始化。设备注册时调用。
pub fn init() {
    // buffer 预填充（lcr）：HC 控制对象保留。
    super::buffer::pool::init();
    // accel（xmj）：软件后端零初始化即可，无预填充。
}
