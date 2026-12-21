# 双核 StarryOS v236 实验数据

2026 年 12 月 21 日归档 · [六组正式报告](../实验记录/04_六组对照/StarryOS双核v236_正式实验与六组对比报告.md) · [实验条件与复核方法](../实验记录/01_结论与复核/02_实验条件与复核方法.md) · [最终核验记录](../../../experiments/starry-v236/final_exp/05_证据归档/formal-241/final-verification/checked.json)

双核 v236 覆盖 **38 个工况**，267 份回执共含 **705 条判定**，其中 649 条通过、56 条未通过，计划内缺测 0 条。单次能力调用、并发轮次和连续搬运任务对各有计数单位。计算搬运成功率时，请按工况单独取分母。

## 结果对照

| 查阅内容 | 六组对照 | 五组对照 |
| --- | --- | --- |
| 逐工况通过数、计划数与计数单位 | [38 个工况](正式实验-38工况六组对照.csv) | [38 个工况](38工况_五组判定.csv) |
| 指标值及比较方向 | [443 项指标](正式实验-443项指标六组明细.csv) | [443 项指标](443指标_五组全量实测.csv) |

五组为 Linux、Fair、Opt1、Opt2 和双核联合版 v236。六组另列最初的单核联合版。空白或横线表示没有对应记录或同口径结果。

## 逐轮数据

| 文件 | 记录数 | 查阅内容 |
| --- | ---: | --- |
| [B2 双核启动条件](B2_双核10箱启动条件.csv) | 10 | 场景、种子、虚拟核数和求解预算 |
| [B2 满载固定四步搬运](B2_满载固定搬运_20箱逐轮记录.csv) | 20 | Fair 与双核版各 10 箱，按版本核对通过数及整箱用时 |
| [B5 满载自然语言搬运](B5_满载自然语言_38箱逐次记录.csv) | 38 | 四个版本实际提交的箱子，按版本和对序号核对连续两箱 |
| [正式判定索引](正式实验-705项判定索引.csv) | 705 | 按工况 `cell` 和轮号 `ordinal` 找到回执及摘要 |
| [未通过判定](56项未通过判定.csv) | 56 | 按工况、轮号回查原因及[失败复核](../../../experiments/starry-v236/final_exp/05_证据归档/formal-241/failure-review.json) |
| [执行记录与日志索引](执行记录与日志索引.csv) | 267 | 用判定索引的 `dispatch` 匹配执行批号，查看启动时间、调度记录和日志名 |

## 查找原始证据

这十张表保留原文件的全部字段和路径。请按字段查找原件。

- 判定索引的 `receipt` 和执行索引的“回执文件”“调度记录”从 [formal-241](../../../experiments/starry-v236/final_exp/05_证据归档/formal-241/) 目录查找。日志文件名从 [logs](../../../experiments/starry-v236/final_exp/05_证据归档/formal-241/logs/) 查找。
- 未通过判定表的“回执相对本表”以原包的 [04_数据表](../../../experiments/starry-v236/final_exp/04_数据表/) 目录为起点。
- 五组指标表和 B2、B5 表的来源字段沿用采集时的路径。`docs/evidence/` 对应[历史实验数据](../../../experiments/d2-history/实验数据/)。`build/bench/D2-formal-…` 是实验机上的运行目录，可在[判定索引](正式实验-705项判定索引.csv)的 `directory` 列查找目录名，沿 `receipt` 查阅已归档的回执。

例如，执行索引第一条试次 `stop-empty-001` 对应[这份回执](../../../experiments/starry-v236/final_exp/05_证据归档/formal-241/accepted/stop-empty-001.json)。其余试次可按文件名查找[回执](../../../experiments/starry-v236/final_exp/05_证据归档/formal-241/accepted/)、[调度记录](../../../experiments/starry-v236/final_exp/05_证据归档/formal-241/tickets/)和[运行日志](../../../experiments/starry-v236/final_exp/05_证据归档/formal-241/logs/)。

从仓库根目录运行 `python3 -B experiments/starry-v236/verify_final.py`，可离线复核[原始资料包](../../../experiments/starry-v236/final_exp/README.md)。12 月 16 日和 19 日的材料见[历史实验](../../../experiments/d2-history/README.md)。
