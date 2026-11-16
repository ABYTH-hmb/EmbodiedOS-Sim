//! AI job 与虚拟加速器资源仲裁（owner：xmj，P2-P3）。
//!
//! 各子模块：[`job`] AI job 生命周期（提交/取消/完成）；[`queue`] job 队列与仲裁；
//! [`backend`] Backend trait（对应 Semantic-Framework 接入面）；[`software`] 软件定时后端。
