> 本文件保留早期阶段记录。当前参赛文档请查阅 [OS 应用开发赛道设计文档 V5.0](../docs/设计方案（初赛）.md)。

# 面向具身智能仿真的 StarryOS 设计与优化

> EmbodiedOS-Sim · 华东区域赛 · 操作系统内核赛道 · 2026 年 12 月

## 摘要

本文研究如何将语义机器人平台迁入 StarryOS，并在 MuJoCo 中验证从自然语言到物理动作的执行链。Studio 接收指令，Semantic Server 的 Leader 调用 DeepSeek 生成版本化计划，经用户审批后由 Workflow 与 Robot Agent 分派给 Pilot，依次执行已有的导航、抓取和放置 Skill。Linux 能力后端的网页联调完成四步搬运，蓝箱在目标槽稳定 10.47 秒；x86_64 StarryOS Guest 的原生能力后端另行完成固定参数搬运，落点误差约 1.5 毫米。系统侧实现了 RISC-V 动作桥接与常驻快路径、视觉帧龄许可，以及基于上游 EDF/CBS 的受管调度、分类缓冲和 AI job 软件作业仲裁。独立对照中，受管调度缩短了响应尾延迟，两组仍各有 120/120 个控制作业超期。

## 目录

- [一、引言](#一引言)
- [二、基础版本与增量贡献](#二基础版本与增量贡献)
- [三、系统总览](#三系统总览)
- [四、视觉感知流水线](#四视觉感知流水线)
- [五、机器人本体与控制](#五机器人本体与控制)
- [六、支撑机器人运行的系统能力](#六支撑机器人运行的系统能力)
- [七、性能优化](#七性能优化)
- [八、面向机器人仿真的图形与显示支持](#八面向机器人仿真的图形与显示支持)
- [九、面向 AIOS 的 AI 辅助开发方法](#九面向-aios-的-ai-辅助开发方法)
- [十、队员分工](#十队员分工)
- [十一、开发过程与时间线](#十一开发过程与时间线)
- [十二、可复现性与后续工作](#十二可复现性与后续工作)

## 一、引言

机器人接到“把蓝箱放进 B 托盘”的指令后，网页可能很快返回任务编号，物理世界却还没有变化。验证一次移植，既要查清指令在哪个系统计算，也要看到底盘到位、箱体抬升和松爪后的稳定。团队先对一个位移量已知的基础动作建立 Linux 对照，再把完整的固定参数搬运拆成四次技能调用。对于需要比较毫秒级响应的内核机制，则采用专门的周期任务和队列负载，以免把网络等待、人工审批和物理步进混进同一个数字。

![基础动作早期均值与交错五轮均值](../docs/figures/optimization-journey-light.png)

*图 1　两批 50 毫米底盘实验。早期汇总比较桥接改造前后，交错五轮单独比较优化桥接与 Linux 直连。[主线原图](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/figures/optimization-journey-light.png)*

从图 1 可以读出两层结论。初版与常驻快路径可以在早期汇总内比较；交错五轮则给出后来那一轮 Linux 和桥接在同一动作上的差距。没有在交错五轮里重新测试的初版，不能补进第二轮计算三方加速比。

## 二、基础版本与增量贡献

| 层次 | 复用的基础 | 本项目实现 |
|---|---|---|
| 任务编排 | Semantic 0.1.4 的 Studio、Leader、计划审批、Workflow、Pilot 和三个 Robot Skill | 在 StarryOS 装配平台、配置模型转发、接通 Gateway 与受管 Pilot，用工作流和物理回执验证自然语言编排 |
| 能力执行 | R1 Pro Robot Bundle 的 AbilityFramework、worker、SDK 与 MuJoCo 场景 | 兼容 Ability 启动、状态读取和运动规划；把原生能力端点部署到 Guest 并验证固定参数四步 |
| 动作桥接 | 原平台 Robot Command 接口及 R1 Pro 场景 | 增加 RISC-V Edge Agent 与 Host/Guest 协议、常驻快路径、双核感知控制和动作前的帧龄许可 |
| 内核资源 | TGOSKits `dev@3686ff71` 的 StarryOS 与 Deadline/CBS | 增加具身设备 ABI、受管任务画像和准入、分类缓冲与 HC 预留，以及 AI job 软件执行槽仲裁 |

版本链由早期桥接发展到应用和能力进程的 Guest 部署，内核资源机制则用独立匹配负载做对照。基础版本、改动位置、提交和实测边界见[基础版本与增量贡献](../docs/基础版本与增量贡献.md)。

## 三、系统总览

图 2 给出浏览器、StarryOS Guest 用户态、Linux 仿真侧与云端模型之间的调用关系。浏览器在 Studio 对话和审批；Guest 里的 Gateway 将同源 API 与 WebSocket 转发给 Semantic Server，并为 Pilot 提供 `/ws/pilot`。Server 还代理 MuJoCo 的场景、GLB 和位姿数据，供 Studio 显示。

**从计划到动作。** Server/Leader 汇集当前场景上下文，经 Guest Nginx 访问 DeepSeek，形成可修订、可审批的计划。批准后，Workflow 调度由 Robot Agent 将步骤分派给 Pilot。Pilot 启动相应的 Python Skill worker；Skill 生成 Action，Pilot 把 Action 路由给选定的 AbilityFramework，能力 worker 通过 SDK 访问 MuJoCo。Pilot 保存执行号、状态与回执，结果经 Server 回到 Studio。

![原生平台的模块与部署边界](../docs/figures/00-overview.png)

*图 2　主线模块关系。实线为网页演示所用的 Linux 能力后端，虚线为 Guest 原生能力接入。图内原生验收备注记录较早的模块状态，12 月 6 日固定参数搬运已另行完成。[主线原图](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/figures/module-architecture/00-overview.png)*

**两条能力路由。** 12 月 5 日，实线对应 Guest Pilot 调用 Linux AbilityFramework 的网页搬运。12 月 6 日，原生路由通过 Guest 回环地址访问 Guest AbilityFramework 和 R1 Pro SDK，MuJoCo 仍由 Linux 一侧运行。原生固定参数验收与早期 RISC-V 桥接使用不同入口。[12 月 5 日 Workflow 原始摘要](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/evidence/module-acceptance-20261205.json) · [12 月 6 日原生回执](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md#native-transport-acceptance-20261206)

| 观测 | 用途 |
|---|---|
| 项目、设备与执行号 | 确认哪台机器人接到了哪条命令，断线后按同一编号查询 |
| 场景实例与代次 | 防止把场景重置前的位姿用作本轮终态 |
| 夹具接触、箱体位姿和托盘承载 | 交叉验证技能返回的成功状态 |

![早期桥接中 Host、Guest 与 MuJoCo 的部署](../docs/figures/sys-overview.png)

*图 3　早期 RISC-V 桥接部署。Guest 生成分段决策，由 Host 执行 Robot Command。[主线原图](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/figures/sys-overview.png)*

## 四、视觉感知流水线

[4.1 场景相机与输入校验](sections/vision-camera.md)

[4.2 采样与传输](sections/vision-sampling.md)

[4.3 颜色匹配与方向计算](sections/vision-target.md)

[4.4 帧龄与内核许可](sections/vision-freshness.md)

[4.5 视觉反馈与物理取证](sections/vision-feedback.md)

## 五、机器人本体与控制

![技能执行与物理验收流程](../docs/figures/08-robot-skills.png)

*图 5　导航、抓取与放置技能之间的衔接。[主线原图](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/figures/module-architecture/08-robot-skills.png)*

[5.1 底盘与导航](sections/body-chassis.md)

[5.2 双臂抓取与举升](sections/body-arm.md)

[5.3 搬运状态与终态](sections/body-fsm.md)

## 六、支撑机器人运行的系统能力

[6.1 启动与持久存储](sections/support-boot.md)

[6.2 画像、预算与混合关键性](sections/support-sched.md)

[6.3 分类缓冲与对象生命周期](sections/support-buffer.md)

[6.4 软件执行槽与线程诊断](sections/support-accel.md)

## 七、性能优化

### 7.1 剖析方法与测量工具

底盘实验自指令提交计至任务终态和物理位姿稳定；镜像准备、QEMU 启动和人工审批另计。调度实验记录计划释放 r、忙算开始 s、计算完成 f；响应为 f − r，启动抖动为 s − r，f 超过 r 加相对截止期时计一次超期。每组 4 轮 × 30 个作业、8 个背景线程、20 毫秒周期、8 毫秒线程计算量、10 毫秒期限。Fair 在同一 StarryOS Guest 内检查 `SCHED_OTHER`。[计时代码](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/source/tgoskits/test-suit/starryos/qemu/system/embodied-sched/src/main.c)

![周期作业的三个取时点](../docs/figures/job-response-clock.png)

*图 9　r、s、f 来自[调度用例](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/source/tgoskits/test-suit/starryos/qemu/system/embodied-sched/src/main.c)。示意线只表示事件顺序，不能从线段长度反推一次具体作业的唤醒耗时。*

### 7.2 性能概览

| 测量项 | 普通组 | 优化组 | 解释 |
|---|---:|---:|---|
| 11 月 24 日底盘动作平均耗时 | Linux 直连 4.471 s | 快路径桥接 5.616 s | 各 5/5 成功，桥接仍多用 1.145 s |
| 11 月 28 日控制响应 P95 | 409.71 ms | 312.74 ms | 同一 Guest 内的 Fair 与 EDF/CBS |
| 11 月 28 日启动抖动 P99 | 399.70 ms | 301.48 ms | 两组控制作业仍各有 120 次超期 |
| 11 月 28 日软件高关键作业响应 | 799.39 ms | 519.10 ms | FIFO 错过 700 ms 期限，受管队列按期 |

![四核 QEMU 调度实验的响应与启动抖动](../docs/figures/scheduling.png)

*图 10　11 月 28 日复测的绝对时延。11 月 25 日的相对改善来自另一轮，见[对比分析](../docs/与类似项目对比分析.md)。[主线原图](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/figures/scheduling.png)*

11 月 28 日 P95 缩短 96.97 毫秒，这是同轮两个 P95 的差值。它没有将响应拆成“队列耗时”和“计算耗时”；两个分位数也未必对应同一个作业。要继续归因，必须读同一作业的一组时间戳。

### 7.3 用户态优化

初版 Pilot 为每个基础动作启动 Worker；常驻适配器直接调用 Bridge，确认成功终态后回传，失败和取消仍进入 Hold。早期桥接均值从 9.595 秒降到 4.420 秒。运动规划的另一项对照只改变初始化的几何对象：两侧均为 1.5 GiB 单核 Guest、保留 640 MiB 测试内存，首次初始化约从 19 秒降到 9 秒。两侧均有 38 个碰撞几何和 626 个碰撞对，预计轨迹时长同为 3.120 秒。[运动学复测](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md)

### 7.4 内核侧的优化支撑

11 月 25 日尾部响应 P95、P99 分别降低 75.77%、76.38%，启动抖动 P99 降低 84.03%，但两组都超期 120/120。独立队列实验先让 BE 占槽 500 ms，再依次排入 250 ms 的 SC 和 20 ms 的 HC。受管队列在 BE 完成后先取 HC，其响应由 779.56 ms 降至 526.37 ms，SC 的响应增加约 3.64%。高关键任务的收益取决于等待队列中已有工作，已占槽任务仍会执行完。[三项内核对照](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/docs/runtime-baseline.md)

![两次运行中软件高关键作业的响应与截止期](../docs/figures/hc-response-deadline.png)

*图 11　按日期成对读取，虚线为两轮高关键软件作业的 700 毫秒期限。11 月 25 日的值取自[内核基线](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/docs/runtime-baseline.md)，11 月 28 日取自[主线对比分析](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/与类似项目对比分析.md)。图中没有控制线程数据。*

## 八、面向机器人仿真的图形与显示支持

[Studio 网页、模型与位姿流](sections/studio-display.md)

## 九、面向 AIOS 的 AI 辅助开发方法

图 13 从 Studio 对话开始。用户输入搬运指令后，Leader 将项目、机器人和场景上下文送入计划过程；Guest Nginx 经 HTTPS 调用 DeepSeek。物体或工位指代含糊时，通过对话补齐参数，Server 将修订后的任务、目标位置和执行次序保存为新版本。用户在 Studio 审阅并批准该版本之后，Workflow 与 Robot Agent 分派任务给 Pilot。

![Studio 对话到计划审批和 Workflow 调度](../docs/figures/09-deepseek-workflow.png)

*图 13　自然语言、版本化计划与审批。Workflow 的 Robot Agent 将任务分派给 Pilot，执行结果经 Pilot 与 Server 回到 Studio。[主线图 09](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/figures/module-architecture/09-deepseek-workflow.png)*

12 月 5 日的同一 Workflow 依次完成 `semantic-navigation`（空载导航）、`grasp-object`（抓取）、`semantic-navigation`（携物导航）、`place-object`（放置）。三种预装 Skill 组成四步：Worker 生成 Action，Pilot 关联每次 Execution 并读回状态。通过场景代次查验松爪和箱体落位，记录目标槽稳定 10.47 秒。该轮能力后端位于 Linux；Guest 原生后端已另行完成固定参数搬运，同一语言 Workflow 在原生后端待复验。[12 月 5 日 Workflow 原始摘要](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/evidence/module-acceptance-20261205.json) · [12 月 6 日原生回执](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md#native-transport-acceptance-20261206)

开发阶段用 Codex 辅助查源码、读日志与整理文档。曾将“服务器接受请求”当作两条动作路径共有的终点；核对 API 与执行记录后，团队改用物理位姿稳定作为共同终点。运行阶段的 DeepSeek 负责从自然语言编排已安装的 Skill。12 月 5 日的搬运样本先澄清指代并修改工作位姿，再由用户批准第二版计划。[AI 使用说明](../docs/AI使用说明.md) · [验收摘要](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/evidence/module-acceptance-20261205.json)

材料核对按模型 Trace、审批版本、Workflow、Skill Execution 及场景观测顺序追溯。调度结果同样保留负载、尾延迟和超期次数。

![放置成功如何按同一执行号取证](../docs/figures/placement-evidence-path.png)

*图 14　12 月 6 日原生固定输入放置的独立取证路径，沿执行号核验目标槽位、松爪和承载稳定。[原生放置回执](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md#native-transport-acceptance-20261206)*

## 十、队员分工

| 成员 | 工作 |
|---|---|
| hmb | StarryOS 调度与内核集成、原生平台接入和逐模块验收 |
| lcr | Host Bridge、仿真接入、传感与动作转换、故障验证 |
| xmj | Semantic 部署、AI job 软件作业机制、双核控制与过期视觉拦截实验、实验分析与参赛材料 |

## 十一、开发过程与时间线

| 时间（2026 年） | 进度 |
|---|---|
| 11 月 15—23 日 | 冻结内核基线，打通桥接，复用准备镜像，接入受管调度 |
| 11 月 24—28 日 | 交错测试基础动作；归档两轮独立内核策略对照 |
| 12 月 5 日 | 验证 Studio、SDK 与 Ability 调用，Linux 能力后端完成固定输入及自然语言搬运 |
| 12 月 6 日 | 原生 Guest 完成固定输入四步搬运，另行验证 Server 自动启动受管实例 |
| 12 月 7 日 | 独立 RISC-V 桥接、视觉许可与 Guest 诊断合入主线 |

## 十二、可复现性与后续工作

本报告对应 `main@ed8853712`、`hmb@100c5c235`。两分支共享的提交只计一次实验。运行原生任务须固定场景、种子、Guest 配置和能力端点，另存四个技能执行号；运行内核对照须保留每组样本、释放时刻、完成时刻及截止期。仓库提供验收摘要与原始日志定位，部分完整回执保存在原测试机。命令见[快速运行手册](../docs/快速运行手册.md)。

后续验收首先在 Guest 原生 AbilityFramework 上复验同一自然语言 Skill 编排流程，再以相同负载重复定位控制超期；视觉故障对照还要按请求号对应帧龄、内核拒绝与物理动作。以上事项分别影响任务覆盖面、时效性和控制安全，需要各自的证据。
