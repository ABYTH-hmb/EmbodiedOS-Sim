# 面向具身智能仿真的 StarryOS 设计与优化

> EmbodiedOS-Sim · 华东区域赛 · 操作系统内核赛道 · 2026 年 12 月

## 摘要

本项目在 MuJoCo 中仿真 R1 Pro 双臂移动机器人，并把控制软件逐步接入 QEMU 内的 StarryOS。早期桥接在 RISC-V Guest 内计算分段动作，原生移植进一步把 Server、Pilot 和技能执行进程放入 x86_64 Guest，Linux 宿主持有 MuJoCo 场景。固定参数的单核原生样本中，机器人连续完成接近、抓取、携物与放置，箱体落点距指定槽位中心约 1.5 毫米。资源管理实验独立比较调度、缓冲和软件队列；受管策略缩短了控制尾延迟，10 毫秒期限仍有违约。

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

| 部分 | 上游已有 | 本队新增或接入 |
|---|---|---|
| 系统内核 | TGOSKits 的 StarryOS 与 Deadline/CBS | 关键性画像、预算准入、作业计账、缓冲类别与预留、软件任务队列 |
| 机器人平台 | Semantic 的 Server、Studio、Pilot、R1 Pro SDK 和 Skill | 桥接协议与常驻快路径；在原生 Guest 装配发行包、启动实例和核验技能 |
| 物理世界 | MuJoCo 场景、动力学和夹具接触 | 按场景代次与执行号关联命令、技能终态和独立物理观测 |

内核冻结于 `dev@3686ff71`，早期 Pilot 补丁基于 `6ade97fb`。原生部署采用 0.1.4 固定发行包。两个阶段的软件组合不同，具体提交见[基础版本与增量贡献](../docs/基础版本与增量贡献.md)。

## 三、系统总览

原生配置从浏览器进入 Studio Gateway，Server 启动受管实例并向 Pilot 发起调用。七项 Ability 运行在 Guest 内，通过 SDK 访问宿主上的 MuJoCo。桥接版只把动作决策送入 RISC-V Guest，具体调用 Robot Command 的仍是 Host。12 月 5 日网页联调使用第三种组合：Server、Pilot 和 Skill 在 Guest，Ability 后端位于 Linux。

![原生平台的模块与部署边界](../docs/figures/00-overview.png)

*图 2　平台模块关系。判断一轮搬运是否为原生执行，应查看该轮 Pilot 配置的能力端点。[主线原图](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/figures/module-architecture/00-overview.png)*

| 观测 | 用途 |
|---|---|
| 项目、设备与执行号 | 确认哪台机器人接到了哪条命令，断线后按同一编号查询 |
| 场景实例与代次 | 防止把场景重置前的位姿用作本轮终态 |
| 夹具接触、箱体位姿和托盘承载 | 交叉验证技能返回的成功状态 |

![早期桥接中 Host、Guest 与 MuJoCo 的部署](../docs/figures/sys-overview.png)

*图 3　早期桥接部署。与图 2 的原生能力配置分别验收。[主线原图](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/figures/sys-overview.png)*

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

**自然语言如何编排 Skill。** 用户在 Studio 描述任务，DeepSeek 结合当前机器人、物体与目标槽位生成有序的 Skill 调用计划。指代不清时先澄清，用户审批后由 Pilot 逐项执行已有 Skill，Skill 调用对应的 AbilityFramework。12 月 5 日的同一个 Workflow 依次完成三种 Skill 的四次调用：`semantic-navigation`（空载接近）→ `grasp-object`（抓取）→ `semantic-navigation`（携物导航）→ `place-object`（放置）。该次使用 Linux AbilityFramework，MuJoCo 记录箱体在目标槽稳定 10.47 秒。12 月 6 日另行验证了 Guest 原生 AbilityFramework 下的固定参数搬运；同一编排流程在该后端的复验待补。[四步 Workflow 回执](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/evidence/module-acceptance-20261205.json)

开发阶段用 Codex 辅助查源码、读日志与整理文档。曾将“服务器接受请求”当作两条动作路径共有的终点；核对 API 与执行记录后，团队改用物理位姿稳定作为共同终点。运行阶段的 DeepSeek 负责从自然语言编排已安装的 Skill。12 月 5 日的搬运样本先澄清指代并修改工作位姿，再由用户批准第二版计划。[AI 使用说明](../docs/AI使用说明.md) · [验收摘要](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/evidence/module-acceptance-20261205.json)

一次可复查的自然语言样本中，先按工作流检索四个技能执行，再按场景代次查放置后是否松爪；这样就算遗漏一次用户追问，也不会把语言计划的完成错写成物理动作已完成。采用同一办法整理调度报告时，给出超期次数和统计口径与给出改善百分比同样重要。

![放置成功如何按同一执行号取证](../docs/figures/placement-evidence-path.png)

*图 13　复核 12 月 6 日原生放置的路径。12 月 5 日的自然语言样本使用另一套能力后端，不能拼接进这个执行号。[原生放置回执](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md#native-transport-acceptance-20261206)*

## 十、队员分工

| 成员 | 工作 |
|---|---|
| hmb | StarryOS 调度与内核集成、原生平台接入和逐模块验收 |
| lcr | Host Bridge、仿真接入、传感与动作转换、故障验证 |
| xmj | Semantic 部署、AI 作业机制、实验分析与参赛材料 |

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
