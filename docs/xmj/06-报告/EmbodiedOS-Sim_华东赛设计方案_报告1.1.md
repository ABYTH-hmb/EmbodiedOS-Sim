# EmbodiedOS-Sim 设计方案

> 在 StarryOS 上承载具身应用的仿真闭环与周期控制

全国大学生计算机系统能力大赛 · 操作系统设计赛 · 华东区域赛  
设计方案报告 1.1 · 2026 年 12 月 7 日

| 项目 | 内容 |
| --- | --- |
| 作品名称 | EmbodiedOS-Sim |
| 目标平台 | x86_64 与 RISC-V StarryOS Guest、Linux 宿主、MuJoCo R1 Pro |
| 参赛信息 | 正式赛题编号、队名、学校与指导教师待按报名信息填写 |
| 核查快照 | `main@ed8853712`、`hmb@100c5c235`、`lcr@dcfaa87f` |

## 摘要

EmbodiedOS-Sim 将 Studio Gateway、Semantic Server、Pilot 和 Ability Worker 装配到 x86_64 StarryOS Guest，由 Linux 宿主上的 MuJoCo 模拟 R1 Pro 双臂机器人的感知、底盘和执行器。主线 `main@ed8853712` 恢复独立 RISC-V Bridge，新增可选的原生动作视觉验龄，并补齐线程级系统调用与等待位置诊断。仓库在 12 月 6 日记录了一次单核 WHPX 原生四步搬运，箱体抬升约 0.309 m，放置平面误差约 1.5 mm。 [最新版主线][main] · [仓库原生搬运验收][nativeaccept]

E 盘复验中，最新主线的 x86_64 KVM 原生搬运在导航能力就绪阶段受阻，四步技能均未开始。独立 RISC-V 桥接实测完成底盘往返、阻挡保持及机械臂与夹爪动作。过期注入收到内核拒绝，底盘保持。新版 Guest 的线程诊断回归通过 1/1 项。 [原生启动记录][latest-native] · [Bridge 物理回执][bridge-latest-data] · [视觉专项回执][bridge-focused-data] · [线程诊断结果][proc-guest-log]

12 月 6 日的 D2 配对实测使用 `main@5a306d97`、Semantic 0.1.4、`layout_smoke`、seed 7，对照 WSL Linux 原版与 2 vCPU KVM StarryOS。两边均完成 4/4 次单步导航，StarryOS 首次移动中位数在空闲和干扰下分别晚 3.12 秒和 4.73 秒。使用自动抓取策略时，空闲 Linux 完成四步，StarryOS 停在抓取决策，S4 干扰下两边携物导航均超过 240 秒。两边的用户态视觉门均拦截 2/2 次过期动作。 [D2 配对汇总][d2summary]

独立的 RISC-V 双核试验采用 20 ms 周期和 10 ms 截止期。原生 FIFO 下，缓存已确认过期的判定后，内核检查由 480 次减至 224 次，控制任务释放到完成的 P95 从 9.05 ms 降至 8.90 ms，两组均无超期。缓存组拒绝了 140/140 个过期候选，Fair 下缓存组的 P95 和超期数均上升。该试验评价历史双核内核路径，D2 记录上一版平台的应用链路。 [双核归档][timing]

## 目录

1. [引言](#sec-1)
2. [基础版本与增量贡献](#sec-2)
3. [系统总览](#sec-3)
4. [视觉感知流水线](#sec-4)
5. [仿真机器人本体与控制](#sec-5)
6. [支撑机器人运行的系统能力](#sec-6)
7. [性能优化](#sec-7)
8. [场景显示与运行状态观察](#sec-8)
9. [AI 辅助开发与验证](#sec-9)
10. [队员分工](#sec-10)
11. [开发过程与时间线](#sec-11)
12. [可复现性与后续工作](#sec-12)

<a id="sec-1"></a>

## 一、引言

机器人接到一条搬运指令后，要定位物体、规划路径并驱动底盘和机械臂，最后核实物体是否放到目标位置。用户能在网页上提交任务，只验证了入口可用。判断操作系统能承载哪些阶段，还需要跟踪每个服务的运行位置、每个技能的执行终态，以及仿真中实际发生的物理动作。

本项目沿这条执行链开展两项工作。第一项是将原平台应用装配到 StarryOS Guest，保持宿主 MuJoCo 的物理引擎和场景接口，逐个验证应用模块，再复现完整搬运。第二项是针对控制与视觉并发建立独立的双核实验，观察输入停更时控制是否按期完成、过期结果是否被阻止。第 3 至 6 章沿数据和动作的传递顺序解释实现，第 7 章给出测量方法及对照。 [实施代码][main] · [模块验收][acceptance]

### 1.1 与同类系统的对照

Posad 抓网球项目把视觉处理和运动控制部署在 RK3588 实机，工作涉及相机、NPU、Linux 用户态兼容和板上显示。本项目沿用其从基础版本、感知、控制、内核支持到性能证据的写法。这里的实验边界是 QEMU StarryOS Guest、Linux 宿主和 MuJoCo，主要验证 Semantic 应用移植、视觉异常下的动作约束及内核资源管理。两边的推理耗时与搬运动作耗时使用不同的起止点和设备。 [Posad《设计方案（初赛）》][posad-pdf] · [项目同类对比][similar]

<a id="sec-2"></a>

## 二、基础版本与增量贡献

内核源自 TGOSKits `dev@3686ff71`，复用 StarryOS 的 Linux ABI 支持、QEMU 运行环境及原生调度策略。应用依赖 Semantic `0.1.4` 发行包及固定源码 `7e484225`，沿用原有 Pilot、Robot Bundle、技能和 SDK。MuJoCo 作为宿主物理运行时。在此基础上，团队的实现、使用场景与证据入口见表 1。 [内核冻结点][upstream] · [组件版本][versions] · [框架源码][semantic]

**表 1　项目增量与核对入口**

| 增量 | 作用 | 核对位置 |
| --- | --- | --- |
| Guest 镜像装配与应用兼容 | 固定发行包与依赖，在 Guest 启动平台组件并逐层检查接口 | `platform/guest/`、`scripts/democtl.sh` |
| RISC-V Bridge 与 Edge Agent | 隔离部署小型控制决策进程，以序号、会话时限和物理反馈约束分段动作 | [Bridge 指南][bridgeguide] · [协议][bridgeproto] |
| Pilot 与仿真闭环适配 | 关联工作流终态、指令执行和物体状态，核实动作结果 | [模块验收][acceptance] |
| 具身设备与资源管理 | 在 `/dev/embodied` 提供画像、预算准入、分级缓冲、作业状态等接口 | [基础版本与增量][contrib] |
| 视觉与控制分核及视觉验龄 | 分核实验测量停更、周期延迟和检查开销，原生 Worker 可选用同一内核验龄接口 | [双核归档][timing] · [原生闸门][visiongate] |
| Guest 线程运行诊断 | 从线程级 procfs 区分当前系统调用、Futex 和其他等待点 | [诊断回归源码][proctest] |

### 2.1 分支核查与交付边界

核查于 2026 年 12 月 7 日完成。以远端分支、合并基点、源码树和文件级差异确认交付边界，分支独有提交数以本次核查为准。 [Git 核查记录][revisions]

**表 2　三条分支的职责、实装内容与发布状态**

| 分支快照 | 已完成的主要工作 | 当前交付边界 |
| --- | --- | --- |
| [`lcr@dcfaa87f`][lcr] | 初版 Semantic Studio–StarryOS–MuJoCo 桥接与工作负载，P1–P3 受管导入、作业租约、环形缓冲和跨进程生命周期。补充单核闭环、10 轮 A/B 以及六项 D2 评测 | 相对与主线的共同祖先，有 1 个独有 D2 提交。对照实验引用本分支固定脚本 |
| [`hmb@100c5c235`][hmb] | 公共 UAPI、任务画像、预算准入、EDF/CBS 接入与过载管理，x86_64 Guest 应用兼容、受管部署、原生验收。最新提交恢复 Bridge，增加 Worker 验龄与内核诊断 | 该提交已被 `main` 合入，`hmb` 对远端 `main` 无独有提交 |
| [`main@ed8853712`][main] | 集成历史桥接、混合关键性资源管理、双核视觉机制以及 Semantic 原生应用。独立提供 x86_64 原生实例与 RISC-V 设备决策实例 | 基础平台部署看主线 GUIDE，历史双核和 D2 的结果保留各自镜像、调度条件和版本 |

`main` 曾通过 `a9e36b44e` 合入 `lcr@f88fe2c45`。当前双方相对共同祖先分别有 56 个与 1 个独有提交。12 月 7 日的合并提交 `ed8853712` 与上次快照 `5a306d97` 之间有两个新增提交，内容集中在 `100c5c235`，涉及 54 个文件与 `source/tgoskits` 内核树。该变化需要重建 Guest 内核和 Bridge Agent。 [历史合并][lcrmerge] · [上次主线][oldmain] · [本次增量][updatecommit]

### 2.2 三条实现路线如何衔接

`lcr` 在桥接阶段将平台动作经 Host Bridge 转给 Guest Edge Agent，由 Guest 返回动作与状态。该路线将早期实时工作负载接到控制路径，也用于保留桥接回归对照。其内核增量集中在受管缓冲，用类别和所有者配额约束申请，以对象代次和作业租约管理在途引用，并以压力、并发、进程退出与 C-M 消融用例检查回收和门控。历史报告记录了 10,000 次申请回收循环和跨进程持租约后的访问验证。 [桥接提交][bridge] · [P1 内核报告][lcrp1] · [P2 报告][lcrp2] · [P3 报告][lcrp3]

`hmb` 先把任务登记、预算检查和 EDF/CBS 策略应用串到公共接口上，再推动平台从旧桥接迁至 x86_64 Guest。平台阶段补上固定发行包装配、musl 静态链接、应用启动依赖与就绪预算、场景大文件传输、Pilot 重连和验收脚本。构建时将 Server 源文件从 CRLF 规范为 LF，再应用 Go overlay 补丁。最新提交让 x86_64 原生部署与 RISC-V Bridge 独立启动，扩展了真彩图像和任务回馈的桥接用例，并为原生 Worker、Guest 线程增加验龄与诊断入口。 [调度提交][hmbsched] · [Studio 打包][studio] · [构建修复][hmbbuild] · [最新修改][updatecommit]

`xmj` 在软件加速队列与仿真接入的基础上，分开部署周期控制和视觉负载，并区别测量唤醒、计算、内核检查和动作判定。视觉停更后周期作业仍运行，验龄接口约束依赖视觉的动作。已确认过期的同帧判定可在历史双核优化路径复用，节省重复进内核开销。当前主线可选 Worker 验龄使用同一 `IOC_VISION_CHECK` ABI，历史双核缓存数据来自对应 Edge Agent 实验配置。 [历史双核门控][xmjgate] · [原生 Worker 验龄][visiongate] · [双核归档][timing]

<a id="sec-3"></a>

## 三、系统总览

系统有浏览器、x86_64 StarryOS Guest、Linux 执行能力及 MuJoCo Runtime 四个运行边界。浏览器提交固定参数或自然语言任务。Guest 中的 Semantic Server 保存记录，Pilot 协调技能。早期网页联调由 Linux AbilityFramework 接收能力调用。当前主线还支持 Server 自动启动 Guest 内部的受管 AbilityFramework 与 Pilot。两条路径均由 Linux 宿主上的 MuJoCo 运行物理仿真并反馈机器人与物体状态。12 月 5 日的自然语言联调另用外部 DeepSeek 生成计划，经人工审批后由 Guest Pilot 和 Linux AbilityFramework 执行。12 月 6 日的原生搬运验收采用固定参数。 [运行指南][guide] · [模块验收][acceptance]

```mermaid
flowchart LR
    B["浏览器 Studio"]
    D["外部 DeepSeek"]
    subgraph G["x86_64 StarryOS Guest"]
        GW["Studio Gateway"]
        SS["Semantic Server · SQLite"]
        P["受管 Pilot"]
        A["原生 AbilityFramework"]
        W["Ability Worker · SDK"]
        GW <--> SS
        SS --> P
        P <--> A
        A <--> W
    end
    subgraph H["Linux 宿主"]
        LA["Linux AbilityFramework"]
        M["MuJoCo Runtime · R1 Pro"]
        LA <--> M
    end
    B <--> GW
    SS <--> D
    W <--> M
    P -. 早期联调 .-> LA
```

*图 1　受管原生路径与早期网页联调路径。动作沿 Pilot 和能力接口下发，仿真状态用于核实执行结果。*

主线的另一种部署从 Linux Host Bridge 取得场景与机器人状态，把分段动作决策交给 RISC-V StarryOS Edge Agent。Bridge 验证响应的身份、序号、时限及动作结果后，才调用 MuJoCo 命令接口，并读取真实仿真位姿决定下一段。Edge Agent 也能用任务、动作、反馈摘要协调原生 Pilot 的推进。当前普通协议验证预设使用 1 vCPU，受控双核测量须使用专门配置。 [Bridge 指南][bridgeguide] · [协议][bridgeproto]

```mermaid
flowchart LR
    P["Semantic / Pilot"] --> B["Linux Host Bridge"]
    M["MuJoCo Runtime"] --> S["状态反馈与 RGB 采样"]
    S --> B
    B -->|"TCP：目标、序号与 TTL"| E["RISC-V Edge Agent"]
    E <-->|"验龄、作业与模式 ioctl"| K["StarryOS 内核"]
    E -->|"回执与下一段目标"| B
    B -->|"已核验的动作 / Hold"| M
```

*图 2　独立 RISC-V Bridge 路径。MuJoCo 负责执行器与物理步进，Guest 给出分段决策。*

<a id="sec-4"></a>

## 四、视觉感知流水线

### 4.1 仿真采集与目标定位

MuJoCo 提供场景、传感器和机器人状态。对抓取流程而言，原始 RGB-D 观测需要经目标定位和规划转换为可执行的动作参数。独立 Guest 能力验收中，`CaptureRGBD`、`GetRobotState` 与 `LocateObject` 返回了可核实的结果，`PlanRoute` 生成路由引用。各模块分开验收，使采集、定位、路径规划和机械臂执行的故障能分别定位。 [模块验收][acceptance] · [回执][evidence]

### 4.2 分核实验中的更新与验龄

双核试验给视觉和控制分别分配 CPU 核。视觉侧提供带时效信息的结果。控制侧按自身周期读取结果并计算，提交依赖视觉的动作前检查数据是否过期。视觉停更时，控制仍可记录周期任务和动作判定，超过阈值的结果不能作为该类动作的依据。

逐次检查路径每次进入内核。历史 Edge Agent 优化只缓存内核已确认过期的同一帧拒绝结果，减少对该帧的重复调用。时间戳在未来或检查失败时，下次仍由内核判定。由此可以同时观察两个问题。视觉故障是否被隔离，要看控制响应和过期拒绝。快路径能节省多少开销，要在相同调度策略下比较。 [双核归档][timing]

### 4.3 新主线的两处动作门控

在 x86_64 原生路径启用 `--vision-gate` 后，机械臂与夹爪中的列出动作查询 SDK 的 `camera.rgb`，使用带时区的采集时间估算帧年龄，再换算为 Guest 单调时钟域时间戳。`IOC_VISION_CHECK` 以 Guest 单调时钟判定 1.5 秒门限。读帧、时间或 ioctl 校验失败时，Worker 返回错误并阻止本次动作。此路径测量时要记录宿主与 Guest 的时钟状态，以及动作所用帧序号。 [原生闸门][visiongate] · [ABI][abi]

RISC-V 路径在独立 TCP 图像通道传输实际仿真 RGB。宿主将 640×480 图像按每四行与每四列取样成 160×120 RGB888，连同序号、年龄和 CRC 传给 Guest。Guest 校验元数据并估算绿色目标的像素重心，按居中容差产生增量偏航。目标缺失、过期或图像通道异常会产生相应状态，由宿主保持底盘，同时根据请求的剩余有效时间决定是否发出转向。颜色法与目标约束对应当前受控场景。 [桥接图像协议][bridgeproto] · [Bridge 指南][bridgeguide]

<a id="sec-5"></a>

## 五、仿真机器人本体与控制

### 5.1 底盘、机械臂与反馈

底盘承担接近目标和携物导航，双臂从源位置抬升目标箱、在搬运途中保持抓持，并在目标位置释放。MuJoCo 提供物理结果，SDK 用于取得状态和调用机器人接口。独立验收读取了 20 个关节及 3 个传感器，并完成 Hold 检查。 [模块验收][acceptance]

### 5.2 抓取与搬运的状态推进

固定流程依次完成源点导航、抓取、携物导航与放置。验收将技能终态和物理结果配对，抓取阶段看抬升，携物阶段看双手抓持，放置阶段看位置误差和释放。12 月 5 日的自然语言联调记录了模型生成、人工审批与四项技能执行过程，该轮的 AbilityFramework 运行于 Linux。已固定技能版本为 `semantic-navigation@0.4.7`、`grasp-object@0.4.23` 和 `place-object@0.4.42`。 [回执][evidence]

### 5.3 仓库留存的原生搬运验收

12 月 6 日的主线验收在单核、1.5 GiB 的 WHPX Guest 中完成。GitHub 记录显示，Server 启动受管 Pilot 和七项 Guest 原生 Ability，MuJoCo 仍运行在 Linux 宿主。场景为 `depalletizing-r1pro/layout_smoke`、seed 7，四个步骤使用同一场景代次 2。

| 原生步骤 | 实测终态和物理证据 |
| --- | --- |
| 空载接近 | 完成，到达工位时误差 0.0100 m |
| 抓取和抬升 | 完成，箱体中心从 0.3196 m 升至 0.6289 m，双钩和夹爪均接触 |
| 携物导航 | 完成，箱体随底盘移动约 1.19 m，106 个采样均记录双钩和夹爪接触 |
| 放置并恢复姿态 | 完成，放置平面误差约 1.5 mm，双爪释放，托盘承载稳定 1 秒 |

该轮基于 12 月 6 日的应用快照，用 `left_extract_first` 起步，Skill 重算后采用 `direct_bilateral-1` 完成双侧承载。E 盘 D2 两组统一采用 `preferred_strategy=auto`，其抓放结果见第 7.2 节。 [主线原生搬运验收][nativeaccept] · [D2 工作负载源码][d2workload]

### 5.4 最新主线在 E 盘的闭环复验

在 E 盘的 WSL 环境重新编译 `main@ed8853712`，用 x86_64 QEMU/KVM 运行（双核轮配 2 vCPU、4 GiB，恢复轮配 1 vCPU、1.5 GiB）。MuJoCo Runtime 使用 Semantic 0.1.4 发行包，场景 `layout_smoke`、seed 7。复用 lcr D2 工作工位和技能版本，抓取设为 `left_extract_first`。该轮采用固定参数，未注入 S4 干扰，原生 `--vision-gate` 关闭。原生 Worker 沿用默认 CPU 放置。初次尝试随 WSL 重启中断。随后双核 Guest 复跑中，SDK 至 MuJoCo 的健康探测成功，导航 Ability 心跳超时，Pilot 处于 offline，搬运未开始。保留同一 ELF 与种子盘，按团队原验收的单核和内存配置再次运行，下表记录这次恢复轮。两项资源参数同时变化，启动差异尚需单因素对照。 [双核启动记录][two-vcpu-start] · [现场状态][two-vcpu-state] [原生运行脚本][native-runner] · [最新复验日志][latest-native]

| 步骤 | 技能终态 | 本轮实测（s） | 仿真观测 |
| --- | --- | ---: | --- |
| 空载接近 | 未执行 | — | — |
| 抓取与抬升 | 未执行 | — | — |
| 携物导航 | 未执行 | — | — |
| 放置与恢复姿态 | 未执行 | — | — |

恢复轮的 Studio 健康探针通过，MuJoCo 返回运行中场景和代次。导航 Ability 仍在 `Unknown` 状态超过监督进程的就绪等待，监督进程退出，Pilot 离线，受管框架标为 `interrupted`。这一次在技能提交前结束，搬运时长无可比样本。仓库留存的单核 WHPX 成功记录见第 5.3 节。 [单核启动日志][one-vcpu-start] · [场景与能力快照][latest-native]

另通过同一 StarryOS Guest 的 Semantic 仿真命令接口发送 50 mm 底盘动作，使用 MuJoCo 位姿读取观察运动。机器人从 (0, 0) mm 到达 (-50, 0) mm，随后返回 (0, 0) mm，两条命令均为 succeeded。此探针覆盖 Studio Gateway、Guest Server、仿真命令与物理反馈，绕过受管 Pilot 和技能层，定位到搬运阻塞发生于 Navigation Ability 就绪阶段。 [底盘命令实测][direct-base]

原生 Worker 的视觉验龄包装在宿主用替换时钟与 ioctl 的五个用例检查了正常帧、过期帧、未来时间、缺时区及非运动任务。这组用例验证时间转换和动作调用判定，原生 Guest 本次保持验龄开关关闭。 [包装逻辑用例][native-gate-fixtures]

启动对照沿用本轮 Guest 用户态、单核配置和同版仿真资产，换用 12 月 6 日的旧内核 ELF，仿真实例在独立端口运行。旧内核在这次就绪窗口内也未满足全部条件，当前证据无法将失败归因于这次内核提交。 [旧内核启动对照][ab-control]

### 5.5 最新 RISC-V 桥接回归

主机的 15 项 Python Bridge 用例通过，C 端 `mission_test` 与 `vision_test` 各运行一次并以退出码 0 结束。独立 QEMU 使用同一 `main@ed8853712` 的 RISC-V 内核、CMake 重建的 Edge Agent、1 vCPU 和 512 MiB 内存。根文件系统固定为已校验的 TGOS Images v0.0.15。冷构建耗尽验证器的首连接等待，重试完成内核编译后，使用已校验镜像绕过默认镜像源的重复下载。恢复轮使用 `--external-qemu`，在当前 Guest Server 绑定的 MuJoCo 场景上验证。RISC-V 功能复验采用关闭 LTO、16 个代码生成单元的 release 构建，用于功能验证。 [宿主 Python 用例][latest-bridge-unit] · [C 用例][latest-bridge-c] · [启动脚本][bridge-external-launch]

第一次完整回归得到 4 段底盘反馈、6 段机械臂与夹爪反馈，随后在首帧 RGB HTTP 读取的 6 秒时限处退出。相机探针之后耗时约 2.29 秒返回 640×480 RGB，预热后重跑在底盘返回阶段的状态 HTTP 轮询超时。为减少端到端故障对验龄结论的影响，另开本机协议和实际帧的窄范围验证。 [首轮 Bridge 回执][bridge-first-data] · [相机预热][bridge-camera-warmup]

宿主接受 4 次 Guest 连接并检查源码指纹与 ABI（1）。回执记录了 32 次协议交换，涵盖重复请求、重连、动作序号与任务反馈。 [Bridge 回执][bridge-latest-data]

MuJoCo 实际执行了 4 段底盘动作。X 轴位置依次为 0、−125、−220、−95 和 0 mm，Y 轴保持在 0 mm。注入阻挡时，底盘保持在 (−220, 0) mm。 [Bridge 物理回执][bridge-latest-data]

机械臂和夹爪分别记录 4 段关节动作及 2 段夹爪动作，动作目标与回读偏差按验证器容差检查。 [Bridge 物理回执][bridge-latest-data]

视觉专项对一帧过期输入和一帧有效输入各验证一次。过期帧收到内核 `kernel_allowed=0`、零转向并核实底盘保持。有效帧获内核放行，Edge Agent 返回 `vision_turn`。 [Bridge 视觉专项回执][bridge-focused-data]

整链路验证两次触发 HTTP 等待超时，完成范围按底盘、轴动作和视觉专项分别记录。视觉专项检查实际帧的内核验龄和 Hold，持续视觉转向收敛仍需要整链路回归。 [预热后 Bridge 日志][bridge-latest-log] · [视觉专项结果][bridge-focused-data]

<a id="sec-6"></a>

## 六、支撑机器人运行的系统能力

### 6.1 启动、根文件系统与应用装配

镜像构建固定 Semantic 发行包与 Guest 依赖，初始化脚本负责启动 Guest 服务。验收先检查基础启动与组件连通，再验证 SQLite 重启后的记录读取、Pilot 的路由恢复以及 SDK 对实际仿真接口的访问。12 月 5 日复测确认五项原生调用成功，当时 `GenerateCandidates` 与 `MoveToPosture` 曾缺终态。12 月 6 日主线在单核 WHPX、1.5 GiB Guest 上由 Server 拉起受管实例，从提交场景启动到 API 报 ready 约 217 秒。之后用同一台 Guest 完成包含原生抓取与姿态复位的四步搬运。 [运行指南][guide] · [模块验收][acceptance]

### 6.2 多核放置、受管调度与设备接口

分核试验通过 CPU 放置减少视觉任务与周期控制在同一核上的争用，用原生 Fair 和 FIFO 分别进行实验。内核的独立受管机制通过 `/dev/embodied` 登记任务画像、周期和预算，并将受管线程接到上游 Deadline 调度能力。Fair/FIFO 表中的结果对应原生策略和检查路径，受管 EDF/CBS 的效果由其专项用例验收。 [基础版本与增量][contrib] · [双核归档][timing]

### 6.3 缓冲与 AI job

具身设备按缓冲类别和所有者实施配额，用对象 ID 与代次拒绝失效句柄。受管导入绑定共享对象，活跃作业租约延长在途引用生命周期，释放后回收配额。高关键控制的预留额度与传感器配额独立。配额和代次的正确性可用压力、跨进程和控制/传感器突发用例验证。 [基础版本与增量][contrib] · [受管缓冲验证][lcrp2] · [执行计划与作业租约][lcrp3]

AI job 的软件后端只有一个执行槽，等待队列按关键级、相对截止期和提交顺序选取任务，覆盖查询、取消、运行与终止。模拟负载中高关键作业从 799.39 ms 降至 519.10 ms，来自等待顺序的变化。项目保留这条系统能力及其回归，真实视觉处理仍需依据实际帧率、图像延迟及动作延迟评价。 [加速实验与来源][contrib]

### 6.4 线程级等待诊断

StarryOS 在 `/proc/<pid>/task/<tid>/syscall` 暴露线程当前系统调用、保存的用户寄存器或运行态，在 `wchan` 提供等待位置。Futex 路径和调度睡眠将等待状态登记在相应线程，等待结束时清理状态。排查 Worker 缺终态时先定位具体线程，再结合 Pilot 日志、场景代次和命令回执核对等待点。 [主线诊断改动][updatecommit] · [procfs 回归源码][proctest]

本次将仓库的 `test-proc-task-status-tid` 编译为 x86_64 静态程序，在新内核 Guest 的串口执行，报告 **1 项通过、0 项失败**，退出码为 0。该用例覆盖线程 ID、当前系统调用及等待中线程的 Futex/syscall 与 `wchan`。 [Guest 测试输出][proc-guest-log]

<a id="sec-7"></a>

## 七、性能优化

### 7.1 测量方法

周期实验用任务完成时间减去该次作业的计划释放时间，结果以毫秒记录。超过 10 ms 记为超期。实验周期为 20 ms，控制计算负载为 8 ms。拆分计时覆盖唤醒等待、控制计算和过期检查，视觉停更窗口同时记录过期候选及其拒绝次数。网页搬运以步骤终态、物体位移和放置误差核实，模型、审批、规划和仿真耗时须按各自阶段记录。 [双核归档][timing] · [回执][evidence]

### 7.2 12 月 6 日的 D2 同版本对照

测试固定 D2 脚本 `lcr@dcfaa87f`，两边使用 Semantic 0.1.4、同一发行包内的 MuJoCo Runtime 与资产、`depalletizing-r1pro@1.0.0/layout_smoke`、seed 7 和相同脚本参数。Linux 组使用 WSL 中的原版发行程序，StarryOS 组使用 `main@5a306d97`、本机 x86_64 QEMU/KVM、2 vCPU、4 GiB，启用 Server、Pilot、Ability worker 的主线兼容项，七项 Ability 原生运行于 Guest。每组就绪后执行三次 `GetRobotState` 预热。测试顺序为 Linux 后 StarryOS，共用相同的宿主仿真端口与物理资源。S4 干扰由四个 CPU 负载进程、256 MiB 内存突发与两个 Studio 轮询器产生。D2 的视觉停更使用相同用户态门控开关，D 项并发均经 Pilot。 [参数和脚本][d2trial] · [Guest 配置][d2config]

StarryOS 初次启动时，SDK 继承了 Runtime 公告的宿主环回地址 `127.0.0.1:18037`。Server 能连接仿真，但导航 worker 在 Guest 中连接自己的环回地址，SDK 报连接拒绝，worker 停在 Standby。保持同一运行时程序、资产和监听端口，仅把 Runtime 公告地址改为 Guest 可达的 `10.0.2.2:18037` 后重新启动实验，七项 Ability 就绪。在成功的两次准备中，从就绪探针开始到七个能力和三个技能可用，Linux 为 65.73 秒，StarryOS 为 240.02 秒。StarryOS 日志显示，受管启动阶段先等待 Pilot 和能力注册约 175 秒，随后等待技能安装和启用约 40 秒。两次准备前史有别，时间仅作本机启动路径观测。 [Linux 就绪日志][d2linuxwarm] · [Guest 就绪日志][d2starrywarm] · [Guest SDK 拒绝日志][d2endpoint]

**表 3　D2 Exp-A 能力调用与导航分段耗时**

| 指标 | Linux 空闲 | StarryOS 空闲 | Linux S4 | StarryOS S4 |
| --- | ---: | ---: | ---: | ---: |
| 通过 Pilot 的四类能力调用，成功数 | 20 / 20 | 20 / 20 | 20 / 20 | 20 / 20 |
| 能力调用 P50（ms） | 240.22 | 440.06 | 244.55 | 571.85 |
| 导航成功数 | 2 / 2 | 2 / 2 | 2 / 2 | 2 / 2 |
| 到首次移动 P50（s） | 3.969 | 7.089 | 4.342 | 9.074 |
| 导航总耗时 P50（s） | 13.522 | 17.702 | 21.211 | 25.490 |
| 单次总耗时减去首次移动时间，再取 P50（s） | 9.553 | 10.613 | 16.869 | 16.417 |

空闲与干扰下，StarryOS 导航总耗时分别多 4.18 秒和 4.28 秒，首次移动分别晚 3.12 秒和 4.73 秒。可见差距主要位于动作启动前的 Pilot、规划和动作下发链路。四类能力调用的中位数均上升，干扰下 `LocateObject` 由 245.55 ms 升到 645.86 ms。本轮只能定位到链路区间，无法从端到端样本继续分离 Guest 资源配额、运行时、虚拟化与调度的各自贡献。Linux 的四类能力调用也有长尾，空闲 P99 为 4.33 秒。两个平台各工况仅测两条导航，不据此估计总体成功率。这些是平台响应指标，周期控制的毫秒截止期统计见第 7.4 至 7.6 节。 [Linux Exp-A 原始结果][d2linuxa] · [StarryOS Exp-A 原始结果][d2starrya]

**抓取与搬运。** Exp-B 使用同一套 `preferred_strategy=auto` 参数。Linux 空闲完成四步，耗时 404.15 秒、放置误差约 1.0 mm。StarryOS 空闲完成接近，在抓取的 `decision.required` 事件后由脚本停止，记录 1/4 步和 132.06 秒。S4 下两边均完成抓取，携物导航在 D2 的 240 秒等待限时内仍为 running，放置未进入，本次无可比较的双边成功耗时。主线单核 WHPX 的成功验收使用 `left_extract_first`，参见第 5.3 节。两边的 Exp-B 在 S4 超时后退出，脚本没有生成汇总 JSON，保留了 stdout、轨迹和执行状态。 [Linux 搬运日志][d2linuxb] · [StarryOS 搬运日志][d2starryb] · [StarryOS 执行事件][d2starrybevents] · [主线独立验收][acceptance]

**表 4　Exp-D 三路并发能力调用，经 Pilot，各 15 次**

| 负载 | Linux 成功数 / 成功样本 P50 | StarryOS 成功数 / 成功样本 P50 | D2 预算未满足数，Linux / StarryOS |
| --- | ---: | ---: | ---: |
| 空闲 | 5 / 15，245.13 ms | 6 / 15，460.87 ms | 10 / 9 |
| S4 | 5 / 15，262.24 ms | 3 / 15，731.89 ms | 10 / 13 |

并发结果显示 S4 下 StarryOS 的成功调用更少，成功样本 P50 与 P99 分别为 731.89 ms、2113.34 ms。Linux 为 262.24 ms、308.22 ms。两端均出现 WebSocket 被关闭或调试请求等待超时，D2 将这些失败计入预算未满足数。两组均需从并发 WebSocket 复用、Pilot 派发和能力执行分段定位；这些次数用于描述平台请求可用性。 [Linux 并发数据][d2linuxd] · [StarryOS 并发数据][d2starryd]

**视觉停更。** Exp-C 的 StarryOS 首轮在 Exp-B 超期后重建场景，D2 为就绪等待保留的 120 秒用尽，尚未进入视觉计时。重试保留同一输入和测量代码，独立外层把就绪上限调至 600 秒。恢复后两边的采集和定位均为 5/5 次成功。Linux 的视觉流水线 P50 为 0.596 秒，StarryOS 为 1.188 秒，视觉结果年龄 AoI 的 P50 分别为 0.560 秒和 1.062 秒。注入 2.2 秒停更后，两边关闭门控时均拦截 0/2，漂移中位数均为 500 mm。打开 1.5 秒用户态验龄后均拦截 2/2，漂移均为 0 mm。此项证明用户态检查在两种运行环境均有效。 [首轮就绪超时][d2starrycfirst] · [Linux 视觉数据][d2linuxc] · [StarryOS 恢复复测][d2starryc]

**控制动作与采样。** Exp-E 中，两边在空闲和 S4 下均完成导航、夹爪开合和姿态恢复，各档只有一轮。S4 下夹爪开合用时 Linux 0.450 秒、StarryOS 10.739 秒。轨迹采样间隔 P99 在 Linux 空闲和 S4 下分别为 61.39 ms、74.75 ms，在 StarryOS 为 176.13 ms、330.13 ms。这是宿主采样器实际取得轨迹的间隔，也反映了主机负载和请求链路。采样密度不同，RMS jerk 的点估计需要同采样条件复核后再用于平滑度结论。 [Linux 控制数据][d2linuxe] · [StarryOS 控制数据][d2starrye]

**故障用例。** Linux 的在途急停、请求幂等和无效参数拒绝均通过，急停确认 8.2 ms，停距 0.4 mm。StarryOS 首轮急停成功，确认 61.0 ms、停距 10.0 mm，之后在 F2 的场景恢复阶段超过 120 秒。将就绪等待调至 600 秒后复测，三项均通过，急停确认 29.8 ms、停距 6.9 mm，两次重复请求得到同一执行 ID，无效参数下底盘位移 0 mm。急停数据只记录单次试验，区分首次和复测。 [Linux 故障结果][d2linuxf] · [StarryOS 首轮记录][d2starryf1] · [StarryOS 恢复复测][d2starryf] · [就绪等待复测脚本][d2retry]

综合 12 月 6 日配对实测，StarryOS 的主要差距在受管实例启动、导航首次动作前的链路、视觉与并发能力调用的耗时。两边在 S4 下都出现过携物导航超过 240 秒，需继续给携物规划、状态轮询和底盘执行分别打点。下一轮归因应使用同等 CPU 配额，加测 Linux Guest，并在 StarryOS 上关闭或开启单项兼容与内核策略，以辨认虚拟化、应用和调度各自的影响。原始结果、未完成用例和恢复试验分别保留。 [D2 配对汇总][d2summary] · [汇总输入清单][d2inputs]

### 7.3 历史功能验收与双核调优

12 月 5 日的固定任务四步完成，目标箱抬升 0.30963038 m，283 个携物样本均确认双手持物，最终释放，放置中心误差 0.00348356 m。独立的自然语言任务经审批后也完成四步。这些回执验证两个具体任务完成情况，稳定成功率还需重复试验。 [回执][evidence]

**表 5　11 月 29 日 RISC-V 双核调优阶段结果**

| 原生策略 | 检查方式 | 响应 P95（ms） | 超期数 / 作业数 | 拒绝数 / 过期候选 | 内核检查次数 |
| --- | --- | ---: | ---: | ---: | ---: |
| Fair | 逐次检查 | 11.80 | 167 / 480 | 119 / 119 | 480 |
| Fair | 带缓存 | 12.01 | 189 / 480 | 166 / 166 | 199 |
| FIFO | 逐次检查 | 9.05 | 0 / 480 | 117 / 117 | 480 |
| FIFO | 带缓存 | 8.90 | 0 / 480 | 140 / 140 | 224 |

### 7.4 从分段测量定位超期

较早的一组 Fair 拆分试验中，240 个控制样本有 105 次超期，93 次在计算结束时已超期，另有 4 次在内核检查调用期间越过截止期。这为延迟归因提供依据。应保留唤醒和计算的测量，再单独统计检查及下发，才能区分调度等待与保护逻辑的开销。 [双核归档][timing]

### 7.5 调度策略与检查优化的各自作用

表 5 中，FIFO 固定时，缓存少执行 256 次内核检查，P95 下降约 0.15 ms，两组均无超期。Fair 固定时，缓存路径少执行调用，但 P95 和超期次数上升。过期候选的数量受视觉更新与控制释放的相位影响，应看每组拒绝比例，不宜直接比较拒绝总数。当前数据支持 FIFO 配置内的缓存开销结论，原生调度策略本身的影响要依靠交叉对照解释。 [双核归档][timing]

### 7.6 历史 Linux、初版桥接和双核对照

**表 6　11 月 29 日 HMB 口径的历史对照，按每组 120 个样本计**

| 运行形态 | 响应 P95（ms） | 超期数 |
| --- | ---: | ---: |
| 原生 Linux 宿主 | 8.151 | 0 / 120 |
| 初版 StarryOS 桥接 | 1889.354 | 120 / 120 |
| 普通双核绑核 | 10.292 | 19 / 120 |
| 双核加 HMB 定时路径 | 10.585 | 16 / 120 |
| 当时优化双核 | 11.296 | 21 / 120 |

这一轮同时涉及宿主与 Guest，并保留了各方案当时的启动和计时路径。后续将 Linux 放进同类 RISC-V QEMU。双核 Fair 下，Linux Guest P95 为 8.814 ms、超期 1/120，StarryOS Guest 为 10.386 ms、超期 18/120。单核 Deadline 顺序反转实验中，StarryOS 的首跑组发生 32/120 次超期，原生 Deadline 与受管 Deadline 在交换启动顺序后各有一次成为该组，因而不能把首轮性能差距归给受管机制。启动干预记录显示，早期超期主要发生在后台工作创建和控制配置完成之前。使用就绪屏障后，两次首轮的首次唤醒相对释放约为 3.0 ms 和 2.1 ms。 [早期对照归档][oldcmp] · [双核 Fair 归档][fair2] · [单核顺序对照][edf] · [反序记录][edfr] · [启动干预记录][startup]

### 7.7 lcr 受管缓冲、单核控制与 A/B 实验

`lcr` 的五组实验按常态与过载各运行 10 轮，分别对比普通调度及管道、原生 Deadline 及共享内存、完整受管机制和两组消融。由 A 到 B 时，调度与传输同时发生变化。以 B 为强基线，常态响应 P95 从 2.033 ms 升到 C 的 2.230 ms，过载从 2.741 ms 升到 2.895 ms。过载中 B 有 1 次违约，C 中 1,000 个完成作业无违约。C-M 的内存开关能在单独构造场景触发拒绝变化，五组长跑尚不足以证明其降低总体时延。 [十轮结果][ab10] · [内存消融][lcrp3]

单核 QEMU 闭环另用 1 kHz 单自由度被控对象、10 ms PD 控制和四个 CPU 竞争者。Fair 到受管 HC 后，唤醒延迟 P99 从 8.929 ms 降至 1.821 ms，超期由 4/300 变为 0/300。同时，指令到施加的 P99 从 4.303 ms 升至 6.511 ms。该结果只适用于单核被控对象实验。另有旧桥接的 `protocol_only` 通过记录，验证 Host–Guest 协议通信。 [单核闭环原始日志][loop] · [桥接协议记录][protocol]

### 7.8 仿真动作路径与 lcr 早期 D2

对同场景 50 mm 底盘动作，仓库的早期阶段汇总给出 Linux 直连 3.366 s、LCR 初版 9.595 s、改进后的 StarryOS 桥接 4.420 s。从初版到改进版下降约 53.9%。两边后续交错试验各执行 5 轮，成功数均为 5/5，Linux 直连平均 4.471 s、改进桥接平均 5.616 s。计时从结构化动作提交到终态和位姿稳定。该结果用于衡量早期桥接路径的额外处理和优化，版本与最新原生搬运不同。 [项目同类对照与实验脚本][similar]

`lcr@dcfaa87f` 增加 Exp-A 至 Exp-F，分别覆盖首动作响应、抓取搬运、视觉时效、混合并发、控制平滑和故障处理，并输出逐轮 JSON、轨迹及统计报告。该提交的指南记录了 WSL 中 Linux L0 的在线执行，L0 使用 Semantic `0.1.0-musl.3`，本报告的主线 Guest 使用 `0.1.4`。指南还解析了已有 RISC-V QEMU 专项日志。D2-Fair、D2-Opt1、D2-Opt2 的 x86_64 全量试验等待同版本的配对运行。 [D2 评测指南][d2] · [脚本][bench]

**表 7　D2 指南内的部分 Linux L0 记录**

| 试验 | 指南记录 |
| --- | --- |
| Exp-A 导航 | 空闲、干扰各通过 2/2，导航总耗时中位数从 8.303 s 升至 10.951 s |
| Exp-B 搬运 | 正式单轮空闲完成 1/4 步、干扰完成 3/4 步。两轮都未达到全流程成功 |
| Exp-C 视觉停更 | 各两次，关闭门控时拒绝 0/2、漂移中位数 500 mm，用户态门控拒绝 2/2、漂移中位数 0 mm |
| Exp-D 平台并发 | 能力直连接口在两个负载档均通过 18/18。归档中另有 RISC-V 专项日志，D2 指南记录加速作业日志缺失 |
| Exp-E、Exp-F | 记录了采样间隔与动作平滑度，另验证急停、重复请求合并与超范围参数拒绝 |

代码复核发现，Exp-C 的 `kernel` 模式读取本机 `/dev/embodied`，然后在 Python 侧依据帧龄或累计计数决定是否发送动作。宿主缺设备时该模式返回 `unavailable`。代码未对当前帧调用内核 `IOC_VISION_CHECK`。因此现阶段以这项试验衡量用户态门控和漂移，在正式 x86_64 对照中需取得实际动作线程调用内核的回执。 [Exp-C 源码][expc] · [D2 指南][d2]

### 7.9 下一轮的对照口径

正式比较固定平台组件版本、场景、资源、宿主负载和预热方式。低层周期对照保持 QEMU 架构、vCPU、绑核和原生策略一致，再依次切换关闭检查、逐次检查和缓存。平台侧分别记模型、审批、规划、首次运动及物理执行耗时，并保留失败和中断。除延迟和超期外，同步记录有效视觉更新率、过期拒绝和恢复。当前三条分支的实测不能组成跨平台排行榜。 [实施计划][plan]

<a id="sec-8"></a>

## 八、场景显示与运行状态观察

浏览器 Studio 通过 Guest Gateway 读取场景和状态，画面由浏览器渲染。验收中成功登录并完整接收 12,039,988 字节的 GLB，场景姿态帧包含 35 个节点。任务联调时，将网页状态与执行回执、MuJoCo 中的对象位置和抓持状态交叉核对，便于区分任务已接收、技能已完成和物体已实际移动。 [模块验收][acceptance] · [回执][evidence]

网页闭环的验收覆盖 Studio、SQLite 持久化、SDK、Pilot 与固定技能链。12 月 6 日的单核 WHPX 原生闭环已完成抓取和恢复行走姿态。单独试验还记录了一次 `prepare_transport` 中断，当时仿真命令成功且 7 个能力健康。该记录反映故障需要沿执行链定位。 [模块验收][acceptance] · [回执][evidence]

<a id="sec-9"></a>

## 九、AI 辅助开发与验证

本报告使用 Codex 查找参考资料、整理现有回执与日志、核对三条分支的 Git 历史、脚本与验收记录，复跑主线并整理报告。报告使用仓库验收证据、历史内核归档、12 月 6 日 D2 配对实测和 12 月 7 日的主线功能复验，分别列出环境、版本和证据。平台中 DeepSeek 属于运行时的语言规划环节，计划经人工审批后再下发，动作终态由执行回执和仿真状态判定。正式提交时按队员实际使用情况补录 AI 工具、作用范围及对应核验材料。 [回执][evidence]

<a id="sec-10"></a>

## 十、队员分工

表 8 依据团队现有分工方案、本轮实施计划与分支证据填写，协作账号用于追溯，正式姓名按报名信息补录。 [团队分工方案][teamplan] · [实施计划][plan]

**表 8　队员职责与本报告关联内容**

| 成员 | 职责与验证内容 |
| --- | --- |
| hmb | 公共框架、UAPI、混合关键性调度与主分支集成，负责原生平台装配和回归，恢复 RISC-V Bridge，增加可选 Worker 验龄与线程诊断 |
| lcr | 首版平台桥接、受管缓冲和内存配额，完成 P1–P3 回归、D2 六项评测工具与 Linux 对照数据 |
| xmj | AI job 与软件后端、Semantic 桥接与实验工具，推进双核视觉与控制实验、结果分析和报告整理 |

<a id="sec-11"></a>

## 十一、开发过程与时间线

| 时间或阶段 | 可追溯工作 |
| --- | --- |
| 2026 年 11 月中旬 | 冻结 TGOSKits 基础版本，确定接口、调度、缓冲和 AI job 的分工 |
| 11 月历史桥接阶段 | 接通 Linux 平台与 RISC-V Guest Edge Agent，建立跨 Guest 控制与反馈路径 |
| 11 月 29 日 | 归档视觉停更、释放到完成计时和检查路径优化结果 |
| 11 月 29–30 日 | `lcr` 完成 P1–P3 缓冲、单核控制和十轮对照，`main` 合入 `lcr@f88fe2c45` 及双核视觉保护历史实现 |
| 12 月 4–5 日 | `hmb` 完成 x86_64 平台装配与逐模块验收，记录固定和自然语言搬运 |
| 12 月 6 日 | `main` 发布 Studio 联调及 Server 构建修复，随后新增受管自动部署和原生四步搬运验收。`lcr` 独立新增 D2 套件 |
| 12 月 7 日 | `hmb@100c5c235` 合入 `main@ed8853712`，恢复独立 RISC-V Bridge，增加原生 Worker 验龄和线程诊断。在 E 盘按最新源码重新建立运行环境并复验 |
| 12 月 20 日 | 团队当前提交节点，按实施计划冻结镜像、场景和证据 |

[基础版本与增量][contrib] · [双核归档][timing] · [回执][evidence] · [实施计划][plan]

<a id="sec-12"></a>

## 十二、可复现性与后续工作

复现时将应用与内核固定到 `main@ed8853712`，按 GUIDE 使用 Semantic 0.1.4、对应资产与根文件系统。用 `scripts/native-democtl.sh` 保持独立的 Guest 存储和浏览器端口，先用 `scripts/verify_native_platform.py --stage 3` 逐模块检查，再执行固定参数搬运。本次复验使用 `depalletizing-r1pro@1.0.0/layout_smoke`、seed 7，保留三个 warm-up 回执、四步输入、技能状态、物体姿态及采样。启用 `--vision-gate` 时记录内核特性与帧序号，并分别注入正常帧和过期帧。 [运行指南][guide] · [本次运行脚本][native-runner] · [原生闸门源码][visiongate]

独立 Bridge 用 `scripts/bridge-democtl.sh` 管理，协议、底盘、机械臂轴和视觉闭环用 `tools/bridge/verify.py` 按参数验证。要比较双核机制，固定 Guest 内核、vCPU、宿主配额、负载与预热，用同一原生调度策略依次测试普通绑核、逐次验龄和缓存验龄。报告记录响应 P50/P95/P99、超期次数、视觉有效帧率、过期拒绝比例和恢复。 [Bridge 指南][bridgeguide] · [历史双核数据][timing]

D2 对照使用 `lcr@dcfaa87f` 的脚本、原版 Semantic Linux 和指定主线 StarryOS，固定场景、资产、种子与负载。D2 的抓取策略与功能回归采用的明确取箱策略分别记录。重跑时保留失败或超时的样本、换代后的重新就绪时间、应用终态与物理轨迹。原版 WSL Linux、同架构 Linux Guest、初版桥接和多核内核机制各填相应对照表。 [D2 配对方案][d2trial] · [D2 脚本][bench] · [E 盘复验目录][latestlogs]

本文目录与行文结构参考 Posad 队提交仓库公开的《设计方案（初赛）》，章节内容与数据依据本项目实现和归档。 [Posad《设计方案（初赛）》PDF][posad-pdf]


[main]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/ed8853712e82f20728d8b390ba96c349f761ae75
[guide]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/GUIDE.md
[acceptance]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/%E6%A8%A1%E5%9D%97%E6%8E%A5%E5%85%A5%E4%B8%8E%E9%AA%8C%E6%94%B6.md
[evidence]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/c303dec3ace7629a8919c64d9875c33275d5ac3e/docs/evidence/module-acceptance-20261205.json
[contrib]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/c303dec3ace7629a8919c64d9875c33275d5ac3e/docs/%E5%9F%BA%E7%A1%80%E7%89%88%E6%9C%AC%E4%B8%8E%E5%A2%9E%E9%87%8F%E8%B4%A1%E7%8C%AE.md
[upstream]: https://github.com/rcore-os/tgoskits/commit/3686ff71f00072fdf13edc3785c06a790899d47b
[versions]: https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json
[semantic]: https://github.com/insightos-community/Semantic-Framework/tree/7e484225d37ca33651cb48f9789e81b13d32c1f4
[timing]: ../%E5%A4%87%E4%BB%BD/2026-11-29-%E8%A7%86%E8%A7%89%E8%BF%87%E6%9C%9F%E6%A3%80%E6%9F%A5%E8%80%97%E6%97%B6%E4%B8%8E%E4%BC%98%E5%8C%96/timing-summary.json
[teamplan]: ../01-%E6%96%B9%E6%A1%88%E6%96%87%E6%A1%A3/EmbodiedOS_%E4%B8%89%E4%BA%BA%E5%88%86%E5%B7%A5%E4%B8%8E12%E6%9C%8820%E6%97%A5%E5%AE%9E%E6%96%BD%E6%96%B9%E6%A1%88.md
[plan]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/5a306d977dba076bee17e56b3ffc0b1612bd3a16/PLAN.md
[posad-pdf]: https://github.com/rcore-os/tgoskits-aios-CSCC2026/blob/e86f75548e7e1fee03be3b0bfd9af4c2bb9f035d/docs/%E8%AE%BE%E8%AE%A1%E6%96%B9%E6%A1%88%EF%BC%88%E5%88%9D%E8%B5%9B%EF%BC%89.pdf
[lcr]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/dcfaa87f487632692ea12355f2817ca35cc7dd67
[hmb]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/100c5c2352095306ad3b47d76a5b23d3bc22274b
[lcrmerge]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/a9e36b44e
[bridge]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/ae94525a5
[hmbsched]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/3ea705d4b
[studio]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/41df879fc
[native]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/1f997d553
[xmjgate]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/934bbb398
[ab10]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/d8e3bb095/evidence/lcr-ab10-summary-20261130.md
[loop]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/d8e3bb095/evidence/lcr-p4-loop-20261130.log
[protocol]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/d8e3bb095/evidence/lcr-p4-bridge-protocol-20261130.log
[lcrp1]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/dcfaa87f487632692ea12355f2817ca35cc7dd67/docs/lcr-p1-kernel-report-20261129.md
[lcrp2]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/dcfaa87f487632692ea12355f2817ca35cc7dd67/docs/lcr-p2-buffer-suite-20261129.md
[lcrp3]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/dcfaa87f487632692ea12355f2817ca35cc7dd67/docs/lcr-p3-plan-execution-20261129.md
[d2]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/dcfaa87f487632692ea12355f2817ca35cc7dd67/docs/D2%E5%AE%9E%E9%AA%8C%E8%BF%90%E8%A1%8C%E4%B8%8E%E5%88%86%E6%9E%90%E6%8C%87%E5%8D%97.md
[expc]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/dcfaa87f487632692ea12355f2817ca35cc7dd67/scripts/bench/exp_c_vision_aoi.py
[bench]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/dcfaa87f487632692ea12355f2817ca35cc7dd67/scripts/bench
[oldcmp]: ../%E5%A4%87%E4%BB%BD/2026-11-29-hmb%E5%8F%A3%E5%BE%84-Linux%E4%B8%8E%E5%8E%9F%E6%A1%A5%E6%8E%A5%E5%AF%B9%E7%85%A7/summary.json
[fair2]: ../%E5%A4%87%E4%BB%BD/2026-11-29-RISC-V-Linux%E4%B8%8EEDF%E5%BD%92%E5%9B%A0/fair2-summary.json
[edf]: ../%E5%A4%87%E4%BB%BD/2026-11-29-RISC-V-Linux%E4%B8%8EEDF%E5%BD%92%E5%9B%A0/edf9-summary.json
[edfr]: ../%E5%A4%87%E4%BB%BD/2026-11-29-RISC-V-Linux%E4%B8%8EEDF%E5%BD%92%E5%9B%A0/edf9-reversed-summary.json
[startup]: ../%E5%A4%87%E4%BB%BD/2026-11-29-StarryOS%E9%A6%96%E8%BD%AE%E4%B8%8E%E5%8F%8C%E6%A0%B8MuJoCo/intervention-summary.json
[d2trial]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/setup/trial-plan.txt
[d2config]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/setup/guest-main-5a306d97.env
[d2linuxwarm]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/linux/warmup-with-swap.log
[d2starrywarm]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/starry/warmup-after-endpoint.log
[d2endpoint]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/starry/guest-af-diagnostic.log
[d2linuxa]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/linux/L0-014/exp_a/result.json
[d2starrya]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/starry/D2-main-5a306d97/exp_a/result.json
[d2linuxb]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/linux/L0-014/exp_b.log
[d2starryb]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/starry/D2-main-5a306d97/exp_b.log
[d2starrybevents]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/starry/pick-place-execution-evidence.json
[d2linuxd]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/linux/L0-014/exp_d/result.json
[d2starryd]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/starry/D2-main-5a306d97/exp_d/result.json
[d2starrycfirst]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/starry/D2-main-5a306d97/exp_c.log
[d2linuxc]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/linux/L0-014/exp_c/result.json
[d2starryc]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/starry/D2-recovery-exp_c/exp_c/result.json
[d2linuxe]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/linux/L0-014/exp_e/result.json
[d2starrye]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/starry/D2-main-5a306d97/exp_e/result.json
[d2linuxf]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/linux/L0-014/exp_f/result.json
[d2starryf1]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/starry/D2-main-5a306d97/exp_f.log
[d2starryf]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/starry/D2-recovery-exp_f/exp_f/result.json
[d2retry]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/setup/d2-ready-window.py
[d2summary]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/comparison/summary.md
[d2inputs]: ../%E5%A4%87%E4%BB%BD/2026-12-06-D2%E5%90%8C%E7%89%88%E6%9C%AC%E5%AE%9E%E6%B5%8B/comparison/input-files.json
[nativeaccept]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/5a306d977dba076bee17e56b3ffc0b1612bd3a16/docs/%E6%A8%A1%E5%9D%97%E6%8E%A5%E5%85%A5%E4%B8%8E%E9%AA%8C%E6%94%B6.md#native-transport-acceptance-20261206
[d2workload]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/dcfaa87f487632692ea12355f2817ca35cc7dd67/scripts/bench/common.py#L139
[oldmain]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/5a306d977dba076bee17e56b3ffc0b1612bd3a16
[hmbbuild]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/05832ab5f0a8b7137a7412bdbfb56315a4cb6b6a
[updatecommit]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/100c5c2352095306ad3b47d76a5b23d3bc22274b
[similar]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/%E4%B8%8E%E7%B1%BB%E4%BC%BC%E9%A1%B9%E7%9B%AE%E5%AF%B9%E6%AF%94%E5%88%86%E6%9E%90.md
[bridgeguide]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/tools/bridge/README.md
[bridgeproto]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/tools/bridge/PROTOCOL.md
[visiongate]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/platform/guest/vision_gate.py
[abi]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/source/tgoskits/os/StarryOS/kernel/src/embodied/abi.rs
[proctest]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/source/tgoskits/test-suit/starryos/qemu/system/test-proc-task-status-tid/src/main.c
[revisions]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/setup/git-revisions.txt
[native-runner]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/setup/verify_native_1207.py
[latestlogs]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/
[latest-native]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/native/acceptance-summary.json
[latest-bridge-unit]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/bridge/host-tests.log
[proc-guest-log]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/native/proc-guest.log
[two-vcpu-start]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/native/ability-error.log
[two-vcpu-state]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/native/two-vcpu-device-checkpoint.json
[one-vcpu-start]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/native/one-vcpu-supervisor-probe.log
[direct-base]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/native/direct-base-command.json
[native-gate-fixtures]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/native/vision-wrapper-fixtures.log
[latest-bridge-c]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/bridge/edge-c-unit.log
[bridge-latest-data]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/bridge/external-first/evidence.json
[bridge-latest-log]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/bridge/external-warm/verify.log
[bridge-focused-data]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/bridge/stale-focused/evidence.json
[bridge-external-launch]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/setup/external-launch.sh
[bridge-first-data]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/bridge/external-first/evidence.json
[bridge-camera-warmup]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/bridge/camera-warmup.log
[ab-control]: ../%E5%A4%87%E4%BB%BD/2026-12-07-%E4%B8%BB%E7%BA%BF%E5%A4%8D%E9%AA%8C/ab-control/summary.json
