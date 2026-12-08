# EmbodiedOS-Sim 设计方案

> 在 StarryOS 上承载具身应用的仿真闭环与周期控制

全国大学生计算机系统能力大赛 · 操作系统设计赛 · 华东区域赛  
设计方案修订稿 v0.2 · 2026 年 12 月 6 日

| 项目 | 内容 |
| --- | --- |
| 作品名称 | EmbodiedOS-Sim |
| 目标平台 | StarryOS Guest、Linux 宿主、MuJoCo R1 Pro |
| 参赛信息 | 正式赛题编号、队名、学校与指导教师待按报名信息填写 |
| 代码基线 | `main@c303dec3` 与 `hmb@05832ab5` 文件树一致 |

## 摘要

具身应用同时依赖场景感知、任务规划和周期控制。视觉处理可能因输入停更而失去时效，控制侧则需要继续按周期作出决策。本文以 MuJoCo 中的 R1 Pro 为对象，将 Studio Gateway、Semantic Server、Pilot 与 Skill Worker 装配到 StarryOS Guest，验证从网页提交任务到机器人抓取、搬运及放置的闭环。当前已通过的网页配置由 Guest Pilot 调用 Linux AbilityFramework，固定工作流四步完成，目标箱抬升 0.310 m，放置中心误差 3.48 mm。Guest 原生能力已完成五项调用验证，候选抓取与机械臂运动仍待确认终态。

为评估控制周期受视觉负载影响的程度，另在 RISC-V 双核 QEMU 上分别运行视觉与控制，并在动作下发前核验视觉时效。在 20 ms 周期、10 ms 截止期的归档试验中，原生 FIFO 下启用带时限缓存后，内核检查由 480 次减至 224 次，释放到完成的 P95 从 9.05 ms 变为 8.90 ms，两组均无超期，缓存组拒绝了 140 次过期候选。Fair 下，响应 P95 和超期次数均随缓存启用而上升。上述两类实验分别验证应用移植和内核机制，后文说明如何接入同一运行路径进行联合验证。 [模块验收][acceptance] · [双核归档][timing]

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

<a id="sec-3"></a>

## 三、系统总览

系统有浏览器、x86_64 StarryOS Guest、Linux 执行能力及 MuJoCo Runtime 四个运行边界。浏览器提交固定参数或自然语言任务。Guest 中的 Semantic Server 保存记录，Pilot 协调技能。已验收配置由 Linux AbilityFramework 接收能力调用，MuJoCo 执行动作并反馈机器人与物体的状态。自然语言入口另调用外部 DeepSeek，生成的计划经人工审批后进入同一执行链。 [运行指南][guide] · [模块验收][acceptance]

```mermaid
flowchart LR
    B["浏览器"]
    D["外部 DeepSeek"]
    subgraph G["x86_64 StarryOS Guest"]
        GW["Studio Gateway"]
        SS["Semantic Server · SQLite"]
        P["Pilot"]
        W["Skill Worker · SDK"]
        GW <--> SS
        SS --> P
        P <--> W
    end
    subgraph H["Linux 宿主"]
        A["Linux AbilityFramework"]
        M["MuJoCo Runtime · R1 Pro"]
        A <--> M
    end
    B <--> GW
    SS <--> D
    P <--> A
    W <--> M
```

*图 1　网页搬运联调配置。动作沿 Pilot 和能力接口下发，仿真状态用于核实执行结果。*

另一条路径用于 RISC-V 双核 QEMU 上的机制评测。它用周期控制任务和独立视觉任务模拟两类并发负载，测试过期检查及继续控制的能力。第 4、6、7 章标明该实验与网页闭环之间的接口和数据边界。

<a id="sec-4"></a>

## 四、视觉感知流水线

### 4.1 仿真采集与目标定位

MuJoCo 提供场景、传感器和机器人状态。对抓取流程而言，原始 RGB-D 观测需要经目标定位和规划转换为可执行的动作参数。独立 Guest 能力验收中，`CaptureRGBD`、`GetRobotState` 与 `LocateObject` 返回了可核实的结果，`PlanRoute` 生成路由引用。各模块分开验收，使采集、定位、路径规划和机械臂执行的故障能分别定位。 [模块验收][acceptance] · [回执][evidence]

### 4.2 分核实验中的更新与验龄

双核试验给视觉和控制分别分配 CPU 核。视觉侧提供带时效信息的结果。控制侧按自身周期读取结果并计算，提交依赖视觉的动作前检查数据是否过期。视觉停更时，控制仍可记录周期任务和动作判定，超过阈值的结果不能作为该类动作的依据。

逐次检查路径每次进入内核。带时限的缓存路径复用仍具有效力的判定，以降低重复调用次数，遇到过期条件仍执行检查。由此可以同时观察两个问题。视觉故障是否被隔离，要看控制响应和过期拒绝。快路径能节省多少开销，要在相同调度策略下比较。 [双核归档][timing]

<a id="sec-5"></a>

## 五、仿真机器人本体与控制

### 5.1 底盘、机械臂与反馈

底盘承担接近目标和携物导航，双臂从源位置抬升目标箱、在搬运途中保持抓持，并在目标位置释放。MuJoCo 提供物理结果，SDK 用于取得状态和调用机器人接口。独立验收读取了 20 个关节及 3 个传感器，并完成 Hold 检查。 [模块验收][acceptance]

### 5.2 抓取与搬运的状态推进

固定流程依次完成源点导航、抓取、携物导航与放置。验收将技能终态和物理结果配对，抓取阶段看抬升，携物阶段看双手抓持，放置阶段看位置误差和释放。自然语言流程另做一次试验，从模型生成计划、人工审批到四项技能执行均有记录。已固定技能版本为 `semantic-navigation@0.4.7`、`grasp-object@0.4.23` 和 `place-object@0.4.42`。 [回执][evidence]

<a id="sec-6"></a>

## 六、支撑机器人运行的系统能力

### 6.1 启动、根文件系统与应用装配

镜像构建固定 Semantic 发行包与 Guest 依赖，初始化脚本负责启动 Guest 服务。验收先检查基础启动与组件连通，再验证 SQLite 重启后的记录读取、Pilot 的路由恢复以及 SDK 对实际仿真接口的访问。当前原生 AbilityFramework 已观察到七类 worker 运行，五项能力通过调用验证。`GenerateCandidates` 与 `MoveToPosture` 仍缺终态，日志中的 `SYN queue overflow` 是待复核的观测点。 [运行指南][guide] · [模块验收][acceptance]

### 6.2 多核放置、受管调度与设备接口

分核试验通过 CPU 放置减少视觉任务与周期控制在同一核上的争用，用原生 Fair 和 FIFO 分别进行实验。内核的独立受管机制通过 `/dev/embodied` 登记任务画像、周期和预算，并将受管线程接到上游 Deadline 调度能力。Fair/FIFO 表中的结果对应原生策略和检查路径，受管 EDF/CBS 的效果由其专项用例验收。 [基础版本与增量][contrib] · [双核归档][timing]

### 6.3 缓冲与 AI job

具身设备按类别管理缓冲额度，并以对象代次区分已释放与可继续使用的句柄。AI job 软件后端用于独立验证排队、取消和终态等机制，执行时间由软件模型产生。当前 x86_64 网页搬运配置尚未启用 `starry-kernel/embodied`。接入实际控制、感知和规划线程后，才能在相同工作流中评价这些能力的联动效果。 [基础版本与增量][contrib] · [模块验收][acceptance]

<a id="sec-7"></a>

## 七、性能优化

### 7.1 测量方法

周期实验用任务完成时间减去该次作业的计划释放时间，结果以毫秒记录。超过 10 ms 记为超期。实验周期为 20 ms，控制计算负载为 8 ms。拆分计时覆盖唤醒等待、控制计算和过期检查，视觉停更窗口同时记录过期候选及其拒绝次数。网页搬运以步骤终态、物体位移和放置误差核实，模型、审批、规划和仿真耗时须按各自阶段记录。 [双核归档][timing] · [回执][evidence]

### 7.2 功能结果与性能概览

12 月 5 日的固定任务四步完成，目标箱抬升 0.30963038 m，283 个携物样本均确认双手持物，最终释放，放置中心误差 0.00348356 m。独立的自然语言任务经审批后也完成四步。这些回执验证两个具体任务完成情况，稳定成功率还需重复试验。 [回执][evidence]

**表 2　11 月 29 日 RISC-V 双核调优阶段结果**

| 原生策略 | 检查方式 | 响应 P95（ms） | 超期数 / 作业数 | 拒绝数 / 过期候选 | 内核检查次数 |
| --- | --- | ---: | ---: | ---: | ---: |
| Fair | 逐次检查 | 11.80 | 167 / 480 | 119 / 119 | 480 |
| Fair | 带缓存 | 12.01 | 189 / 480 | 166 / 166 | 199 |
| FIFO | 逐次检查 | 9.05 | 0 / 480 | 117 / 117 | 480 |
| FIFO | 带缓存 | 8.90 | 0 / 480 | 140 / 140 | 224 |

### 7.3 从分段测量定位超期

较早的一组 Fair 拆分试验中，240 个控制样本有 105 次超期，93 次在计算结束时已超期，另有 4 次在内核检查调用期间越过截止期。这为延迟归因提供依据。应保留唤醒和计算的测量，再单独统计检查及下发，才能区分调度等待与保护逻辑的开销。 [双核归档][timing]

### 7.4 调度策略与检查优化的各自作用

表 2 中，FIFO 固定时，缓存少执行 256 次内核检查，P95 下降约 0.15 ms，两组均无超期。Fair 固定时，缓存路径少执行调用，但 P95 和超期次数上升。过期候选的数量受视觉更新与控制释放的相位影响，应看每组拒绝比例，不宜直接比较拒绝总数。当前数据支持 FIFO 配置内的缓存开销结论，原生调度策略本身的影响要依靠交叉对照解释。 [双核归档][timing]

### 7.5 Linux、初版桥接与双核方案的正式对照

原版 Linux、历史 RISC-V Host Bridge/Guest Edge Agent、普通双核绑核与带过期检查的双核，应在同一架构和 QEMU 配置、同一核数、场景、计算负载、周期、截止期和预热条件下复测。双核组应固定策略与优先级，依次比较关闭检查、逐次检查和缓存检查。对照表应同时统计 P50、P95、P99、超期数、有效视觉更新频率、过期拒绝及恢复，并单独报告首轮耗时。表 2 保留历史可复核数据，四条路径的统一性能排序待正式复测。

<a id="sec-8"></a>

## 八、场景显示与运行状态观察

浏览器 Studio 通过 Guest Gateway 读取场景和状态，画面由浏览器渲染。验收中成功登录并完整接收 12,039,988 字节的 GLB，场景姿态帧包含 35 个节点。任务联调时，将网页状态与执行回执、MuJoCo 中的对象位置和抓持状态交叉核对，便于区分任务已接收、技能已完成和物体已实际移动。 [模块验收][acceptance] · [回执][evidence]

<a id="sec-9"></a>

## 九、AI 辅助开发与验证

本报告使用 Codex 查找参考资料、整理现有回执与日志、起草并修订文本。文中的性能数据取自团队留存的实测归档。平台中 DeepSeek 属于运行时的语言规划环节，计划经人工审批后再下发，动作终态由执行回执和仿真状态判定。正式提交时按队员实际使用情况补录 AI 工具、作用范围及对应核验材料。 [回执][evidence]

<a id="sec-10"></a>

## 十、队员分工

表 3 依据团队现有分工方案及本轮实施计划填写，协作账号用于追溯，正式姓名按报名信息补录。 [团队分工方案][teamplan] · [实施计划][plan]

**表 3　队员职责与本报告关联内容**

| 成员 | 职责与验证内容 |
| --- | --- |
| hmb | 公共框架、UAPI、混合关键性调度与主分支集成，负责本轮原生平台实施和回归 |
| lcr | 实时共享缓冲、内存配额和 Sensor/Perception 负载，负责缓冲实验及数据正确性验证 |
| xmj | AI job 与软件后端、Semantic 桥接与实验工具，推进双核视觉与控制实验、结果分析和报告整理 |

<a id="sec-11"></a>

## 十一、开发过程与时间线

| 时间或阶段 | 可追溯工作 |
| --- | --- |
| 2026 年 11 月中旬 | 冻结 TGOSKits 基础版本，确定接口、调度、缓冲和 AI job 的分工 |
| 11 月历史桥接阶段 | 接通 Linux 平台与 RISC-V Guest Edge Agent，建立跨 Guest 控制与反馈路径 |
| 11 月 29 日 | 归档视觉停更、释放到完成计时和检查路径优化结果 |
| 12 月 5 日 | 验收 x86_64 Guest 平台模块，完成固定和自然语言两条网页搬运试验 |
| 12 月 20 日 | 团队当前提交节点，按实施计划冻结镜像、场景和证据 |

[基础版本与增量][contrib] · [双核归档][timing] · [回执][evidence] · [实施计划][plan]

<a id="sec-12"></a>

## 十二、可复现性与后续工作

复现网页搬运时，以 `main@c303dec3` 为代码快照，按运行指南准备宿主 MuJoCo 资产、Guest 配置和 QEMU。独立模块复测使用 `layout_smoke` 场景和 seed 7。启动后先查 Studio、Semantic Server、Pilot 与 SDK，再用网页搬运联调配置复跑固定任务。保存技能终态、物体抬升、抓持及释放记录。原生 Ability 和 RISC-V 视觉停更数据各自带上镜像、调度策略和运行配置。 [运行指南][guide] · [模块验收][acceptance]

后续先取得 Guest 原生抓取候选和机械臂运动的稳定终态，再将内核验龄及相关设备接口接入实际线程。完成同环境下 Linux、初始桥接、普通绑核和双核保护配置的对照后，补充有效帧频、超期、恢复及运行开销的数据。正式提交材料应同时指向运行说明、原始回执、性能日志和演示片段。 [实施计划][plan]

本文目录与行文结构参考 Posad 队提交仓库公开的《设计方案（初赛）》，章节内容与数据依据本项目实现和归档。 [Posad《设计方案（初赛）》PDF][posad-pdf]


[main]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/c303dec3ace7629a8919c64d9875c33275d5ac3e
[guide]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/c303dec3ace7629a8919c64d9875c33275d5ac3e/GUIDE.md
[acceptance]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/c303dec3ace7629a8919c64d9875c33275d5ac3e/docs/%E6%A8%A1%E5%9D%97%E6%8E%A5%E5%85%A5%E4%B8%8E%E9%AA%8C%E6%94%B6.md
[evidence]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/c303dec3ace7629a8919c64d9875c33275d5ac3e/docs/evidence/module-acceptance-20261205.json
[contrib]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/c303dec3ace7629a8919c64d9875c33275d5ac3e/docs/%E5%9F%BA%E7%A1%80%E7%89%88%E6%9C%AC%E4%B8%8E%E5%A2%9E%E9%87%8F%E8%B4%A1%E7%8C%AE.md
[upstream]: https://github.com/rcore-os/tgoskits/commit/3686ff71f00072fdf13edc3785c06a790899d47b
[versions]: https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json
[semantic]: https://github.com/insightos-community/Semantic-Framework/tree/7e484225d37ca33651cb48f9789e81b13d32c1f4
[timing]: ../%E5%A4%87%E4%BB%BD/2026-11-29-%E8%A7%86%E8%A7%89%E8%BF%87%E6%9C%9F%E6%A3%80%E6%9F%A5%E8%80%97%E6%97%B6%E4%B8%8E%E4%BC%98%E5%8C%96/timing-summary.json
[teamplan]: ../01-%E6%96%B9%E6%A1%88%E6%96%87%E6%A1%A3/EmbodiedOS_%E4%B8%89%E4%BA%BA%E5%88%86%E5%B7%A5%E4%B8%8E12%E6%9C%8820%E6%97%A5%E5%AE%9E%E6%96%BD%E6%96%B9%E6%A1%88.md
[plan]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/c303dec3ace7629a8919c64d9875c33275d5ac3e/PLAN.md
[posad-pdf]: https://github.com/rcore-os/tgoskits-aios-CSCC2026/blob/e86f75548e7e1fee03be3b0bfd9af4c2bb9f035d/docs/%E8%AE%BE%E8%AE%A1%E6%96%B9%E6%A1%88%EF%BC%88%E5%88%9D%E8%B5%9B%EF%BC%89.pdf
