# QEMU 与 MuJoCo 仿真平台配置与验证

## 一、平台分工

MuJoCo 在 Linux 宿主上运行，负责 R1 Pro 场景、碰撞和接触、机器人与箱体的位姿。StarryOS 在 QEMU Guest 内运行。桥接版在 Guest 计算动作，再由宿主下发给仿真机器人；原生版在 Guest 运行 Server、Pilot 和机器人能力进程，经 SDK 连接宿主仿真。独立的内核用例在 Guest 内施加固定负载，测量作业响应与资源分配。

## 二、启动与配置

| 用途 | QEMU / StarryOS Guest | 环境与输入 |
|---|---|---|
| 桥接视觉故障对照 | RISC-V，2 个 vCPU | MuJoCo 场景；CPU 0 处理控制、CPU 1 处理视觉；配置 100 毫秒控制周期与 2.2 秒视觉传输停顿 |
| 双核控制周期探针 | RISC-V，2 个 vCPU | 同一 Guest 内交错执行，每组 200 个周期；周期 10 毫秒、超期阈值 5 毫秒，记录开始延迟、控制计算和识别次数 |
| 原生固定输入搬运 | x86_64，1 个 vCPU，WHPX，1.5 GiB | MuJoCo 的 R1 Pro 搬运场景，种子 7；依次调用接近、抓取、携物导航、放置 |
| 内核调度对照 | RISC-V，4 个 vCPU | 独立内核负载；每组 120 个控制作业、8 个背景线程，周期 20 毫秒，截止期 10 毫秒 |

启动命令见[快速运行手册](快速运行手册.md)。原生搬运启动后先核对 Pilot 的能力端点，再记录当次场景代次和技能执行号。调度对照在同一个 Guest 配置下切换策略，按计划释放至作业完成计时。[主线桥接工具](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/tree/ed8853712e82f20728d8b390ba96c349f761ae75/tools/bridge) · [原生部署配置与回执](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md#native-transport-acceptance-20261206)

## 三、可观测的验证结果

原生搬运按同一代次的位姿和接触记录判断：箱体举升后随底盘移动约 1.19 米，106 个携物采样均有双侧接触，落点平面误差约 1.5 毫米。独立调度用例按作业时间戳判断：11 月 25 日受管组响应 P99 较普通组下降 76.38%，两组各有 120/120 个作业超过 10 毫秒。前者是仿真场景的动作验收，后者是受控负载下的 Guest 时效测量。[原生搬运实测](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md#native-transport-acceptance-20261206) · [hmb 内核基线](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/docs/runtime-baseline.md)
