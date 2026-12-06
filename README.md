# EmbodiedOS-Sim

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
