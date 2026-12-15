# 面向具身智能仿真的 StarryOS 设计与优化

> 在 StarryOS 上运行 R1 Pro 双臂机器人的搬运软件，借助 MuJoCo 验证从任务分派到箱体落位的完整回路。

华东区域赛 · OS 应用开发赛道

| 项 | 内容 |
|---|---|
| 赛题编号 | 待登记 |
| 目标平台 | Linux 宿主运行 MuJoCo；QEMU 运行 StarryOS（x86_64 原生技能、RISC-V 桥接与内核实验）。见[仿真平台配置与验证](docs/qemu-mujoco-platform.md) |
| 参赛队伍 | EmbodiedOS-Sim（项目标识） |
| 参赛学校 | 待登记 |
| 队　　员 | hmb、lcr、xmj |
| 开源协议 | 内核基座沿用 TGOSKits 许可证；第三方组件按各自发行版本登记，见[组件归属](docs/THIRD_PARTY.md) |

本项目把 R1 Pro 机器人的控制软件从 Linux 仿真平台逐步接入 StarryOS。早期由 RISC-V Guest 为底盘和夹爪生成分段动作；随后在 x86_64 Guest 中运行 Server、Pilot 和原版机器人技能，由宿主 MuJoCo 记录箱体状态。固定参数的原生搬运已经完成：双臂举升后携箱移动约 1.19 米，放到 B 托盘第一行第一列，落点平面误差约 1.5 毫米。[原生搬运回执](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md#native-transport-acceptance-20261206)

## 提交材料

| 材料 | 入口 |
|---|---|
| 设计方案文档（V4.1） | 📄 [`docs/设计方案（初赛）.md`](docs/设计方案（初赛）.md) |
| 进展汇报幻灯片 | 📑 [`slides/进展汇报（初赛）.md`](slides/进展汇报（初赛）.md) |
| 作品演示视频 | 🎬 [`video/演示视频说明.md`](video/演示视频说明.md)（成片待发布） |

## 基础版本

StarryOS 提供进程、网络、块设备和 Deadline/CBS。平台移植保留发行包内的 Pilot、Skill 与 R1 Pro SDK；MuJoCo 继续推进物理世界，使迁移前后都可以用位姿和夹具状态检查动作结果。

| 基础版本 | 仓库 | 基线 |
|---|---|---|
| 操作系统内核 | [rcore-os/tgoskits](https://github.com/rcore-os/tgoskits/tree/3686ff71f00072fdf13edc3785c06a790899d47b) | `dev@3686ff71` |
| 机器人软件 | [Semantic Framework](https://github.com/insightos-community/Semantic-Framework) | 早期 Pilot 接入补丁基于 `6ade97fb`；原生版随 0.1.4 发行包装配 |
| 仿真与机器人资产 | [0.1.4 组件清单](https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json) | R1 Pro，`depalletizing-r1pro/layout_smoke` |

## 完成情况

| 阶段 | 状态 | 说明 |
|---|---|---|
| 一　打通机器人与 Guest 的动作桥接 | ✅ | 50 毫米底盘动作交错五轮，Linux 直连与优化后桥接各完成五次 |
| 二　运行机器人本体并完成搬运 | ✅ 固定输入 | Guest 内受管 Pilot 调用七项原生能力，四次技能均完成，MuJoCo 核实举升、持物、落位和松爪 |
| 三　以对照实验检验优化 | ✅ 分项实测 | 比较动作路径、控制响应、传感器缓冲和软件队列，普通与受管调度均保留超期计数 |
| 四　自然语言编排 Skill | ✅ 已完成 D2 连续搬运 | 无额外干扰时 Fair 与 Opt1 各完成 5 对连续双箱任务，详见[逐箱记录](docs/D2/natural.csv) |

| 提交物 | 位置 | 状态 |
|---|---|---|
| 设计方案等开发文档 | [设计方案](docs/设计方案（初赛）.md)及 [docs/](docs/) | ✅ |
| 项目源代码 | [本分支内核树](source/tgoskits/)及[验收对应的主线](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/ed8853712e82f20728d8b390ba96c349f761ae75) | ✅ |
| 功能、性能与创新性分析 | [设计方案第 7 至 10 章](docs/设计方案（初赛）.md#ch7) | ✅ |
| 进展汇报（含分工、进度与 AI 使用） | [进展汇报（初赛）](slides/进展汇报（初赛）.md) | ✅ Markdown 分页稿 |
| 演示视频 | [获取方式与内容大纲](video/演示视频说明.md) | 待发布 |
| 开发与验收提交 | [主线提交记录](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commits/ed8853712e82f20728d8b390ba96c349f761ae75/) | ✅ |

## 关键结果

[设计文档 V4.1](docs/设计方案（初赛）.md) 采用 hmb 的内核与模块接入记录、main 的原生能力验收和 lcr 的 [D2 正式归档](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/120f980c864dbd099b5b00d1dc4908cf5e037aca/docs/evidence/d2-first-three)。下表的搬运成功数与并发超期数来自两项独立实验。

| 配置 | 自然语言搬运成功（空载） | 自然语言搬运成功（强干扰） | 强干扰三路并发超期 |
|---|---:|---:|---:|
| 原生 Linux | 7/10 | 8/10 | 0/90 |
| StarryOS Fair | 10/10 | 8/10 | 13/90 |
| StarryOS Opt1 | 10/10 | 7/10 | 6/90 |

两组 StarryOS 均使用 1 vCPU、4 GiB 的 KVM 客户机。强干扰下，Opt1 的并发超期少于 Fair，但 P99 从 1,915.18 ms 增至 2,325.81 ms。完整搬运与单项请求采用不同的计时范围。[实验明细与复算脚本](docs/D2/)

## 增量贡献

| 贡献 | 位置 | 项目提交 |
|---|---|---|
| 将受管任务画像、预算与期限接入已有 EDF/CBS | `kernel/src/embodied/sched` | [调度接线](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/3ea705d) |
| 分级缓冲、控制预留、单槽软件作业仲裁 | `kernel/src/embodied/{buffer,accel}` | [具身设备与资源策略](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/a2b630d) |
| Host/Guest 分段动作与常驻快路径 | `tools/bridge/`、Pilot 适配 | [初版桥接](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/ae94525) · [快路径](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/d6daf7a) |
| 原生能力执行与 Server 管理实例 | `platform/guest/` | [固定搬运](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/ab1d0fe0a) · [受管启动](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/ce4717e15) |
| 恢复独立桥接、增加动作帧龄检查和线程诊断 | `scripts/bridge-democtl.sh`、`platform/guest/vision_gate.py` | [合入主线的变更](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/100c5c235) |

## 后续工作

补齐[运行画面与物理时序](docs/设计文档配套材料清单.md)，对照抓放阶段的等待、停止请求到实际保持的时间，以及同轮内核调用计数。

## 其它文档

| 类别 | 文件 |
|---|---|
| 快速运行手册 | [`docs/快速运行手册.md`](docs/快速运行手册.md) |
| 与类似项目对比分析 | [`docs/与类似项目对比分析.md`](docs/与类似项目对比分析.md) |
| 开发问题与解决记录 | [`docs/问题与解决记录.md`](docs/问题与解决记录.md) |
| 基础版本与增量贡献 | [`docs/基础版本与增量贡献.md`](docs/基础版本与增量贡献.md) |
| AI 使用说明 | [`docs/AI使用说明.md`](docs/AI使用说明.md) |

## 构建与运行

在已准备工具链、镜像及资产的实验环境，固定主线版本后运行下列入口。第二条还要求 Bridge 和 R1 Pro 场景已经就绪。原生搬运的发行包、Guest 配置与物理判据见[快速运行手册](docs/快速运行手册.md)。

```bash
bash scripts/run-tests.sh innovations
python3 tools/bridge/bench_backends.py --runs 5 --distance-mm 50
```

## 开源协议

内核源码保留 [TGOSKits 随附许可证](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/source/tgoskits/LICENSE)。原版机器人软件、场景与模型沿用各自发行条件，出处见[第三方组件与归属](docs/THIRD_PARTY.md)。本仓库尚未单列参赛文档的统一许可证。

## AI 使用

Codex 协助核查源码、计时字段和运行回执。机器人运行时由 DeepSeek 把自然语言任务编排成已有 Skill 的调用序列，审批后由 Pilot 执行；计划、各步回执与物体落位分别取证。开发过程中的协作、核验和记录见 [AI 使用说明](docs/AI使用说明.md) 与[交互记录摘要](docs/AI交互记录摘要.md)。
