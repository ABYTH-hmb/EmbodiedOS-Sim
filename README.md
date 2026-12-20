# EmbodiedOS-Sim

[设计文档](docs/设计文档.md) · [过程性资料](docs/过程性资料/README.md) · [线上仓库提交记录](docs/过程性资料/线上仓库提交记录.md)

用户在 Studio 输入自然语言指令。DeepSeek 生成候选计划，审批后由 StarryOS 客户机内的 Semantic Server、Pilot、技能和能力进程执行导航、抓取、携箱转运与放置。宿主机上的 MuJoCo 提供场景、传感器与物理反馈。

- [系统架构与接口](docs/设计文档.md#ch3)和[九个模块的实现](docs/设计文档.md#ch4)说明应用与内核各自承担的工作。
- [平台装配与启动核查](docs/设计文档.md#a)说明如何准备运行环境。[实验运行指南](docs/过程性资料/实验记录/D2实验运行与分析指南.md)列出测试条件和命令。
- [五组实验及复核方法](docs/过程性资料/实验数据/README.md)给出逐轮数据、统计口径和离线校验入口。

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
