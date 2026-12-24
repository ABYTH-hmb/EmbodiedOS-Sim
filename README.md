# EmbodiedOS-Sim · 基于 StarryOS 的自然语言机器人搬运应用

2026 年全国大学生计算机系统能力大赛 · 操作系统设计赛 · 华东区域赛

| 项目 | 内容 |
| --- | --- |
| 参赛赛道 | OS 应用开发赛道 |
| 目标平台 | x86_64 StarryOS，R1 Pro 双臂移动机器人仿真模型 |
| 实验环境 | Ubuntu 宿主机，QEMU/KVM，MuJoCo 仓储仿真。双核实验版 v236 使用 2 个虚拟处理器和 4 GiB 内存 |

本项目面向仓储场景中的自然语言机器人搬运任务，将原本运行在 Linux 上的 **InsightOS Semantic 具身智能平台移植到 StarryOS**，以 R1 Pro 双臂移动机器人开展仿真验证。用户用中文指定箱体与目标位置，云端 DeepSeek 生成候选计划；用户审批后，StarryOS 客户机负责技能调度、视觉处理、路径规划与双臂关节求解，驱动机器人完成导航、抓取、携物导航和放置。Ubuntu 宿主机保留 MuJoCo 仿真、相机渲染与部分控制补偿。

项目工作分为 **平台兼容适配与内核优化**。平台侧解决能力服务启动、状态重试与技能交接问题，并优化碰撞模型加载和连续路点求解；内核侧复用已有 EDF/CBS，为控制线程增加周期登记、预算准入与运行计时，结合图像缓冲租约、软件作业仲裁和双核起始核协同管理并发负载。实验以原生 Linux 为参照，对五种 StarryOS 配置进行比较，并结合平台执行回执与仿真轨迹核验搬运和放置结果。

[上游基线](#上游基线) · [增量分析](#增量分析) · [兼容问题解决](#兼容问题解决) · [内核创新点](#内核创新点) · [实验结果](#实验结果) · [构建与运行](#构建与运行)

[![系统总体架构与自然语言搬运流程](docs/figures/ch3-architecture.svg)](docs/figures/ch3-architecture.svg)

## 提交材料

| 材料 | 入口 | 建议查阅 |
| --- | --- | --- |
| 设计文档 | [设计文档 PDF，40 页（最新）](docs/EmbodiedOS-Sim-设计文档.pdf) · [设计文档 Markdown（全文）](docs/设计文档.md) | Markdown 章节索引：[背景与目标](docs/设计文档.md#ch1) · [系统架构](docs/设计文档.md#ch3) · [实验设计](docs/设计文档.md#ch6) · [实验分析](docs/设计文档.md#ch7) |
| 答辩幻灯片 | [答辩 PPT，21 页（最新）](docs/答辩材料/EmbodiedOS-Sim-ppt.pptx) | 第 1–3 页介绍背景与目标，第 4–7 页讲平台移植，第 8–11 页讲内核优化，第 12–13 页介绍实验设计，第 14–16 页展示[网页端实验](#网页端实验展示)，第 17–21 页汇总结果、贡献与开发记录 |
| 作品演示视频 | [最终演示视频（百度网盘）](https://pan.baidu.com/s/1VVrnzPhfepFf7lHdn71biw?pwd=dt5j) | 文件：`EmbodiedOS-Sim-视频.mp4` · 提取码：`dt5j` |

## 上游基线

我们将移植起点固定在两个已有系统上。TGOSKits 提供 StarryOS 的进程、网络和调度能力，InsightOS Semantic 提供自然语言规划及机器人执行框架。项目的增量从二者之间的连接开始，延伸到 x86_64 StarryOS 上的应用部署、运行优化和实验验证。

**上游基线组件与采用版本**

| 部分 | 来源 | 基线 | 说明 |
|---|---|---|---|
| 操作系统内核 | [rcore-os/tgoskits](https://github.com/rcore-os/tgoskits/tree/3686ff71f00072fdf13edc3785c06a790899d47b) | `dev` 分支 `3686ff71f`，2026 年 11 月 15 日冻结 | 提供 StarryOS、ArceOS 组件、进程与线程管理、设备文件及 EDF/CBS 调度机制 |
| 自然语言应用平台 | [InsightOS Semantic](https://github.com/insightos-community/Semantic-Framework/tree/7e484225d37ca33651cb48f9789e81b13d32c1f4) | 发行版 `0.1.4`，框架源码 `7e484225d` | 提供 Studio、Server、Pilot，以及计划生成、用户审批、工作流调度和技能执行功能 |
| 机器人能力与技能 | [官方发行包](https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json)、[AbilityFramework](https://github.com/insightos-community/AbilityFramework/tree/d2dfd22410437f7fdbf72f247847e8fcab420ed9) | `r1pro-mujoco-0.5.0-dev`，CPython 3.13 | 提供 R1 Pro SDK、七类机器人能力，以及导航、抓取、放置三种技能 |
| 物理仿真 | [MuJoCo](https://github.com/google-deepmind/mujoco) 与平台仿真插件 | MuJoCo `3.4.0`，插件 `0.4.0-dev` | 在 Ubuntu 宿主机上计算机器人运动、夹爪接触和箱体位姿 |
| 模型服务 | DeepSeek 云端服务 | D2 实验使用 DeepSeek Flash | 根据场景与指令返回计划或工具调用，模型推理由服务商完成 |

## 增量分析

下表列出本队在上游基线之上的增量贡献。提交链接指向本项目仓库；现有记录未提供对应的上游合并请求编号。

**增量贡献与项目提交**

| 贡献 | 位置 | 上游状态与项目提交 |
|---|---|---|
| 将 Semantic 发行包、CPython 和机器人包装入 StarryOS 镜像，在客户机中启动网关、Server 和 Pilot，并接入宿主机 MuJoCo | [镜像装配](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/platform/guest/prepare.py)、[服务启动](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/platform/guest/init.sh) | 随应用提交 [`41df879fc`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/41df879fc2c8e84c7fd490a1a9a8ede02f9df7a9) |
| 修复能力服务启动时的消息总线线程互等，按机器人包设置启动等待时间，并在状态查询暂时失败时沿用原任务编号重试 | [启动补丁](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/platform/guest/patches/ability/ability-framework-startup.patch)、[受管启动](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/platform/guest/patches/server/managed-startup-budget.patch)、[状态查询](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/platform/guest/patches/pilot/task-status-retry.patch) | 平台兼容补丁 [`6030626c9`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/6030626c992ab0c9f70581229f65117e6700ecf1)、[`36ed9d1aa`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/36ed9d1aa0ca7eefc3bec36cc261ec60b8d52a0c) |
| 前一技能结束后，检查机器人是否空闲、代理是否在线，再派发下一技能 | [技能交接](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/platform/guest/patches/server/robot-skill-handoff.patch) | 可选服务端补丁 [`2aad363da`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/2aad363da4a34acbb0d9e198479749daf72effc2) |
| 运动规划初始化时只加载碰撞几何，省去显示网格的重复解析 | [模型加载](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/platform/guest/patches/ability/collision-only-kinematics.patch) | SDK 补丁 [`985d550e6`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/985d550e6bf15441893631b0c172ef99e086e3b0) |
| 为相邻双臂路点尝试完整迭代步，误差下降不足时回退到原搜索方法 | [双臂逆运动学](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/platform/guest/patches/ability/bilateral-waypoint-step.patch) | 可选 SDK 补丁 [`2aad363da`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/2aad363da4a34acbb0d9e198479749daf72effc2) |
| 在 QEMU 启动脚本中加入 TCG 与 KVM 选择，支持同一客户机切换执行方式 | [虚拟机启动器](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/scripts/democtl.sh) | 随应用提交 [`2aad363da`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/2aad363da4a34acbb0d9e198479749daf72effc2) |
| 将线程预算、截止期和周期接入已有的 EDF/CBS 调度器 | [调度参数适配](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/source/tgoskits/os/StarryOS/kernel/src/embodied/sched/apply.rs) | 项目内核提交 [`3ea705d4b`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/3ea705d4bcad36ecc7b93d2cbdb85dab7697539b) |
| 按类别管理缓冲区配额，为高关键级任务预留容量，并对软件作业排队仲裁 | [缓冲区](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/source/tgoskits/os/StarryOS/kernel/src/embodied/buffer/)、[作业队列](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/source/tgoskits/os/StarryOS/kernel/src/embodied/accel/) | 项目内核提交 [`a2b630d5b`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/a2b630d5b9b1ed355ac575076e82657c3f6e4108) |
| 为双核版选择采集与计算的起始核，过载时联动收紧后台作业准入和缓冲配额 | [双核调度](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/70160bd77e026069eeb3410cd1a7cb729068bf1c/experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/embodied/sched/apply.rs#L57-L111)、[过载管理](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/source/tgoskits/os/StarryOS/kernel/src/embodied/manager.rs) | v236 内核快照；[`b286eb640`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/b286eb640828538f251c58a26df29e1fba205b3b)、[`5520dbb0c`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/5520dbb0c9c65434b2aefc2f5a2bda17957badd0) |
| 为 `/dev/embodied` 增加视觉帧龄检查，允许应用在动作下发前查询输入是否过期 | [内核检查](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/source/tgoskits/os/StarryOS/kernel/src/pseudofs/dev/embodied.rs)、[应用接口](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/platform/guest/patches/server/embodied-dev-api.patch) | 内核 [`934bbb398`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/934bbb398ff5812aa36ff0cb440a590b82387a76)，应用 [`56db45b5b`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/56db45b5b6e8a02732efa5ab65277e6d4616d867) |
| 编写六类对照实验脚本，将工作流回执与 MuJoCo 轨迹逐箱核对，保留失败和复测记录 | [实验脚本](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/scripts/bench/)、[物理验收](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/53002d4ac8a03c50f18a6df44a5f9a44f1da53c4/build/bench/D2-hwaccel-verification/settling.py) | 脚本 [`dcfaa87f4`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/dcfaa87f487632692ea12355f2817ca35cc7dd67)，归档 [`120f980c8`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/120f980c864dbd099b5b00d1dc4908cf5e037aca) |

## 兼容问题解决

按[设计文档第 4 章](docs/设计文档.md#ch4)，平台迁入 StarryOS 后，先解决能力进程启动、状态查询、技能交接和规划求解的运行问题，再将能力进程接入内核设备接口。这部分主要位于客户机用户态。

| 环节 | 遇到的问题 | 解决方式 | 实现位置 |
| --- | --- | --- | --- |
| 能力服务启动与就绪 | 消息总线线程与生命周期锁形成启动互等；首次安装技能可能超过原有 120 秒等待。 | 当前线程处理实例查询、程序位置查询与启动提交，其余请求继续排队；按机器人包的就绪时限等待，核对七项能力和三种技能。 | [启动补丁](platform/guest/patches/ability/ability-framework-startup.patch) · [就绪预算](platform/guest/patches/server/managed-startup-budget.patch) |
| 状态查询与技能交接 | 暂时读取失败会中断工作流；上一步结束时 Pilot 可能仍忙。 | 沿用原任务号，对可恢复读取错误最多重试两次；保留任务占用，确认代理在线、机器人空闲、旧执行号清空和能力框架就绪后再交接。 | [查询重试](platform/guest/patches/pilot/task-status-retry.patch) · [技能交接](platform/guest/patches/server/robot-skill-handoff.patch) |
| 规划器初始化 | 首次加载同时解析碰撞几何和显示网格，产生额外初始化开销。 | 规划器只建立碰撞几何，三维显示模型交由 Studio 加载；保留 38 个碰撞几何和 626 个碰撞对。收益仅发生在首次加载。 | [碰撞模型加载](platform/guest/patches/ability/collision-only-kinematics.patch) |
| 双臂连续路点求解 | 相邻关节解已接近，原算法仍从十分之一修正量开始搜索。 | 沿用前一路点解；满足双臂目标、无固定手及小修正量条件时先试完整步长并裁剪关节限位，误差降至原值一半以下才接受，否则回退原搜索。 | [连续路点求解](platform/guest/patches/ability/bilateral-waypoint-step.patch) |
| 接口适配 | 能力进程需要提交周期、图像和计算请求，并取得可核对采集时间的观测。 | 新增 `/dev/embodied` 的 25 条 `ioctl` 及 `read`、`mmap`，由 `libembodied` 的 27 个 C 调用封装；Server 增加设备状态与视觉检查入口，SDK 增加 `latest_timed()`。原有 HTTP/WebSocket 路径与字段大多沿用。 | [设备 ABI](source/tgoskits/apps/starry/embodied-runtime/libembodied/include/embodied_uapi.h) · [用户态封装](source/tgoskits/apps/starry/embodied-runtime/libembodied/) · [Server 对接](platform/guest/patches/server/embodied-dev-api.patch) |

动作下发前通过视觉帧龄检查确认输入有效，并按原任务号关联执行回执。各层接口与部署位置见[第 4 章接口适配](docs/设计文档.md#43-接口适配)和[平台接口与通信配置](docs/平台接口与通信配置.md)。

## 内核创新点

按照[设计文档第 5 章](docs/设计文档.md#ch5)，三项优化面向控制、图像采集与规划同时争用处理器和内存的场景，分别管理控制周期、图像与计算资源，以及感知和计算线程的起始核。

| 内核创新点 | 解决的问题 | 实现重点 | 代码 |
| --- | --- | --- | --- |
| ① [面向机器人控制的线程调度与周期管理](docs/设计文档.md#i1) | 普通线程提交缺少周期和预算信息，控制反馈可能被感知、规划与后台计算推迟。 | 只登记周期反馈线程，为 HC/SC 采用高预算、AI/BE 采用低预算，保证预算占周期的总比值不超过 70%；将参数接入已有 EDF/CBS，注销后恢复原策略。逐周期记录墙钟与线程 CPU 时间，仅在墙钟超高预算且 CPU 用时达到高预算 80% 时判过载，缺少 CPU 采样时回退墙钟。 | [准入](source/tgoskits/os/StarryOS/kernel/src/embodied/sched/admission.rs) · [调度适配](source/tgoskits/os/StarryOS/kernel/src/embodied/sched/apply.rs) · [周期计时](source/tgoskits/os/StarryOS/kernel/src/embodied/sched/accounting.rs) · [用户态接入](platform/guest/managed_cycles.py) |
| ② [面向视觉感知的缓冲区与计算资源管理](docs/设计文档.md#i2) | 缓冲槽位复用可能让规划器读错图像；规划与抓取求解会和后台作业争用执行机会。 | 缓冲池分类计量并预留控制对象，`BUF_IMPORT` 核验长度、封印与配额，`BUF_ATTACH` 获取租约，以对象编号和代次识别复用；调用侧核对同帧时间与序号。软件作业先获执行槽再运行用户态算法，按关键级、截止期和提交顺序仲裁，结束后归还。 | [缓冲池](source/tgoskits/os/StarryOS/kernel/src/embodied/buffer/pool.rs) · [作业队列](source/tgoskits/os/StarryOS/kernel/src/embodied/accel/queue.rs) · [图像接入](platform/guest/managed_sensor.py) · [作业接入](platform/guest/managed_accel.py) |
| ③ [面向感知与计算的双核协同优化](docs/设计文档.md#i3) | 即使提供两个 vCPU，感知与计算仍可能从同一颗核开始并相互等待。 | 仅处理采用 Fair 且原本允许两核的线程。`stage_sensor` 在安装周期调度前为 SC 传感器线程选择 0 号核，`stage_compute` 在作业计时开始后为计算线程选择 1 号核；临时收窄 CPU 集促成迁移，完成后恢复并核对原集合，保留并发外部设置，后续唤醒仍由调度器选核。 | [v236 起始核与恢复检查](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/embodied/sched/apply.rs) · [锁版源码及构建参数](experiments/starry-v236/README.md) |

[内核架构图](docs/figures/ch3-kernel.svg) · [线程与周期流程](docs/figures/ch5-thread-scheduling.svg) · [缓冲与作业流程](docs/figures/ch5-buffer-jobs.svg) · [双核协同流程](docs/figures/ch5-dual-core.svg)

<a id="六组实验对照"></a>

## 实验结果

### 网页端实验展示

用户在 Studio 输入中文指令并批准计划后，R1 Pro 将蓝箱从 A 托盘搬到 B 托盘第一格。点击图片可查看原图。

| A 托盘抓取 | B 托盘放置 |
| :---: | :---: |
| [![Studio 中的 R1 Pro 伸出双臂，靠近蓝箱两侧的把手](docs/figures/web-demo/01-grasp.png)](docs/figures/web-demo/01-grasp.png) | [![R1 Pro 将蓝箱放入 B 托盘第一格并松开夹爪](docs/figures/web-demo/02-place.png)](docs/figures/web-demo/02-place.png) |
| 左右夹爪靠近把手，终端分别记录接触信号。 | 从发令到放箱用时 **231.1&nbsp;秒**，落点误差 **1.53&nbsp;毫米**。 |
| **单箱导航（Exp-A）** | **四种仓储布局** |
| [![终端启动 Exp-A，Studio 显示机器人到达单箱取货工位](docs/figures/web-demo/03-navigation.png)](docs/figures/web-demo/03-navigation.png) | [![单箱、12 个大箱、12 个小箱和 24 个大小箱混放的相机画面](docs/figures/web-demo/04-layouts.png)](docs/figures/web-demo/04-layouts.png) |
| 双核版空闲时 **10 次导航均通过**，耗时中位数 **15.11&nbsp;秒**。 | 对比单箱、整垛和大小箱混放时底盘的转向与前移。 |
| **满载第 8 轮 · 第 222 秒** | **满载第 8 轮 · 五组均完成搬运** |
| [![五组搬运任务按起点对齐后，第 222 秒的同步画面](docs/figures/web-demo/05-load-progress.png)](docs/figures/web-demo/05-load-progress.png) | [![五组均完成搬运，画面列出各组用时和水平落点误差](docs/figures/web-demo/06-load-results.png)](docs/figures/web-demo/06-load-results.png) |
| 双核版已开始放箱，基础版和调度优化版仍在抓取。 | 双核版用时 **237.58&nbsp;秒**，基础版用时 **522.34&nbsp;秒**。 |

### Exp-B 搬运结果

上图回放的是五组配置的第 8 轮满载实验；同一组网页端画面见[设计文档第 7.1 节](docs/设计文档.md#71-网页端真实运行复现)。下表汇总[第 7.2 节](docs/设计文档.md#72-六组对照下的任务完成与响应)中六组配置的多轮结果。

每种工况下，固定参数测试提交 10 箱，依次执行空载导航、抓取、携物导航和放置。自然语言测试计划连续搬运 5 对箱子，每对任务都经过计划生成与审批。

#### S4 强干扰：B2 固定参数搬运、B5 自然语言连续搬运

后台叠加 4 个 CPU 进程、1 个内存进程，以及后台规划、场景快照和模型下载。

| 配置 | 固定参数搬运通过 | 整箱 P50 / s | 落点误差 P50 / mm | 原句通过 / 提交 | 原句 P50 / s | 整对通过 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Linux | 6/10 | 143.53 | 1.428 | 8/10 | 170.26 | 3/5 |
| Fair | 10/10 | 523.87 | 2.422 | 8/10 | 681.71 | 4/5 |
| 调度组 | 9/10 | 529.78 | 2.381 | 7/10 | 826.11 | 3/5 |
| 资源组 | 7/10 | 558.48 | 1.490 | 8/9 | 658.72 | 4/5 |
| 单核联合组 | 6/10 | 423.67 | 1.904 | 5/8 | 536.24 | 2/5 |
| 双核联合组（v236） | 10/10 | 236.21 | 1.326 | 7/9 | 286.92 | 3/5 |

#### 无额外干扰：B1 固定参数搬运、B4 自然语言连续搬运

空闲工况不额外增加后台压力，各配置按其既定部署运行。

| 配置 | 固定参数搬运通过 | 整箱 P50 / s | 连续双箱通过 | 原句 P50 / s |
| --- | ---: | ---: | ---: | ---: |
| Linux | 8/10 | 129.28 | 2/5 | 164.93 |
| Fair | 10/10 | 187.70 | 5/5 | 244.05 |
| 调度组 | 10/10 | 198.35 | 5/5 | 281.07 |
| 资源组 | 9/10 | 172.79 | 4/5 | 200.42 |
| 单核联合组 | 10/10 | 191.01 | 5/5 | 220.68 |
| 双核联合组（v236） | 10/10 | 179.24 | 5/5 | 221.73 |

耗时和落点误差取成功箱的中位数；“原句通过 / 提交”保留实际提交分母，整对与连续双箱均按计划 5 对计数。

**结论：** 强干扰下，v236 与 Fair 固定搬运同为 10/10，整箱 P50 缩短 **54.91%**，自然语言成功箱耗时在五组 StarryOS 中最低，但完整双箱仍为 **3/5 对**。空闲下四种 StarryOS 配置均完成 5/5 对，优化效果需结合负载与整套部署条件评价，不能单独归因于某项内核机制。

## 后续工作

依托 StarryOS 已有的[底盘、机械臂与相机等硬件控制实践](https://github.com/rcore-os/tgoskits/issues/1687)，后续以打通“自然语言指令—计划审批—技能调度—硬件执行—可核验回执”的全链路为目标，保留目标与任务标识，用设备适配层连接真实底盘、双臂、夹爪和传感器；在分阶段实机验证通过后，移除当前部署在 Linux 宿主机中的 MuJoCo 仿真、相机渲染和仿真专用控制补偿模块。云端模型继续承担语义解释，实时约束落到本地控制硬件与内核接口，保护参数按实际硬件、负载和环境重新确定。

## 其它文档

| 内容 | 入口 |
| --- | --- |
| 设计与实现 | [背景、目标与开发过程](docs/设计文档.md#ch1) · [系统总体架构](docs/设计文档.md#ch3) · [平台桥接与接口适配](docs/设计文档.md#ch4) · [三项内核优化](docs/设计文档.md#ch5) · [接口分类索引](docs/平台接口与通信配置.md#d5) |
| 实验与复核 | [实验设计](docs/设计文档.md#ch6) · [结果与对比分析](docs/设计文档.md#ch7) · [实验记录](docs/过程性资料/实验记录/README.md) · [实验数据](docs/过程性资料/实验数据/README.md) · [双核 v236 正式归档](experiments/starry-v236/README.md) |
| 过程性资料 | [开发历程](docs/过程性资料/README.md) · [问题与解决记录](docs/过程性资料/开发记录/问题与解决记录.md) · [版本与开发记录](docs/版本与开发记录.md) · [线上仓库提交记录](docs/过程性资料/线上仓库提交记录.md) · [主线历史](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commits/main/) |
| 运行与排查 | [平台装配与启动核查](docs/平台装配与启动核查.md) · [实验复现](docs/实验复现.md) · [按接口回执定位异常](docs/平台接口与通信配置.md#d4) |

## 构建与运行

### 离线核验

在仓库根目录使用 Python 3.8 或更高版本。以下命令显式启用 UTF-8，避免 Windows 默认 GBK 编码导致历史中文 JSON 读取失败；Windows 中可将 `python3` 替换为 `python`。核验只读取源码和实验归档，不启动仿真或调用模型服务。Windows 克隆时可使用 `git clone -c core.autocrlf=false https://github.com/ABYTH-hmb/EmbodiedOS-Sim.git` 保留原始换行，避免字节摘要不一致。

```bash
python3 -X utf8 -B experiments/starry-v236/verify_final.py
python3 -X utf8 -B scripts/bench/verify_published_d2.py
```

成功时分别输出 `Final v236 verified` 和 `D2 archive verified`。核验内容与原始记录见[正式归档说明](experiments/starry-v236/README.md)。

### 在 Linux 宿主上启动已装配镜像

准备可用的 KVM、QEMU/OVMF、MuJoCo 场景服务、StarryOS 镜像和模型凭据。发行包、Python 运行目录与配置需按[平台装配与启动核查](docs/平台装配与启动核查.md)和[配置样例](platform/guest/config.env.example)提前装配，仓库不包含可直接启动的磁盘镜像或运行密钥。

启动器默认从 `build/guest` 读取已准备的 `starryos.elf`、`seed.img` 和 `smp`。使用其他装配目录时设置 `EMBODIED_GUEST_DIR`，启动核数以该目录中的 `smp` 记录为准。

```bash
export EMBODIED_QEMU_ACCEL=kvm
# 非默认装配目录时，先设置：
# export EMBODIED_GUEST_DIR=/absolute/path/to/prepared-guest
bash scripts/democtl.sh start-test
bash scripts/democtl.sh status
```

1. `start-test` 启动一次性快照；需要保留网页任务数据时使用 `start`。等待 `status` 显示 `HTTP ready`，打开输出的地址，默认是 [http://127.0.0.1:3000/](http://127.0.0.1:3000/)，登录口令读取 `status` 列出的管理员口令文件。
2. 确认场景可见、Pilot 在线、七项能力与三种技能就绪、机器人空闲，核对箱体与目标格后提交搬运指令并审批计划。
3. 查看四步执行回执与物理结果，确认释放和放稳。使用 `bash scripts/democtl.sh logs` 查看串口日志，结束后执行 `bash scripts/democtl.sh stop`。

### 构建并核对双核 v236 实验配置

`democtl.sh prepare` 默认从 `source/tgoskits` 构建 1 vCPU 客户机，不会自动还原正式实验的 v236。复现双核版时，应导出含 8 个差异文件的完整内核树，启用 `embodied` 并按 2 vCPU 构建，再部署到匹配的装配镜像；仅更改启动核数不足以还原实验条件。

在 Linux 仓库根目录执行。预先安装 Git、[指定 Rust 工具链](source/tgoskits/rust-toolchain.toml)、x86_64-linux-musl 工具，并缓存离线依赖。导出目录需位于仓库外且尚不存在。

```bash
python3 -X utf8 -B experiments/starry-v236/verify.py --export-kernel "$HOME/starry-v236-kernel" &&
(
  cd "$HOME/starry-v236-kernel" || exit 1
  export PATH="$HOME/.cargo/bin:$HOME/local/bin:$PATH"
  export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=3 MALLOC_ARENA_MAX=2
  export FEATURES=starry-kernel/embodied
  cargo xtask starry build --preset qemu-x86_64 --smp 2
)
```

按[锁版说明](experiments/starry-v236/README.md)和[实验装配条件](docs/平台装配与启动核查.md)核对实际内核摘要、KVM、2 vCPU、4 GiB 内存、3 秒单次求解上限，以及平台补丁、宿主控制补偿和场景参数。上述离线核验与源码构建不会重新执行搬运实验。

## 开源协议

TGOSKits 沿用[上游 Apache-2.0 许可证](source/tgoskits/LICENSE)。Semantic 的授权范围见[许可证](platform/semantic/LICENSE)及[适用范围说明](platform/semantic/LICENSE_SCOPE.md)。其他组件、模型和场景资源遵循各自许可。仓库根目录未另行声明统一许可证。

## AI 使用

团队使用 Codex 辅助阅读代码、排查问题、整理实验记录和制作答辩材料，并依据提交历史、执行日志和物理轨迹核对结果。应用运行时，DeepSeek Flash 生成候选计划，用户或实验程序审批后由 Pilot 调度执行。详见 [AI 使用说明](docs/过程性资料/开发记录/AI使用说明.md)。
