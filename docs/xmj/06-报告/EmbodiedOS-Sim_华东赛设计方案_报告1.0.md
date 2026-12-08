# EmbodiedOS-Sim 设计方案

> 在 StarryOS 上承载具身应用的仿真闭环与周期控制

全国大学生计算机系统能力大赛 · 操作系统设计赛 · 华东区域赛  
设计方案报告 1.0 · 2026 年 12 月 6 日

| 项目 | 内容 |
| --- | --- |
| 作品名称 | EmbodiedOS-Sim |
| 目标平台 | StarryOS Guest、Linux 宿主、MuJoCo R1 Pro |
| 参赛信息 | 正式赛题编号、队名、学校与指导教师待按报名信息填写 |
| 核查快照 | `main@5a306d97`、`hmb@05832ab5f`、`lcr@dcfaa87f` |

## 摘要

EmbodiedOS-Sim 将 Studio Gateway、Semantic Server、Pilot 和 Ability worker 部署到 x86_64 StarryOS Guest，由 Linux 宿主上的 MuJoCo 提供 R1 Pro 物理仿真。主线 `main@5a306d97` 已在单核 WHPX Guest 完成 Server 自动部署、七项原生能力就绪和四步固定参数搬运，箱体抬升约 0.309 m，放置平面误差约 1.5 mm。 [主线原生搬运验收][nativeaccept]

E 盘 D2 复测固定 Semantic 0.1.4、`layout_smoke` 场景、seed 7 和工作负载，比较 WSL Linux 原版与 2 vCPU KVM StarryOS Guest。两边各完成 4/4 次单步导航。StarryOS 首次移动中位数在空闲和干扰下分别晚 3.12 秒和 4.73 秒，首次移动后的用时接近。空闲搬运中，Linux 完成四步，StarryOS 在抓取阶段停止。S4 干扰下，两边都在携物导航阶段达到 240 秒等待上限。两边的用户态视觉验龄均阻止了 2/2 次过期动作。 [D2 配对汇总][d2summary] · [Linux 搬运记录][d2linuxb] · [StarryOS 搬运记录][d2starryb]

独立的 RISC-V 双核试验采用 20 ms 周期和 10 ms 截止期。原生 FIFO 下，缓存已确认过期的判定后，内核检查由 480 次减至 224 次，控制任务释放到完成的 P95 从 9.05 ms 降至 8.90 ms，两组均无超期。缓存组拒绝了 140/140 个过期候选，Fair 下缓存组的 P95 和超期数均上升。该试验评价历史双核内核路径，D2 评价当前平台的应用链路。 [双核归档][timing]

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

<a id="sec-2"></a>

## 二、基础版本与增量贡献

内核源自 TGOSKits `dev@3686ff71`，复用 StarryOS 的 Linux ABI 支持、QEMU 运行环境及原生调度策略。应用依赖 Semantic `0.1.4` 发行包及固定源码 `7e484225`，沿用原有 Pilot、Robot Bundle、技能和 SDK。MuJoCo 作为宿主物理运行时。在此基础上，团队的实现、使用场景与证据入口见表 1。 [内核冻结点][upstream] · [组件版本][versions] · [框架源码][semantic]

**表 1　项目增量与核对入口**

| 增量 | 作用 | 核对位置 |
| --- | --- | --- |
| Guest 镜像装配与应用兼容 | 固定发行包与依赖，在 Guest 启动平台组件并逐层检查接口 | `platform/guest/`、`scripts/democtl.sh` |
| Pilot 与仿真闭环适配 | 关联工作流终态、指令执行和物体状态，核实动作结果 | [模块验收][acceptance] |
| 具身设备与资源管理 | 在 `/dev/embodied` 提供画像、预算准入、分级缓冲、作业状态等接口 | [基础版本与增量][contrib] |
| 视觉与控制分核及视觉验龄 | 在独立双核负载中阻止使用过期结果发出动作，测量检查开销 | [双核归档][timing] |

### 2.1 分支核查与交付边界

核查于 2026 年 12 月 6 日完成，以 GitHub 远端的三个提交为准。使用合并基点、提交历史、文件树和文件级差异核对贡献。三条分支的分工及当前内容见表 2。

**表 2　三条分支的职责、实装内容与发布状态**

| 分支快照 | 已完成的主要工作 | 当前交付边界 |
| --- | --- | --- |
| [`lcr@dcfaa87f`][lcr] | 初版 Semantic Studio–StarryOS–MuJoCo 桥接与工作负载。P1–P3 增加受管导入、作业租约、环形缓冲压力和跨进程生命周期验证。随后增加单核闭环、10 轮 A/B 数据及 D2 六项评测 | 仍保留旧 RISC-V 桥接和专项证据。最新 D2 提交独立于 `main`、`hmb` |
| [`hmb@05832ab5f`][hmb] | 早期完成公共 UAPI、任务画像和预算准入，将受管线程接入原生 EDF/CBS，并联动过载管理。12 月推进 x86_64 Guest 原生移植、应用兼容和分层验收 | 当前全部提交已进入 `main`。主线平台构建与运行以这一集成成果为基础 |
| [`main@5a306d97`][main] | 集成历史 `lcr` 的实现、双核视觉检查以及 `hmb` 的原生平台。发布 Studio 联调、受管启动预算、原生任务状态重试、碰撞几何初始化修复和原生搬运验收 | 当前主线默认路径是 x86_64 Guest。旧桥接应用及部分专项用例仅在历史提交或 `lcr` 快照复现 |

`main` 经 `a9e36b44e` 合入 `lcr@f88fe2c45`，两支相对这个共同祖先分别有 54 个与 1 个独有提交。最新 `lcr@dcfaa87f` 相对共同祖先新增 10 个文件，集中在 D2 指南和 `scripts/bench/`。`hmb@05832ab5f` 是 `main@5a306d97` 的祖先。它与旧发布点 `main@c303dec3` 的文件树相同。新主线又前进 9 个提交，锁定的发行包及 `source/tgoskits` 内核树不变，Guest 应用装配、兼容补丁及证据发生变化。 [历史合并][lcrmerge] · [D2 提交][lcr] · [发布快照][main] · [集成快照][hmb]

### 2.2 三条实现路线如何衔接

`lcr` 在桥接阶段将平台动作经 Host Bridge 转给 Guest Edge Agent，由 Guest 返回动作与状态。该路线将早期实时工作负载接到控制路径，也用于保留桥接回归对照。其内核增量集中在受管缓冲，用类别和所有者配额约束申请，以对象代次和作业租约管理在途引用，并以压力、并发、进程退出与 C-M 消融用例检查回收和门控。历史报告记录了 10,000 次申请回收循环和跨进程持租约后的访问验证。 [桥接提交][bridge] · [P1 内核报告][lcrp1] · [P2 报告][lcrp2] · [P3 报告][lcrp3]

`hmb` 先把任务登记、预算检查和 EDF/CBS 策略应用串到公共接口上，再推动平台从旧桥接迁至 x86_64 Guest。平台阶段补上固定发行包装配、musl 静态链接、应用启动依赖与就绪预算、场景大文件传输、Pilot 重连和验收脚本。最后将干净检出中的 Server 源文件从 CRLF 规范为 LF，再应用 Go overlay 补丁，修复干净检出时的补丁构建。 [调度提交][hmbsched] · [Studio 打包][studio] · [构建修复][hmb]

`main` 保留具身设备和 `IOC_VISION_CHECK` ABI。当前用户入口使用 `platform/guest/` 与 `scripts/democtl.sh`，旧 Edge Agent 和 Host Bridge 已从当前发布树移除。双核停更实验使用 11 月的历史动作路径，复现时应使用其对应代码与归档。 [主线入库记录][native] · [历史双核门控][xmjgate] · [主线代码][main]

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

另一条路径用于 RISC-V 双核 QEMU 上的机制评测。它用周期控制任务和独立视觉任务模拟两类并发负载，测试过期检查及继续控制的能力。第 4、6、7 章标明该实验与网页闭环之间的接口和数据边界。

<a id="sec-4"></a>

## 四、视觉感知流水线

### 4.1 仿真采集与目标定位

MuJoCo 提供场景、传感器和机器人状态。对抓取流程而言，原始 RGB-D 观测需要经目标定位和规划转换为可执行的动作参数。独立 Guest 能力验收中，`CaptureRGBD`、`GetRobotState` 与 `LocateObject` 返回了可核实的结果，`PlanRoute` 生成路由引用。各模块分开验收，使采集、定位、路径规划和机械臂执行的故障能分别定位。 [模块验收][acceptance] · [回执][evidence]

### 4.2 分核实验中的更新与验龄

双核试验给视觉和控制分别分配 CPU 核。视觉侧提供带时效信息的结果。控制侧按自身周期读取结果并计算，提交依赖视觉的动作前检查数据是否过期。视觉停更时，控制仍可记录周期任务和动作判定，超过阈值的结果不能作为该类动作的依据。

逐次检查路径每次进入内核。历史 Edge Agent 优化只缓存内核已确认过期的同一帧拒绝结果，减少对该帧的重复调用。时间戳在未来或检查失败时，下次仍由内核判定。由此可以同时观察两个问题。视觉故障是否被隔离，要看控制响应和过期拒绝。快路径能节省多少开销，要在相同调度策略下比较。 [双核归档][timing]

<a id="sec-5"></a>

## 五、仿真机器人本体与控制

### 5.1 底盘、机械臂与反馈

底盘承担接近目标和携物导航，双臂从源位置抬升目标箱、在搬运途中保持抓持，并在目标位置释放。MuJoCo 提供物理结果，SDK 用于取得状态和调用机器人接口。独立验收读取了 20 个关节及 3 个传感器，并完成 Hold 检查。 [模块验收][acceptance]

### 5.2 抓取与搬运的状态推进

固定流程依次完成源点导航、抓取、携物导航与放置。验收将技能终态和物理结果配对，抓取阶段看抬升，携物阶段看双手抓持，放置阶段看位置误差和释放。12 月 5 日的自然语言联调记录了模型生成、人工审批与四项技能执行过程，该轮的 AbilityFramework 运行于 Linux。已固定技能版本为 `semantic-navigation@0.4.7`、`grasp-object@0.4.23` 和 `place-object@0.4.42`。 [回执][evidence]

### 5.3 最新主线原生搬运验收

12 月 6 日的主线验收在单核、1.5 GiB 的 WHPX Guest 中完成。GitHub 记录显示，Server 启动受管 Pilot 和七项 Guest 原生 Ability，MuJoCo 仍运行在 Linux 宿主。场景为 `depalletizing-r1pro/layout_smoke`、seed 7，四个步骤使用同一场景代次 2。

| 原生步骤 | 实测终态和物理证据 |
| --- | --- |
| 空载接近 | 完成，到达工位时误差 0.0100 m |
| 抓取和抬升 | 完成，箱体中心从 0.3196 m 升至 0.6289 m，双钩和夹爪均接触 |
| 携物导航 | 完成，箱体随底盘移动约 1.19 m，106 个采样均记录双钩和夹爪接触 |
| 放置并恢复姿态 | 完成，放置平面误差约 1.5 mm，双爪释放，托盘承载稳定 1 秒 |

该轮用 `left_extract_first` 起步，Skill 重算后采用 `direct_bilateral-1` 完成双侧承载。E 盘 D2 两组统一采用 `preferred_strategy=auto`，其抓放结果见第 7.2 节。 [主线原生搬运验收][nativeaccept] · [D2 工作负载源码][d2workload]

<a id="sec-6"></a>

## 六、支撑机器人运行的系统能力

### 6.1 启动、根文件系统与应用装配

镜像构建固定 Semantic 发行包与 Guest 依赖，初始化脚本负责启动 Guest 服务。验收先检查基础启动与组件连通，再验证 SQLite 重启后的记录读取、Pilot 的路由恢复以及 SDK 对实际仿真接口的访问。12 月 5 日复测确认五项原生调用成功，当时 `GenerateCandidates` 与 `MoveToPosture` 曾缺终态。12 月 6 日主线在单核 WHPX、1.5 GiB Guest 上由 Server 拉起受管实例，从提交场景启动到 API 报 ready 约 217 秒。之后用同一台 Guest 完成包含原生抓取与姿态复位的四步搬运。 [运行指南][guide] · [模块验收][acceptance]

### 6.2 多核放置、受管调度与设备接口

分核试验通过 CPU 放置减少视觉任务与周期控制在同一核上的争用，用原生 Fair 和 FIFO 分别进行实验。内核的独立受管机制通过 `/dev/embodied` 登记任务画像、周期和预算，并将受管线程接到上游 Deadline 调度能力。Fair/FIFO 表中的结果对应原生策略和检查路径，受管 EDF/CBS 的效果由其专项用例验收。 [基础版本与增量][contrib] · [双核归档][timing]

### 6.3 缓冲与 AI job

具身设备按类别管理缓冲额度，并以对象代次区分已释放与可继续使用的句柄。AI job 软件后端用于独立验证排队、取消和终态等机制，执行时间由软件模型产生。当前 x86_64 网页搬运配置尚未启用 `starry-kernel/embodied`。接入实际控制、感知和规划线程后，才能在相同工作流中评价这些能力的联动效果。 [基础版本与增量][contrib] · [模块验收][acceptance]

<a id="sec-7"></a>

## 七、性能优化

### 7.1 测量方法

周期实验用任务完成时间减去该次作业的计划释放时间，结果以毫秒记录。超过 10 ms 记为超期。实验周期为 20 ms，控制计算负载为 8 ms。拆分计时覆盖唤醒等待、控制计算和过期检查，视觉停更窗口同时记录过期候选及其拒绝次数。网页搬运以步骤终态、物体位移和放置误差核实，模型、审批、规划和仿真耗时须按各自阶段记录。 [双核归档][timing] · [回执][evidence]

### 7.2 最新 D2 同版本对照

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

综合本轮，StarryOS 的主要差距在受管实例启动、导航首次动作前的链路、视觉与并发能力调用的耗时。两边在 S4 下都出现过携物导航超过 240 秒，需继续给携物规划、状态轮询和底盘执行分别打点。下一轮归因应使用同等 CPU 配额，加测 Linux Guest，并在 StarryOS 上关闭或开启单项兼容与内核策略，以辨认虚拟化、应用和调度各自的影响。原始结果、未完成用例和恢复试验分别保留。 [D2 配对汇总][d2summary] · [汇总输入清单][d2inputs]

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

### 7.8 lcr 早期 D2 结果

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

### 7.9 后续对照口径

正式比较固定平台组件版本、场景、资源、宿主负载和预热方式。低层周期对照保持 QEMU 架构、vCPU、绑核和原生策略一致，再依次切换关闭检查、逐次检查和缓存。平台侧分别记模型、审批、规划、首次运动及物理执行耗时，并保留失败和中断。除延迟和超期外，同步记录有效视觉更新率、过期拒绝和恢复。当前三条分支的实测不能组成跨平台排行榜。 [实施计划][plan]

<a id="sec-8"></a>

## 八、场景显示与运行状态观察

浏览器 Studio 通过 Guest Gateway 读取场景和状态，画面由浏览器渲染。验收中成功登录并完整接收 12,039,988 字节的 GLB，场景姿态帧包含 35 个节点。任务联调时，将网页状态与执行回执、MuJoCo 中的对象位置和抓持状态交叉核对，便于区分任务已接收、技能已完成和物体已实际移动。 [模块验收][acceptance] · [回执][evidence]

网页闭环的验收覆盖 Studio、SQLite 持久化、SDK、Pilot 与固定技能链。12 月 6 日的单核 WHPX 原生闭环已完成抓取和恢复行走姿态。单独试验还记录了一次 `prepare_transport` 中断，当时仿真命令成功且 7 个能力健康。该记录反映故障需要沿执行链定位。 [模块验收][acceptance] · [回执][evidence]

<a id="sec-9"></a>

## 九、AI 辅助开发与验证

本报告使用 Codex 查找参考资料、整理现有回执与日志、核对三条分支的 Git 历史、脚本与验收记录，并整理成报告。报告同时采用仓库验收证据、历史内核归档和 E 盘本轮 D2 仿真测试记录，两轮数据各自标识环境和提交。平台中 DeepSeek 属于运行时的语言规划环节，计划经人工审批后再下发，动作终态由执行回执和仿真状态判定。正式提交时按队员实际使用情况补录 AI 工具、作用范围及对应核验材料。 [回执][evidence]

<a id="sec-10"></a>

## 十、队员分工

表 8 依据团队现有分工方案、本轮实施计划与分支证据填写，协作账号用于追溯，正式姓名按报名信息补录。 [团队分工方案][teamplan] · [实施计划][plan]

**表 8　队员职责与本报告关联内容**

| 成员 | 职责与验证内容 |
| --- | --- |
| hmb | 公共框架、UAPI、混合关键性调度与主分支集成，负责本轮原生平台实施和回归 |
| lcr | 首版平台桥接、受管缓冲和内存配额，完成 P1–P3 回归、D2 工具与 Linux 对照数据 |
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
| 12 月 20 日 | 团队当前提交节点，按实施计划冻结镜像、场景和证据 |

[基础版本与增量][contrib] · [双核归档][timing] · [回执][evidence] · [实施计划][plan]

<a id="sec-12"></a>

## 十二、可复现性与后续工作

复现网页搬运时，以 `main@5a306d97` 为代码快照，按运行指南准备宿主 MuJoCo 资产、Guest 配置和 QEMU。独立模块复测使用 `layout_smoke` 场景和 seed 7。启动后先查 Studio、Semantic Server、Pilot 与 SDK，再按新版 GUIDE 的受管原生配置复跑固定任务。保存技能终态、物体抬升、抓持及释放记录。原生 Ability 和 RISC-V 视觉停更数据各自带上镜像、调度策略和运行配置。 [运行指南][guide] · [模块验收][acceptance]

发布基线使用 main，D2 指南与脚本使用 lcr 固定快照。平台部署入口以 main 的 GUIDE 为准。lcr 的 D2 提交未包含当前主线的 Guest 装配实现，跑 D2 之前应让脚本对准正确的运行实例和平台版本。复测原生抓取与机械臂在不同运行环境中的稳定性，再让动作线程调用内核验龄接口，并为每条动作保存帧标识、内核判定和执行回执。完成同环境下 Linux、初始桥接、普通绑核和双核保护配置的对照后，补充有效帧频、超期、恢复及运行开销的数据。正式提交材料应同时指向运行说明、原始回执、性能日志和演示片段。 [实施计划][plan]

本文目录与行文结构参考 Posad 队提交仓库公开的《设计方案（初赛）》，章节内容与数据依据本项目实现和归档。 [Posad《设计方案（初赛）》PDF][posad-pdf]


[main]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/5a306d977dba076bee17e56b3ffc0b1612bd3a16
[guide]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/5a306d977dba076bee17e56b3ffc0b1612bd3a16/GUIDE.md
[acceptance]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/5a306d977dba076bee17e56b3ffc0b1612bd3a16/docs/%E6%A8%A1%E5%9D%97%E6%8E%A5%E5%85%A5%E4%B8%8E%E9%AA%8C%E6%94%B6.md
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
[hmb]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/05832ab5f0a8b7137a7412bdbfb56315a4cb6b6a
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
