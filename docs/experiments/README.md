# 实验规范

> 对应方案 §14。W2 前定稿；之后所有实验只引用本文件，不各自发明格式。

## 1. 对照与消融矩阵

A 是最低基线，B 是利用已有内核能力的**强基线**，C 是完整候选。只有 B→C 的差异可归因本项目。

| 组别 | 调度 | 数据通路 | AI 队列 | 用途 |
|---|---|---|---|---|
| A | 全部 Fair | pipe/复制 | FIFO | 最低基线 |
| B | 原生 Deadline，HC/SC 用同样 C_HI 预留 | 原生 memfd ring + 相同预触碰/锁页 | 普通 FIFO、同容量 | 强基线 |
| C | Embodied 画像/准入/模式 | 受管 pool/ring | 关键性+deadline、有界取消 | 完整候选 |
| C-S | 关闭模式/降级，保留其余 | 同 C | 同 C | 分离调度管理收益 |
| C-M | 同 C | 原生共享，无关键性 pool | 同 C | 分离内核内存管理收益 |
| C-A | 同 C | 同 C | 关闭关键性排序改 FIFO | 分离推理仲裁收益 |

纪律：B 与 C 的队列容量、内存总额度、预填充方法、worker 数必须匹配；不同内存总量或 vCPU 数的结果不能直接归因于算法。

## 2. 指标定义

| 类别 | 指标 | 计算/解释 |
|---|---|---|
| 调度 | 启动抖动 J | `start - planned_release` |
| 调度 | 响应 R | `finish - planned_release`（含等待，非仅执行段） |
| 调度 | 未按期服务率 | `(违约 job + skipped job) / planned job`，分项另报 |
| 模式 | 检测/切换/恢复时延 | 触发、观察、实施、恢复各时间点分开记录 |
| 数据流 | 吞吐/AoI/丢帧率 | AoI = 使用时刻 − guest 内采样时刻；跨时钟域先转换 |
| 内存 | 复制字节、fault、池占用、峰值 | 用可验证计数或新增探针；测不到就标"未测" |
| AI | queue wait / service / turnaround | submit、start、finish 三点拆开 |
| 系统 | manager 开销 | 开/关观测对照；报告追踪扰动 |

P50/P95/P99 分位数须附样本数；实测最大值只能写"本次观测最大值"，不得写成 WCET。

## 3. 数据保存格式

```text
artifacts/embodied/<experiment-id>/
├── manifest.json       base/candidate SHA、QEMU/工具版本、host 状态
├── configs/            内核 feature、QEMU 参数、负载与种子
├── raw/run-XX.csv      job/frame 原始样本
├── logs/run-XX.log     启动、错误、拒绝、丢失计数
├── summary.csv         每 run 汇总（不是全局平均）
├── figures/            响应分布、时间线、AoI、队列/内存占用
└── report.md           方法、结果、代价、限制、复现命令
```

- 每配置至少 10 次独立运行，先预热再采样，随机化组别顺序；失败/超时的 run 保留并解释，非预先规定的排除必须披露。
- 以独立 run 为单位做区间/配对比较；同一次 run 内的 10000 个周期不是独立重复。

## 4. QEMU 结果表述

固定环境可支持回归与相对比较，但不是硬实时平台证明。`-icount` 等确定性时钟的结果单独成组，不与普通时间模式混用。表述红线见 `design/contribution-boundary.md` §3。
