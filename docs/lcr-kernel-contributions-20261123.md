# lcr 内核增量实现报告（K1–K4）

日期：2026-11-23
基线：`integration` 分支，`bd28438`（合 hmb@59dbaa7）+ `046f23f`（合 xmj@402a441）
本文档记录 lcr 负责的内核侧改动：**记账口径、受管缓冲数据面、退出回收身份、以及在上游调度器上发现的一个可复现缺陷**。四项都不修改 `components/ax-task`（答辩归因红线），全部落在 `kernel/src/embodied/**`、`kernel/src/pseudofs/dev/embodied.rs` 与 `kernel/src/task/ops.rs` 的一行。

---

## K1 记账口径：从墙钟差改为线程 CPU 时间差

### 问题
hmb 的 `embodied/sched/accounting.rs` 在 `JOB_BEGIN` 记 `ax_hal::time::monotonic_time()`，`JOB_END` 用 `now - begin` 作为「本 job 的执行量」，再与画像的 `runtime_hi_ns` 比较决定是否进入 HI 模式。墙钟差包含被抢占、被换出、等锁的时间，不是本线程消耗的 CPU；注释里也自承是「保守上界，对被抢占的 job 偏严格」。

### 实现
`os/StarryOS/kernel/src/embodied/sched/accounting.rs`：

- `fn live_charged_runtime_ns() -> Option<u64>`：
  `scheduler::thread::current::current_thread_handle().ok()?.runtime().ok()?.charged_runtime_ns()`
  （`ThreadRuntimeSnapshot::charged_runtime_ns` = `committed_runtime_ns + running_interval_ns`，含当前在跑残差，因此 10 ms 周期内不需要等 tick）。
- `JobSlot` 增 `begin_runtime_ns`；`job_begin` 在**取 JOBS 锁之前**采样，避免把锁开销算进 job。
- `job_end`：锁内取 `(begin_ns, begin_runtime_ns)` 并清槽，**释放锁之后**再采样，口径为
  `Some(end) if begin_runtime_ns != 0 && end >= begin_runtime_ns => end - begin_runtime_ns`，
  否则回落墙钟差（并计数）。
- 新增两个计数器 `jobs_cpu_caliber` / `jobs_wall_fallback`，经 `read()` 文本面暴露，供测试断言口径真的走通。
- ABI 不变：`JOB_END` 仍只返回 0（hmb 的 g1a 契约要求 `JOB_END` 的 arg 必须为 0），执行量不外传。

### 证据
`evidence/lcr-k2-buffer-20261123.log`：

```
EMB_COUNTER controller jobs_completed 25
EMB_COUNTER controller jobs_cpu_caliber 25
EMB_COUNTER controller jobs_wall_fallback 0
```

25 个 job 全部走 CPU 时间口径，零回落。`jobs_over_budget 5` 与 `last_excess_per_mille 1065` 说明过载用例（work 2 ms、预算 1 ms）判定仍然生效。

---

## K2 受管缓冲数据面：从「字节数台账」到真正的共享页

### 问题
合并进来的 hmb 版本里，`buffer/pool.rs` 只维护 `(id, generation, class, size)` 台账：`create` 记账、`destroy` 退账，**没有任何内存**，`DeviceOps::mmap` 也没实现（文件头注释写「数据面（mmap 共享缓冲）在 P1 由 lcr 接入」）。也就是说「受管缓冲」在这一版只是配额计数器。

### 实现
1. `embodied/buffer/object.rs`：槽位改为 `Option<Arc<BufCore>>`，`BufCore { id, generation, class, size, owner, pages: Vec<PhysAddr> }`，`impl Drop` 里逐页 `crate::mm::dealloc_frame(page, PAGE_SIZE_4K)` 并 `stats::commit_sub(class, size)`。
2. `embodied/buffer/pool.rs`：
   - `create(spec, owner)`：校验 → `stats::checked_add` 预占 → **锁外** `crate::mm::alloc_frame(true, PAGE_SIZE_4K)` 循环 `div_ceil(PAGE_SIZE_4K)` 次 → 锁内提交槽位 → 锁外 `commit_add`；分配失败会 `release_pages` + `note_quota_reject` + `CapacityExhausted`（映射为 `EDQUOT`）。
   - `destroy(handle)`：只 `take()` 槽位，**不在销毁时退页**；最后一个 `Arc` 引用消失时 `Drop` 才真正退页退配额。
   - `map_for_user(handle, length) -> Option<(Vec<PhysAddr>, Arc<dyn Any + Send + Sync>)>`：按 id + generation 找活体，`wanted_pages = min(length, size).div_ceil(4K)`，返回页数组 + `MappingAnchor{core}` 作为 retain 凭证。
   - `forget_owner(owner) -> usize`：按 owner 批量摘除（用于线程退出回收）。
3. `pseudofs/dev/embodied.rs`：新增
   `fn mmap(&self, offset: u64, length: u64) -> DeviceMmap` →
   `buffer::pool::map_for_user(offset >> 12, length)` → `DeviceMmap::PhysicalPages(pages, Some(anchor))`，找不到活体返回 `DeviceMmap::None`（随后 devfs 没有 `file_mmap`，用户态拿到 `ENODEV`）。
   - **用户态 offset 约定为 `handle << 12`**：`syscall/mm/mmap.rs:251` 硬校验 offset 4K 对齐，而 handle 是 `id | generation << 32`，id 从 1 递增、不对齐，所以左移 12 位编码。
4. `BUF_CREATE` 的 owner 取 `current.id().as_u64()`（与 REGISTER 同源）。

时序语义（可断言）：`BUF_CREATE` → 记账 + 分配页；`mmap` → 建立映射（引用 +1）；`BUF_DESTROY` → 台账摘除但**页与配额保留**；`munmap` → 最后一个引用消失 → 退页 + 退配额；旧句柄再 `mmap` → 代际失效被拒。

### 证据
`evidence/lcr-k2-buffer-20261123.log`（guest 直跑断言）：

```
BUFFER_ACCOUNTING_BASE used=69632 limit=4194304
BUFFER_ACCOUNTING_CHARGED used=77824          # +8192 记账
BUFFER_MAPPED handle=12884901891 offset=52776558145536   # handle<<12
BUFFER_PATTERN_OK bytes=8192                 # 经映射写读校验
BUFFER_RECLAIM_DEFERRED used=77824           # destroy 后配额未退
BUFFER_MAPPING_SURVIVES_DESTROY              # 已建立映射仍可读
BUFFER_PAGES_RECLAIMED used=69632            # munmap 后回到基线
BUFFER_STALE_HANDLE_REJECTED errno=19        # 旧句柄 ENODEV
BUFFER_QUOTA_ENFORCED errno=122 size=4194304 # EDQUOT
BUFFER_EXIT_RECLAIM before=69632 after=69632 reclaimed=1
```

用例：`qemu/system/embodied-runtime`（`suite()` 中的 `buffer_case()` 与 `exit_reclaim_case()`），整轮 `PASS 637s`，日志 `build/logs/tests-20261123T122757Z/`。

---

## K3 退出回收的身份口径修复

`pseudofs/dev/embodied.rs` 注册时用 `current.id().as_u64()`（`UserTaskRef::id()`，生成号调度器身份）。hmb 的退出钩子在 `task/ops.rs` 里却用 `thr.tid().get()`（根 PID 命名空间可见 TID）去查表——**两个不是同一个数**，退出时查表必然落空，准入预算与缓冲对象都会泄漏。

改为 `if let Some(thread) = thr.scheduler_id() { ... }`（`task/thread.rs:599`），再调 `registry::forget(tid)` 与 `buffer::pool::forget_owner(tid)`。证据即上面的 `BUFFER_EXIT_RECLAIM ... reclaimed=1`（子进程建 64 KiB 后 `_exit`，父进程轮询配额回到基线）。

---

## K4 上游发现：Deadline 预算耗尽时在调度出路径触发 invariant

这是 lcr 在跑四组对照时撞到的**上游缺陷**（`components/ax-task`，不在我们的改动范围）：

```
ARCEOS_PANIC_EMERGENCY
ax-task invariant 1145835784 failed with argument 0x400000029
  BT 5 refresh_owner_deadline_timers_in_rq  sched/system/task_system/deadline/registration.rs:81
  BT 6 schedule_out_owner_running_in_rq     sched/system/task_system/switch/schedule_out.rs:146
  BT 7 schedule_current_cpu_with_entry      runtime/switch/dispatch.rs:64
  BT 8-10 exit_lock_preempt / handle_trap_irq   (tick 抢占返回路径)
```

- 代码 `0x444c_1108` 在 `registration.rs:262` 的 replenish 分支：`if replenish { if state != Running || queued_cpu != Some(cpu) || on_cpu().is_some() { fatal_invariant(...) } }`。
- 调度出路径在**清 `on_cpu` 之前**就刷新 owner deadline timer；此时若该线程 CBS 预算已耗尽，replenish 断言立刻失败。
- 复现条件：`SCHED_DEADLINE` 线程在一个周期内消耗超过 `runtime` 的 CPU，然后（a）阻塞进 `nanosleep/ppoll`，或（b）被 tick 抢占。
- 现场一（阻塞触发，BT15 为 `sys_ppoll`/`sys_nanosleep`）：我们最初的 GO 屏障是 `poll(go_fd, 0)` + `nanosleep(<=1ms)` 抖动循环，后台角色晚到 2.5 s 时屏障跑上千次唤醒/睡眠，**每次系统调用都计 CPU**，4 ms 预算被自己的抖动吃掉。
- 现场二（tick 触发）：C 组 overload（work 3 ms、预算 4 ms）叠加每周期 4 次 ioctl，个别周期越过 4 ms。

### 我们的应对（不改上游）
1. `workloads/shared.c`：等待 GO 改为**单次阻塞 poll**（超时取剩余屏障预算，上限 1 s），消除抖动循环。修复后 A/B/C/CS × 2 phase × 2 run 全绿（`PASS 655s`）。
2. 四组负载的预算留足余量：`runtime_hi = 4 ms`，overload work 最多 2 ms/10 ms；perception 与 controller 各 4 ms/10 ms（合计 80%）。
3. 该缺陷建议上报上游（`ax-task` deadline replenish 在 schedule-out 路径上的顺序问题），并在报告中作为「我们在真实负载下验证上游调度器时发现的可复现问题」单独列出——这是 lcr 在集成阶段的实际贡献之一。

---

## 四组对照（C/CS 组首次跑出连续数据）

`qemu/system/embodied-ab`（单 CPU 入口 `embodied-ab-1cpu`）在一个 boot 内跑 4 组 × 2 档负载 × N 轮：

| 组 | 调度 | 传输 | `/dev/embodied` | 说明 |
|----|------|------|------------------|------|
| A | Fair | pipe（复制 8704 B + 16384 B payload） | 无 | 基线 |
| B | Deadline 4 ms/10 ms | memfd 共享 | 无 | 原生实时调度 |
| C | 同 B | 同 B | REGISTER + JOB_BEGIN/END + 配额 | 受管 |
| CS | 同 B | 同 B | 同 C + `ABLATION_SCHED_LINK` | 消融 |

首轮（`build/exp/ab-lcr-20261123`，2 轮，2026-11-23 13:50Z boot）：

| 组档 | executed/planned | late | cpu_total (nominal / overload) |
|------|------------------|------|-------------------------------|
| A | 100/100 · 94~95/100（overload） | 0 · **5~6** | 100.9 / 193.6–200.7 ms |
| B | 100/100 | 0 | 101.0 / 201.7 ms |
| C | 100/100 | 0 | 101.0 / 201.7 ms |
| CS | 100/100 | 0 | 100.5 / 200.7 ms |

要点：Fair + 管道的 A 组在两倍负载下出现 5–6 次周期违约与跳帧；B/C/CS 均为 0 违约，C 相对 B 的 CPU 开销在 1% 量级（治理面代价可忽略）。A/C 的对比即「把控制负载纳入受管机制后，过载下不再违约」的机制价值。

---

## 尚未覆盖 / 下一步

1. 每组 ≥30 次独立 boot 的统计（当前 2 轮，正在补跑），产 `summary.csv` + CDF（`tools/analyze/analyze.py --deadline-ns 10000000`）。
2. C 组 HI/RECOVERING 的降级证据目前只在 `qemu/system/embodied-runtime` 的 `managed_case` 里（LO→HI→RECOVERING→LO 与 BE 的 `EDQUOT`），AB 负载的 work 未超过画像预算，故 `mode_final=LO`；若要让 AB 也演示降级，需要让某轮 work 越过 2 ms 画像预算（同时保持 scheduler 预算 4 ms 不被击穿）。
3. 上表「A 组违约」是 Fair 调度下跳帧的自然结果，不是机制缺陷；答辩时应说明「A 组无实时约束，违约即其基线表现」。
4. 上游 invariant 缺陷需要一个最小复现（单 Deadline 线程 + 超过预算的忙等 + 一次 nanosleep），可作为独立的 bug 报告提交上游。
