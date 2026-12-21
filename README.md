# EmbodiedOS-Sim

[设计文档](docs/设计文档.md) · [过程性资料](docs/过程性资料/README.md) · [线上仓库提交记录](docs/过程性资料/线上仓库提交记录.md)

用户在 Studio 输入自然语言指令。DeepSeek 生成候选计划，审批后由 StarryOS 客户机内的 Semantic Server、Pilot、技能和能力进程执行导航、抓取、携箱转运与放置。宿主机上的 MuJoCo 提供场景、传感器与物理反馈。

- [系统架构与接口](docs/设计文档.md#ch3)和[九个模块的实现](docs/设计文档.md#ch4)说明应用与内核各自承担的工作。
- [平台装配与启动核查](docs/设计文档.md#a)说明如何准备运行环境。[实验运行指南](docs/过程性资料/实验记录/D2实验运行与分析指南.md)列出测试条件和命令。
- [12 月 16 日五组实验及复核方法](docs/过程性资料/实验数据/README.md)给出逐轮数据、统计口径和离线校验入口。

## 双核 StarryOS v236 正式实验

[正式源码与核验方法](experiments/starry-v236/README.md) · [实验资料导航](experiments/starry-v236/final_exp/README.md) · [六组完整报告](experiments/starry-v236/final_exp/05_证据归档/formal-241/StarryOS双核v236_正式实验与六组对比报告.md) · [调度与日志索引](experiments/starry-v236/final_exp/05_证据归档/formal-241/执行记录与日志索引.csv)

2026 年 12 月 21 日完成 Exp-A 至 Exp-F 的 38 个工况。267 个试次目录对应 705 条判定，649 条通过、56 条未通过，计划内缺测 0 条。统计单位包含独立请求、并发轮次和双箱任务对，不能将总体通过比例解释为搬运成功率。

满载固定四步中，Fair 与双核版各有 10/10 箱严格通过。整箱中位用时从 523.87 秒缩短到 236.21 秒，落点误差中位数从 2.422 毫米降到 1.326 毫米。满载自然语言双箱的整对通过从 4/5 降至 3/5。核数、执行链与宿主控制均有变化，结果反映整套系统在本批仿真中的表现。

在仓库根目录运行 `python3 -B experiments/starry-v236/verify_final.py` 可离线核对源码、执行脚本、报告与逐轮回执。[实验运行边界](experiments/starry-v236/final_exp/05_证据归档/formal-241/v236正式实验运行边界.md)说明客机、宿主和云端分工。

[12 月 19 日五组复验快照](docs/过程性资料/实验记录/EmbodiedOS-Sim_五组实验与优化复验全指标_A-F_20261219.md)保留优化过程的阶段数据，正式结果见上方 12 月 21 日的六组报告。

## 代码位置

| 位置 | 职责 |
| --- | --- |
| `platform/guest/prepare.sh`、`prepare.py` | 镜像装配入口与固定发行包筛选、依赖安装 |
| `platform/guest/init.sh`、`verify.py` | Guest 服务启动与 Guest 内的基础、SDK、Ability 验证 |
| `platform/guest/patches/` | 按 Server、Studio、Ability 分组的可选兼容补丁 |
| `platform/semantic/` | 与 0.1.4 发行包配套的 Semantic Framework 源码快照 |
| `source/tgoskits/` | StarryOS 内核、libembodied 和独立内核实验 |
| `scripts/democtl.sh`、`verify_platform.py` | 宿主的镜像构建、QEMU 生命周期和接口验收 |

部署沿用原版 Pilot、Robot Bundle 和 SDK。构建时从固定发行包装配 Guest，字节及权限相同的 Pilot 和本地库别名共享文件内容。构建产物、镜像和验收日志保存在 `build/`。

[Semantic Framework 固定版本](https://github.com/insightos-community/Semantic-Framework/tree/7e484225d37ca33651cb48f9789e81b13d32c1f4) · [官方组件版本清单](https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json)
