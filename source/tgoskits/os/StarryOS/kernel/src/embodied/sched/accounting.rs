//! 周期 job 边界与执行量差值计账（P2，hmb）。
//!
//! JOB_BEGIN 记起点，JOB_END 算差值（单调时钟差近似执行量——测量窗口内
//! 假设该线程连续执行；与调度级 `runtime()` 差值相比是保守上界，
//! 用于过载检测足够，代价是对被抢占的 job 偏严格）。
//!
//! 槽位与注册表同容量（64），锁内不分配；seq 单调递增供 A 数据三件套对齐。

use core::sync::atomic::{AtomicU64, Ordering};

use crate::embodied::abi::AbiError;
use crate::embodied::sched::mode;
use crate::embodied::sched::registry;
use crate::sync::RawSpinLock;

/// 每线程 job 计账槽。`begin_ns == 0` 表示当前无在途 job。
#[derive(Clone, Copy)]
struct JobSlot {
    tid: u64,
    /// 已完成 job 序号（跨 job 保持，单调递增）。
    seq: u64,
    begin_ns: u64,
}

static JOBS: RawSpinLock<[Option<JobSlot>; 64]> = RawSpinLock::new([None; 64]);
/// 全局累计完成的 job 数（观测面）。
pub static JOBS_COMPLETED: AtomicU64 = AtomicU64::new(0);
/// 全局累计的过预算 job 数（观测面，含 HI 模式下的）。
pub static JOBS_OVER_BUDGET: AtomicU64 = AtomicU64::new(0);

fn now_ns() -> u64 {
    ax_hal::time::monotonic_time().as_nanos() as u64
}

/// JOB_BEGIN：未注册线程拒绝；同一 tid 的重复 begin 拒绝（上一 job 未 END）。
pub fn job_begin(tid: u64) -> Result<(), AbiError> {
    // 画像必须在注册表里：未注册线程不允许开 job。
    registry::profile_of(tid).ok_or(AbiError::NotRegistered)?;

    let mut jobs = JOBS.lock();
    if jobs
        .iter()
        .flatten()
        .any(|slot| slot.tid == tid && slot.begin_ns != 0)
    {
        return Err(AbiError::NoActiveJob);
    }
    let slot = match jobs
        .iter_mut()
        .find(|slot| slot.as_ref().is_some_and(|s| s.tid == tid))
    {
        Some(slot) => slot.as_mut().expect("checked some"),
        None => {
            let empty = jobs
                .iter_mut()
                .find(|slot| slot.is_none())
                .ok_or(AbiError::CapacityExhausted)?;
            empty.insert(JobSlot {
                tid,
                seq: 0,
                begin_ns: 0,
            })
        }
    };
    slot.begin_ns = now_ns();
    Ok(())
}

/// JOB_END：执行量差值 → 过载检测上报 → 序号推进。
/// 返回本次执行量（ns），供测试断言计账正确。
pub fn job_end(tid: u64) -> Result<u64, AbiError> {
    let profile = registry::profile_of(tid).ok_or(AbiError::NotRegistered)?;
    let mut jobs = JOBS.lock();
    let slot = jobs
        .iter_mut()
        .find(|slot| slot.as_ref().is_some_and(|s| s.tid == tid && s.begin_ns != 0))
        .ok_or(AbiError::NoActiveJob)?;
    let slot = slot.as_mut().expect("checked some");
    let elapsed = now_ns().saturating_sub(slot.begin_ns);
    slot.begin_ns = 0;
    slot.seq += 1;
    drop(jobs);

    let over = elapsed > profile.runtime_hi_ns;
    if over {
        JOBS_OVER_BUDGET.fetch_add(1, Ordering::Relaxed);
    }
    JOBS_COMPLETED.fetch_add(1, Ordering::Relaxed);
    mode::report_job_end(elapsed, profile.runtime_hi_ns, tid);
    Ok(elapsed)
}

/// 查询线程的已完成 job 序号（P3 e2e 与数据分析用）。
#[allow(dead_code)]
pub fn seq_of(tid: u64) -> u64 {
    JOBS.lock()
        .iter()
        .flatten()
        .find(|slot| slot.tid == tid)
        .map(|slot| slot.seq)
        .unwrap_or(0)
}
