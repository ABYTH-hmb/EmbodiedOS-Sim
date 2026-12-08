# 代码全解析 ② 调度域 —— sched/（admission · mode · accounting · registry · apply + manager/stats）

> 系列：EmbodiedOS 代码全解析 · 2026-11-25 · 基于 hmb 分支 `5b58c1728`
> 本篇覆盖创新一（混合关键性调度）的内核实现 + 三个模块共用的 manager（策略总线）/stats（观测面）。共约 900 行 Rust。

---

## 1. 调度域要解决的问题

机器人上同时跑着：100Hz 的运动控制（慢一步机器人就晃）、图像感知（偶尔可以降帧）、AI 推理（可以排队）、日志（随时可牺牲）。Linux 的 Fair 调度对它们一视同仁——资源不够时谁被挤掉全凭运气。本域的方案：**让每个负载先"亮明身份"（注册画像），内核根据身份做准入、预算控制和过载模式管理**。

## 2. manager.rs（71 行）——三模块的"策略汇合点"

这是理解三模块联动的钥匙。它只有两个职责：

### 2.1 消融开关的持有者

`ABLATION` 位图 + `set_ablation()`（未知位直接拒绝——防止实验配置手滑把 C 组跑成 C-S 组）。**这是 P4 对照实验的运行时开关，不是编译开关**：两组跑同一份二进制，排除编译差异。

### 2.2 降级策略总线（最精妙的设计决策）

```rust
pub fn degrade_level() -> u32 {      // HI→2, RECOVERING→1, LO→0；消融打开时恒 0
pub fn class_allowed(class) -> bool { // 等级2: 只放行HC/SC；等级1: 拒绝BE
pub fn quota_scale_per_mille() -> u64 { // 等级2: 500‰; 等级1: 750‰
```

模式由 sched::mode 产出，buffer 和 accel 在**各自入口**调用这三个函数消费——而不是 buffer/accel 直接 import sched 内部。为什么：**避免三个模块互相 import 成环**；消融逻辑只写一处（`degrade_level` 开头判消融位，打开时对下游恒报"正常"），三模块天然获得一致的 C-S 行为。这就是注释说的"策略汇合点"：模式→类别准入→配额缩放，一条总线分发。

`init()` 里调 `buffer::pool::init()`（lcr 的预填充）——accel 无需预填充，零初始化即可。

## 3. admission.rs（148 行）——利用率准入台账

### 3.1 判据

**Σ 保证预算/T ≤ 700‰**（定点千分比，内核无浮点）。保证预算的取法有讲究：**HC/SC 按 runtime_hi 计**（HI 模式必须保得住，所以要按大的预留），**AI/BE 按 runtime_lo 计**（它们过载时会被牺牲，只需保 LO 消耗）。一行 `guaranteed_budget()` 实现这个关键语义。

### 3.2 事务式实现（方案 §9.3 的"预占→校验→提交/回滚"）

- 数据结构：`LEDGER: [Option<UtilEntry>; 64]`（**定长表 + 自旋锁，锁内零分配**）+ 全局 `USED_PER_MILLE` 原子计数。
- `admit()`：锁内"查重 → 算新总量 → 判上限 → 落台账"，失败路径**不写任何东西**——不需要外部回滚调用。拒绝计 `DENIED++`。
- `re_admit()`（UPDATE 用）：锁内"先减旧预算再加新预算"，不可行则台账未动、原样返回——失败无痕。
- `release()`：注销时把该 tid 的千分比还回去。
- **与 registry 的锁序约定**（注释明确写了）：准入判定在注册表锁**外**调用，两把锁不嵌套——这是死锁防御的设计承诺。

## 4. mode.rs（157 行）——LO/HI/RECOVERING 状态机

之前已详读核心，这里补齐结构：

- 存储：`static MODE: AtomicU32`——**单个原子字，swap 切换，失败重读**，无锁热路径（注释：不持管理锁等待调度器）。
- 转换：LO --(job 执行量 > runtime_hi，即过载)--> HI --(连续 W 个 job 在预算内)--> RECOVERING --(再连续 W 个)--> LO。测试 W=4，产品建议 K=100。
- **RECOVERING 是真实的中间态**，不是瞬间路过的标签：半恢复期降级策略仍在（等级 1），要第二个窗口全绿才彻底回 LO。这防止负载在临界点抖动时模式来回打摆。
- **三元时延观测**（直接给报告"检测/切换/恢复"章节用）：`detect_latency_ns`（超支→被检测的滞后）、`switch_latency_ns`（检测→切换完成）、`recovery_latency_ns`（进 HI→回 LO 总时长）。
- 入口是 `mode::report_job_end(elapsed, budget, tid)`——由 accounting 在每个 job 结束时喂数据。

## 5. accounting.rs（102 行）——job 级执行量计账

- 数据结构：`JOBS: [Option<JobSlot>; 64]`（与注册表同容量 64，锁内不分配）。JobSlot = {tid, seq, begin_ns}。
- `job_begin(tid)`：先查注册表（**未注册线程不许开 job**）；同 tid 已有在途 job 拒绝（NoActiveJob——保证 BEGIN/END 严格配对）。
- `job_end(tid)`：算 `now - begin` 差值 → `JOBS_COMPLETED++` → 超 runtime_hi 则 `JOBS_OVER_BUDGET++` → **喂给 mode::report_job_end 做过载判定** → 返回执行量供测试断言。
- 一个如实标注的技术妥协（注释自认）：差值用单调时钟近似执行量，测量窗口内假设线程连续执行。与调度器级 `runtime()` 差值相比这是**保守上界**（被抢占的时间会被算进去，对 job 偏严格）——用于过载检测够用，正式报告须注明口径。

## 6. registry.rs（224 行）——已准入画像注册表

### 6.1 安全语义（三条红线）

1. **只许注册"当前线程"自己**——不接受任意 tid。防止用户态把别的线程变成 HC（提权）。
2. **HC 需要特权**（`privileged` 参数，设备层从 euid==0 传入）。
3. 幂等语义明确：重复注册 EEXIST、重复注销 ENOENT——调用方重试不会产生第二条注册。

### 6.2 注册事务的完整回滚链（本文件最重要的 30 行）

```
register_inner:
  validate ──失败→ 返回（无状态变化）
  查重（表锁内）──重复→ 返回
  admission::admit（准入锁，锁外于表锁）──失败→ 无痕返回
  apply::apply_current（把 Deadline 策略设到上游调度器）──失败→ admission::release（回滚准入）
  insert（落表）──失败(容量满)→ restore_policy + admission::release（双重回滚）
```

每一步失败都把之前各步的副作用逐一撤销——这是"**失败不留部分状态**"的完整实现，也是答辩讲"事务式注册"的具体证据。UPDATE 路径同理：re_admit 失败→画像不动；apply 失败→re_admit 换回旧值（还带 `debug_assert` 保证旧画像必然可恢复）。

### 6.3 退出清理的两条路径

`unregister()`（主动，错误要报、计入拒绝统计）与 `forget(tid)`（进程退出路径调用，**静默**——清理不产生错误）。后者由设备层在进程退出时触发，保证崩掉的进程不留僵尸注册、不泄漏准入预算。

### 6.4 观测面

`online()`（当前注册数）、`rejected()`（累计拒绝）、`profile_of(tid)`、`is_managed(tid)`（供 schedule.rs 判断"受管线程试图绕过内核直接改调度策略"时拦截——防旁路）。

## 7. apply.rs（39 行）——到上游 EDF/CBS 的薄适配

全文件就两个函数，但每一行都是归因边界的体现：

- `policy()`：把 EmbProfileV1 翻译成上游 `DeadlinePolicy::new(runtime_hi, deadline, period, **RESET_ON_FORK**)`。
- `apply_current()`：保存旧策略 → 设新策略 → 返回旧策略（注销时恢复用）。
- `restore_current()`：注销时把保存的旧策略还回去。

两个值得答辩讲的细节：

1. **RESET_ON_FORK 标志**（注释专门写了）：子进程**不继承** embodied 授权，必须自己重新注册——否则父子的预算会双重记账，且 fork 出的任意子进程平白获得 HC 权限（安全洞）。
2. **这是全项目与上游调度器唯一的接触面**：EDF 排序和 CBS 预算是上游 `ax-task` 的既有能力，本项目只做"翻译+设置"。`components/ax-task` 零修改（mod.rs 头注释的归因红线："所有增量通过新增文件与对 task/ 的只读桥接实现"）。**改了 ax-task 就说不清哪些是上游的**——这 39 行就是增量与上游的分界线。

## 8. stats.rs（38 行）——最小观测面

三个原子计数（提交次数/字节数/完成数）+ `snapshot()` 聚合成 `EmbodiedInfo`（GET_INFO 的返回）。写回用户态前由 abi 的 `validate()` 自检单调性。注释明确：骨架期计数，P1/P2 由各 owner 并入——**布局冻结（32 字节），owner 换实现不换接口**。

## 9. 本域数据流总图

```text
guest 线程启动
  → ioctl REGISTER(EmbProfileV1)
      → abi validate（形态+语义）
      → registry::register
          ├─ admission::admit（Σ≤700‰ 判定，台账）
          ├─ apply::apply_current（上游 EDF/CBS 接线，RESET_ON_FORK）
          └─ 落表 {tid, profile, 原策略}
  → 每 job: ioctl JOB_BEGIN → (干活) → ioctl JOB_END
      → accounting::job_end（差值计账 → JOBS_COMPLETED/OVER_BUDGET++）
      → mode::report_job_end（过载? → HI；K 窗口 → RECOVERING → LO）
      → manager::degrade_level()（buffer/accel 各入口消费 → 联动降级）
  → ioctl GET_MODE（观察当前模式） / GET_INFO（计数快照）
  → 退出/注销: unregister 或 forget → restore 原策略 + release 准入额度
```

## 10. 设计模式小结（本域四个可复用的手法）

1. **定长表 + 自旋锁，锁内零分配**：64 槽位数组，容量耗尽优于锁内动态分配（内存布局编译期定，无碎片无意外）。admission/accounting/registry 三处一致。
2. **锁不嵌套**：表锁与准入锁之间靠"锁外调用"约定解耦，写进注释成为模块契约。
3. **事务式多步提交**：跨 admission→apply→insert 三步的失败回滚链，每步撤销已完成的前步。
4. **单原子字状态机**：模式用 AtomicU32 + swap，读端无锁，切换端天然防并发踩踏。

> 下一篇：buffer 域（lcr 名下：pool / policy / object / stats）。
