# 代码全解析 ④ Accel 域 —— accel/（mod · job · queue · backend · software，我名下，共 331 行）

> 系列：EmbodiedOS 代码全解析 · 2026-11-25 · 基于 hmb 分支 `5b58c1728`
> 创新三：AI job 与虚拟加速器资源仲裁。这是我（xmj）的模块，逐行解析。

---

## 1. 问题与总体方案

多个计算请求（AI 推理、感知、后台任务）竞争一个"加速器"。Linux 的默认语义是 FIFO——先来先服务。危险场景：500ms 的后台任务先到占了设备，20ms 的高关键请求后到，只能排到它后面等死。

本域的 v1 方案（mod.rs 头注释明确标注"方案 §10.4 的及格线"）四个要素：**job 状态机（唯一终态）、有界队列、稳定排序（关键性→deadline→序号）、软件定时后端（惰性推进）**。

一个先要澄清的点：**"加速器"目前是虚拟的**。software.rs 是定时完成模型——job 声明自己需要执行 duration_ns，后端按时钟模拟执行，不真算任何东西。它证明的是**管理机制**（排序/超时/取消/唯一终态）正确，不是推理加速（表述红线：报告只能写"软件仿真加速后端"）。

## 2. 数据结构与文件分工

```text
queue.rs   JOBS: [Option<Job>; 32]（定长+自旋锁）+ NEXT_ID 单调计数 + ordering_key
job.rs     Job 结构体 + cancel()/complete() 状态迁移 + 唯一终态判据
software.rs drive() 惰性推进 + submit_new + 故障注入位
backend.rs trait AcceleratorBackend + 注册点（P3 扩展位）
mod.rs     对设备层的入口：submit/cancel/query/terminal_count
```

### 2.1 queue.rs —— "排序即选择"（30 行）

没有单独的优先队列数据结构。**"下一个运行谁"由 drive() 在 QUEUED 集合上按三元组取最小值现场决定**：

```rust
pub fn ordering_key(job: &Job) -> (u32, u64, u64)  // (task_class, deadline_ns, id)
```

- 第一键：受信关键性升序（HC=0 最先）——**受信**指类别来自内核白名单校验后的 EmbAccSpec，不是用户自称；
- 第二键：类内 deadline 升序（急的先走）；
- 第三键：提交 id 升序——id 由 NEXT_ID 单调递增分配，**天然充当稳定序**（同关键性同 deadline 时先到先得，Rust 元组比较就是这三级的词典序）。

单执行槽模型下这样做 O(n) 选择（n≤32）足够，且不需要维护堆的插入/删除复杂度——**简单性优先于不必要的优化**。

### 2.2 job.rs —— 唯一终态的状态机（64 行）

合法迁移图（头注释即文档）：

```
NEW → QUEUED → RUNNING → COMPLETED/FAILED
        │         │
        ↓         ↓（取消请求优先）
     CANCELED   CANCELED
   QUEUED/RUNNING → EXPIRED（超截止期）
   终态不可再迁移（AlreadyTerminal）
```

两个方法的语义精确度值得注意：

- `cancel()` 按状态分派：QUEUED **直达** CANCELED（还没执行，立即取消干净）；RUNNING **只置请求位**（执行中的不能凭空消失——后端还在用它的资源）；终态返回 AlreadyTerminal（重复取消被明确拒绝）。
- `complete()` 的**取消请求优先**（去重语义）：RUNNING 结束时如果曾被请求取消，落 CANCELED 而不是 COMPLETED。这解决取消/完成竞态：两个事件都到达时，恰好一个终态生效，且"用户知道它被取消了"这个事实不丢。这就是"每个 job 恰好一个终态"的机器保证——配合 abi 的 `ACC_TERMINAL_MIN`（state ≥3 不可迁移）双保险。

### 2.3 software.rs —— 惰性推进（124 行，全模块最有意思的设计）

**没有定时器、没有中断、没有后台线程**。任何 SUBMIT/CANCEL/QUERY 进来都先调一次 `drive()`，按"现在"这个时刻批量推进状态机：

```text
drive() 三步（幂等，重复调用无害）：
1. RUNNING 落终态：到时长 → complete()；超 deadline → EXPIRED
2. QUEUED 中过期的 → EXPIRED（排队阶段就死了，不再浪费执行）
3. 若无 RUNNING：按 ordering_key 从 QUEUED 里挑一个 → RUNNING
```

为什么这样设计（头注释给了理由）："对 TCG 仿真环境这是最稳的模型（**无中断时序假设**）"。TCG 下定时器中断的时序行为不精确，而惰性推进只依赖查询时刻的时钟读数——**确定性优先**。附带效果：无人查询时状态不推进，但下次一查全对齐（"查到即最新"，mod.rs 的 query() 保证）。

**故障注入位**（P3 实验弹药，现在就埋好）：`FAIL_RATE_PER_MILLE`（千分比概率判 FAILED）和 `NEVER_COMPLETE`（RUNNING 永不完成——专门测取消/超时路径）。改两个原子量就能模拟故障，不动状态机。

### 2.4 backend.rs —— 后端抽象与 P3 扩展点（27 行）

trait 就两个方法：`name()` 和 `poll()`。契约注释写了实现方必须满足 **poll 幂等**（反复调用不产生重复终态迁移）和**无阻塞等待**。当前静态注册 `SoftwareBackend`；P3 的 bridge/KPU 后端在这个 trait 后面替换，**内核其余部分不感知后端差异**——这是给真硬件留的门，也是答辩时"我们的设计可扩展到真 NPU"的代码证据。

### 2.5 mod.rs —— 入口编排（86 行）

`submit()` 四道关：类别 ≤3 → deadline>0 → **降级联动**（HI 拒 AI/BE，与 buffer 同一 manager 总线）→ 容量。然后 submit_new + drive 一次。
`cancel()/query()` 都先 `drive()` 再操作——**所有入口先对齐状态**，返回值永远反映真实时点。

## 3. 关键交互场景推演（用基线实测场景验证理解）

场景：BE(500ms) 先占槽 → SC(250ms) 排队 → HC(20ms, deadline 700ms) 后到。三步推演：

```
T0: submit(BE)   drive: 无RUNNING → BE 按key(3,...) 选中 → RUNNING(started=T0)
T1: submit(SC)   drive: 有RUNNING → SC 入队 (state=QUEUED)
T2: submit(HC)   drive: 有RUNNING → HC 入队；HC 过载检查: T2+700ms 内要完成
T3: QUERY(BE)    drive: T0+500ms 已过 → BE complete → COMPLETED
                  无RUNNING → 从 {SC(key=1,250,·), HC(key=0,·,·)} 取最小 → HC！
                  （关键性 0 < 1，HC 插队）→ HC RUNNING(started=T3)
T4: QUERY(HC)    drive: T3+20ms 过 → HC COMPLETED；SC 升 RUNNING
T5: QUERY(SC)    drive: SC 完成
```

实测输出印证：`embodied-priority order=BE-HC-SC, hc_response=519ms(=500等待+20执行), sc_response=771ms(+2.4%)`——与基线解读第 5 节的数字完全自洽。对照 FIFO 组：`order=BE-SC-HC, hc_response=783ms → miss(>700ms)`。

EXPIRED 的价值也在 drive 第 2 步：如果 HC 在队列里等到 deadline 过了，直接判 EXPIRED 不再占槽——**过期请求不再浪费任何执行时间**（测试断言 "job that overruns its deadline is EXPIRED"）。

## 4. 与 sched/buffer 的模式一致性

accel 与前两域共用同一套工程手法，另有两处自己的特色：

| 手法 | 实现 |
| --- | --- |
| 定长表+自旋锁 | JOBS[32]，锁内零分配 |
| 事务式提交 | submit 四道关先检后动 |
| 降级联动 | manager::class_allowed（同一条总线） |
| 单调 id 双职能 | 既是 job id 又是排序稳定序（省一个字段） |
| **惰性推进（本域特色）** | 无定时器无中断，TCG 环境确定性最优 |
| **故障注入原子位（本域特色）** | 两个 AtomicU64 预埋 P3 实验弹药 |

## 5. 如实记录的局限（写报告时要注明）

1. **单执行槽 + 不可抢占**：RUNNING 的 job 不能被中止，HC 最坏要等满当前 job（基线的 500ms 阻塞就是这么来的）。方案 §8.3 要求 CPU 后端"固定块间检查取消"——P3 把 software 后端换成真 CPU worker 时可实现分块可取消，那时 HC 阻塞上界才能压下来。
2. **RUNNING 超时判 EXPIRED 但不能真的停掉**：真实后端若不支持取消，EXPIRED 只是账面状态，槽位仍被占。软件定时模型下无影响（时长必然到达），接真硬件时这是必须处理的点（方案 §8.3 "用户等待超时不等于设备已经停止"）。
3. FAIL_RATE/NEVER_COMPLETE 尚无 ioctl 暴露——P3 故障实验前需要加一条内核观测/配置通道（或调试接口）。
4. `backend.rs` 的 trait 当前 `allow(dead_code)`——注册就绪但未接线，P3 的 KPU/bridge 对接是明确的待办。

> 下一篇：设备层 pseudofs/dev/embodied.rs——ioctl 分发与用户内存安全拷贝。
