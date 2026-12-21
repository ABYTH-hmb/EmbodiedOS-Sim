//! `/dev/embodied` 字符设备（比赛增量，上游无此节点）。
//!
//! 控制面入口：guest 通过 ioctl 下发命令、读文本观测计数。
//! 数据面（受管缓冲）：`BUF_CREATE` 在配额内分配内核页，用户态用
//! `mmap(fd, offset=handle)` 走 [`DeviceOps::mmap`] 直接映射这些页（零拷贝），
//! 页与配额在最后一个引用（台账槽位或任一映射）消失时统一回收。
//!
//! 设计参照：上游 `kpu.rs`（feature 门控的加速器设备）与本目录其他字符设备的
//! DeviceOps 实现风格；DeviceId 沿用主设备号 240（kpu 为 240:1，本设备 240:2）。

use alloc::{format, sync::Arc};
use core::any::Any;
use core::sync::atomic::{AtomicU64, Ordering};

static FRESH_FRAME_ACCEPTS: AtomicU64 = AtomicU64::new(0);
static FRESH_FRAME_REJECTS: AtomicU64 = AtomicU64::new(0);

use axfs_ng_vfs::{DeviceId, NodeFlags, NodeType, VfsError, VfsResult};

use crate::{
    embodied::{
        self,
        abi,
        accel,
        buffer,
        sched::{accounting, admission, mode, registry},
    },
    mm::{VmMutPtr, VmPtr},
    pseudofs::{Device, DeviceMmap, DeviceOps, DirMapping, SimpleFs},
    task::UserTaskRef,
};

/// /dev/embodied 的设备号（主 240，次 2；240 系列保留给本项目的设备）。
pub const EMBODIED_DEVICE_ID: DeviceId = DeviceId::new(240, 2);

/// 在 /dev 下注册 embodied 节点。由 pseudofs/dev/mod.rs 的 builder() 调用。
///
/// 注册即子系统上电：先跑 [`crate::embodied::init`]，再对空快照做一次 ABI 自检，
/// 自检通过才挂节点。feature 开时串口应出现 `embodied: devfs ready` 一行，
/// feature 关时整段代码不编译——这也是 G0「feature 开关无回归」的启动侧证据。
pub fn register(root: &mut DirMapping, fs: Arc<SimpleFs>) {
    crate::embodied::init();
    match crate::embodied::snapshot().validate() {
        Ok(()) => info!(
            "embodied: devfs ready, ABI v{} ({}:{}), max_submit={} bytes",
            abi::EMBODIED_ABI_VERSION,
            EMBODIED_DEVICE_ID.major(),
            EMBODIED_DEVICE_ID.minor(),
            abi::MAX_SUBMISSION_BYTES
        ),
        Err(error) => warn!("embodied: ABI self-check failed at boot: {error:?}"),
    }
    root.add(
        "embodied",
        Device::new(
            fs,
            NodeType::CharacterDevice,
            EMBODIED_DEVICE_ID,
            Arc::new(EmbodiedDev),
        ),
    );
}

/// [`abi::AbiError`] → `VfsError` 映射（统一 errno 语义）。
///
/// 空指针返回 EFAULT(BadAddress)；其余（未对齐 / 地址溢出 / 超限 / 计数矛盾 /
/// 版本不匹配）统一 EINVAL。版本不匹配时 guest 应退出而非重试，故不单独区分。
fn map_abi_error(error: abi::AbiError) -> VfsError {
    match error {
        abi::AbiError::NullArgument => VfsError::BadAddress,
        abi::AbiError::PermissionDenied => VfsError::PermissionDenied,
        abi::AbiError::AlreadyRegistered => VfsError::AlreadyExists,
        abi::AbiError::NotRegistered => VfsError::NotFound,
        abi::AbiError::UnknownHandle => VfsError::NotFound,
        abi::AbiError::UnknownJob => VfsError::NotFound,
        abi::AbiError::AdmissionDenied => VfsError::QuotaExceeded,
        abi::AbiError::CapacityExhausted => VfsError::QuotaExceeded,
        // 上游 EDF/CBS 拒绝这条画像（构造失败或调度器准入失败）。
        abi::AbiError::SchedulerRejected => VfsError::PermissionDenied,
        // 缺 seal 的 memfd 不允许纳入受管（EPERM）。
        abi::AbiError::SealsMissing { .. } => VfsError::PermissionDenied,
        _ => VfsError::InvalidInput,
    }
}

/// 控制面设备：骨架期实现 读文本 / 写计数 / 2 个 ioctl。
pub struct EmbodiedDev;

impl DeviceOps for EmbodiedDev {
    /// 文本观测面：cat /dev/embodied 输出计数快照（调试用，P2 后由 analyze 工具消费）。
    /// 必须按 offset 切片并在越界时返回 0，否则 cat 永远读不到 EOF（会死循环）。
    fn read_at(&self, buf: &mut [u8], offset: u64) -> VfsResult<usize> {
        let info = embodied::snapshot();
        let (grants, finishes, slots) = accel::usage();
        let text = format!(
            "abi_version {}\nsubmissions {}\nsubmission_bytes {}\ncompletions {}\n\
             registered {}\nregistration_rejects {}\n\
             admission_used_per_mille {}\nadmission_denied {}\n\
             mode {}\nmode_streak {}\nmode_switches {}\njobs_completed {}\njobs_over_budget {}\njobs_cpu_caliber {}\njobs_wall_fallback {}\ndetect_latency_ns {}\nswitch_latency_ns {}\nrecovery_latency_ns {}\nlast_switch_ns {}\nlast_excess_per_mille {}\ndegrade_level {}\nablation {}\n\
             buffer_objects {}\nbuffer_quota_rejects {}\n\
             buffer_closing_objects {}\nbuffer_closing_bytes {}\nbuffer_imported_objects {}\nbuffer_job_leases {}\n\
             buffer_used_control {}\nbuffer_used_sensor {}\nbuffer_used_inference {}\nbuffer_used_background {}\n\
             buffer_peak_control {}\nbuffer_peak_sensor {}\nbuffer_peak_inference {}\nbuffer_peak_background {}\n\
             buffer_reject_owner {}\nbuffer_reject_capacity {}\nbuffer_rollbacks {}\n\
             jobs_over_suppressed {}\n\
             accel_terminal {}\naccel_worker_grants {}\naccel_worker_finishes {}\naccel_used_slots {}\nvision_frame_accepts {}\nvision_frame_rejects {}\n\
             smp_sensor_imports {}\nsmp_sensor_frames {}\nsmp_sensor_samples {}\nsmp_sensor_cpu_ns {}\nsmp_sensor_wall_ns {}\nsmp_sensor_cbs {}\nsmp_sensor_cpu_changes {}\nsmp_sensor_eligible {}\nsmp_sensor_already {}\nsmp_sensor_skipped {}\nsmp_sensor_restored {}\nsmp_sensor_relocated {}\nsmp_sensor_primary {}\nsmp_sensor_futex_calls {}\nsmp_sensor_futex_ns {}\nsmp_sensor_vm_calls {}\nsmp_sensor_vm_ns {}\nsmp_sensor_clock_calls {}\nsmp_sensor_clock_ns {}\nsmp_sensor_other_calls {}\nsmp_sensor_other_ns {}\nsmp_sensor_secondary {}\nsmp_sensor_failures {}\nsmp_sensor_slow_frames {}\nsmp_ai_eligible {}\nsmp_ai_local {}\nsmp_ai_moved {}\nsmp_ai_restored {}\nsmp_ai_failed {}\nsc_pf_writes {}\nsc_pf_adj {}\nsc_pf_maps {}\nsc_pf_pages {}\nsc_pf_errors {}\nsc_pf_continued {}\nsc_pf_throttles {}\nsc_pf_large {}\n",
            info.abi_version,
            info.submissions,
            info.submission_bytes,
            info.completions,
            registry::online(),
            registry::rejected(),
            admission::used_per_mille(),
            admission::denied(),
            mode::current(),
            mode::streak(),
            mode::overload_events(),
            accounting::JOBS_COMPLETED.load(core::sync::atomic::Ordering::Relaxed),
            accounting::JOBS_OVER_BUDGET.load(core::sync::atomic::Ordering::Relaxed),
            accounting::JOBS_CPU_CALIBER.load(core::sync::atomic::Ordering::Relaxed),
            accounting::JOBS_WALL_FALLBACK.load(core::sync::atomic::Ordering::Relaxed),
            mode::detect_latency_ns(),
            mode::switch_latency_ns(),
            mode::recovery_latency_ns(),
            mode::last_switch_ns(),
            mode::last_excess_per_mille(),
            embodied::manager::degrade_level(),
            embodied::manager::ablation(),
            buffer::pool::objects_online(),
            buffer::stats::quota_rejects(),
            buffer::stats::closing_objects(),
            buffer::stats::closing_bytes(),
            buffer::stats::imported_objects(),
            buffer::pool::job_leases(),
            buffer::stats::used(abi::TASK_CLASS_HC),
            buffer::stats::used(abi::TASK_CLASS_SC),
            buffer::stats::used(abi::TASK_CLASS_AI),
            buffer::stats::used(abi::TASK_CLASS_BE),
            buffer::stats::peak(abi::TASK_CLASS_HC),
            buffer::stats::peak(abi::TASK_CLASS_SC),
            buffer::stats::peak(abi::TASK_CLASS_AI),
            buffer::stats::peak(abi::TASK_CLASS_BE),
            buffer::stats::reject_owner(),
            buffer::stats::reject_capacity(),
            buffer::stats::rollbacks(),
            accounting::JOBS_OVER_SUPPRESSED.load(core::sync::atomic::Ordering::Relaxed),
            accel::terminal_count(), grants, finishes, slots,
            FRESH_FRAME_ACCEPTS.load(Ordering::Relaxed), FRESH_FRAME_REJECTS.load(Ordering::Relaxed),
            registry::SENSOR.imports.load(Ordering::Relaxed),
            registry::SENSOR.frames.load(Ordering::Relaxed),
            registry::SENSOR.samples.load(Ordering::Relaxed),
            registry::SENSOR.cpu_ns.load(Ordering::Relaxed),
            registry::SENSOR.wall_ns.load(Ordering::Relaxed),
            registry::SENSOR.cbs.load(Ordering::Relaxed),
            registry::SENSOR.cpu_changes.load(Ordering::Relaxed),
            registry::SENSOR.eligible.load(Ordering::Relaxed),
            registry::SENSOR.already.load(Ordering::Relaxed),
            registry::SENSOR.skipped.load(Ordering::Relaxed),
            registry::SENSOR.restored.load(Ordering::Relaxed),
            registry::SENSOR.relocated.load(Ordering::Relaxed),
            registry::SENSOR.primary.load(Ordering::Relaxed),
            registry::SENSOR.futex_calls.load(Ordering::Relaxed),
            registry::SENSOR.futex_ns.load(Ordering::Relaxed),
            registry::SENSOR.vm_calls.load(Ordering::Relaxed),
            registry::SENSOR.vm_ns.load(Ordering::Relaxed),
            registry::SENSOR.clock_calls.load(Ordering::Relaxed),
            registry::SENSOR.clock_ns.load(Ordering::Relaxed),
            registry::SENSOR.other_calls.load(Ordering::Relaxed),
            registry::SENSOR.other_ns.load(Ordering::Relaxed),
            registry::SENSOR.secondary.load(Ordering::Relaxed),
            registry::SENSOR.failures.load(Ordering::Relaxed),
            registry::SENSOR.slow_frames.load(Ordering::Relaxed),
            embodied::sched::apply::AI_ELIGIBLE.load(Ordering::Relaxed),
            embodied::sched::apply::AI_LOCAL.load(Ordering::Relaxed),
            embodied::sched::apply::AI_MOVED.load(Ordering::Relaxed),
            embodied::sched::apply::AI_RESTORED.load(Ordering::Relaxed),
            embodied::sched::apply::AI_FAILED.load(Ordering::Relaxed),
            registry::PF_WRITES.load(Ordering::Relaxed),
            registry::PF_ADJ.load(Ordering::Relaxed),
            registry::PF_MAPS.load(Ordering::Relaxed),
            registry::PF_PAGES.load(Ordering::Relaxed),
            registry::PF_ERRORS.load(Ordering::Relaxed),
            registry::PF_CONTINUED.load(Ordering::Relaxed),
            registry::PF_THROTTLES.load(Ordering::Relaxed),
            registry::PF_LARGE.load(Ordering::Relaxed),
        );
        let mut text = text;
        {
            use core::fmt::Write as _;
            for (i,row) in registry::DIAG.iter().enumerate() {
                for (k,val) in ["tid","pf","pf_ns","pf_cpu","sync","sync_ns","sync_cpu","rw","rw_ns","rw_cpu","fut","fut_ns","fut_cpu","pf_gate","pf_waits","pf_max_ns"].iter().zip(row.iter()) {
                    let _=writeln!(text,"diag{}_{} {}",i,k,val.load(Ordering::Relaxed));
                }
            }
        }
        let bytes = text.as_bytes();
        let start = (offset as usize).min(bytes.len());
        let n = (bytes.len() - start).min(buf.len());
        buf[..n].copy_from_slice(&bytes[start..start + n]);
        Ok(n)
    }

    /// 写入 = 提交一次 job（骨架期只计数；P1 替换为准入事务：画像→准入→排队）。
    /// 超过 [`abi::MAX_SUBMISSION_BYTES`] 的写入直接拒绝，保证配额统计有界。
    fn write_at(&self, buf: &[u8], _offset: u64) -> VfsResult<usize> {
        // 空写入不构成提交（shell 重定向/工具可能触发零长度 write），
        // 否则会计数虚高且与 submission_bytes 语义不一致。
        if buf.is_empty() {
            return Ok(0);
        }
        if buf.len() > abi::MAX_SUBMISSION_BYTES {
            return Err(map_abi_error(abi::AbiError::PayloadTooLarge { len: buf.len() }));
        }
        embodied::account_submission(buf.len() as u64);
        Ok(buf.len())
    }

    fn ioctl(&self, current: &UserTaskRef, cmd: u32, arg: usize) -> VfsResult<usize> {
        // 1) 命令白名单解码：未知命令一律 ENOTTY（与上游字符设备行为一致）。
        let command = abi::decode_ioctl(cmd).ok_or(VfsError::NotATty)?;
        // 2) 参数形态校验：非空 / 按 8 字节对齐 / addr+len 不溢出。
        //    可写性由 vm_write、可读性由 vm_read 的可达性检查兜底（防用户态传内核地址）。
        abi::check_ioctl_arg(command, arg).map_err(map_abi_error)?;
        // 3) 分发；返回值统一取 IoctlCommand::output_len，避免两处维护长度。
        match command {
            abi::IoctlCommand::GetVersion => {
                (arg as *mut u64)
                    .vm_write(current, abi::EMBODIED_ABI_VERSION)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
            }
            abi::IoctlCommand::GetJobBudget => {
                if !registry::is_managed(current.id().as_u64()) {
                    return Err(map_abi_error(abi::AbiError::NotRegistered));
                }
                let sample = embodied::sched::apply::current_job_budget().map_err(map_abi_error)?;
                (arg as *mut abi::EmbJobBudget)
                    .vm_write(current, sample)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
            }
            abi::IoctlCommand::GetInfo => {
                let info = embodied::snapshot();
                // 快照自检：宁可 EINVAL，也不把自相矛盾的计数吐给 guest。
                info.validate().map_err(map_abi_error)?;
                (arg as *mut abi::EmbodiedInfo)
                    .vm_write(current, info)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
            }
            abi::IoctlCommand::Register => {
                // 先复制到内核本地结构，再校验——不直接解引用用户指针。
                let profile: abi::EmbProfileV1 = (arg as *const abi::EmbProfileV1)
                    .vm_read(current)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                // HC 类别要求管理员（euid == 0）；普通类别任何线程都可注册自己。
                let privileged = current.as_thread().cred().euid == 0;
                registry::register(
                    current.id().as_u64(),
                    &profile,
                    privileged,
                    current.reset_on_fork(),
                )
                .map_err(map_abi_error)?;
                // 画像按线程生效：注册即把本线程切到 EDF/CBS（hmb 的准入强制）。
                // 子线程默认不继承父线程的预算，必须自己 REGISTER 自己的画像，
                // 因此这里同时把任务元数据标成 RESET_ON_FORK，与调度策略保持一致。
                current.set_reset_on_fork(true);
            }
            abi::IoctlCommand::Unregister => {
                // 只注销调用者自己：tid 取自当前任务，不接受用户传入。
                // 注销会把策略还原成注册前的普通调度，并回传当时的 RESET_ON_FORK。
                let original_reset_on_fork =
                    registry::unregister(current.id().as_u64()).map_err(map_abi_error)?;
                current.set_reset_on_fork(original_reset_on_fork);
            }
            abi::IoctlCommand::Update => {
                let profile: abi::EmbProfileV1 = (arg as *const abi::EmbProfileV1)
                    .vm_read(current)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                let privileged = current.as_thread().cred().euid == 0;
                registry::update_profile(current.id().as_u64(), &profile, privileged)
                    .map_err(map_abi_error)?;
            }
            abi::IoctlCommand::JobBegin => {
                accounting::job_begin(current.id().as_u64()).map_err(map_abi_error)?;
            }
            abi::IoctlCommand::JobEnd => {
                // 返回的执行量留给 P3 analyze 导出；此处只把错误映射成 errno。
                accounting::job_end(current.id().as_u64()).map_err(map_abi_error)?;
            }
            abi::IoctlCommand::SetAblation => {
                let flags: u32 = (arg as *const u32)
                    .vm_read(current)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                embodied::manager::set_ablation(flags).map_err(map_abi_error)?;
            }
            abi::IoctlCommand::GetMode => {
                (arg as *mut u32)
                    .vm_write(current, mode::current())
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
            }
            abi::IoctlCommand::BufCreate => {
                let mut spec: abi::EmbBufSpec = (arg as *const abi::EmbBufSpec)
                    .vm_read(current)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                spec.out_handle =
                    buffer::pool::create(&spec, current.id().as_u64()).map_err(map_abi_error)?;
                (arg as *mut abi::EmbBufSpec)
                    .vm_write(current, spec)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
            }
            abi::IoctlCommand::BufDestroy => {
                buffer::pool::destroy(arg as u64).map_err(map_abi_error)?;
            }
            abi::IoctlCommand::BufAttach => {
                let mut attach: abi::EmbBufAttach = (arg as *const abi::EmbBufAttach)
                    .vm_read(current)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                attach.out_lease =
                    buffer::pool::attach_job(attach.handle).map_err(map_abi_error)?;
                (arg as *mut abi::EmbBufAttach)
                    .vm_write(current, attach)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
            }
            abi::IoctlCommand::BufDetach => {
                buffer::pool::detach_job(arg as u64).map_err(map_abi_error)?;
            }
            abi::IoctlCommand::BufImport => {
                let mut spec: abi::EmbBufImport = (arg as *const abi::EmbBufImport)
                    .vm_read(current)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                spec.out_handle = buffer::pool::import(&spec, current.id().as_u64())
                    .map_err(map_abi_error)?;
                (arg as *mut abi::EmbBufImport)
                    .vm_write(current, spec)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                registry::begin_sensor(current.id().as_u64(), spec.class);
            }
            abi::IoctlCommand::BufQuery => {
                let mut status: abi::EmbBufStatus = (arg as *const abi::EmbBufStatus)
                    .vm_read(current)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                buffer::pool::fill_status(status.handle, &mut status)
                    .map_err(map_abi_error)?;
                (arg as *mut abi::EmbBufStatus)
                    .vm_write(current, status)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
            }
            abi::IoctlCommand::VisionFrameCheck => {
                let mut frame: abi::EmbVisionFrameCheck = (arg as *const abi::EmbVisionFrameCheck)
                    .vm_read(current)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                let now = ax_runtime::hal::time::monotonic_time_nanos();
                let allow = frame.generation != 0 && frame.sequence != 0
                    && frame.earliest_ns <= frame.latest_ns && frame.latest_ns <= now
                    && abi::vision_fresh(frame.earliest_ns, now);
                frame.checked_ns = now;
                frame.allowed = u64::from(allow);
                (arg as *mut abi::EmbVisionFrameCheck).vm_write(current, frame)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                registry::end_sensor(current.id().as_u64(), now);
                let counter = if allow { &FRESH_FRAME_ACCEPTS } else { &FRESH_FRAME_REJECTS };
                counter.fetch_add(1, Ordering::Relaxed);
            }
            abi::IoctlCommand::VisionCheck => {
                let mut check: abi::EmbVisionCheck = (arg as *const abi::EmbVisionCheck)
                    .vm_read(current)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                let now = ax_runtime::hal::time::monotonic_time_nanos();
                check.checked_ns = now;
                check.allowed = u64::from(abi::vision_fresh(check.captured_ns, now));
                (arg as *mut abi::EmbVisionCheck)
                    .vm_write(current, check)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
            }
            abi::IoctlCommand::AccSubmit | abi::IoctlCommand::AccWorkerSubmit => {
                let mut spec: abi::EmbAccSpec = (arg as *const abi::EmbAccSpec)
                    .vm_read(current)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                let owner = current.id().as_u64();
                let worker = command == abi::IoctlCommand::AccWorkerSubmit;
                if worker {
                    if spec.abi_version != abi::EMBODIED_ABI_VERSION as u32 || spec.struct_size != core::mem::size_of::<abi::EmbAccSpec>() as u32
                        || spec.flags != 0 || spec.duration_ns != 0 || spec.out_job_id != 0 {
                        return Err(VfsError::InvalidInput);
                    }
                    if spec.task_class < abi::TASK_CLASS_AI && current.as_thread().cred().euid != 0 {
                        return Err(VfsError::PermissionDenied);
                    }
                }
                let (job_id, _submitted_ns) =
                    accel::submit(owner, worker, spec.task_class, spec.deadline_ns, spec.duration_ns)
                        .map_err(map_abi_error)?;
                // Submit first so time spent changing CPUs counts toward the job.
                // No queue lock is held when calling the scheduler.
                if worker && spec.task_class == abi::TASK_CLASS_AI
                    && let Err(err) = embodied::sched::apply::stage_compute()
                {
                    accel::forget(owner, Some(job_id));
                    return Err(map_abi_error(err));
                }
                spec.out_job_id = job_id;
                if let Err(error) = (arg as *mut abi::EmbAccSpec).vm_write(current, spec) {
                    accel::forget(owner, Some(job_id));
                    return Err(VfsError::from(crate::StarryError::from(error)));
                }
            }
            abi::IoctlCommand::AccCancel => {
                accel::cancel(current.id().as_u64(), arg as u64).map_err(map_abi_error)?;
            }
            abi::IoctlCommand::AccWorkerDone | abi::IoctlCommand::AccWorkerFail => {
                accel::finish(current.id().as_u64(), arg as u64, command == abi::IoctlCommand::AccWorkerDone).map_err(map_abi_error)?;
            }
            abi::IoctlCommand::AccReap => {
                accel::reap(current.id().as_u64(), arg as u64).map_err(map_abi_error)?;
            }
            abi::IoctlCommand::AccQuery => {
                let mut status: abi::EmbAccStatus = (arg as *const abi::EmbAccStatus)
                    .vm_read(current)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
                let (state, cancel_requested, submitted_ns, finished_ns) =
                    accel::query(status.job_id).map_err(map_abi_error)?;
                status.state = state;
                status.flags = u32::from(cancel_requested);
                status.submitted_ns = submitted_ns;
                status.finished_ns = finished_ns;
                (arg as *mut abi::EmbAccStatus)
                    .vm_write(current, status)
                    .map_err(|error| VfsError::from(crate::StarryError::from(error)))?;
            }
        }
        Ok(command.output_len())
    }

    /// 受管缓冲的数据面：`offset` 就是 `BUF_CREATE` 返回的句柄，
    /// 页表项直接指向内核为该对象分配的物理页；`retain` 让对象随映射存活，
    /// 因此 `BUF_DESTROY` 后已建立的映射仍然有效，直到 munmap/进程退出。
    ///
    /// mmap 层要求 `offset` 页对齐，而句柄低 12 位是对象 id，故用户态
    /// 传入 `handle << 12`，这里还原回句柄。
    fn mmap(&self, offset: u64, length: u64) -> DeviceMmap {
        match buffer::pool::map_for_user(offset >> 12, length) {
            Some((pages, anchor)) => DeviceMmap::PhysicalPages(pages, Some(anchor)),
            // 句柄无效/代际过期：不提供映射，交回通用回退路径。
            None => DeviceMmap::None,
        }
    }

    fn as_any(&self) -> &dyn Any {
        self
    }

    fn flags(&self) -> NodeFlags {
        NodeFlags::NON_CACHEABLE
    }
}
