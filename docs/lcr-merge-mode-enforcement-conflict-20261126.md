# 合并后冲突说明：注册即生效（EDF/CBS）与 LO/HI 模式机触发条件互相打架

日期：2026-11-26
涉及提交：`0c4cf6f`（合并 hmb 新线的"注册即生效"）、`8eed94d`（lcr 的 K1 记账口径）
涉及用例：`qemu/system/embodied-sched`（hmb 的 g1a，35 条断言）

## 1. 现象

合并后单跑该用例：

```
FAIL qemu/system/embodied-sched   rc=1   461s
build/logs/tests-20261126T120345Z/qemu_system_embodied-sched.log
```

guest 侧 5 条断言失败，全部围绕"过载检测"：

```
FAIL: overload detection switches LO->HI
FAIL: first window enters RECOVERING (graded, not a direct jump to LO)
FAIL: detect_latency_ns exported on the text surface
FAIL: recovery_latency_ns exported on the text surface
FAIL: last_excess_per_mille exported after an overload
5 check(s) failed
```

同一份日志里，hmb 新加的基准反而是正常的：

```
SCHED_BENCH group=linux-fair        samples=120 misses=120 response_p95_ns=157844400 response_p99_ns=183460100 jitter_p99_ns=155934700
SCHED_BENCH group=embodied-edf-cbs  samples=120 misses=120 response_p95_ns= 23834300 response_p99_ns= 24052600 jitter_p99_ns=  4072000
```

## 2. 根因（两件事叠加，都不是"代码写错"）

### 2.1 注册现在真的把线程切成 Deadline（EDF/CBS）

`0c4cf6f` 收进了 `embodied/sched/apply.rs`：`REGISTER` 成功时调用 `set_policy(Deadline{ runtime = runtime_hi, deadline = period })`。
于是 g1a 用例里"故意把预算设得很小、然后干超时的活"这种写法，效果从"记账上超预算"变成了"**被调度器直接限流（throttle）**"：预算用完之后线程被挂起，等到下一个周期才补。

### 2.2 K1 把执行量口径从墙钟换成了 CPU 时间

`8eed94d` 之后，`JOB_END` 的执行量 = 本线程**累计 CPU 时间**之差（`charged_runtime_ns` 差值），不再是墙钟差。

两件事叠在一起的结果：

- 线程被限流时，**墙钟**继续走（比如走了 8 ms），但**CPU 时间**被卡在预算附近（约等于 `runtime_hi`）。
- `mode.rs` 的判定是 `over = elapsed > profile.runtime_hi_ns`；
- 现在 `elapsed`（CPU 时间）**几乎永远 ≤ 预算**，于是"超预算"这个事件不再出现 → 不会切 HI → 恢复时序、`detect_latency_ns`、`last_excess_per_mille` 全部没有值 → 5 条断言失败。

一句话：**K1 让"超预算"在统计上消失了，而 hmb 的准入强制让"超预算"在物理上被提前掐断了；LO/HI 模式机原本依赖的触发信号（墙钟超时）两者都改掉了。**

## 3. 为什么不能简单回退

- 回退 K1（改回墙钟）→ 被抢占的时间会被算成执行时间，正常任务会被误判超预算并误切 HI，这是 K1 要修的系统性错误，且 C 组数据里 `jobs_cpu_caliber 25 / jobs_wall_fallback 0` 正是它的证据。
- 回退准入强制（不做 `set_policy`）→ 又回到"调度只是记账、不改真策略"，等于放弃 hmb 这一轮最重要的改进，且我们的 C 组就退化成和 B 组一样。
- 去改 `components/ax-task/` 暴露"本线程被限流了多少次"→ 团队红线：该目录任何人都不改。

## 4. 三个可选方案（建议 2）

1. **判定信号改成"被限流"**：让上游在 `ThreadRuntimeSnapshot` 里多导出一个"预算耗尽/限流次数"计数，`mode.rs` 用它当触发信号（`excess` 仍用 CPU 时间算幅度）。最干净，但需要改 `components/ax-task`（红线段），要 hmb 拍板并说明理由。
2. **判定改双条件（不改上游）**：`over = (wall_delta > runtime_hi) && (cpu_delta > runtime_hi * 0.8)`。
   - 被限流的 job：CPU ≈ 预算、墙钟 >> 预算 → 命中；
   - 被普通抢占的 job：CPU < 预算较多（活没干完）、墙钟大 → 大概率不命中；
   - 代价：仍是启发式阈值（0.8），需要在报告里如实说明，并补一组"故意被抢占但不超预算"的反例数据来验证不误判。
3. **保留现状 + 把 g1a 中 5 条断言改成"依赖限流信号"的用例**：即承认"过载检测"这一层在准入强制落地后语义变了，把它降级为观测项，K1 的 CPU 时间口径作为唯一执行量口径。

## 5. 现状与建议

- 现状：`embodied-runtime`（含 K1/K2/K3/P1 全部断言）**PASS 483 s**、`embodied-contract`（P0 契约）**PASS 438 s**、`embodied-sched` **FAIL 461 s**（就是这 5 条）。
- 我没有隐藏这个失败：证据日志保留在 `build/logs/tests-20261126T120345Z/`，状态写进 `progress/STATE.md` 与本目录报告；按队内红线"真实失败亦有效"。
- 建议：把这条挂到 hmb 名下决策（方案 1 或 2），我这边可以先按方案 2 做一版对照实验（不改上游、可回退），数据出来后由 hmb 决定是否升级为方案 1。
- 另外：C 组画像预算（controller 现在 `hi = min(2*work, period)`，标称 2 ms）与 B 组的 `--runtime-hi-ns 4000000` 不一致，重跑四组前需要先对齐，否则 C 与 B 不是同一口径。
