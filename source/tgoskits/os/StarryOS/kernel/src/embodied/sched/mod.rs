//! 混合关键性调度准入（owner：hmb，P0-P1）。
//!
//! 职责边界：只做"提交时刻的准入判定与模式切换决策"，不改动
//! `components/ax-task` 运行队列与上游 EDF/CBS 实现。各子模块：
//! - [`profile`]：具身负载画像（周期/截止期/关键级别，来自 workload 提交）
//! - [`admission`]：准入测试（B 组强基线 = 原生 Deadline + HI 预留，见 NOTES.md 表述红线）
//! - [`mode`]：LO/HI 双关键模式与超时切换
//! - [`accounting`]：每负载运行时账目（供 A 数据三件套）
//! - [`registry`]：已准入画像的注册表（P1 已落地：REGISTER/UNREGISTER 全链路）
pub mod accounting;
pub mod admission;
pub mod apply;
pub mod mode;
pub mod profile;
pub mod registry;
