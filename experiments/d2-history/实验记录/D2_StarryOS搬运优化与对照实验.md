# StarryOS 双臂搬运优化与六项对照实验

[前三组结果对比](D2_前三组实验结果与对比分析.md) · [三组正式结果索引与校验清单](../实验数据/d2-first-three/README.md)。本文保留的 `../build/bench/` 链接指向本地开发和诊断材料，未计入正式归档。

## 正式对照已完成的轮数

数据核对至 2026-12-11 00:07 +0800。

| 正式对照平台 | 已取足指定轮数的项目与工况 | 其中固定搬运（空载 / 强干扰） | 连续两箱（空载 / 强干扰） |
|---|---:|---:|---:|
| 原生 Linux | 23/23 | 10/10 · 10/10 | 5/5 · 5/5 |
| StarryOS Fair | 23/23 | 10/10 · 10/10 | 5/5 · 5/5 |
| StarryOS Opt1 | 25/25 | 10/10 · 10/10 | 5/5 · 5/5 |

这里仅统计按指定重复次数重新取证的正式对照。一次核验过工况的失败也进入实测分母。连续两箱须两条指令均已实际提交且有工况回执，才计为一对已测。各箱是否达标、进程是否连续另列。各项目耗时相差很大，项目数只表示数据覆盖范围。各组此前完成的自然语言和六类功能试验见首页与下节。[逐项分母与数据覆盖](../实验数据/d2-first-three/D2-hwaccel-verification/cohort-coverage.json)

## 搬运结果一览

三组均调用 DeepSeek Flash 处理自然语言指令。Linux 原生组直接运行官方软件。StarryOS 是被测客户机操作系统，Fair 关闭其具身内核设备，Opt1 启用该设备，Opt2 进一步要求图像缓冲和推理仲裁接入真实工作流。求解预算是每次根据目标位姿计算关节角所允许的最长时间。编号提示显式给出机器人、箱体和目标槽，设计原句使用物体描述。更详细的时延分解、实验偏差与异常试次见后文。表中时间是发送提示至工作流终态，预热单独计时。位置误差取箱体中心与目标槽的水平距离。达标要求四步完成、抬升至少 80 毫米、双爪释放且误差不超过 5 毫米。

| 操作系统与配置 | 指令 | 达标 / 已出结果 | 耗时中位数（秒） | 落点误差中位数（毫米） | 全部已完成试次的误差范围（毫米） | 原始数据 |
|---|---|---:|---:|---:|---:|---|
| Opt1，硬件加速，原求解器，24 秒预算 | 编号提示 | 1/1 | 245.91 | 1.425 | 1.425–1.425 | 记录（本机 `build/bench/D2-opt1-KVM-S3-r1/exp_a/result.json`） |
| Opt1，硬件加速，路点补丁，24 秒预算 | 编号提示 | 1/1 | 224.47 | 1.984 | 1.984–1.984 | 记录（本机 `build/bench/D2-opt1-KVM-waypoint24-r1/exp_a/result.json`） |
| Opt1，同上 | 设计原句 | 5/5 | 217.29 | 1.682 | 0.781–3.722 | [记录](../实验数据/d2-first-three/D2-opt1-KVM-design-short) |
| Fair，硬件加速，路点补丁，原版 3 秒预算 | 编号提示 | 3/3 | 222.52 | 1.501 | 1.328–1.550 | r1（本机 `build/bench/D2-fair-KVM-waypoint3-r1/exp_a/result.json`） · r2（本机 `build/bench/D2-fair-KVM-waypoint3-r2/exp_a/result.json`） · r3（本机 `build/bench/D2-fair-KVM-waypoint3-r3/exp_a/result.json`） |
| Fair，同上 | 设计原句 | 5/5 | 231.74 | 1.458 | 0.896–2.060 | [记录](../实验数据/d2-first-three/D2-fair-KVM-design-short) |
| Linux 原生，官方 0.1.4 | 编号提示 | 1/1 | 180.95 | 1.373 | 1.373–1.373 | 记录（本机 `build/bench/L0-KVM-comparison-S3/exp_a/result.json`） |
| Linux 原生，官方 0.1.4 | 设计原句 | 3/5 | 174.19 | 1.309 | 1.241–1.493 | [记录](../实验数据/d2-first-three/L0-design-short) |
| Linux 客户机，官方 0.1.4，同核同内存 | 编号提示 | 1/3 | 198.63 | 1.673 | 1.673–1.673 | r4（本机 `build/bench/D2-Board-Linux-stock014-r4/exp_a/result.json`） · r5（本机 `build/bench/D2-Board-Linux-stock014-r5/exp_a/result.json`） · r6（本机 `build/bench/D2-Board-Linux-stock014-r6/exp_a/result.json`） |
| Opt1，硬件加速，路点补丁，原版 3 秒预算 | 编号提示 | 2/2 | 213.18 | 1.545 | 1.460–1.630 | r1（本机 `build/bench/D2-opt1-KVM-waypoint3-r1/exp_a/result.json`） · r4（本机 `build/bench/D2-opt1-KVM-waypoint3-r4/exp_a/result.json`） |

失败或暂停的尝试进入分母。表中的耗时和误差仅汇总完成放置的试次。

## 实验问题和判据

StarryOS 是被测客户机操作系统。D2 表示 Semantic 平台的服务端、机器人代理、技能和七类能力全部在客户机运行，宿主机上的 MuJoCo 多刚体接触仿真器独立推进物理时间。L0 是同机原生 Linux 基线，Fair 是关闭具身内核设备的 StarryOS，Opt1 是打开该设备的版本。设备打开本身不能证明每个工作线程都得到了调度保护。

目标是在原始场景 `layout_smoke` 中，将周转箱 `tote-large-smoke` 放到槽位 `pallet-b-slot-r1-c1`。完整工作流依次执行空载导航、双臂抓箱、携物导航和放置。测量从发送自然语言提示到工作流终态的实际秒数，单独报告预热。用仿真快照计算箱体中心与槽位中心（1.19，1.29）米的水平欧氏距离。原生 Linux 编号试次的槽位参考点高度为 0.160 米，放稳后箱体中心高度为 0.319624 米。两个参考点的高度含义不同。计算三维中心误差还需目标箱体中心的期望高度，计算朝向误差还需目标姿态和实际姿态，本文的落点指标只采用水平两轴。阈值为 5 毫米，实际抬升至少 80 毫米，另查双爪释放、持续稳定、四步终态和试次分母。历史 Exp-B（实验 B，固定参数整箱搬运）脚本使用 180 毫米功能门槛，其 `success` 单独不足以通过本报告的精度验收。实验定义和每组所需轮数见原设计文档（本机记录）<!-- /mnt/d/core/EmbodiedOS-Sim_D2原生移植架构_具身智能仿真指标与对比实验设计_20261206.md -->。

## StarryOS 客户机、Linux 宿主与云端的分工

本轮由 Windows 上的 WSL 2 运行 Ubuntu。Ubuntu 是 QEMU 虚拟机的宿主，StarryOS 是虚拟机里的客户机。正式 Opt1 使用 KVM（Linux 提供的硬件虚拟化加速），配置一个虚拟处理器和 4 GiB 内存。客户机的 Studio 网关监听 3000 端口，宿主将本轮入口 13224 转发到该网关。客机把物理运行时按远程服务注册，访问 10.0.2.2:8036，经 QEMU 用户网络抵达宿主上的 MuJoCo 服务。客户机启动证据（本机 `build/bench/D2-opt1-KVM-waypoint3-r1/exp_a/boot-evidence.json`） · [客户机服务与物理端点配置](../../../platform/guest/init.sh) · [虚拟机网络配置](../../../scripts/democtl.sh)

| 执行位置 | 组件 | 在搬运中的分工 |
|---|---|---|
| StarryOS | Studio 网关、前端静态文件、Semantic Server、SQLite 嵌入式数据库 | 提供界面与会话接口，组织模型请求，保存对话、计划和工作流，处理审批并派发任务。手动交互时，网页程序在打开页面的浏览器里运行。 |
| StarryOS | Semantic Pilot 机器人代理、导航、抓箱和放置三个技能包 | 代理通过持久连接接收任务，执行技能，协调各步并上报状态。空载与携箱导航复用同一导航技能。 |
| StarryOS | AbilityFramework 能力框架、七类机器人能力工作进程、R1 Pro 机器人软件开发工具包 | 执行机器人状态读取、采集、物体定位、导航规划、抓取规划、机械臂运动和末端夹爪控制。客户机内求解机械臂关节目标，再向物理服务发送指令并读取反馈。客户机逆运动学求解记录（本机 `build/bench/D2-opt1-KVM-waypoint3-r1/exp_a/ik-terminal.json`） |
| Ubuntu 宿主 | QEMU、MuJoCo 多刚体物理仿真器及其运行时服务 | QEMU 承载 StarryOS。MuJoCo 推进场景，计算关节运动、接触与料箱位姿，并向客户机提供模拟传感数据和物理快照。 |
| Ubuntu 宿主 | 普通批次的实验驱动与结果采集脚本 | 自动发送指令、审批、读取工作流终态、采样物理轨迹并写入实验目录。强干扰试验的竞争进程部署在被测系统内部，三路能力直连测量也可从客户机内发起。[自然语言驱动](../../../scripts/bench/exp_a_latency.py) · [干扰启动器](../../../build/bench/D2-hwaccel-verification/with_load.py) |
| DeepSeek 云端 | DeepSeek Flash 模型推理服务 | 返回工具调用或结构化计划供客户机编排。正式 Opt1 首轮登记的模型地址为 https://api.deepseek.com/v1 。客户机可附带转发代理，代理转发网络请求，模型推理由服务商执行。该轮完整记录（本机 `build/bench/D2-opt1-KVM-waypoint3-r1/exp_a/result.json`） |

同一搬运会同时经过这些位置。Fair 与 Opt1 共享上述分工。Opt1 启用了客户机内核的具身设备 /dev/embodied，过期帧实验证实显式调用内核检查会拦截过期时间戳。普通搬运中实际启用哪些调度、缓冲及作业队列机制，需要用相应计数核对。端到端用时包含云端响应、客户机控制、跨虚拟机通信、宿主物理推进和测试端观测。

## 修改及依据

1. **让启动器显式选择硬件虚拟化**。上轮 Opt1 的抓箱和放置占其工作流时间约 84%，有 731 次逆运动学求解（根据工具目标位姿计算符合约束的关节角度）。上方等待下降规划期间，机器人关节基本静止，箱体在两侧保持接触的情况下沿 Y 轴漂移约 80 毫米。宿主机运行在 WSL 2（Windows 的 Linux 子系统第二版），处理器提供 Intel VT-x 虚拟化指令、系统已有对应驱动模块。加载 `kvm_intel` 后，KVM（Linux 内核虚拟机接口）返回接口版本 12，实验账户可建立虚拟机。原启动器忽略了加速配置，实际查询返回 `enabled=false`。改动增加环境变量 `EMBODIED_QEMU_ACCEL=kvm`，使用宿主处理器指令模型，显式请求不可用的加速器时启动失败。缺省值 `tcg` 指 QEMU（虚拟机程序）的动态指令翻译模式，可复跑历史条件。通过 QMP（QEMU 监控协议）独立核对加速器、一个虚拟处理器和 4 GiB 内存（1 GiB 等于 2 的 30 次方字节）。宿主只给实验账户追加本次启动周期内的设备读写权限。[启动器](../../../scripts/democtl.sh) · 修改前实测（本机 `build/bench/D2-hwaccel-verification/launcher-before.json`） · 修改后实测（本机 `build/bench/D2-opt1-KVM-S3-r1/exp_a/query-kvm.json`）
2. **缩短双臂连续路点的数值求解**。原算法每轮只尝试局部牛顿方向的一成。用上一轮实际持箱时的关节记录、原版机器人几何模型和真实碰撞库，构造四个相邻双臂目标，原算法用了 49、39、39、49 次迭代。新补丁仅在双臂连续路点且未指定固定手、单轴修正绝对值最多 0.05 时尝试整步（转动轴单位为弧度，直线轴单位为米）。候选关节值限制在模型界限内，两个工具的合计位姿残差必须降到原来一半以下，否则走原有回退搜索。所有路点沿用原来的收敛和碰撞检查。四个离线路点均在 2 次迭代内收敛，最大工具位置残差 0.011 毫米。额外测试中，挡住机器人的障碍物和超出工作空间的目标均被拒绝。该补丁可通过构建选项 `--compat waypoint-ik` 单独启用。[补丁](../../../platform/guest/patches/ability/bilateral-waypoint-step.patch) · [构建入口](../../../platform/guest/prepare.py) · 原算法测试（本机 `build/bench/D2-hwaccel-verification/waypoint-before.log`） · 补丁测试（本机 `build/bench/D2-hwaccel-verification/waypoint-after.log`）

旧软件模拟数据中的持续接触来自两个接触标志。历史记录没有逐接触点的切向力，因此只能确认持箱等待与漂移同时发生。此次保留同一仿真模型、摩擦参数、目标坐标、动作限速和验收阈值。比较不同求解器时，分别列明每次求解的墙钟预算（真实经过时间上限）。

## 单箱自然语言搬运

S3 指设计中的自然语言试验。优化复验沿用上一轮已明确机器人、箱子和槽位的原脚本提示，模型为 DeepSeek Flash，批准计划后由四个真实技能执行。设计表中的简短自然语言原句另计。TTFP 表示发送提示到首份可审批计划的秒数。此处的首动时间从发送提示开始计时，设计表的审批后首动使用另一个起点。原脚本每秒约采样 20 次，补充观察器每秒采样 5 次。

| 组别与配置 | 计时起点 | 完成时间（秒） | TTFP（秒） | 首动（秒，提示起） | 水平误差（毫米） | 最大抬升（毫米） |
|---|---|---:|---:|---:|---:|---:|
| L0，历史原生基线 | 发送提示 | 196.10 | 11.74 | 29.88 | 3.018 | 316.85 |
| Fair，历史软件模拟，24 秒预算 | 工作流创建 | 4290.30 | 22.52 | 208.73 | 43.906 | 317.04 |
| Opt1，历史软件模拟，24 秒预算 | 工作流创建 | 5290.78 | 47.86 | 302.87 | 76.435 | 317.42 |
| Opt1，硬件加速，原求解器，24 秒预算 | 发送提示 | 245.91 | 14.66 | 36.48 | 1.425 | 316.65 |

硬件加速首轮四步完成，原窗口内取得 4834 帧，末态双爪已释放；独立轨迹也测得 1.424 毫米。冷预热 90.8 秒，上一轮软件模拟同组为 1418.0 秒。首轮客户机仍完整承担规划和控制。两个历史 StarryOS 完成时间从工作流创建起算，不能直接与从发送提示起算的时长相除得到精确加速比。原生 Linux 和客户机的处理器环境不同，各一次的结果不足以判断哪种内核更快。[历史三组](D2_DeepSeek三组自然语言搬运复验报告_20261209.md) · 加速首轮原始结果（本机 `build/bench/D2-opt1-KVM-S3-r1/exp_a/result.json`） · 独立物理观察（本机记录）<!-- build/bench/D2-opt1-KVM-S3-r1/exp_a/supplemental-observation.json --> · 逆运动学跟踪（本机 `build/bench/D2-opt1-KVM-S3-r1/exp_a/ik-terminal.json`）

统一取服务端的工作流创建、结束两个时间戳，原 Opt1 为 5290.779 秒，单独开启硬件加速后为 229.375 秒，同口径耗时缩短 95.66%，约为原来的 1/23.07。硬件轮逆运动学共 729 次成功，累加墙钟 19.20 秒，旧 Opt1 为 2397.21 秒。两轮大模型分别生成各自计划，物理起点相同，独立抽样不足以估计长期平均加速比。硬件轮工作流时间戳（本机记录）<!-- build/bench/D2-opt1-KVM-S3-r1/exp_a/supplemental-observation.json --> · 软件轮工作流时间戳（本机记录）<!-- build/bench/D2-Opt1-S3-20261209-ik24/exp_a/supplemental-followup-observation.json -->

第二轮在同一 Opt1 内核、KVM 和 24 秒求解预算上启用双臂补丁。预热 75.8 秒，TTFP 为 8.54 秒，发送提示至首动 25.88 秒，发送提示至完成 224.47 秒，服务端工作流为 214.17 秒。四步全部完成，抬升 316.72 毫米，落点误差 1.984 毫米，独立观察为 1.984 毫米。730 次求解全部成功，迭代总数从 66418 减至 47443，累计求解耗时从 19.20 秒降至 11.24 秒。两次模型分别调用 11 和 9 次，整箱差值包含模型与其他阶段的变化。与历史单次 L0 的 196.10 秒相比，本次端到端仍多 28.37 秒（14.5%）。原始结果（本机 `build/bench/D2-opt1-KVM-waypoint24-r1/exp_a/result.json`） · 独立观察（本机记录）<!-- build/bench/D2-opt1-KVM-waypoint24-r1/exp_a/supplemental-observation.json --> · 求解明细（本机 `build/bench/D2-opt1-KVM-waypoint24-r1/exp_a/ik-terminal.json`）

放置前同一对动作的时间间隔能解释精度改善。旧 Opt1 从第二次载荷复核结束到开始下降等了 906.66 秒，KVM 原求解器为 3.39 秒，加双臂补丁为 2.85 秒。从放置前拍摄完成到开始首次移臂的间隔分别为 554.45、3.08 和 2.83 秒。两轮 KVM 试验都已消除原先长时间悬持造成的主要漂移。按独立采样倒推，双爪释放且箱体各轴停在最终位置 1 毫米以内的连续观测分别为 45.21、39.18 秒，均超过 1 秒。原始放置动作（本机记录）<!-- build/bench/D2-Opt1-S3-20261209-ik24/exp_a/workflow-terminal.json --> · 仅加速后的动作（本机 `build/bench/D2-opt1-KVM-S3-r1/exp_a/workflow-terminal.json`） · 加双臂补丁后的动作（本机记录）<!-- build/bench/D2-opt1-KVM-waypoint24-r1/exp_a/workflow-terminal.json -->

## 并发失败的复现与复测

实验 D 同时提交路线规划、物体定位和机器人状态读取三项只读能力。Pilot 是管理机器人技能的常驻代理，它的调试入口在同一时刻只接受一项前台动作。Opt1 的三路调用有两项收到前台互斥拒绝，客户端等待终态事件直至 120 秒超时。空载与脚本加压均为 1/3 成功。随后在同一个客户机中通过能力框架声明的本地服务地址提交相同三个任务，使用原函数计时。每种工况 30 轮，每轮三个并发调用。客户机加压配置为 4 个计算进程、内存突发上限 128 MiB（每 MiB 为 1048576 字节）和一个每 0.5 秒轮询的网页进程。与设计的完整四类干扰条件仍有差异。路线和定位的截止时间为 1000 毫秒，状态读取为 500 毫秒。原入口结果（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_d/result.json`） · [客户机内复测程序](../../../build/bench/D2-hwaccel-verification/guest_framework.py)

| Opt1 直接入口 | 按期 / 提交 | 延迟中位数（毫秒） | 延迟第 99 百分位及其 95% 置信区间（毫秒） |
|---|---:|---:|---:|
| 空载 | 90/90 | 30.42 | 63.09 [50.75, 76.56] |
| 客户机加压 | 90/90 | 115.36 | 518.97 [265.74, 552.57] |

第 99 百分位指 99% 样本位于该时长以内。置信区间按整轮有放回抽样 2000 次，保留同轮三个调用间的相关性，随机种子为 7。按期率逐调用对照其自己的截止时间，长尾仍然存在。搬运期间读取的内核设备计数显示已导入的传感缓冲、已登记线程及终态加速任务均为零。这批数据证明能力框架能并发完成任务；不能据此把成功归因于 Opt2 的分级资源调度。逐调用明细（本机 `build/bench/D2-opt1-KVM-direct-30/result.json`） · 按轮统计（本机 `build/bench/D2-opt1-KVM-direct-30/round-bootstrap.json`） · 内核快照（本机记录）<!-- build/bench/D2-opt1-KVM-waypoint24-suite-r1/kernel-during-b.json -->

## 复现实验

本机仓库版本为 `56db45b`，运行时包含前次验证保留的客户机诊断镜像。构建、启动和评测使用独立目录。以下命令在该仓库的 Linux 终端执行。基线固件、宿主 MuJoCo 和独立 Linux 平台的安装步骤见[三组复验报告](D2_DeepSeek三组自然语言搬运复验报告_20261209.md)。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
export PATH="$HOME/local/bin:$HOME/.local/opt/go-1.25.4/bin:$PATH"
export EMBODIED_OVMF_CODE="$PWD/build/ovmf/OVMF_CODE_4M.fd"
export EMBODIED_OVMF_VARS="$PWD/build/ovmf/OVMF_VARS_4M.fd"
export EMBODIED_QEMU_ACCEL=kvm
export EMBODIED_GUEST_DIR=$(mktemp -d /tmp/eos-waypoint-XXXXXX)
export EMBODIED_STUDIO_PORT=13232
```

本机 Intel 处理器的 Linux 虚拟化模块为 `kvm_intel`。在 Windows PowerShell 中执行以下命令，第一条加载模块，第二条只给 `oslab` 账户授权打开设备，第三条验证该账户实际能创建虚拟机。发行版名是本机的 `Ubuntu-20.04-D`。

```powershell
wsl -d Ubuntu-20.04-D -u root -- modprobe kvm_intel
wsl -d Ubuntu-20.04-D -u root -- setfacl -m u:oslab:rw /dev/kvm
wsl -d Ubuntu-20.04-D -- python3 -c "import os,fcntl; f=os.open('/dev/kvm',os.O_RDWR); print(fcntl.ioctl(f,0xAE00),fcntl.ioctl(f,0xAE01,0)>=0)"
```

在 Linux 终端给既有的 `bash scripts/democtl.sh prepare` 命令追加 `--compat waypoint-ik`，即可将双臂补丁应用于离线安装的机器人软件开发包。以 `--smp 1` 指定一个虚拟处理器，保留原有的 `--compat ability-worker`、与发行版配套的配置和机器人启动组件。Fair 需关闭内核 `embodied` 编译特性，Opt1 开启。原包的每次求解预算为 3 秒；24 秒属于此前的独立诊断镜像。已准备的实验目录还提供了按 SHA-256（256 位文件摘要）核对源文件后生成私有镜像的脚本。[镜像制作和回读](../../../build/bench/D2-hwaccel-verification/stage.py) · [准备入口参数](../../../scripts/democtl.sh)

```bash
bash scripts/democtl.sh start-test
bash scripts/democtl.sh status
```

`start-test` 使用一次性写入层。确认宿主仿真器空闲后预热，等待设备在线、七项能力健康且三项技能安装启用。启动基准脚本时把 `--studio-url` 指向本轮网关、`--runtime-url` 指向该实例的宿主仿真器、`--password-file` 指向本轮客户机目录的凭据文件。密钥由环境变量传入，命令行和报告不包含其值。使用新标签可以保留历史试次。

```bash
read -rs -p 'DeepSeek key: ' DEEPSEEK_API_KEY; echo
export DEEPSEEK_API_KEY
python3 -Bu scripts/bench/exp_a_latency.py --target starry --stage-tag "S3-$(date +%s)" \
  --studio-url "http://127.0.0.1:$EMBODIED_STUDIO_PORT" --runtime-url http://127.0.0.1:8036 \
  --password-file "$EMBODIED_GUEST_DIR/admin-password" --mode live-ai --llm-model deepseek-flash
unset DEEPSEEK_API_KEY
```

省略 `--s3-prompt` 会复跑明确指定实体的原脚本提示；指定 `--s3-prompt '把 A 托盘上的蓝色大周转箱搬到 B 托盘第一行第一列空槽，按步骤执行并报告结果'` 才是设计稿的短指令。`scripts/bench/run_all.sh --only exp_a` 至 `--only exp_f` 分别运行响应时延、整箱搬运、视觉新鲜度、并发、控制平滑度和异常安全六项实验。脚本入口与参数详见[原指南](D2实验运行与分析指南.md)。每个 `exp_*/result.json` 为实际结果，论文式判定还需读取 `samples` 或 `rounds`，查实际执行、轨迹、阈值及分母。每轮正式搬运须在独立场景代次执行，连续长链须核对客户机与 Pilot 进程身份。完成后通过本项目网关停止其拥有的场景，再执行 `bash scripts/democtl.sh stop`。

## 设计稿原句的连续搬运

将明确写出设备编号的提示换成“把 A 托盘上的蓝色大周转箱搬到 B 托盘第一行第一列空槽，按步骤执行并报告结果”。在同一个 Opt1 客户机和机器人代理上连续提交 5 次，每轮先恢复场景初始状态，重新调用模型并审批计划。冷启动和预热均在计时窗口外。5 轮均完成四个阶段、抬升超过 80 毫米、释放双爪，且落点误差小于 5 毫米。[五轮逐项记录](../实验数据/d2-first-three/D2-opt1-KVM-design-short/summary.json)

| 轮次 | 提示至计划（秒） | 提示至首动（秒） | 提示至完成（秒） | 落点误差（毫米） | 模型计费词元数（输入与输出的文本单位总数） |
|---|---:|---:|---:|---:|---:|
| 1 | 12.61 | 29.76 | 206.59 | 3.722 | 73655 |
| 2 | 14.66 | 33.34 | 217.81 | 1.068 | 78007 |
| 3 | 14.57 | 32.89 | 217.29 | 0.781 | 82909 |
| 4 | 10.78 | 26.28 | 227.62 | 1.689 | 80016 |
| 5 | 13.16 | 25.07 | 209.90 | 1.682 | 82074 |

中位耗时 217.29 秒，中位误差 1.682 毫米。5 次均无须澄清，合计完成 20 个子步骤。简单独立试次假设下，5/5 成功对应的双侧 95% 精确二项置信区间为 47.8% 至 100%。这 5 次又共用了客户机，不能由此确认长期成功率已超过 90%。[汇总与每轮工作流编号](../实验数据/d2-first-three/D2-opt1-KVM-design-short/summary.json)

### Opt1 强干扰连续搬运第 2 对的模型连接中断

这对搬运的负载和平台连续性均已核验。第一箱完成四步，落点误差 2.595 毫米。第二箱完成空载导航与抓取，箱体最大抬升 316.6 毫米。携箱导航进入工作流后，模型请求返回 `unexpected EOF`（连接在读完响应前结束）。这一步没有生成机器人执行编号，随后放置步骤被停止。记录可以定位到模型调用边界，尚不能判明连接由云端、网络中间节点还是客户机关闭。[工作流与执行编号](../实验数据/d2-first-three/D2-opt1-formal-pairs-s4/pair-02/round-02/result.json) · 逐步时间记录（本机记录）<!-- build/bench/D2-opt1-formal-pairs-s4/pair-02/round-02/runner.log --> · [强干扰回执](../实验数据/d2-first-three/D2-opt1-formal-pairs-s4/background-02/result.json)

从输入到失败共 411.08 秒，双夹爪仍持箱，末帧水平距目标 1214.21 毫米，不计为释放后的落点误差。这一对共完成前六个连续子任务，原失败保留在正式分母。[连续两箱汇总](../实验数据/d2-first-three/D2-opt1-formal-pairs-s4/result.json)

### Opt1 强干扰五对搬运的最终结局

五对试验均有完整负载回执，10 条中文指令均已提交。7 箱通过四步、抬升、释放、稳定和水平误差验收，3 对连续完成全部八步。7 个成功试次的端到端耗时中位数为 826.11 秒，落点误差中位数为 2.499 毫米。三个失败试次均记录到 DeepSeek 请求响应提前结束。除前述第 2 对第 2 箱外，第 5 对第 1 箱已完成携箱导航，放置未完成；第 5 对第 2 箱已提交指令，生成计划前报错，没有工作流编号。这两次失败均未产生可用于评价成功放置的落点。最后一箱没有可恢复的首份计划，20 条空载与强干扰指令中可审计首份计划 19 条。[五对逐轮结果](../实验数据/d2-first-three/D2-opt1-formal-pairs-s4/result.json) · [第 5 对第 1 箱](../实验数据/d2-first-three/D2-opt1-formal-pairs-s4/pair-05/round-01/result.json) · [第 5 对第 2 箱](../实验数据/d2-first-three/D2-opt1-formal-pairs-s4/pair-05/round-02/result.json) · 首份计划归档覆盖（本机记录）<!-- build/bench/D2-opt1-KVM-waypoint3-r1/exp_a/plan-audit-coverage.json -->

随后含糊指令试验 10/10 通过。实验场景已停止后，客户机串口留在多行输入提示符，第一次正常关机超时。核对客户机身份、一次性磁盘快照及空闲物理仿真后释放旧客户机，另启同规格 Opt1 复测强干扰并发。关机脚本现会取消多行输入，并用分段回显测试确认完整命令已被客户机解释。两次关机记录分别归档。[含糊指令](../实验数据/d2-first-three/D2-opt1-formal-F4-ambiguous/result.json) · 首次关机超时（本机 `build/bench/D2-hwaccel-verification/opt1-formal-release.log`） · 客户机释放回执（本机 `build/bench/D2-opt1-KVM-waypoint3-r1/exp_a/scene-release.json`） · 独立客户机启动证据（本机记录）<!-- build/bench/D2-opt1-resident-direct-r2-warmup/exp_a/boot-evidence.json -->

### Opt1 抓箱断线试验的六次注入与一次注入前失败

前六轮在已绑定工作流的抓取执行中切断 Pilot（机器人执行代理）的连接。代理用 1.23 至 1.37 秒重新上线，六次均由原执行编号完成，重复执行数为零。地图更新时，物理轨迹也记录到双爪接触和至少 80 毫米的抬升。第七轮在 10.75 秒时获得计划，空载导航完成。随后抓取子任务请求 DeepSeek 时等待响应头超时，工作流在 346.52 秒时失败。故障代理未观察到可注入的抓取执行，也没有切断连接。这一轮保留在端到端失败记录中，首批结束时距设计要求的十次实际断线还差四次。续跑按已实际断开的不同执行编号计算缺额，另建批次保留原始分母。[七轮回执](../实验数据/d2-first-three/D2-opt1-fault-only-F2/result.json) · 第七轮日志（本机记录）<!-- build/bench/D2-opt1-fault-only-F2/workflow-07/round-01/runner.log --> · [第七轮动作结果](../实验数据/d2-first-three/D2-opt1-fault-only-F2/workflow-07/round-01/result.json)

另建同配置客户机后，四次补测均已完成。Opt1 两批合计提交 11 条指令，10 次实际切断抓取连接，10 次均由原抓取执行编号完成抓取，随后整个搬运工作流完成，未产生重复执行。重连耗时 1.23 至 1.96 秒。10 次在地图更新时间均对齐了同一场景的物理轨迹，箱心偏差不超过 5 毫米，且抓取已完成、双爪接触、箱体抬升至少 80 毫米。此时 Opt1 的 25 个正式对照工况均已取足设计轮数。[补测四轮](../实验数据/d2-first-three/D2-opt1-fault-only-F2-r2/result.json) · 客户机与场景释放回执（本机记录）<!-- build/bench/D2-opt1-fault-only-warmup-r2/exp_a/scene-release.json -->

### Fair 抓箱断线试验的计划解析失败

首批三次实际断线后，原抓取执行均完成，地图与物理轨迹均通过同一项同步核验，没有重复执行。第 4 条自然语言指令在 8.55 秒时获得初次方案，随后模型生成的子任务列表不是合法的 JSON（结构化数据格式）。两次协议纠正机会耗尽，工作流在 23.15 秒时结束，没有生成子任务，底盘路径长度为 0 米。这轮没有可切断的抓取连接。场景和客户机均已释放。续跑在独立目录中沿用同一条提示、相同的纠正次数和物理参数，补测尚缺的七次故障注入。[首批汇总](../实验数据/d2-first-three/D2-fair-fault-only-F2/result.json) · [第 4 轮原始动作记录](../实验数据/d2-first-three/D2-fair-fault-only-F2/workflow-04/round-01/result.json) · 模型错误和时间线（本机记录）<!-- build/bench/D2-fair-fault-only-F2/workflow-04/round-01/runner.log --> · 释放回执（本机 `build/bench/D2-fair-fault-only-warmup/exp_a/scene-release.json`）

Fair 补测的 7 次均已完成。合并两批，11 条指令中有 10 次在运行中的抓取执行上实际切断连接。10 次均在 1.25 至 2.50 秒内重新上线，原抓取执行和后续搬运全部完成，重复执行为零。10 次地图观测均有同代物理轨迹证实双爪接触和抬升。Linux 的相同试验中，10 次实际断线有 9 次取得同一抓取完成证据，另一次工作流停留在暂停状态。三组第一阶段正式清单累计 71 个工况已采足，保留了动作、模型调用和故障恢复的真实失败。2026 年 12 月 11 日 00:07 末批退出，释放回执与物理端空闲状态一致。[Fair 补测七轮](../实验数据/d2-first-three/D2-fair-fault-only-F2-r2/result.json) · 末批场景和客户机释放（本机记录）<!-- build/bench/D2-fair-fault-only-warmup-r2/exp_a/scene-release.json --> · [Linux 断线原始记录](../实验数据/d2-first-three/L0-stock014-pilot-reconnect/result.json)

## 途中停止的独立核验

原实验 F 在状态变成 `interrupted`（编排终止）时写入成功。首次硬件加速套件里，从提出停止到稳定后底盘的水平位移为 12.35 毫米，超过设计上限。重读技能事件发现，空停止理由生成合法的 `FollowRoute`（执行路线或保持的能力调用），模式为 `safe`（进入保持），原处理器却用理由字符串是否非空来选择分支，于是转去执行路线，返回 `ROUTE_UNKNOWN`（找不到该路线）。技能最终报告 `physical_state=unknown`，即物理保持状态未经确认。原实验（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_f/result.json`） · 复核轨迹和停止事件（本机 `build/bench/D2-opt1-stop-10/result.json`）

修改后的导航处理器按输入契约检查理由字段和模式字段是否存在，再调用原有的安全保持接口并读取真实的 `in_hold` 回执。回归覆盖空理由、非空理由、底层确认、底层未确认以及普通路线共五种情况。原版本在第一个有效空理由用例进入错误分支，修改后五项通过。带补丁的 3 秒预算私有镜像已逐字节回读。在线严格判据同时要求发出停止前已经运动、技能明确回报安全保持、最终稳定后位移小于 5 毫米。接口返回耗时与物理滑行分别记录。[处理器补丁](../../../platform/guest/patches/ability/navigation-stop-dispatch.patch) · 修改前回归（本机 `build/bench/D2-hwaccel-verification/stop-dispatch-before.log`） · 修改后回归（本机 `build/bench/D2-hwaccel-verification/stop-dispatch-after.log`）

旧版共实际触发 10 次急停，前 8 次后有一次在创建下一轮场景时读取设备快照超时，尚未发送该轮停止命令。恢复后独立补测 2 次，保留两个目录。10 次里技能确认安全保持为 0/10，以请求时刻为起点的滑行小于 5 毫米也为 0/10。距离范围 9.74 至 352.81 毫米，中位数 17.29 毫米。宿主机在 9 次的观测窗口内看到了保持标志由假变真，从请求到首次观测到保持的中位时间为 188.86 毫秒（范围 133.68 至 583.53 毫秒）。这 9 次从首次观测到保持至最终快照的额外水平位移均小于 0.001 毫米。剩下 1 次到最后采样时仍在运动，不能给它计入“保持后滑行”。这些结果把指令分派和制动前等待与保持后的运动区分开来，快照的采样间隔限制了保持生效时刻的分辨率。前八次逐轮计算（本机 `build/bench/D2-opt1-stop-10/hold-metrics.json`） · 两次补测（本机 `build/bench/D2-opt1-stop-10-resume/hold-metrics.json`）

Linux 同规格虚拟机的启动探针使用与 StarryOS 相同的 KVM、宿主处理器型号、一个虚拟处理器、4 GiB 内存和虚拟固态硬盘控制器。Linux 内核已只读挂载客户机磁盘、进入命令行，实读到平台启动文件。这只验证在此机上启动同规格 Linux 的可行性。设计中的 D2-Board 还须在相同硬件配置下运行原版 Linux 平台和完整受管的 StarryOS，并分别测量两者的真实工作负载。启动参数和结果（本机 `build/bench/D2-Board-linux-boot-probe/result.json`） · 串口原始日志（本机 `build/bench/D2-Board-linux-boot-probe/serial.log`）

## Fair 组恢复官方时间预算

Fair 关闭具身内核设备，采用一个虚拟处理器、4 GiB 内存、硬件虚拟化及双臂路点补丁，把每次逆运动学预算从诊断镜像的 24 秒降回发行版的 3 秒。预热 75.5 秒，实体编号提示的可审批计划 8.49 秒到达，24.56 秒出现首动，193.43 秒完成四个真实技能。3807 帧记录测得抬升 316.82 毫米、落点误差 1.328 毫米、双爪释放，独立采样误差为 1.329 毫米。729 次求解全部成功，迭代 47504 次，累计 9.505 秒。服务端工作流从创建到结束 184.038 秒，历史 Fair 软件模拟同口径 4290.299 秒，组合优化后本轮缩短 95.71%。与历史原生 Linux 的 196.10 秒对比，端到端少 2.67 秒，当前重复数和硬件条件不足以认定 Fair 系统性领先。实际工作流及 3807 帧汇总（本机 `build/bench/D2-fair-KVM-waypoint3-r1/exp_a/result.json`） · 独立观察和同一时钟的时间戳（本机记录）<!-- build/bench/D2-fair-KVM-waypoint3-r1/exp_a/supplemental-observation.json --> · 求解记录（本机 `build/bench/D2-fair-KVM-waypoint3-r1/exp_a/ik-terminal.json`）

首轮搬运完成后，串口在一条求解记录中间插入了网关访问日志，旧采集器的逐行解析因此失败，外层会话结束后一次性虚拟机退出。原始串口仍保存了该条记录的前后片段，核对插入的完整访问日志后恢复了全部 729 条无重复记录。工作流和物理测量在该错误之前已落盘。核实运行时场景编号、工作流终态、双爪释放和机器人保持标志后，释放该轮自有场景。后续采集器直接传送客户机中的原始诊断字节并校验文件摘要，避免日志交错破坏数据。本轮释放凭据（本机 `build/bench/D2-fair-KVM-waypoint3-r1/exp_a/scene-release.json`） · [采集器](../../../build/bench/D2-hwaccel-verification/trace_exact.py)

同样的 Fair 镜像在全新客户机再跑一次，预热 75.7 秒，提示至计划 10.99 秒、至首动 30.30 秒、至完成 237.00 秒。四步成功，抬升 316.74 毫米，4579 帧得出的误差为 1.501 毫米，独立采样为 1.501 毫米。服务端工作流为 225.812 秒。直接通过串口按序分块读取、以完整文件摘要验算并按工作流时间筛选，得到 730 次成功求解，迭代 47273 次、累计 11.00 秒。同配置两轮均达到落点标准，但整箱时长相差 43.57 秒。第二轮期间宿主还准备了 Linux 发行包，属于额外的宿主活动。第二轮工作流（本机 `build/bench/D2-fair-KVM-waypoint3-r3/exp_a/result.json`） · 独立观察（本机记录）<!-- build/bench/D2-fair-KVM-waypoint3-r3/exp_a/supplemental-observation.json --> · 限定于该工作流的原始求解记录（本机 `build/bench/D2-fair-KVM-waypoint3-r3/exp_a/ik-terminal.json`） · [校验程序](../../../build/bench/D2-hwaccel-verification/trace_console.py)

修复后的 Fair 首次在线急停收到 `safe=true`（技能确认安全）和 `physical_state=hold`（仿真器报告保持），编排终态为 `stopped`。接口接收回执为 45.25 毫秒，从请求到观测到保持为 232.36 毫秒。请求至最终位置仍滑行 21.523 毫米，首次观测到保持后的额外水平位移约为 0.000002 毫米。空理由分派错误已修复，请求链路的制动前延迟仍需单独评价。Fair 另外实际执行了设计 S1 中原脚本遗漏的三类单项能力。机械臂回到运输姿态用了 1.004 秒，双爪开合为 0.623 秒，按该轮实时物体位姿生成抓取候选为 1.965 秒，三个调用均取得成功终态。在线急停与运动轨迹（本机记录）<!-- build/bench/D2-fair-KVM-waypoint3-suite-r1/stop-patch-probe/hold-metrics.json --> · 能力输入和真实返回值（本机 `build/bench/D2-fair-S1-extra-probe/result.json`）

历史 L0 安装的发行标签为 `0.1.0-musl.3`，安装清单注明其上游基础安装包为 `0.1.0`。musl 和 glibc 均为 Linux 的 C 语言运行库，二者及随包组件的差别都会影响比较。设计稿指定平台 `0.1.4`。已校验仓库缓存的官方 Linux 安装包，SHA-256 为 `a04619de414f08666ad3aa0d3236d3a9613bce64146cd54937f91d3c63365c1d`，在独立目录完成原版安装。首次安装在仿真运行时自检阶段报告缺少精确版本 Python 3.10.19，补装到本实验的解释器目录后，官方安装器报告就绪。旧平台及其默认项目未作修改。后续同版 Linux 结果与历史 196.10 秒分开报告。[StarryOS 的版本和摘要锁定](../../../platform/guest/bundle.lock) · [Linux 安装参数](../../../build/bench/D2-hwaccel-verification/install_stock.py)

## 同版 Linux 的启动与读取方式

以下命令使用本机经摘要验证的官方 0.1.4 包和独立安装目录。网关端口为 19300，仿真运行时为 19336。官方管理器启动服务端及网关，评测程序在建立场景时按需启动仿真运行时、机器人代理和能力进程。默认项目与宿主已有的 8036 端口仿真器相互独立。管理员口令写入该私有试验目录，文件仅实验账户可读。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
W=build/bench/D2-hwaccel-verification
L=/tmp/eos-linux014-qualified/install
python3 -Bu "$W/stock_control.py" start
TAG="L0-014-$(date +%s)"
read -rs -p 'DeepSeek key: ' DEEPSEEK_API_KEY; echo
export DEEPSEEK_API_KEY
python3 -Bu scripts/bench/exp_a_latency.py --target linux --stage-tag "$TAG" \
  --studio-url http://127.0.0.1:19300 --runtime-url http://127.0.0.1:19336 \
  --password-file "$L/admin-password" --mode live-ai --llm-model deepseek-flash
unset DEEPSEEK_API_KEY
python3 -Bu "$W/suite.py" --linux "$L" --tag "$TAG-six"
python3 -Bu "$W/design_suite.py" --linux "$L" --tag "$TAG-formal" --only acdefb
python3 -Bu "$W/stock_control.py" stop
```

`--tag` 或 `--stage-tag` 是输出目录的唯一名称。`--only` 是依次执行的实验字母。`suite.py` 先逐项试跑 A 至 F，每完成一项写出 `a-audit.json` 等核验文件。`design_suite.py` 则按正式轮数多次调用原实验。原始时延见实验 A 的 `s1_abilities`（各类能力）和 `s2_skill_nav`（固定导航）。实验 B 的 `loads` 按空载和脚本加压保存每轮四步终态、误差、抬升、释放及轨迹。实验 C 的 `freshness_gate` 保存门控结果，检查未过期阈值、实际下发指令和实测漂移。实验 D 的 `samples` 按每项任务自己的截止时间重算按期率。实验 E 的 `trajectory_file` 指向带时间戳的逐帧轨迹。实验 F 同时读 `stop.outcome`、保持标志和底盘轨迹，进行前述两种距离核验。[正式轮数驱动](../../../build/bench/D2-hwaccel-verification/design_suite.py) · [官方 Linux 启停封装](../../../build/bench/D2-hwaccel-verification/stock_control.py)

Fair 的并发实验也完成了两种入口核验。通过机器人代理调试接口同时发起三项调用，空载和脚本加压均只成功 1/3。改用能力框架的客户机本地入口后，空载与客户机加压各 30 轮，每种工况 90/90 项成功且按期。空载延迟中位数 26.50 毫秒，第 99 百分位 178.67 毫秒（整轮重采样的 95% 区间 63.03 至 236.80 毫秒）。客户机加压时相应为 103.31、538.79 毫秒（206.41 至 743.30 毫秒）。Fair 和 Opt1 在加压下的尾部区间重叠，且两组运行时实际保护的线程数没有形成设计的受管对照。Fair 逐调用记录（本机 `build/bench/D2-fair-KVM-direct-30/result.json`） · 整轮重采样计算（本机 `build/bench/D2-fair-KVM-direct-30/round-bootstrap.json`）

固定四步搬运的原始轨迹还支持独立检查放置稳定时间。由最后一帧向前逐帧回溯，两侧均无接触、箱体各轴距离最终位置均在 1 毫米以内、相邻采样间隔不超过 0.5 秒，即计入连续稳定时间。Fair 空载为 37.48 秒，脚本加压 51.22 秒。Opt1 相应为 34.39、49.57 秒。这些数值均来自放置完成当轮的观测窗口。Fair 空载（本机记录）<!-- build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_b/trajectories/traj_idle_r1.settling.json --> · Fair 加压（本机记录）<!-- build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_b/trajectories/traj_s4_r1.settling.json --> · Opt1 空载（本机记录）<!-- build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_b/trajectories/traj_idle_r1.settling.json --> · Opt1 加压（本机记录）<!-- build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_b/trajectories/traj_s4_r1.settling.json -->

Fair 的单轮急停之后又独立重复了 10 次。全部在实际运动后提交，10/10 次技能明确确认安全保持。请求到首次观察到保持的中位数为 202.72 毫秒，范围 141.60 至 619.29 毫秒。请求发出到最终停稳的距离为 9.55 至 70.79 毫米，中位数 16.97 毫米，严格按这一较保守口径通过 0/10。从首次采到保持到最终快照，10/10 次附加位移均小于 0.001 毫米。修复对象是“能否实际执行保持并取得可信回执”。若验收要求操作者下达停止后总滑行小于 5 毫米，还需缩短停止请求经过服务端、代理和技能的传递时间。这批校准使用原脚本的空载底盘，设计中的携箱急停另列。10 次原始回执（本机 `build/bench/D2-fair-stop-10/result.json`） · 10 条逐轮运动边界（本机 `build/bench/D2-fair-stop-10/hold-metrics.json`）

对“落点误差”还可以做三维复核。原脚本计算水平面上的箱体中心偏差。若取设计参考箱体中心高度 0.320 米，把竖直误差也计入欧氏距离，Opt1 仅启用硬件加速的一轮为 1.473 毫米，叠加路点补丁的一轮为 2.020 毫米。Fair 的两轮分别为 1.380、1.548 毫米。四轮的箱体中心均比参考高度低约 0.376 毫米，两种口径均在 5 毫米以内。槽位模型的几何原点与箱体应落稳的中心高度是两个不同参照量。Opt1 末态坐标（本机 `build/bench/D2-opt1-KVM-waypoint24-r1/exp_a/result.json`） · Fair 第一次末态（本机 `build/bench/D2-fair-KVM-waypoint3-r1/exp_a/result.json`） · Fair 第二次末态（本机 `build/bench/D2-fair-KVM-waypoint3-r3/exp_a/result.json`）

## 从已锁定的发行包重建

本实验机器已经准备好 Linux 构建工具、固件和两个平台组件。新建 StarryOS 镜像时先执行前述 Linux 终端环境设置，给每个变体各选一个空目录和端口。下面以 Opt1 为例。编译特性 `starry-kernel/embodied` 启用具身设备，构建 Fair 时执行 `unset FEATURES`。参数 `--python-root` 指向随客户机封装的 CPython 3.13，`--smp 1` 将客户机限制为一个虚拟处理器，两个 `--*-bin` 指定本机已经构建好的能力框架和机器人实例启动器。其余 `--compat` 选项分别启用服务端、机器人代理、能力进程适配以及本文的双臂路点优化。构建适配会对能力包一并应用导航停止分派修复。两个新增补丁已在官方 0.1.4 安装器实际装出的原始软件包上分别通过补丁适用性检查。

```bash
export FEATURES=starry-kernel/embodied
export LIBCLANG_PATH="$HOME/.local/opt/libclang"
PY313_ROOT=$(readlink -f "$HOME/.local/share/uv/python/cpython-3.13-linux-x86_64-gnu")
bash scripts/democtl.sh prepare \
  --archive build/downloads/semantic-0.1.4-linux-x86_64.tar.gz \
  --python-root "$PY313_ROOT" --config build/guest.env --smp 1 \
  --ability-framework-bin "$PWD/build/ability-framework/build/linux/x86_64/release/AbilityFramework" \
  --robot-instance-bin "$PWD/build/semantic-deployment/semantic-robot-instance" \
  --compat server --compat pilot --compat ability-worker --compat waypoint-ik
bash scripts/democtl.sh start-test
```

重新准备 Linux 官方包时，可在新的临时目录中解包，项目的版本锁用于验证原始归档。以下准备过程适用于本报告约定的新试验目录，已安装的本机实例可直接运行上一节的启动命令。Linux 原生能力框架使用 Python 3.13.15，官方物理运行时另外指定 Python 3.10.19。`UV_PYTHON_INSTALL_DIR` 指向本试验的解释器目录，`UV_CACHE_DIR` 指向试验缓存。两项均属于 uv（用于安装 Python 与依赖包的工具）的配置。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
set -e
Q=/tmp/eos-linux014-qualified
mkdir -m 700 "$Q"
mkdir -m 700 "$Q/release" "$Q/isolated-home" "$Q/managed-python"
printf '%s  %s\n' a04619de414f08666ad3aa0d3236d3a9613bce64146cd54937f91d3c63365c1d \
  build/downloads/semantic-0.1.4-linux-x86_64.tar.gz | sha256sum --check
tar --no-same-owner -xzf build/downloads/semantic-0.1.4-linux-x86_64.tar.gz -C "$Q/release"
HOME="$Q/isolated-home" UV_PYTHON_INSTALL_DIR="$Q/managed-python" \
  UV_CACHE_DIR="$Q/isolated-home/uv-cache" "$Q/release/bin/uv" python install 3.10.19 3.13.15
python3 -Bu build/bench/D2-hwaccel-verification/install_stock.py new
```

## 同版 Linux 与 StarryOS 的单箱时间差

用官方 0.1.4 安装器在 Linux 原生环境执行相同编号指令，模型给出计划用时 9.23 秒，底盘首次运动发生在 27.47 秒，四步终态用时 180.95 秒。按服务端记录，四次技能从创建到末次更新分别为 12.39、61.01、32.19 和 44.17 秒，其余时间包括生成、审批、子任务编排和终态轮询。箱体抬升 316.85 毫米，最终水平误差 1.373 毫米。3593 帧独立于技能返回码的物理采样中，双爪释放后的连续稳定窗口为 26.63 秒。计时起点在创建会话前，包含一次创建会话的开销，预热和终态后的模型用量查询单列。自然语言结果（本机 `build/bench/L0-KVM-comparison-S3/exp_a/result.json`） · 四步服务时间戳（本机 `build/bench/L0-KVM-comparison-S3/exp_a/service-timestamps.json`） · 物理稳定窗口（本机记录）<!-- build/bench/L0-KVM-comparison-S3/exp_a/s3-trajectory.settling.json -->

对照同一编号提示，Fair 的两轮分别比这一次 Linux 多 12.48 秒（6.9%）和 56.05 秒（31.0%），落点分别相差 −0.044 和 +0.129 毫米。原生 Linux 使用宿主可用的处理器资源，StarryOS 使用一个虚拟处理器。这些数值说明当前部署的实际体验。固定硬件的操作系统优劣、总体成功率和极端时延需要另行验证。KVM 消除的动态翻译开销使物理运动的等待大幅缩短。剩下的数十秒差异还包含场景物理推进、模型响应以及调度和轮询，现有时间戳无法逐项做因果分摊。Fair 第一次（本机 `build/bench/D2-fair-KVM-waypoint3-r1/exp_a/result.json`） · Fair 复验（本机 `build/bench/D2-fair-KVM-waypoint3-r3/exp_a/result.json`）

## 强干扰与同规格客户机的复核方式

正式强干扰测试先在被测操作系统内启动四路计算、一项以 1 MiB 为单位增长并以 128 MiB 为上限循环的内存负载、后台路径规划、网页快照请求及三维模型下载。GLB 是二进制 glTF 三维场景文件。控制器校验文件头和实际字节数。前台与后台使用不同的路径规划请求，避免同时向机器人发出两个运动命令。原生 Linux 的预检中有 16 次后台规划、5 次快照和 5 次完整模型下载，共 60,199,940 字节，三类请求均零错误。预检用于证明负载能运行。模型下载通过网页接口完成，未测浏览器的图形渲染。[预检原始计数](../实验数据/d2-first-three/L0-S4-validation/result.json) · [负载发生器](../../../build/bench/D2-hwaccel-verification/load_worker.py)

同规格 Linux 客户机使用 1 个虚拟处理器、4 GiB 内存、硬件虚拟化以及与 StarryOS 相同的宿主物理仿真器。首次启动后网页和数据库可用，机器人代理未上线，七项能力均未就绪，等满 300 秒终止。能力框架读取系统信息时因精简镜像的发行版标识不完整而中止。已向专用镜像补入发行版标识并回读核对。启动成功、工作进程就绪和带有物理结果的搬运采取三个独立判据。首次失败及实例回收（本机 `build/bench/D2-Board-Linux-stock014-r1/result.json`） · 客户机启动记录（本机 `build/bench/D2-Board-Linux-stock014-r1/serial.log`） · [镜像构建](../../../build/bench/D2-hwaccel-verification/stage_board.py)

## 仿真器一致性与首字时间

原生 Linux 与 StarryOS 的宿主仿真器均报告 MuJoCo 3.4.0 和插件版本 0.4.0-dev。逐文件比较，机器人与场景目录的 38 份 JSON、XML 和 URDF 配置完全相同。URDF 是机器人关节和连杆的描述格式。48 个插件 Python 源文件中有 6 个不同，内容涉及资源路径校验、跨系统停止服务和渲染后端选择。两套 `libmujoco.so.3.4.0` 动态库的文件摘要也不同。共享仿真器由 Python 3.13 驱动，原生官方安装器使用 Python 3.10。故两组原生部署的秒数可以对照，差值同时包含执行环境差异。同规格客户机实验共用端口 8036 上同一物理进程，消除了上述差异。原始配置文件摘要（本机 `build/bench/D2-hwaccel-verification/host-scene-models.json`） · 插件源文件摘要（本机 `build/bench/D2-hwaccel-verification/host-runtime-code.json`） · 引擎二进制摘要（本机 `build/bench/D2-hwaccel-verification/host-physics-engine.json`）

从持久化会话事件可补测服务端首段可见文本时间。取同一会话、同一模型运行中第一条带正文的 `message.delta`（增量文本事件），减去用户指令在同一服务端的入库时刻。Linux 首轮编号指令测得 1.139 秒，生成可审批计划用时 9.228 秒。前一项接近用户关注的 TTFT（发出指令至收到首个可见词元的时延，其中词元是模型处理文本的单位）。此处观测点为服务端，未计入浏览器接收与绘制，也无法观测模型供应商内部产生第一个词元的时刻。同会话事件时间戳（本机 `build/bench/L0-KVM-comparison-S3/exp_a/visible-text-time.json`） · [读取脚本](../../../build/bench/D2-hwaccel-verification/visible_token.py)

## 六类脚本各自占用的时间

下表以驱动程序的单调时钟计时，单位为秒。每个字母各启动一次原脚本，包含其准备、负载切换、轮询和写出结果的时间。B 在空载与脚本加压下各搬一箱。秒数可以用来估算一次功能检查所需时间。

| 平台 | A 能力与导航 | B 两箱固定搬运 | C 视觉 | D 并发 | E 运动 | F 故障 | 六项合计 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Linux 原生 0.1.4 | 22.2 | 366.0 | 15.9 | 61.1 | 20.8 | 12.8 | 498.9 |
| StarryOS Fair，3 秒求解预算 | 37.5 | 487.7 | 23.0 | 243.3 | 37.1 | 21.7 | 850.3 |
| StarryOS Opt1，24 秒求解预算 | 41.9 | 467.6 | 33.4 | 242.4 | 40.5 | 19.1 | 844.9 |

这里有两种性质不同的等待。B 主要在执行和观测实际运动。D 的机器人代理调试入口每次并发提交三个调用，各组都仅返回一个成功，另外两项等到超时。Linux 的每个并发窗口等待约 30 秒，StarryOS 的等待上限为 120 秒。空载和加压各经历一个窗口，仅这个脚本的超时设置就使合计时间多约 181 至 182 秒。该差额不能当作算法计算时间。Linux 各项计时（本机 `build/bench/L0-KVM-comparison-suite-r1`） · Fair 各项计时（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1`） · Opt1 各项计时（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1`）

另从物理轨迹计算了持箱和放稳两个时间窗。持箱要求两侧夹爪均报告接触，箱体比该场景初始高度至少高 80 毫米，连续样本间隔最多 0.5 秒。放稳要求双爪都已释放，箱体三个坐标分别保持在终点的 1 毫米范围内。编号提示下，Linux 的最长连续抬箱观测为 67.11 秒，Opt1 路点优化后为 54.51 秒，Fair 两轮分别至少 42.10 和 48.48 秒。Fair 的五次设计原句复验中，最短持箱窗口为 77.85 秒，最短释放后稳定窗口为 28.48 秒。低频观测允许漏掉短暂变化，以上是指定采样间隔下的结果。逐次物理时间窗（本机 `build/bench/D2-hwaccel-verification/lift-and-release.json`）

## 原生 Linux 短指令的抓箱失败

第 3 次短指令在 10.76 秒时生成了计划，28.42 秒时出现首次运动。空载导航成功。随后夹持动作中，左钩承重比例约为 1.00，右钩未接触，右侧竖向支撑为 0。两侧报告夹持接触，仍不足以保证钩部承重。技能要求先试抬 40 毫米，内部反馈只抬起 4.33 毫米，报告箱子未跟随工具，转入保持。独立轨迹按其采样基线记录的最大抬升为 2.95 毫米，两种观测都远低于完整搬运的 80 毫米门槛。

前三轮的抓取技能版本、箱体标识、两只工具、最小抬升 80 毫米和自动选择策略一致。前两轮首次试抬 40 毫米时，两侧钩均接触，实际抬升约 40 毫米。第三轮只有左钩接触。第三轮对箱体类别的文字提示为 `large_tote`，前两轮为 `tote`，位姿提示也不完全相同。日志直接确认了右钩未能承重，但这三次试验未单独控制类别或位姿提示，不能断定是哪一个输入造成差异。[三轮实际输入与试抬反馈](../实验数据/d2-first-three/L0-design-short/grasp-input-comparison.json)

重新接近时，左钩在规划起点与箱体碰撞，三个候选策略均失败。机器人技能最终返回 `AGENT_ABORTED_GRASP`（终止本次抓取），工作流以 `execution_state_unknown`（上层未能确认执行的物理终态）暂停。106.4 秒是测试检测到持续暂停的时间，这一轮没有发生携物导航或放置。暂停时的 1208 毫米是箱子仍在来源附近时到目标槽的距离，不应纳入成功放置的误差分布。基准驱动请求结束工作流时收到 `OPERATOR_CONFIRMATION_REQUIRED`（需要操作员确认），私有仿真实例已由官方停止入口回收。保留原工作流和技能记录，后续独立试次可使用新仿真场景。[第三轮完整结果](../实验数据/d2-first-three/L0-design-short/round-03/result.json) · [抓取事件与传感器反馈](../实验数据/d2-first-three/L0-design-short/round-03/grasp-events.json) · 驱动记录（本机 `build/bench/D2-hwaccel-verification/Linux-short.log`）

## 如何归因优化效果

在同为 Opt1、同为单次求解 24 秒预算的试次中，仅打开 KVM，工作流服务耗时已经从 5290.78 秒降至 229.38 秒，落点误差从 76.44 降至 1.425 毫米。因此，几十毫米的主偏差在应用路点补丁前已经消失。随后引入双臂路点补丁，求解迭代数和累计求解时间继续减少，这一轮的误差为 1.984 毫米。单轮之间的小幅波动不能证成补丁还会把误差从毫米级进一步降低。其可复验的贡献是更少的迭代以及在原版 3 秒预算下完成搬运。机器人速度上限、抓取门槛、碰撞检查和目标槽位始终沿用实验设置。仅开启 KVM（本机 `build/bench/D2-opt1-KVM-S3-r1/exp_a/result.json`） · 再开启路点补丁（本机 `build/bench/D2-opt1-KVM-waypoint24-r1/exp_a/result.json`） · 原版预算的 Fair 复验（本机 `build/bench/D2-fair-KVM-waypoint3-r3/exp_a/result.json`）

## 单独启动六个实验和读取结果

下列命令使用 Bash。先按平台启动章节启动一套平台并确认机器人和技能就绪，再设置 `target`、`studio`、`runtime` 和 `pwfile`。前两项分别选择被测系统和平台网页网关，后两项分别是该试次的物理仿真器地址和本地管理凭据路径。以下选择独立的原生 Linux。测试 StarryOS 时将其改为 `target=starry`、`studio=http://127.0.0.1:$EMBODIED_STUDIO_PORT`、`runtime=http://127.0.0.1:8036` 和 `pwfile=$EMBODIED_GUEST_DIR/admin-password`。每项使用新标签，按顺序运行，确保同一机器人只服务于当前试次。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
target=linux
studio=http://127.0.0.1:19300
runtime=http://127.0.0.1:19336
pwfile=/tmp/eos-linux014-qualified/install/admin-password
tag="verify-$target-$(date +%s)"
base=(--target "$target" --studio-url "$studio" --runtime-url "$runtime" --password-file "$pwfile")
python3 -Bu scripts/bench/exp_a_latency.py "${base[@]}" --stage-tag "$tag-a" --load both --iters 30 --s2-iters 10
python3 -Bu scripts/bench/exp_b_pick_place.py "${base[@]}" --stage-tag "$tag-b" --load both --rounds 10
python3 -Bu scripts/bench/exp_c_vision_aoi.py "${base[@]}" --stage-tag "$tag-c" --iters 10 --stall-trials 10 --gate-mode both
python3 -Bu scripts/bench/exp_d_mixed_concurrency.py "${base[@]}" --stage-tag "$tag-d" --mode platform --via pilot --iters 30 --load both
python3 -Bu scripts/bench/exp_e_control_smoothness.py "${base[@]}" --stage-tag "$tag-e" --load both --rounds 10
python3 -Bu scripts/bench/exp_f_safety_fault.py "${base[@]}" --stage-tag "$tag-f"
```

`--stage-tag` 确定结果目录。A 的 `--iters` 是每类原子能力的重复数，`--s2-iters` 是导航重复数。B、E 的 `--rounds` 是每个负载条件的试次数。`--load both` 运行空载和脚本自身的加压条件。C 的 `--stall-trials` 是每种门控的过期注入次数，`--gate-mode both` 运行无门控与用户态门控，在有具身设备的 Opt1 上可用 `all` 增加内核门控。D 的 `--via pilot` 使用机器人代理调试入口。原生 Linux 可在同机改用 `--via direct` 直连能力框架，StarryOS 的直连测试须将客户端放在客户机内。F 原脚本一次覆盖一组故障样例，正式重复通过独立试次保存。真实自然语言的 A 使用前文的 `--mode live-ai`，加 `--save-s3-trajectory` 保存带单调时间戳的轨迹。这些参数均保留原始功能判据。

| 实验 | 结果文件中的位置 | 应核对的量 |
|---|---|---|
| A 响应时延 | `exp_a/result.json` 中的 `s1_abilities`、`s2_skill_nav`、`s3_live_ai` | 看每类实际成功数、计划、首动与终态的秒数。自然语言要核对四步状态、用量和物理结局。 |
| B 固定搬运 | `exp_b/result.json` 中的 `loads.<工况>.rounds` 和 `trajectory_file` | 逐轮查阶段数、抬升、夹爪、水平落点及连续稳定时间。路径效率用实际路程与基准长度一起解释。 |
| C 视觉新鲜度 | `exp_c/result.json` 中的 `vision_pipeline` 和 `freshness_gate` | 查取帧和定位的成功分母，分别计算过期帧的拦截数和真正发出运动并产生位移的次数。 |
| D 混合并发 | `exp_d/result.json` 中的 `platform.<工况>.samples` | 将每条成功响应的耗时与其截止期比较，失败和超时均计入提交总数。 |
| E 运动质量 | `exp_e/result.json` 中的 `loads.<工况>.rounds` | 核对导航误差和加加速度均方根。携物轨迹另按 B 的阶段时间戳切分，保留接触状态和采样间隔。 |
| F 故障 | `exp_f/result.json` 中的 `f1_safe_stop`、`f2_idempotency`、`f3_invalid_contract` | 检查发令前有真实运动、发令至稳定的滑移、保持反馈、重复执行数及非法参数是否被拦截。真实断线与含糊指令另有独立结果。 |

在本次工作区，补充实验都在 `build/bench/D2-hwaccel-verification`。例如以下命令按指定正式组整理已存在的结果，并核对一条完整轨迹中的双侧承重与放稳窗口。原始数据保存在 `build/bench`，其中文件名以 `.jsonl` 结尾表示每行一个独立样本。复现时应一并保留该目录，临时系统镜像和管理凭据位于实验机器本地。

```bash
w=build/bench/D2-hwaccel-verification
python3 "$w/formal_summary.py" L0-formal D2-opt1-formal D2-fair-formal
python3 "$w/settling.py" build/bench/L0-KVM-comparison-S3/exp_a/s3-trajectory.jsonl
python3 "$w/verify_report.py"
```

## Opt1 恢复 3 秒预算后的搬运与携物急停

Opt1 换回与官方一致的每次求解 3 秒预算，保留硬件虚拟化、双臂路点和停止分派补丁。客户机预热 75.7 秒。编号指令用时 227.68 秒，服务端从建立工作流到最终更新为 209.69 秒。平台观测到首段可见文本用时 13.00 秒，可审批计划用时 17.04 秒，首次物理运动用时 41.12 秒。这些计时窗口有重叠。730 次逆运动学调用全部成功，共 47,163 次迭代，累计调用时间 10.19 秒。四步完成，箱体抬升 316.69 毫米，落点误差 1.630 毫米。独立采样记录到两爪持续承重 99.35 秒和释放后持续稳定 31.00 秒。自然语言结果（本机 `build/bench/D2-opt1-KVM-waypoint3-r4/exp_a/result.json`） · 求解轨迹（本机 `build/bench/D2-opt1-KVM-waypoint3-r4/exp_a/ik-terminal.json`） · 首段文本时间（本机记录）<!-- build/bench/D2-opt1-KVM-waypoint3-r4/exp_a/visible-text-time.json --> · 物理窗口（本机记录）<!-- build/bench/D2-opt1-KVM-waypoint3-r4/exp_a/posture-windows.json -->

另起一轮先抓箱抬升，确认两侧接触，再启动限速 0.05 米/秒的携物导航。观察到底盘已移动超过 5 毫米后请求停止，技能确认保持，请求前最后一次位置观测到停止后的水平位移为 4.242 毫米。这次满足严格小于 5 毫米的判据。前述 10 次普通空载导航的速度、负载和运动状态不同。携物通过 1 次只能证明该情形可达，无法替代设计要求的 10 次重复。携物停止原始记录（本机 `build/bench/D2-opt1-3s-loaded-stop-check/result.json`） · 确认保持与滑移（本机 `build/bench/D2-opt1-3s-loaded-stop-check/hold-metrics.json`）

同规格 Linux 客户机的第 3 次准备已能启动能力框架，首项导航能力的官方启动文件需要 Bash（命令解释器），精简镜像缺少该程序，能力停在未激活状态。将发行版的 Bash 及已验证存在的动态库用于新的隔离镜像后，机器人代理上线，七项能力与三项官方技能就绪。第 4 次尝试预热 49.00 秒，模型生成计划并完成空载导航，抓箱失败，携物导航和放置随之停止。工作流在 56.05 秒返回失败，最大观测抬升仅 0.48 毫米，不能与成功完成四步的时间相比。这轮缺少技能内部的失败事件，无法把它归因于原生 Linux 第 3 轮的右钩问题。同规格 Linux 第三次准备（本机 `build/bench/D2-Board-Linux-stock014-r3/result.json`） · 第四次试次（本机 `build/bench/D2-Board-Linux-stock014-r4/exp_a/result.json`） · 实际硬件和回收记录（本机 `build/bench/D2-Board-Linux-stock014-r4/result.json`）

## 完整重复测量需要的墙钟时间

设计要求 B 在空载、强干扰下各搬运 10 箱，还要求两种负载各运行 5 对连续两箱，共计每个平台至少 40 次真实搬运。仅用已测的固定搬运功能试次估算前 20 箱，Linux 约需 61 分钟，Fair 约 80 分钟，Opt1 约 77 分钟。计算为 10 乘以两种负载各搬一箱的秒数之和。这个估算使用的是脚本加压，同系统内并行规划和模型下载会改变实际时间。另外 20 次自然语言搬运还包括模型规划和审批。预热、原子能力的重复采样、故障注入、失败诊断和隔离重启也各有时间成本。每个实际阶段的起止可结合阶段日志、试次结果和服务端时间戳核对。按时序记录的启动阶段（本机 `build/bench/D2-hwaccel-verification/matrix-events.jsonl`） · Linux 两种负载（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_b/result.json`） · Fair 两种负载（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_b/result.json`） · Opt1 两种负载（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_b/result.json`）

## 设计指标的计算口径

- **SR（任务成功率）**用达标箱数除以实际提交箱数。**GC（阶段完成率）**用实际完成的子任务数除以计划子任务数，单箱为 4 步、两箱为 8 步。连续两箱的平均链长取首次失败之前连续通过的步数，每对最多 8 步。中途暂停不算完成放置。
- **SPL（按路径效率加权的成功率）**在成功试次取参考长度除以参考长度与实际底盘路程中的较大值，失败取零。B 使用从重置点到抓取工位、再到放置工位的两段直线之和（本场景约 1.69 米）。空载与脚本加压的单次结果分别为 Linux 0.992 与 0.995、Fair 0.994 与 0.990、Opt1 0.991 与 0.987。自然语言脚本未计算相应参考长度时，该字段为空。[路径计算](../../../scripts/bench/exp_b_pick_place.py) · [物理轨迹计算](../../../scripts/bench/common.py)
- **P50（中位数）与 P99（第 99 百分位）**按观测值排序计算。三路并发共享同一轮负载，置信区间以整轮为单位，有放回地重抽 2000 次。**AI-DHR（能力请求截止期命中率）**以成功且在规定时限内返回的请求为分子，以全部请求为分母。源码中已有相反口径的字段要回到逐条记录核对。**DR（抗干扰退化比）**对延迟取强干扰值除以空载值，须指明使用中位数还是 P99、使用哪一种负载。[整轮重采样脚本](../../../build/bench/D2-hwaccel-verification/round_stats.py)
- **RMS Jerk（加加速度的均方根）**描述速度变化是否平滑，单位为米/秒³。它从仿真位姿的时间序列作差分得到，采样不均匀或漏帧会影响数值。**调度唤醒延迟**是控制线程实际开始运行时刻减去计划唤醒时刻，需要配对到同一线程、同一周期的内核证据。物理轨迹和网络请求响应时间各有观测用途，均不能填充缺失的内核唤醒记录。
- **SAR（陈旧感知动作率）**在设计中关注基于过期帧仍实际运动的比率。本文分别列门控是否拦截、是否发出运动以及是否观测到超过 1 毫米的位移。原脚本 `sar` 的计算是拦截占比，方向相反。**P2A（感知至动作时延）**需列清起止点。原脚本 `p2a_s` 测取帧与定位链路，缺少物理执行器首次动作时刻时只能报告该区间。[视觉试验实现](../../../scripts/bench/exp_c_vision_aoi.py)

## 内核参与程度和消融对照

消融实验指每次只关闭一项机制，并在其余条件相同的情况下重测。设计稿的 **CS** 是关闭系统从普通状态切换到高关键状态时对缓冲与加速仲裁的联动，**CM** 是关闭过载时对尽力而为后台任务的新缓冲拒收，**CA** 是将加速任务队列改为 FIFO（先进先出）。Opt2 要求真实图像工件进入内核的缓冲导入接口，路径规划、抓取候选和姿态任务进入加速作业队列。软件包能够打开设备只是前提。

先前在 Opt1 实际搬运期间读取的快照显示设备可用，ABI（应用二进制接口）版本为 1。注册任务数 `registered` 为 0，已导入缓冲对象数 `buffer_imported_objects` 为 0，已终结加速作业数 `accel_terminal` 为 0。本仓库公开头文件列有数值 1 的调度联动开关和数值 2 的缓冲策略开关，未列出第三个队列开关。原生能力框架内的计划与定位调用都可计时，但上述计数不支持将其结果归因于内核缓冲或加速仲裁。搬运期间内核快照（本机记录）<!-- build/bench/D2-opt1-KVM-waypoint24-suite-r1/kernel-during-b.json --> · [公开接口定义](../../../source/tgoskits/apps/starry/embodied-runtime/libembodied/include/embodied_uapi.h)

底层测试汇总工具还读取了已有的虚拟机日志，调度、缓冲和单核综合测试分别有 2、41 和 1281 条基准记录。独立加速测试缺少可汇总的对应日志。这些是底层工作负载的既有记录，与本次从自然语言出发的完整平台工作流分别计数。底层日志汇总（本机记录）<!-- build/bench/D2-hwaccel-verification/kernel-only-comparison.json -->

## Fair 在真实客户机竞争下的运行时间

在同一 Fair 客户机分别运行空载和强干扰，七类能力在两种条件下各成功 210/210 次，单段导航各成功 10/10 次。导航从提交到终态的中位数由 11.80 增至 42.78 秒（3.62 倍），到首次物理运动由 4.37 增至 28.76 秒（6.58 倍）。单次候选抓取位姿生成的中位数由 1.48 增至 11.25 秒。命名姿态请求由 0.60 增至 2.28 秒，夹爪开合由 0.59 增至 2.84 秒。两组使用同一套前台命令，强干扰组记录了四路计算和一项有界内存负载的启动配置，并实测了后台规划、快照与三维模型传输。该轮未保存各进程的处理器占用率。强干扰的四类基础能力与导航测试期间，后台共返回 874 次路径规划和 85 次完整模型下载。额外三类能力另有自己的后台计数文件。

这些数据把等待定位到运动启动以前和能力调用内部。单虚拟处理器上同时运行的后台规划、下载和计算都可能影响它们，当前组合负载不能把退化单独分摊给某一种后台任务。用于估算普通单箱体验时应查空载 S3 数据，用于判断竞争下的控制表现则应查相同强干扰条件下各平台的实测值。[七类能力与导航汇总](../实验数据/d2-first-three/D2-fair-formal/summary.json) · [基础能力测试的后台计数](../实验数据/d2-first-three/D2-fair-formal/exp_a_resident-background/result.json) · [额外三类能力的后台计数](../实验数据/d2-first-three/D2-fair-formal/exp_a_supplement_resident-background/result.json)

## 同一编号任务的 41.57 秒差在哪里

取 Fair 的第二次编号试验与同版本原生 Linux 各一次，将工作流绑定的四个执行编号逐一回查。技能计时从服务端创建执行记录到该执行末次更新。工作流内未落入四个技能的时间，按工作流总时长减去这四段之和得到。提示至终态另由试验机上的单调时钟测量，该总时长与服务端工作流时长的差值只作区间估计。下表中正差表示 Fair 较慢。Fair 服务时间戳（本机记录）<!-- build/bench/D2-fair-KVM-waypoint3-r2/exp_a/service-timestamps.json --> · 原生 Linux 服务时间戳（本机 `build/bench/L0-KVM-comparison-S3/exp_a/service-timestamps.json`）

| 环节 | 原生 Linux（秒） | Fair（秒） | Fair 减 Linux（秒） |
|---|---:|---:|---:|
| 空载导航至取货位 | 12.39 | 19.36 | +6.98 |
| 双臂抓箱 | 61.01 | 56.59 | −4.42 |
| 携箱导航至目标位 | 32.19 | 43.49 | +11.30 |
| 放箱与撤爪 | 44.17 | 57.34 | +13.17 |
| 工作流内四项技能以外的时间 | 21.93 | 34.32 | +12.39 |
| 提示至终态扣除工作流时长 | 9.27 | 11.43 | +2.16 |
| **提示至终态** | **180.95** | **222.52** | **+41.57** |

这个样本里，携物导航、放箱和工作流内四项技能以外的等待合计多用 36.85 秒。抓箱本身早 4.42 秒完成。若要继续缩短空载工况下的总时间，可以给这三处增设同一时钟的事件，分别记录导航指令排队与实际移动、下降与撤爪、前一技能终态与后一技能提交。这两次测量足以定位时间落在哪些区间；每个区间内部的调度、轮询和物理仿真开销仍需分开测量。两套部署的背景负载、处理器分配和仿真构建差异见前文。Fair 编号试次（本机 `build/bench/D2-fair-KVM-waypoint3-r2/exp_a/result.json`） · 原生 Linux 编号试次（本机 `build/bench/L0-KVM-comparison-S3/exp_a/result.json`）

## 强干扰时，底盘用了多少时间在移动

实验 E 让底盘前进约 0.5 米，再执行夹爪开合与机械臂姿态指令。复读 Fair 两种工况各 10 条轨迹，以底盘离开起点 1 毫米、并最终进入终点 1 毫米范围来界定行驶窗口，两端各保留一个相邻样本。窗口采用与原脚本相同的三阶差分计算加加速度。以下各列分别取 10 次试验的中位数，因此各段中位数相加可能与整轮中位数不同。[离线复算脚本](../../../build/bench/D2-hwaccel-verification/e_motion_window.py)

| Fair 的工况 | 整轮时间（秒） | 行驶前（秒） | 行驶窗口（秒） | 到达后至采样结束（秒） | 整轮加加速度均方根（米/秒³） | 行驶窗口内同一指标（米/秒³） |
|---|---:|---:|---:|---:|---:|---:|
| 空载，10/10 完成 | 14.42 | 4.68 | 3.78 | 5.95 | 23.18 | 45.97 |
| 同系统强干扰，10/10 完成 | 56.16 | 30.85 | 3.79 | 22.45 | 12.29 | 48.45 |

两种工况的行驶距离中位数都约为 0.499 米。强干扰使整轮多出约 42 秒，主要出现在底盘开始移动前和抵达后。用整轮全部样本计算时，较长的静止时段拉低了均方根。只取行驶段，强干扰数值略高。两组采样间隔的轮内第 99 百分位中位数分别为 52.17 和 52.77 毫秒。两组底盘终点误差中位数为 0.00279 和 0.00345 毫米；它们描述仿真底盘的定位，与前述箱体最终落点误差分别测量。[空载逐轮数据](../实验数据/d2-first-three/D2-fair-formal/exp_e/physical-motion-window.json) · [强干扰逐轮数据](../实验数据/d2-first-three/D2-fair-formal/exp_e_resident/physical-motion-window.json) · [强干扰并发计数](../实验数据/d2-first-three/D2-fair-formal/exp_e_resident-background/result.json)

## 重复正式试验与检验连续性

以下在仓库根目录执行。先启动要测的平台、确认本机独占对应的仿真器，并准备私有管理凭据。机器上的 StarryOS 试次目录含有 `continue-run.json` 和本次启动的 `run/pid`。将变量 `guest` 设为当前运行的试次目录，将 `DEEPSEEK_API_KEY_FILE` 设为仅本用户可读、内容仅一行密钥的文件路径。以下指令会真实调用模型并推动仿真场景，每个新标签单独存档。两个耗时最长的入口是 `design_suite.py` 中 20 次固定搬运和 `pairs.py` 中两种工况各 10 次自然语言搬运。

```bash
w=build/bench/D2-hwaccel-verification
guest="${EMBODIED_GUEST_DIR:?请先选择已启动的实验客户机}"
: "${DEEPSEEK_API_KEY_FILE:?请设置本机密钥文件路径}"
export DEEPSEEK_API_KEY_FILE
tag="formal-repeat-$(date +%s)"
python3 -Bu "$w/design_suite.py" --guest "$guest" --tag "$tag" --only acefb
python3 -Bu "$w/guest_framework.py" "$guest" "build/bench/$tag-direct-D" --iters 30 --resident
for load in idle s4; do
  python3 -Bu "$w/pairs.py" --guest "$guest" --tag "$tag-pairs-$load" --load "$load" --pairs 5
done
python3 -Bu "$w/f4_prompt.py" "build/bench/$tag-F4" --guest "$guest" --iters 10
python3 "$w/formal_summary.py" "$tag"
```

`--only acefb` 表示依次运行响应时延、视觉新鲜度、运动质量、故障注入、固定搬运，D 由客户机内的独立客户端完成。原生 Linux 将 `--guest "$guest"` 换为 `--linux "$EOS_BENCH_STOCK_ROOT"`，其中该变量指向上文的官方安装根目录；将 `--only` 取值改为 `acdefb` 即包含原生 D，无需运行客户机 D 的专用脚本。在三类混合能力调用中，客户机的 `--resident` 会同时启动计算、内存、路径规划和三维模型下载干扰。原生 Linux 的相同工况用 `python3 -Bu "$w/resident_direct.py" --linux "$EOS_BENCH_STOCK_ROOT" --out "build/bench/$tag-direct-D" --iters 30`。应查看 `platform.s4.interference_receipt.verified` 以及实际并行的计数。含糊指令使用前一步已配置好的模型。连续两箱从同一场景执行两次重置，每对的 `identity_before` 与 `identity_after` 分别记录提交前和完成后的平台、场景、机器人代理实例和实际进程号。StarryOS 当前在进程状态文件里将启动时钟字段报告为零，仍可核对前后进程号与虚拟机号。中间发生项目恢复、平台或代理身份不一致、或无法观测进程的试次都单独标记。强干扰还需核对后台活动与前台运行时间重叠。[重复测量调度](../../../build/bench/D2-hwaccel-verification/design_suite.py) · [连续两箱汇总](../../../build/bench/D2-hwaccel-verification/pairs.py) · [进程身份采样](../../../build/bench/D2-hwaccel-verification/pair_identity.py)

## 携箱急停的两个起算时刻

Fair 组按正式设计做了 10 次携物途中停止。每次先导航到箱前、真实抓箱，验证抬升超过 80 毫米并且双爪接触，然后以最高 0.05 米/秒提交携物导航。观测到底盘移动超过 5 毫米才发停止请求，最后核对技能的停止确认、物理保持状态、底盘位置及箱体接触。10 次均进入物理保持，终止后 10 次仍有双侧接触，箱心最低仍在 0.629 米附近。[逐轮结果](../实验数据/d2-first-three/D2-fair-formal/exp_f/loaded-stop/result.json)

| 起止点或判据 | 10 次实测 |
|---|---:|
| 发停止请求至接口应答，中位数（范围） | 50.96 毫秒（34.97–165.39） |
| 发停止请求至首次采样到物理保持，中位数（范围） | 335.19 毫秒（246.92–602.69） |
| 发请求前最近位置至静止，水平滑移中位数（范围） | 6.974 毫米（3.935–17.882） |
| 从请求起算，滑移低于 5 毫米 | 2/10 |
| 从首次采样到保持起算，滑移低于 5 毫米 | 10/10，最大 0.04975 毫米 |

设计稿的指标表从中止指令起算，F 的验收条款另写了触发保持以后。两种解释会改变验收结论。实际收到请求、接口返回以及物理层进入保持是三个时刻。接口应答后底盘仍可能继续移动，时长还受技能处理和物理快照采样间隔影响。空载导航的另一组 10 次试验也全部返回已停止，请求后滑移为 8.44–23.50 毫米，中位数 11.60 毫米。携箱停止距离和完成搬运后箱体的落点误差分别验收。[按物理轨迹划分时段](../实验数据/d2-first-three/D2-fair-formal/exp_f/loaded-stop/hold-metrics.json) · [空载停止与重复请求](../实验数据/d2-first-three/D2-fair-formal/exp_f)

在专用仿真实例上复测真实机器人代理断线时，Linux 用 `python3 -Bu "$w/reconnect_linux.py" --out "build/bench/$tag-reconnect"`。StarryOS 用 `python3 -Bu "$w/reconnect_starry.py" fair --run-id 2`，Opt1 将 `fair` 换为 `opt1`。每个重复使用新的正整数编号。客户机脚本从本实验的同组镜像复制独立磁盘，只调整测试代理的连接地址，并在自有仿真器空闲时预热。随后在真实抓取已启动时断开该测试代理的一条连接。检查结果中的原执行编号、同一请求的执行条数、重连后状态、同代地图修订号和地图箱体中心相对物理快照的毫米差。[Linux 故障脚本](../../../build/bench/D2-hwaccel-verification/reconnect_linux.py) · [StarryOS 故障脚本](../../../build/bench/D2-hwaccel-verification/reconnect_starry.py)

### F2 如何判定断线后是否恢复了同一次抓取

F2 是机器人代理（Pilot）在抓取中断开私有连接、重新上线后的恢复实验。平台仅在抓取或放置完成且带有 `subtask_id`（正式工作流的子任务编号）时写入地图检查点。直接从调试接口发起的抓取没有这个编号，用它测地图恢复会低估系统。该条件见[平台地图检查点实现](../../../platform/semantic/internal/bootstrap/robot_map_checkpoint.go)。

三组采用同一个[工作流断线采集器](../../../build/bench/D2-hwaccel-verification/reconnect_workflow.py)。每轮由 DeepSeek Flash 根据含有箱体、槽位和左右工具编号的指令生成搬运计划，经过平台批准后执行。采集器先确认抓取正在运行，且子任务的 `execution_ref`（执行记录编号）与它匹配，然后记录地图版本，再断开该实验代理的 WebSocket（持久双向连接）。重连、原执行完成、同一请求仅生成一条执行记录、同代地图版本推进、地图与仿真箱体三维位置差不超过 5 毫米各自计数。每轮的 `fault-XX.json` 保存断线、重连和执行结束的证据，`workflow-XX/round-01/result.json` 保存整次搬运的终态。地图箱体的位置以物理引擎写入的源观测时间为准，在同一场景、同一物理代次的轨迹中取时间前后最近两帧。两帧与该时刻分别相差不超过 100 毫秒且三维位置差都在 5 毫米内才计为符合。回执另外保留读取地图后即时获取的物理位置差，便于识别恢复后底盘已经继续移动的情况。五对自然语言连续搬运仍使用设计稿的原句。

### 强干扰第九箱为何没有放箱

Fair 连续搬运第 5 对的第一箱在 15.03 秒取得第一版计划，空载导航和抓箱均完成。第 919.72 秒，评测程序以执行状态未知结束观测。当时箱体依然双侧接触且处于保持状态，距离最终槽位约 245 毫米。这是中断时的箱体位置，不能作为完成放置的落点误差。该试次计入原组失败。[试次与物理轨迹](../实验数据/d2-first-three/D2-fair-formal-pairs-s4/pair-05/round-01/result.json)

12 月 10 日 07:24:11.735，机器人代理给同一个携箱导航编号生成了完成事件（第 104 条）；最初读取时，服务端只返回至第 92 条。07:27:55.840 的执行记录仍为中断，07:28:36.672 才更新为完成，距完成事件上的时间约 265 秒。原评测程序在任务以执行状态未知暂停超过 30 秒后退出，外层按原流程请求停止工作流。停止期间底层导航的完成回执到达，工作流记录了 `robot_execution_completed_during_stop`（停止期间收到原执行的完成回执）。放箱子任务未获执行编号。这个时序能解释本轮为何停在第三步。[初次查询](../实验数据/d2-first-three/D2-fair-formal-pairs-s4/pair-05/round-01/execution-evidence.json) · [后到的原执行事件](../实验数据/d2-first-three/D2-fair-formal-pairs-s4/pair-05/round-01/carry-late-events.json) · [服务端记录](../实验数据/d2-first-three/D2-fair-formal-pairs-s4/pair-05/round-01/interrupted-navigation.json) · [工作流终态](../实验数据/d2-first-three/D2-fair-formal-pairs-s4/pair-05/round-01/late-workflow-state.json)

恢复期间，WSL（Windows 上的 Linux 运行环境）仅余约 232 MiB 可用内存，2 GiB 交换空间已用满。物理仿真进程有约 2.8 GiB 常驻内存、1.9 GiB 已换出；虚拟机进程常驻约 3.1 GiB。内存压力和输入输出等待是伴随现象，现有记录无法把这 265 秒逐秒归因到换页、代理重连或服务端写入。内核最近一次因内存不足终止进程发生在前一天，与本次不是同一事件。[宿主内存记录](../实验数据/d2-first-three/D2-fair-formal-pairs-s4/pair-05/round-01/host-pressure-during-recovery.json)

据此修改了[自然语言评测脚本](../../../scripts/bench/exp_a_latency.py)。出现执行状态未知时，它只读查询原子任务已绑定的唯一执行编号。如果代理仍可能补交该编号的终态，则在原有整轮期限内继续观测，等待工作流自行推进。出现明确的人机交互请求仍单独记录。补测在同一 Fair 客户机上用原设计指令和同样的强干扰连续搬两箱，补测结果独立归档，原 5 对的分母和失败记录保留。箱体轨迹还显示，原组最后一箱与补测第一箱位于不同的物理场景实例；这是同一客户机内重新建立场景后的复测，不能把两者的耗时差全部归因于观测逻辑。

### 强干扰第十箱为何无法启动放置

同一对的第二箱运行了 1,444.07 秒。三个前置子任务均显示完成，箱体抬高了 316.56 毫米。放箱没有生成执行编号，任务在箱体仍被双爪握持时失败，不能把该时刻的 243.02 毫米计入成功落箱误差。机器人代理在 07:42:52.050 为携箱导航生成完成事件。07:52:31.220，放箱的 `robot_run`（申请执行机器人技能）仍收到 `ROBOT_BUSY`（机器人被已有执行占用），占用者编号正是同一工作流刚结束的携箱导航。两条事件记录相隔 579.17 秒。智能体耗尽了纠正预算；该次失败发生在放置动作获得准入之前。[时间及编号核对](../实验数据/d2-first-three/D2-fair-formal-pairs-s4/pair-05/round-02/placement-admission.json) · [四步终态与轨迹指标](../实验数据/d2-first-three/D2-fair-formal-pairs-s4/pair-05/round-02/result.json)

原强干扰批次 5 对全部实际提交，两箱都成功且不中断的有 4 对。共 8/10 箱通过物理验收，连续完成步数平均 6.8/8；这 8 箱的单箱耗时中位数为 681.71 秒，落点误差中位数为 2.21 毫米，最大为 2.83 毫米。首箱的迟到回执和第二箱的机器人忙拒绝分别保留。宿主仿真器源码还显示，每个物理周期的命令推进会扫描所有保留的命令，场景重置保留历史命令。该实现会让扫描成本随历史长度上升，但本次没有直接测到实例内的命令总数或每次扫描耗时，不能把 579 秒都归给这个循环。[两箱成对回执](../实验数据/d2-first-three/D2-fair-formal-pairs-s4/result.json) · 宿主源码核对（本机记录）<!-- build/bench/D2-hwaccel-verification/runtime-command-history-audit.json -->

### 机器人代理尚未准备好时如何保护下一步

第一次补测只更改了评测程序对迟到回执的等待方式。第 1 箱用时 1,013.91 秒，空载导航和抓箱已完成，携箱导航没有执行编号。平台在读取技能输入契约（该技能要求的参数格式）时发现机器人代理离线；本轮没有进入等待旧执行回执的分支。因此，仅调整评测等待时间不足以解决技能之间的交接问题。此次补测（本机记录）<!-- build/bench/D2-fair-S4-reconciliation-repeat-r1/pair-01/round-01/result.json -->

为验证交接问题，新增可选的[工作流调度补丁](../../../platform/guest/patches/server/robot-skill-handoff.patch)。在同一机器人已完成一个实体技能且下一个实体技能尚未派发时，调度器检查服务端保存的设备状态和当前代理连接是否一致报告在线、空闲、能力框架就绪且没有执行占用。条件未满足时保留当前任务和原执行编号。收到同一机器人恢复可用的事件后，调度器重新检查依赖，复用原有任务预留机制派发后续技能。实际派发仍经过平台原来的占用检查。[回归用例](../../../platform/guest/patches/server/tests/robot-handoff_test.go.in)

原 Fair 正式批次保持原配置。为区分长期运行产生的资源压力和工作流调度的影响，独立复测比较两个全新 Fair 客户机，分别使用原调度器和启用以上补丁的调度器。每次使用同一版本的独立 MuJoCo（物理引擎）进程、相同资产、1 个虚拟处理器、4 GiB 内存、原版 3 秒求解预算和相同强干扰。原生 Linux 时段结束后，队列先读取独立原配置的双箱结果，再运行补丁组。此项独立核验使用新目录，不并入原 Fair 5 对样本。[独立部署及运行脚本](../../../build/bench/D2-hwaccel-verification/fresh_fair_pair.py)

## Linux 设计原句的两次抓取失败与正式对照的隔离

五次原句的第 1、2、4 次完成四步。第 3、5 次均已完成空载导航，抓箱执行记录给出的错误码均为 `AGENT_ABORTED_GRASP`，表示机器人代理结束了此次抓取。第 5 次的计划在 11.25 秒产生，94.48 秒时观察器核实同一抓箱执行已经失败。此时工作流仍标为暂停。失败箱均未形成落点，五轮成功率是 3/5，三次成功的单箱时间中位数为 174.19 秒，水平误差中位数为 1.309 毫米。[逐次数据](../实验数据/d2-first-three/L0-design-short/summary.json)

两次原始抓取回执都指向同一个具体障碍。运动规划器检查候选路径起点时发现左挂钩与箱体相交，左右侧先行及双侧直接接近三种策略均已用尽，代理结束抓取。采样中两轮分别有 161 和 133 个双爪接触样本，但箱体最大抬升只有 2.95 和 3.21 毫米，均低于 80 毫米验收线。接触信号与稳定抓起要分别判断。[第 3 次物理与服务证据](../实验数据/d2-first-three/L0-design-short/round-03/grasp-terminal-evidence.json) · [第 5 次物理与服务证据](../实验数据/d2-first-three/L0-design-short/round-05/grasp-terminal-evidence.json)

第 5 次失败后，官方 0.1.4 服务保留了旧任务的机器人占用。随后开启的独立导航在提交阶段连续 10 次收到 `ROBOT_BUSY`（机器人仍由上一任务占用），没有产生新的导航执行。这一批单独归档。停止这套私有服务后，保留整个原数据库和工作区，仍用同一官方二进制、配置、技能及本地端口启动新数据库，验证项目标识和数据库文件标识都已变化，再从实验 A 开始重跑。归档试次能说明失败后的恢复行为，不能用来估计成功导航的时间。被拒绝的试次（本机 `build/bench/L0-formal-guarded-entry-r1/exp_a/result.json`） · [部署切换记录](../实验数据/d2-first-three/L0-design-short/round-05/installation-boundary.json)

## 实验 E 的单关节定位口径

发布版 `MoveToPosture` 按名字查询目标姿态。原脚本单独请求 `travel`，该姿态同时列出 18 个躯干和双臂关节的目标角，均为零。30 次能力返回成功可以反映请求时延，单凭返回回执无法证明一个关节发生了定位运动。单关节补测在空场景使用 MuJoCo 发布版的仿真命令，将左腕第七关节分别预置到正负 0.03 弧度（约 1.72 度），核实其他关节保持在零位，再由被测操作系统通过原版能力恢复到 `travel`。计时从能力调用开始，记录每次调用的编号、场景代数、轨迹样本、终点误差、越过零点的最大角度和其他关节的最大偏移，角度单位均为弧度。达标需位置误差及其他关节绝对偏移均不超过 0.002 弧度，并在轨迹中观测到实际运动。强干扰期间计划采集 30 轮，三组使用相同流程。按此要求，首页覆盖表额外列入这一独立工况。[实验脚本](../../../scripts/bench/measure_posture_joint.py)

要单独复现单关节强干扰试验，先启动前文的一套 Linux 或 StarryOS 平台，沿用本报告中设置的 `target`、`studio`、`runtime` 和 `pwfile`。下面的命令启动同一操作系统内的干扰进程，在四类干扰已就绪后开始单关节测量。输出使用新目录，以保留每次试验。

```bash
trial="build/bench/wrist-$target-$(date +%s)"
root=$(dirname "$pwfile")
platform=(--linux "$root")
if [ "$target" = starry ]; then platform=(--guest "$root"); fi
python3 -Bu build/bench/D2-hwaccel-verification/with_load.py "${platform[@]}" \
  --out "$trial-background" -- python3 -Bu scripts/bench/measure_posture_joint.py \
  --target "$target" --studio-url "$studio" --runtime-url "$runtime" \
  --password-file "$pwfile" --out-dir "$trial" --rounds 30 --ability-timeout 180
python3 -m json.tool "$trial/result.json"
python3 -m json.tool "$trial-background/result.json"
```

每轮的 `debug_id` 是官方能力调试接口返回的执行编号，`endpoint_absolute_error_rad` 是到达时的角度绝对误差，`overshoot_rad` 是关节越过目标的最大角度，`median_sample_interval_ms` 是相邻快照时间间隔的中位数。打开同目录的 `round-编号.jsonl` 可复核物理轨迹。背景结果中 `parallel_activity_observed` 为真且末次心跳距前台结束少于 30 秒，才能计入强干扰覆盖。

## 同规格 Linux 客户机的抓取资源路径

第 5 次同规格测试使用一个虚拟处理器和 4 GiB 内存，实测预热 37.86 秒。模型生成计划，工作流在 40.97 秒后以失败结束。抓取执行记录显示，生成候选抓取姿态时无法读取机器人描述文件（URDF，即统一机器人描述格式）。物理服务给出的是宿主资源的绝对路径，同规格 Linux 客户机内相应位置没有文件。读取该客户机官方安装目录下的同名文件以及宿主原文件，两者均为 37,480 字节，SHA-256（文件内容摘要）相同。该箱未放下，末帧距目标约 1.21 米，只能说明箱体还在取货区。第 6 次复测在独立客户机磁盘上将资源路径指向官方安装目录，并核对了文件内容摘要。抓取错误（本机 `build/bench/D2-Board-Linux-stock014-r5/executions.json`） · 虚拟机与运行时间（本机 `build/bench/D2-Board-Linux-stock014-r5/result.json`） · [资源路径校验脚本](../../../build/bench/D2-hwaccel-verification/board_asset_path.py)

第 6 次复测的预热耗时 57.62 秒。DeepSeek Flash 生成并执行了四步搬运，端到端耗时 198.63 秒，箱体最大抬升 316.78 毫米。物理轨迹显示，在抬高至少 80 毫米时双爪连续接触 80.54 秒，松爪后箱体稳定 30.77 秒，最终水平落点误差 1.673 毫米。这是同规格 Linux 客户机修复资源路径后的首个成功试次；目前只测得一次成功，尚不足以比较两个操作系统的平均性能。启动与资源回收（本机 `build/bench/D2-Board-Linux-stock014-r6/result.json`） · 客户机路径核验（本机记录）<!-- build/bench/D2-Board-Linux-stock014-r6/asset-path-verification.json --> · 四步结果（本机 `build/bench/D2-Board-Linux-stock014-r6/exp_a/result.json`） · 物理轨迹（本机记录）<!-- build/bench/D2-Board-Linux-stock014-r6/exp_a/s3-trajectory.jsonl -->

## Linux 和 Fair 的底盘究竟慢在哪里

在同系统强干扰下，两组各取得 10 条约 0.499 米的完整移动轨迹。底盘从起步到到达的时间中位数为 Linux 3.896 秒、Fair 3.786 秒。两组差距集中在行驶前后。指令提交至真实起步，Linux 为 2.419 秒，Fair 为 30.849 秒；到达后至动作组合全部结束，Linux 为 2.053 秒，Fair 为 22.454 秒。动作组合在导航后还包含夹爪和姿态请求，因此最后一段同时包含回执和后续动作。空载时，Linux 与 Fair 实际行驶时间分别为 3.779 和 3.785 秒。各时段独立取中位数。原生 Linux 运行于宿主环境，Fair 使用单虚拟处理器客户机，这组测量能定位耗时环节，操作系统调度的净贡献仍需同规格对照。[Linux 强干扰轨迹](../实验数据/d2-first-three/L0-formal/exp_e_resident/physical-motion-window.json) · [Fair 强干扰轨迹](../实验数据/d2-first-three/D2-fair-formal/exp_e_resident/physical-motion-window.json)

## Linux 停止试验的读回超时与仿真器内存

空载停止组第 7 轮在核对重复请求时，读取同一执行编号的进度超时，该执行随后在数据库中为已停止。第 8 轮在前置就绪检查等待 650 秒后结束，当时机器人代理离线，七项能力均未就绪，停止指令尚未提交。两轮后续在独立目录中补测，均取得完整回执。含两次补测在内的 10 轮均观察到运动并停止，请求至静止的距离均低于 5 毫米，中位数为 2.429 毫米。重复请求产生零条额外执行，非法参数 10/10 被拒绝。[第 7 轮补测](../实验数据/d2-first-three/L0-formal/exp_f/round-07-observation-r2/result.json) · [第 8 轮补测](../实验数据/d2-first-three/L0-formal/exp_f/round-08-observation-r2/result.json)。第 7 轮（本机 `build/bench/L0-formal/exp_f/round-07/driver-1.log`） · 第 8 轮（本机 `build/bench/L0-formal/exp_f/round-08/driver-1.log`）

09:30 在试次边界重新启动已无活动场景的旧 StarryOS 宿主仿真进程。重启前已核对此前任务专用日志、进程标识、启动程序、场景释放回执、无虚拟机在用及仿真接口空闲。复用了相同程序、模型资产、图形后端、环回端口和对客户机公布的地址。旧进程常驻 2,666.5 MiB、换出 1,948.8 MiB；新进程就绪时常驻 71.5 MiB、换出为零。WSL 可用内存从 297.3 增至 2,905.0 MiB，可用交换空间从零增至 1,948.9 MiB。MiB 为 1,048,576 字节。从发出重启到新进程就绪约 5.1 秒。Linux 正式测试使用另一个私有端口和物理进程。重启之后，Linux 代理重新上线、能力框架恢复就绪。这些数值直接证明旧进程在空闲时仍占用大量内存，单凭时间先后还无法断言所有代理离线都由内存造成。前后进程、配置与内存（本机 `build/bench/D2-hwaccel-verification/idle-physics-recycle.json`）

## Linux 携箱停止与内存维护的实测结果

10 轮均先验证箱体抬起和双爪接触，再在携箱移动中注入停止。物理轨迹中，请求至静止的位移中位数为 1.152 毫米，最大为 1.924 毫米；从首次采到保持状态至静止的最大位移为 0.030 毫米。另一方面，官方 Linux 服务在 10/10 轮均返回 `safe=false`（服务未确认安全）、`physical_state=unknown`（服务端的物理状态未知）、`requires_intervention=true`（请求人工介入）。因此轨迹上的 5 毫米指标为 10/10，同时满足技能回执与物理距离的严格结果为 0/10。Fair 同样做了 10 轮，技能确认保持 10/10，从请求到静止小于 5 毫米仅 2/10，两个平台失分的原因不同。[Linux 停止回执](../实验数据/d2-first-three/L0-formal/exp_f/loaded-stop/result.json) · [Linux 停止后轨迹](../实验数据/d2-first-three/L0-formal/exp_f/loaded-stop/hold-metrics.json) · [Fair 停止后轨迹](../实验数据/d2-first-three/D2-fair-formal/exp_f/loaded-stop/hold-metrics.json)

09:51 至 09:52，在 10 轮携箱停止结束、下一项固定搬运尚未开始的间隙，测试台重新启动本次 Linux 实验专属的物理服务和平台进程。数据库文件标识、项目标识和官方发行版保持一致；旧物理进程的常驻内存为 4,656.9 MiB，已换出 954.9 MiB；新场景就绪时为 661.4 MiB、换出为零。此次启动和预热耗时 46.55 秒，单独计入批次耗时。为防止再次耗尽宿主内存，后续原生 Linux 仅在独立实验之间检查该私有物理进程；其常驻与换出内存合计达到 4 GiB 时，核实没有在途机器人执行后进行同样的维护。该阈值是此 8 GiB WSL 实验机采用的运行参数。连续两箱要求的同一平台寿命仍按每对前后的服务、场景、项目和代理身份核验。内存维护属于测试平台条件，不能计作 StarryOS 内核性能改进。每次内存维护记录（本机记录）<!-- build/bench/D2-hwaccel-verification/native-memory-boundaries.jsonl --> · 两种物理服务的逐时内存采样（本机记录）<!-- build/bench/D2-hwaccel-verification/formal-runtime-memory.jsonl -->

## 固定四步搬运的 Linux 与 Fair 对照

两组各提交了 10 轮空载和 10 轮同系统强干扰。Linux 官方 0.1.4 的严格通过数为 8/10 和 6/10，Fair 为 10/10 和 10/10。只计严格完成的箱体，Linux 的整轮时间中位数为 129.28 秒和 143.53 秒，对应落点水平误差中位数为 1.464 毫米和 1.428 毫米。Fair 的整轮时间为 187.70 秒和 523.87 秒，误差为 1.560 毫米和 2.422 毫米。Linux 的成功用时和误差样本数比 Fair 少，比较应同时看成功率。Fair 为一个虚拟处理器的客户机，原生 Linux 使用宿主处理器配置，绝对耗时还包含资源配置差异。[Linux 的逐工况结果](../实验数据/d2-first-three/L0-formal/summary.json) · [Fair 的逐工况结果](../实验数据/d2-first-three/D2-fair-formal/summary.json)

Linux 的六个失败箱都完成了取货导航。逐条核对原技能执行，三次在开始抬升前因接触或受力证据不完整触发 `LOAD_NOT_STABLE`（承载尚未稳定），三次在抬升期间触发 `LOAD_UNSTABLE_DURING_LIFT`（抬升时承载失稳）。箱体最大抬升仅 2.662–3.043 毫米。这些试次按失败计入分母，未投放的箱体至目标的距离不参与落点误差统计。[空载失败示例](../实验数据/d2-first-three/L0-formal/exp_b/idle-10/grasp-interruption.json) · [强干扰失败示例](../实验数据/d2-first-three/L0-formal/exp_b/s4-04/grasp-interruption.json)

### Linux 含糊指令的模型配置故障

连续搬运末轮后，测试平台保留了处于保护状态的工作流，并切换到同版本的新数据库。含糊指令脚本最初沿用上一轮的模型配置。新数据库没有模型访问凭据，首条指令收到 `CHAT_MESSAGE_FAILED`（聊天服务未能向模型提交消息），没有产生模型澄清结论。这次结果保存在[原始回执](../实验数据/d2-first-three/L0-formal-F4-ambiguous/result.json)。修正后的脚本在开始计时前读取服务配置，确认默认模型和凭据来源，缺项时通过与搬运实验相同的接口配置 DeepSeek Flash。十轮复测使用独立目录，与断线试验错开运行。

### Linux 抓取过程中断开 Pilot 连接

Pilot 是把工作流技能交给机器人执行并回报状态的代理。十轮均在抓取执行编号与工作流子任务对应、原执行仍在运行时断开了代理连接。十轮均重新连上，恢复连接耗时中位数 1.217 秒，最大 2.422 秒。九轮继续完成原抓取并完成四步搬运。九轮的同代地图记录均能与相邻物理采样对齐，并验证双爪接触及至少 80 毫米抬升。十轮按原请求键查询均无重复执行。[逐轮记录](../实验数据/d2-first-three/L0-stock014-pilot-reconnect/result.json)

第 2 轮在 1.211 秒时重连，原执行随后两次等待机器人代理决策，断线后 33.677 秒进入失败终态。实际抬升 3.108 毫米，首次抬升失稳；三次重新接近均发生路径规划失败，最终回执记录左钩在路径起点与箱体碰撞。该轮未产生新的箱体地图检查点。断线与抬升失败的时间顺序已记录，单轮数据不足以确认断线引起了接触失稳。[断线时序](../实验数据/d2-first-three/L0-stock014-pilot-reconnect/fault-02.json) · [原执行与物理证据](../实验数据/d2-first-three/L0-stock014-pilot-reconnect/workflow-02/round-01/terminal-diagnosis.json)

### Fair 同规格强干扰下的技能交接复测

未打补丁的 Fair 与启用技能交接补丁的 Fair 分别从独立镜像启动。两者均使用一个虚拟处理器、4 GiB 内存、3 秒求解预算、同一版本的物理仿真程序及相同资源文件，每次启动新的仿真实例。在各自的同一平台和同一代理进程内连续提交两条设计原句。两次都测得后台负载与前台搬运重叠，每箱都能对应四个不同的技能执行编号。

| 配置 | 第 1 箱耗时 / 落点误差 | 第 2 箱耗时 / 落点误差 | 连续完成 | 原始数据 |
|---|---:|---:|---:|---|
| Fair 原程序 | 567.59 秒 / 3.944 毫米 | 536.74 秒 / 4.152 毫米 | 8/8 步 | 逐箱数据（本机 `build/bench/D2-fair-isolated-runtime-S4-r1/result.json`） · 部署记录（本机 `build/bench/D2-fair-isolated-runtime-S4-r1/deployment.json`） |
| Fair 加入技能交接补丁 | 536.32 秒 / 1.248 毫米 | 532.07 秒 / 2.367 毫米 | 8/8 步 | 逐箱数据（本机 `build/bench/D2-fair-isolated-runtime-handoff-S4-r1/result.json`） · 部署记录（本机记录）<!-- build/bench/D2-fair-isolated-runtime-handoff-S4-r1/deployment.json --> |

回归用例在构建时验证了机器人暂未就绪时等待、恢复后继续调度的逻辑。两次虚拟机部署均核对了客户机内服务程序的文件摘要。每个配置仅测了一对，两对都成功；原程序这次也未复现长时间驻留后的故障。真实工作流没有记录等待分支的命中次数，因此这些数据能验证补丁可部署及端到端运行，尚不能把耗时或误差变化归因于补丁。回归结果（本机记录）<!-- build/bench/D2-fair-isolated-runtime-handoff-S4-r1/handoff-regression.log --> · 构建记录（本机记录）<!-- build/bench/D2-fair-isolated-runtime-handoff-S4-r1/server-build.log -->

### Opt1 消融控制回执的首次核验

在 3 秒求解预算的 Opt1 客户机中，首轮消融探针已把控制程序送入客户机，但宿主读串口时提前报错，没有执行各策略下的测量。原始串口里可以核对文件安装成功，以及 `D2_ABLATE 1 0 0 0`，四个字段依次是接口版本 1、请求默认策略 0、系统调用返回 0、错误码 0。工作负载继续前，调度程序又通过平台接口核对了默认策略。首轮只证明默认策略可恢复。原始试次（本机 `build/bench/D2-Opt1-real-ablation-probe/result.json`） · 串口回执摘录（本机 `build/bench/D2-Opt1-real-ablation-probe/serial-receipts.json`）

修订后的读取程序从每次发送命令前的串口日志偏移量开始读取，只有完整换行且带本轮随机标识的数字退出码才算回执。使用包含命令回显和分片退出码的回放已验证该读取方式。新的实际消融试次排在 Opt1 单项测量完成后、连续两箱试次开始前；结果保存在独立目录。

### Opt1 过期视觉输入的正式测量

在空载和强干扰各十轮中，采集彩色与深度图像后都人为停顿 2.2 秒，允许使用的最大帧龄设为 1.5 秒。关闭门控时，两种工况均有 10/10 轮下发导航并产生约半米的底盘位移。启用用户态门控后，两种工况均为 10/10 拦截。调用内核新鲜度检查接口后，两种工况也均为 10/10 拦截，各轮都没有产生导航执行编号，采到的底盘位移均为零。[空载逐轮回执](../实验数据/d2-first-three/D2-opt1-formal/exp_c/result.json) · [强干扰逐轮回执](../实验数据/d2-first-three/D2-opt1-formal/exp_c_resident_load/result.json) · [同机后台负载记录](../实验数据/d2-first-three/D2-opt1-formal/exp_c_load_counters/result.json)

两种门控的计时起点不同。用户态从请求采图前计时，包含采图耗时。内核试次在采图返回后先读取客户机单调时钟，等待后将该读数交回内核比较。这个实验验证了显式调用内核对过期时间戳的判定。要验证实际帧在日常工作流中的新鲜度，还需把图像缓冲区和原始采集时间绑定，并跟踪其到动作派发的路径。[测量实现](../../../scripts/bench/exp_c_vision_aoi.py)

### Opt1 携箱停止的时序

十轮均在携箱底盘开始移动后发出停止请求。请求至平台应答耗时中位数为 42.61 毫秒，请求至物理采样首次出现保持状态为 282.49 毫秒。两者分别记录服务应答和仿真采样，后者包含等待下一次采样的时间。平台十轮都确认进入保持状态，首次采到保持后至最终静止的底盘水平位移最多为 0.04572 毫米。但设计判据从发出停止请求时就开始计算位移，十轮实际为 5.771–8.167 毫米，中位数 6.665 毫米，低于 5 毫米的为 0/10。超过阈值的位移主要发生在首次观测到保持之前，仅凭上述时间点还无法将延迟细分到网络、调度和执行。[请求与回执](../实验数据/d2-first-three/D2-opt1-formal/exp_f/loaded-stop/result.json) · [逐轮保持时序](../实验数据/d2-first-three/D2-opt1-formal/exp_f/loaded-stop/hold-metrics.json)

## Opt1 强干扰测试的串口启动故障

Opt1 固定搬运在强干扰第 5 至 10 轮首次准备时均未启动前台搬运。第 5 轮串口回显的长命令出现拼接错乱，客户机命令解释器显示续行提示符。随后五轮的日志从同一提示符开始，每次都等满后台就绪期限，均未收到规划、模型下载和快照的第一条活动记录。六次启动失败已保留在各自的原始目录，工作负载成功率只统计确实提交并有可核对负载记录的搬运。[第 5 轮原始准备回执](../实验数据/d2-first-three/D2-opt1-formal/exp_b/s4-05-background/result.json) · 串口回显（本机记录）<!-- build/bench/D2-opt1-formal/exp_b/s4-05-background/console-end.log --> · [第 10 轮原始准备回执](../实验数据/d2-first-three/D2-opt1-formal/exp_b/s4-10-background/result.json)

在原客户端完成最后一轮空载搬运后，程序复核了这六次均未提交前台任务。在确认命令解释器仍等待续行后，只取消该条未完成的输入，收到新标识的独立回显才继续。复测改用简短的下载与启动命令，在客户机本地运行原有后台程序，并继续核对归档的 SHA-256（文件内容摘要）与前后台同时活动的计数。原虚拟机、物理仿真进程和求解预算保持一致。每次复测使用新的后台记录目录和驱动日志，首次有效的搬运结果仍归属原定轮号。[串行恢复程序](../../../build/bench/D2-hwaccel-verification/recover_fixed_s4.py) · [负载脚本](../../../build/bench/D2-hwaccel-verification/with_load.py)

修复后，强干扰第 5 轮完成了空载导航、抓箱、携物导航和放置。整轮 534.06 秒，落点误差 2.179 毫米，轨迹通过严格物理判据。后台记录确认了前台测量期间的持续竞争。[完整搬运](../实验数据/d2-first-three/D2-opt1-formal/exp_b/s4-05/result.json) · [物理验收](../实验数据/d2-first-three/D2-opt1-formal/exp_b/s4-05/physical-outcome.json) · [第二次负载回执](../实验数据/d2-first-three/D2-opt1-formal/exp_b/s4-05-background-2/result.json)

### Opt1 固定搬运正式结果

空载十箱全部通过，耗时中位数 198.35 秒，落点误差中位数 1.615 毫米。强干扰十箱中九箱通过，成功箱耗时中位数 529.78 秒，落点误差中位数 2.381 毫米。强干扰第 10 箱在放置步骤等待机器人代理决策，降到支撑面失败。前面三步均已完成，双爪保持抬升接触超过 532 秒，但结束时未释放，未取得放稳后的落点。末帧水平距目标 1.347 毫米，因此只记录为持箱时的位置，不纳入成功箱的落点统计。该次到观测结束共 882.63 秒。[第 10 箱原始回执](../实验数据/d2-first-three/D2-opt1-formal/exp_b/s4-10/result.json) · [轨迹验收](../实验数据/d2-first-three/D2-opt1-formal/exp_b/s4-10/physical-outcome.json) · [后台负载](../实验数据/d2-first-three/D2-opt1-formal/exp_b/s4-10-background-2/result.json)

### Opt1 三路并发的首次强干扰测量

空载同时调用三类能力，共 30 轮、90 次，全部得到答复，其中 89 次按时返回。成功调用时延的第 99 百分位数为 746.99 毫秒。切换到同机强干扰后，90 次前台调用全部在查询设备端点时超时，未取得实际能力执行时延。同期后台规划请求和模型下载继续增加，快照成功数始终为 1，快照错误数从 3 增至 19。因此该轮记为一次可复查的服务失败，当前进度表中此强干扰单元仍待补。统计程序在无成功样本时保存空值；零次成功不能推算成功调用的延迟分布。[首轮逐调用错误与负载计数](../实验数据/d2-first-three/D2-opt1-formal/exp_d_resident_direct/result.json) · [按轮重采样的统计结果](../实验数据/d2-first-three/D2-opt1-formal/exp_d_resident_direct/round-bootstrap.json)

为区分长时间驻留的状态和可重复的服务瓶颈，独立复测已编入串行队列，在当前客机释放后执行。复测使用相同的内核、只读种子盘、能力端点发现流程、超时和干扰条件，另存结果。[独立复测入口](../../../build/bench/D2-hwaccel-verification/retry_mixed_opt1.py)

### Opt1 第二次消融的原始控制回执

默认策略下的简化并发负载已产生逐调用结果。随后宿主在 45 秒观察窗口内未读到关闭调度联动的完整确认行，停止了这组计时。回查同一客机的串口可见标志 1 的控制调用成功，之后恢复标志 0 的调用也成功，平台接口再次读到默认策略 0。当前证据支持策略切换与恢复，未取得该轮关闭联动后的性能样本。宿主接收程序现同时读取活动串口和落盘串口记录，按单次命令标识校验完整退出码，并保存各步回执。两种返回路径的分片回放均已通过。同配置独立客机的实际复测排在其默认策略并发测量之后。控制原始结果（本机 `build/bench/D2-Opt1-real-ablation-probe-r2/result.json`） · 串口回执核验（本机记录）<!-- build/bench/D2-Opt1-real-ablation-probe-r2/control-serial-audit.json --> · 默认策略并发记录（本机 `build/bench/D2-Opt1-real-ablation-probe-r2/enabled/result.json`）

第三次独立客户机复测取得了完整的内核返回值。默认策略（0）、关闭调度联动（CS，标志 1）和关闭缓冲配额拒绝（CM，标志 2）均设置成功，前后读回与各自的标志一致。在这三种设置下，三类能力各重复 30 次，空载和脚本内置的简化负载均为 90/90 次按期返回。三种设置合计 540 次调用。测量前后，登记线程数和导入缓冲对象数均为零，加速任务提交、完成和模式切换的计数均未增加。简化负载也缺少正式强干扰要求的独立负载回执。这批数据验证了开关和取数路径，无法量化真实图像或加速任务使用这些机制时的性能收益。尝试关闭加速仲裁（CA，候选标志 4）时，内核返回错误号 22，表示参数无效。最终恢复标志 0 成功。控制结果与计数（本机 `build/bench/D2-Opt1-real-ablation-probe-r3/result.json`） · 逐命令回执（本机记录）<!-- build/bench/D2-Opt1-real-ablation-probe-r3/command-receipts.jsonl --> · 默认策略（本机 `build/bench/D2-Opt1-real-ablation-probe-r3/enabled/result.json`） · 关闭调度联动（本机 `build/bench/D2-Opt1-real-ablation-probe-r3/CS/result.json`） · 关闭配额拒绝（本机 `build/bench/D2-Opt1-real-ablation-probe-r3/CM/result.json`）

## 三组设计原句逐次结果

每个单元格依次给出是否达标、提示发送至终态或持续暂停的秒数，以及成功放置后的水平误差（毫米）。同一行是各组的试次编号，三个平台依次测量，未使用配对随机化。

| 轮次 | 原生 Linux 0.1.4 | Fair，3 秒求解预算 | Opt1，24 秒求解预算 |
|---:|---|---|---|
| 1 | [通过](../实验数据/d2-first-three/L0-design-short/round-01/result.json)，189.33 秒，1.309 毫米 | [通过](../实验数据/d2-first-three/D2-fair-KVM-design-short/round-01/result.json)，244.61 秒，1.543 毫米 | [通过](../实验数据/d2-first-three/D2-opt1-KVM-design-short/round-01/result.json)，206.59 秒，3.722 毫米 |
| 2 | [通过](../实验数据/d2-first-three/L0-design-short/round-02/result.json)，174.19 秒，1.241 毫米 | [通过](../实验数据/d2-first-three/D2-fair-KVM-design-short/round-02/result.json)，231.74 秒，0.896 毫米 | [通过](../实验数据/d2-first-three/D2-opt1-KVM-design-short/round-02/result.json)，217.81 秒，1.068 毫米 |
| 3 | [paused_stuck](../实验数据/d2-first-three/L0-design-short/round-03/result.json)，106.36 秒，未完成放置 | [通过](../实验数据/d2-first-three/D2-fair-KVM-design-short/round-03/result.json)，229.60 秒，1.458 毫米 | [通过](../实验数据/d2-first-three/D2-opt1-KVM-design-short/round-03/result.json)，217.29 秒，0.781 毫米 |
| 4 | [通过](../实验数据/d2-first-three/L0-design-short/round-04/result.json)，171.78 秒，1.493 毫米 | [通过](../实验数据/d2-first-three/D2-fair-KVM-design-short/round-04/result.json)，222.56 秒，1.224 毫米 | [通过](../实验数据/d2-first-three/D2-opt1-KVM-design-short/round-04/result.json)，227.62 秒，1.689 毫米 |
| 5 | [paused_stuck](../实验数据/d2-first-three/L0-design-short/round-05/result.json)，94.48 秒，未完成放置 | [通过](../实验数据/d2-first-three/D2-fair-KVM-design-short/round-05/result.json)，237.77 秒，2.060 毫米 | [通过](../实验数据/d2-first-three/D2-opt1-KVM-design-short/round-05/result.json)，209.90 秒，1.682 毫米 |

Opt1 历史五轮按四步终态、抬升、双爪释放和落点判定，未保存每一轮的逐帧稳定窗口。Fair 五轮保留了物理轨迹。Linux 第三轮触发安全暂停并回收了私有仿真场景，跨场景恢复的试次只计为独立重复。

## 按设计稿轮数复核

原脚本六类功能试验与按设计稿重复采样分别计数。下表只汇总已写入结果文件并能核对测试条件的数据。空白指标不记作零。正式强干扰的被测程序使用原脚本的空载入口，外层在同一操作系统产生干扰并保存并发活动记录，防止从宿主和客户机重复施压。

进度分母按本次基线采集清单计数。Linux 与 Fair 各有 23 个工况单元，分别为能力与导航 4 项、搬运 4 项、视觉 6 项、并发 2 项、运动控制 3 项、异常与恢复 4 项。单元采满表示已取得计划试次数，动作是否成功另按原始结果判断。Opt1 增加空载与强干扰两项内核过期帧检查，分母为 25。独立单箱的自然语言重复试次另表统计。设计稿还规定了完整优化组、逐项关闭机制的对照、同规格系统对比和统计检验，23 项进度不承担这些验收结论。[采集清单](../../../build/bench/D2-hwaccel-verification/cohort_coverage.py)

搬运中的连续两箱通过 Studio 会话接口发出设计原句，DeepSeek Flash 返回方案后由脚本审批，平台随后执行空载导航、双臂抓箱、携箱导航和放置。端到端计时从创建会话前开始，到观测到工作流终态或本轮观测结束为止。成功箱还需核对物理轨迹。固定参数四步搬运走技能接口，单独计算。[自然语言测量实现](../../../scripts/bench/exp_a_latency.py)

| 平台 | 实验与工况 | 已取得的指标 | 原始记录 |
|---|---|---|---|
| 原生 Linux | A 原子能力与导航，空载 | 四项能力成功 120/120，另三项成功 90/90，导航成功 10/10。导航提交至终态 P50/P99 为 7.12/7.37 秒，首动为 2.38/2.46 秒 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | B 四步固定搬运，空载 | 严格成功 8/10，计划 10 轮，阶段完成率 0.850，按已提交试次计时中位数 127.09 秒。完成四步 8 轮，其时间中位数 129.28 秒，水平误差中位数/最大值 1.46/2.28 毫米，样本标准差 0.31 毫米。含失败试次的 SPL 均值 0.793 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | D 能力框架并发，空载 | 成功 90/90，在截止期前成功 90/90，第 99 百分位 60.70 毫秒 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | E 运动控制，空载 | 导航与关节动作均成功 10/10，导航误差中位数 0.00159 毫米，加加速度均方根中位数 33.22 米/秒³ | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | E 底盘实际移动区间，空载 | 取 10/10 条轨迹，起步前、行驶中、到达后时间中位数分别为 2.33、3.78、1.97 秒。行驶段加加速度均方根中位数 48.85 米/秒³ | [记录](../实验数据/d2-first-three/L0-formal/exp_e/physical-motion-window.json) |
| 原生 Linux | E 空载取货导航，空载 | 核对 10 段完整轨迹，从提交至终态中位数 7.17 秒，底盘终点误差 0.0032 毫米，整段加加速度均方根 30.79 米/秒³，双侧接触采样比例中位数 0.000，最长相邻采样间隔 619.26 毫秒 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | E 携箱导航，空载 | 核对 8 段完整轨迹，从提交至终态中位数 34.33 秒，底盘终点误差 10.0003 毫米，整段加加速度均方根 22.91 米/秒³，双侧接触采样比例中位数 1.000，最长相邻采样间隔 93.32 毫秒 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | A 原子能力与导航，同系统强干扰 | 四项能力成功 120/120，另三项成功 90/90，导航成功 10/10。导航提交至终态 P50/P99 为 7.43/7.63 秒，首动为 2.50/2.62 秒 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | B 四步固定搬运，同系统强干扰 | 严格成功 6/10，计划 10 轮，阶段完成率 0.700，按已提交试次计时中位数 137.08 秒。完成四步 6 轮，其时间中位数 143.53 秒，水平误差中位数/最大值 1.43/1.53 毫米，样本标准差 0.16 毫米。含失败试次的 SPL 均值 0.594 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | D 能力框架并发，脚本加压 | 成功 90/90，在截止期前成功 90/90，第 99 百分位 13.86 毫秒 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | E 运动控制，同系统强干扰 | 导航与关节动作均成功 10/10，导航误差中位数 0.00217 毫米，加加速度均方根中位数 36.91 米/秒³ | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | E 底盘实际移动区间，同系统强干扰 | 取 10/10 条轨迹，起步前、行驶中、到达后时间中位数分别为 2.42、3.90、2.05 秒。行驶段加加速度均方根中位数 54.05 米/秒³ | [记录](../实验数据/d2-first-three/L0-formal/exp_e_resident/physical-motion-window.json) |
| 原生 Linux | E 空载取货导航，同系统强干扰 | 核对 10 段完整轨迹，从提交至终态中位数 7.50 秒，底盘终点误差 0.0033 毫米，整段加加速度均方根 35.63 米/秒³，双侧接触采样比例中位数 0.000，最长相邻采样间隔 69.02 毫秒 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | E 携箱导航，同系统强干扰 | 核对 6 段完整轨迹，从提交至终态中位数 40.07 秒，底盘终点误差 10.0004 毫米，整段加加速度均方根 21.07 米/秒³，双侧接触采样比例中位数 1.000，最长相邻采样间隔 119.28 毫秒 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | D 同系统三类并发，空载 | 成功 90/90，按期 90/90，P99 为 59.52 毫秒。 整轮重采样的 95% 区间为 12.07–63.13 毫秒。 分项按期为 PlanRoute（1000 毫秒）30/30、LocateObject（1000 毫秒）30/30、GetRobotState（500 毫秒）30/30。工况已核验。 | [记录](../实验数据/d2-first-three/L0-formal/exp_d_resident_direct/result.json) |
| 原生 Linux | D 同系统三类并发，同系统强干扰 | 成功 90/90，按期 90/90，P99 为 28.78 毫秒。 整轮重采样的 95% 区间为 15.55–30.22 毫秒。 分项按期为 PlanRoute（1000 毫秒）30/30、LocateObject（1000 毫秒）30/30、GetRobotState（500 毫秒）30/30。工况已核验。 | [记录](../实验数据/d2-first-three/L0-formal/exp_d_resident_direct/result.json) |
| 原生 Linux | C 视觉新鲜度，空载 | 取帧并定位 10/10，采集至定位 P50/P99 为 0.43/0.78 秒。 定位结束时图像年龄的 P50/P99 是 0.36/0.71 秒，超过 1.5 秒 0/10。 有直接取帧时间戳证据 0/10，其余为脚本以快照时间及采集耗时或整段时间估计。 none 门控条件下，过期动作并产生位移 10/10。 user 门控条件下，过期动作并产生位移 0/10。 | [记录](../实验数据/d2-first-three/L0-formal/exp_c/result.json) |
| 原生 Linux | C 视觉新鲜度，同系统强干扰 | 取帧并定位 10/10，采集至定位 P50/P99 为 0.48/0.50 秒。 定位结束时图像年龄的 P50/P99 是 0.39/0.40 秒，超过 1.5 秒 0/10。 有直接取帧时间戳证据 0/10，其余为脚本以快照时间及采集耗时或整段时间估计。 none 门控条件下，过期动作并产生位移 10/10。 user 门控条件下，过期动作并产生位移 0/10。 | [记录](../实验数据/d2-first-three/L0-formal/exp_c_resident_load/result.json) |
| 原生 Linux | E 强干扰单关节连续定位 | 已记录 30/30 轮，实际提交且有同场景轨迹 30 轮，物理达标 30 轮。能力耗时中位数 1.37223 秒，终点角误差中位数 0.00005 弧度，过冲中位数 0.00000 弧度。负载已核验。 | [记录](../实验数据/d2-first-three/L0-formal/exp_e_single_wrist_s4/result.json) |
| 原生 Linux | F 空载停止、幂等及契约 | 观察到运动 10/10，请求后滑移低于 5 毫米 10/10，重复请求多执行 0 次，非法输入被拦截 10/10 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | F 携物导航中停止 | 实际发起准备 10 轮，确认在携物移动中注入停止 10 轮；取得物理停止保持回执 0 轮，请求至静止滑移低于 5 毫米 0 轮，滑移中位数 1.15 毫米。物理轨迹首次确认保持后至静止低于 5 毫米 0/0，最大 缺测 毫米 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | F 携物停止的轨迹和服务回执 | 仅按物理轨迹，请求至静止小于 5 毫米 10/10，从首次采到保持状态至静止的最大水平位移为 0.02954 毫米（10 轮）。服务端明确要求介入 10 轮。严格判据还要求技能回执确认进入安全保持。 | [记录](../实验数据/d2-first-three/L0-formal/exp_f/loaded-stop/hold-metrics.json) |
| 原生 Linux | B 连续两箱，空载 | 已保存 5/5 对记录，实际提交首箱且负载可核验 5 对。在这些已提交试次中，严格通过两箱 2/5，其中 3 对确认两次提交及平台连续性。可核验连续步数的 3 对，平均 7.00/8 | [记录](../实验数据/d2-first-three/L0-S3-pairs-idle/result.json) |
| 原生 Linux | B 连续两箱，同系统强干扰 | 已保存 5/5 对记录，实际提交首箱且负载可核验 5 对。在这些已提交试次中，严格通过两箱 3/5，其中 5 对确认两次提交及平台连续性。可核验连续步数的 5 对，平均 6.80/8 | [记录](../实验数据/d2-first-three/L0-S3-pairs-s4/result.json) |
| 原生 Linux | F 含糊指令 | 提出与箱体或槽位相关的澄清并保持静止 10/10，计划 10 次。回复耗时中位数 8.69 秒；新增执行编号 0 个，底盘和箱体最大位移分别为 0.0000 和 0.0645 毫米 | [记录](../实验数据/d2-first-three/L0-formal-F4-ambiguous-r2/result.json) |
| Opt1，3 秒 | A 原子能力与导航，空载 | 四项能力成功 120/120，另三项成功 90/90，导航成功 10/10。导航提交至终态 P50/P99 为 10.46/12.04 秒，首动为 3.79/4.71 秒 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | B 四步固定搬运，空载 | 严格成功 10/10，计划 10 轮，阶段完成率 1.000，按已提交试次计时中位数 198.35 秒。完成四步 10 轮，其时间中位数 198.35 秒，水平误差中位数/最大值 1.61/3.52 毫米，样本标准差 0.87 毫米。含失败试次的 SPL 均值 0.993 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | E 运动控制，空载 | 导航与关节动作均成功 10/10，导航误差中位数 0.00248 毫米，加加速度均方根中位数 23.91 米/秒³ | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | E 底盘实际移动区间，空载 | 取 10/10 条轨迹，起步前、行驶中、到达后时间中位数分别为 4.45、3.79、5.93 秒。行驶段加加速度均方根中位数 46.84 米/秒³ | [记录](../实验数据/d2-first-three/D2-opt1-formal/exp_e/physical-motion-window.json) |
| Opt1，3 秒 | E 空载取货导航，空载 | 核对 10 段完整轨迹，从提交至终态中位数 12.05 秒，底盘终点误差 0.0032 毫米，整段加加速度均方根 25.44 米/秒³，双侧接触采样比例中位数 0.000，最长相邻采样间隔 159.08 毫秒 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | E 携箱导航，空载 | 核对 10 段完整轨迹，从提交至终态中位数 49.53 秒，底盘终点误差 10.0004 毫米，整段加加速度均方根 20.21 米/秒³，双侧接触采样比例中位数 1.000，最长相邻采样间隔 1017.13 毫秒 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | A 原子能力与导航，同系统强干扰 | 四项能力成功 120/120，另三项成功 90/90，导航成功 10/10。导航提交至终态 P50/P99 为 35.79/45.15 秒，首动为 22.52/27.63 秒 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | B 四步固定搬运，同系统强干扰 | 严格成功 9/10，计划 10 轮，阶段完成率 0.975，按已提交试次计时中位数 531.92 秒。完成四步 9 轮，其时间中位数 529.78 秒，水平误差中位数/最大值 2.38/4.67 毫米，样本标准差 1.11 毫米。含失败试次的 SPL 均值 0.873 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | E 运动控制，同系统强干扰 | 导航与关节动作均成功 10/10，导航误差中位数 0.00362 毫米，加加速度均方根中位数 10.27 米/秒³ | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | E 底盘实际移动区间，同系统强干扰 | 取 10/10 条轨迹，起步前、行驶中、到达后时间中位数分别为 29.84、3.79、20.60 秒。行驶段加加速度均方根中位数 40.51 米/秒³ | [记录](../实验数据/d2-first-three/D2-opt1-formal/exp_e_resident/physical-motion-window.json) |
| Opt1，3 秒 | E 空载取货导航，同系统强干扰 | 核对 10 段完整轨迹，从提交至终态中位数 40.98 秒，底盘终点误差 0.0042 毫米，整段加加速度均方根 12.92 米/秒³，双侧接触采样比例中位数 0.000，最长相邻采样间隔 100.29 毫秒 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | E 携箱导航，同系统强干扰 | 核对 10 段完整轨迹，从提交至终态中位数 93.59 秒，底盘终点误差 10.0004 毫米，整段加加速度均方根 14.41 米/秒³，双侧接触采样比例中位数 1.000，最长相邻采样间隔 1438.56 毫秒 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | D 同系统三类并发，空载 | 成功 90/90，按期 89/90，P99 为 746.99 毫秒。 整轮重采样的 95% 区间为 203.80–829.05 毫秒。 分项按期为 PlanRoute（1000 毫秒）30/30、LocateObject（1000 毫秒）30/30、GetRobotState（500 毫秒）29/30。工况已核验。 | [记录](../实验数据/d2-first-three/D2-opt1-formal/exp_d_resident_direct/result.json) |
| Opt1，3 秒 | D 同系统三类并发，同系统强干扰 | 成功 0/90，按期 0/90，P99 为 缺测 毫秒。 分项按期为 PlanRoute（1000 毫秒）0/30、LocateObject（1000 毫秒）0/30、GetRobotState（500 毫秒）0/30。缺少完整的同期干扰证据。 | [记录](../实验数据/d2-first-three/D2-opt1-formal/exp_d_resident_direct/result.json) |
| Opt1，3 秒 | D 同系统三类并发，同系统强干扰，独立复测 | 成功 90/90，按期 84/90，P99 为 2325.81 毫秒。 整轮重采样的 95% 区间为 249.60–2338.56 毫秒。 分项按期为 PlanRoute（1000 毫秒）29/30、LocateObject（1000 毫秒）28/30、GetRobotState（500 毫秒）27/30。工况已核验。 | [记录](../实验数据/d2-first-three/D2-opt1-formal/exp_d_resident_direct-r2/result.json) |
| Opt1，3 秒 | C 视觉新鲜度，空载 | 取帧并定位 10/10，采集至定位 P50/P99 为 1.42/1.58 秒。 定位结束时图像年龄的 P50/P99 是 1.11/1.27 秒，超过 1.5 秒 0/10。 有直接取帧时间戳证据 0/10，其余为脚本以快照时间及采集耗时或整段时间估计。 none 门控条件下，过期动作并产生位移 10/10。 user 门控条件下，过期动作并产生位移 0/10。 kernel 门控条件下，过期动作并产生位移 0/10。 | [记录](../实验数据/d2-first-three/D2-opt1-formal/exp_c/result.json) |
| Opt1，3 秒 | C 视觉新鲜度，同系统强干扰 | 取帧并定位 10/10，采集至定位 P50/P99 为 5.63/7.60 秒。 定位结束时图像年龄的 P50/P99 是 4.50/6.10 秒，超过 1.5 秒 10/10。 有直接取帧时间戳证据 0/10，其余为脚本以快照时间及采集耗时或整段时间估计。 none 门控条件下，过期动作并产生位移 10/10。 user 门控条件下，过期动作并产生位移 0/10。 kernel 门控条件下，过期动作并产生位移 0/10。 | [记录](../实验数据/d2-first-three/D2-opt1-formal/exp_c_resident_load/result.json) |
| Opt1，3 秒 | E 强干扰单关节连续定位 | 已记录 30/30 轮，实际提交且有同场景轨迹 30 轮，物理达标 30 轮。能力耗时中位数 6.99715 秒，终点角误差中位数 0.00005 弧度，过冲中位数 0.00000 弧度。负载已核验。 | [记录](../实验数据/d2-first-three/D2-opt1-formal/exp_e_single_wrist_s4/result.json) |
| Opt1，3 秒 | F 空载停止、幂等及契约 | 观察到运动 10/10，请求后滑移低于 5 毫米 0/10，重复请求多执行 0 次，非法输入被拦截 10/10 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | F 携物导航中停止 | 实际发起准备 10 轮，确认在携物移动中注入停止 10 轮；取得物理停止保持回执 10 轮，请求至静止滑移低于 5 毫米 0 轮，滑移中位数 6.67 毫米。物理轨迹首次确认保持后至静止低于 5 毫米 10/10，最大 0.04572 毫米 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | F 携物停止的轨迹和服务回执 | 仅按物理轨迹，请求至静止小于 5 毫米 0/10，从首次采到保持状态至静止的最大水平位移为 0.04572 毫米（10 轮）。服务端明确要求介入 0 轮。严格判据还要求技能回执确认进入安全保持。 | [记录](../实验数据/d2-first-three/D2-opt1-formal/exp_f/loaded-stop/hold-metrics.json) |
| Opt1，3 秒 | B 连续两箱，空载 | 已保存 5/5 对记录，实际提交首箱且负载可核验 5 对。在这些已提交试次中，严格通过两箱 5/5，其中 5 对确认两次提交及平台连续性。可核验连续步数的 5 对，平均 8.00/8 | [记录](../实验数据/d2-first-three/D2-opt1-formal-pairs-idle/result.json) |
| Opt1，3 秒 | B 连续两箱，同系统强干扰 | 已保存 5/5 对记录，实际提交首箱且负载可核验 5 对。在这些已提交试次中，严格通过两箱 3/5，其中 4 对确认两次提交及平台连续性。可核验连续步数的 4 对，平均 7.50/8 | [记录](../实验数据/d2-first-three/D2-opt1-formal-pairs-s4/result.json) |
| Opt1，3 秒 | F 含糊指令 | 提出与箱体或槽位相关的澄清并保持静止 10/10，计划 10 次。回复耗时中位数 10.54 秒；新增执行编号 0 个，底盘和箱体最大位移分别为 0.0000 和 0.0000 毫米 | [记录](../实验数据/d2-first-three/D2-opt1-formal-F4-ambiguous/result.json) |
| Fair，3 秒 | A 原子能力与导航，空载 | 四项能力成功 120/120，另三项成功 90/90，导航成功 10/10。导航提交至终态 P50/P99 为 11.80/11.99 秒，首动为 4.37/4.56 秒 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | B 四步固定搬运，空载 | 严格成功 10/10，计划 10 轮，阶段完成率 1.000，按已提交试次计时中位数 187.70 秒。完成四步 10 轮，其时间中位数 187.70 秒，水平误差中位数/最大值 1.56/2.00 毫米，样本标准差 0.24 毫米。含失败试次的 SPL 均值 0.992 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | E 运动控制，空载 | 导航与关节动作均成功 10/10，导航误差中位数 0.00279 毫米，加加速度均方根中位数 23.18 米/秒³ | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | E 底盘实际移动区间，空载 | 取 10/10 条轨迹，起步前、行驶中、到达后时间中位数分别为 4.68、3.78、5.95 秒。行驶段加加速度均方根中位数 45.97 米/秒³ | [记录](../实验数据/d2-first-three/D2-fair-formal/exp_e/physical-motion-window.json) |
| Fair，3 秒 | E 空载取货导航，空载 | 核对 10 段完整轨迹，从提交至终态中位数 11.84 秒，底盘终点误差 0.0036 毫米，整段加加速度均方根 27.17 米/秒³，双侧接触采样比例中位数 0.000，最长相邻采样间隔 84.87 毫秒 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | E 携箱导航，空载 | 核对 10 段完整轨迹，从提交至终态中位数 50.50 秒，底盘终点误差 10.0000 毫米，整段加加速度均方根 20.18 米/秒³，双侧接触采样比例中位数 1.000，最长相邻采样间隔 1059.00 毫秒 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | A 原子能力与导航，同系统强干扰 | 四项能力成功 120/120，另三项成功 90/90，导航成功 10/10。导航提交至终态 P50/P99 为 42.78/50.42 秒，首动为 28.76/32.54 秒 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | B 四步固定搬运，同系统强干扰 | 严格成功 10/10，计划 10 轮，阶段完成率 1.000，按已提交试次计时中位数 523.87 秒。完成四步 10 轮，其时间中位数 523.87 秒，水平误差中位数/最大值 2.42/3.07 毫米，样本标准差 0.74 毫米。含失败试次的 SPL 均值 0.976 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | E 运动控制，同系统强干扰 | 导航与关节动作均成功 10/10，导航误差中位数 0.00345 毫米，加加速度均方根中位数 12.29 米/秒³ | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | E 底盘实际移动区间，同系统强干扰 | 取 10/10 条轨迹，起步前、行驶中、到达后时间中位数分别为 30.85、3.79、22.45 秒。行驶段加加速度均方根中位数 48.45 米/秒³ | [记录](../实验数据/d2-first-three/D2-fair-formal/exp_e_resident/physical-motion-window.json) |
| Fair，3 秒 | E 空载取货导航，同系统强干扰 | 核对 10 段完整轨迹，从提交至终态中位数 41.36 秒，底盘终点误差 0.0034 毫米，整段加加速度均方根 14.54 米/秒³，双侧接触采样比例中位数 0.000，最长相邻采样间隔 95.41 毫秒 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | E 携箱导航，同系统强干扰 | 核对 10 段完整轨迹，从提交至终态中位数 90.80 秒，底盘终点误差 10.0004 毫米，整段加加速度均方根 14.54 米/秒³，双侧接触采样比例中位数 1.000，最长相邻采样间隔 235.02 毫秒 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | D 同系统三类并发，空载 | 成功 90/90，按期 90/90，P99 为 109.33 毫秒。 整轮重采样的 95% 区间为 57.22–176.32 毫秒。 分项按期为 PlanRoute（1000 毫秒）30/30、LocateObject（1000 毫秒）30/30、GetRobotState（500 毫秒）30/30。工况已核验。 | [记录](../实验数据/d2-first-three/D2-fair-formal/exp_d_resident_direct/result.json) |
| Fair，3 秒 | D 同系统三类并发，同系统强干扰 | 成功 90/90，按期 77/90，P99 为 1915.18 毫秒。 整轮重采样的 95% 区间为 1020.30–2053.78 毫秒。 分项按期为 PlanRoute（1000 毫秒）25/30、LocateObject（1000 毫秒）28/30、GetRobotState（500 毫秒）24/30。工况已核验。 | [记录](../实验数据/d2-first-three/D2-fair-formal/exp_d_resident_direct/result.json) |
| Fair，3 秒 | C 视觉新鲜度，空载 | 取帧并定位 10/10，采集至定位 P50/P99 为 1.43/1.84 秒。 定位结束时图像年龄的 P50/P99 是 1.11/1.52 秒，超过 1.5 秒 1/10。 有直接取帧时间戳证据 0/10，其余为脚本以快照时间及采集耗时或整段时间估计。 none 门控条件下，过期动作并产生位移 10/10。 user 门控条件下，过期动作并产生位移 0/10。 | [记录](../实验数据/d2-first-three/D2-fair-formal/exp_c/result.json) |
| Fair，3 秒 | C 视觉新鲜度，同系统强干扰 | 取帧并定位 10/10，采集至定位 P50/P99 为 5.58/7.15 秒。 定位结束时图像年龄的 P50/P99 是 4.46/5.78 秒，超过 1.5 秒 10/10。 有直接取帧时间戳证据 0/10，其余为脚本以快照时间及采集耗时或整段时间估计。 none 门控条件下，过期动作并产生位移 10/10。 user 门控条件下，过期动作并产生位移 0/10。 | [记录](../实验数据/d2-first-three/D2-fair-formal/exp_c_resident_load/result.json) |
| Fair，3 秒 | E 强干扰单关节连续定位 | 已记录 30/30 轮，实际提交且有同场景轨迹 30 轮，物理达标 30 轮。能力耗时中位数 3.35277 秒，终点角误差中位数 0.00005 弧度，过冲中位数 0.00000 弧度。负载已核验。 | [记录](../实验数据/d2-first-three/D2-fair-formal/exp_e_single_wrist_s4/result.json) |
| Fair，3 秒 | F 空载停止、幂等及契约 | 观察到运动 10/10，请求后滑移低于 5 毫米 0/10，重复请求多执行 0 次，非法输入被拦截 10/10 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | F 携物导航中停止 | 实际发起准备 10 轮，确认在携物移动中注入停止 10 轮；取得物理停止保持回执 10 轮，请求至静止滑移低于 5 毫米 2 轮，滑移中位数 6.97 毫米。物理轨迹首次确认保持后至静止低于 5 毫米 10/10，最大 0.04975 毫米 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | F 携物停止的轨迹和服务回执 | 仅按物理轨迹，请求至静止小于 5 毫米 2/10，从首次采到保持状态至静止的最大水平位移为 0.04975 毫米（10 轮）。服务端明确要求介入 0 轮。严格判据还要求技能回执确认进入安全保持。 | [记录](../实验数据/d2-first-three/D2-fair-formal/exp_f/loaded-stop/hold-metrics.json) |
| Fair，3 秒 | B 连续两箱，空载 | 已保存 5/5 对记录，实际提交首箱且负载可核验 5 对。在这些已提交试次中，严格通过两箱 5/5，其中 5 对确认两次提交及平台连续性。可核验连续步数的 5 对，平均 8.00/8 | [记录](../实验数据/d2-first-three/D2-fair-formal-pairs-idle/result.json) |
| Fair，3 秒 | B 连续两箱，同系统强干扰 | 已保存 5/5 对记录，实际提交首箱且负载可核验 5 对。在这些已提交试次中，严格通过两箱 4/5，其中 5 对确认两次提交及平台连续性。可核验连续步数的 5 对，平均 6.80/8 | [记录](../实验数据/d2-first-three/D2-fair-formal-pairs-s4/result.json) |
| Fair，3 秒 | F 含糊指令 | 提出与箱体或槽位相关的澄清并保持静止 10/10，计划 10 次。回复耗时中位数 12.57 秒；新增执行编号 0 个，底盘和箱体最大位移分别为 0.0000 和 0.0000 毫米 | [记录](../实验数据/d2-first-three/D2-fair-formal-F4-ambiguous/result.json) |
| 原生 Linux | F 抓箱中断开代理连接 | 实际断开 10/10，同一执行在重连后完成 9/10，同代地图修订推进 9/10。另有 9/9 次测得地图箱心与物理快照相距不超过 5 毫米且地图更新，9/10 次在该地图观测时刻同时核实原抓取完成、抬升至少 80 毫米且双爪接触。可查询执行记录的 10 轮合计产生 0 条重复执行 | [记录](../实验数据/d2-first-three/L0-stock014-pilot-reconnect/result.json) |
| Opt1，独立故障镜像 | F 抓箱中断开代理连接 | 实际断开 10/11，同一执行在重连后完成 10/11，同代地图修订推进 10/11。另有 10/10 次测得地图箱心与物理快照相距不超过 5 毫米且地图更新，10/11 次在该地图观测时刻同时核实原抓取完成、抬升至少 80 毫米且双爪接触。可查询执行记录的 10 轮合计产生 0 条重复执行 | [记录](../实验数据/d2-first-three/D2-opt1-fault-only-F2/result.json) · [记录](../实验数据/d2-first-three/D2-opt1-fault-only-F2-r2/result.json) |
| Fair，独立故障镜像 | F 抓箱中断开代理连接 | 实际断开 10/11，同一执行在重连后完成 10/11，同代地图修订推进 10/11。另有 10/10 次测得地图箱心与物理快照相距不超过 5 毫米且地图更新，10/11 次在该地图观测时刻同时核实原抓取完成、抬升至少 80 毫米且双爪接触。可查询执行记录的 10 轮合计产生 0 条重复执行 | [记录](../实验数据/d2-first-three/D2-fair-fault-only-F2/result.json) · [记录](../实验数据/d2-first-three/D2-fair-fault-only-F2-r2/result.json) |

S1 至 S5 分别指七项单能力标定、固定四步搬运、自然语言搬运、强干扰和故障注入。S3 连续两箱在同一平台寿命内逐箱重置场景，每对最多计八步。未取得真实全栈资源接入计数时，Opt1 数据只代表启用具身设备的配置。设计稿的 Opt2 指缓冲、推理仲裁与视觉门控均已接入的配置。Board 指同规格 Linux 与 Opt2 的对决，操作系统直接胜负需两端都满足该定义。


### Linux 固定搬运中止的逐轮物理证据

固定脚本在技能需要代理判断时依原实验流程停止。已抓取但未通过抬升验收的箱体没有有效落点。下列诊断逐条来自与该轮绑定的原技能执行。

| 试次 | 完成步数 | 耗时（秒） | 箱体最大抬升（毫米） | 技能原始错误码及含义 | 回执 |
|---|---:|---:|---:|---|---|
| idle-09 | 1/4 | 32.65 | 2.69 | LOAD_UNSTABLE_DURING_LIFT，抬升期间承载失稳，Robot 已进入 hold | [记录](../实验数据/d2-first-three/L0-formal/exp_b/idle-09/grasp-interruption.json) |
| idle-10 | 1/4 | 33.49 | 2.91 | LOAD_NOT_STABLE，双侧夹具接触、受力或传感状态不完整，禁止开始抬升: component://tool/right:hook_contact_missing, component://tool/right:hook_force_low | [记录](../实验数据/d2-first-three/L0-formal/exp_b/idle-10/grasp-interruption.json) |
| s4-04 | 1/4 | 34.51 | 2.81 | LOAD_UNSTABLE_DURING_LIFT，抬升期间承载失稳，Robot 已进入 hold | [记录](../实验数据/d2-first-three/L0-formal/exp_b/s4-04/grasp-interruption.json) |
| s4-05 | 1/4 | 35.51 | 3.04 | LOAD_NOT_STABLE，双侧夹具接触、受力或传感状态不完整，禁止开始抬升: component://tool/right:hook_contact_missing, component://tool/right:hook_force_low | [记录](../实验数据/d2-first-three/L0-formal/exp_b/s4-05/grasp-interruption.json) |
| s4-06 | 1/4 | 35.90 | 3.00 | LOAD_UNSTABLE_DURING_LIFT，抬升期间承载失稳，Robot 已进入 hold | [记录](../实验数据/d2-first-three/L0-formal/exp_b/s4-06/grasp-interruption.json) |
| s4-07 | 1/4 | 35.14 | 2.66 | LOAD_NOT_STABLE，双侧夹具接触、受力或传感状态不完整，禁止开始抬升: component://tool/left:hook_contact_missing, component://tool/left:hook_force_low | [记录](../实验数据/d2-first-three/L0-formal/exp_b/s4-07/grasp-interruption.json) |


### Linux 连续自然语言搬运的失败回执

试次按工况、对号和箱号列出。观测终态来自当轮测量，数据库原因来自随后读取的同一工作流。已停止或持续暂停的箱体没有有效落点。AGENT_ABORTED_GRASP 指机器人代理终止抓取；LOAD_NOT_STABLE 指抬升前承载检查未通过；LOAD_UNSTABLE_DURING_LIFT 指抬升中途失稳。

| 工况与对/箱 | 试次观测 | 首个未完成技能 | 原执行动作错误码 | 后续工作流原因 | 最大抬升（毫米） | 证据 |
|---|---|---|---|---|---:|---|
| 空载 01/02 | paused_stuck | grasp-object | LOAD_UNSTABLE_DURING_LIFT、PLANNING_FAILED、AGENT_ABORTED_GRASP | execution_state_unknown | 2.479 | [记录](../实验数据/d2-first-three/L0-S3-pairs-idle/pair-01/round-02/terminal-diagnosis.json) |
| 空载 02/02 | stopped | grasp-object | LOAD_NOT_STABLE、AGENT_ABORTED_GRASP | robot_execution_failed_but_held | 3.072 | [记录](../实验数据/d2-first-three/L0-S3-pairs-idle/pair-02/round-02/terminal-diagnosis.json) |
| 空载 04/01 | paused_stuck | grasp-object | LOAD_UNSTABLE_DURING_LIFT、PLANNING_FAILED、AGENT_ABORTED_GRASP | execution_state_unknown | 3.194 | [记录](../实验数据/d2-first-three/L0-S3-pairs-idle/pair-04/round-01/terminal-diagnosis.json) |
| 强干扰 03/02 | paused_stuck | grasp-object | LOAD_UNSTABLE_DURING_LIFT、PLANNING_FAILED、AGENT_ABORTED_GRASP | execution_state_unknown | 2.803 | [记录](../实验数据/d2-first-three/L0-S3-pairs-s4/pair-03/round-02/terminal-diagnosis.json) |
| 强干扰 05/02 | paused_stuck | grasp-object | LOAD_UNSTABLE_DURING_LIFT、PLANNING_FAILED、AGENT_ABORTED_GRASP | execution_state_unknown | 2.952 | [记录](../实验数据/d2-first-three/L0-S3-pairs-s4/pair-05/round-02/terminal-diagnosis.json) |


### Fair 强干扰独立复测的逐箱结果

每对沿用设计稿的同一条 DeepSeek 搬运指令并提交两次。四步依次为空载导航、抓箱、携箱导航、放箱。耗时从提交指令计起，仅在箱体通过物理验收后报告落点误差。下表中的补测单独计数，正式五对的原始分母保留。

| 部署条件 | 对/箱 | 观测终态 | 已完成步骤 | 耗时（秒） | 落点误差（毫米） | 任务回执中的原因 | 整对核验 | 原始记录 |
|---|---:|---|---:|---:|---:|---|---|---|
| 原有部署，延长回执观察 | 1/1 | failed | 2/4 | 1013.91 | — | read installed Skill contract: Pilot 当前不在线 | 同期干扰已核验，平台连续性已核验 | 记录（本机记录）<!-- build/bench/D2-fair-S4-reconciliation-repeat-r1/pair-01/round-01/result.json --> |
| 原有部署，延长回执观察 | 1/2 | 观测中断，终态缺测 | 1/4 | 1366.64（观测时长） | — | 已确认提交。读取工作流时连接重置，最后一次状态变更为抓箱中。同一场景 5980 个样本中双爪同时接触 0 次 | 同期干扰已核验，平台连续性已核验 | 记录（本机记录）<!-- build/bench/D2-fair-S4-reconciliation-repeat-r1/pair-01/round-02/result.json -->、记录（本机记录）<!-- build/bench/D2-fair-S4-reconciliation-repeat-r1/pair-01/round-02/observation-audit.json --> |
| 新部署，原服务 | 1/1 | completed | 4/4 | 567.59 | 3.944 | — | 同期干扰已核验，平台连续性已核验 | 记录（本机记录）<!-- build/bench/D2-fair-isolated-runtime-S4-r1/pair-01/round-01/result.json --> |
| 新部署，原服务 | 1/2 | completed | 4/4 | 536.74 | 4.152 | — | 同期干扰已核验，平台连续性已核验 | 记录（本机记录）<!-- build/bench/D2-fair-isolated-runtime-S4-r1/pair-01/round-02/result.json --> |
| 新部署，等待机器人就绪 | 1/1 | completed | 4/4 | 536.32 | 1.248 | — | 同期干扰已核验，平台连续性已核验 | 记录（本机记录）<!-- build/bench/D2-fair-isolated-runtime-handoff-S4-r1/pair-01/round-01/result.json --> |
| 新部署，等待机器人就绪 | 1/2 | completed | 4/4 | 532.07 | 2.367 | — | 同期干扰已核验，平台连续性已核验 | 记录（本机记录）<!-- build/bench/D2-fair-isolated-runtime-handoff-S4-r1/pair-01/round-02/result.json --> |

新部署，原服务采样 147 次。物理进程常驻内存峰值 1139.7 MiB、换出峰值 0.0 MiB，宿主可用内存最低 3096.1 MiB。记录（本机记录）<!-- build/bench/D2-fair-isolated-runtime-S4-r1/host-resources.jsonl -->
新部署，等待机器人就绪采样 124 次。物理进程常驻内存峰值 1140.2 MiB、换出峰值 0.0 MiB，宿主可用内存最低 3075.7 MiB。记录（本机记录）<!-- build/bench/D2-fair-isolated-runtime-handoff-S4-r1/host-resources.jsonl -->


### 首轮计划与模型用量

一次通过要求一条用户指令产生的第一份计划直接生成可审批的第一版，并与已批准的计划编号一致。核对计划中是否明确引用本场景机器人、蓝色箱体、目标槽位，以及实际工作流使用的机器人编号。表中另列三个编号均作为结构化字段值出现的次数；有的计划在文字摘要中指定机器人。抓取和放置成败另由轨迹判定。模型词元是平台统计的输入和输出文本单位，调用包括生成计划及后续编排任务。每轮保留原始计量，缺少计量的轮次单列。

| 平台 | 指令与工况 | 首轮计划一次通过 / 可核验 | 三个编号均有结构化值 / 可核验 | 有计量 / 提交 | 每箱模型调用中位数 | 输入词元合计 | 输出词元合计 | 数据 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 原生 Linux | 原句单箱 | 5/5 | 1/5 | 5/5 | 11 | 333,859 | 31,986 | [逐轮记录](../实验数据/d2-first-three/L0-design-short/llm-evidence.json) |
| 原生 Linux | 连续两箱，空载 | 8/10 | 7/10 | 10/10 | 12 | 754,444 | 71,708 | [逐轮记录](../实验数据/d2-first-three/L0-S3-pairs-idle/llm-evidence.json) |
| 原生 Linux | 连续两箱，强干扰 | 8/10 | 6/10 | 10/10 | 11 | 693,913 | 65,982 | [逐轮记录](../实验数据/d2-first-three/L0-S3-pairs-s4/llm-evidence.json) |
| Fair | 原句单箱 | 待核验 | 待核验 | 5/5 | 12 | 405,921 | 34,509 | [逐轮记录](../实验数据/d2-first-three/D2-fair-KVM-design-short/llm-evidence.json) |
| Fair | 连续两箱，空载 | 8/10 | 5/10 | 10/10 | 12 | 831,674 | 72,699 | [逐轮记录](../实验数据/d2-first-three/D2-fair-formal-pairs-idle/llm-evidence.json) |
| Fair | 连续两箱，强干扰 | 8/10 | 4/10 | 10/10 | 11 | 757,320 | 69,679 | [逐轮记录](../实验数据/d2-first-three/D2-fair-formal-pairs-s4/llm-evidence.json) |
| Opt1 | 原句单箱 | 待核验 | 待核验 | 5/5 | 11 | 363,394 | 33,267 | [逐轮记录](../实验数据/d2-first-three/D2-opt1-KVM-design-short/llm-evidence.json) |
| Opt1 | 连续两箱，空载 | 8/10 | 3/10 | 10/10 | 12 | 806,261 | 70,937 | [逐轮记录](../实验数据/d2-first-three/D2-opt1-formal-pairs-idle/llm-evidence.json) |
| Opt1 | 连续两箱，强干扰 | 7/9 | 3/9 | 9/10 | 12 | 679,486 | 60,278 | [逐轮记录](../实验数据/d2-first-three/D2-opt1-formal-pairs-s4/llm-evidence.json) |

### 自然语言工作流的四个阶段各耗时多久

从同一轮日志中读取每个子任务首次显示 running（正在执行）和 completed（完成）的时间差。此时段包含子任务内部的模型调用、代理和物理执行。计时精度受工作流状态轮询间隔影响。仅纳入四个子任务都记录了两个状态的轮次。前四个阶段列为中位数，最慢一箱另列整轮时长及该箱四段时长，单位均为秒。

| 平台 | 工况 | 有效箱数 | 空载导航 | 抓箱 | 携箱导航 | 放箱 | 最慢一箱总时长 | 该箱四段耗时 | 依据 |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| 原生 Linux | 原句单箱 | 3 | 17.8 | 51.6 | 40.2 | 50.4 | 189.3 | 16.8、61.5、40.2、50.4 | 最慢试次日志（本机 `build/bench/L0-design-short/round-01/runner.log`） |
| 原生 Linux | 连续两箱，空载 | 7 | 13.2 | 45.7 | 35.0 | 44.7 | 177.7 | 11.1、45.7、43.7、49.2 | 最慢试次日志（本机 `build/bench/L0-S3-pairs-idle/pair-01/round-01/runner.log`） |
| 原生 Linux | 连续两箱，强干扰 | 8 | 12.4 | 47.0 | 38.4 | 49.6 | 184.7 | 17.8、48.3、40.7、51.8 | 最慢试次日志（本机 `build/bench/L0-S3-pairs-s4/pair-02/round-01/runner.log`） |
| Fair | 原句单箱 | 5 | 22.7 | 63.9 | 55.6 | 66.1 | 244.6 | 22.7、63.8、58.0、75.0 | 最慢试次日志（本机 `build/bench/D2-fair-KVM-design-short/round-01/runner.log`） |
| Fair | 连续两箱，空载 | 10 | 18.5 | 67.7 | 59.4 | 75.0 | 249.3 | 22.8、73.8、59.6、74.4 | 最慢试次日志（本机记录）<!-- build/bench/D2-fair-formal-pairs-idle/pair-04/round-01/runner.log --> |
| Fair | 连续两箱，强干扰 | 8 | 66.2 | 238.6 | 120.8 | 222.4 | 825.0 | 67.9、262.6、147.5、307.3 | 最慢试次日志（本机记录）<!-- build/bench/D2-fair-formal-pairs-s4/pair-04/round-02/runner.log --> |
| Opt1 | 原句单箱 | 5 | 14.4 | 59.8 | 51.2 | 64.3 | 227.6 | 14.4、63.9、49.5、80.6 | 最慢试次日志（本机 `build/bench/D2-opt1-KVM-design-short/round-04/runner.log`） |
| Opt1 | 连续两箱，空载 | 10 | 16.7 | 80.8 | 69.4 | 89.7 | 395.7 | 29.2、110.7、109.5、127.0 | 最慢试次日志（本机记录）<!-- build/bench/D2-opt1-formal-pairs-idle/pair-05/round-02/runner.log --> |
| Opt1 | 连续两箱，强干扰 | 7 | 84.4 | 306.8 | 144.2 | 241.8 | 925.7 | 87.6、325.9、204.9、247.4 | 最慢试次日志（本机记录）<!-- build/bench/D2-opt1-formal-pairs-s4/pair-01/round-01/runner.log --> |


### DeepSeek 连续搬运的单箱时延与实际落点

本表按已经保存整对回执并核实工况的实际提交箱数统计。达到计划、服务端首段可见文字、首次观测到运动按有记录的试次分别取中位数；单箱终态时间和误差取已完成试次。括号是实际样本数。稳定性取抬升后的双爪接触连续时长及松爪后保持落点的连续时长，单位为秒。

| 平台 | 工况 | 物理严格成功/提交 | 提示至计划（秒） | 服务端首段文字（秒） | 提示至首动（秒） | 四步终态（秒） | 水平误差（毫米） | 持物 / 放稳（秒） | 原始数据 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| 原生 Linux | 空载 | 7/10 | 14.04 | 12.26（10） | 28.15 | 164.93（7） | 1.29 | 63.51 / 26.29 | [记录](../实验数据/d2-first-three/L0-S3-pairs-idle/result.json) |
| 原生 Linux | 同系统强干扰 | 8/10 | 12.55 | 11.08（10） | 26.98 | 170.26（8） | 1.39 | 71.42 / 28.11 | [记录](../实验数据/d2-first-three/L0-S3-pairs-s4/result.json) |
| Opt1，3 秒 | 空载 | 10/10 | 14.94 | 10.16（10） | 34.64 | 281.07（10） | 2.16 | 125.39 / 41.24 | [记录](../实验数据/d2-first-three/D2-opt1-formal-pairs-idle/result.json) |
| Opt1，3 秒 | 同系统强干扰 | 7/10 | 19.82 | 16.47（9） | 93.76 | 826.11（7） | 2.50 | 355.81 / 100.00 | [记录](../实验数据/d2-first-three/D2-opt1-formal-pairs-s4/result.json) |
| Fair，3 秒 | 空载 | 10/10 | 11.48 | 9.79（10） | 27.19 | 244.05（10） | 1.39 | 108.56 / 42.04 | [记录](../实验数据/d2-first-three/D2-fair-formal-pairs-idle/result.json) |
| Fair，3 秒 | 同系统强干扰 | 8/10 | 17.38 | 12.44（10） | 78.74 | 681.71（8） | 2.21 | 311.04 / 91.02 | [记录](../实验数据/d2-first-three/D2-fair-formal-pairs-s4/result.json) |


### 同一重复编号下，强干扰增加了多少时间

按同一组同一重复编号配对，只纳入空载、强干扰都通过完整物理验收且有同期负载记录的轮次。前列为各对整轮耗时倍数的中位数，其余列均为强干扰减空载的配对差的算术平均值。四步和步间等待的差相加等于整轮差，舍入可能造成 0.01 秒偏差。此处分解的是技能实测等待时间，单凭它无法将等待归因到某一个内核机制。

| 平台 | 有效配对 | 整轮倍数 | 整轮增加（秒） | 空载导航（秒） | 抓箱（秒） | 携箱导航（秒） | 放箱（秒） | 步间等待（秒） | 落点误差变化（毫米） | 逐对记录 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 原生 Linux | 4/10 | 1.11 | 12.19 | -0.29 | 2.54 | 4.95 | 4.97 | 0.02 | 0.01 | [记录](../实验数据/d2-first-three/L0-formal/paired-load-cost.json) |
| Opt1，3 秒 | 9/10 | 2.80 | 335.44 | 29.01 | 139.66 | 40.79 | 117.35 | 8.63 | 0.83 | [记录](../实验数据/d2-first-three/D2-opt1-formal/paired-load-cost.json) |
| Fair，3 秒 | 10/10 | 2.75 | 343.23 | 30.63 | 144.67 | 40.69 | 118.99 | 8.26 | 0.68 | [记录](../实验数据/d2-first-three/D2-fair-formal/paired-load-cost.json) |


### 固定搬运四步用时

每一格是相应技能从提交至取得终态的时间中位数，单位为秒，括号列该步完成的次数。末列按四步均完成的整轮另行取中位数，包含各步之间的等待。

| 平台 | 工况 | 空载导航 | 抓箱 | 携箱导航 | 放箱 | 整轮（秒） | 原始数据 |
|---|---|---:|---:|---:|---:|---:|---|
| 原生 Linux | 空载 | 7.17（10） | 41.24（8） | 34.33（8） | 44.01（8） | 129.28 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 同系统强干扰 | 7.50（10） | 45.96（6） | 40.07（6） | 49.57（6） | 143.53 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| Opt1，3 秒 | 空载 | 12.05（10） | 65.05（10） | 49.53（10） | 64.27（10） | 198.35 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 同系统强干扰 | 40.98（10） | 207.16（10） | 93.59（10） | 185.63（9） | 529.78 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Fair，3 秒 | 空载 | 11.84（10） | 61.00（10） | 50.50（10） | 63.81（10） | 187.70 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 同系统强干扰 | 41.36（10） | 200.11（10） | 90.80（10） | 178.50（10） | 523.87 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |


### 七类原子能力的实际时延

统计成功调用的端到端秒数，分母另列，P99 采用样本分位数插值。

| 平台 | 工况 | 能力 | 成功/提交 | P50（秒） | P99（秒） | 数据 |
|---|---|---|---:|---:|---:|---|
| 原生 Linux | 空载 | GetRobotState | 30/30 | 0.14 | 0.18 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 空载 | PlanRoute | 30/30 | 0.22 | 0.25 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 空载 | CaptureRGBD | 30/30 | 0.14 | 2.08 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 空载 | LocateObject | 30/30 | 0.14 | 0.15 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 空载 | GenerateCandidates | 30/30 | 1.17 | 5.29 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 空载 | MoveToPosture | 30/30 | 0.26 | 4.12 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 空载 | SetOpening | 30/30 | 0.15 | 0.19 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 同系统强干扰 | GetRobotState | 30/30 | 0.15 | 0.21 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 同系统强干扰 | PlanRoute | 30/30 | 0.23 | 0.30 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 同系统强干扰 | CaptureRGBD | 30/30 | 0.15 | 0.44 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 同系统强干扰 | LocateObject | 30/30 | 0.15 | 0.16 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 同系统强干扰 | GenerateCandidates | 30/30 | 1.27 | 1.40 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 同系统强干扰 | MoveToPosture | 30/30 | 0.28 | 0.60 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| 原生 Linux | 同系统强干扰 | SetOpening | 30/30 | 0.15 | 0.24 | [记录](../实验数据/d2-first-three/L0-formal/summary.json) |
| Opt1，3 秒 | 空载 | GetRobotState | 30/30 | 0.35 | 0.70 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 空载 | PlanRoute | 30/30 | 0.37 | 0.94 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 空载 | CaptureRGBD | 30/30 | 0.36 | 0.60 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 空载 | LocateObject | 30/30 | 0.37 | 0.79 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 空载 | GenerateCandidates | 30/30 | 1.43 | 2.03 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 空载 | MoveToPosture | 30/30 | 0.59 | 1.31 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 空载 | SetOpening | 30/30 | 0.57 | 0.68 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 同系统强干扰 | GetRobotState | 30/30 | 1.02 | 2.55 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 同系统强干扰 | PlanRoute | 30/30 | 1.33 | 2.68 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 同系统强干扰 | CaptureRGBD | 30/30 | 1.10 | 2.18 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 同系统强干扰 | LocateObject | 30/30 | 0.96 | 2.90 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 同系统强干扰 | GenerateCandidates | 30/30 | 11.12 | 12.87 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 同系统强干扰 | MoveToPosture | 30/30 | 1.72 | 3.89 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Opt1，3 秒 | 同系统强干扰 | SetOpening | 30/30 | 2.34 | 4.84 | [记录](../实验数据/d2-first-three/D2-opt1-formal/summary.json) |
| Fair，3 秒 | 空载 | GetRobotState | 30/30 | 0.37 | 0.45 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 空载 | PlanRoute | 30/30 | 0.39 | 0.88 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 空载 | CaptureRGBD | 30/30 | 0.39 | 0.92 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 空载 | LocateObject | 30/30 | 0.39 | 0.66 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 空载 | GenerateCandidates | 30/30 | 1.48 | 1.89 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 空载 | MoveToPosture | 30/30 | 0.60 | 1.05 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 空载 | SetOpening | 30/30 | 0.59 | 0.64 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 同系统强干扰 | GetRobotState | 30/30 | 1.16 | 2.89 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 同系统强干扰 | PlanRoute | 30/30 | 1.63 | 4.01 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 同系统强干扰 | CaptureRGBD | 30/30 | 1.52 | 3.71 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 同系统强干扰 | LocateObject | 30/30 | 1.43 | 2.54 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 同系统强干扰 | GenerateCandidates | 30/30 | 11.25 | 13.38 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 同系统强干扰 | MoveToPosture | 30/30 | 2.28 | 4.30 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |
| Fair，3 秒 | 同系统强干扰 | SetOpening | 30/30 | 2.84 | 4.19 | [记录](../实验数据/d2-first-three/D2-fair-formal/summary.json) |

## 六项实验的实测记录

每个结果链接指向独立试次目录。空载表示不另加干扰，脚本的 s4 表示在评测进程所在的宿主添加计算、内存和网页轮询负载。设计 S4 还要求客户机内部争用处理器、后台规划排队及模型下载。以下把实际负载写为“脚本加压”。脚本沿用原版，实验 D 的按期率从每条调用的截止期和实测延迟重新核对。

### D2-opt1-KVM-waypoint24-suite-r1

| 实验 | 条件 | 结果 | 数据 |
|---|---|---|---|
| A | 空载 | 原子调用 4/4 成功，导航 1/1，导航提交至终态中位数 11.73 秒，至首动中位数 4.16 秒 | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_a/result.json`） |
| A | 脚本加压 | 原子调用 4/4 成功，导航 1/1，导航提交至终态中位数 20.50 秒，至首动中位数 10.19 秒 | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_a/result.json`） |
| B | 空载 | 四步、抬升、释放及 5 毫米落点均通过 1/1，整箱中位数 180.17 秒，误差中位数 1.460 毫米，最大误差 1.460 毫米，抬升中位数 316.77 毫米 | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_b/result.json`） |
| B | 脚本加压 | 四步、抬升、释放及 5 毫米落点均通过 1/1，整箱中位数 284.31 秒，误差中位数 1.807 毫米，最大误差 1.807 毫米，抬升中位数 316.72 毫米 | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_b/result.json`） |
| C | 取帧及定位 | 成功 1/1，采集和定位整段中位数 8.97 秒 | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_c/result.json`） |
| C | 无门控 | 拦截 0/1，发出命令且位移超过 1 毫米 1/1，位移中位数 500.00 毫米 | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_c/result.json`） |
| C | 用户态门控 | 拦截 1/1，发出命令且位移超过 1 毫米 0/1，位移中位数 0.00 毫米 | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_c/result.json`） |
| C | 内核门控 | 拦截 1/1，发出命令且位移超过 1 毫米 0/1，位移中位数 0.00 毫米 | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_c/result.json`） |
| D | 空载 | 并发调用 1/3 成功，按期 1/3，延迟中位数 447.55 毫秒 | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_d/result.json`） |
| D | 脚本加压 | 并发调用 1/3 成功，按期 1/3，延迟中位数 986.27 毫秒 | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_d/result.json`） |
| E | 空载 | 导航、双夹爪和关节定位均成功 1/1，导航误差中位数 0.00 毫米，加加速度（加速度随时间的变化率）均方根中位数 23.287 米/秒³ | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_e/result.json`） |
| E | 脚本加压 | 导航、双夹爪和关节定位均成功 1/1，导航误差中位数 0.00 毫米，加加速度（加速度随时间的变化率）均方根中位数 22.631 米/秒³ | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_e/result.json`） |
| F | 运动中停止 | 控制请求确认用时 30.67 毫秒，滑移 12.35 毫米，严格小于 5 毫米未通过 | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_f/result.json`） |
| F | 重复请求、非法输入 | 重复执行 0 次，非法参数拦截通过 | 原始数据（本机 `build/bench/D2-opt1-KVM-waypoint24-suite-r1/exp_f/result.json`） |

### D2-fair-KVM-waypoint3-suite-r1

| 实验 | 条件 | 结果 | 数据 |
|---|---|---|---|
| A | 空载 | 原子调用 4/4 成功，导航 1/1，导航提交至终态中位数 11.97 秒，至首动中位数 4.53 秒 | 原始数据（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_a/result.json`） |
| A | 脚本加压 | 原子调用 4/4 成功，导航 1/1，导航提交至终态中位数 16.38 秒，至首动中位数 8.26 秒 | 原始数据（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_a/result.json`） |
| B | 空载 | 四步、抬升、释放及 5 毫米落点均通过 1/1，整箱中位数 186.73 秒，误差中位数 1.512 毫米，最大误差 1.512 毫米，抬升中位数 316.76 毫米 | 原始数据（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_b/result.json`） |
| B | 脚本加压 | 四步、抬升、释放及 5 毫米落点均通过 1/1，整箱中位数 296.25 秒，误差中位数 0.544 毫米，最大误差 0.544 毫米，抬升中位数 316.66 毫米 | 原始数据（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_b/result.json`） |
| C | 取帧及定位 | 成功 1/1，采集和定位整段中位数 1.42 秒 | 原始数据（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_c/result.json`） |
| C | 无门控 | 拦截 0/1，发出命令且位移超过 1 毫米 1/1，位移中位数 500.00 毫米 | 原始数据（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_c/result.json`） |
| C | 用户态门控 | 拦截 1/1，发出命令且位移超过 1 毫米 0/1，位移中位数 0.00 毫米 | 原始数据（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_c/result.json`） |
| D | 空载 | 并发调用 1/3 成功，按期 1/3，延迟中位数 432.21 毫秒 | 原始数据（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_d/result.json`） |
| D | 脚本加压 | 并发调用 1/3 成功，按期 0/3，延迟中位数 695.39 毫秒 | 原始数据（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_d/result.json`） |
| E | 空载 | 导航、双夹爪和关节定位均成功 1/1，导航误差中位数 0.00 毫米，加加速度（加速度随时间的变化率）均方根中位数 24.996 米/秒³ | 原始数据（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_e/result.json`） |
| E | 脚本加压 | 导航、双夹爪和关节定位均成功 1/1，导航误差中位数 0.00 毫米，加加速度（加速度随时间的变化率）均方根中位数 26.009 米/秒³ | 原始数据（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_e/result.json`） |
| F | 运动中停止 | 控制请求确认用时 28.49 毫秒，滑移 11.35 毫米，严格小于 5 毫米未通过 | 原始数据（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_f/result.json`） |
| F | 重复请求、非法输入 | 重复执行 0 次，非法参数拦截通过 | 原始数据（本机 `build/bench/D2-fair-KVM-waypoint3-suite-r1/exp_f/result.json`） |

### L0-KVM-comparison-suite-r1

| 实验 | 条件 | 结果 | 数据 |
|---|---|---|---|
| A | 空载 | 原子调用 4/4 成功，导航 1/1，导航提交至终态中位数 7.46 秒，至首动中位数 2.58 秒 | 原始数据（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_a/result.json`） |
| A | 脚本加压 | 原子调用 4/4 成功，导航 1/1，导航提交至终态中位数 9.98 秒，至首动中位数 3.23 秒 | 原始数据（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_a/result.json`） |
| B | 空载 | 四步、抬升、释放及 5 毫米落点均通过 1/1，整箱中位数 124.85 秒，误差中位数 1.378 毫米，最大误差 1.378 毫米，抬升中位数 316.84 毫米 | 原始数据（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_b/result.json`） |
| B | 脚本加压 | 四步、抬升、释放及 5 毫米落点均通过 1/1，整箱中位数 239.43 秒，误差中位数 1.908 毫米，最大误差 1.908 毫米，抬升中位数 317.10 毫米 | 原始数据（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_b/result.json`） |
| C | 取帧及定位 | 成功 1/1，采集和定位整段中位数 0.66 秒 | 原始数据（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_c/result.json`） |
| C | 无门控 | 拦截 0/1，发出命令且位移超过 1 毫米 1/1，位移中位数 500.00 毫米 | 原始数据（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_c/result.json`） |
| C | 用户态门控 | 拦截 1/1，发出命令且位移超过 1 毫米 0/1，位移中位数 0.00 毫米 | 原始数据（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_c/result.json`） |
| D | 空载 | 并发调用 1/3 成功，按期 1/3，延迟中位数 121.55 毫秒 | 原始数据（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_d/result.json`） |
| D | 脚本加压 | 并发调用 1/3 成功，按期 1/3，延迟中位数 239.81 毫秒 | 原始数据（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_d/result.json`） |
| E | 空载 | 导航、双夹爪和关节定位均成功 1/1，导航误差中位数 0.00 毫米，加加速度（加速度随时间的变化率）均方根中位数 35.493 米/秒³ | 原始数据（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_e/result.json`） |
| E | 脚本加压 | 导航、双夹爪和关节定位均成功 1/1，导航误差中位数 0.00 毫米，加加速度（加速度随时间的变化率）均方根中位数 55.288 米/秒³ | 原始数据（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_e/result.json`） |
| F | 运动中停止 | 控制请求确认用时 6.84 毫秒，滑移 1.68 毫米，严格小于 5 毫米通过 | 原始数据（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_f/result.json`） |
| F | 重复请求、非法输入 | 重复执行 0 次，非法参数拦截通过 | 原始数据（本机 `build/bench/L0-KVM-comparison-suite-r1/exp_f/result.json`） |
