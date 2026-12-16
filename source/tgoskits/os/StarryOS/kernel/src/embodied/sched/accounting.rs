//! 周期 job 边界与执行量差值计账（P2 建，P3 改口径为线程 CPU 时间）。
//!
//! 口径演进（lcr，2026-11-23）：
//! - 原实现用单调墙钟差 `now - begin_ns` 近似执行量；线程被抢占或 TCG 放大时
//!   会把「等待」算进「执行」，产生过载误报。方案 §9.4 要求执行量取调度器的
//!   `ThreadHandle::runtime()` 差值（`charged_runtime_ns`，含在跑残差）。
//! - 现在 `JOB_BEGIN` 同时记墙钟起点与 CPU 起点，`JOB_END` 优先用两次采样的
//!   CPU 时间差；采样失败（线程已不可查）才回落到墙钟差，并计入
//!   [`JOBS_WALL_FALLBACK`]，让口径覆盖率可以从计数面读出来。
//! - ABI 不变：`JOB_END` 仍只返回 0，不新增输出，hmb 的 G1a 契约不受影响。
//!
//! 槽位与注册表同容量（64），锁内不分配；seq 单调递增供 A 数据三件套对齐。

use core::sync::atomic::{AtomicU64, Ordering};

use ax_std::os::arceos::task as scheduler;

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
    /// JOB_BEGIN 的墙钟时刻（回退口径与日志用）。
    begin_ns: u64,
    /// JOB_BEGIN 时刻的累计 CPU 运行时间（0 表示采样失败）。
    begin_runtime_ns: u64,
}

static JOBS: RawSpinLock<[Option<JobSlot>; 64]> = RawSpinLock::new([None; 64]);
/// 全局累计完成的 job 数（观测面）。
pub static JOBS_COMPLETED: AtomicU64 = AtomicU64::new(0);
/// 全局累计的过预算 job 数（观测面，含 HI 模式下的）。
pub static JOBS_OVER_BUDGET: AtomicU64 = AtomicU64::new(0);
/// 用 CPU 时间差（`ThreadHandle::runtime()`）结算的 job 数。
pub static JOBS_CPU_CALIBER: AtomicU64 = AtomicU64::new(0);
/// 回落到墙钟差结算的 job 数（口径覆盖率观测）。
pub static JOBS_WALL_FALLBACK: AtomicU64 = AtomicU64::new(0);
/// 墙钟超预算但 CPU 时间未到预算 80%、被双条件抑制的假过载数（观测面）。
pub static JOBS_OVER_SUPPRESSED: AtomicU64 = AtomicU64::new(0);

fn now_ns() -> u64 {
    ax_hal::time::monotonic_time().as_nanos() as u64
}

/// 当前线程的累计 CPU 运行时间（ns），由调度器记账并含在跑残差。
///
/// 返回 `None` 表示调度器此刻给不出快照；调用方必须回落到墙钟口径，
/// 不能把「拿不到」当成 0 使用。
fn live_charged_runtime_ns() -> Option<u64> {
    let handle = scheduler::thread::current::current_thread_handle().ok()?;
    Some(handle.runtime().ok()?.charged_runtime_ns())
}

/// JOB_BEGIN：未注册线程拒绝；同一 tid 的重复 begin 拒绝（上一 job 未 END）。
pub fn job_begin(tid: u64) -> Result<(), AbiError> {
    // 画像必须在注册表里：未注册线程不允许开 job。
    registry::profile_of(tid).ok_or(AbiError::NotRegistered)?;
    // 在拿 JOBS 锁之前采样，避免在自旋锁内调用调度器接口。
    let begin_runtime_ns = live_charged_runtime_ns().unwrap_or(0);
    let begin_ns = now_ns();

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
                begin_runtime_ns: 0,
            })
        }
    };
    slot.begin_ns = begin_ns;
    slot.begin_runtime_ns = begin_runtime_ns;
    Ok(())
}

/// JOB_END：执行量差值 → 过载检测上报 → 序号推进。
/// 返回本次执行量（ns），供测试断言计账正确。
///
/// 执行量口径：优先 `end.charged_runtime_ns - begin.charged_runtime_ns`
/// （线程真实 CPU 时间，不含被抢占的等待）；采样缺席时回落到墙钟差。
pub fn job_end(tid: u64) -> Result<u64, AbiError> {
    let profile = registry::profile_of(tid).ok_or(AbiError::NotRegistered)?;
    let (begin_ns, begin_runtime_ns) = {
        let mut jobs = JOBS.lock();
        let slot = jobs
            .iter_mut()
            .find(|slot| slot.as_ref().is_some_and(|s| s.tid == tid && s.begin_ns != 0))
            .ok_or(AbiError::NoActiveJob)?;
        let slot = slot.as_mut().expect("checked some");
        let begins = (slot.begin_ns, slot.begin_runtime_ns);
        slot.begin_ns = 0;
        slot.begin_runtime_ns = 0;
        slot.seq += 1;
        begins
    };

    let end_runtime_ns = live_charged_runtime_ns();
    let end_ns = now_ns();
    let wall_ns = end_ns.saturating_sub(begin_ns);
    let cpu_ns = match end_runtime_ns {
        Some(end) if begin_runtime_ns != 0 && end >= begin_runtime_ns => {
            Some(end - begin_runtime_ns)
        }
        _ => None,
    };
    let (elapsed, cpu_caliber) = match cpu_ns {
        Some(cpu) => (cpu, true),
        None => (wall_ns, false),
    };
    if cpu_caliber {
        JOBS_CPU_CALIBER.fetch_add(1, Ordering::Relaxed);
    } else {
        JOBS_WALL_FALLBACK.fetch_add(1, Ordering::Relaxed);
    }

    // 过载判定用双条件（lcr，2026-11-29）：
    // - 只用 CPU 时间不可靠：EDF/CBS 会在线程超出预算时把它限流，两次采样
    //   之间可能把「可运行但没在跑」的排队时间也算进来（实测墙钟窗口
    //   8.26 ms 被记成 13.25 ms），单靠它会把低负载 job 误判成过载。
    // - 只用墙钟也不可靠：被抢占时墙钟天然偏大。
    // 因此要求「墙钟超预算」且「CPU 时间至少到预算 80%」同时成立；
    // CPU 采样失败时退回纯墙钟判定，保证行为可解释（口径覆盖率仍可查）。
    let wall_over = wall_ns > profile.runtime_hi_ns;
    let cpu_reached = match cpu_ns {
        Some(cpu) => cpu.saturating_mul(10) >= profile.runtime_hi_ns.saturating_mul(8),
        None => true,
    };
    let over = wall_over && cpu_reached;
    if wall_over && !cpu_reached {
        JOBS_OVER_SUPPRESSED.fetch_add(1, Ordering::Relaxed);
    }
    if over {
        JOBS_OVER_BUDGET.fetch_add(1, Ordering::Relaxed);
    }
    JOBS_COMPLETED.fetch_add(1, Ordering::Relaxed);
    mode::report_job_end(wall_ns, profile.runtime_hi_ns, over, tid);
    Ok(elapsed)
}

/// Drop the registration's private job state. An unfinished job has no end
/// sample and must not be added to the global completed-job counters.
pub(super) fn release(tid: u64) {
    let mut jobs = JOBS.lock();
    if let Some(slot) = jobs
        .iter_mut()
        .find(|slot| slot.as_ref().is_some_and(|job| job.tid == tid))
    {
        *slot = None;
    }
}

/// 查询当前注册期的已完成 job 序号（P3 e2e 与数据分析用）。
#[allow(dead_code)]
pub fn seq_of(tid: u64) -> u64 {
    JOBS.lock()
        .iter()
        .flatten()
        .find(|slot| slot.tid == tid)
        .map(|slot| slot.seq)
        .unwrap_or(0)
}
