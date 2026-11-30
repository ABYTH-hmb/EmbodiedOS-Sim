# Semantic 与 StarryOS 联调及控制验收

本机 RISC-V StarryOS 已通过 TCP 与 Semantic 执行链路连接。真实 Pilot 触发测试 Skill 后，StarryOS 计算底盘、一个机械臂关节和一个夹爪的分段目标，Semantic 把目标交给本机 MuJoCo。测试读取仿真反馈核对每段结果，并将 guest 回执写回平台。同一场景还通过平台停止接口取消了进行中的底盘动作。

## 为什么这样连接

Linux 宿主运行 Semantic Server、Pilot、Python Skill Worker、Bridge、QEMU 和 MuJoCo。StarryOS guest 运行静态 C11 Edge Agent。它主动连接 QEMU 用户网络的宿主地址 `10.0.2.2`，与 Linux 上只监听回环地址的 Bridge 收发 TCP 消息。它还在 guest 内通过 `ioctl` 查询 `/dev/embodied` 的 ABI 版本。主机校验该版本和 Edge Agent 源码指纹，避免旧镜像或宿主替身被当成 guest 结果。

测试 Skill 通过平台设备调试 API 下发，带一次性票据连接宿主回环地址上的 Bridge。每一步从 Semantic 获取真实 MuJoCo 位姿、关节角或夹爪行程，发给 StarryOS。StarryOS 计算限幅后的下一目标，由 Linux 适配器提交至仿真命令 API。仿真仍运行动力学和底层伺服，下一步使用上一条命令完成后实际观测的状态。这样可单独核对 StarryOS 的决策与平台的物理执行，也保留现有平台对技能和结果的管理。

本次生产改动位于 guest 用户态、仿真测试用例和宿主接入工具。系统调用来自现有 StarryOS。已通过测试的管理接口是现有设备的版本查询，混合关键性、内核缓冲区配额和 AI 作业队列是各自的后续验收对象。

## 实测结果与证据

| 功能 | 判定与实测 | 验证范围 |
| --- | --- | --- |
| Boot、网络与 ABI | 实际 QEMU 启动、DHCP 获得地址、guest 建立 TCP 连接，hello 带 ABI 1 及正确源码 SHA-256。 | 单机 WSL Ubuntu、RISC-V64、SMP1。 |
| 协议异常处理 | 分片帧成功接收，重复请求原样返回，乱序与同序号改内容被拒绝。超长帧和无效 TTL 后关闭连接，恢复后继续执行。 | 同一 guest 进程保持最近请求的去重状态。 |
| Pilot 启动运动 | `starry-motion-demo` 通过 Semantic Web 网关使用设备调试 API 启动。执行 `rex-01ec693c-e780-498d-95d9-6d02204b6cfc` 完成，平台保存 guest 任务号 `bridge-f9d9ba9e4dcc49e9`、序号 22、`holding`，以及 4 段底盘和 6 段关节/夹爪动作。 | 真实 Server、Pilot、Python Worker、Bridge、StarryOS 和 MuJoCo。入口使用结构化调试请求。 |
| 底盘控制 | 真实位置沿 X 轴 0 → −125 → −220 → −95 → 0 mm，4 段仿真命令均成功。阻挡位注入时从 −220 mm 保持在 −220 mm。 | 短距离往返、离散位置反馈和保持，阻挡信号由测试注入。 |
| 机械臂 | 左臂第 1 关节请求 120 mrad，实际达到 119 mrad，随后回到 1 mrad。 | 一个关节的小行程往返。 |
| 夹爪 | 左夹爪请求 12 mm，实际达到 10 mm，随后回到 2 mm，符合 2 mm 容差。 | 空载行程与反馈。 |
| 平台停止 | 执行 `rex-da2dd191-5b3b-4bd8-a210-cc2cdb6b08ee` 中的轨迹由 `running` 变为 `cancelled`，Pilot 记录 `stopped`。实测停止位置约为 [−9, 0] mm，保持检查通过。 | 在途底盘指令取消、平台终态与仿真保持。 |
| Bridge 缺失 | 真实 Pilot 的只读探针已经启动 Worker，本地 Bridge 停止监听时，平台记录 `failed / WORKER_EXITED` 和连接拒绝。 | 平台端负向传播。 |
| 仿真传感器 | 宿主读取 JPEG、640×480 16 位深度 PNG 和接触 JSON，并核对基本格式、记录哈希。 | Linux 侧传感器接口，当前 StarryOS 运动依据场景状态反馈。 |

本次加载 WSL 上的 Semantic 完整发布包 `0.1.0-musl.3`，使用本机 R1 Pro 拆垛场景。正式 Skill 和停止测试的已核对串口日志、JSON 分别位于 `build/semantic-bridge-evidence/cached-pilot-motion*` 和 `build/semantic-bridge-evidence/cached-pilot-stop*`。这两次使用已验证的单核 feature-on 内核和临时 rootfs，原始内核 ELF SHA-256 为 `f1b256d08c572679a14aba57e920ce99168e00d2cfd9304225a7dfe46230e8d7`。两次均看到真实 guest 输出 `EDGE_AGENT_PASSED`。复现脚本及选项见仓库中的 [Bridge README](../tools/bridge/README.md)。

项目标准入口也独立复跑通过。最终 `cargo xtask starry test qemu --arch riscv64 -c embodied-bridge` 结果为 1/1 通过。该轮平台执行 ID 为 `rex-355ad9ba-c066-44ec-93ff-a371c1f2ab23`，记录 4 次 ABI/源码握手和 26 次有效响应，平台回执核对了 4 段底盘、6 段关节/夹爪动作，起点和回程终点均为 [-9, 0] mm。本轮使用上一轮关闭 LTO 构建的产物，按标准 C 测试流水线安装 Agent 进临时 rootfs，证据保存在 `build/semantic-bridge-evidence/xtask-pilot-motion/`。前一轮标准入口也验证了直接仿真接口和只读 Pilot 探针，两者独立通过。

本机首次失败发生在构建阶段。默认全量链接时，Linux OOM 记录确认终止了 `rustc`。本次功能验证采用较省内存的构建参数或复用已验证的内核。镜像索引请求连接重置时，使用本机保存的 v0.0.14 索引并核对 Alpine 和 BusyBox 压缩镜像 SHA-256。此处结果用于功能可行性，不用作调度性能对比。

## 验收范围和待完成项目

这次覆盖了当前仿真机器人调试接口声明的三类控制命令，即底盘轨迹、关节轨迹、夹爪行程，并真正在一次 Pilot 执行中走通了它们。每一类只测了明确的受控动作。完整的具身操作还包括以下独立验收项：

- **语义决策与工作流**。自然语言目标、模型规划、任务审批、自动选择 Skill 和持续反馈。当前直接调用设备调试 API，达到编排层以下的执行闭环。
- **感知和自主动作**。把图像、深度、接触送到 guest，执行识别、定位、动态障碍判断和重规划。当前传感器已在宿主能采到，guest 使用平台提供的状态和测试阻挡信号。
- **完整抓取搬运**。多关节轨迹、逆运动学、碰撞约束、抓稳检测、放置和失败恢复。单关节、空载夹爪的回传只覆盖这条路径的底层动作接口。
- **内核的三项创新与性能**。受管 CPU、受管共享缓冲和 AI 作业要分别完成 G1–G3、联动及 A/B/C 实验。需要进一步测量网络往返、guest 调度、仿真时间和执行反馈，单次模拟场景不能支持硬实时或真机结论。
- **部署与故障范围**。当前是本机单场景验证。多机器人、多任务、链路认证、跨进程重启去重以及真机适配需要单独验收。

## 名词

- **Host / guest** 是运行 Semantic、QEMU 的 Linux 宿主和 QEMU 里面的 StarryOS。
- **Pilot / Skill / Edge Agent** 分别是 Semantic 的执行管理进程、Python 技能程序和 StarryOS 上接收任务的用户态应用。
- **MuJoCo** 是提供机器人动力学、场景状态和传感器数据的物理仿真器。
- **ABI / ioctl / rootfs** 分别是二进制接口约定、设备控制系统调用、guest 的根文件系统。
- **TTL** 是请求有效时限。两端各用本地单调时钟计时。
- **mrad** 是毫弧度，1000 mrad 等于 1 rad。这里机械臂以 mrad 对照，底盘和夹爪以 mm 对照。
- **LTO** 是链接时优化。这里关闭它以降低验证构建的内存峰值。
