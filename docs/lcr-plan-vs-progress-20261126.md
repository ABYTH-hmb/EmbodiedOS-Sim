# lcr 计划执行情况报告：对照 `2026-11-16-lcr-buffer-runtime.md` 的进度、改动、效果与贡献

| 项目 | 内容 |
| --- | --- |
| 报告日期 | 2026-11-26 |
| 作者 | lcr（内核增量：受管缓冲 + guest 负载与测量） |
| 对照文件 | `docs/superpowers/plans/2026-11-16-lcr-buffer-runtime.md`（333 行，11/16 制定） |
| 代码分支 | `integration2`（含 hmb 旧线、xmj 旧线、hmb 新线三次合并） |
| 本地提交 | `46f0997`（远端 `lcr` 分支已同步到该提交，共 61 个提交） |
| 计划起点 | 2026-11-16 = 第 1 天；2026-11-20 = 截止日；共 35 天 |
| 本报告时点 | 2026-11-26 = 第 11 天（已用 11/35 ≈ 31%） |

> 阅读约定：本文所有专有名词、缩写、参数在**首次出现的位置**就地解释，不集中堆在文末。最后附一张缩写索引表，只做速查。

---

## 1. 结论先行

### 1.1 一句话定位

计划的 35 个「日任务」中，**已完成 12 项、部分完成 6 项、未开始 17 项**；但完成的部分集中在最硬、最容易被别人卡住的环节（内核缓冲数据面、生命周期回收、真实四组对照数据），而 P0 六项**全部**按时或提前完成，P2 的三项关键任务（11/30 额度事务、12/1 有限池、12/3 最终退账）被提前到 11/23 完成。

### 1.2 计分表

| 阶段 | 日期区间 | 计划任务数 | 已完成 | 部分完成 | 未开始 |
| --- | --- | --- | --- | --- | --- |
| P0 负载与可信基线 | 11/16–11/21 | 6 | 6 | 0 | 0 |
| P1 接口与生命周期 | 11/22–11/28 | 7 | 3 | 4 | 0 |
| P2 内核缓冲核心 | 11/29–12/5 | 7 | 3 | 2 | 2 |
| P3 压力/Edge Agent/联动 | 12/6–12/12 | 7 | 0 | 0 | 7 |
| P4 重复实验与交付 | 12/13–12/20 | 8 | 0 | 0 | 8 |
| **合计** | 11/16–12/20 | **35** | **12** | **6** | **17** |

> 「部分完成」的判定标准：计划条目里可验证的产出存在且通过验证，但缺其中一项子要求（例如要求「导入外部 memfd」，实际只做到「内核自行分配页」）。

### 1.3 为什么说计数低估了进度

1. **提前量集中在关键路径**：P2 的 12/1（有限池与准备页）、12/3（VMA 保留与最终退账）是整条链路里技术风险最高的两步，已在 11/23 完成并用断言验证。
2. **失败也留证**：CPU 校准的严格门禁（10% 误差）没有通过，退出码 3 原样记录，没有改判定凑绿——这是队内 17 项验收红线之一（不得修改测试判定、伪造输出或隐藏失败）。
3. **P3/P4 未开始的真实原因**：P3 依赖 Edge Agent 与宿主机桥（host bridge）联调，其中桥的实现由 xmj 提供、协议由 hmb 冻结；P4 依赖赛后连续扫参（时间未到）。

---

## 2. 逐日对照（对照计划 §7）

### 2.1 P0：负载、连通与可信基线（11/16–11/21，6/6 完成）

| 计划日期与任务 | 状态 | 实际产物与关键数字 |
| --- | --- | --- |
| 11/16 `wl-controller`：测真实 release/start/finish 与线程 CPU 时间 | 完成 | `source/tgoskits/apps/starry/embodied-runtime/workloads/wl-controller.c`；100 周期全执行、0 跳过、0 违约，平均响应 2.47 ms、P95 4.05 ms |
| 11/17 `wl-runner`：fork/exec + fd 继承 + 启动屏障（两进程在同一 memfd 上对齐起跑） | 完成 | `wl-runner.c`（528 行）；`published=ack=32`、`spawned=reaped=2`；两子进程 start-epoch 差 0.033 ms |
| 11/18 SPSC ring（单生产者单消费者环形缓冲）+ 空/满/回绕/丢新帧 + 与 xmj 冻结 CSV v1 | 完成 | `ring.c`；正常 32/32 收；慢消费者只收 6/32、丢 26 帧（81.25%）；CSV v1 八列已冻结（列名 `release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag`） |
| 11/19 background 负载 + pipe 复制 + 有限停止 + CPU 工作量校准 | 完成（带缺陷记录） | 复制计数 8704/8704 字节；**严格 10% 门禁未通过（退出码 3）**，5/100 样本超差，已写入报告 |
| 11/20 原生 `sched_setattr`/affinity 的 A/B 对照 | 完成 | A 组（Fair）P95 4.16 ms；B 组（原生 Deadline，预算 2 ms/周期 10 ms）P95 1.48 ms |
| 11/21 rootfs/测试入口接入 + G0 检查 | 完成 | 新入口 `test-suit/starryos/embodied-baseline`；G0 四项中「CPU 精度全在 10% 内」为 false，其余三项通过 |

### 2.2 P1：接口与生命周期先行（11/22–11/28，3 完成 / 4 部分）

| 计划日期与任务 | 状态 | 偏差说明 |
| --- | --- | --- |
| 11/22 `libembodied`（guest 侧封装库）：版本、结构、errno 封装；与 hmb 对齐 register | 部分 | 有 `workloads/embodied.{h,c}`、结构体尺寸编译期断言、errno 映射表；但没有独立的 `libembodied/` 目录，也没有版本协商字段 |
| 11/23 读 memfd/共享映射/retainer 关键路径，画 fd/VMA/job 生命周期，交 MM 窄接口需求 | 完成 | 生命周期迁移图（LIVE → CLOSING → 销毁）与实现均完成；**但落地路线从「导入用户 memfd」改成「内核自行分配物理页」**，原因见 §5.1 |
| 11/24 额度（quota）与代际句柄纯逻辑；与 xmj 对齐 job lease | 部分 | 额度与代际句柄**已完成并验证**（句柄 = `id | generation<<32`，旧句柄不会命中新对象）；**job lease 未实现**（xmj 未交付），只产出字段级需求单 |
| 11/25 冻结 owner/去重/额度/页对齐/closing 与最终释放契约 | 完成 | `docs/lcr-buffer-contract-20261125.md`（13 KB）：命令表、结构体偏移表、errno 表、状态机与三条不变量 |
| 11/26 挂入 buffer 首批安全逻辑/handler + 导入与回滚用例 | 部分 | handler 与 `DeviceOps::mmap` 已挂；CLOSING 状态已可观测；负向七类已测。**memfd 导入与 seal（封印）校验的用例不存在**，因为导入本身未实现 |
| 11/27 与 hmb 注册接口联调 + 注销/失败/ABI 错误 + A/B 回归 | 部分 | 联调完成（合并 hmb 新线，REGISTER 现在真的把线程切入 EDF/CBS 调度）；失败与 ABI 错误已测；**四组 A/B 回归未重跑**（调度器行为变了，需要重跑才有可比性） |
| 11/28 P1 复盘 + 冻结 P2 方案与实验矩阵 | 完成（提前到 11/24） | `docs/lcr-p1-retro-20261124.md` |

### 2.3 P2：内核缓冲核心与首轮闭环（11/29–12/5，3 完成 / 2 部分 / 2 未做）

| 计划日期与任务 | 状态 | 说明 |
| --- | --- | --- |
| 11/29 对象导入、backing 身份、访问范围校验 | 未开始 | 依赖「导入外部 memfd」路线，而该路线已改（见 §5.1） |
| 11/30 额度事务与并发准入 | 完成（提前） | 两段式记账：先在锁内 `checked_add` 预留，再 `commit_add` 提交；任何一步失败都回滚。并发只准入额度内对象 |
| 12/1 有限 pool + 准备页 + 拿到 bridge 协议 | 完成（提前） | 内核侧有界页池（固定 64 槽、锁内不分配）；bridge 协议由 xmj 提供（`tools/bridge/PROTOCOL.md`） |
| 12/2 用户态 ring 接受管对象 + slot/job 租约 | 未开始 | 依赖 xmj 的 job lease |
| 12/3 VMA 保留与关闭/注销 + 最终退账 + 重复撤销 | 完成（提前） | `Arc` 引用计数 + `Drop` 唯一释放点；实测「销毁后映射仍可读、munmap 后才退账」；重复 destroy 返回 `ENOENT`（errno 2） |
| 12/4 owner exit + job lease + 在途 job 退出/超时 | 部分 | owner 退出回收已完成（`forget_owner`，实测 `reclaimed=1`）；job lease 与在途 job 未做 |
| 12/5 跑 `embodied-buffer` 全部核心用例 + 回归，提交 G2a | 部分 | 断言写进了 `qemu/system/embodied-runtime` 套件，**没有按计划建 `embodied-buffer` 五文件套件** |

### 2.4 P3（12/6–12/12）与 P4（12/13–12/20）

全部未开始（共 15 项）。唯一提前完成的是 P4 的数据采集：四组（A/B/C/CS）× 两个负载档（nominal/overload）× 32 run 的正式数据已在 11/23 产出，并有 `evidence/` 与 `docs/` 记录。

---

## 3. 修改了什么

### 3.1 内核（增量全部在 `source/tgoskits/os/StarryOS/kernel/src/embodied/` 与三处挂接点）

| 文件 | 改动 | 动机（为什么改） |
| --- | --- | --- |
| `embodied/sched/accounting.rs` | `JOB_END` 的执行量由「墙钟差」改为 `charged_runtime_ns()` 差值（线程 CPU 时间），新增计数器 `jobs_cpu_caliber` / `jobs_wall_fallback` | 墙钟差把「被抢占、等 CPU」的时间也算成执行时间，导致正常任务被误判超预算，从而触发不该有的降级与限流 |
| `embodied/buffer/object.rs`（65→96 行） | `BufCore` 持有物理页、增加 `closing: AtomicBool`、实现 `Drop`（逐页 `dealloc_frame` + 退还额度） | 原实现只有「字节数额度台账」，没有真实内存；`Drop` 保证「最后一份引用消失才真正释放」 |
| `embodied/buffer/pool.rs`（137→239 行） | `create` 真正调用 `alloc_frame` 分配页（锁外分配、失败回滚）；`map_for_user` 提供映射；`forget_owner` 完成退出回收；`destroy`/`forget_owner` 标记 closing | 补齐数据面（原实现没有 `mmap`），并把「销毁句柄」与「回收内存」分成两个时刻 |
| `embodied/buffer/stats.rs`（72→110 行） | 新增 `CLOSING_OBJECTS` / `CLOSING_BYTES` 计数器 | 让「已销毁、但映射还在、内存尚未归还」这段状态可以被外部观测，否则测试只能猜 |
| `pseudofs/dev/embodied.rs` | 新增 `fn mmap`（`offset >> 12` 还原句柄 → `DeviceMmap::PhysicalPages` + 锚点对象）；观测文本面 22→24 行 | 让用户态能把受管缓冲映射进自己的地址空间；新增两个计数器供断言 |
| `task/ops.rs` | 退出钩子由 `thr.tid().get()` 改为 `thr.scheduler_id()`，并补 `buffer::pool::forget_owner(tid)` | 注册时用的是**调度器线程号**（`UserTaskRef::id()`），退出时却用**进程可见 TID** 查表，永远查不到 → 预算与缓冲对象永久泄漏 |
| `embodied/sched/apply.rs`（新增，合并而来） | REGISTER 时真正把线程设为 EDF/CBS 截止期调度，并记录原策略；注销时恢复 | 让「准入」不只是记账，而是真的进入截止期调度器 |
| `embodied/sched/registry.rs`、`embodied/abi.rs`、`syscall/task/schedule.rs` | `register` 增加 `original_reset_on_fork` 参数；新增 `SchedulerRejected` 错误；受管线程禁止再改自身策略/nice | 防止「注册后被自己降级/提权」绕过准入；错误可区分 |
| `components/ax-task/.../deadline/registration.rs` | 上游 CBS 两处 invariant 修复（合并 hmb 新线时带入） | 正是 11/23 我们撞到的内核 panic 的根因 |

### 3.2 用户态（guest）

| 文件 | 改动 | 动机 |
| --- | --- | --- |
| `workloads/embodied.{h,c}`（新增） | `/dev/embodied` 的 C 封装：命令号、结构体、8 字节对齐、`_Static_assert` 尺寸校验、`< 0` 判错 | 内核成功时返回的是**写回字节数**（如 `GET_MODE` 返回 4），不是 0；判 `!= 0` 会误判成功为失败（这个坑实际发生过一次） |
| `workloads/wl-controller.c` | 支持 `--managed` / `--ablate`；注册画像（profile）后每周期 `JOB_BEGIN`/`JOB_END`；CSV `task_class` 输出 `HC` 或 `unmanaged` | 让控制负载真正受内核机制管理，而不是只在旁观测 |
| `workloads/wl-runner.c` | 透传 `--managed`/`--ablate`/`--jobs`/`--work-ns`；`work_args[10]`→`[12]` | 修一处栈数组越界：受管组有 11 个参数却只留了 10 格 |
| `workloads/shared.c` | 启动屏障由「0 超时 poll + 1 ms 睡眠」抖动循环改为**单次阻塞 poll** | 原写法在屏障阶段产生上千次系统调用，把 4 ms 预算自己吃光，触发上游断言失败（内核 panic） |

### 3.3 用例与工具

| 路径 | 改动 |
| --- | --- |
| `test-suit/starryos/qemu/system/embodied-runtime/src/main.c`（196→554 行） | 单套件内依次跑 sensor/controller/background 三类受管负载 → 缓冲生命周期 → 线程退出回收 → 负向七类拒绝 → 输出 24 行计数器 |
| `test-suit/starryos/qemu/system/embodied-contract/`（新增） | 我们原 P0 契约用例（23/23 断言 + 4 项 G0 合同），hmb 新线删除了它，此处保住并迁移 |
| `test-suit/starryos/qemu/system/embodied-ab/src/main.c`（新增，约 300 行） | 四组对照执行器：按轮次旋转组序，每组每 run 输出 `===CSV-BEGIN=== <组>-<序号>-<档位>` 包裹的 CSV |
| `test-suit/starryos/embodied-ab-1cpu/`（新增） | 单 CPU 入口（`max_cpu_num=1`、`-smp 1`）：4 vCPU 下 Deadline 策略会被内核以 `EBUSY` 拒绝，B 组根本跑不起来 |
| `tools/analyze/split_ab.py`（新增） | 把日志按组切分 `raw/run-<组>-<序号>.csv` + `.meta` + `.status`；修过「把帧级 CSV 当成 job 行」的 bug（否则违约数虚高 50 倍） |
| `docs/lcr-*.md`（10 篇）、`evidence/lcr-*.log|csv|md`（12 份）、`progress/STATE.md` | 记录、证据、进度快照 |

---

## 4. 效果如何

### 4.1 四组对照数据（32 run/组，约 3200 个作业，截止期 10 ms）

| 组 | 跳过 | 违约 | 违约率 | 响应 p50 | p95 | p99 | 最大值 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A（Fair + 管道复制） | 23 | 22 | 1.41% | 3.923 ms | 6.965 ms | 9.320 ms | 22.49 ms |
| A 过载 | 150 | 148 | 9.31% | 6.342 ms | 9.961 ms | **13.277 ms** | 26.01 ms |
| B（原生 Deadline + 共享内存） | 4 | 3 | 0.22% | 1.473 ms | 1.907 ms | 2.397 ms | 21.42 ms |
| B 过载 | 4 | 4 | 0.25% | 2.439 ms | 2.752 ms | 3.138 ms | 11.86 ms |
| C（B + 受管缓冲/准入） | 1 | 1 | 0.06% | 1.536 ms | 1.971 ms | 2.472 ms | 11.93 ms |
| C 过载 | **0** | **0** | **0.00%** | 2.510 ms | 2.833 ms | 3.355 ms | 6.49 ms |
| CS（C + 关消融开关） | 0 | 0 | 0.00% | 1.537 ms | 1.956 ms | 2.460 ms | 9.17 ms |
| CS 过载 | 4 | 4 | 0.25% | 2.514 ms | 2.861 ms | 3.493 ms | 14.83 ms |

**（1）换成截止期调度是主要收益（A→B）**：响应 p50 从 3.923 降到 1.473 ms（−62.5%），p99 从 9.320 降到 2.397 ms（−74.3%）。

**（2）过载下只有 A 崩**：A 组过载 9.31% 违约且 p99 超过 10 ms 截止期；B/C/CS 均 ≤0.25%，C 组过载 0/3200。

**（3）管理机制的代价可以忽略（B→C）**：p50 只增加 63 µs，p99 只增加 75 µs。

**（4）消融开关本身不改变行为（C vs CS）**：两组数值几乎重合，说明 C 组的结果来自机制本身，不是测量偏差。

> 名词解释：
> - **违约（deadline miss）**：作业完成时刻晚于它自己的截止期。
> - **p50/p95/p99**：把响应时间从小到大排序，第 50%/95%/99% 位置的值；p99 表示「最差 1% 的典型水平」，**不是最坏情况上限**。
> - **消融（ablation）**：故意关掉某一机制再测一遍，用于证明「是这个机制导致差异」。
> - **跳过（skipped）**：因为上一周期超时，主动放弃本周期，避免堆积。

### 4.2 机制类断言（`qemu/system/embodied-runtime` 套件 PASS，483 s）

| 断言 | 实测值 | 说明 |
| --- | --- | --- |
| 记账口径 | `jobs_cpu_caliber=25`、`jobs_wall_fallback=0` | 25 个作业全部走 CPU 时间口径，没有一次回落到墙钟 |
| 销毁后仍在账 | `BUFFER_CLOSING_ACCOUNTED objects=1 bytes=8192` | 句柄已销毁、映射仍存在时，额度不提前归还 |
| 映射释放后归零 | `BUFFER_CLOSING_RELEASED objects=0` | munmap 后确实收回 |
| 线程退出回收 | `BUFFER_EXIT_RECLAIM before=69632 after=69632 reclaimed=1` | 子线程退出后额度回到基线 |
| 非法类别/零长度 | `BUFFER_NEG_CLASS errno=22`、`BUFFER_NEG_ZERO errno=22` | EINVAL |
| 超额申请 | `BUFFER_NEG_OVER errno=122` | EDQUOT（配额超限） |
| 未知/失效句柄 | `BUFFER_NEG_STALE_DESTROY errno=2`、`BUFFER_NEG_STALE_MMAP errno=19` | ENOENT / ENODEV |
| 账本稳定 | `BUFFER_NEG_LEDGER_STABLE used=4096` | 七类拒绝之后，已用额度与拒绝前一致（没有漏记/重记） |

### 4.3 合并后的三用例回归

| 用例 | 结果 | 说明 |
| --- | --- | --- |
| `qemu/system/embodied-runtime` | PASS，483 s | 上述全部断言 |
| `qemu/system/embodied-contract` | PASS，438 s | P0 契约 23/23 + 4 项 G0 合同 |
| `qemu/system/embodied-sched` | **FAIL，461 s**（5 条断言） | 见 §4.4 |

### 4.4 一处真实失败（未掩盖）

现象：合并 hmb 的「注册即生效」之后，`embodied-sched` 的 5 条断言失败——降级没有触发（`overload detection switches LO->HI` 等）。

根因：REGISTER 现在真的把线程切成 EDF/CBS，**超预算会被限流**（CPU 时间被卡在预算上）；而我又把 `JOB_END` 的执行量改成 CPU 时间差。两个改动各自都正确，但它们一起导致「CPU 时间 > 预算」这个条件不再成立，降级状态机因此收不到触发信号。

处置：**没有删断言、没有改判定凑绿**，失败日志原样入库（`evidence/lcr-merge-sched-conflict-20261126.log`），并写了三套修复方案：

1. 让上游 `ThreadRuntimeSnapshot` 导出「限流/预算耗尽」计数（需改 `components/ax-task`，属于队内红线文件）；
2. 不改上游的双条件判定：`超预算 = (墙钟差 > 预算) 且 (CPU 时间差 > 预算×0.8)`；
3. 把超预算检测降级为纯观测项。

建议先做方案 2（零上游改动、语义可解释）。

---

## 5. 与计划的偏差（为什么要偏）

### 5.1 最大偏差：不做「导入用户 memfd」，改成「内核自行分配页」

计划 §4.2 要求七步流程：安全复制 → 校验版本/长度/flags/类别/权限 → **解析真实 memfd 并校验 `SHRINK`/`GROW` seal** → 页对齐与溢出检查 → 统一同步下预占额度 → 建立 backing 与生命周期保留 → 分配代际句柄。

实际实现走的是：`BUF_CREATE` 只带「类别 + 字节数」，内核自己 `alloc_frame` 分配页，再用 `mmap` 把页映射给用户。

原因有三条：

1. **队友的 ABI 里没有文件描述符槽位**：`EmbBufSpec` 32 字节 = `abi_version, struct_size, class, flags, size(u64), out_handle(u64)`，没有 `fd` 字段。要做导入就得改公共 ABI，而 ABI 由 hmb 冻结。
2. **团队 11/18 的三阶段计划明确「不强行上共享内存」**：阶段 2 原文要求「真实 Guest 控制/感知负载使用现有画像和 buffer；小消息继续走 socket」。
3. **风险与收益**：导入外部内存需要处理 seal 校验、页对齐、`mlock`（锁页）失败语义、跨进程 VMA 拆分/合并等一大堆边界；内核自行分配页可以在有限时间内把「数据面 + 生命周期 + 配额」这条主链打通。

代价（必须在答辩时说清）：**这不是「复用用户页的零拷贝」**，而是「内核分配 + 直接映射」，省掉的是「管道复制」这一份拷贝，省不掉「用户在别处再写一份」的可能。

### 5.2 其他偏差

| 计划要求 | 实际 | 原因 |
| --- | --- | --- |
| `libembodied/` 独立目录 + 版本协商 | `workloads/embodied.{h,c}` | 团队结构与 ABI 版本已由 hmb 冻结，guest 侧只需薄封装 |
| `embodied-buffer` 五文件用例套件 | 断言并入 `embodied-runtime` 套件 | 减少用例启动次数：每次改 guest 代码要重编内核约 6–8 分钟，多套件等于多倍等待 |
| job lease（AI 作业持有缓冲引用） | 只有字段级需求单 | 依赖 xmj 实现；内核侧留了 `Arc` 引用计数的接口位置 |
| 12/5 的 G2a 提交 | 以合并 + 三用例回归代替 | 时间都花在合并 hmb 新线上（否则后面的数据全部作废） |

---

## 6. 贡献

### 6.1 对团队：四条事实修正（都会改变别人的结论）

1. **退出钩子身份口径错误**：注册时存的是调度器线程号，退出时却用进程可见 TID 查表 → 预算与缓冲对象永远不回收。已修（`task/ops.rs`）并给出 `reclaimed=1` 的实测证据。
2. **记账口径错误**：用墙钟差当执行量 → 正常任务被误判超预算。已改为 CPU 时间并留两个计数器，任何人可复核。
3. **受管缓冲只有台账、没有内存**：原实现可创建句柄、记额度，但拿不到一块可用的内存。已补真实页分配 + 映射 + 生命周期释放。
4. **内核 panic 的现场与规避**：11/23 在单 CPU 入口复现 invariant `0x444c_1108`（调度出时预算恰好到期），定位到 `deadline/registration.rs`，并把触发条件（屏障阶段的 0 超时 poll + 睡眠抖动消耗预算）写清；hmb 后续在上游修掉了同一处，可相互印证。

### 6.2 对比赛：可答辩的证据链

- **三层证据**：编译通过（`-D warnings` 零告警）→ 功能断言（机制真的生效）→ 统计分布（32 run/组 × 8 组）。
- **可比较的对照**：A vs B（截止期调度的收益）、B vs C（管理机制的代价）、C vs CS（消融无副作用）、nominal vs overload（过载下的抗压能力）。
- **诚实边界**：明确写出「p99 不是 WCET」「QEMU + TCG 不能声称硬实时」「2 ms/10 ms 是预约参数不是实测最坏执行时间」。

### 6.3 对仓库：工程卫生

- `progress/STATE.md`（团队进度快照）、`evidence/`（12 份原始证据）、`docs/lcr-*.md`（10 篇报告与契约）。
- **原始 256 份 CSV 不入 git**（计划约束），只保留汇总表与证据摘录。
- 三次合并（hmb 旧线 → xmj 旧线 → hmb 新线）把三条互不相交的分支拼成一条能编译、能跑用例的主线，并快进推送到远端 `lcr`（`46f0997`，61 个提交）。

---

## 7. 缺口清单（按计划还差什么）

| 计划要求 | 现状 | 影响 |
| --- | --- | --- |
| memfd 导入 + `SHRINK`/`GROW` seal 校验（§4.2 第 3 步） | 未做 | 答辩不能声称「复用用户内存的零拷贝」 |
| job lease（AI 作业持有缓冲引用） | 未做 | 「job 在途也会阻止销毁」这条没有证据 |
| `embodied-buffer` 五文件套件 | 未建 | 文件布局与计划不一致（功能覆盖了大部分） |
| 跨进程 VMA / fork / exec / 部分 munmap（12/6） | 未测 | 生命周期只覆盖单进程单线程 |
| 10,000 次循环回账（12/11） | 未做 | 「长期运行不泄漏」缺证据 |
| HI 模式拒绝新低关键分配（12/10） | 未做 | 降级效果缺一条正向断言 |
| 注册即生效之后的四组重跑 | 未做 | 现有 32 run 数据对应的是「注册只记账」的旧行为 |
| Edge Agent（12/7–12/12） | 旧线有代码、未验证 | P3 整段空着 |

---

## 8. 下一步（建议顺序）

1. **对齐预算再重跑**（约 1 天）：把 `wl-controller` 注册画像的预算（`hi = min(2×work, period)`）与对照执行器传入的 `--runtime-hi-ns` 统一，然后重跑四组各 32 run。
2. **补两条硬缺口**（约 2 天）：HI 模式拒绝新低关键分配；单进程多映射 + 部分 munmap + 10,000 次循环。
3. **控制闭环**（约 2–3 天）：`wl-controller` 读感知摘要 → 算控制量 → 写执行器，10 ms 周期，记录周期违约、端到端延迟、跟踪误差。这是把「强实时」从调度数字变成机器人行为的唯一途径。
4. **C 组降级演示**（约 1 天）：过载时低关键任务被拒（EDQUOT）、关键任务继续达标。
5. 确认是否合并 xmj 最新线（远端 `xmj` 已强推为 `e6b965f`，本地只含旧线 `402a441`）。

---

## 9. 缩写与术语索引（速查）

| 缩写/术语 | 含义 |
| --- | --- |
| ABI | 应用与内核之间的二进制接口：命令号、结构体布局、错误码约定 |
| barrier（屏障） | 让多个进程/线程在同一起跑时刻开始工作的同步点 |
| CBS | Constant Bandwidth Server，恒定带宽服务器：按「预算/周期」给线程预留 CPU 的算法 |
| EDF | Earliest Deadline First，最早截止期优先：谁的截止期最早谁先跑 |
| EINVAL / ENOENT / EDQUOT / ENODEV / EPERM | 内核错误码：参数非法 / 不存在 / 配额超限 / 设备不存在 / 无权限 |
| errno | 系统调用失败时返回的错误编号 |
| fair（Fair 调度） | 普通的分时调度（CFS 一类），没有截止期概念 |
| HI / LO / RECOVERING | 我方的三档运行模式：超预算进入 HI（降级、限流低关键任务），连续正常后经 RECOVERING 回到 LO |
| invariant | 内核断言：某个条件必须成立，否则直接 panic |
| job lease（作业租约） | 一个作业运行期间对缓冲对象的「持有凭证」，租约未释放前对象不能被销毁 |
| memfd | 匿名内存文件，可被多个进程 `mmap` 共享 |
| mmap | 把一段物理内存映射进进程地址空间，之后像访问数组一样访问 |
| owner | 缓冲对象的归属者（在这里是注册线程的调度器身份号） |
| p50/p95/p99 | 响应时间分布的分位值（不是最坏值） |
| quota（额度） | 各类任务可用的内存上限，本实现：每类 4 MiB、全局 16 MiB，降级时按 500/750/1000‰ 缩放 |
| seal（封印） | 给 memfd 加的限制（如禁止收缩/增长），防止背后改变缓冲区大小 |
| SPSC ring | 单生产者单消费者环形缓冲：一个线程写、一个线程读，靠游标判断空/满 |
| TCG | QEMU 的纯软件翻译执行模式（比硬件虚拟化慢很多，时间数字偏悲观） |
| throttle（限流） | 调度器发现线程用超预算后，把它暂停到下一周期 |
| VMA | 进程地址空间里的一段映射记录（虚拟内存区域） |
| WCET | Worst-Case Execution Time，最坏执行时间（本报告没有声称任何 WCET 结论） |
| 代际句柄（generation） | 句柄里带一个「第几代」计数，槽位被复用后旧句柄自动失效 |
| 消融（ablation） | 故意关掉某机制再跑一遍，用来证明差异确实来自该机制 |
| 违约（miss） | 作业完成时间晚于其截止期 |
