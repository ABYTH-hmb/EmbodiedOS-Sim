#![allow(dead_code)]
// P3 扩展点：bridge/KPU 后端接线前 trait 未被调用，v1 保持注册就绪。
//! 加速器后端抽象（xmj）。
//!
//! [`AcceleratorBackend`] 是 vKPU / CPU worker / 软件定时等实现的一致接口。
//! v1 注册的是 [`software::SoftwareBackend`]；P3 的 bridge/KPU 对接在此 trait
//! 后面扩展，内核其余部分不感知后端差异。

/// 加速器后端接口。实现方必须满足：
/// - `poll` 幂等：同一时刻反复调用不产生重复终态迁移（generation + 状态检查）；
/// - 无阻塞等待：惰性推进或中断驱动，禁止忙等。
pub trait AcceleratorBackend {
    /// 后端名（观测面/日志）。
    fn name(&self) -> &'static str;

    /// 推进状态机：把到点的 QUEUED 升 RUNNING、到期的 RUNNING 落终态。
    /// 返回本次推进完成（到达终态）的 job 数。
    fn poll(&self) -> usize;
}

/// 当前注册的后端（v1 唯一：软件定时）。
static BACKEND: super::software::SoftwareBackend = super::software::SoftwareBackend;

/// 当前后端引用。
pub fn active() -> &'static dyn AcceleratorBackend {
    &BACKEND
}
