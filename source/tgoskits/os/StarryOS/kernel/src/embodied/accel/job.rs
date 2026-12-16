//! job 状态机（xmj）：唯一终态断言。
//!
//! 合法迁移（方案 §10.4）：
//! - NEW → QUEUED（submit 入队）
//! - QUEUED → RUNNING（后端取件）
//! - QUEUED → CANCELED（取消直达）
//! - RUNNING → COMPLETED / FAILED（后端完成/失败；取消请求使完成转 CANCELED）
//! - QUEUED/RUNNING → EXPIRED（超截止期）
//! - 终态（COMPLETED/CANCELED/EXPIRED/FAILED）**不可再迁移**——这是
//!   "唯一终态"断言：迟到完成/迟到取消用 generation + 状态检查去重。

use crate::embodied::abi::{
    AbiError, ACC_STATE_CANCELED, ACC_STATE_COMPLETED, ACC_STATE_EXPIRED, ACC_STATE_FAILED,
    ACC_STATE_QUEUED, ACC_STATE_RUNNING,
};

/// 单个 job 的内核侧记录。
#[derive(Clone, Copy)]
pub(crate) struct Job {
    pub(crate) id: u64,
    pub(crate) owner: u64,
    pub(crate) real_worker: bool,
    pub(crate) task_class: u32,
    pub(crate) deadline_ns: u64,
    pub(crate) duration_ns: u64,
    pub(crate) submitted_ns: u64,
    pub(crate) started_ns: u64,
    pub(crate) finished_ns: u64,
    pub(crate) state: u32,
    /// RUNNING 期间收到取消请求（完成时转 CANCELED 而不是 COMPLETED）。
    pub(crate) cancel_requested: bool,
}

impl Job {
    /// 迟到的取消：job 已在终态时返回 AlreadyTerminal（EINVAL）。
    pub(crate) fn cancel(&mut self) -> Result<(), AbiError> {
        match self.state {
            ACC_STATE_QUEUED => {
                self.state = ACC_STATE_CANCELED;
                self.finished_ns = super::software::now_ns();
                Ok(())
            }
            ACC_STATE_RUNNING => {
                self.cancel_requested = true;
                Ok(())
            }
            ACC_STATE_COMPLETED | ACC_STATE_CANCELED | ACC_STATE_EXPIRED | ACC_STATE_FAILED => {
                Err(AbiError::AlreadyTerminal)
            }
            _ => Err(AbiError::UnknownJob),
        }
    }

    /// 迟到的完成：只有 RUNNING 且未终态可完成；取消请求优先（去重语义）。
    pub(crate) fn complete(&mut self) -> u32 {
        debug_assert_eq!(self.state, ACC_STATE_RUNNING);
        if self.cancel_requested {
            self.state = ACC_STATE_CANCELED;
        } else {
            self.state = ACC_STATE_COMPLETED;
        }
        self.finished_ns = super::software::now_ns();
        self.state
    }

}
