# 代码全解析 ③ Buffer 域 —— buffer/（pool · policy · object · stats，lcr 名下，共 280 行）

> 系列：EmbodiedOS 代码全解析 · 2026-11-25 · 基于 hmb 分支 `5b58c1728`
> 创新二：零拷贝实时缓冲与内存配额。读之前先纠正一个最容易误解的点。

---

## 1. 先纠正误解：这个模块不管数据搬运

模块头注释写得非常清楚：**"v1 的对象是'字节数台账'——不触碰用户页"**。零拷贝数据路径（传感器帧怎么在进程间共享）走的是 guest 用户态的 memfd 共享内存（workloads/ring.c，那是 lcr 的用户态代码）；本模块管的是**准入与记账**：谁能占多少内存、超了怎么拒、销毁了怎么还。

为什么这样切分：memfd/共享映射是 Linux/StarryOS 已有能力，重写一遍没有创新含量也不能证明什么；**"按关键性分配内存预算"才是上游没有的**。把创新放在台账层，数据路径复用上游——这和 sched 域"EDF/CBS 用上游、增量在准入和模式层"是同一个归因策略。答辩时被问"你们的零拷贝新在哪"，正确答案是"零拷贝是上游 memfd 的，我们新增的是配额、预留和生命周期防呆"。

## 2. 四个文件一张图

```text
policy.rs (26行)  静态配额表：四类各 4MiB，全局 16MiB；limit_of() 按降级等级缩放
     ▲
stats.rs (72行)   台账执行：USED[4类] + 两段式 checked_add/commit_add
     ▲
object.rs (31行)  对象表：OBJECTS[64槽]，handle = id | (generation<<32)
     ▲
pool.rs (137行)   入口编排：create/destroy/query + init 预填充 HC 对象
```

## 3. 逐文件解析

### 3.1 object.rs —— handle 的防呆设计（31 行）

```rust
pub const fn pack(id: u64, generation: u32) -> u64 { id | (generation << 32) }
```

- 对象表 64 槽定长；ObjectSlot = {id, generation, class, size}。
- **generation 的用途**：槽位被 destroy 后可以复用给新对象。如果只有 id，会出现经典 bug——线程 A 销毁对象拿到槽，线程 B 的新对象占了这个槽且 id 相同，A 手里残留的旧 handle 就会操作到 B 的对象。**handle 高 32 位放代际**，槽位复用一次 generation+1，destroy 后旧 handle 一律 UnknownHandle。这是方案 §7.3"句柄防呆"的具体实现。

### 3.2 policy.rs —— 配额策略（26 行）

- 四类（HC 控制/传感流/推理输入/背景）各 4MiB，全局 16MiB（恰好 = abi.rs 的 MAX_SUBMISSION_BYTES，注释明说"防止台账无界增长"）。
- `limit_of(class)` 的实现体现**降级联动**：

```rust
pub fn limit_of(class) -> u64 {
    base.saturating_mul(manager::quota_scale_per_mille()) / 1000
}
```

正常期 1000‰（满额）、HI 模式 500‰、RECOVERING 750‰——配额上限随调度模式实时收紧。**buffer 没有 import sched，只 import manager**（策略总线），与 ②篇 §2.2 呼应。

### 3.3 stats.rs —— 两段式记账（72 行）

核心约定：`checked_add()` 预检不改状态，`commit_add()` 才落账。**调用方在两步之间可以插入其他校验**（pool 的 create 里两步之间夹着"取空槽"），任一步失败台账都干净。这就是"预占→校验→提交"在内存域的形态。

`checked_add` 的三层检查：类别内 checked_add 防溢出（数学溢出返回 InvalidBufferSize 而不是绕回）→ 类别配额上限 → 全局上限。拒绝统一计 `QUOTA_REJECTS++`——注意降级联动拒绝（见下）也记同一个计数器，观测面上"因为配额不够被拒"和"因为过载被拒"目前合并统计（如果要分开，是给 stats 加位的改造点）。

### 3.4 pool.rs —— 入口编排（137 行）

`create(spec)` 的完整流程（六道关卡，顺序有讲究）：

```
1. class ≤ 3？           （参数校验）
2. 0 < size ≤ 16MiB？    （参数校验）
3. manager::class_allowed(class)？  ← 降级联动：HI 期间 AI/BE 不许新建缓冲
4. stats::checked_add   （配额预检，含溢出/类别/全局）
5. 取空槽（CapacityExhausted）
6. 落对象槽 + commit_add（同一临界区内先槽后账）
```

第 3 关是三模块联动的现场：过载（HI）时**已持有的对象不受影响**（只挡新建），低关键负载不能趁乱再抢内存——这是"降级不回收已有资源、只切断新增"的保守策略（避免降级本身引发数据丢失）。

`destroy(handle)`：解包 → 按 id 找槽 → **代际不符一律 UnknownHandle** → 槽置空 → 还配额。`query(handle)` 同样验代际，返回 (class, size, 类内已用, 类内上限)——测试程序就是用它断言"SENSOR 满额时 HC 预留仍在"。

`init()` 的**预填充**：启动时为 HC 控制通道预创建一个 64KiB 标准帧对象。意义（注释原话）："控制路径不必在首次使用时与背景负载竞争池位"——把"HC 永远有内存"从规则变成启动时就成立的既成事实。这是 manager::init() 调用的唯一初始化动作。

## 4. 与基线实测的对应（基线解读第 4 节的数据从哪来）

```
测试连发 4 次 1MiB SENSOR 申请（SENSOR 配额 4MiB）:
  第1-3次: 六关全过 → accepted=3
  第4次:   第4关 checked_add 发现 3+1 > 4MiB → AdmissionDenied(EDQUOT) → rejected_edquot=1
  断言 BUF_QUERY: HC 类 quota_used=64KiB（预填充对象）limit=4MiB → hc_reserve_available=1
对照 linux-malloc: 4 次全收 → over_budget_accepted=1（越逻辑预算仍接受）class_isolation=0
```

受管组的"收益"全部由这 280 行产生：类别隔离（policy 数组）、预算拒绝（checked_add）、HC 保底（init 预填充 + 独立配额）、降级联动（manager 总线缩放）。

## 5. 值得注意的取舍与可改进点（如实记录）

1. **配额 v1 是均分的 4MiB/类**——注释自己说"后续实验按负载画像调参"。当前四类等额不是调优结果，是占位初值。正式实验如果背景负载真实体积远超 4MiB，会出现"背景正常工作也被拒"的假阳性，需要校准。
2. **台账是字节账，不锁用户页**：查询"这个类还能不能用"是准的，但物理内存压力不归它管（mlock/预填充在用户态 workload 侧）。这意味着配额是**逻辑预算**，不是物理内存预留——报告表述要用"预算/记账"，不能用"内存预留/锁页"（表述红线）。
3. generation 是**全局计数器**取的，不是按槽位独立计数——实现更简单（一条 fetch_add），防相邻复用碰撞足够，理论上跨槽位碰撞窗口极小。注释如实标注"simpli（简化）"。
4. destroy/query 在持锁内做 `iter().position` 线性扫描，64 槽规模无性能问题；若扩容需要换索引结构。

## 6. 复用的工程手法（与 sched 域对照）

| 手法 | sched 域 | buffer 域 |
| --- | --- | --- |
| 定长表+自旋锁 | LEDGER[64] / TABLE[64] / JOBS[64] | OBJECTS[64] / USED[4] |
| 两段式事务 | admit 内"算增量→判→落" | checked_add → commit_add |
| 代际防呆 | registry 注释提 TID 重用风险 | handle 高 32 位 generation |
| 降级联动 | mode 产出 → manager 总线 | manager 总线 → limit_of/class_allowed 消费 |

> 下一篇：accel 域（我名下的 job / queue / backend / software / mod）。
