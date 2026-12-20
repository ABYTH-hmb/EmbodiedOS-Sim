# D2 前三组实验结果

[五类场景与六项实验的结果对比](../../实验记录/D2_前三组实验结果与对比分析.md) · [优化过程与故障复核](../../实验记录/D2_StarryOS搬运优化与对照实验.md) · [逐工况覆盖清单](D2-hwaccel-verification/cohort-coverage.json)

截至 2026 年 12 月 11 日，Linux 与 StarryOS Fair 各测满 23 个工况，StarryOS Opt1 测满 25 个。多出的两项是空闲和满载的显式内核视觉门控。测满只表示已收齐规定试次，失败和复测都保留。

## 结果入口

下表的固定四步按成功箱数统计，真实 DeepSeek Flash 连续搬运按完成两箱且八步均成功的对数统计。每列都链接到该批次的结果文件，单箱另列。原生 Linux 与 StarryOS 客机的资源边界不同。Opt1 另列的独立单箱使用 24 秒求解预算，连续双箱和固定四步使用 3 秒预算。

| 平台 | 固定四步空闲 | 固定四步满载 | 原句双箱空闲 | 原句双箱满载 | 原句单箱空闲 |
| --- | --- | --- | --- | --- | --- |
| Linux | [8/10](L0-formal/summary.json) | [6/10](L0-formal/summary.json) | [2/5](L0-S3-pairs-idle/result.json) | [3/5](L0-S3-pairs-s4/result.json) | [3/5](L0-design-short/summary.json) |
| Fair | [10/10](D2-fair-formal/summary.json) | [10/10](D2-fair-formal/summary.json) | [5/5](D2-fair-formal-pairs-idle/result.json) | [4/5](D2-fair-formal-pairs-s4/result.json) | [5/5](D2-fair-KVM-design-short/summary.json) |
| Opt1 | [10/10](D2-opt1-formal/summary.json) | [9/10](D2-opt1-formal/summary.json) | [5/5](D2-opt1-formal-pairs-idle/result.json) | [3/5](D2-opt1-formal-pairs-s4/result.json) | [5/5](D2-opt1-KVM-design-short/summary.json) |

各平台的 formal 目录包含能力、固定搬运、视觉、三路并发、底盘和单关节运动、急停与输入校验等结果。满载三路并发的 Opt1 首批缺同期负载证据，保留[首批](D2-opt1-formal/exp_d_resident_direct/result.json)和[独立复测](D2-opt1-formal/exp_d_resident_direct-r2/result.json)。报告采用首批空闲数据和复测满载数据。

| 平台 | 正式目录 | 满载验证 | 携物急停 | 抓取途中断线 | 含糊输入 |
| --- | --- | --- | --- | --- | --- |
| Linux | [全部](L0-formal) | [记录](L0-S4-validation/result.json) | [记录](L0-formal/exp_f/loaded-stop/result.json) | [记录](L0-stock014-pilot-reconnect/result.json) | [首批](L0-formal-F4-ambiguous/result.json) · [复测](L0-formal-F4-ambiguous-r2/result.json) |
| Fair | [全部](D2-fair-formal) | [记录](D2-fair-formal-S4-validation/result.json) | [记录](D2-fair-formal/exp_f/loaded-stop/result.json) | [首批](D2-fair-fault-only-F2/result.json) · [续测](D2-fair-fault-only-F2-r2/result.json) | [记录](D2-fair-formal-F4-ambiguous/result.json) |
| Opt1 | [全部](D2-opt1-formal) | [记录](D2-opt1-formal-S4-validation/result.json) | [记录](D2-opt1-formal/exp_f/loaded-stop/result.json) | [首批](D2-opt1-fault-only-F2/result.json) · [续测](D2-opt1-fault-only-F2-r2/result.json) | [记录](D2-opt1-formal-F4-ambiguous/result.json) |

## 数据范围与校验

归档包含 741 份 JSON 结果、复核和负载记录，沿用原 `build/bench` 下的相对目录结构。10 份 Linux 恢复记录中的本机仓库绝对路径已改成仓库相对路径。保留原试次编号、失败、执行状态和测量值。虚拟机镜像、原始视频与轨迹流、服务日志、认证配置及后两组实验均未纳入。

在本目录运行以下命令，可用 [SHA-256 文件校验清单](SHA256SUMS) 检查每份 JSON 是否与发布版本一致。

```sh
sha256sum -c SHA256SUMS
```
