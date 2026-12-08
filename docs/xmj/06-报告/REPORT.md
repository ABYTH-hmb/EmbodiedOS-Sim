# EmbodiedOS 技术报告（骨架 · 持续填充版）

> owner: xmj（报告主笔）· 骨架建于 2026-11-16 · 定稿目标 12/16，12/13 前数据全归档
> 按方案 §16 报告条目建章；每章先写"要回答什么问题、要哪些数据"，P1 起每次实验后回填。
> **本文件不进 git**（GUIDE 第 3 部分步骤 3 的决定），定稿后导出 PDF 进提交材料包。
> hmb 已在仓库写有调度章节草稿（origin/hmb 9b0a3d3a2），成文时以其为基础合并进第 5 章。

## 第 0 章 摘要与表述红线自查（定稿前逐条打勾）

- [ ] EDF/CBS/memfd/KPU 驱动均为上游已有，未写成原创；增量仅限：画像/准入/LO-HI、缓冲配额/在途引用、AI job 仲裁/取消
- [ ] 强基线为"原生 Deadline + 同 HI 预留"（B 组），所有收益表述相对 B 组
- [ ] 未出现"保证硬实时 / 真实 NPU 加速 X 倍"；加速器一律表述为"可配置延迟的加速器模型，驱动接口与 K230 KPU 对齐"
- [ ] QEMU 结果只做同环境相对比较；B 与 C 资源总量（内存额度/队列容量/worker 数）一致性已核对
- [ ] 失败/超时 run 全部保留并解释；非预设排除已披露
- [ ] Semantic 演示链路如实标注为"离线 trace 回放 + bridge 真实转发"

## 第 1 章 动机与问题定义

- 要回答：具身负载带来什么资源竞争？为什么通用调度/共享内存/请求排队不够？
- 需要的数据：三类竞争场景示意（控制 vs 感知 vs 推理）；上游能力对照表（§2.2 事实表直接引用）
- 状态：待填

## 第 2 章 总体架构与数据流

- 要回答：host（Semantic/bridge）与 guest（负载/内核 manager）如何分层？数据怎么流动？
- 需要的数据：架构图（host/Guest/内核三层）；`/dev/embodied` UAPI 命令表；仓库布局（source/tgoskits 嵌套说明）
- 状态：待填

## 第 3 章 上游已有能力与本项目增量（归因边界）

- 要回答：哪些是上游的、哪些是我们改的？怎么证明？
- 需要的数据：`scripts/diff-upstream.sh` 输出（贡献地图）；`source/UPSTREAM_COMMIT.txt`；修改文件清单按 owner 分组
- 状态：待填

## 第 4 章 资源所有权与生命周期不变量

- 要回答：owner/handle/generation、在途引用、唯一终态分别防止什么错误？
- 需要的数据：退出/取消/重复完成用例的断言结果（embodied-* 测试日志）
- 状态：待填

## 第 5 章 三项机制设计与实现

- 要回答：调度（画像/准入/LO-HI/恢复）、缓冲（配额/池/租约）、AI 管理（队列/仲裁/取消超时）各自怎么实现？
- 需要的数据：关键结构体/状态机图；hmb 的调度章节草稿并入；buffer/accel 章节待 lcr/xmj 各自补充
- 状态：hmb 调度草稿已有（origin/hmb），buffer/accel 待写

## 第 6 章 实验方法

- 要回答：A/B/C 与 C-S/C-M/C-A 怎么设置？统计口径是什么？
- 需要的数据：实验矩阵表（§14.1）；指标定义（J/R/违约率含 skipped/AoI/queue wait）；run-exp.sh 的 manifest 样例；每组 run 数（≥10）
- 状态：框架已定（run-exp.sh + analyze.py 口径注释），待填参数

## 第 7 章 实验结果

- 要回答：每项机制的收益是否超过 B 组强基线？代价是什么？
- 需要的数据：`artifacts/embodied/*/summary.csv` + figures；分配置信说明（P50/P95/P99，样本数）
- 状态：待数据（P1 起积累）

## 第 8 章 代价分析

- 要回答：HI 预留的保守性损失、AI/BE 服务下降、内存预留、管理开销各是多少？
- 需要的数据：manager 开销对照（观测开/关）；低关键任务吞吐/等待在 LO vs HI 的对比
- 状态：待数据

## 第 9 章 局限、风险与复现说明

- 要回答：哪些没做（MuJoCo/K230/在线 Semantic 闭环）？为什么？别人怎么复现？
- 需要的数据：降级决策记录（NOTES.md 相关段落）；干净环境复现步骤（README + GUIDE 第 0 部分）；固定 SHA/种子/容器版本
- 状态：待填

---

## 数据回填索引（实验跑完往哪章填）

| 实验 | 责任人 | 产物路径 | 目标章节 |
| --- | --- | --- | --- |
| 调度 A/B/C + C-S | hmb | artifacts/embodied/sched-* | 第 5/7 章 |
| 缓冲 A/B/C + C-M | lcr | artifacts/embodied/buffer-* | 第 5/7/8 章 |
| AI queue + C-A | xmj | artifacts/embodied/accel-* | 第 5/7/8 章 |
| e2e 三条 trace | hmb | artifacts/embodied/e2e-* | 第 7 章演示小节 |
