# EmbodiedOS-Sim · 基于 StarryOS 的自然语言机器人搬运系统

> 在 Studio 里输入“把 A 托盘上的蓝色大周转箱搬到 B 托盘第一行第一列空槽”，审批计划后，由 StarryOS 调度双臂机器人在 MuJoCo 中完成搬运。

2026 年全国大学生计算机系统能力大赛 · 操作系统设计赛 · 华东区域赛 · OS 应用开发赛道

| 项目 | 内容 |
| --- | --- |
| 应用场景 | R1 Pro 双臂机器人在 A、B 托盘间搬运周转箱 |
| 目标平台 | x86_64 StarryOS · QEMU/KVM · 2 个虚拟 CPU · 4 GiB 内存 |
| 正式实验版本 | [双核 v236](experiments/starry-v236/README.md) · 2026 年 12 月 21 日归档 |
| 开发记录 | [hmb、lcr、xmj 的分支协作与提交记录](docs/过程性资料/线上仓库提交记录.md) |

我们将 InsightOS Semantic 的网页网关、语义服务、Pilot、技能和能力进程移入 StarryOS 用户态，并通过 `/dev/embodied` 接入内核的线程调度、图像缓冲和作业仲裁。DeepSeek Flash 在云端生成候选计划，Linux 宿主运行 MuJoCo，提供相机图像、关节反馈和箱体位姿。[运行架构图](docs/过程性资料/实验记录/04_六组对照/v236正式实验运行边界.md)展示了各端的分工。

在满载固定四步搬运中，单核 StarryOS 对照组和双核 v236 均完成 **10/10 箱**，整箱中位用时从 **523.87 秒降至 236.21 秒**。自然语言连续搬运两箱时，整对通过数从 **4/5 降至 3/5**。两项试验分别考察动作执行效率和连续接单的可靠性。

## 提交材料

| 材料 | 入口 |
| --- | --- |
| 设计文档 | [应用设计与实现 V6.2](docs/设计文档.md) · [系统架构](docs/设计文档.md#ch3) · [同类项目对比](docs/设计文档.md#ch8) |
| 项目源代码 | [StarryOS 基线](source/tgoskits/) · [双核内核改动](experiments/starry-v236/kernel236/src/) · [平台移植](platform/guest/) · [实验脚本](scripts/bench/) |
| 正式实验 | [实验记录](docs/过程性资料/实验记录/README.md) · [实验数据](docs/过程性资料/实验数据/README.md) · [六组对照报告](docs/过程性资料/实验记录/04_六组对照/StarryOS双核v236_正式实验与六组对比报告.md) |
| 过程性资料 | [开发历程](docs/过程性资料/README.md) · [问题与解决记录](docs/过程性资料/开发记录/问题与解决记录.md) · [完整提交历史](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commits/main/) |

设计文档 V6.2 引用的是 [12 月 16 日的五组实验](experiments/d2-history/README.md)。12 月 21 日的六组对照在原五组基础上增加了双核 v236，保留最初的单核联合版作为参照。下文采用这批正式实验的结果。

## 基础版本

| 组件 | 上游与版本 | 在项目中的作用 |
| --- | --- | --- |
| 操作系统 | [rcore-os/tgoskits](https://github.com/rcore-os/tgoskits/tree/3686ff71f00072fdf13edc3785c06a790899d47b) · `dev` 分支 `3686ff71f` | 提供 StarryOS、ArceOS 组件及 EDF/CBS 调度机制 |
| 自然语言应用 | [InsightOS Semantic Framework](https://github.com/insightos-community/Semantic-Framework/tree/7e484225d37ca33651cb48f9789e81b13d32c1f4) · `0.1.4` · `7e484225d` | 提供 Studio、Server、Pilot 和工作流执行框架 |
| 机器人能力 | [AbilityFramework](https://github.com/insightos-community/AbilityFramework/tree/d2dfd22410437f7fdbf72f247847e8fcab420ed9) · [R1 Pro 机器人包](https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json) `r1pro-mujoco-0.5.0-dev` | 提供机器人 SDK、七类能力与导航、抓取、放置技能 |
| 物理仿真 | [MuJoCo](https://github.com/google-deepmind/mujoco) `3.4.0` · 仿真插件 `0.4.0-dev` | 模拟关节运动、夹爪接触、相机观测和箱体落点 |

[内核上游记录](source/UPSTREAM_COMMIT.txt)和[平台版本清单](platform/guest/bundle.lock)给出基础版本。[v236 版本清单](experiments/starry-v236/version.json)列出实跑内核相对仓库基线替换的 8 个源码文件。

## 完成情况

| 阶段 | 状态 | 验收依据 |
| --- | --- | --- |
| 移植具身应用平台 | 已完成 | [九个模块](docs/设计文档.md#ch4)协同工作，StarryOS 在客户机内运行任务服务并通过 SDK 连接仿真端 |
| 打通自然语言搬运 | 已完成 | 从提交原句到审批、空载导航、抓取、携物导航和放置，双核版[空闲单箱](docs/过程性资料/实验记录/01_结论与复核/01_实验结果与有效性分析.md#language) 5/5 通过，整箱中位用时 202.73 秒 |
| 接入内核资源管理 | 已完成 | 工作线程向内核登记预算，图像处理和规划作业经过受管接口，动作下发前校验帧龄 |
| 完成对照实验 | 已归档 | [38 个工况](docs/过程性资料/实验数据/正式实验-38工况六组对照.csv)覆盖能力调用、搬运、视觉、并发、运动控制和故障恢复，保留全部[未通过判定](docs/过程性资料/实验数据/56项未通过判定.csv) |

搬运验收同时检查工作流终态和物理轨迹。抓取要确认双侧接触和举升，转运要确认持续持有同一箱体，放置要确认目标格、托盘承载、夹爪释放和落点稳定。连续任务中，两箱都通过才算整对成功。

## 关键结果

S4 满载时，前台搬运与处理器竞争、图像缓冲压力、后台规划和网页访问同时进行。下表节选自[六组工况表](docs/过程性资料/实验记录/04_六组对照/正式实验-38工况六组对照.md)和[443 项指标明细](docs/过程性资料/实验数据/正式实验-443项指标六组明细.csv)。Fair 是采用原始调度策略的单核 StarryOS 对照组。

| 工况与指标 | Linux | StarryOS Fair | StarryOS v236 |
| --- | ---: | ---: | ---: |
| A7 · 空闲自然语言单箱，通过箱数 | 3/5 | 5/5 | 5/5 |
| B2 · 满载固定四步，通过箱数 | 6/10 | 10/10 | 10/10 |
| B2 · 通过箱的整箱用时中位数 | 143.53 秒 | 523.87 秒 | 236.21 秒 |
| B2 · 通过箱的落点误差中位数 | 1.428 毫米 | 2.422 毫米 | 1.326 毫米 |
| B5 · 满载自然语言连续双箱，通过对数 | 3/5 | 4/5 | 3/5 |
| D2 · 满载规划、定位和状态查询均按期完成的轮数 | 30/30 | 23/30 | 29/30 |

**固定四步搬运。** 预先指定动作顺序，跳过自然语言规划。与 Fair 相比，v236 整箱用时中位数缩短 54.91%，落点误差中位数降低 45.26%。Linux 的两项中位数只覆盖 6 个通过箱。三组的核数、执行链和宿主控制配置存在差异，表中数据反映整套部署的表现。[查看 20 箱逐轮记录](docs/过程性资料/实验数据/B2_满载固定搬运_20箱逐轮记录.csv) · [查看时间与落点分布图](experiments/starry-v236/final_exp/01_结论与复核/图1_满载固定搬运逐箱分布.png)

**自然语言连续双箱。** v236 第 3 对中，机器人重新取帧后完成了第一箱的物理搬运，原作业却未通过终态核验，第二箱没有提交。第 4 对中，第一份计划的记录不足以确认目标槽。两次失败都保留在[逐次记录](docs/过程性资料/实验数据/B5_满载自然语言_38箱逐次记录.csv)和[失败分析](docs/过程性资料/实验记录/01_结论与复核/01_实验结果与有效性分析.md#language)中。

**统计口径。** 267 份回执对应 705 条判定，649 条通过、56 条未通过，计划内缺测 0 条。判定单位有单次调用、并发轮次和搬运任务对，搬运成功率应按对应工况计算。

## 增量贡献

[设计文档第 2 章](docs/设计文档.md#ch2)按改动的用途归纳了四类工作。Semantic 提供计划生成、审批和工作流调度，R1 Pro 机器人包提供导航、抓取和放置技能。团队把这些服务接入 StarryOS，解决启动与动作交接问题，并把资源管理和视觉时效检查接入内核。

### 实验环境优化

对应表 2-2。为了让不同版本的结果可以比较，先核对实际运行的组件、场景和虚拟机配置。

| 优化项目 | 实现方法 | 核验依据与提交 |
| --- | --- | --- |
| 发行包与运行环境 | [镜像装配程序](platform/guest/prepare.py)按固定版本安装 Semantic、CPython 3.13 和机器人包，[启动脚本](platform/guest/init.sh)统一服务地址与数据目录。 | [版本与摘要](platform/guest/bundle.lock) · [`1f997d553`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/1f997d553f06c86caac107c6c084bc9fb1ab031a) |
| 场景复用与恢复 | 重启时比对服务端记录和 MuJoCo 活动场景，确认实例可用后再复用。场景中断时先恢复，再启动。 | [场景绑定与 Pilot 心跳](scripts/verify_platform.py) · [`046f23fa6`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/046f23fa6b8257a2c9dd17b890412c7d3a5e1380) |
| 虚拟化方式 | 在[启动器](scripts/democtl.sh)中显式选择 TCG 或 KVM，通过 QEMU 监控接口核对实际加速状态、虚拟核数和内存。 | [单箱诊断](docs/设计文档.md#ch6) · [`2aad363da`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/2aad363da4a34acbb0d9e198479749daf72effc2) |
| 对照条件 | Fair 与 Opt1 共用宿主物理服务，均使用 1 个虚拟 CPU 和 4 GiB 内存。另存双核 v236 的启动条件，区分核数和求解预算。 | [双核 10 箱启动记录](docs/过程性资料/实验数据/B2_双核10箱启动条件.csv) · [`56db45b5b`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/56db45b5b6e8a02732efa5ab65277e6d4616d867) |

### 测试优化

对应表 2-3。每轮同时核对平台回执和物理轨迹。例如，Opt1 满载固定搬运第 10 轮的箱心误差只有 1.347 毫米，但双爪仍持箱，因此该轮判为失败。

| 测试项目 | 方法改进 | 记录与提交 |
| --- | --- | --- |
| 分层对照 | 分别从自然语言、固定四步和独立能力请求进入同一场景，区分规划、技能交接和动作执行阶段的失败。 | [六类实验](scripts/bench/) · [`dcfaa87f4`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/dcfaa87f487632692ea12355f2817ca35cc7dd67) |
| 物理验收 | [逐箱判定](build/bench/D2-hwaccel-verification/pairs.py)核对四步终态、双侧接触、举升、夹爪释放、落点与稳定时间，保留失败试次。 | [接触与稳定性检查](build/bench/D2-hwaccel-verification/settling.py) · [`2aad363da`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/2aad363da4a34acbb0d9e198479749daf72effc2) |
| 并发请求计时 | 同时提交规划、定位与状态读取，分开记录排队等待和回调执行时间。三项均按期才计为一轮通过。 | [并发脚本](scripts/bench/exp_d_mixed_concurrency.py) · [分项结果](docs/过程性资料/实验记录/01_结论与复核/01_实验结果与有效性分析.md#other) |
| 视觉停顿与动作核验 | 采集后注入 2.2 秒延迟，对比关闭检查、用户态检查和内核检查。补充试验再核对同一帧的标识、拒绝回执与底盘位移。 | [停顿注入](scripts/bench/exp_c_vision_aoi.py) · [同帧复核](experiments/d2-history/实验记录/专项测试/StarryOS_Exp-C_过期帧双门控正式结果_20261216.md) |
| 干扰与复测 | 用[后台活动记录](build/bench/D2-hwaccel-verification/with_load.py)确认负载覆盖前台动作。同期证据不足时保留首批记录，另做复测。 | [独立复测](docs/设计文档.md#ch6) · [`32fa79936`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/32fa79936a6e2794a36330c91d115fde5cbcd83b) |
| 归档与复算 | [首批复算程序](experiments/d2-history/实验数据/D2/verify_d2.py)从 741 份 JSON 重建明细。v236 按执行批号关联调度记录、回执和日志。 | [正式归档核验](experiments/starry-v236/verify_final.py) · [执行索引](docs/过程性资料/实验数据/执行记录与日志索引.csv) |

### 桥接优化

对应表 2-4。StarryOS 客户机内的能力进程求解动作，Linux 宿主上的 MuJoCo 返回观测。动作已受理后，即使一次状态查询超时，机器人也可能仍在执行。

| 优化项目 | 实现方法 | 验证与提交 |
| --- | --- | --- |
| 远程仿真接入 | [注册宿主 MuJoCo 服务](platform/guest/init.sh)，由客户机内的 SDK 按场景实例发送命令、读取传感器和关节状态。 | [运行架构与分工](docs/过程性资料/实验记录/04_六组对照/v236正式实验运行边界.md) |
| 能力进程启动 | [启动补丁](platform/guest/patches/ability/ability-framework-startup.patch)让当前线程直接处理启动所需的嵌套查询与任务提交，避免消息总线和生命周期锁相互等待。 | 同一回归用例连续通过 5 次 · [`6030626c9`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/6030626c992ab0c9f70581229f65117e6700ecf1) |
| 受管实例就绪 | [按机器人包的就绪时限等待](platform/guest/patches/server/managed-startup-budget.patch)，再核对七类能力与三种技能。 | 单核隔离试验约 136 秒就绪 · [`5a306d977`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/5a306d977dba076bee17e56b3ffc0b1612bd3a16) |
| 动作状态查询 | [Pilot 保留原任务号](platform/guest/patches/pilot/task-status-retry.patch)，对可恢复的查询错误最多重试两次，避免重新启动动作。 | 回归用例一次启动、两次查询 · [`36ed9d1aa`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/36ed9d1aa0ca7eefc3bec36cc261ec60b8d52a0c) |
| 连续技能交接 | [可选交接补丁](platform/guest/patches/server/robot-skill-handoff.patch)保留任务占用，等 Pilot 在线、机器人空闲、旧执行号清空且能力框架就绪后再交接。 | [原版和补丁版复测](docs/设计文档.md#ch9)均完成八步 · [`2aad363da`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/2aad363da4a34acbb0d9e198479749daf72effc2) |
| 规划器初始化 | [只解析碰撞几何](platform/guest/patches/ability/collision-only-kinematics.patch)，三维显示交给浏览器。 | 1.5 GiB 单核试验约从 19 秒缩至 9 秒 · [`985d550e6`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/985d550e6bf15441893631b0c172ef99e086e3b0) |
| 双臂关节目标求解 | [复用上一条路点的解](platform/guest/patches/ability/bilateral-waypoint-step.patch)，小幅修正时尝试完整步长，限位后合计残差降至原值一半以下才接受。 | 两次 KVM 单箱诊断的累计求解时间分别为 19.20 秒和 11.24 秒 · [`2aad363da`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/2aad363da4a34acbb0d9e198479749daf72effc2) |

### 内核优化

对应表 2-5。能力进程通过 [libembodied](source/tgoskits/apps/starry/embodied-runtime/libembodied/include/libembodied.h) 和 [`/dev/embodied`](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/pseudofs/dev/embodied.rs) 请求内核服务。KVM 由 Linux 宿主提供，双臂求解在 StarryOS 用户态执行。

| 优化项目 | 实现方法 | 提交与适用范围 |
| --- | --- | --- |
| 线程登记与准入 | [准入检查](source/tgoskits/os/StarryOS/kernel/src/embodied/sched/admission.rs)将各线程保证预算与周期之比的总和限制在 70% 以内，通过后向已有的 [EDF/CBS 调度器](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/embodied/sched/apply.rs)提交参数。 | 仅管理已登记线程 · [`3ea705d4b`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/3ea705d4bcad36ecc7b93d2cbdb85dab7697539b) |
| 作业计时与过载判断 | [分别记录墙钟和线程 CPU 时间](source/tgoskits/os/StarryOS/kernel/src/embodied/sched/accounting.rs)。采样有效时，墙钟超出高预算且 CPU 用时达到该预算的 80% 才判为过载。 | 采样失败时回退到墙钟并记次 · [`8eed94d1b`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/8eed94d1baf096919111e0af311b621471538e0e) |
| 过载与恢复 | [模式管理](source/tgoskits/os/StarryOS/kernel/src/embodied/manager.rs)在过载时限制低关键级作业，将缓冲配额降至 50%，恢复阶段升至 75%，连续观察通过后恢复全额。 | [恢复窗口](source/tgoskits/os/StarryOS/kernel/src/embodied/sched/mode.rs) · [`5520dbb0c`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/5520dbb0c9c65434b2aefc2f5a2bda17957badd0) |
| 缓冲区隔离与回收 | [缓冲池](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/embodied/buffer/pool.rs)为控制通道预留对象，按控制、传感、推理和后台分类记账。每次分配生成新代次，防止旧句柄访问复用的槽位。 | [配额策略](source/tgoskits/os/StarryOS/kernel/src/embodied/buffer/policy.rs) · [`a2b630d5b`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/a2b630d5b9b1ed355ac575076e82657c3f6e4108) |
| AI 软件作业仲裁 | [单槽队列](source/tgoskits/os/StarryOS/kernel/src/embodied/accel/queue.rs)按关键级、截止期和提交序号选择作业。[作业状态机](source/tgoskits/os/StarryOS/kernel/src/embodied/accel/job.rs)防止迟到回执覆盖终态。 | [本地规划回调](platform/guest/managed_accel.py)使用软件后端 · [`4bdbe3f79`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/4bdbe3f79dc300f9bcbb6ad2401b65cc9a12f48d) |
| 视觉帧龄检查 | [内核](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/pseudofs/dev/embodied.rs)用单调时钟检查时间戳和 1.5 秒帧龄上限。[调用方](platform/guest/managed_gate.py)核对帧标识，收到拒绝后跳过动作下发。 | [采集时间记录](platform/guest/managed_vision.py) · [`934bbb398`](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/934bbb398ff5812aa36ff0cb440a590b82387a76) |

**双核 v236 补充验证。** [调度适配层](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/embodied/sched/apply.rs)为符合条件的传感和计算线程选择起始 CPU，随后恢复原亲和性。传感线程发生[写缺页](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/task/user.rs)时，内核可为满足条件的内存区域[预映射相邻页](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/mm/aspace/mod.rs)。满载固定搬运第 4、5 轮的 [205 次后台规划拒绝](docs/过程性资料/实验记录/01_结论与复核/01_实验结果与有效性分析.md#mechanisms)全部发生在保护窗口内。满载过期帧试验中，[内核组拦截了 10/10 次](docs/过程性资料/实验记录/01_结论与复核/01_实验结果与有效性分析.md#other)，底盘最大位移为 0 毫米。整箱用时还受核数、用户态执行和宿主控制影响，单项机制的贡献需结合消融实验判断。

## 后续工作

- **连续双箱交接**　对齐重新取帧、原作业终态和下一箱接单的时刻，核对失败恢复时有无重复下发。
- **内核优化对照**　固定核数、用户态、控制器与求解预算，分别开关线程调度、图像预映射和作业仲裁，测量各项改动对尾延迟和按期完成率的影响。
- **真实机器人验证**　保留现有审批和技能接口，用相机、夹爪与关节反馈验证持箱和释放。当前结果限于 MuJoCo 仿真。

## 其它文档

| 查阅内容 | 文档 |
| --- | --- |
| 架构和接口 | [系统架构设计](docs/设计文档.md#ch3) · [v236 运行环境与分工](docs/过程性资料/实验记录/04_六组对照/v236正式实验运行边界.md) |
| 实验条件与判据 | [实验条件与复核方法](docs/过程性资料/实验记录/01_结论与复核/02_实验条件与复核方法.md) · [四组消融设计](docs/过程性资料/实验记录/02_实验设计与消融/10_D2原生移植架构_具身智能仿真消融实验与指标设计_四组实测.md) |
| 指标与失败复核 | [443 项指标分章对照](docs/过程性资料/实验记录/04_六组对照/正式实验-443项指标分章对照.md) · [705 条判定索引](docs/过程性资料/实验数据/正式实验-705项判定索引.csv) |
| 移植过程 | [关键技术难点](docs/设计文档.md#ch7) · [基础版本与增量贡献](docs/设计文档.md#ch2) |

## 构建与运行

### 离线核验正式实验

在完整仓库根目录使用 Python 3.8 或更高版本运行。核验只依赖标准库，无需镜像、机器人或云端密钥。

~~~bash
python3 -B experiments/starry-v236/verify_final.py
~~~

核验覆盖源码摘要、报告、数据表和逐轮回执。成功时末尾会输出 `Final v236 verified`，其中应包含 267 个执行批次和 705 条判定。

### 构建双核 v236 内核

Linux 构建环境需要 Git、[指定的 Rust 工具链](source/tgoskits/rust-toolchain.toml)、x86_64-linux-musl 工具和已缓存的离线依赖。以下命令从仓库根目录导出独立源码树，目标目录须位于仓库外且尚不存在。

~~~bash
python3 -B experiments/starry-v236/verify.py --export-kernel "$HOME/starry-v236-kernel"
(
  cd "$HOME/starry-v236-kernel" || exit 1
  export PATH="$HOME/.cargo/bin:$HOME/local/bin:$PATH"
  export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=3 MALLOC_ARENA_MAX=2
  export FEATURES=starry-kernel/embodied
  cargo xtask starry build --preset qemu-x86_64 --smp 2
)
~~~

### 启动已装配的 Studio 测试环境

完整运行还需 Linux 宿主上的 QEMU/KVM、可用的 MuJoCo 场景服务、客户机镜像和模型凭据。仓库提供[配置示例](platform/guest/config.env.example)和[镜像装配脚本](scripts/democtl.sh)，不包含可启动磁盘和密钥。`democtl.sh prepare` 默认从 `source/tgoskits` 构建。上一步导出的双核内核需要单独部署，请按[正式内核与构建参数](experiments/starry-v236/README.md)核对实际启动的版本。

已有配套镜像时，在仓库根目录启动一次性测试实例。

~~~bash
export EMBODIED_QEMU_ACCEL=kvm
bash scripts/democtl.sh start-test
bash scripts/democtl.sh status
~~~

等 `status` 显示 `HTTP ready` 后，在宿主机浏览器打开输出的地址，默认是 `http://127.0.0.1:3000/`。进入 Studio，确认场景中的 A 托盘有蓝箱、B 托盘目标格为空，再输入页首指令。核对计划中的箱体和目标格后审批，观察释放后的落点和工作流终态。用 `bash scripts/democtl.sh logs` 查看串口日志，测试结束后执行 `bash scripts/democtl.sh stop`。

## 开源协议

仓库保留 [TGOSKits 的 Apache-2.0 许可证](source/tgoskits/LICENSE)以及 [Semantic 的许可证](platform/semantic/LICENSE)和[适用范围说明](platform/semantic/LICENSE_SCOPE.md)。第三方依赖、模型及场景资源按各自的许可使用。仓库根目录未另行声明覆盖全部代码和文档的统一许可证。

## AI 使用

团队使用 Codex 辅助阅读代码、排查运行问题和整理实验记录，并用提交历史、执行日志与物理轨迹复核结果。运行阶段由 DeepSeek Flash 生成可审批的候选计划，Pilot 和技能进程负责执行。详见 [AI 使用说明](docs/过程性资料/开发记录/AI使用说明.md)。
