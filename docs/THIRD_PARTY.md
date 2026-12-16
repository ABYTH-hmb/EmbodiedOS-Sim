# 第三方组件与归属

## 一、基础项目

| 组件 | 用途 | 来源与许可位置 |
|---|---|---|
| TGOSKits / StarryOS / ArceOS 组件 | 内核、系统调用、既有 Deadline/CBS 与构建环境 | [冻结版本](https://github.com/rcore-os/tgoskits/tree/3686ff71f00072fdf13edc3785c06a790899d47b)及[内核随附许可](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/source/tgoskits/LICENSE) |
| QEMU | 运行 RISC-V 与 x86_64 Guest | [QEMU 项目](https://www.qemu.org/) |
| MuJoCo | 场景推进、接触求解与物体位姿 | [MuJoCo 源码](https://github.com/google-deepmind/mujoco) |

## 二、随平台使用的运行库和程序

| 组件 | 如何使用 | 固定来源 |
|---|---|---|
| Semantic、Pilot、Skill、R1 Pro SDK | 在兼容运行环境装配，保留原版导航、抓取与放置行为 | [0.1.4 组件清单](https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json) |
| AbilityFramework | 加载能力实例，提供任务和心跳接口 | [固定源码](https://github.com/insightos-community/AbilityFramework/tree/d2dfd22410437f7fdbf72f247847e8fcab420ed9) |
| Linux glibc CPython 3.13 运行环境 | 运行配套 Python 包和能力 worker | [Guest 准备要求](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/GUIDE.md) |

## 三、模型与数据集

R1 Pro 模型和拆码垛场景来自对应发行配置。桥接绿色目标实验使用颜色阈值与质心；软件执行槽测试使用生成的占槽负载。报告的架构与性能图来自团队[主线图表目录](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/ed8853712e82f20728d8b390ba96c349f761ae75/docs/figures)。材料组织参照 [Posad 队的提交仓库](https://github.com/rcore-os/tgoskits-aios-CSCC2026/tree/e86f75548e7e1fee03be3b0bfd9af4c2bb9f035d)。第三方资产按实际取得版本的授权与声明使用。

| 材料 | 来源 | 在本项目中的用途 |
|---|---|---|
| R1 Pro 与 `layout_smoke` 场景 | 0.1.4 配套发行配置 | 产生 RGB、位姿及夹具接触 |
| 架构图、历史动作与调度图 | main 的 `docs/figures/` | 对应团队当时的实现和两批实验 |
| 本次重绘的高度、缓冲与队列图 | [原生搬运记录](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md)及[hmb 内核基线](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/docs/runtime-baseline.md)、[第二轮对比](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/与类似项目对比分析.md) | 保留各自试验单位、日期、对照组与截止线 |

Posad 的图用于参照说明方式，本项目配图中的机器人、数值与流程均以 EmbodiedOS-Sim 记录为依据。
