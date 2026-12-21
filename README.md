# EmbodiedOS-Sim

## lcr 分支 · 双核 StarryOS v236 正式实验

[正式源码与核验方法](experiments/starry-v236/README.md) · [实验资料导航](experiments/starry-v236/final_exp/README.md) · [六组完整报告](experiments/starry-v236/final_exp/05_证据归档/formal-241/StarryOS双核v236_正式实验与六组对比报告.md) · [调度与日志索引](experiments/starry-v236/final_exp/05_证据归档/formal-241/执行记录与日志索引.csv)

2026 年 12 月 21 日完成 Exp-A 至 Exp-F 的 38 个工况。267 个试次目录对应 705 条判定，649 条通过、56 条未通过，计划内缺测 0 条。统计单位包含独立请求、并发轮次和双箱任务对，不能将总体通过比例解释为搬运成功率。

满载固定四步中，Fair 与双核版各有 10/10 箱严格通过。整箱中位用时从 523.87 秒缩短到 236.21 秒，落点误差中位数从 2.422 毫米降到 1.326 毫米。满载自然语言双箱的整对通过从 4/5 降至 3/5。核数、执行链与宿主控制均有变化，结果反映整套系统在本批仿真中的表现。

在仓库根目录运行 `python3 -B experiments/starry-v236/verify_final.py` 可离线核对源码、执行脚本、报告与逐轮回执。[实验运行边界](experiments/starry-v236/final_exp/05_证据归档/formal-241/v236正式实验运行边界.md)说明客机、宿主和云端分工。下文保留主分支早期网页演示的说明。

## 早期网页演示

StarryOS Guest 运行 Studio Gateway、Semantic Server、Pilot 和 Skill worker。VM101 上的 MuJoCo Runtime 提供场景、传感器与物理反馈，Agent 可调用 DeepSeek 生成待审批的计划。当前网页演示由 Guest Pilot 连接 Linux AbilityFramework。Guest 原生 AbilityFramework 的复测结果见[模块接入与验收](docs/模块接入与验收.md)。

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

队友从 `main` 部署时，先看[网页搬运联调配置](GUIDE.md#网页搬运联调配置)。第 1–5 项和联调配置下的第 7–9 项已有实测，第 6 项原生验收通过 5 项实际调用，抓取规划与机械臂运动仍缺终态。[验收状态与回执](docs/模块接入与验收.md#non6-acceptance-20261205) · [总体结构图](docs/figures/module-architecture/00-overview.png) · [九张模块结构图](docs/figures/module-architecture)

[Semantic Framework 固定版本](https://github.com/insightos-community/Semantic-Framework/tree/7e484225d37ca33651cb48f9789e81b13d32c1f4) · [官方组件版本清单](https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json)
