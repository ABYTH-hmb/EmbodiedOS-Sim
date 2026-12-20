//! 注册表（P1，hmb）：按调度器线程 id 保存**已准入**的负载画像。
//!
//! 语义边界（方案 §9.1 / §9.2）：
//! - 只允许"当前线程"注册自己，不接受任意 tid（防止提权把别的线程变成 HC）；
//! - HC 类别需要管理员权限（euid == 0）；
//! - 重复注册返回 AlreadyRegistered，重复注销返回 NotRegistered（幂等语义明确：
//!   调用方重试不会产生第二条注册）。
//! - REGISTER/UPDATE 都走 [`super::admission`] 的利用率准入事务：
//!   预占 → 校验 → 提交/回滚，失败不留任何部分状态。
//!
//! 锁粒度：单把自旋锁保护定长表，临界区内**不分配内存、不做模型计算**；
//! 准入判定在注册表锁外完成（两把锁不嵌套，杜绝死锁）。

use core::sync::atomic::{AtomicU64, Ordering};

use ax_runtime::task::sched::SchedulePolicy;

use crate::embodied::abi::{AbiError, EmbProfileV1};
use crate::sync::RawSpinLock;

/// 注册表容量。定长不扩容：容量耗尽优于在锁内分配。
pub const MAX_REGISTRATIONS: usize = 64;

#[derive(Clone, Copy)]
struct Entry {
    tid: u64,
    profile: EmbProfileV1,
    original_policy: SchedulePolicy,
    original_reset_on_fork: bool,
    sensor: Option<SensorWindow>,
    last_write: Option<usize>,
    batch_tail: Option<usize>,
    remaining_pages: usize,
}

const EMPTY: Option<Entry> = None;

/// 已注册线程表（槽位为空 = 未注册）。
static TABLE: RawSpinLock<[Option<Entry>; MAX_REGISTRATIONS]> =
    RawSpinLock::new([EMPTY; MAX_REGISTRATIONS]);

/// 当前在线注册数（供 /dev/embodied 文本面观测）。
static ONLINE: AtomicU64 = AtomicU64::new(0);
/// 累计被拒绝的注册/更新次数（权限/重复/容量/参数/准入）。
static REJECTED: AtomicU64 = AtomicU64::new(0);

/// 当前在线注册数。
pub fn online() -> u64 {
    ONLINE.load(Ordering::Relaxed)
}

/// 累计拒绝次数。
pub fn rejected() -> u64 {
    REJECTED.load(Ordering::Relaxed)
}

/// 注册当前线程。`tid` 必须是调用者自己的调度器线程 id。
pub fn register(
    tid: u64,
    profile: &EmbProfileV1,
    privileged: bool,
    original_reset_on_fork: bool,
) -> Result<(), AbiError> {
    let outcome = register_inner(tid, profile, privileged, original_reset_on_fork);
    if outcome.is_err() {
        REJECTED.fetch_add(1, Ordering::Relaxed);
    }
    outcome
}

fn register_inner(
    tid: u64,
    profile: &EmbProfileV1,
    privileged: bool,
    original_reset_on_fork: bool,
) -> Result<(), AbiError> {
    // 防御性复校验：设备层已校验过，这里保证任何内部调用方也绕不过去。
    profile.validate()?;
    if profile.is_hard_critical() && !privileged {
        return Err(AbiError::PermissionDenied);
    }
    {
        let table = TABLE.lock();
        if table.iter().flatten().any(|entry| entry.tid == tid) {
            return Err(AbiError::AlreadyRegistered);
        }
    }
    // 准入事务（注册表锁外；拒绝时无痕）。
    super::admission::admit(tid, profile)?;
    let original_policy = match super::apply::apply_current(profile) {
        Ok(policy) => policy,
        Err(error) => {
            super::admission::release(tid);
            return Err(error);
        }
    };
    let inserted = insert(tid, profile, original_policy, original_reset_on_fork);
    if inserted.is_err() {
        let _ = super::apply::restore_current(original_policy);
        // 容量耗尽等注册表侧失败：回滚准入台账。
        super::admission::release(tid);
    }
    inserted
}

fn insert(
    tid: u64,
    profile: &EmbProfileV1,
    original_policy: SchedulePolicy,
    original_reset_on_fork: bool,
) -> Result<(), AbiError> {
    let mut table = TABLE.lock();
    let slot = table
        .iter_mut()
        .find(|slot| slot.is_none())
        .ok_or(AbiError::CapacityExhausted)?;
    *slot = Some(Entry {
        tid,
        profile: *profile,
        original_policy,
        original_reset_on_fork,
        sensor: None,
        last_write: None,
        batch_tail: None,
        remaining_pages: 512,
    });
    drop(table);
    diag_register(tid,profile.task_class);
    ONLINE.fetch_add(1, Ordering::Relaxed);
    Ok(())
}

/// 周期边界重准入（UPDATE ioctl）：新画像校验 → 权限 → 准入事务（失败回滚到旧画像）。
pub fn update_profile(
    tid: u64,
    new_profile: &EmbProfileV1,
    privileged: bool,
) -> Result<(), AbiError> {
    let outcome = update_inner(tid, new_profile, privileged);
    if outcome.is_err() {
        REJECTED.fetch_add(1, Ordering::Relaxed);
    }
    outcome
}

fn update_inner(tid: u64, new_profile: &EmbProfileV1, privileged: bool) -> Result<(), AbiError> {
    new_profile.validate()?;
    if new_profile.is_hard_critical() && !privileged {
        return Err(AbiError::PermissionDenied);
    }
    let old_profile = {
        let table = TABLE.lock();
        table
            .iter()
            .flatten()
            .find(|entry| entry.tid == tid)
            .map(|entry| entry.profile)
            .ok_or(AbiError::NotRegistered)?
    };
    // 准入事务：旧预算释放 + 新预算预占一步完成，失败回滚台账（画像不动）。
    super::admission::re_admit(tid, &old_profile, new_profile)?;
    if let Err(error) = super::apply::apply_current(new_profile) {
        let rolled_back = super::admission::re_admit(tid, new_profile, &old_profile);
        debug_assert!(
            rolled_back.is_ok(),
            "old admitted profile must remain restorable"
        );
        return Err(error);
    }
    let mut table = TABLE.lock();
    let entry = table
        .iter_mut()
        .flatten()
        .find(|entry| entry.tid == tid)
        .expect("checked just above");
    entry.profile = *new_profile;
    entry.sensor = None;
    entry.last_write = None;
    entry.batch_tail = None;
    Ok(())
}

/// 注销当前线程。未注册返回 NotRegistered（调用方可据此区分"重复注销"）。
pub fn unregister(tid: u64) -> Result<bool, AbiError> {
    let (original_policy, original_reset_on_fork) = {
        let table = TABLE.lock();
        table
            .iter()
            .flatten()
            .find(|entry| entry.tid == tid)
            .map(|entry| (entry.original_policy, entry.original_reset_on_fork))
            .ok_or(AbiError::NotRegistered)?
    };
    super::apply::restore_current(original_policy)?;
    let mut table = TABLE.lock();
    let entry = table
        .iter_mut()
        .find(|slot| slot.as_ref().is_some_and(|entry| entry.tid == tid))
        .ok_or(AbiError::NotRegistered)?;
    super::accounting::release(tid);
    *entry = None;
    drop(table);
    super::admission::release(tid);
    ONLINE.fetch_sub(1, Ordering::Relaxed);
    diag_release(tid);
    Ok(original_reset_on_fork)
}

/// 查询某线程的画像（计账/调度决策与测试使用）。
pub fn profile_of(tid: u64) -> Option<EmbProfileV1> {
    TABLE
        .lock()
        .iter()
        .flatten()
        .find(|entry| entry.tid == tid)
        .map(|entry| entry.profile)
}

/// Whether ordinary scheduler syscalls must be rejected for this managed thread.
pub fn is_managed(tid: u64) -> bool {
    TABLE.lock().iter().flatten().any(|entry| entry.tid == tid)
}

/// 清空某线程的注册（进程退出路径调用；未注册时静默返回）。
///
/// 与 `unregister` 的区别：退出清理不产生错误、不计入拒绝统计。
pub fn forget(tid: u64) {
    diag_release(tid);
    let mut table = TABLE.lock();
    if let Some(slot) = table
        .iter_mut()
        .find(|slot| slot.as_ref().is_some_and(|entry| entry.tid == tid))
    {
        super::accounting::release(tid);
        *slot = None;
        drop(table);
        super::admission::release(tid);
        ONLINE.fetch_sub(1, Ordering::Relaxed);
    }
}

// A successful managed sensor import opens an observation window for this reservation.
// It never grants CPU time, changes admission, or supplies a freshness verdict.
#[derive(Clone, Copy)]
struct SensorWindow {
    start: u64,
    cpu: usize,
    budget: Option<crate::embodied::abi::EmbJobBudget>,
    trace: [u64; 8],
}

/// Diagnostic totals only. Entry state is protected by TABLE, not these counters.
pub(crate) struct SensorStats {
    pub(crate) imports: AtomicU64,
    pub(crate) frames: AtomicU64,
    pub(crate) samples: AtomicU64,
    pub(crate) cpu_ns: AtomicU64,
    pub(crate) wall_ns: AtomicU64,
    pub(crate) cbs: AtomicU64,
    pub(crate) cpu_changes: AtomicU64,
    pub(crate) eligible: AtomicU64,
    pub(crate) already: AtomicU64,
    pub(crate) skipped: AtomicU64,
    pub(crate) restored: AtomicU64,
    pub(crate) relocated: AtomicU64,
    pub(crate) primary: AtomicU64,
    pub(crate) futex_calls: AtomicU64,
    pub(crate) futex_ns: AtomicU64,
    pub(crate) vm_calls: AtomicU64,
    pub(crate) vm_ns: AtomicU64,
    pub(crate) clock_calls: AtomicU64,
    pub(crate) clock_ns: AtomicU64,
    pub(crate) other_calls: AtomicU64,
    pub(crate) other_ns: AtomicU64,

    pub(crate) secondary: AtomicU64,
    pub(crate) failures: AtomicU64,
    pub(crate) slow_frames: AtomicU64,
}

pub(crate) static SENSOR: SensorStats = SensorStats {
    imports: AtomicU64::new(0),
    frames: AtomicU64::new(0),
    samples: AtomicU64::new(0),
    cpu_ns: AtomicU64::new(0),
    wall_ns: AtomicU64::new(0),
    cbs: AtomicU64::new(0),
    cpu_changes: AtomicU64::new(0),
    eligible: AtomicU64::new(0),
    already: AtomicU64::new(0),
    skipped: AtomicU64::new(0),
    restored: AtomicU64::new(0),
    relocated: AtomicU64::new(0),
    primary: AtomicU64::new(0),
    futex_calls: AtomicU64::new(0),
    futex_ns: AtomicU64::new(0),
    vm_calls: AtomicU64::new(0),
    vm_ns: AtomicU64::new(0),
    clock_calls: AtomicU64::new(0),
    clock_ns: AtomicU64::new(0),
    other_calls: AtomicU64::new(0),
    other_ns: AtomicU64::new(0),

    secondary: AtomicU64::new(0),
    failures: AtomicU64::new(0),
    slow_frames: AtomicU64::new(0),
};

/// Sample the scheduler before acquiring TABLE. A new import supersedes an
/// abandoned window. Re-registration and profile changes cannot inherit one.
pub(crate) fn begin_sensor(tid: u64, class: u32) {
    use crate::embodied::abi::TASK_CLASS_SC;

    if ax_runtime::hal::cpu_num() < 2 || class != TASK_CLASS_SC {
        return;
    }
    let window = SensorWindow {
        start: ax_runtime::hal::time::monotonic_time_nanos(),
        cpu: ax_runtime::hal::percpu::this_cpu_id(),
        budget: super::apply::current_job_budget().ok(),
        trace: [0; 8],
    };
    let mut table = TABLE.lock();
    if let Some(entry) = table
        .iter_mut()
        .flatten()
        .find(|e| e.tid == tid && e.profile.task_class == TASK_CLASS_SC)
    {
        entry.sensor = Some(window);
        probe_slot(tid).store(tid, Ordering::Relaxed);
        SENSOR.imports.fetch_add(1, Ordering::Relaxed);
    }
}

/// Endpoints may match even after a migration. The endpoint counter is a
/// lower bound, not a count of scheduler migrations. Measure rejected frames too.
pub(crate) fn end_sensor(tid: u64, checked: u64) {
    if ax_runtime::hal::cpu_num() < 2 {
        return;
    }
    let window = TABLE
        .lock()
        .iter_mut()
        .flatten()
        .find(|e| e.tid == tid)
        .and_then(|e| e.sensor.take());
    let Some(window) = window else {
        return;
    };
    let elapsed = checked.saturating_sub(window.start);
    let _ = probe_slot(tid).compare_exchange(tid, 0, Ordering::Relaxed, Ordering::Relaxed);
    for (n,slot) in ACTIVE.iter().enumerate() {
        if slot.load(Ordering::Relaxed)==tid {
            DIAG[n][13].store(DIAG[n][1].load(Ordering::Relaxed),Ordering::Relaxed);
        }
    }
    SENSOR.frames.fetch_add(1, Ordering::Relaxed);
    SENSOR
        .futex_calls
        .fetch_add(window.trace[0], Ordering::Relaxed);
    SENSOR
        .futex_ns
        .fetch_add(window.trace[1], Ordering::Relaxed);
    SENSOR
        .vm_calls
        .fetch_add(window.trace[2], Ordering::Relaxed);
    SENSOR.vm_ns.fetch_add(window.trace[3], Ordering::Relaxed);
    SENSOR
        .clock_calls
        .fetch_add(window.trace[4], Ordering::Relaxed);
    SENSOR
        .clock_ns
        .fetch_add(window.trace[5], Ordering::Relaxed);
    SENSOR
        .other_calls
        .fetch_add(window.trace[6], Ordering::Relaxed);
    SENSOR
        .other_ns
        .fetch_add(window.trace[7], Ordering::Relaxed);

    if window.cpu == 1 {
        SENSOR.secondary.fetch_add(1, Ordering::Relaxed);
    } else if window.cpu == 0 {
        SENSOR.primary.fetch_add(1, Ordering::Relaxed);
    }
    SENSOR.wall_ns.fetch_add(elapsed, Ordering::Relaxed);
    if elapsed > crate::embodied::abi::VISION_MAX_AGE_NS {
        SENSOR.slow_frames.fetch_add(1, Ordering::Relaxed);
    }
    if window.cpu != ax_runtime::hal::percpu::this_cpu_id() {
        SENSOR.cpu_changes.fetch_add(1, Ordering::Relaxed);
    }
    if let (Some(before), Ok(after)) = (window.budget, super::apply::current_job_budget())
        && let Some(cpu) = after.charged_cpu_ns.checked_sub(before.charged_cpu_ns)
        && let Some(cbs) = after.cbs_exhaustions.checked_sub(before.cbs_exhaustions)
    {
        SENSOR.samples.fetch_add(1, Ordering::Relaxed);
        SENSOR.cpu_ns.fetch_add(cpu, Ordering::Relaxed);
        SENSOR.cbs.fetch_add(cbs, Ordering::Relaxed);
    }
}

// This cache is only a negative filter for syscall tracing. Aliases may miss
// samples but cannot attribute work to another thread: TABLE owns that check.
static PROBES: [AtomicU64; MAX_REGISTRATIONS] = [const { AtomicU64::new(0) }; MAX_REGISTRATIONS];

fn probe_slot(tid: u64) -> &'static AtomicU64 {
    &PROBES[tid as usize % MAX_REGISTRATIONS]
}

/// Syscall dispatch timestamps include time blocked and time preempted.
#[inline]
pub(crate) fn probe_start(tid: u64) -> Option<u64> {
    (tid != 0 && probe_slot(tid).load(Ordering::Relaxed) == tid)
        .then(ax_runtime::hal::time::monotonic_time_nanos)
}

/// Only complete calls contained in a single managed frame enter the totals.
pub(crate) fn probe_finish(tid: u64, start: u64, group: usize) {
    let end = ax_runtime::hal::time::monotonic_time_nanos();
    let mut table = TABLE.lock();
    if let Some(window) = table
        .iter_mut()
        .flatten()
        .find(|e| e.tid == tid)
        .and_then(|e| e.sensor.as_mut())
        && window.start <= start
        && group < 4
    {
        window.trace[2 * group] += 1;
        window.trace[2 * group + 1] += end.saturating_sub(start);
    }
}

// Diagnostic only. Reserve four non-reusable records to see cold vs warm
// sensor costs. Each has one producer. No scheduler state is modified.
static DIAG_NEXT: AtomicU64 = AtomicU64::new(0);
static ACTIVE: [AtomicU64; 4] = [const {AtomicU64::new(0)}; 4];
pub(crate) static DIAG: [[AtomicU64; 16]; 4] =
    [const { [const {AtomicU64::new(0)}; 16] }; 4];

fn diag_register(tid: u64, task_class: u32) {
    if task_class != crate::embodied::abi::TASK_CLASS_SC || tid == 0 {return;}
    READ_AHEAD[tid as usize % MAX_REGISTRATIONS].store(tid,Ordering::Relaxed);
    let n = DIAG_NEXT.fetch_add(1, Ordering::Relaxed) as usize;
    if n < 4 {
        DIAG[n][0].store(crate::task::current_user_task().as_thread().user_tid().get() as u64, Ordering::Relaxed);
        ACTIVE[n].store(tid, Ordering::Release);
    }
}
fn diag_release(tid: u64) {
    let _=READ_AHEAD[tid as usize % MAX_REGISTRATIONS].compare_exchange(tid,0,Ordering::Relaxed,Ordering::Relaxed);
    for slot in &ACTIVE {
        let _ = slot.compare_exchange(tid,0,Ordering::AcqRel,Ordering::Relaxed);
    }
}

#[inline]
pub(crate) fn diag_start(tid: u64) -> Option<(usize,u64,u64,u64)> {
    if tid == 0 {return None;}
    let i = ACTIVE.iter().position(|v| v.load(Ordering::Relaxed)==tid)?;
    let budget=super::apply::current_job_budget().ok()?;
    Some((i,ax_runtime::hal::time::monotonic_time_nanos(), budget.charged_cpu_ns, budget.cbs_exhaustions))
}
pub(crate) fn diag_finish(sample: Option<(usize,u64,u64,u64)>, group:usize) {
    let Some((i,t,cpu,overruns))=sample else {return};
    let wall=ax_runtime::hal::time::monotonic_time_nanos().saturating_sub(t);
    let Ok(b)=super::apply::current_job_budget() else {return};
    if group == 0 {
        let waits = b.cbs_exhaustions.saturating_sub(overruns);
        PF_THROTTLES.fetch_add(waits, Ordering::Relaxed);
        DIAG[i][14].fetch_add(waits, Ordering::Relaxed);
        DIAG[i][15].fetch_max(wall, Ordering::Relaxed);
    }
    let r=&DIAG[i];
    let j=1+3*group;
    r[j].fetch_add(1,Ordering::Relaxed);
    r[j+1].fetch_add(wall,Ordering::Relaxed);
    r[j+2].fetch_add(b.charged_cpu_ns.saturating_sub(cpu),Ordering::Relaxed);

}

pub(crate) const SENSOR_BATCH: usize = 15;
pub(crate) static PF_LARGE: AtomicU64 = AtomicU64::new(0);
pub(crate) static PF_WRITES: AtomicU64 = AtomicU64::new(0);
pub(crate) static PF_ADJ: AtomicU64 = AtomicU64::new(0);
pub(crate) static PF_MAPS: AtomicU64 = AtomicU64::new(0);
pub(crate) static PF_PAGES: AtomicU64 = AtomicU64::new(0);
pub(crate) static PF_THROTTLES: AtomicU64 = AtomicU64::new(0);
pub(crate) static PF_CONTINUED: AtomicU64 = AtomicU64::new(0);
pub(crate) static PF_ERRORS: AtomicU64 = AtomicU64::new(0);
static READ_AHEAD: [AtomicU64; MAX_REGISTRATIONS] = [const {AtomicU64::new(0)}; MAX_REGISTRATIONS];

/// Cache is a cheap negative filter only. Validate the active registration
/// and its quota under TABLE, then release TABLE before touching the MM.
pub(crate) fn sensor_write_fault(tid: u64, page: usize) -> Option<usize> {
    use ax_memory_addr::PAGE_SIZE_4K;
    if READ_AHEAD[tid as usize % MAX_REGISTRATIONS].load(Ordering::Relaxed)!=tid || tid==0 {
        return None;
    }
    let mut table=TABLE.lock();
    let Some(entry)=table.iter_mut().flatten().find(|e| e.tid==tid && e.profile.task_class==crate::embodied::abi::TASK_CLASS_SC) else {
        return None;
    };
    PF_WRITES.fetch_add(1,Ordering::Relaxed);
    let previous=entry.last_write.replace(page);
    // Prepared pages do not fault. Only the first write fault immediately
    // past a successfully populated run may continue that run.
    let continued = entry.batch_tail.take().and_then(|p| p.checked_add(PAGE_SIZE_4K)) == Some(page);
    let adjacent = previous.and_then(|p| p.checked_add(PAGE_SIZE_4K)) == Some(page);
    if !(adjacent || continued) || entry.remaining_pages == 0 {
        return None;
    }
    if continued {
        PF_CONTINUED.fetch_add(1, Ordering::Relaxed);
    }
    // Keep the original short run for a new stream. Only grow the
    // window after it crossed a full mapped region. Bound each reservation.
    let count = entry.remaining_pages.min(if continued { SENSOR_BATCH } else { 7 });
    entry.remaining_pages -= count;
    drop(table);
    PF_ADJ.fetch_add(1,Ordering::Relaxed);
    (ax_alloc::global_allocator().available_bytes()>ax_runtime::hal::mem::total_ram_size()/4).then_some(count)
}
pub(crate) fn sensor_map_result(pages:usize) {
    if pages==0 {
        PF_ERRORS.fetch_add(1,Ordering::Relaxed);
    } else {
        if pages > 7 {
            PF_LARGE.fetch_add(1, Ordering::Relaxed);
        }
        PF_MAPS.fetch_add(1,Ordering::Relaxed);
        PF_PAGES.fetch_add(pages as u64,Ordering::Relaxed);
    }
}

/// Called after releasing the MM lock. Never infer success from the request.
pub(crate) fn sensor_batch_complete(tid: u64, page: usize, pages: usize) {
    use ax_memory_addr::PAGE_SIZE_4K;
    if pages == 0 || pages > SENSOR_BATCH {
        return;
    }
    let mut table = TABLE.lock();
    if let Some(entry) = table.iter_mut().flatten().find(|e| e.tid == tid
        && e.profile.task_class == crate::embodied::abi::TASK_CLASS_SC
        && e.last_write == Some(page))
    {
        entry.batch_tail = page.checked_add(pages * PAGE_SIZE_4K);
    }
}
