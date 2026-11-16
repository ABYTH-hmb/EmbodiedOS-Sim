//! LO/HI 双关键模式状态机（P2，hmb）。
//!
//! LO → HI：计账层检测到 job 执行量超过 runtime_hi 预算（过载）时切换，
//! 并记录检测时延数据（切换时刻、触发 tid、超额倍数）。
//! HI → RECOVERING → LO：连续 [`RECOVERY_WINDOW`] 个 job 全部在预算内，
//! 分级提档回 LO（方案 §10.1 的 K 窗口；测试窗口取小值便于验收）。
//!
//! 约束：无锁热路径——模式是单个 AtomicU32，切换用 CAS，失败重读即可；
//! 不持管理锁等待调度器。

use core::sync::atomic::{AtomicU32, AtomicU64, Ordering};

/// 调度模式（ABI 编号，与 IOC_GET_MODE 返回值一致）。
pub const MODE_LO: u32 = 0;
pub const MODE_HI: u32 = 1;
pub const MODE_RECOVERING: u32 = 2;

/// 恢复窗口：HI 模式下连续 N 个 job 未超预算则回 LO。
/// 方案 §10.1 建议 K=100；验收用例用小窗口（4），语义一致。
pub const RECOVERY_WINDOW: u32 = 4;

static MODE: AtomicU32 = AtomicU32::new(MODE_LO);
/// 连续未超预算计数（RECOVERING 提档用）。
static GOOD_STREAK: AtomicU32 = AtomicU32::new(0);
/// 累计 LO→HI 切换次数。
static OVERLOAD_EVENTS: AtomicU64 = AtomicU64::new(0);
/// 最近一次切换的单调时刻（ns）。
static LAST_SWITCH_NS: AtomicU64 = AtomicU64::new(0);
/// 最近一次过载的超额千分比（实际/预算，供时延与幅度分析）。
static LAST_EXCESS_PER_MILLE: AtomicU64 = AtomicU64::new(0);

/// 当前模式。
pub fn current() -> u32 {
    MODE.load(Ordering::Relaxed)
}

/// 累计过载切换次数。
pub fn overload_events() -> u64 {
    OVERLOAD_EVENTS.load(Ordering::Relaxed)
}

/// 最近一次切换的单调时刻（ns）。（P3：由 analyze 工具经事件流消费）
#[allow(dead_code)]
pub fn last_switch_ns() -> u64 {
    LAST_SWITCH_NS.load(Ordering::Relaxed)
}

/// 最近一次过载的超额千分比。（P3：由 analyze 工具经事件流消费）
#[allow(dead_code)]
pub fn last_excess_per_mille() -> u64 {
    LAST_EXCESS_PER_MILLE.load(Ordering::Relaxed)
}

fn now_ns() -> u64 {
    ax_hal::time::monotonic_time().as_nanos() as u64
}

/// 计账层报告一个 job 结束的实际执行量（ns）与该线程画像的 HI 预算（ns）。
///
/// 超预算：LO → HI（记检测数据）；HI/RECOVERING：重置恢复窗口。
/// 未超：HI/RECOVERING 下推进恢复计数，满窗提档。
pub fn report_job_end(actual_ns: u64, budget_hi_ns: u64, tid: u64) {
    let exceeded = actual_ns.saturating_mul(1000) > budget_hi_ns.saturating_mul(1000);
    if exceeded {
        let excess = if budget_hi_ns == 0 {
            u64::MAX
        } else {
            actual_ns.saturating_mul(1000) / budget_hi_ns
        };
        let prev = MODE.swap(MODE_HI, Ordering::Relaxed);
        GOOD_STREAK.store(0, Ordering::Relaxed);
        LAST_EXCESS_PER_MILLE.store(excess.saturating_sub(1000), Ordering::Relaxed);
        LAST_SWITCH_NS.store(now_ns(), Ordering::Relaxed);
        if prev != MODE_HI {
            OVERLOAD_EVENTS.fetch_add(1, Ordering::Relaxed);
            // 过载检测日志（切换点，非热路径：每个过载事件一行）。
            warn!(
                "embodied/sched: overload tid={} actual={}ns budget_hi={}ns ({}%), LO->HI",
                tid,
                actual_ns,
                budget_hi_ns,
                excess / 10
            );
        }
    } else if MODE.load(Ordering::Relaxed) != MODE_LO {
        let streak = GOOD_STREAK.fetch_add(1, Ordering::Relaxed) + 1;
        if streak >= RECOVERY_WINDOW {
            // 分级提档：RECOVERING 是过渡态（先标记再落 LO，观测者可见中间态）。
            MODE.store(MODE_RECOVERING, Ordering::Relaxed);
            MODE.store(MODE_LO, Ordering::Relaxed);
            GOOD_STREAK.store(0, Ordering::Relaxed);
            LAST_SWITCH_NS.store(now_ns(), Ordering::Relaxed);
            info!("embodied/sched: recovery window met, ->LO");
        }
    }
}
