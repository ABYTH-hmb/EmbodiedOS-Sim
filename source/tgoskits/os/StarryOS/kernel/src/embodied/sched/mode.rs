//! LO/HI 双关键模式状态机（P2，hmb）。
//!
//! LO → HI：计账层检测到 job 执行量超过 runtime_hi 预算（过载）时切换，
//! 并记录检测/切换时延（过载发生 → 被检测到 → 模式生效）。
//! HI → RECOVERING → LO：**分级提档**，每级连续 [`RECOVERY_WINDOW`] 个 job
//! 全部在预算内才升一级（方案 §10.1 的 K 窗口；测试窗口取小值便于验收）。
//! RECOVERING 是真实存在的中间态，不是瞬间路过的标签：系统在半恢复期仍
//! 保留降级策略（由 manager 联动读取 `current()` 决定），只有第二级窗口
//! 满足才彻底回 LO。
//!
//! 三元时延（供 analyze 工具与报告"检测/切换/恢复"章节直接取用）：
//! - `detect_latency_ns`：预算被突破 → 作业边界检测到的滞后（= 实际 - 预算）；
//! - `switch_latency_ns`：检测到 → 模式原子切换完成；
//! - `recovery_latency_ns`：最近一次进入 HI → 回到 LO 的总时长。
//!
//! 约束：无锁热路径——模式是单个 AtomicU32，切换用 swap，失败重读即可；
//! 不持管理锁等待调度器。

use core::sync::atomic::{AtomicU32, AtomicU64, Ordering};

/// 调度模式（ABI 编号，与 IOC_GET_MODE 返回值一致）。
pub const MODE_LO: u32 = 0;
pub const MODE_HI: u32 = 1;
pub const MODE_RECOVERING: u32 = 2;

/// 每级恢复窗口：HI --W--> RECOVERING --W--> LO。
/// 方案 §10.1 建议 K=100；验收用例用小窗口（4），语义一致。
pub const RECOVERY_WINDOW: u32 = 4;

static MODE: AtomicU32 = AtomicU32::new(MODE_LO);
/// 当前等级的连续未超预算计数（分级提档用）。
static GOOD_STREAK: AtomicU32 = AtomicU32::new(0);
/// 累计 LO→HI 切换次数。
static OVERLOAD_EVENTS: AtomicU64 = AtomicU64::new(0);
/// 最近一次进入 HI 的时刻（ns），恢复时延的起点。
static HI_ENTER_NS: AtomicU64 = AtomicU64::new(0);
/// 最近一次模式实际变化的时刻（ns）。
static LAST_SWITCH_NS: AtomicU64 = AtomicU64::new(0);
/// 最近一次过载的超额千分比（实际/预算 - 1000）。
static LAST_EXCESS_PER_MILLE: AtomicU64 = AtomicU64::new(0);
/// 最近一次过载的检测滞后（ns）。
static DETECT_LATENCY_NS: AtomicU64 = AtomicU64::new(0);
/// 最近一次模式切换的耗时（ns）。
static SWITCH_LATENCY_NS: AtomicU64 = AtomicU64::new(0);
/// 最近一次完整恢复的耗时（ns）。
static RECOVERY_LATENCY_NS: AtomicU64 = AtomicU64::new(0);

/// 当前模式。
pub fn current() -> u32 {
    MODE.load(Ordering::Relaxed)
}

/// 累计过载切换次数。
pub fn overload_events() -> u64 {
    OVERLOAD_EVENTS.load(Ordering::Relaxed)
}

/// 当前等级的恢复进度（连续未超预算的 job 数）。
pub fn streak() -> u32 {
    GOOD_STREAK.load(Ordering::Relaxed)
}

/// 最近一次模式实际变化的时刻（ns）。
pub fn last_switch_ns() -> u64 {
    LAST_SWITCH_NS.load(Ordering::Relaxed)
}

/// 最近一次过载的超额千分比。
pub fn last_excess_per_mille() -> u64 {
    LAST_EXCESS_PER_MILLE.load(Ordering::Relaxed)
}

/// 最近一次过载的检测滞后（ns）。
pub fn detect_latency_ns() -> u64 {
    DETECT_LATENCY_NS.load(Ordering::Relaxed)
}

/// 最近一次模式切换耗时（ns）。
pub fn switch_latency_ns() -> u64 {
    SWITCH_LATENCY_NS.load(Ordering::Relaxed)
}

/// 最近一次完整恢复（HI → LO）的耗时（ns）。
pub fn recovery_latency_ns() -> u64 {
    RECOVERY_LATENCY_NS.load(Ordering::Relaxed)
}

fn now_ns() -> u64 {
    ax_hal::time::monotonic_time().as_nanos() as u64
}

/// 计账层报告一个 job 结束的墙钟窗口（ns）、该线程画像的 HI 预算（ns），
/// 以及计账层按双条件（墙钟超预算 且 CPU 时间到预算 80%）给出的过载判定。
///
/// `over == true`：任何模式都回 HI，重置恢复窗口并刷新三元时延的输入。
/// 未超：HI 下满窗进 RECOVERING，RECOVERING 下满窗回 LO（分级提档）。
pub fn report_job_end(actual_ns: u64, budget_hi_ns: u64, over: bool, tid: u64) {
    // 过载与否由计账层判定（双条件），本函数只负责状态迁移与时延记账。
    let exceeded = over;
    if exceeded {
        // 检测滞后 = 预算被突破到作业边界被发现的时间。
        let detect = actual_ns.saturating_sub(budget_hi_ns);
        let excess = if budget_hi_ns == 0 {
            u64::MAX
        } else {
            actual_ns.saturating_mul(1000) / budget_hi_ns
        };
        let t_detect = now_ns();
        let prev = MODE.swap(MODE_HI, Ordering::Relaxed);
        let t_switched = now_ns();
        GOOD_STREAK.store(0, Ordering::Relaxed);
        LAST_EXCESS_PER_MILLE.store(excess.saturating_sub(1000), Ordering::Relaxed);
        DETECT_LATENCY_NS.store(detect, Ordering::Relaxed);
        SWITCH_LATENCY_NS.store(t_switched.saturating_sub(t_detect), Ordering::Relaxed);
        // 每次过载都刷新进入时刻：恢复时延从"最近一次过载"起算。
        HI_ENTER_NS.store(t_detect, Ordering::Relaxed);
        if prev != MODE_HI {
            OVERLOAD_EVENTS.fetch_add(1, Ordering::Relaxed);
            LAST_SWITCH_NS.store(t_switched, Ordering::Relaxed);
            // 过载检测日志（切换点，非热路径：每个过载事件一行）。
            warn!(
                "embodied/sched: overload tid={} actual={}ns budget_hi={}ns ({}%), {}->HI detect_lag={}ns",
                tid,
                actual_ns,
                budget_hi_ns,
                excess / 10,
                if prev == MODE_RECOVERING { "RECOVERING" } else { "LO" },
                detect
            );
        }
    } else if MODE.load(Ordering::Relaxed) != MODE_LO {
        let streak = GOOD_STREAK.fetch_add(1, Ordering::Relaxed) + 1;
        if streak >= RECOVERY_WINDOW {
            let t = now_ns();
            let cur = MODE.load(Ordering::Relaxed);
            if cur == MODE_HI {
                // 第一级：HI -> RECOVERING（半恢复，降级策略仍在生效）。
                MODE.store(MODE_RECOVERING, Ordering::Relaxed);
                GOOD_STREAK.store(0, Ordering::Relaxed);
                LAST_SWITCH_NS.store(t, Ordering::Relaxed);
                info!(
                    "embodied/sched: recovery window 1/2 met, HI->RECOVERING ({} ns since overload)",
                    t.saturating_sub(HI_ENTER_NS.load(Ordering::Relaxed))
                );
            } else {
                // 第二级：RECOVERING -> LO（彻底恢复，记录恢复总时延）。
                MODE.store(MODE_LO, Ordering::Relaxed);
                GOOD_STREAK.store(0, Ordering::Relaxed);
                let total = t.saturating_sub(HI_ENTER_NS.load(Ordering::Relaxed));
                RECOVERY_LATENCY_NS.store(total, Ordering::Relaxed);
                LAST_SWITCH_NS.store(t, Ordering::Relaxed);
                info!(
                    "embodied/sched: recovery window 2/2 met, RECOVERING->LO ({} ns total)",
                    total
                );
            }
        }
    }
}
