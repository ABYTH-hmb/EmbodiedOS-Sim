# EmbodiedOS-Sim · 基于 StarryOS 的自然语言机器人搬运应用

> 把 A 托盘上的蓝色大周转箱搬到 B 托盘第一行第一列空槽，按步骤执行并报告结果。

2026 年全国大学生计算机系统能力大赛 · 操作系统设计赛 · 华东区域赛

| 项目 | 内容 |
| --- | --- |
| 参赛赛道 | OS 应用开发赛道 |
| 目标平台 | x86_64 StarryOS，R1 Pro 双臂移动机器人仿真模型 |
| 实验环境 | Ubuntu 宿主机，QEMU/KVM，MuJoCo 仓储仿真。双核实验版 v236 使用 2 个虚拟处理器和 4 GiB 内存 |

我们将 **InsightOS Semantic 具身智能应用平台移植到 StarryOS**。用户在 Studio 输入上面的指令并批准计划后，机器人驶向 A 托盘，双臂抓起蓝箱，带箱驶向 B 托盘，将箱子放入指定格位后松开夹爪。系统全程跟踪同一个箱子，检查途中是否掉落、放下后是否稳定。

StarryOS 用户态负责计划审批、技能调度、图像处理、路径规划和双臂关节求解。DeepSeek 在云端生成候选计划，Ubuntu 宿主机负责物理仿真、相机渲染和部分控制补偿。

[上游基线](#上游基线) · [增量分析](#增量分析) · [内核创新点](#内核创新点) · [六组实验对照](#关键结果) · [构建与运行](#构建与运行)

在强干扰下，单核基线版和双核优化版各执行 10 次固定四步搬运，**两组全部通过**，每箱耗时中位数从 **523.87 秒降至 236.21 秒**，缩短 **54.91%**。改用中文指令连续搬运两箱，双核版在空闲时通过 **5/5 对**，满载时通过 **3/5 对**。

## 提交材料

| 材料 | 入口 | 建议查阅 |
| --- | --- | --- |
| 设计文档 | [设计文档 V6.7](docs/设计文档.md) | [需求与验收](docs/设计文档.md#ch1) · [系统架构](docs/设计文档.md#ch3) · [实验分析](docs/设计文档.md#ch6) |
| 答辩幻灯片 | [答辩讲解 PPT，27 页](docs/答辩材料/EmbodiedOS-Sim-答辩讲解-V6.7.pptx) | 第 1–5 页介绍目标与成果，第 6–16 页讲平台移植，第 17–22 页讲内核优化，第 23–27 页总结实验与开发历程 |
| 作品演示视频 | [中文旁白与字幕，11 分 19 秒](docs/答辩材料/EmbodiedOS-Sim-答辩视频-V6.7.mp4) | 01:35 开源基线 · 03:56 内核优化 · 06:25 五组实验实录 · 10:55 提交记录 |

视频通过 Git LFS 存储。可在 GitHub 文件页下载 MP4，或安装 Git LFS 后在本地仓库运行 `git lfs pull --include="docs/答辩材料/*.mp4"`。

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

### 贡献与上游基线的边界

**应用移植与优化。** Semantic 提供计划生成、审批和工作流调度，机器人包提供导航、抓取与放置技能。团队在 StarryOS 上解决了多进程启动、能力服务互相等待、状态查询和动作交接问题，使同一条指令能在客户机内完成三次技能的四次调用，并由宿主 MuJoCo 核验结果。KVM 来自宿主 Linux，团队修改了虚拟机启动器，并通过 QEMU 监控接口核验实际运行方式；双臂路点改动位于客户机用户态。这些工作属于应用移植与优化，在 Linux 上同样可以实施。

**内核增量与实验结论。** StarryOS 已提供 EDF/CBS 调度机制。团队新增了线程准入与周期计时、缓冲区配额、软件作业仲裁、双核起始核选择、过载联动和视觉帧龄检查；这些改动依赖 StarryOS 的调度器、设备文件和内核对象管理，是本项目面向内核的增量，其中软件作业队列使用软件执行后端。v236 的过期帧故障注入中，内核检查拦截 20/20 次，说明检查路径实际生效；整机耗时与成功率的比较还包含 2 vCPU、应用路径和宿主补偿的变化，不能将全部收益归因于某一项内核机制。

## 完成情况

我们先验证一次底盘动作，再迁移任务服务和机器人能力，最后检查同一台机器人放稳第一箱后能否继续接单。

| 阶段 | 状态 | 验证结果 |
| --- | --- | --- |
| 一　验证动作桥接 | ✅ 已完成 | StarryOS 参与运动决策，宿主机下发直行 50 毫米的指令，系统核对动作终态和底盘位姿。 |
| 二　迁移任务服务 | ✅ 已完成 | 网页网关、语义服务、执行代理和技能进程迁入 StarryOS。在一次测试中，用户批准第二版计划后，蓝箱在目标格稳定了 10.47 秒。 |
| 三　迁移机器人能力 | ✅ 已完成 | AbilityFramework 和 R1 Pro SDK 在 StarryOS 用户态运行。双核版在空闲和满载两种条件下各完成 10 箱固定搬运。 |
| 连续搬运两箱 | 部分达标 | 满载时计划搬运 10 箱，提交 9 箱，严格通过 7 箱。按计划箱位计算为 70%，低于 90% 的目标。 |

[各阶段验证记录](docs/设计文档.md#stage-check) · [九个模块的部署与接口](docs/设计文档.md#ch4) · [七项验收指标](docs/设计文档.md#acceptance)

<details>
<summary>查看系统架构和一条指令的执行过程</summary>

[![StarryOS 用户态承担任务调度和机器人能力计算，宿主机运行 MuJoCo，云端提供语言模型服务](docs/figures/ch3-architecture.svg)](docs/figures/ch3-architecture.svg)

1. Studio 通过网页网关向 Semantic Server 提交指令。Server 调用 DeepSeek 生成计划，用户核对箱体和目标格后审批。
2. Semantic Pilot 通过 `/ws/pilot` 领取步骤，调用 Robot Skills。技能向 AbilityFramework 提交任务，按原任务号查询进度。
3. 能力进程处理图像、规划路径并求解关节目标。R1 Pro SDK 向宿主机的 MuJoCo 发送命令，读取位姿与接触状态。
4. 验收程序将技能回执和物理轨迹对齐。箱体须举升至少 80 毫米，双爪持续接触至少 1 秒，释放后稳定至少 1 秒，箱心到目标格中心的水平误差不超过 5 毫米。

[查看一箱的完整时间线](docs/figures/ch3-workflow.svg)

</details>

## 内核创新点

我们为 StarryOS 增加了**三项内核性能优化和一项动作安全保障**。前三项分别管理控制线程的执行时间、图像与计算资源的分配，以及感知与计算线程的起始核。第四项解决抓取时的安全问题。即使规划已经完成，机器人也要在运动前确认定位所用的图像仍然有效。

| 创新点 | 解决的问题 | 内核如何处理 | 双核版 v236 的实验记录 |
| --- | --- | --- | --- |
| ① [面向机器人控制的线程调度与周期管理](docs/设计文档.md#i1) | 底盘反馈迟到时，单看总耗时很难判断是等待数据太久，还是计算超出了 CPU 预算。 | 控制线程登记周期、截止期和执行预算，未登记的线程沿用原调度策略。内核在已有 EDF/CBS 调度器上增加[准入检查](source/tgoskits/os/StarryOS/kernel/src/embodied/sched/admission.rs)，结合[墙钟时间与线程 CPU 时间](source/tgoskits/os/StarryOS/kernel/src/embodied/sched/accounting.rs)判断过载，减少把等待误判为计算超预算的情况。 | A5 满载导航完成 10 轮，**114 次反馈**都有内核计时记录，但响应时间均超过 20 毫秒的目标。 |
| ② [面向视觉感知的缓冲区与计算资源管理](docs/设计文档.md#i2) | 相机过早复用缓冲区，可能让规划器读错帧。后台规划占用执行槽时，前台抓取也得等待。 | [缓冲池](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/embodied/buffer/pool.rs)为控制通道预留空间，用对象编号和代次防止槽位复用后读错图像。[作业队列](source/tgoskits/os/StarryOS/kernel/src/embodied/accel/queue.rs)依次按关键级、截止期和提交顺序分配执行槽，规划和抓取求解仍在用户态完成。 | B2 满载搬运第 4、5 轮触发过载保护。保护期间共拒绝 **205 次后台规划请求**，两轮均完成放置。 |
| ③ [面向感知与计算的双核协同优化](docs/设计文档.md#i3) | 图像采集和路径规划可能在同一颗核上排队，另一颗核却处于空闲状态。 | 对原本允许使用两核的 Fair 线程，[调度适配层](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/embodied/sched/apply.rs)优先让采集从 0 号核、计算从 1 号核启动。迁移后恢复原有的可用核范围，后续仍由调度器选核。 | A2 满载采集 30 次，18 次已在 0 号核，其余 **12 次迁移**后均恢复原有可用核范围。 |
| ④ [基于视觉帧龄检查的动作许可机制](docs/设计文档.md#i4) | 从拍照到抓取，机器人与箱子的相对位置可能已经改变。沿用旧图像可能导致机械臂抓偏。 | 动作下发前，[内核](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/pseudofs/dev/embodied.rs#L348)校验帧代次、序号和采集区间，从最早采集时刻计算帧龄上界。超过 **1.5 秒**时拒绝许可，[用户态能力进程](platform/guest/managed_gate.py#L147)跳过本次动作并请求机器人保持原位。 | C4 空闲与 C5 满载各注入 10 次过期帧，内核合计拦截 **20/20 次**，两组的底盘位移 P99 均为 **0 毫米**。 |

**过载时如何保护控制任务？** 控制线程用 `JOB_BEGIN` 和 `JOB_END` 标出每轮反馈的起止。开启[联动保护](source/tgoskits/os/StarryOS/kernel/src/embodied/manager.rs)后，内核根据控制线程的计时结果调整作业准入和缓冲配额。过载时，内核只接收高关键和次关键作业，将缓冲配额降至正常值的 50%。每连续完成 4 次未触发过载的作业，系统就[恢复一级](source/tgoskits/os/StarryOS/kernel/src/embodied/sched/mode.rs)，先恢复到 75% 并放行推理作业，再恢复到 100% 并放行后台作业。

**应用如何调用这些机制？** 网页网关和任务服务沿用 StarryOS 的文件、进程与套接字接口。机器人能力进程通过 [`/dev/embodied`](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/pseudofs/dev/embodied.rs) 的 `ioctl` 命令登记线程（`REGISTER`）、导入和访问图像（`BUF_IMPORT`、`BUF_ATTACH`）、提交计算作业（`ACC_WORKER_SUBMIT`）和检查帧龄（`VISION_FRAME_CHECK`）。内核在传感器线程登记和计算作业提交时选择起始核。

[内核架构图](docs/figures/ch3-kernel.svg) · [抓取过程与动作许可图](docs/figures/ch3-coordination.svg) · [设计文档表 3-7 与运行证据](docs/设计文档.md#contributions) · [九个模块的接口配置](docs/设计文档.md#d) · [libembodied](source/tgoskits/apps/starry/embodied-runtime/libembodied/) · [25 条设备命令定义](source/tgoskits/apps/starry/embodied-runtime/libembodied/include/embodied_uapi.h)

<a id="六组实验对照"></a>

## 关键结果

**固定四步搬运**跳过语言规划，依次执行空载导航、抓取、携箱导航和放置。**连续双箱搬运**从两条中文指令开始，两箱都通过才算一对成功。下面六组均在 S4 强干扰下测试，后台同时施加 CPU 竞争、缓冲压力、规划作业和网页请求。

| 配置 | 固定四步通过 | 每箱耗时（秒） | 落点误差（毫米） | 自然语言通过 / 提交 | 双箱整对通过 | 并发请求按期 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 原生 Linux | 6/10 | 143.53 | 1.428 | 8/10 | 3/5 | 90/90 |
| StarryOS 单核 Fair | 10/10 | 523.87 | 2.422 | 8/10 | 4/5 | 77/90 |
| 单核调度组 | 9/10 | 529.78 | 2.381 | 7/10 | 3/5 | 84/90 |
| 单核资源组 | 7/10 | 558.48 | 1.490 | 8/9 | 4/5 | 55/90 |
| 单核联合组 | 6/10 | 423.67 | 1.904 | 5/8 | 2/5 | 54/90 |
| **双核联合组 v236** | **10/10** | **236.21** | **1.326** | **7/9** | **3/5** | **89/90** |

耗时和落点误差取固定四步实验中**严格通过箱的中位数**。Linux 的 143.53 秒只覆盖通过的 6 箱。并发请求另行计时。视频演示其中五组，单核联合组保留在[六组对照表](docs/设计文档.md#ch6)中。

**搬运时间省在哪里？** 在两组各 10 箱的固定搬运实验中，v236 相对 Fair 的耗时中位数缩短 **54.91%**，落点误差中位数降低 **45.26%**。按[逐箱记录](docs/过程性资料/实验数据/B2_满载固定搬运_20箱逐轮记录.csv)计算，抓取和放置两步合计占每箱平均耗时差的 **76.5%**。两组的处理器核数、内核策略、应用配置和宿主补偿均有变化，以上结果反映整套部署的综合效果。

**为什么满载时只通过三对？** 第 3 对的第一箱已经放稳，但重新观测后未能核实原作业的终态，第二箱没有提交。第 4 对第一箱的初始计划缺少可核对的目标格，第二箱虽通过，整对仍未通过。[逐箱记录](docs/过程性资料/实验数据/B5_满载自然语言_38箱逐次记录.csv) · [失败分析](docs/设计文档.md#exp-B5)

<details>
<summary>查看双核 v236 的七项验收结果</summary>

| 验收项目 | 主要结果 |
| --- | --- |
| 自然语言搬运 | 满载时计划箱位通过率为 70%，低于 90% 的目标。平均连续完成 7.2 步，低于 7.5 步的目标。 |
| 固定四步搬运 | 空闲与满载各通过 10/10 箱，满载最大落点误差为 1.614 毫米。 |
| 基础能力与独立导航 | 满载能力调用 196/210 次严格通过，独立导航 10/10 次到达。首动与全程耗时的退化比仍超过目标。 |
| 视觉时效 | 空闲和满载合计，内核拦截 20/20 次过期输入，底盘位移 P99 为 0 毫米。用户态检查组也拦截了 20/20 次。 |
| 并发响应 | 满载时 89/90 个请求按期完成，29/30 轮全部按期。末轮状态读取耗时 815.90 毫秒，超过 500 毫秒时限。 |
| 运动控制 | 底盘 10/10 轮到达，腕关节 30/30 轮回位。计入负载条件后，腕部满载严格通过 1/30 轮。 |
| 停止与恢复 | 空载急停通过 8/10 次，携物急停 7/10 次，断线重连 9/10 次，含糊指令澄清 10/10 次。 |

[验收标准](docs/设计文档.md#ch1) · [38 个工况](docs/过程性资料/实验数据/正式实验-38工况六组对照.csv) · [443 项指标](docs/过程性资料/实验数据/正式实验-443项指标六组明细.csv) · [56 条未通过记录](docs/过程性资料/实验数据/56项未通过判定.csv)

</details>

## 后续工作

- **连续搬运**　在审批时核对目标格，重新观测后把恢复动作关联到原作业，减少第二箱无法提交的情况。
- **实时控制**　分开测量线程等待、命令读取和反馈写回的耗时，排查底盘反馈超时与携箱急停滑移。
- **性能归因**　固定核数、应用版本和宿主补偿，逐项切换内核策略，测量每项改动的影响。
- **实机验证**　从状态读取和无载动作开始，依次验证双臂接触、短距离持箱、释放与连续搬运。[现有结果仅适用于仿真](docs/设计文档.md#ch7)。

## 其它文档

| 内容 | 入口 |
| --- | --- |
| 设计与实现 | [模块设计](docs/设计文档.md#ch4) · [接口分类索引](docs/设计文档.md#d5) · [技能交接与复测](docs/设计文档.md#skill-handoff) |
| 实验与复核 | [实验记录](docs/过程性资料/实验记录/README.md) · [实验数据](docs/过程性资料/实验数据/README.md) · [双核 v236 正式归档](experiments/starry-v236/README.md) |
| 过程性资料 | [开发历程](docs/过程性资料/README.md) · [问题与解决记录](docs/过程性资料/开发记录/问题与解决记录.md) · [线上仓库提交记录](docs/过程性资料/线上仓库提交记录.md) · [主线历史](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commits/main/) |
| 运行与排查 | [镜像装配与启动](docs/设计文档.md#a) · [实验复现](docs/设计文档.md#b) · [按回执定位异常](docs/设计文档.md#d4) |

## 构建与运行

### 离线核验

在仓库根目录用 Python 3.8 或更高版本执行以下命令。两条命令只读取归档，无需启动仿真、配置模型密钥或下载视频。脚本按文件原始字节核验，Windows 克隆时可用 `git clone -c core.autocrlf=false https://github.com/ABYTH-hmb/EmbodiedOS-Sim.git` 保留换行符。

~~~bash
python3 -B experiments/starry-v236/verify_final.py
python3 -B scripts/bench/verify_published_d2.py
~~~

第一条输出 `Final v236 verified`，第二条输出 `D2 archive verified`。双核版的 [267 份执行回执](docs/过程性资料/实验数据/执行记录与日志索引.csv)对应 [705 条判定](docs/过程性资料/实验数据/正式实验-705项判定索引.csv)，其中 649 条通过、56 条未通过。判定包含独立调用、并发轮次和双箱任务，各类通过率需分别计算。

### 用已有镜像启动 Studio

在支持 KVM 的 Linux 宿主机上准备 QEMU、MuJoCo 场景服务、已装配的 StarryOS 镜像和模型凭据。仓库提供[配置样例](platform/guest/config.env.example)与[装配步骤](docs/设计文档.md#a)，不含可启动磁盘和运行密钥。

~~~bash
export EMBODIED_QEMU_ACCEL=kvm
bash scripts/democtl.sh start-test
bash scripts/democtl.sh status
~~~

1. `start-test` 从已准备的镜像启动一次性快照。等待 `status` 显示 `HTTP ready`，在宿主机打开输出的地址，默认是 [http://127.0.0.1:3000/](http://127.0.0.1:3000/)。
2. 确认场景可见、Pilot 在线、机器人空闲，A 托盘有蓝箱且 B 托盘目标格为空。输入页首指令，核对箱体和目标格后批准计划。
3. 查看四步执行记录，检查双爪是否释放、蓝箱是否放稳。用 `bash scripts/democtl.sh logs` 查看串口日志，结束后执行 `bash scripts/democtl.sh stop`。

<details>
<summary>构建双核 v236 实验内核</summary>

`democtl.sh prepare` 默认从 `source/tgoskits` 构建单核客户机。复现 v236 时需要导出含 8 个差异文件的完整源码树，并把编译出的内核部署到匹配的镜像。仅修改虚拟处理器数量无法还原实验配置。

在 Linux 仓库根目录执行以下命令。需预先安装 Git、[指定 Rust 工具链](source/tgoskits/rust-toolchain.toml)、x86_64-linux-musl 工具并缓存离线依赖。导出目录须在仓库外且尚不存在。

~~~bash
python3 -B experiments/starry-v236/verify.py --export-kernel "$HOME/starry-v236-kernel" &&
(
  cd "$HOME/starry-v236-kernel" || exit 1
  export PATH="$HOME/.cargo/bin:$HOME/local/bin:$PATH"
  export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=3 MALLOC_ARENA_MAX=2
  export FEATURES=starry-kernel/embodied
  cargo xtask starry build --preset qemu-x86_64 --smp 2
)
~~~

按[正式实验说明](experiments/starry-v236/README.md)核对内核摘要、KVM、2 vCPU、4 GiB 内存、3 秒单次求解上限、宿主控制补偿和场景参数。

</details>

## 开源协议

TGOSKits 沿用[上游 Apache-2.0 许可证](source/tgoskits/LICENSE)。Semantic 的授权范围见[许可证](platform/semantic/LICENSE)及[适用范围说明](platform/semantic/LICENSE_SCOPE.md)。其他组件、模型和场景资源遵循各自许可。仓库根目录未另行声明统一许可证。

## AI 使用

团队使用 Codex 辅助阅读代码、排查问题、整理实验记录和制作答辩材料，并依据提交历史、执行日志和物理轨迹核对结果。应用运行时，DeepSeek Flash 生成候选计划，用户或实验程序审批后由 Pilot 调度执行。详见 [AI 使用说明](docs/过程性资料/开发记录/AI使用说明.md)。
