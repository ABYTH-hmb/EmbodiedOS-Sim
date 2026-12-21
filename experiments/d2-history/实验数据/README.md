# D2 五组正式实验与结果

[五组对比与失败轮号](d2-opt2-matched/README.md) · [抓取中断线重连](d2-opt2-matched/F2.md) · [前三组分项报告](../实验记录/D2_前三组实验结果与对比分析.md) · [平台运行指南](../实验记录/D2实验运行与分析指南.md)

2026 年 12 月 16 日封存。Linux、StarryOS Fair 和 Opt1 按各自历史清单核对，后两组采用与 Opt1 对齐的同轮次方案。清单测满说明登记试次均有终态，包含失败。下表固定四步按箱统计，原句连续搬运只有两箱完整成功才算一对。

|组别|工况已测|固定四步空闲|固定四步满载|原句双箱空闲|原句双箱满载|独立原句单箱空闲|
|---|---:|---:|---:|---:|---:|---:|
|[Linux](d2-first-three/L0-formal/summary.json)|23/23|8/10|6/10|2/5|3/5|3/5|
|[StarryOS Fair](d2-first-three/D2-fair-formal/summary.json)|23/23|10/10|10/10|5/5|4/5|5/5|
|[StarryOS Opt1](d2-first-three/D2-opt1-formal/summary.json)|25/25|10/10|9/10|5/5|3/5|5/5|
|[Opt2](d2-opt2-matched/rounds.csv)|25/25|9/10|7/10|4/5|4/5|5/5|
|[Opt1+Opt2](d2-opt2-matched/rounds.csv)|25/25|10/10|6/10|5/5|2/5|4/5|

独立 Opt2 启用图像缓冲、作业仲裁与视觉门控。联合组增加关键线程调度和周期计账。满载同时施加处理器竞争、内存缓冲申请、后台规划与原生 Studio 浏览器负载。历史 Linux 和 Fair 无内核门控两项。历史 Opt1 的另列原句单箱曾使用 24 秒求解预算，新两组使用 3 秒。资源、版本和试次构成的差异详见五组对比报告。

## 如何查一轮结果

1. [前三组目录](d2-first-three/README.md)提供 741 份 JSON 文件，按批次、负载和轮号查找。原有校验清单保留。
2. [后两组逐轮表](d2-opt2-matched/rounds.csv)包含 1,410 行。用 `group`、`case`、`load`、`variant` 和 `round` 定位。最后一列 `terminal` 是相对 `d2-opt2-matched/` 的终态文件路径。部分能力复用同一客机，多个轮号可指向同一文件。
3. [正式矩阵](d2-opt2-matched/D2-opt2-integration/formal-matrix.json)记录每个试次的指标和终态。[覆盖核对](d2-opt2-matched/D2-opt2-integration/formal-coverage-audit.json)列出缺测及失败。Opt2 有 664 项通过、41 项失败，联合组有 653 项通过、52 项失败，待运行均为 0。总数混合能力调用、单箱、双箱、并发及故障，不代表搬运成功率。
4. [断线重连原件核对](d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-pilot-drop-v1/final-audit-v1.json)覆盖 20 次正式提交、19 次实际断线。未进入故障阶段的 1 次模型调用超时按正式失败保留。未触发的指标不能补零。

## 无需仿真环境的复核

在仓库根目录运行下面的命令，只需要 Python 3 标准库。它读取仓库归档，校验两份 SHA-256 文件清单，重新统计前三组，逐项比对后两组矩阵与终态文件，并检查断线重连的动作编号。不会启动虚拟机、联网或调用模型。

```sh
python3 -B scripts/bench/verify_published_d2.py
```

[前三组校验清单](d2-first-three/SHA256SUMS) · [后两组校验清单](d2-opt2-matched/SHA256SUMS) · [同轮次规则](../../../build/bench/D2-opt2-integration/matched-experiment-rules.md)

## 归档范围

后两组收录 5,084 份 JSON 及一份逐轮表，保留原始相对目录、试次编号、成功和失败、审批与物理结果、内核计数及关键复核回执。正式矩阵沿用本机原始字节及校验摘要。记录中的源文件绝对路径表示试验当时的运行环境。旧报告可能引用仅保存在实验机上的中间文件。仓库内阅读请使用本页上方的对比与重连报告。

内核、客机配置、补丁及实验脚本分别位于 [StarryOS 源码](../../../source/tgoskits/os/StarryOS)、[客机准备](../../../platform/guest)、[实验脚本](../../../scripts/bench) 和 [登记与复核工具](../../../build/bench/D2-opt2-integration)。历史实验配套脚本位于 [D2-hwaccel-verification](../../../build/bench/D2-hwaccel-verification)。本仓库保留代码和实验结果，运行需要另行准备镜像、物理资源与授权。虚拟机磁盘、编译产物、逐帧轨迹流、服务日志、本机认证配置和凭据不随结果分发。重新核对全部原始轨迹须使用实验机留存的原件。
