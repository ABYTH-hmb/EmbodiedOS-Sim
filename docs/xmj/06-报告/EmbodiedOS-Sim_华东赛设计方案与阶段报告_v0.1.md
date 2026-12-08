# EmbodiedOS-Sim：面向具身智能的 StarryOS 仿真闭环与实时控制

> 华东区域赛设计方案与阶段报告 · v0.1 · 2026 年 12 月 6 日

| 项目 | 内容 |
| --- | --- |
| 作品名称 | EmbodiedOS-Sim |
| 目标平台 | x86_64 QEMU StarryOS Guest，Linux 宿主运行 MuJoCo |
| 演示场景 | R1 Pro 机器人在 MuJoCo 中完成目标箱抓取和搬运 |
| 参赛信息 | 队伍名称、正式赛题编号、成员和指导教师待按报名信息填写 |
| 本文代码基线 | `origin/main@c303dec3` 与 `origin/hmb@05832ab5` 的 Git 文件树一致 |

本项目在 StarryOS Guest 内运行 Studio Gateway、Semantic Server、Pilot 和 Skill Worker，使浏览器提交的任务能够驱动 MuJoCo 中的 R1 Pro 机器人，并返回动作状态和场景反馈。已验收的网页搬运路径由 Guest Pilot 调用 Linux AbilityFramework。12 月 5 日的固定工作流完成 4 个步骤，目标箱抬升约 0.310 m，放置中心误差约 3.48 mm。团队同时在独立的 RISC-V 双核实验中，将视觉与周期控制分配到不同 CPU 核，验证了视觉停更时的过期指令拦截，并用任务释放到完成的毫秒数评估内核检查的开销。两组数据分别证明平台的闭环能力和内核机制在指定负载下的行为。 [模块验收记录][acceptance] · [代码快照][main]

## 1. 提交材料

| 材料 | 当前材料与用途 |
| --- | --- |
| 设计方案与阶段报告 | 本文 v0.1，记录目标、系统路径、系统增量和证据 |
| 项目源代码 | `EmbodiedOS-Sim`，包含 Guest 装配、宿主脚本、兼容补丁和内核代码。[代码快照][main] |
| 构建与运行 | 锁定版本、资产位置、联调配置和验收步骤。[运行指南][guide] |
| 功能与性能记录 | 12 月 5 日模块验收回执，11 月 29 日过期检查拆分计时归档。[模块回执][evidence] · [双核日志][timing] |
| 演示视频与汇报材料 | 正式提交版待补齐固定搬运、自然语言工作流和视觉停更实验的对应证据入口 |

## 2. 基础版本与设计目标

| 部分 | 来源或版本 | 项目中的用途 |
| --- | --- | --- |
| 操作系统 | TGOSKits 上游 `dev@3686ff71` | 复用 StarryOS、QEMU 装配基础和原生 Deadline/EDF/CBS 等内核能力。[上游冻结点][upstream] |
| 具身软件平台 | Semantic 发行版 `0.1.4`，框架源码固定于 `7e484225` | 复用 Studio、Pilot、技能、Robot Bundle 和 SDK，适配 StarryOS Guest 中的安装与启动。[版本清单][versions] · [框架源码][semantic] |
| 机器人仿真 | MuJoCo Runtime，R1 Pro，独立模块复测使用 `layout_smoke` 与 seed 7 | 在宿主计算物理过程，提供场景、关节状态和传感器反馈。[运行指南][guide] |
| 自然语言规划 | 外部 DeepSeek 服务 | 生成待人工审批的计划。审批后仍由 Pilot 和技能路径执行。[模块验收记录][acceptance] |

作品有两个可分别验收的目标。第一，让 StarryOS Guest 承载具身应用的任务入口、语义服务、执行管理与技能，并用目标物体的位移和放置误差核实物理结果。第二，在周期控制与视觉负载并存时，测量 CPU 分工和视觉结果验龄对控制延迟、超期及动作放行的影响。网页工作流用步骤终态和仿真状态验收，周期实时实验用同负载下的释放到完成时间及截止期统计验收。

## 3. 总体设计与完成情况

### 3.1 当前网页闭环

```mermaid
flowchart LR
    UI["浏览器 · Studio"]
    LLM["外部 DeepSeek"]
    subgraph Guest["x86_64 StarryOS Guest"]
        GW["Studio Gateway"]
        SS["Semantic Server + SQLite"]
        P["Pilot"]
        W["Skill Worker + SDK"]
        GW --> SS
        SS --> P
        P <--> W
    end
    subgraph Host["Linux 宿主"]
        AF["Linux AbilityFramework"]
        SIM["MuJoCo Runtime · R1 Pro"]
        AF <--> SIM
    end
    UI <--> GW
    SS <--> LLM
    P <--> AF
    W <--> SIM
```

浏览器发起任务后，Guest 中的 Semantic Server 保存任务和执行记录，由 Pilot 协调技能步骤。在已验收的固定搬运配置中，Linux AbilityFramework 提供机器人能力，MuJoCo 执行动作并返回关节与物体状态。自然语言入口先生成计划，用户审核版本后再下发。固定技能版本为 `semantic-navigation@0.4.7`、`grasp-object@0.4.23` 和 `place-object@0.4.42`。 [运行指南][guide] · [模块验收记录][acceptance]

### 3.2 阶段验收

| 功能 | 状态 | 已有证据 |
| --- | --- | --- |
| Guest 镜像、Studio 和场景显示 | 已验证 | 浏览器登录，完整接收 12,039,988 字节的 GLB，显示 35 个节点 |
| Semantic Server 和 SQLite | 已验证 | 服务重启后读回已持久化的数据 |
| Pilot、SDK 与机器人状态 | 已验证 | SDK 读到 20 个关节与 3 个传感器，并完成 Hold 检查。独立 Pilot 重连后重新取得路由 |
| 固定任务网页搬运 | 已验证 | Guest Pilot 调用 Linux AbilityFramework，实测 4 步完成 |
| 自然语言到实际搬运 | 已验证一次 | DeepSeek 生成计划，人工审批修订版本，工作流 4 步完成 |
| Guest 原生 AbilityFramework | 部分验证 | 七类 worker 显示 Running，五项能力获得有效结果。候选抓取和移动至姿态仍缺终态 |
| RISC-V 双核视觉过期保护 | 独立实验已验证 | 在视觉停更负载下记录控制响应和过期拒绝，证据在 `5.2 |

原生 AbilityFramework 已获得有效结果的能力是 `CaptureRGBD`、`GetRobotState`、`LocateObject`、`PlanRoute` 和 `SetOpening`。`GenerateCandidates`、`MoveToPosture` 在目前记录中仍未完成终态验证。日志观察到 `SYN queue overflow`，根因待独立复测。 [模块验收记录][acceptance] · [机器可读回执][evidence]

## 4. 工作增量

| 增量 | 实现与作用 | 证据 |
| --- | --- | --- |
| StarryOS Guest 装配与兼容适配 | 固定平台版本，装配 Guest 根文件系统和运行依赖，启动 Studio、Semantic Server、Pilot 和技能服务，提供模块验证入口 | `platform/guest/`、`scripts/democtl.sh`。[代码快照][main] |
| 具身任务闭环与验收 | 打通网页、语义服务、Guest Pilot、执行能力和宿主仿真之间的反馈，用任务状态及物体位移共同确认搬运结果 | [模块验收记录][acceptance] |
| 具身设备 ABI 与内核资源管理 | 通过 `/dev/embodied` 提供任务画像、预算准入、缓冲配额、软件加速作业和状态计数等接口，并将受管任务接入上游 Deadline 调度机制 | `source/tgoskits/`。[基础版本与增量说明][contrib] |
| 双核视觉与控制分工 | 在 RISC-V 实验中把控制任务和视觉任务放在不同 CPU 核上。动作提交前检查视觉结果时效。稳定帧可命中有时限的缓存，过期场景调用内核检查 | [双核计时归档][timing] |

上游 Deadline/EDF/CBS、Semantic 原生技能和 MuJoCo 物理仿真均按依赖列出。设备 ABI、任务画像与资源管理、平台装配和闭环适配按项目提交追溯。软件加速作业使用定时模型模拟执行，独立测试评价排队和终态行为。当前 x86_64 网页搬运部署未启用 `starry-kernel/embodied`，设备 ABI 进入该运行配置后的影响仍需端到端复测。 [代码快照][main] · [基础版本与增量说明][contrib] · [模块验收记录][acceptance]

## 5. 关键结果与基线对照

### 5.1 功能闭环的实测结果

| 指标 | 2026 年 12 月 5 日验收记录 |
| --- | --- |
| 固定搬运执行 | 4 步完成，执行代次 2 |
| 目标箱抬升 | 0.30963038 m |
| 搬运与放置 | 283 个双手搬运采样点，最终释放，放置中心误差 0.00348356 m |
| 自然语言工作流 | 独立一次试验，人工审批后 4 步完成 |

这些记录以单次复现验证功能和物理结果。工作流总体成功率、各阶段耗时分布与长期运行稳定性仍需重复试验。 [机器可读回执][evidence]

### 5.2 双核实时实验的可比结果

11 月 29 日归档采用 RISC-V 双核 QEMU。以下四组是调优阶段的记录，周期 20 ms、截止期 10 ms、控制计算负载 8 ms。统计对象是任务从周期释放到完成的墙钟时间，超期指响应超过 10 ms。视觉停更时按过期候选的拒绝次数检查保护逻辑，各组因视觉更新与控制释放的实际相位不同，过期候选次数有所不同。 [双核计时归档][timing]

| 原生调度策略 | 过期检查路径 | 响应 P95（ms） | 超期 | 过期候选被拒 | 内核检查调用 |
| --- | --- | ---: | ---: | ---: | ---: |
| Fair | 逐次检查 | 11.80 | 167 / 480 | 119 / 119 | 480 |
| Fair | 带缓存 | 12.01 | 189 / 480 | 166 / 166 | 199 |
| FIFO | 逐次检查 | 9.05 | 0 / 480 | 117 / 117 | 480 |
| FIFO | 带缓存 | 8.90 | 0 / 480 | 140 / 140 | 224 |

固定 FIFO 时，缓存减少 256 次检查调用，P95 下降约 0.15 ms。两组 FIFO 均已无超期，因此这一轮可归因于缓存的收益主要是调用开销的下降。Fair 的缓存组虽然减少了调用，P95 和超期计数仍上升。调优前的一组 Fair 拆分计时也显示，240 个样本有 105 次超期，其中 93 次在计算结束时已超期，另有 4 次在内核检查调用期间越过截止期。正式对照应分别记录唤醒等待、计算、内核检查与动作下发，以定位长尾发生的环节。 [双核计时归档][timing]

### 5.3 正式横向对照的统一条件

| 比较对象 | 当前可引用内容 | 同条件补测目标 |
| --- | --- | --- |
| 原版 Linux | 原始平台与仿真路径可作为功能基线 | 同一 QEMU 架构与 vCPU 数，使用同一场景与闭环负载 |
| 初版 StarryOS 桥接 | RISC-V Host Bridge 与 Guest Edge Agent 的动作和反馈路径 | 固定桥接快照并明确跨 Guest 往返时延，重测相同作业 |
| 普通 StarryOS 双核绑核 | 历史分核与计时日志 | 固定调度、优先级和绑核，一组关闭验龄，一组逐次验龄 |
| StarryOS 双核加过期保护 | 第 5.2 节已测四组，具备视觉停更数据 | 保持同样的抢占与放核条件，只切换缓存开关，复测过期拒绝和恢复 |
| x86_64 Guest 完整执行 | 网页闭环已通过，原生 Ability 部分通过 | 补齐原生抓取、运动和内核模块接入，再做一轮实际负载对比 |

正式数据表应记录 Guest 架构、加速模式、虚拟 CPU 数、初始场景、控制预算和预热条件，同时列出释放到完成的 P50、P95、P99、超期次数、有效视觉更新频率、过期候选与拒绝数。首次启动开销单独记录。端到端搬运中的模型返回、人工审批、规划和物理执行各自计时。

## 6. 构建与复现

1. 按运行指南在 Linux 宿主准备固定的 MuJoCo 资产和 Runtime，启动 R1 Pro 场景。检查 Guest 访问的 Runtime 地址，并固定试验用场景和种子。
2. 按指南准备 `build/guest.env`，从相同代码快照构建 Guest，并通过 `bash scripts/democtl.sh start`、`status`、`logs` 检查虚拟机与服务。
3. 选用指南中的网页搬运联调配置，逐项检查 Studio、Semantic Server、Pilot 与 SDK。完成固定搬运后导出执行记录，保存抬升、携带和释放的物理证据。
4. 单独运行 Guest 原生 Ability 与双核视觉停更试验。保留控制样本、视觉帧时间戳、内核检查返回和失败日志，按明确的场景与构建身份归档。

启动参数、端口、版本选择与验证命令见仓库运行指南。 [运行指南][guide] · [模块验收记录][acceptance]

## 7. 后续工作

1. 定位 Guest 原生 `GenerateCandidates` 与 `MoveToPosture` 的超时，取得稳定终态并完成原生搬运闭环。
2. 将过期检查接入真实 Guest 动作路径，在相同视觉停更条件下验证动作拦截、控制截止期及恢复。AI job 继续作为独立的内核机制保留，用专项实验报告其收益。
3. 完成 Linux、初版桥接与双核优化三条路径的配对对照，提交复现入口、原始数据、报告和对应演示记录。

## 8. 参考与 AI 使用

本文结构参考清华大学 Posad 队在 2026 年全国操作系统设计赛功能挑战赛道的 proj4。该作品面向 RK3588 网球拾取机器人，公开材料采用基础版本、完成情况、关键结果、增量贡献和运行说明的顺序。本文的设计、数据与结论来自 EmbodiedOS-Sim 仓库和团队实验归档。 [Posad 参考仓库][posad] · [赛事提交仓库][contest-submission]

Codex 辅助查找参考材料、整理现有记录并起草本文。本次写作沿用已归档的实测数据。提交前由团队核对赛题信息、第三方声明与实验口径。

[main]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/c303dec3ace7629a8919c64d9875c33275d5ac3e
[guide]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/c303dec3ace7629a8919c64d9875c33275d5ac3e/GUIDE.md
[acceptance]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/c303dec3ace7629a8919c64d9875c33275d5ac3e/docs/%E6%A8%A1%E5%9D%97%E6%8E%A5%E5%85%A5%E4%B8%8E%E9%AA%8C%E6%94%B6.md
[evidence]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/c303dec3ace7629a8919c64d9875c33275d5ac3e/docs/evidence/module-acceptance-20261205.json
[contrib]: https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/c303dec3ace7629a8919c64d9875c33275d5ac3e/docs/%E5%9F%BA%E7%A1%80%E7%89%88%E6%9C%AC%E4%B8%8E%E5%A2%9E%E9%87%8F%E8%B4%A1%E7%8C%AE.md
[upstream]: https://github.com/rcore-os/tgoskits/commit/3686ff71f00072fdf13edc3785c06a790899d47b
[versions]: https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json
[semantic]: https://github.com/insightos-community/Semantic-Framework/tree/7e484225d37ca33651cb48f9789e81b13d32c1f4
[timing]: ../%E5%A4%87%E4%BB%BD/2026-11-29-%E8%A7%86%E8%A7%89%E8%BF%87%E6%9C%9F%E6%A3%80%E6%9F%A5%E8%80%97%E6%97%B6%E4%B8%8E%E4%BC%98%E5%8C%96/timing-summary.json
[posad]: https://github.com/rcore-os/tgoskits-aios-CSCC2026/tree/e86f75548e7e1fee03be3b0bfd9af4c2bb9f035d
[contest-submission]: https://gitlab.eduxiji.net/educg-group-43734-3136859/T2026100039910885-527
