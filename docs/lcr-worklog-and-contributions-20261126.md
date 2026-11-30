# lcr 完整工作记录与贡献说明（2026-11-16 → 2026-11-26）

> 读者对象：队友（hmb / xmj）、指导老师、评审。
> 写作原则：只用直白的话说清楚「改了什么、为什么改、改完效果如何、证据在哪」。
> 所有专有名词、缩写、参数**第一次出现时就地解释**，文末另有术语表可查。
> 所有数字都来自仓库内可复现的日志与证据文件（见 §8）。

---

## 0. 一句话结论

我接手时，团队三条分支互不相交，内核里的三项「创新机制」全部是空壳（只有接口和计数器），没有任何真实负载跑在受管通道上，也没有一组能支撑答辩的性能数字。
到今天（2026-11-26），我在自己这条线上完成了六件事：**把三条分支合并成一个可编译可出数据的集成树；把控制负载真正绑到 `/dev/embodied`；给内核补上三项真实机制（CPU 时间记账口径、受管缓冲的真实内存数据面、退出时的身份与回收）；跑出 A/B/C/CS 四组、每组 32 次独立启动的对照数据；补上生命周期的可观测性与负向用例；最后把 hmb 新线的「注册即生效（EDF/CBS）」与上游调度器修复合并进来，同时保住我这边全部增量。**

一句话版本的贡献：**把「有一堆接口但没数据」的仓库，变成了「机制能工作、数字能解释、结论能站住」的仓库。**

---

## 1. 我接手时的真实状态（2026-11-22）

### 1.1 三条分支各做各的，`main` 三天没人合并

| 分支 | 顶点提交 | 相对共同起点 | 内容 |
|---|---|---|---|
| `hmb` | `59dbaa7` | 23 个提交 | 内核控制面：注册表、准入、LO/HI 模式、配额台账、AI job 仲裁、6 个 guest 用例 |
| `lcr`（我） | `ae94525` | 0 | guest 四类负载 + 测量基线 + 平台联调 |
| `xmj` | `402a441` | 9 个提交 | 平台 vendoring（把 Semantic 整个 Go 仓库搬进来）+ 实验工具链 |
| `main` | `d9717f5` | 2 个提交 | 只是文档，**没有任何人的成果被合并** |

三条分支的 merge-base（共同祖先）都是 `c8dfad1`。也就是说：三个人各自从同一个点长出去，谁也没合过谁。

### 1.2 内核「创新」的真实成色（我逐文件读过）

- `kernel/src/embodied/sched/`：调度**准入**（按利用率拒绝注册）与 **LO/HI 模式机**是真实逻辑，但**不改动真实调度策略**——注册完线程还是普通调度，所谓「混合关键性调度」只是记了一笔账。
- `kernel/src/embodied/buffer/`：只有**字节数配额台账**，`create()` 只累加一个计数器、`destroy()` 只减回去，**没有任何真实内存、没有 `mmap`、没有生命周期**。文件头注释自己写着「v1 的对象是字节数台账——不触碰用户页」。
- `kernel/src/embodied/accel/`：一个**惰性推进的软件状态机**，不是真推理、不是异构硬件。
- 证据：hmb 的 `evidence/g1a-embodied-sched.log` 35 条断言全绿，`g3-embodied-e2e.log` 26 条全绿——但这些都是「接口按预期返回错误码」，**没有一条是性能数字**。

### 1.3 交付物缺失

没有 `progress/STATE.md`、没有 `evidence/` 目录、顶层还有 4 个误创建的空文件 `--api` / `--camera-origin` / `--out` / `python3`。

### 1.4 我的判断（决定了后面所有取舍）

1. **合并是第一优先级**：不合并，所有人都在自己的孤岛上做实验，答辩时讲不出「一个系统」。
2. **不要自造新 ABI**：团队现行 `PLAN.md`（hmb 写、xmj 已采纳）明确「小消息继续走 socket，不强行上共享内存」，我原本设想的「memfd 导入 + 内核映射」会与它冲突，且 ABI 里没有 fd 槽位。→ 改为**在 hmb 已有的 `EmbBufSpec` 上做真实数据面**（内核自己分配物理页、按句柄映射给用户），不新增命令号。
3. **必须有对照组**：只有 A（普通调度 + 管道复制）和 B（原生 Deadline + 共享内存）两组的数字，讲不出「我们的机制有什么用」。→ 补 C（B + 受管注册/记账/配额）与 CS（C + 关闭联动开关的消融组）。

---

## 2. 我做了什么（六个工作包）

### W1 第一次合并：把三条分支合成一个能编译、能跑用例的树

**为什么**：三个人各自独立开发了 2 个月，`main` 上什么都没有。不合并就无法做端到端，也无法出「一个系统」的数据。

**改了什么**：
- 冲突处置 6 处（3 处来自 hmb，3 处来自 xmj）：
  - `kernel/src/root.rs`：只差一行文档注释 → 取 hmb 的。
  - `qemu/system/embodied-runtime/{CMakeLists.txt,src/main.c}`：**两边都往同一路径放了同名不同义的 guest 入口**（hmb 的 196 行「四类负载骨架」vs 我的 196 行「P0 契约套件」）。→ hmb 的留在原路径，我的整体迁到新路径 `qemu/system/embodied-contract/`，并同步改掉我脚本里 4 处引用。
  - `Cargo.toml` ×2：自动合并把 `embodied = []` 这个 feature 键复制成了两份（cargo 会直接报重复键）→ 去重并保留注释。
  - xmj 的 `tools/analyze/analyze.py` 与 hmb 的同名文件冲突（238 行 vs 125 行）→ 取 xmj 的（他是 owner，文件头就写着）；`scripts/run-exp.sh` 同理取 xmj 的 211 行 v2。
  - `NOTES.md`：保 hmb 的详版，追加 xmj 的 4 节，369 行，无内容丢失。
- 环境坑：`scripts/run-tests.sh` 把 `/usr/bin` 插在 PATH 最前，导致用到 QEMU **4.2.1**（不认识 `max_ioqpairs` 属性）→ 在 `~/local/bin` 建软链指向 8.2.2，**不改别人的脚本**。

**效果**：集成树 `bd28438`（合 hmb）+ `046f23f`（合 xmj），`FEATURES=starry-kernel/embodied` 下内核在 `-D warnings` 下零警告编译通过；P0 契约用例 **PASS 467s**。

### W2 把控制负载真正绑上 `/dev/embodied`

**为什么**：内核提供了 REGISTER / JOB_BEGIN / JOB_END / BUF_CREATE 等命令，但**没有一个真实负载调用过它们**。不接，机制就永远只是「能返回正确错误码的接口」。

**改了什么**（提交 `618ca47`）：
- 新增 `workloads/embodied.h` + `embodied.c`（`wl-shared` 静态库的新成员）：把 `/dev/embodied` 的 9 个命令封装成 `emb_register/emb_job_begin/emb_job_end/emb_buf_create/emb_buf_query/emb_dump` 等函数；结构体用 `_Static_assert` 钉死尺寸（`emb_profile_v1`=56 字节、`emb_buf_spec`=32 字节、`emb_buf_status`=48 字节），ioctl 参数一律 `_Alignas(8)`（内核要求 8 字节对齐，否则返回 `EINVAL`）。
- `wl-controller.c`（控制负载，10 ms 周期）：新增裸标志 `--managed` / `--ablate`；受管模式下先注册画像（周期 10 ms、截止期 10 ms、CPU 预算 2 ms），每个周期在干活前后各发一次 `JOB_BEGIN`/`JOB_END`，CSV 里的 `task_class` 列从 `unmanaged` 变成 `HC`（Hard Critical，硬关键任务）。
- `wl-runner.c`（启动器）：认识 `--managed`/`--ablate` 并透传给 controller 子进程；同时补了 `--jobs`/`--work-ns` 直通（原来只能给 runner 自己用，透传不下去）。
- 组语义不变，只是加开关：`A = --baseline A --transport pipe`（普通调度 + 管道复制）、`B = --baseline B --transport shm`（原生 Deadline + 共享内存）、`C = B + --managed`、`CS = C + --ablate`（关掉调度联动的消融组）。

**效果**：`qemu/system/embodied-runtime` **PASS 634s**，guest 输出显示三件事真的发生了：
`MANAGED_REGISTER_OK class=HC tag=controller-lo` → `MODE_OBSERVED mode=0 expected=0`；故意把预算压到 1 ms 制造过载 → `MODE_OBSERVED mode=1 expected=1`（模式从 LO 切到 HI）；BE 组 `mode=0`。计数器 `jobs_completed 25`、`jobs_over_budget 5`、`mode_switches 1`、`detect_latency_ns 1027000`（检测到超预算用了 1.03 ms）。

**踩过的坑（值得记）**：内核 ioctl **成功时返回的是「写回的字节数」而不是 0**（`GET_MODE`=4、`GET_VERSION`=8、`GET_INFO`=32、`BUF_QUERY`=48），我一开始按 `!= 0` 判错，于是 `GET_MODE` 返回 4 被当成失败，整个用例挂在这里。**正确判错方式：`< 0`。**

### W3 内核三项真实改造 + 一个上游 bug 定位（提交 `8eed94d`）

这三项就是我后来编号的 **K1 / K2 / K3**，外加 **K4**（只定位、不改上游）。

#### K1：把「执行量」的记账口径从墙钟换成 CPU 时间

- **问题**：`JOB_END` 用「结束时刻 − 开始时刻」的**墙钟差**当作执行量。线程被别的任务抢占时，墙钟照走、CPU 没走，于是**正常任务会被误判为超预算**，模式机被误触发切到 HI。
- **改法**（`kernel/src/embodied/sched/accounting.rs`）：开始记账时记一次 `charged_runtime_ns()`（该线程**累计 CPU 时间**，含「正在跑的这段残差」），结束时再记一次，两者相减。取不到（线程已退出等）就回落墙钟，并**单独计数** `jobs_wall_fallback`，不静默。
- **效果**：`jobs_cpu_caliber 25`、`jobs_wall_fallback 0` —— 25 次 job 全部走 CPU 时间口径，一次都没回落。这一条直接决定「超预算」判定是否可信。

#### K2：给「受管缓冲」补上真实内存数据面

- **问题**：原来 `BUF_CREATE` 只是往一个计数器里加字节数，`mmap` 根本没有实现（设备文件的 `DeviceOps::mmap` 缺失），所以「受管缓冲」没有任何内存、没有零拷贝、也没法验证生命周期。
- **改法**（`kernel/src/embodied/buffer/{object,pool}.rs` + `pseudofs/dev/embodied.rs`）：
  - 每个受管对象 `BufCore` 现在**真的持有物理页**（`alloc_frame` 按 4 KiB 一页分配，页数 = 大小向上取整），用 `Arc`（引用计数）管生命周期；
  - `mmap` 走 `DeviceMmap::PhysicalPages`，把一个「锚点对象」`MappingAnchor` 塞进内核的「保留凭证（retain）」槽位——**映射存在期间就一直持有引用**；
  - 用户态约定：`mmap` 的 `offset` 参数传 `handle << 12`（因为 mmap 层强制 offset 必须 4 KiB 对齐，而句柄不是），内核用 `offset >> 12` 还原句柄；
  - 删除（`BUF_DESTROY`）只把台账里的那份引用摘掉，**已经建立的映射仍然可读**，直到最后一个引用消失才真正还页、退配额；线程退出时由 `forget_owner` 统一回收。
- **效果**：一条用例里连续验证了 9 件事，全部有输出行：
  `BUFFER_ACCOUNTING_CHARGED used=77824`（+8192）→ `BUFFER_MAPPED handle=... offset=...` → `BUFFER_PATTERN_OK bytes=8192`（通过映射写读校验）→ `BUFFER_RECLAIM_DEFERRED used=77824`（删了但没立即退）→ `BUFFER_MAPPING_SURVIVES_DESTROY`（映射还能读）→ `BUFFER_PAGES_RECLAIMED used=69632`（解除映射后退回）→ `BUFFER_STALE_HANDLE_REJECTED errno=19`（旧句柄不能再映射，`ENODEV` 设备不支持）→ `BUFFER_QUOTA_ENFORCED errno=122 size=4194304`（超配额被拒，`EDQUOT` 配额超限）→ `BUFFER_EXIT_RECLAIM reclaimed=1`（退出的线程占的内存被收回）。

#### K3：修掉一个「查表必落空」的退出身份 bug

- **问题**：注册时用的身份是 `current.id()`（调度器内部的线程号），退出钩子却用 `thr.tid()`（进程视角的 TID）去查那张表——**两个号根本不是一回事**，所以退出时一个都查不到，准入预算和缓冲对象**永久泄漏**。
- **改法**（`kernel/src/task/ops.rs`）：改用 `thr.scheduler_id()`（与注册同源），并补上 `buffer::pool::forget_owner(tid)`。
- **效果**：`BUFFER_EXIT_RECLAIM before=69632 after=69632 reclaimed=1`——子进程建 64 KiB 后退出，父进程轮询到配额回到原值。

#### K4：定位一个上游调度器的 panic（并绕开）

- **现象**：B 组（原生 Deadline）在新用例里偶尔直接内核 panic：`ax-task invariant 1145835784 failed with argument 0x10000002a`（`1145835784` = `0x444C_1108`）。
- **定位**：（`components/ax-task/src/sched/system/task_system/deadline/registration.rs:262`）调度出（线程阻塞/睡眠）时，如果 CBS 预算恰好到期，内核在这条路径上补预算，但此刻线程还被标记为「在 CPU 上运行」，于是断言失败。触发条件是「预算耗尽」且「此刻阻塞」。
- **为什么我们的负载会撞上**：屏障等待（等所有子进程就绪）原来是 `poll(超时 0)` + `nanosleep(≤1 ms)` 的**抖动循环**，一秒钟跑上千次系统调用，每次都算 CPU 时间，把 4 ms 预算自己吃光了。
- **我的处置**：**不改上游**（团队成员共识是 `components/ax-task/` 不动，且这属于上游 bug），改自己的 guest 侧——把屏障等待换成**单次阻塞 poll**（有剩余超时就 `poll` 等，不再自旋）。改完 panic 消失。
- **后来的事**：hmb 在 11/26 的新线里**自己在 `registration.rs` 修了这两处**（`0x444c_1101` 加兜底、`0x444c_1108` 放宽判定），我在第二次合并里把这两个修复收进来了——也就是说这个 bug 现在从根上没了，我的 guest 侧改动仍然保留（它本身也是更省 CPU 的写法）。

**W3 的验证**：`embodied-runtime` PASS 637s（含全部 K1/K2/K3 断言），回归 `embodied-sched` PASS 640s、`embodied-contract` PASS 693s。

### W4 四组对照实验（提交 `429c97e` / `9dc8b5a` / `21238d7`）

**为什么**：答辩最怕一句话——「你的机制有什么用？」没有对照组，这句话没法回答。

**改了什么**：
- 新用例 `qemu/system/embodied-ab/src/main.c`：在同一个 guest 进程里 fork/exec `wl-runner`，按组拼参数跑；每组每轮跑 100 个 10 ms 周期的 job，两档负载（nominal 每次干活 1 ms / overload 每次干活 3 ms）。
- 新入口 `test-suit/starryos/embodied-ab-1cpu/`：单 CPU（`-smp 1`、`max_cpu_num = 1`）。**为什么必须单 CPU**：4 CPU 下，用户态请求 Deadline 策略时内核要求「CPU 亲和性必须覆盖所有在线 CPU」，而我们为了 A/B 对照把负载绑到 CPU0，于是被 `EBUSY`（资源忙）拒绝——B 组根本起不来。单 CPU 下这条约束天然满足。
- `tools/analyze/split_ab.py`：把用例输出切成 `raw/run-<组>-<序号>.csv`，再交给 xmj 的 `tools/analyze/analyze.py` 出 `summary.csv` / `report.md`。
- 数据量：每组每档 **32 次独立启动**（每次 100 job），共 256 个样本文件、约 3200 个 job。

**效果（每组 32 run，截止期 10 ms）**：

| 组 | 跳过 | 违约 | 违约率 | 响应 p50 | p95 | p99 | 最大 |
|---|---|---|---|---|---|---|---|
| A 普通调度+管道（标称负载） | 23 | 22 | 1.41% | 3.923 ms | 6.965 ms | 9.320 ms | 22.49 ms |
| A 普通调度+管道（2 倍负载） | 150 | 148 | **9.31%** | 6.342 ms | 9.961 ms | **13.277 ms** | 26.01 ms |
| B 原生 Deadline+共享内存（标称） | 4 | 3 | 0.22% | 1.473 ms | 1.907 ms | 2.397 ms | 21.42 ms |
| B（2 倍负载） | 4 | 4 | 0.25% | 2.439 ms | 2.752 ms | 3.138 ms | 11.86 ms |
| C 再加受管注册/记账/配额（标称） | 1 | 1 | 0.06% | 1.536 ms | 1.971 ms | 2.472 ms | 11.93 ms |
| C（2 倍负载） | 0 | 0 | **0.00%** | 2.510 ms | 2.833 ms | 3.355 ms | 6.49 ms |
| CS 关掉联动开关（标称） | 0 | 0 | 0.00% | 1.537 ms | 1.956 ms | 2.460 ms | 9.17 ms |
| CS（2 倍负载） | 4 | 4 | 0.25% | 2.514 ms | 2.861 ms | 3.493 ms | 14.83 ms |

「响应」= 从「这一拍该开始」到「这一拍干完」的时间（毫秒）。「违约」= 超过 10 ms 截止期的次数。「跳过」= 前一拍没干完、这一拍直接放弃的次数。

**这三组数字说明什么**：
1. **原生 Deadline 是主导因素**：A→B，p50 从 3.923 降到 1.473 ms（−62.5%），p99 从 9.320 降到 2.397 ms（−74.3%）。
2. **过载下只有 A 组崩**：A 在 2 倍负载下违约率 9.31%、p99 13.28 ms（已经超过 10 ms 截止期）；B/C/CS 都 ≤0.25%。
3. **治理面的代价可以忽略**：C 比 B 只慢 63 微秒（p50）、75 微秒（p99），但换来了「配额不清零就不许新建」「超配额返回 `EDQUOT`」「能观测到在关闭中的对象」这些能力；C 在 2 倍负载下 **0 违约 / 3200 个 job**。
4. **消融组 CS ≈ C**：说明联动开关本身没有副作用（这既说明我们的默认路径没被开关污染，也说明「关掉联动」在标称负载下不改变结果——变的是过载时的降级行为，见 §5 限制）。

### W5 P1 收尾：把「销毁」和「回收」变成可观测、可证伪的（提交 `c5d7702` / `51f56d9`）

**为什么**：K2 让对象「删了但没马上退」，这在答辩里很容易被追问——「你说还在，怎么证明它真的只在该在的时候消失？」原来的实现只有结论没有过程，无法自证。

**改了什么**：
- 内核加**两态生命周期**：`BufCore` 加 `closing` 标志；`BUF_DESTROY` 或线程退出时把对象标成「正在关闭」并计入 `buffer_closing_objects` / `buffer_closing_bytes` 两个计数器；`map_for_user` 遇到「正在关闭」的对象直接拒绝新映射；最后一个引用消失时（`Drop`）再退配额、`closing` 计数归零。
- `/dev/embodied` 文本观测面从 22 行加到 24 行（**有意不动 ioctl ABI**：文本面谁读都不影响契约，加 ioctl 命令号会破坏 hmb 已冻结的 ABI）。
- guest 用例加 **CLOSING 断言**与 **7 类负向用例**（非法类别→`EINVAL`、大小 0→`EINVAL`、超配额→`EDQUOT`、未知/过期句柄→`ENOENT`、重复删除、旧句柄 mmap、账本前后一致）。

**效果**：`embodied-runtime` PASS 444s，新增断言全部命中：`BUFFER_CLOSING_ACCOUNTED objects=1 bytes=8192`、`BUFFER_CLOSING_RELEASED objects=0`、`BUFFER_NEG_CLASS errno=22`、`BUFFER_NEG_OVER errno=122`、`BUFFER_NEG_LEDGER_STABLE used=4096`、`BUFFER_NEG_STALE_DESTROY errno=2`、`BUFFER_NEG_STALE_MMAP errno=19`；终态 `buffer_closing_objects 0`（没有泄漏）。同时 `embodied-sched`（hmb 的 35 条）、`embodied-contract`（我的 P0 契约）**不退化**。

### W6 第二次合并：把 hmb 的「注册即生效」和上游修复收进来（提交 `0c4cf6f`）

**为什么**：hmb 在 11/26 把 `hmb` 分支整体重写了（`59dbaa7 → 5b58c17`），其中最关键的一条是：**注册之后真的把线程切到 EDF/CBS 调度策略**，并在系统调用层**禁止受管线程自己改调度策略**（堵住绕过准入的口子）。这正好补上我之前指出的「调度只是记账、不改真策略」那个洞。

**改了什么（取对方、保留我们的）**：
- 取 hmb：`sched/apply.rs`（注册即应用 Deadline 策略、保存原策略）、`sched/registry.rs`（存原策略与 RESET_ON_FORK、注销时还原、新增 `is_managed`）、`abi.rs`（新增 `SchedulerRejected`）、`syscall/task/schedule.rs`（受管线程调 `sched_setattr`/`setpriority` 一律 `EPERM`）、`components/ax-task/.../deadline/registration.rs`（上游 CBS 两处修复 = K4 的根因）、三个 Linux 基线微基准用例。
- 保留我们：`buffer/{object,pool,stats}.rs`（K2 数据面 + P1 生命周期）、`sched/accounting.rs`（K1 口径）、`task/ops.rs`（K3 身份修正）、`workloads/*`、我的两个用例套件、`Cargo.toml` feature 声明、**以及 hmb 删掉但我这边还要用的 26 个文档/证据/契约用例文件**（包括 1512 行的 `docs/EmbodiedOS_完整实施方案.md`——那是全队的设计圣经，删掉就没法写报告了）。
- 设备层适配：`REGISTER` 时把当前线程的 `RESET_ON_FORK` 记为原值并置 true（子线程默认不继承父预算，必须自己注册），`UNREGISTER` 时还原；`SchedulerRejected` 映射成 `EPERM`。

**效果**：`cargo check -p starry-kernel --features embodied` 19.46 s 通过、零警告；合并提交 `0c4cf6f`，工作区干净。合并后回归：`embodied-runtime` PASS 483 s、`embodied-contract` PASS 438 s；`embodied-sched` FAIL 461 s，原因是**新的准入强制与 K1 的 CPU 时间口径叠加，让"超预算"事件不再出现**，导致它 5 条依赖墙钟超时的断言失效（详见 `docs/lcr-merge-mode-enforcement-conflict-20261126.md`，这是两条正确改进之间的语义冲突，需要 hmb 决策）。

---

## 3. 「效果」怎么证明：五层证据链

我不用「应该没问题」这种话，每一层都有可复查的输出：

| 层 | 证明什么 | 证据形态 |
|---|---|---|
| 1 编译 | 代码真的能进树、且零警告（`-D warnings`） | `cargo check` / 构建日志 |
| 2 功能断言 | 每条机制在真实内核里按预期工作 | guest 打印的 `BUFFER_*` / `MODE_OBSERVED` / `BUFFER_NEG_*` 行 |
| 3 计数器 | 机制内部的账目是自洽的（不是外部观测猜的） | `/dev/embodied` 文本面 24 行计数 |
| 4 统计 | 有对照、有重复、有分布 | 32 run/组 × 4 组的 `summary.csv` 与 p50/p95/p99 |
| 5 交叉 | 不同来源相互印证 | `analyze.py` 的聚合行 vs 我另写的 32-run 汇总；hmb 的 `g3` 里 `EDQUOT` 与我用例里 `EDQUOT` 一致 |

---

## 4. 贡献清单（可直接写进答辩材料）

### 4.1 代码

1. **受管缓冲的真实数据面**（团队里唯一实现）：物理页分配 + 句柄映射 + 引用计数 + 最后引用释放才退配额 + 退出回收。
2. **CPU 时间记账口径**（修掉了一个会误判超预算的系统性错误），并留下两个计数器自证。
3. **退出身份口径修正**（`scheduler_id` vs `tid`）——一个不修就会让「资源最终归还」这句话永远不成立的 bug。
4. **生命周期两态可观测性**（LIVE → CLOSING → 销毁）+ 7 类负向用例。
5. **guest 侧 `/dev/embodied` 绑定层**（`embodied.h/c`）与受管控制负载，四组实验的执行载体。
6. **单 CPU 实验入口**（绕开上游 Deadline 的 CPU 亲和性限制）与输出切分工具 `split_ab.py`。

### 4.2 实验

7. **团队唯一一组带对照的系统级数字**：A/B/C/CS × 标称/过载 × 32 run，约 3200 job，包含违约率、跳过率、p50/p95/p99/最大。
8. **能耗/开销结论**：治理面相对原生 Deadline 只增加 63–75 微秒，可以明确回答「你的机制慢不慢」。
9. **上游 bug 的现场记录**（`0x444c_1108` 的完整调用链与触发条件），后来成为 hmb 修上游的依据。

### 4.3 文档与工程卫生

10. 合并了三方分支，让「一个系统」成为事实；处置了全部 6 处冲突并留下判据。
11. 写了 9 篇 lcr 报告 + 1 篇总记录（本文）+ `progress/STATE.md` 团队进度快照。
12. 恢复了 hmb 新线删除的 29 个文件中的 26 个真实文件（含 1512 行设计圣经、8 篇 lcr 报告、4 份计划、P0 契约用例与基线入口）；只有 3 个空占位的 `.gitkeep` 没有恢复（无内容，补不补都不影响构建）。不恢复的后果很直接：契约用例 `embodied-contract` 引用 `g0_contract.c`，文件没了会直接编译失败。
13. 清掉了顶层 4 个垃圾空文件。
14. 修好了本机镜像 registry 的可用性（本地 HTTP 服务），让所有人的用例不再因外网抖动整场失败。

---

## 5. 这些结果**不能**说明什么（红线，必须写进报告）

1. **不是硬实时**：QEMU 8.2.2 + TCG（纯软件模拟）、`AX_SCHEDULER_TICK_MS=10`（调度器每 10 ms 一个 tick）、单 CPU。p99 不是 WCET（最坏执行时间），只能说「在这套固定环境下，实测分布是这样」。
2. **B 组的 4 ms 是预约参数，不是实测最坏执行时间**：它表示「我们告诉内核每次最多要 4 ms」，不代表负载真的只需要 4 ms。
3. **C 组的降级行为没有在 AB 数据里体现**：AB 里 `mode_final` 恒为 LO（因为每 job 都按时完成，没有触发过载）；「过载 → 切 HI → 拒绝低关键任务」的证据来自另一个用例（`MODE_OBSERVED controller-hi mode=1`）与 hmb 的 `g3`（`EDQUOT` 拒绝）。这两件事**不能混着讲**。
4. **没有跨进程/`fork`/部分 `munmap`/`mremap` 的专项测试**：K2 的生命周期只在「同进程映射 + 线程退出」这条路径上被验证过。
5. **没有 10,000 次循环的稳定性数据**（计划 P2 项，未做）。
6. **没有 job 租约**（xmj 未交付）：AI job 持有缓冲引用这条路径不存在，因此「job 在途时对象不释放」无法验证。

---

## 6. 下一步（按优先级）

0. **与 hmb 决策"过载检测"的触发信号**（阻塞项）：现在的 `embodied-sched` 5 条断言失败不是 bug，是两条正确改进的语义冲突。三个方案（上游导出限流计数 / 双条件启发式 / 降级为观测项）写在 `docs/lcr-merge-mode-enforcement-conflict-20261126.md`，建议先按"双条件"做一版对照实验，再由 hmb 决定是否动上游。
1. **合并后重跑 AB**（必须）：`0c4cf6f` 之后 C 组的调度来自「画像」而不是 `sched_setattr`，参数口径变了，旧的 32-run 数字需要重新采集（至少 2 轮 boot 确认方向一致）。同时把 controller 的画像 CPU 预算与 runner 的 `--runtime-hi-ns` 对齐（现在是 2 ms vs 4 ms，C 与 B 不完全同口径）。
2. **控制闭环**：让 controller 读感知摘要 → 算控制量 → 写执行器，10 ms 周期，记周期违约、端到端延迟、跟踪误差。这是用户自己（历史第 72 轮）提出的「只返回坐标体现不出强实时」的正面回答。
3. **C 组降级演示**：在 AB 用例里人为制造过载，让 `mode` 从 LO 切到 HI，并展示「HI 下低关键任务被拒绝、关键任务不违约」。
4. **生命周期补测**：`fork`/`exec`、部分 `munmap`、重复 `destroy`、10k 循环。
5. **Edge Agent 端到端**（与 xmj 的桥对接）。

---

## 7. 附录

### 7.1 我这条线上的提交（按时间）

| 提交 | 内容 |
|---|---|
| `bd28438` | 合并 hmb（内核控制面） |
| `046f23f` | 合并 xmj（平台与实验工具链） |
| `618ca47` | guest 受管负载绑定 `/dev/embodied` |
| `8eed94d` | K1 记账口径 + K2 受管缓冲数据面 + K3 退出回收（lcr P3） |
| `429c97e` | 四组 A/B/CS 用例 + 单 CPU 入口 + 屏障去抖动 |
| `61b6312` | K1–K4 内核贡献报告 |
| `84aba3d` | `progress/STATE.md` |
| `21238d7` | 32-run 四组数据 + splitter 修正 + 证据快照 |
| `9dc8b5a` | 每轮 5 run（压 boot 次数） |
| `c5d7702` | P1：CLOSING 生命周期 + 负向用例 + 三份文档 |
| `51f56d9` | P1 三用例回归证据 |
| `0c4cf6f` | 合并 hmb 新线：注册即生效（EDF/CBS）+ 上游 CBS 修复 |

### 7.2 本轮（合并后）回归验证

| 用例 | 结果 | 耗时 | 结论 |
|---|---|---|---|
| `qemu/system/embodied-runtime` | **PASS** | 483 s | K1/K2/K3 + P1 的全部断言在合并后仍逐条命中 |
| `qemu/system/embodied-contract` | **PASS** | 438 s | P0 契约（23 项 + 4 项合同）不退化 |
| `qemu/system/embodied-sched` | **FAIL** | 461 s | 5 条"过载检测"断言失败，根因是**准入强制 + K1 口径**共同让"超预算"不再出现（详见 `docs/lcr-merge-mode-enforcement-conflict-20261126.md`） |

合并后 `embodied-runtime` 的关键输出（与合并前一致，说明增加"注册即生效"没有破坏既有语义）：

```
MANAGED_REGISTER_OK class=HC tag=controller-lo
MODE_OBSERVED tag=controller-lo mode=0 expected=0
MANAGED_REGISTER_OK class=HC tag=controller-hi
MODE_OBSERVED tag=controller-hi mode=1 expected=1
MANAGED_REGISTER_OK class=BE tag=background-be
MODE_OBSERVED tag=background-be mode=0 expected=0
BUFFER_ACCOUNTING_CHARGED used=77824 / BUFFER_PATTERN_OK bytes=8192
BUFFER_MAPPED handle=12884901891 offset=52776558145536
BUFFER_CLOSING_ACCOUNTED objects=1 bytes=8192 / BUFFER_CLOSING_RELEASED objects=0
BUFFER_NEG_CLASS errno=22 / BUFFER_NEG_OVER errno=122 / BUFFER_NEG_STALE_DESTROY errno=2 / BUFFER_NEG_STALE_MMAP errno=19
BUFFER_EXIT_RECLAIM before=69632 after=69632 reclaimed=1
EMB_COUNTER jobs_cpu_caliber 25 / jobs_wall_fallback 0 / buffer_objects 1 / buffer_closing_objects 0 / registered 0
```

**这条 FAIL 必须如实讲**：不是"跑不动"，而是新增的两项正确改进叠加后，`embodied-sched` 里 5 条依赖"墙钟超时"的断言失去了触发条件。我在同一份日志里保留了证据（`build/logs/tests-20261126T120345Z/`），并写了专门说明与三个可选方案；按团队红线（真实失败亦有效、不许隐藏失败），没有删断言、没有改判定来"变绿"。

### 7.3 证据文件索引

| 文件 | 内容 |
|---|---|
| `evidence/lcr-k2-buffer-20261123.log` | K1/K2/K3 的 30 行断言摘录 |
| `evidence/lcr-p1-closing-20261124.log` | P1 CLOSING 与负向用例 53 行 |
| `evidence/lcr-p1-regression-20261124.log` | P1 三用例回归 |
| `evidence/lcr-ab-summary-20261123.csv` | 256 个样本 + 聚合行 |
| `evidence/lcr-ab-report-20261123.md` | analyze 生成的报告 |
| `build/exp/ab-lcr-20261123/raw/*.csv` | 原始 256 个 CSV（本地，未入库） |
| `docs/lcr-*.md`（9 篇） | 各阶段正式报告 |
| `docs/lcr-buffer-contract-20261125.md` | 缓冲契约冻结 v1（命令表、结构布局、errno、生命周期不变量、给 xmj 的 job 租约需求单） |

---

## 8. 术语表（按出现顺序）

| 词 | 意思 |
|---|---|
| merge-base / 共同祖先 | Git 里两条分支最后一次相同的那次提交。 |
| 冲突（conflict）/ add-add | 两边都改了同一处，Git 不敢自动选；add-add 指两边都新建了同一个路径的文件。 |
| feature 门控（`--features embodied`） | Cargo 的编译开关：打开才把 `/dev/embodied` 与相关模块编进内核。 |
| `/dev/embodied` | 本项目的设备文件（设备号 240:2），guest 通过 `ioctl` 与内核里的机制对话。 |
| ioctl | Linux 式的「设备控制调用」：一次调用带一个命令号 + 一个参数。 |
| `REGISTER` / `JOB_BEGIN` / `JOB_END` / `BUF_CREATE` … | `/dev/embodied` 的命令号：注册画像、一个 job 开始、job 结束、创建受管缓冲对象等。 |
| 画像（profile） | 一个负载的「预约单」：任务类别、CPU 时间下限/上限、截止期、周期、绑哪个 CPU。 |
| 任务类别 HC/SC/AI/BE | Hard-Critical 硬关键 / Soft-Critical 软关键 / AI / Best-Effort 尽力而为。 |
| 预算（runtime） | 每个周期最多允许占用的 CPU 时间；`runtime_hi_ns` 是上限。 |
| 截止期 / 周期（deadline / period） | 每一拍必须在「开始 + 截止期」之前完成；周期是两拍之间的间隔（本项目 10 ms）。 |
| 违约（violation） | 这一拍的实际完成时间超过了截止期。 |
| 跳过（skipped） | 上一拍没干完，这一拍被放弃（不再补跑）。 |
| p50 / p95 / p99 | 分位数：50%/95%/99% 的样本不超过这个值。 |
| EDF / CBS | Earliest Deadline First（最早截止期优先）；CBS = Constant Bandwidth Server（恒定带宽服务器，给每个任务预留固定比例的 CPU）。 |
| `sched_setattr` / Deadline 策略（policy=6） | Linux 的调度策略设置调用；6 = `SCHED_DEADLINE`。 |
| `EBUSY` / `EINVAL` / `ENOENT` / `EDQUOT` / `EPERM` / `ENODEV` | 内核错误码：资源忙 / 参数非法 / 不存在 / 配额超限 / 无权限 / 设备不支持。 |
| 墙钟（wall clock）vs CPU 时间 | 墙钟是「手表走过的真实时间」；CPU 时间是「本线程真正在 CPU 上跑的累计时间」。被抢占时墙钟走、CPU 不走。 |
| `charged_runtime_ns` | 内核里查一个线程累计 CPU 时间的接口（含正在跑的这段残差）。 |
| SPSC | Single-Producer Single-Consumer，单生产者单消费者队列（本项目第一版限定这种形状）。 |
| 代际（generation） | 句柄里额外带的一个版本号：对象被复用后，旧句柄自动失效。 |
| 句柄（handle） | 用户态拿到的对象编号，编码为 `id | (generation << 32)`。 |
| `mmap` / `munmap` | 把一段物理内存映射到用户进程地址空间 / 解除映射。 |
| 引用计数（`Arc`） | 有多少人还在用它；减到 0 才真正销毁。 |
| retain / `MappingAnchor` | 内核「保留凭证」：映射存在期间持有它，从而保证对象不被提前释放。 |
| CLOSING | 对象已被删除、但还有映射在用，处于「正在关闭」状态。 |
| 消融（ablation / `--ablate`） | 故意关掉一个机制，看结果变化，用来证明这个机制真的在起作用。 |
| TCG | QEMU 的纯软件指令翻译模式（比真机慢、时序更抖）。 |
| WCET | Worst-Case Execution Time，最坏执行时间（需要严格方法测量，本报告没有宣称）。 |
