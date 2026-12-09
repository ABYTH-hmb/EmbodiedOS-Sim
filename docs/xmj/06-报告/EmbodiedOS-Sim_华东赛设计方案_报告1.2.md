# EmbodiedOS-Sim 设计方案

**在 StarryOS 上运行具身应用：从控制任务调度到双臂搬运**

全国大学生计算机系统能力大赛 · 操作系统设计赛 · 华东区域赛
报告 1.2 · 2026 年 12 月 9 日

| 项目 | 内容 |
|---|---|
| 应用任务 | R1 Pro 在 MuJoCo 中导航、抓箱、携物和放置 |
| 操作系统与平台 | StarryOS Guest，Linux 宿主，MuJoCo 仿真环境 |
| 实测依据 | `hmb@100c5c235` 的内核基线与模块回执，`main@ed8853712` 的受管部署与整机验收 |

## 摘要

本项目将机器人控制应用部署到 StarryOS，由 Linux 宿主运行 MuJoCo，独立观测底盘、双臂和箱体的运动。12 月 6 日，在单核、1.5 GiB 的 StarryOS 虚拟机中，受管 Pilot 调用 Guest 内的七项原生 Ability，完成空载接近、双臂抓取、携物导航和放置。箱体中心由 0.3196 m 升至 0.6289 m，携物导航期间的 106 个样本均记录到双侧接触，最终放置平面误差约 1.5 mm。[整机验收记录][main-native]

内核侧以相同负载分别考察周期任务调度、内存配额和加速请求排队。四核 QEMU 中，受管 EDF/CBS 相对普通 Fair 将控制任务的响应时间 P95 降低 75.77%，两组仍各有 120/120 次超期。软件加速队列按关键级和截止时间选取等待中的请求后，高关键请求响应由 779.56 ms 降至 526.37 ms，满足该请求的 700 ms 截止时间。[内核测试基线][base]

## 目录

[一、引言](#intro) · [二、基础版本与增量贡献](#base) · [三、系统总览](#system)
[四、视觉感知](#vision) · [五、机器人本体与控制](#control) · [六、支撑机器人运行的系统能力](#os)
[七、性能优化](#performance) · [八、面向操作者的场景显示](#studio) · [九、自然语言任务验证](#workflow)

<a id="intro"></a>

## 一、引言

搬运任务从接收指令开始，以箱体由目标托盘承载、双爪释放结束。验收同时保留两条证据：Guest 端的任务号与执行终态，以及 MuJoCo 端独立读取的箱体高度、接触状态和落点。一次早期抓取中，接近轨迹和闭合动作均已完成，预抬升检查仍发现左钩接触不足，返回 `LOAD_NOT_STABLE` 并中止该轮抓取。这个样本说明了为何必须把物理状态列为完成条件。[抓取阻塞与复验][main-test]

<a id="base"></a>

## 二、基础版本与增量贡献

12 月 5 日的独立验收先验证应用能否跨系统驱动机器人。该轮抓放由 StarryOS 承载 Studio 网关、Server、Pilot 和 Skill，Linux 承载 AbilityFramework 与 MuJoCo；四步技能均完成，放置误差为 3.48 mm。同日单独启动 Guest 原生 AbilityFramework 时，七项能力均有心跳，五项调用取得成功回执，抓取规划和机械臂任务未确认终态。[12 月 5 日回执][receipts] [模块验收说明][hmb-test]

12 月 6 日的受管部署把 AbilityFramework 也纳入 Guest 内的实际执行链。Server 启动机器人实例，Pilot 通过 Guest 回环地址调用能力服务，宿主继续提供物理观测。表 1 给出这次完整搬运的结果。两轮的部署和任务执行号不同，放置误差分别归属各自的场景。[受管部署记录][main-test]

<a id="system"></a>

## 三、系统总览

操作者通过 Studio 提交任务。Server 管理设备与任务，Pilot 在 Guest 内驱动 Skill；导航、抓取和放置 Skill 再调用 AbilityFramework。MuJoCo 接收底盘与关节命令，提供场景图像、机器人状态和接触反馈。12 月 6 日，Server 从提交场景启动到对外报告受管实例就绪约用 217 s，其中等待机器人就绪约 131 s。就绪时七项 Ability 均在运行，三个 Skill 已安装启用；经 Studio 提交的 `GetRobotState` 返回成功及机器人状态观测。[受管实例验收][managed]

<a id="vision"></a>

## 四、视觉感知

12 月 5 日的原生能力复测分别调用 `CaptureRGBD` 和 `LocateObject`，两项均取得成功回执。Guest 内的 R1 Pro SDK 还读到了 20 个关节和 3 项传感器，并收到同一场景的 Hold 回执。12 月 6 日整机搬运中，部分可选相机取证遇到首帧超时，任务完成时的 `CaptureRGBD` 成功；搬运过程的抬升、持物和放置由独立的 MuJoCo 快照核实。[原生能力回执][receipts] [整机取证说明][main-native]

<a id="control"></a>

## 五、机器人本体与控制

**表 1　固定参数搬运的分步验收（main，12 月 6 日）**

| 阶段 | MuJoCo 观测与执行结果 |
|---|---|
| 空载接近 | 底盘到达抓取工位，位置误差 0.0100 m。 |
| 双臂抓取与抬升 | 双侧钩和夹爪均接触。箱体中心从 0.3196 m 升至 0.6289 m，超过 0.08 m 的抬升门槛。 |
| 携物导航 | 箱体随底盘移动约 1.19 m；106 个导航期间的样本均保持双侧接触，到站误差在 0.03 m 容差内。 |
| 放置与恢复姿态 | 箱体落在 B 托盘第一行第一列，平面误差约 1.5 mm。双爪释放，托盘持续承载 1000 ms，机器人恢复行走姿态。 |

四项 Skill 在同一场景代次返回 `completed`。试验使用 `layout_smoke`、随机种子 7 和单核 WHPX Guest。复核时可以按原表中的四个执行号，将各步终态与对应物理观测配对。[逐步执行号与物理回执][main-native]

<a id="os"></a>

## 六、支撑机器人运行的系统能力

**（一）持久化与任务状态读取。** 平台重启后，Server 可从同一磁盘读回项目。一次原生导航中，MuJoCo 已完成动作，而 Pilot 等待状态查询时超时。仓库随后用首次查询返回 HTTP 504 的场景做回归，确认动作只下发一次，Pilot 按原任务号重试后取得终态。[模块验收][hmb-test] [状态查询回归][main-test]

**（二）控制资源隔离。** 在相同条件下连续申请四块 1 MiB 的 Sensor 内存，普通 `malloc` 接受了全部申请，越过设定的逻辑预算。受管 Buffer 接受前三次，第四次返回配额错误 `EDQUOT`，高关键任务仍可使用预留空间。调度模式与 Buffer、Accel 的联动另有 11 月 23 日通过记录，仓库标明精简后尚待回归。[内核测试基线][base]

<a id="performance"></a>

## 七、性能优化

**（一）周期控制任务。** 11 月 25 日的调度微基准在同一台四核 QEMU Guest 中运行，两组采用相同的八个背景线程。控制任务每 20 ms 释放一次，每次消耗 8 ms 线程 CPU 时间，截止时间为释放后 10 ms。每组四轮，每轮 30 个任务。普通组沿用 Fair，受管组经设备注册切换至 EDF/CBS。响应时间从计划释放计到计算完成，唤醒抖动从计划释放计到实际开始。[负载与计时代码][sched] [实测汇总][base]

**表 2　受管 EDF/CBS 相对同一 Guest 内 Fair 的对照**

| 指标 | 实测结果 |
|---|---|
| 释放至完成，P95 | 降低 75.77% |
| 释放至完成，P99 | 降低 76.38% |
| 唤醒抖动，P99 | 降低 84.03% |
| 超过 10 ms 的任务数 | Fair 为 120/120，EDF/CBS 为 120/120 |

这组试验观察到了尾延迟收敛，同时保留了全部超期样本。仓库基线以百分比公布三个分位数的改善，表中沿用这一口径。[原始指标定义与结果][base]

**（二）加速请求排队。** 此处的 FIFO 指单槽软件加速后端按请求到达顺序服务。普通请求 BE 先占槽 500 ms，随后依次到达 250 ms 的 SC 请求和 20 ms 的高关键 HC 请求。受管队列让正在执行的 BE 完成，再优先服务等待中的 HC。[加速队列实测][base]

**表 3　高关键请求的完成顺序与响应时间**

| 策略 | 完成顺序 | HC 响应 | HC 的 700 ms 期限 |
|---|---|---:|---|
| FIFO 队列 | BE → SC → HC | 779.56 ms | 超期 |
| 关键级与截止时间队列 | BE → HC → SC | 526.37 ms | 按期 |

HC 响应时间下降 32.48%，SC 响应增加约 3.64%。该结果量化了同一软件后端上调整等待顺序的收益和代价。[加速队列实测][base]

**（三）机械臂运动学初始化。** 在单核、1.5 GiB Guest 上重放同一双臂目标，两次均保留 640 MiB 测试内存。规划器由加载碰撞及显示几何改为仅加载规划所需的碰撞几何后，初始化约从 19 s 降至 9 s。两次的 29 个模型位置维度、38 个碰撞几何、626 个碰撞对一致，预计轨迹时长均为 3.120 s。[运动学对照与物理复验][main-test]

<a id="studio"></a>

## 八、面向操作者的场景显示

Studio 的验收同时检查静态模型和持续更新的位姿。Windows Chrome 在 WHPX 和纯软件模拟两种 StarryOS 环境中均能登录、进入现场、加载 12,039,988 字节的 GLB，并持续渲染 35 个节点的位姿。该记录验证了模型传输和页面状态更新，搬运是否完成则由第五章的物理观测判定。[Studio 实测记录][hmb-test]

<a id="workflow"></a>

## 九、自然语言任务验证

12 月 5 日的独立样本中，含糊输入先触发澄清。操作者修订工作位姿并批准第二版计划后，工作流完成空载导航、抓取、携物导航和放置四步。MuJoCo 记录双爪释放，蓝箱在 B 托盘第一行第一列持续稳定约 10.47 s；回执中保存了工作流号及四步各自的执行号。该轮采用 Linux AbilityFramework，第五章的 Guest 原生四步搬运是次日另一场验收。[工作流与物理回执][receipts] [验收条件][hmb-test]

[base]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/docs/runtime-baseline.md
[sched]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/source/tgoskits/test-suit/starryos/qemu/system/embodied-sched/src/main.c
[receipts]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/docs/evidence/module-acceptance-20261205.json
[hmb-test]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/docs/模块接入与验收.md
[main-test]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md
[managed]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md#managed-deployment-acceptance-20261206
[main-native]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md#native-transport-acceptance-20261206
