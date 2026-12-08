# EmbodiedOS 操作系统内核赛道完整实施方案

> 扩充修订版 · 2026-11-15（北京时间）；源码核对基准：2026-11-14 的固定提交  
> 项目边界：以内核创新为主，Semantic 为任务生成和验证场景；无开发板，以 QEMU 为开发基线。  
> 建议开发架构：RISC-V64；参赛架构及交付要求以拟参赛届次的正式规则为准。  
> 文档状态：可执行的实施计划，尚未实施的设计、示例和目标均不代表已有成果。

## 目录

- [1. 项目结论与交付边界](#1-项目结论与交付边界)
- [2. 核对范围与源码事实](#2-核对范围与源码事实)
- [3. 总体架构与数据流](#3-总体架构与数据流)
  - [3.3 Linux 主机任务清单](#33-linux-主机任务清单)
  - [3.4 EmbodiedOS 用户态任务清单](#34-embodiedos-用户态任务清单)
  - [3.5 EmbodiedOS 内核职责清单](#35-embodiedos-内核职责清单)
  - [3.6 具体案例：移动到红色箱子前并避障](#36-具体案例移动到红色箱子前并避障)
- [4. 开发环境与基线建立](#4-开发环境与基线建立)
- [5. 统一源码目录与变更清单](#5-统一源码目录与变更清单)
- [6. 创新一：混合关键性任务管理与调度](#6-创新一混合关键性任务管理与调度)
  - [6.1 动机、术语与任务参数](#61-动机术语与任务参数)
- [7. 创新二：共享内存与实时缓冲区](#7-创新二共享内存与实时缓冲区)
  - [7.6 三项机制联动与创新收益](#76-三项机制联动与创新收益)
- [8. 创新三：AI 推理与异构资源管理](#8-创新三ai-推理与异构资源管理)
  - [8.6 三个创新点的收益、代价与归因](#86-三个创新点的收益代价与归因)
- [9. 用户态接口与运行时](#9-用户态接口与运行时)
- [10. QEMU 测试工程与程序设计](#10-qemu-测试工程与程序设计)
- [11. Semantic 测试场景与接入](#11-semantic-测试场景与接入)
- [12. 16 周实施路线](#12-16-周实施路线)
- [13. 阶段验收与发布门槛](#13-阶段验收与发布门槛)
- [14. 性能实验与统计规范](#14-性能实验与统计规范)
- [15. 风险、降级路线与注意事项](#15-风险降级路线与注意事项)
- [16. 最终交付清单](#16-最终交付清单)
- [17. 专有名词、缩写与参数速查](#17-专有名词缩写与参数速查)
- [18. 参考源码与资料](#18-参考源码与资料)

## 1. 项目结论与交付边界

建议作品名称为：**EmbodiedOS：基于 StarryOS 的面向具身智能的混合关键性资源管理内核**。保留“实时异构计算操作系统”作为研究方向描述，但当前阶段的成果表述应限定为“QEMU 中的实时行为实验与异构资源管理机制验证”。

Semantic-Framework 是 Go/Eino 应用框架，提供任务理解、Agent 编排、Pilot 执行管理与外部仿真运行时对接，并不是有一个可被替换的自研内核的操作系统。项目应改造 TGOSKits 中的 StarryOS，再让 Semantic 场景通过新增的边缘代理使用该内核。[Semantic 项目说明][S01]、[依赖声明][S02]和 [Pilot Worker 启动实现][S03]支持这一分层判断。

选择 StarryOS 的原因是其已有 Linux 风格用户态、进程、系统调用和地址空间基础，可用静态 C/Rust 测试程序进行隔离和资源竞争实验。TGOSKits 是集成工作区，ArceOS 提供可复用运行与底层组件，AxVisor 是另一条虚拟化路线；本项目不同时改造三套系统。[TGOSKits 说明][T01]

### 1.1 三项研究贡献

| 优先级 | 创新主题 | 复用上游 | 本项目需要实现的增量 |
| --- | --- | --- | --- |
| P0 | 混合关键性任务管理与调度 | EDF、CBS、Deadline 准入、CPU 亲和性 | 任务画像、双预算语义、LO/HI 模式、降级与恢复、资源准入联动、可观测性 |
| P1 | 共享内存与实时缓冲区 | memfd、MAP_SHARED、锁页、页面预填充 | 关键性配额、预分配池、缓冲区所有权及在途引用、可审计丢帧策略、数据新鲜度控制 |
| P2 | AI 推理与异构资源管理 | 线程、定时器、等待机制；可选 KPU 接口 | 有界任务队列、关键性与截止时间仲裁、超时取消状态机、统一软件/设备后端 |

EDF 本身、普通共享内存本身、已有 KPU 驱动本身均不列为原创成果。三项增量最终围绕同一个问题组织：**在控制、感知和推理争用资源时，如何优先保护关键任务，同时控制数据陈旧、排队时间和资源占用。**

“创新点”在本文件中表示计划实现并通过实验验证的项目增量，不表示相关基础概念是研究界首次提出的。三个方向分别回答：**谁获得 CPU、数据如何保留与传递、计算请求如何排队和结束**。首次阅读可先看第 3 章任务分工与案例，再读第 6～8 章的设计解释；术语与变量集中见第 17 章。下文的数值例子用于说明机制，除非附有实验记录，均不属于实测性能。

### 1.2 必做、增强与不纳入主线的工作

| 范围 | 内容 |
| --- | --- |
| 必做 | StarryOS 启动与回归；三项管理机制；用户态负载；离线任务回放；A/B/C 对照与消融；16 周可复现交付 |
| 应完成的联调 | Linux 主机 Semantic/Pilot 适配器与 guest Edge Agent 的任务、反馈闭环 |
| 可选增强 | K230 专用 QEMU 模型的 ABI 联调；小型 CPU 推理；MuJoCo 场景；第二架构冒烟 |
| 暂不纳入 | 完整 Go/Python/MuJoCo 软件栈移植到 guest；大型 LLM 在 guest 内推理；从零开发 NPU；硬件急停认证；硬实时保证 |

前文提及的实时网络、看门狗与故障恢复收敛为配套能力：限流、心跳、超时、取消和安全保持请求。先完成三项内核主线，再评估独立的网络队列优化。

## 2. 核对范围与源码事实

### 2.1 版本、证据等级与核对限制

本次读取了所引用对话中前后两份回答。读取接口对每条长回答最多返回 20,000 字符，两份回答尾部均标记了截断；因此本文件是**基于可读取原文、当前源码核对及本次明确要求的整合修订**，截断部分所需的路线、验收和实验章节按统一技术设计补全，不声称逐字恢复全部原文。

本扩充版同时整合后续关于“Linux 与 guest 的任务分工、具体机器人案例”和“三项创新的动机、用途、术语与参数”的解释，将其放入架构及对应设计章节。案例按完整实现后的目标行为叙述，不能据此认定新增模块已经完成。

2026-11-14 通过 GitHub 文件接口并结合本地只读检出核对了下列版本；2026-11-15 的扩充修订补入任务分工与机制解释，未将源码事实基准更新为新的分支 HEAD：

| 仓库 | 核对分支 | 核对时分支 HEAD | 本文事实边界 |
| --- | --- | --- | --- |
| `rcore-os/tgoskits` | `dev` | `3686ff71f00072fdf13edc3785c06a790899d47b` | 列出的路径、接口定义、配置及实现分支 |
| `insightos-community/Semantic-Framework` | `main`，不是 dev | `6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7` | README、go.mod、Pilot 和仿真接口等指定文件 |

后文“当前 dev 分支事实”专指上表 TGOSKits 提交；分支会变化，复现实验应使用提交 SHA。参考链接优先固定到该提交。Semantic 的 `0.5.0-dev` 是 README 版本标记，不应误写为其已核对的 Git 分支名。

状态标记统一为：

- **[E] 已存在且已检查**：路径存在，已阅读相关定义或实现；不表示本次运行验证成功。
- **[M] 已有文件，计划修改**：修改尚未执行。
- **[N] 拟新增设计**：相对核对提交新增，名称、ABI 和逻辑均是建议方案。
- **[V] 待运行验证**：源码有实现或文档有说明，具体环境的构建、行为、性能还须实测。

**本次没有编译或运行 StarryOS、QEMU、Semantic，也没有生成性能数据。** 示例是实现依据，不是已合入补丁；时间预算、性能目标和验收指标均是拟定要求。

### 2.2 TGOSKits 已核对能力

下表路径均相对于 TGOSKits 根目录。

| [E] 路径 | 已检查到的事实 | 不能据此推断 |
| --- | --- | --- |
| `components/ax-task/src/sched/policy.rs` [源码][T02] | `DeadlinePolicy::new` 校验 `0 < C <= D <= T`；`SchedulePolicy::deadline` 等策略构造 | 已有具身任务关键性或 LO/HI 管理 |
| `components/ax-task/src/sched/policy/deadline.rs` [源码][T03] | CBS 预算账本、运行消耗、耗尽节流与补充逻辑 | 经过本项目验证的硬实时上界 |
| `components/ax-task/src/sched/algorithm/admission.rs` [源码][T04] | 根调度域在线 CPU 带宽计账，`C/T` 定点向上取整，受配置容量限制 | 总利用率检查足以证明任意约束截止时间任务可调度 |
| `components/ax-task/src/sched/algorithm/queue/deadline.rs` [源码][T05] | Deadline/EDF 队列实现 | EDF 是本项目新实现 |
| `components/ax-task/src/thread/handle/control.rs` [源码][T06] | `ThreadHandle::lookup`、`set_policy`、`runtime`、亲和性更新；策略更新拒绝硬 IRQ 上下文 | 可从任意锁/中断上下文直接改策略 |
| `os/StarryOS/kernel/src/task/scheduler_task.rs` [源码][T07] | `UserTaskRef`、带代际身份、策略读取、弱引用及调度器适配 | 已有 `set_embodied_policy` 方法 |
| `os/StarryOS/kernel/src/syscall/task/schedule.rs` [源码][T08] | Linux 风格调度系统调用、权限检查与底层策略提交 | 可以绕过权限直接调用底层完成资源提权 |
| `os/StarryOS/kernel/src/syscall/task/schedule_abi.rs` [源码][T09] | Linux 调度 ABI 解析、策略转换和权限相关逻辑 | 支持所有 Linux 调度扩展或与 Linux 全部行为相同 |
| `os/StarryOS/kernel/src/mm/aspace/backend/shared.rs` [源码][T10] | 共享内存对象和映射后端 | 共享对象天然是连续物理内存或可 DMA |
| `os/StarryOS/kernel/src/file/memfd.rs` [源码][T11] | memfd 文件对象及 seal 等实现 | memfd 会自动实施具身缓冲区配额 |
| `os/StarryOS/kernel/src/syscall/mm/mmap.rs` [源码][T12] | mmap 相关管理、`sys_mlock`/`mlock2`、`MADV_POPULATE_READ/WRITE` 分支 | mlock 等于 DMA pin，或无缺页即有确定时延 |
| `os/StarryOS/kernel/src/file/dmabuf.rs` [源码][T13] | DMA-BUF 文件与连续缓冲区相关实现 | 普通 virt 已连通摄像头到 NPU 的零拷贝链路 |
| `os/StarryOS/kernel/src/pseudofs/dev/dmaheap.rs` [源码][T14] | DMA Heap 设备实现 | 每个构建/平台都会出现 `/dev/dma_heap` |
| `drivers/npu/k230-kpu/src/lib.rs` [源码][T15] | KPU 寄存器、命令区间校验、ioctl 常量和等待逻辑 | 通用 RISC-V virt 机器具有 K230 KPU |
| `os/StarryOS/kernel/src/pseudofs/dev/kpu.rs` [源码][T16] | KPU 设备探测、ioctl/mmap、完成等待与 IRQ 路径 | 已测得真实 KPU 吞吐率、能耗或数值精度 |
| `os/StarryOS/kernel/src/pseudofs/dev/mod.rs` [源码][T17] | KPU 受 `k230-kpu` feature 和探测结果控制；DMA Heap 注册也有条件 | 源码存在等于节点必然存在 |
| `os/StarryOS/kernel/src/pseudofs/device.rs` [源码][T18] | `DeviceOps::ioctl(&self, current, cmd, arg)`，可参考现有用户指针访问方式 | 已有 `/dev/embodied` 或每次 open 独立会话状态 |
| `test-suit/starryos/qemu/system/CMakeLists.txt` [源码][T19] | 发现子目录中的 CMakeLists，支持选定分组子用例 | 新增空目录即可被正确运行并判定成功 |
| `scripts/axbuild/src/test/normal/starry/qemu_discovery.rs` [源码][T20] | 解析 `qemu/system/<subcase>` 到聚合测试；向上关联 build wrapper | 测试构建文件应放在每个子用例目录 |

特别修正：`os/StarryOS/vm/` 确实存在，但其 `src/lib.rs` 主要提供 `VmIo`、用户虚拟内存读写和指针工具；具体地址空间、共享页与锁页研究应先进入 `kernel/src/mm/aspace/`，不能将 `vm/` 简化为整个虚拟内存管理器。[源码][T21]

### 2.3 Semantic 已核对事实与接入边界

| [E] 路径/说明 | 已确认内容 | 本项目新增部分 |
| --- | --- | --- |
| `README.md`、`go.mod` [说明][S01] [依赖][S02] | Go 1.23.0 声明；Eino；Server/Pilot/CLI；Studio 和其他生态组件分仓维护 | 不修改内核来承载整个应用生态 |
| `internal/pilot/supervisor.go` [源码][S03] | 启动 `python -m semantic_robot_skill_sdk.worker --skill-dir ...` 子进程 | 在 host Worker/适配器侧转发动作到 guest |
| `internal/pilot/runtime.go` [源码][S04] | `SkillRuntime` 生命周期与执行管理 | 新增 EmbodiedOS Skill 或 bridge 适配，不假定现成支持 |
| `internal/simulation/client.go` [源码][S05] | 外部 Runtime 的 HTTP 客户端接口 | 必要时编写受限机器人动作/观测适配 |
| `configs/runtimes.d/native-mujoco.yaml` [源码][S06] | 声明 `cpu: x86_64` | MuJoCo 保留在 host Linux，guest 接收摘要或回放帧 |

“Semantic Edge Agent”“Embodied Runtime”和本文件中的任务消息都为 [N]，不是 Semantic 自带组件，也尚未证明与其完整 Pilot 协议兼容。完整移植的阻力包括 Go runtime 系统调用、Python 子进程/动态库、原生依赖与架构差异；因此不作为内核创新主线。

## 3. 总体架构与数据流

```text
Linux host（WSL2/Linux，建议容器固定依赖）
  Semantic Server / Leader / Workflow / Robot Agent / 外部 LLM
            |
  现有 Pilot + Python Skill Worker
            |
  [N] embodied-bridge：动作白名单、校验、记录/回放、协议转换
            | TCP；控制消息小包，批量数据另行限流
============|================================================
QEMU RISC-V64 virt guest
  [N] Edge Agent（用户态，只传目标和资源请求，不生成调度权力）
       |                  |                 |
  Sensor producer --> Perception --> Controller（周期控制）
       | 共享 ring        | 推理请求         | 心跳/完成
       +------------------+-----------------+
                          |
  StarryOS + [N] Embodied Manager（内核）
    画像/准入/LO-HI    缓冲区配额/生命期    AI job 仲裁/取消
             \             |              /
       已有 ax-task EDF/CBS、MM、VFS、网络、定时器、等待机制
                          |
       CPU / RAM / 虚拟中断时钟 / VirtIO 等虚拟设备
       AI 后端：软件 CPU worker 或定时完成模型
```

可选另建配置：**专用 QEMU K230 模型 + `/dev/kpu` + NNCase runtime**。它与普通 `virt` 的配置、设备树、QEMU 二进制及资产要求不同。

### 3.1 控制与数据职责

1. Semantic 输出“抓取目标 A、搬运到 B”等离散任务目标。LLM 不参与 100 Hz 控制环，不直接设内核关键性或任意运行代码。
2. host bridge 校验动作、记录 trace，并将规范化目标发给 guest。LLM、MuJoCo 和可选的重型全局分析继续运行在 host；用于证明内核创新的感知、局部计算和控制工作负载必须实际运行在 guest。
3. guest Sensor/Perception/Controller 在本地形成可重复的数据处理闭环；Controller 即使短时断网仍按本地策略运行或进入保持状态。
4. 内核根据管理员授予的任务类别、预算和配额实施准入与管理，导出统计。
5. guest 反馈执行结果、超时、丢帧和降级事件；host 可重新规划，但不可通过重试绕过内核配额。

### 3.2 一致的实验参数起点

| 角色 | 类别 | 周期 T / 截止 D | LO 预算 | HI/预留预算 | 实现方式 |
| --- | --- | --- | --- | --- | --- |
| Controller | HC 高关键控制 | 10 ms / 10 ms | 1 ms | 2 ms | Deadline；周期计算，无真实电机 |
| IMU 摘要处理 | SC 必要感知 | 10 ms / 10 ms | 0.5 ms | 1 ms | Deadline；保留必要功能 |
| Image Perception | AI 可降级推理 | 50 ms / 50 ms | 实测计算量 | 有界 CPU/job 配额 | Fair worker + AI 队列；可降至 100 ms |
| Planner/Logger | BE 后台 | 异步 | 不承诺周期预算 | 有界请求和内存 | Fair；制造背景负载 |

以上仅为校准初值。若 QEMU/宿主开销使 10 ms 不适于稳定实验，成比例放大 C、D、T 并记录变更，禁止只增加截止时间而不说明。第一版受管 CPU 上采用 `D=T`，避免将简单利用率校验误用为任意 `D<T` 的充分条件。

### 3.3 Linux 主机任务清单

Linux 承担任务指挥、虚拟物理环境、连接与展示。Studio 的前端运行在浏览器中，浏览器可以位于 Windows 或 Linux；后台服务与仿真环境按本方案部署在 Linux/WSL2。

| 任务或组件 | 具体职责 | 与 guest 的边界 |
| --- | --- | --- |
| Semantic Studio | 输入自然语言任务，查看计划、场景和执行结果 | 不直接控制内核，不代替 guest 计算控制输出 |
| Semantic Server、Agent、Workflow | 理解意图、拆解步骤、选择能力、必要时重新规划 | 下发离散任务目标，不参与每个控制周期 |
| 大模型服务 | 语言理解、全局规划、复杂语义分析 | 与 guest 周期控制解耦；固定 trace 用于性能对照 |
| Pilot、Skill、AbilityFramework | 技能生命周期、动作路由、反馈、停止与结果管理 | 新增 EmbodiedOS 执行适配器，把选定能力绑定到 guest |
| [N] Bridge | 目标、观测、控制输出和反馈的协议转换、限流、去重 | 校验和转发，不再同时运行同一执行器的另一套控制算法 |
| MuJoCo Runtime | 模拟受力、运动、碰撞、接触、相机及其他传感器 | 根据 guest 输出推进物理世界，产生新观测 |
| 场景显示与监控 | 展示机器人状态，绘制内核和数据流曲线 | 图表读取真实记录，不以动画结束代替执行完成 |
| 实验与分析工具 | 固定输入回放、故障注入、原始数据保存、统计和消融 | 内核计时以 guest 本地记录为准，全链路开销另计 |
| QEMU | 模拟目标 CPU、内存、虚拟网卡等并启动内核 | guest 中真正执行的是编译后的 EmbodiedOS |

MuJoCo 计算“施加控制后机器人如何运动”，guest 程序计算“根据目标和观测应该施加什么控制”。如果 host 已经完成全部感知和控制，guest 只转发消息，就不能用机器人动作证明内核承担了机器人端工作。

### 3.4 EmbodiedOS 用户态任务清单

运行在我们的操作系统上，不等于把算法放入内核。以下程序作为 guest 用户态应用，由内核隔离并管理资源；初版可合并部分程序，但应保留能形成资源竞争和跨进程数据流的独立任务。

| 程序 [N] | 输入 | 实际工作 | 输出 |
| --- | --- | --- | --- |
| Edge Agent | Bridge 下发的目标、取消和状态请求 | 校验、启动/协调执行任务，管理任务编号和反馈 | 接收/执行/完成/失败状态 |
| Sensor | MuJoCo 观测或本地回放数据 | 收包、编号、标注 guest 接收时间、写入共享槽 | 共享数据及描述符 |
| Perception | 图像、深度或距离观测 | 图像处理、目标识别、障碍判断或已适配的小模型 | 目标相对位置、障碍信息 |
| 状态估计 | 轮速、IMU 等观测 | 估计位置、速度和朝向；简单版本可用明确标记的仿真真值 | 状态摘要 |
| 局部规划 | 目标、感知和状态摘要 | 计算短期路径、速度目标或轨迹片段 | 下一段运动目标 |
| Controller | 运动目标和最新状态 | 固定周期计算控制输出，检查观测新鲜度 | 对应仿真执行器的输入 |
| Inference Worker | 已准入 job 及输入对象 | 执行白名单数值计算或已适配的模型运行时 | 计算结果和完成事件 |
| Planner/Logger 等背景负载 | 实验参数、日志和后台请求 | 制造可调 CPU/内存竞争，统计后台服务 | 吞吐、日志和压力指标 |
| telemetry-agent | 内核统计和有限事件缓冲 | 批量读取并发送 host，避免热路径串口打印 | 关联任务编号的原始数据 |

guest 中的 Planner 指局部规划或可重复的规划负载，不是将 host LLM 无条件搬入 guest。普通图像算法、小型真实模型、固定计算负载和定时模拟器应分别标识，不能把其中一种结果写成另一种能力。

### 3.5 EmbodiedOS 内核职责清单

| 内核模块 | 管理对象 | 新增逻辑 | 不放入此模块的工作 |
| --- | --- | --- | --- |
| 关键性任务管理 | 线程画像与 CPU 预约 | 授权、准入、执行量计账、LO/HI 和恢复 | 自然语言理解、图像识别算法 |
| 共享缓冲管理 | backing 对象、VMA、配额、在途引用 | 分类额度、预分配、驻留、注销和最终释放 | 任意图像格式转换、业务缓存猜测 |
| AI job 管理 | 请求、队列、后端 token、完成事件 | 仲裁、有界准入、超时、取消、终态及引用回收 | 任意模型解析、用户提供代码执行 |
| 统计接口 | 计数器与有界 trace | 记录违约、拒绝、切换、丢失和生命周期 | 三维渲染、在线大规模分析 |

已有调度器、页表、系统调用、网络和设备基础继续复用。内核看到的是身份、预算、对象和请求，不需要理解“红色箱子”的语义。

### 3.6 具体案例：移动到红色箱子前并避障

**场景与目标。** MuJoCo 中放置差速移动机器人、红色箱子和可移动障碍物。用户在 Studio 输入：“移动到红色箱子前，遇到障碍停止。”停止距离和障碍阈值由场景配置给出，不让 LLM 每个周期临时决定。采用明确的执行器模型，规定控制量单位、限幅和超时处理。

```text
Studio 输入任务
  → Semantic Server / Agent 形成受限目标
  → Pilot / Skill / AbilityFramework
  → [N] EmbodiedOS 执行适配器与 Bridge
  → guest Edge Agent 接收目标

Linux MuJoCo 产生图像、距离和轮速等观测
  → Bridge → guest Sensor → 共享 Ring
  → Perception：识别红色目标和障碍
  → 状态估计 / 局部规划：生成下一段运动目标
  → Controller：周期计算左右轮控制输出
  → Bridge → MuJoCo 执行器 → 物理状态变化
  → 新观测返回 guest，形成闭环

guest 执行进度 / 结果 → Bridge → Semantic → Studio
guest 内核统计 → host collector → 监控面板 / 原始数据
```

| 步骤 | 运行位置 | 具体计算与证据 |
| --- | --- | --- |
| 1. 理解任务 | Linux | 形成目标标识、允许动作、完成/异常条件，并记录 task_id |
| 2. 产生观测 | Linux MuJoCo | 由物理状态生成传感器数据；若使用位置真值须注明，不能冒充定位算法 |
| 3. 接收与共享 | guest 用户态 + 内核 | Sensor 将 payload 写入受管槽，记录 sequence；manager 计账和保留 backing |
| 4. 感知计算 | guest 用户态 | 使用红色分割/深度估距等可复现算法，或已适配的小型模型；保留实际计算记录 |
| 5. 生成目标与控制 | guest 用户态 | 局部规划根据相对目标和障碍生成运动目标；Controller 按本地周期计算执行器输入 |
| 6. 执行物理变化 | Linux MuJoCo | 应用 guest 输入并推进仿真，不并行启用 host 原有导航程序控制同一执行器 |
| 7. 完成与停止 | guest、Linux 配合 | guest 根据观测与配置判定完成/停止，返回结果；Runtime 处理约定的失联回退并记录 |

高频观测和控制在 Bridge 与 guest 间直接传输，不逐帧经过 Agent/LLM。观测太旧、取消或连接断开时，guest 执行明确的保持/停止策略；host 的回退只是失联处理，不能悄悄补算正常控制并掩盖 guest 迟到。

### 3.7 在案例中识别内核贡献

先固定同一场景、输入、控制算法和资源总量，再向 guest 注入压力：

| 扰动 | 内核机制应产生的可检查行为 | 对照与代价 |
| --- | --- | --- |
| 背景计算和关键 job 消耗增加 | 记录执行量，超过 LO 画像后切换 HI，降低非关键受管请求释放率 | 与同 HI 预算的原生 Deadline 比较，披露感知/后台服务下降 |
| 图像消费者变慢或内存压力增加 | 有界槽位、满队列策略、关键配额保留、在读槽不覆盖 | 与普通共享 Ring 比较，记录 AoI、丢帧、申请拒绝和资源占用 |
| 多个计算请求并发、取消或超时 | 排队仲裁、唯一终态、迟到完成去重，在途输入不提前释放 | 与同容量 FIFO 比较，报告高关键等待和低关键损失 |

至少做一次暂停 guest 执行程序的演示，确认机器人停止收到新输出并进入约定回退；用 task_id、job_id、sequence 将 Studio、guest 和 Runtime 的记录关联。若机器人仍由另一套 host 控制程序正常完成任务，应先修正执行链。

场景动画用于解释应用效果，强基线与消融用于证明内核贡献。两个版本都能完成任务时，仍应比较响应分布、数据年龄、轨迹误差、资源回收和恢复时间；不能只以“机器人动了”作为验收。

## 4. 开发环境与基线建立

本节命令供后续开发者在 Linux/WSL2 中执行，本次未实际执行构建。Windows 原生 shell 不能直接复制 Bash 变量和续行写法。

### 4.1 固定源码和工具链

```bash
git clone --branch dev https://github.com/rcore-os/tgoskits.git
cd tgoskits
git checkout 3686ff71f00072fdf13edc3785c06a790899d47b
git switch -c embodiedos-dev
git tag embodiedos-base
git remote rename origin upstream

mkdir -p artifacts/baseline
git rev-parse HEAD > artifacts/baseline/base-commit.txt
git status --short > artifacts/baseline/worktree.txt
git remote -v > artifacts/baseline/remotes.txt
cat rust-toolchain.toml
```

核对提交的工具链文件指定 `nightly-2026-09-04`；让 rustup 按仓库配置选择工具链，不套用 rCore 课程工程的旧 nightly。[工具链][T22]

优先使用官方开发容器；首次拉取后记录镜像 digest，正式实验改用固定 digest，避免 `latest` 漂移。[环境说明][T01]

```bash
docker pull ghcr.io/rcore-os/tgoskits-container:latest
docker image inspect ghcr.io/rcore-os/tgoskits-container:latest \
  --format '{{json .RepoDigests}}'
docker run -it --rm -v "$PWD":/workspace -w /workspace \
  ghcr.io/rcore-os/tgoskits-container:latest
```

进入环境后保存：

```bash
rustc -Vv > artifacts/baseline/rustc.txt
cargo -V > artifacts/baseline/cargo.txt
qemu-system-riscv64 --version > artifacts/baseline/qemu.txt
uname -a > artifacts/baseline/host.txt
cargo xtask starry --help
cargo xtask starry test qemu --help
```

上游 README 推荐与其容器/CI 对齐的 QEMU 11.1.1；实际使用版本以保存的输出为准。不要混用普通上游 QEMU 与 K230 专用模型来比较速度。

### 4.2 启动与原有测试

```bash
cargo xtask starry config ls
cargo xtask starry defconfig qemu-riscv64
cargo xtask starry rootfs --arch riscv64
cargo xtask starry build
cargo xtask starry qemu
```

退出交互运行后，用独立测试运行器记录返回状态；Bash 中启用 `pipefail` 防止 `tee` 掩盖失败：

```bash
set -o pipefail
cargo xtask starry test qemu --arch riscv64 --list \
  | tee artifacts/baseline/test-list.log
cargo xtask starry test qemu --arch riscv64 -c qemu/system \
  2>&1 | tee artifacts/baseline/system.log
```

这些入口已与[快速开始][T23]、[参数定义][T24]和[用例发现][T20]对照。rootfs、外部包下载及工具可用性仍属 [V]。保留真实失败、跳过和依赖缺失；不能把未运行或超时当作通过。系统测试遇到失败可能提前中止，需要查清实际执行了哪些用例。

### 4.3 基线成果

- 保存未修改内核的 ELF、构建配置、rootfs 校验值、工具版本和完整串口日志。
- 固定 host CPU/内存、QEMU vCPU/内存、TCG 配置、日志级别、背景进程条件。
- 先复现原有调度/共享内存相关测试，再建立工作负载基线。
- 如果底座本身有失败，建立“上游已有失败”清单，与新增回归区分，先修复阻碍本项目的失败。

## 5. 统一源码目录与变更清单

### 5.1 已有目录树

下面只列研究相关路径，省略号不代表完整目录清单。所有列出的具体已有文件均可在核对提交中找到。

```text
tgoskits/
├── components/ax-task/src/
│   ├── sched/
│   │   ├── policy.rs                          [E]
│   │   ├── policy/deadline.rs                 [E]
│   │   └── algorithm/
│   │       ├── admission.rs                  [E]
│   │       └── queue/deadline.rs              [E]
│   └── thread/handle/
│       ├── control.rs                        [E]
│       └── runtime_accounting.rs             [E]
├── os/
│   ├── arceos/modules/                       [E] 基础运行模块
│   └── StarryOS/
│       ├── kernel/src/
│       │   ├── root.rs                       [E]
│       │   ├── task/{mod.rs,thread.rs,scheduler_task.rs,ops.rs} [E]
│       │   ├── mm/aspace/backend/shared.rs   [E]
│       │   ├── file/{memfd.rs,dmabuf.rs}      [E]
│       │   ├── syscall/task/{schedule.rs,schedule_abi.rs} [E]
│       │   ├── syscall/mm/mmap.rs            [E]
│       │   └── pseudofs/
│       │       ├── device.rs                 [E]
│       │       └── dev/{mod.rs,kpu.rs,dmaheap.rs} [E]
│       ├── vm/src/lib.rs                     [E] 虚拟内存访问工具
│       ├── signal/                           [E]
│       └── starryos/src/main.rs              [E] 内核入口工程
├── drivers/npu/k230-kpu/src/lib.rs            [E]
├── apps/starry/
│   ├── k230-kpu-nncase/                      [E]
│   └── k230-qemu/qemu-k230/                  [E]
├── test-suit/starryos/qemu/
│   ├── build-riscv64gc-unknown-none-elf.toml  [E] build wrapper
│   └── system/
│       ├── CMakeLists.txt                    [E]
│       ├── qemu-riscv64.toml                 [E]
│       ├── common/                           [E] C 测试 runner
│       ├── test-concurrent-mmap/             [E]
│       ├── test-futex-race/                  [E]
│       └── syscall-test-sched-priority-range/ [E]
├── scripts/axbuild/src/test/normal/starry/   [E] 实际测试编排
└── xtask/src/main.rs                         [E] 转发 axbuild::run
```

### 5.2 拟新增模块树

为消除前文 `task/embodied/` 与 `kernel/src/embodied/` 两套布局，统一使用后者；task 只保存必要关联与生命周期钩子。

```text
os/StarryOS/kernel/src/embodied/              [N] 全目录新增
├── mod.rs                                   初始化、统一入口
├── abi.rs                                   固定宽度 UAPI、版本与命令校验
├── manager.rs                               注册表、所有权、配额、事件串行化
├── stats.rs                                 快照、计数、有限 trace
├── sched/
│   ├── mod.rs
│   ├── profile.rs                           HC/SC/AI/BE、预算与绑定
│   ├── admission.rs                         受管 CPU、HI 预留校验
│   ├── mode.rs                              LO/HI 与恢复状态机
│   └── accounting.rs                        周期、执行量、违约事件
├── buffer/
│   ├── mod.rs
│   ├── object.rs                            文件/映射/在途引用生命周期
│   ├── pool.rs                              预分配池
│   ├── policy.rs                            分类、配额与释放规则
│   └── stats.rs
└── accel/
    ├── mod.rs
    ├── job.rs                               状态机、句柄、依赖
    ├── queue.rs                             关键性、deadline、稳定排序
    ├── backend.rs                           软件与设备后端契约
    ├── software.rs                          定时模型/CPU 模式
    └── kpu.rs                               可选，专用模型适配

os/StarryOS/kernel/src/pseudofs/dev/embodied.rs [N] /dev/embodied
apps/starry/embodied-runtime/                  [N] Edge Agent、样例与启动配置
tools/embodied/                               [N] host bridge、回放、分析
docs/embodied/                                [N] ABI、实验、贡献边界说明
test-suit/starryos/qemu/system/
├── embodied-sched/{CMakeLists.txt,src/...}    [N]
├── embodied-buffer/{CMakeLists.txt,src/...}   [N]
├── embodied-accel/{CMakeLists.txt,src/...}    [N]
└── embodied-e2e/{CMakeLists.txt,src/...}      [N]
```

### 5.3 修改文件与实施约束

| 状态 | 文件 | 修改内容 |
| --- | --- | --- |
| [M] | `os/StarryOS/kernel/src/root.rs` | `mod embodied`，受 feature 控制，关闭时保留基线行为 |
| [M] | `os/StarryOS/kernel/Cargo.toml` | 定义 `embodied` feature、可选依赖；更新需要启用该 feature 的测试配置 |
| [M] | `.../task/thread.rs` | 关联注册句柄或使用受管注册表；避免将大对象塞进线程热路径 |
| [M] | `.../task/scheduler_task.rs` | 必要的受控调度适配；复用代际身份及底层 handle |
| [M] | `.../task/ops.rs` | 在 `do_exit` 等实际退出路径解除注册、撤销排队任务；线程退出与地址空间销毁分别处理 |
| [M] | `.../pseudofs/dev/mod.rs` | 注册新设备节点；遵循权限/feature 控制 |
| [M] | `.../syscall/task/schedule.rs` | 共用权限/提交助手，受管线程直接改策略时拒绝或重走准入；不改变 Linux ABI 编号 |
| [M] | `test-suit/starryos/qemu/build-riscv64gc-unknown-none-elf.toml` | 开发测试启用新 feature；性能实验应另存基线与候选配置，不能覆盖原始证据 |
| 条件修改 | `.../mm/aspace/backend/shared.rs`、`.../syscall/mm/mmap.rs` | 只有现有机制无法安全提供注册/驻留引用时才加窄接口，先写所有权不变量 |
| 条件修改 | `components/ax-task/src/thread/handle/control.rs`、`runtime_accounting.rs` | 仅在需精确预算阈值事件时扩展通用机制，不在共享组件中硬编码机器人类别 |

`.../` 在本表表示 `os/StarryOS/kernel/src/`。第一版不重写 EDF 队列、memfd 或 KPU 寄存器驱动。修改共享 `ax-task` 时须追加受影响 ArceOS 路径的回归，并评估 AxVisor 依赖。

## 6. 创新一：混合关键性任务管理与调度

### 6.1 动机、术语与任务参数

**为什么做。** 控制、必要感知、普通推理和日志的延迟后果不同。通用调度器可以处理优先级或截止时间，但不会自动知道哪些业务可以降频、哪些资源应保留。混合关键性管理为这些取舍提供经过授权的任务画像、准入、监测和模式规则。

**关键性与优先级的区别。** 优先级主要决定“现在谁先执行”；关键性主要决定“资源不足时哪些服务可以降级”。低关键任务在 LO 下也可获得良好服务，高关键任务无工作时也不应凭标签空占 CPU。类别需要权限控制，不能由应用任意自称。

| 基础机制 | 全称或含义 | 已有作用 | 本项目增量 |
| --- | --- | --- | --- |
| EDF | Earliest Deadline First，最早截止时间优先 | 按调度截止时间选择执行次序 | 增加关键性画像和过载服务取舍，不重写为原创 EDF |
| CBS | Constant Bandwidth Server，恒定带宽服务器机制 | 维护剩余执行预算、节流和补充规则 | 在既有预算约束上监测 LO 画像，管理降级/恢复 |
| `SCHED_DEADLINE` | Deadline 调度策略接口 | 使用 runtime、deadline、period 表达预约 | 结合授权、受管 CPU 和项目资源准入 |
| Fair | 公平调度类 | 按权重等规则分享 CPU | 管理受控 AI/BE 请求释放，不声称修改 nice 即可暂停普通进程 |
| Admission Control | 准入控制 | 接受预约前检查资源 | 项目层按关键性及受管 CPU 校验，再走底层准入 |

EDF 可理解为服务顺序，CBS 可理解为额度账本，但实际行为还包括其唤醒和补充规则。通用概念见 [Deadline 机制说明][G01]；本文上游能力事实仍以第 2 章的固定源码为准，不推定与 Linux 全部行为相同。

任务画像采用 `τ=(class, C_LO, C_HI, D, T, cpu)`，关键性是资源降级时的保留顺序，不是任意优先级提权通行证。

| 符号或字段 | 含义 | Controller 解释示例 |
| --- | --- | --- |
| `τ_i` | 第 i 个任务画像 | 一个周期控制线程的描述 |
| `class` | 经授权的任务类别 | HC |
| `C_LO` / `runtime_lo_ns` | 正常画像中的 CPU 消耗阈值 | 1 ms；首版用于过载检测 |
| `C_HI` / `runtime_hi_ns` | 为关键任务预留的较大执行预算 | 2 ms；两种模式的底层 runtime 都使用它 |
| `D` / `deadline_ns` | 从计划释放算起的相对截止时间 | 10 ms 内需要完成本次结果 |
| `T` / `period_ns` | 相邻计划释放点的间隔 | 每 10 ms 释放一次 |
| `cpu` | 受管 CPU 编号 | CPU 0；改变 affinity 必须重新校验 |

`_ns` 表示纳秒；`1 ms = 1,000,000 ns`，所以 2 ms 在代码中为 `2_000_000`。预算 C 是实际 CPU 执行消耗，截止时间 D 是完成期限，周期 T 是释放间隔，三者不能混用。HC 是本项目的高关键控制标签，SC 是必要/实时感知标签，不是统一行业类别；AI 为 Artificial Intelligence，BE 为 Best Effort（尽力服务）。

| 类别 | LO 模式 | HI 模式 | 关键约束 |
| --- | --- | --- | --- |
| HC | 控制计算，常见消耗不超过 C_LO | 允许使用预留的 C_HI；目标不降频 | 命名为高关键控制，不据 QEMU 宣称硬实时 |
| SC | 必要感知处理 | 保留最小必要功能与事先预留预算 | 可选图像增强拆为 AI job，不能动态占用控制预算 |
| AI | 有界队列内按期推理 | 减小输入、降低释放频率或拒绝新低关键请求 | 模型语义降级在用户态实现；内核负责准入/限流 |
| BE | 日志、背景计算 | 延后受管请求，降低服务配额 | 普通 Fair 线程不会因改名自动暂停 |

### 6.2 第一版采用保守的 HI 预算预留

为避免模式切换时多个 `set_policy()` 半成功，第一版使用以下明确实现：

1. 固定一个受管 CPU，所有受管 Deadline 线程绑定此 CPU，`D=T`。
2. HC/必要 SC 在 LO、HI 两种模式下都使用 **C_HI 作为底层 CBS 的 runtime**。`C_LO` 是画像中的过载触发阈值，不是底层会立即节流的预算。
3. 从一开始按 `Σ(C_HI/T) <= U_cap` 预留高关键容量，`U_cap` 为扣除内核和管理开销后的可配置项目上限，例如先试 0.60，再依据基线冻结。项目准入之后仍须通过上游实际准入；不能假设上游固定为某个百分比。
4. AI/BE 的受管工作以可调释放率的队列/worker 进入系统；HI 模式减少或停止新低关键 job 的释放，不声称能暂停所有任意 Fair 进程。
5. 管理线程和 IRQ 等开销必须记录，线程亲和性不等于 IRQ/内存带宽硬隔离。

这是一种**关键性感知、保守预留、过载降级**方案，不等同于完整 EDF-VD/AMC 理论算法。其优点是第一版不在切换时扩大 CPU 预约，便于做正确的所有权和回滚；代价是 LO 模式下不动态超售高关键预留。

**用同一组参数理解阈值与预算。** 当 `C_LO=1 ms、C_HI=2 ms、D=T=10 ms` 时：消耗 0.8 ms 属于正常画像；消耗 1.5 ms 可以触发 HI，但尚未超过已预约的 2 ms；消耗超过 2 ms 则由底层 CBS 按其规则处理，并记录预算异常。超过 LO 阈值不等于已经错过 10 ms 截止时间。

**准入计算例子。** Controller 预约 `2/10=20%`，必要感知预约 `1/10=10%`，合计 30%。假设项目 `U_cap=60%`，新增 35% 预约会使总量达到 65%，项目层应拒绝。`Σ` 表示对受管任务求和，`U_cap` 是可配置容量上限；它不是 CPU 实测利用率，也不代表上游默认值。

该策略使关键预约提前可知，减少过载时临时申请失败和部分更新的问题。未用预约不必然让 CPU 空转，但能否复用、如何回收和是否允许新的承诺取决于实际调度机制，不能重复承诺同一额度。`Σ(C_HI/T) <= U_cap` 是本方案受限模型下的一道资源检查，不是包含中断、共享锁和设备阻塞的完整硬实时证明。

如果后期要让底层 CBS 真正从 `C_LO` 切换至 `C_HI`，必须新增模式域级的预留/批量提交协议、迁移约束和执行预算继承规则，并单独论证。不得通过重复 `set_policy` 重置 CBS 账本来绕过预算，也不能称为现有能力。

### 6.3 准入、状态转换与恢复

准入顺序：用户结构体校验 → 当前线程身份/权限 → CPU 和类别白名单 → 项目 HI 带宽/缓冲/队列额度 → 底层 Deadline 准入 → 注册提交。失败释放本次预占额度，恢复已修改状态；并发注册/退出用代际句柄防止 TID 重用误关联。

```text
LO -- HC 执行量超过 C_LO / 受信过载事件 --> HI
HI -- 连续 K 个窗口负载恢复且无新增关键违约 --> RECOVERING
RECOVERING -- 分级恢复 AI 释放率成功 --> LO
RECOVERING -- 再次过载 --> HI
```

建议初始 `K=100` 个控制周期，恢复每次只提高一个档位。数值属于待校准策略。只有授权管理者可主动请求模式切换；普通线程不能伪造 HC 或任意触发恢复。

LO 表示正常模式，HI 表示优先保留关键服务的模式，RECOVERING 表示分级恢复过程。若控制周期名义为 10 ms，`K=100` 对应 1 秒的连续健康窗口；实际检测和执行仍有时延。引入 K 和恢复档位，是为了避免负载稍变就频繁来回切换。内核负责准入、额度和释放约束；换小模型、降低输入分辨率等语义降级由用户态按协议实施。

执行量来自 `ThreadHandle::runtime()` 的累计 CPU 计账差值，并结合任务开始/完成事件界定 job；墙钟等待时间不算执行量。管理者周期采样会有检测延迟，需记录“阈值到检测”“检测到降级”两个时延。第一版不声称精确在 C_LO 边界触发；需要更细事件时再扩展调度计账阈值通知，IRQ 只写有界事件，线程上下文完成策略操作。

### 6.4 Rust 画像与已有接口示例

以下画像结构为 [N]，仅在内核内部使用；不可将 Rust enum 直接作为未校验用户 ABI。

```rust
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TaskClass { HighControl, EssentialSense, Ai, BestEffort }

pub struct TaskProfile {
    pub class: TaskClass,
    pub runtime_lo_ns: u64,
    pub runtime_hi_ns: u64,
    pub deadline_ns: u64,
    pub period_ns: u64,
    pub cpu: u32,
}

impl TaskProfile {
    pub fn valid_periodic(&self) -> bool {
        0 < self.runtime_lo_ns
            && self.runtime_lo_ns <= self.runtime_hi_ns
            && self.runtime_hi_ns <= self.deadline_ns
            && self.deadline_ns == self.period_ns // 第一版限制
    }
}
```

以下使用的是已核对的上游构造和 handle 方法，**外层授权、准入及注册事务仍需新增**：

```rust
use ax_std::os::arceos::task as scheduler;
use scheduler::sched::{DeadlineFlags, DeadlinePolicy, SchedulePolicy};

fn apply_reserved_deadline(
    task: &crate::task::UserTaskRef,
    c_hi: u64, d: u64, t: u64,
) -> Result<(), scheduler::thread::TaskError> {
    let dl = DeadlinePolicy::new(c_hi, d, t, DeadlineFlags::NONE)?;
    scheduler::thread::ThreadHandle::lookup(task.id())?
        .set_policy(SchedulePolicy::deadline(dl))
}
```

这个助手只能在受控管理路径、可用线程上下文中调用，不能从 ioctl 解析后无条件执行。Linux `sched_setattr` 与 Embodied 注册必须共用权限约束。受管任务在注销前不能绕开 manager 修改亲和性、预算或重置策略；fork/exec 默认不自动继承 Embodied 授权，明确注销或重新准入。

### 6.5 需要记录的调度指标

每个 job 记录计划释放 `r_k`、实际开始 `s_k`、完成 `f_k`、CPU 执行量、模式和降级档位。定义响应时间 `R=f-r`、启动抖动 `J=s-r`、违约 `f>r+D`；即使醒晚了也不能把 `r` 改成实际开始。内核采用固定大小事件缓冲，热路径不逐 job 打印串口，不持管理锁等待调度器。

例：计划在 100 ms 释放，实际 102 ms 开始，使用 1.5 ms CPU，中间被抢占 0.5 ms，104 ms 完成。那么 `J=2 ms、R=4 ms`，实际 CPU 消耗仍是 1.5 ms。如果相对截止时间为 10 ms，本次没有违约；若 LO 阈值为 1 ms，则超过正常消耗画像。等待和被抢占的时间不能计为该线程的 CPU 执行量。

一次周期执行称为一个 job；周期性任务是不断产生 job 的线程或程序。首版通过开始/完成事件关联 job，以可信 CPU 计账差值度量执行量，不能仅凭应用自报“做完了”就认定资源规则已经生效。

最重要的对照是“原生 Deadline + 相同 HI 预留”与“Embodied 关键性管理”的区别。只有超过这个强基线的额外收益，才能归因于本项目。

## 7. 创新二：共享内存与实时缓冲区

### 7.1 数据规模与优化边界

**为什么做。** 图像、深度、点云和状态数据会持续流经多个进程。重复复制消耗 CPU 和内存带宽；临时分配、首次触页、慢消费者和进程退出又可能造成时延波动或生命周期错误。本创新同时解决“怎样少复制”“关键数据占用多少”“何时允许覆盖/释放”，不只追求一次传输更快。

一帧 `640×480×3` RGB 数据为 921,600 B，约 0.879 MiB；30 FPS 为 27.648 MB/s，约 26.37 MiB/s，尚不含元数据和协议开销。重复复制会消耗 CPU 和内存带宽。

本项目第一版的“零拷贝”限定为：**guest 内生产者直接写共享 payload，消费者原地读取，同一帧在这些用户态进程之间不再复制 payload**。它不包括 host 到 guest 的 TCP 传输，不包括尚未实现的摄像头 DMA，不包括模型格式转换，也不表示没有任何内存访问。

payload 是像素等有效载荷，metadata 是长度、序号、时间戳等描述信息。共享内存表示不同进程的虚拟地址映射到同一 backing 数据；它们的虚拟地址不必相同。可以复制小型描述符来传递所有权信息，同时不复制大的 payload。

### 7.2 Buffer Manager 的职责

| 类别 | 分配与驻留策略 | 满载/资源压力行为 |
| --- | --- | --- |
| CriticalControl | 小型固定池、预填充、受限锁页、独立额度 | 拒绝超额；不得静默丢控制命令；进入明确失败/保持流程 |
| SensorStream | 固定数量槽位，环形复用 | v1 满时丢弃新帧并计数；不覆盖仍被读取的槽 |
| InferenceInput | 有界池，job 持有引用 | 未提交/未在途对象可释放；在途对象不能回收 |
| Background | 较小非预留额度 | 拒绝新分配，回收未使用缓存；不强行释放仍有映射的页 |

内核增量不是重新实现 memfd，而是**按任务类别实施配额、受控预分配、注册对象生命期和在途引用管理**。仅在用户态写一个 ring 不能单独算作内核创新。

第一版使用 `memfd_create`、`ftruncate`、`mmap(MAP_SHARED)` 和现有锁页/预填充分支；导入 manager 前检查文件来源、长度、访问权限和 seal，阻止注册后缩短文件导致失效。可先限制为 manager 创建或明确认可的 memfd，禁止任意设备内存被当作普通共享 RAM。

| 接口或术语 | 通俗含义 | 具体用途和限制 |
| --- | --- | --- |
| `memfd_create` | 创建内存支持的匿名文件，返回 fd | 作为共享对象，不要求先写入磁盘 |
| `fd` | File Descriptor，文件描述符 | 进程引用文件/设备的编号，不是物理地址 |
| `ftruncate` | 设置文件长度，可扩大也可缩小 | 分配前确定大小；注册后禁止不受控缩小 |
| `mmap` / `MAP_SHARED` | 把对象映射进地址空间，并指定共享语义 | 参与者访问同一 backing；还需同步协议 |
| seal | 对文件施加约束 | `F_SEAL_SHRINK/GROW` 固定长度，不等于禁止修改 payload |
| pool | 预先组织的一组可复用对象/槽 | 限制数量并减少临时申请，仍会占用内存 |

匿名内存文件的通用语义见 [memfd 手册][G03]。内核新增价值在于配额、授权、驻留和生命周期；应用自己写一个共享 Ring 并不能单独证明内核创新。

### 7.3 生命周期与内存配额不变量

1. 句柄标识的是内核对象，不是裸用户地址；一个进程内的虚拟地址不能直接交给另一个进程或设备。
2. 为对象分配唯一 `id+generation`，保留 backing 文件/页的强引用。元数据包括 owner、类别、长度、映射引用、job 在途引用、关闭状态和驻留状态。
3. 全局和 owner 配额均检查 `checked_add`，按实际分配字节和页面对齐量计账。同一共享对象全局仅计一次，各 owner 的授权额度单独记录。
4. `REGISTER/ALLOC` 先预占额度；页面分配、预填充或锁页失败必须回滚或清楚报告部分效果，并执行清理。
5. 不能因关闭控制 fd 或 owner 线程退出就立即释放仍被 VMA/设备使用的页。注销首先禁止新引用，最后一个映射和在途引用释放后才真正销毁，并退还配额。
6. 任务退出撤销其请求权和排队任务；运行中 job 按后端取消能力等待完成，再释放缓冲区。
7. 锁页状态与具体映射、地址空间、`RLIMIT_MEMLOCK` 和权限关联。一个进程成功 `mlock` 不等于每个消费者的页表已预填充；每个参与进程都应预触碰其热映射。
8. v1 不承诺任意映射的异步撤销。长久映射必须继续计账；需要可撤销缓存时另设计受控对象，不将 `munmap` 可达性假定为已具备。

若要在现有 memfd 外包一层可映射 buffer 文件，须新增 VFS 对象和 mapping retainer；这是 [N]。已有 `DeviceMmap` 的 backing retainer 可以作为研究参考，但不意味着普通 memfd 导入自动拥有全部上述语义。[设备映射接口][T18]

**生命周期例子。** 进程提交推理后退出，但后端仍在读输入。此时关闭 fd 只能撤销相应引用，不能直接销毁 backing。manager 先禁止新引用，等 VMA 和在途 job 都不再使用后才释放并退还配额；否则会形成 UAF（Use After Free，释放后使用）。owner 是授权拥有者，handle 是对象句柄，`id+generation` 用于区分编号重用前后的不同对象。

### 7.4 环形队列：先做单生产者单消费者

第一版限定 SPSC。一条 Sensor→Perception ring 与一条 Perception→Controller 摘要 ring 独立；需要额外日志消费者时复制小型描述符，或单独建立 ring。若要多个消费者共享大帧，则必须新增每个消费者的游标/租约引用，生产者以最慢活跃消费者作为可复用边界。

Ring Buffer 是固定容量、循环复用的队列。SPSC 是 Single Producer Single Consumer，单生产者单消费者；producer 写入/发布，consumer 读取并最终释放。该并发前提应写入接口契约，不能直接套用于多消费者。[环形缓冲区说明][G02]

```text
header page：版本、槽数 N、payload 上限、关闭状态、prod、cons
slot[0..N-1]：FrameMeta + 定长 payload（按约定对齐）

EMPTY -> WRITING -> READY -> READING -> EMPTY
```

首版明确要求 N 为 2 的幂，建议 `N=4/8/16` 扫描实验，以使槽位取模与 64 位序号回绕规则一致；不把固定槽数写成通用最优。payload 直接生成到槽中。消费者必须在计算及所有零拷贝下游引用结束后才推进 cons。若将指针交给异步 AI job，先取得槽租约，在完成前禁止复用；第一版可用“消费完一帧后等待 job 完成”简化实现。

| 字段或符号 | 含义 | 例子 |
| --- | --- | --- |
| `N` / `capacity` | 槽位总数 | 4 |
| `prod` / `p` | 生产者下一次发布所对应的序号 | 10 |
| `cons` / `c` | 消费者下一次待释放所对应的序号 | 8 |
| `p-c` | 已发布但尚未释放的槽位数，按约定无符号回绕计算 | 2；其中可能包含正在读取/在途使用的槽 |
| `p % N` | 下一次生产使用的槽位 | `10 % 4 = 2` |
| `frame_size` | 单帧大小或槽位有效载荷上限 | 921,600 B |
| `sequence` | 帧或消息顺序编号 | 用于检查重复、缺失和顺序 |

`AtomicU64` 是 64 位原子变量。Release 用于在写完 payload 后发布序号，consumer 通过相应 Acquire 观察发布后读取；反向用 Release/Acquire 确认消费结束再复用。Relaxed 不提供相同的完整同步关系，只能用于已论证的场合。内存序不能替代槽位所有权，不能让仍在读的数据被覆盖。

下面是 [N] 的同步核心，省略 payload 管理和跨进程映射初始化。要求原子对齐且 RISC-V64 上使用无锁的 64 位原子；C/Rust 共用布局需通过 offset/size 静态断言，不能仅因 `repr(C)` 就默认跨语言兼容。

```rust
use core::sync::atomic::{AtomicU64, Ordering};

#[repr(C, align(64))]
pub struct Cursor { pub value: AtomicU64 }

pub fn can_produce(prod: &Cursor, cons: &Cursor, capacity: u64) -> bool {
    let p = prod.value.load(Ordering::Relaxed); // 仅 producer 写 prod
    let c = cons.value.load(Ordering::Acquire);
    p.wrapping_sub(c) < capacity
}

// producer：写完 slot[p % N] 的 meta 和 payload 后发布
pub fn publish(prod: &Cursor, p: u64) {
    prod.value.store(p.wrapping_add(1), Ordering::Release);
}

// consumer：Acquire 读取 prod，确认非空，再读取槽。
// 所有 payload 读取和在途引用结束之后才能回收槽。
pub fn release(cons: &Cursor, c: u64) {
    cons.value.store(c.wrapping_add(1), Ordering::Release);
}
```

不变量：`0 <= prod-cons <= N`，`N < 2^63`；consumer 先 Acquire 观察发布，再读数据；producer 先 Acquire 观察释放，再复用空间。v1 只允许丢新帧，不能由生产者随意推进 consumer 游标。需要“只保留最新帧”时做独立槽所有权状态机；不能在消费者读旧帧时直接覆盖。

丢新帧有利于首版证明一致性，但可能让慢消费者持续处理旧数据。AoI（Age of Information，信息年龄）定义为使用时刻减采样时刻，越大表示信息越旧。吞吐量很高并不保证 AoI 很小，因此要同时记录丢帧和数据年龄。跨 host/guest 的时间戳须转换时钟域；不能把 guest 接收时间直接当成真实采样时间而不注明。

队列头来自用户共享页，不可信。内核不能按可被用户篡改的长度执行越界操作；manager 以自己保存的对象长度为准。CRC/序号用于测试数据完整性，不能代替内存安全校验。

### 7.5 预驻留示例与 DMA 边界

Page 是内存管理页；申请虚拟地址不代表所有物理页和映射已经准备好。Page Fault（缺页异常）可能触发页面分配或映射处理，不必然是程序错误。预触碰/Populate 将部分首次访问工作提前；Resident 表示页面在 RAM 中；VMA（Virtual Memory Area）描述映射区域、权限和属性。

`mlock` 的“锁”表示内存驻留，不是互斥锁，也不禁止数据被修改；`madvise` 的 `MADV_POPULATE_WRITE` 分支按可写访问准备页面。两者都应检查权限、额度和失败效果。[锁页接口说明][G04]

以下为用户态准备逻辑 [N]，需要错误检查和实际 libc/内核兼容性验证：

```c
int fd = memfd_create("embodied-ring", MFD_CLOEXEC | MFD_ALLOW_SEALING);
/* 检查 fd、ftruncate(fd, bytes) 返回值；bytes 先做溢出及上限校验。 */
void *p = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
/* 检查 MAP_FAILED；增加 F_SEAL_SHRINK | F_SEAL_GROW，固定对象长度。 */
/* 对参与映射做 MADV_POPULATE_WRITE 或逐页预触碰；检查返回值。 */
/* mlock(p, bytes) 仍需锁页权限和额度；失败不得假装已驻留。 */
```

应先用逐页预触碰形成可靠基线，再比较显式预填充与锁页效果。记录稳态缺页，但不要声称“锁页后绝对无任何缺页”。v1 不尝试将普通 memfd 直接交给真实设备 DMA；未来 DMA-BUF/KPU 适配还需物理可达性、连续性或 IOMMU、cache maintenance 和设备完成 fence。K230 专用模型里存在的固定窗口也不能泛化为真实板卡的通用 DMA 分配方案。

DMA 是 Direct Memory Access（设备直接访问内存）；DMA-BUF 是共享设备缓冲区的框架；DMA Heap 提供对应缓冲区分配接口。IOMMU 管理设备地址到物理内存的映射，cache maintenance 用于 CPU/设备间缓存一致性处理，fence 表示相关设备访问已完成的同步对象。普通 CPU 可访问的共享对象不自动具备这些设备属性。

### 7.6 三项机制联动与创新收益

在第 3.6 节案例中，Sensor 先取得配额并写共享槽，Perception 提交引用该槽的 job，Controller 使用感知摘要。过载时调度模块降低非关键释放率；AI 模块拒绝或取消尚未运行的低关键 job；buffer 模块只在映射和在途引用结束后回收槽。任一模块都不能凭自己的局部状态提前释放另一模块仍在使用的资源。

预期收益包括减少 guest 内 payload 重复复制、降低临时分配和首次触页带来的波动、限制非关键内存扩张，以及使退出/取消时的回收可验证。代价包括预留内存、权限/引用管理开销、满队列时的数据损失和可能增大的 AoI。必须与匹配额度和预填充设置的原生共享内存对照，不能把共享机制本身的收益全部记为 manager 的收益。

## 8. 创新三：AI 推理与异构资源管理

**为什么做。** 目标检测、障碍识别、位置估计和后台图像处理可能同时提交请求，竞争同一 NPU 或计算 Worker。线程及时得到 CPU，不代表它提交的计算能及时进入后端。需要在 CPU 调度之外管理计算请求的准入、服务顺序、完成和资源回收。

异构计算（Heterogeneous Computing）指使用能力不同的处理器/设备协同工作。CPU 是通用处理器，GPU 是 Graphics Processing Unit（图形处理器），NPU 是 Neural Processing Unit（神经网络处理器），KPU 在本方案中指 K230 对应加速器。Backend 是实际执行实现，Runtime 是模型加载、张量准备及调用执行接口的软件；Tensor（张量）是模型输入、输出和中间数据的组织形式。

### 8.1 两级后端与真实能力边界

| 后端 | 当前实施方式 | 能证明 | 不能证明 |
| --- | --- | --- | --- |
| Software timer | 内核有界队列 + 定时完成事件 | 排队、仲裁、取消、超时和资源回收 | 模型计算正确性、CPU/NPU 吞吐率 |
| Software CPU | 低优先级 worker 执行受限内置数值计算或块处理 | 与控制线程争用 CPU 时的管理效果 | 真实 NPU 加速、任意大模型支持 |
| K230 QEMU | 可选专用模型，用户态 NNCase + 现有 `/dev/kpu` | ABI、提交、完成/IRQ、资源窗口链路 | 实际芯片时延/能耗和完整模型精度 |
| 真板 KPU/NPU | 无开发板，未实施 | 未来可增加硬件验证 | 当前任何实测硬件结果 |

QEMU 官方将 RISC-V `virt` 定义为通用虚拟平台，其设备清单并没有为本项目提供真实 NPU；本计划不把它当作真实异构硬件平台。[QEMU 官方说明][Q01]

大模型智能规划仍在 host。CPU 模式只使用固定、可审计的小型操作，不在内核中解析任意模型文件，不执行来自用户的任意函数指针。真实模型 runtime、张量布局和前后处理留在用户态；内核管理 job、引用和设备资源。

### 8.2 统一 job、队列与资源准入

```rust
// [N] 仅表示内核内部设计；不是已有驱动 ABI。
pub struct AcceleratorJob {
    pub job_id: u64,
    pub owner_generation: u64,
    pub class: TaskClass,
    pub absolute_deadline_ns: u64, // guest monotonic 时钟域
    pub estimated_runtime_ns: u64,
    pub input_buffer: u64,
    pub output_buffer: u64,
    pub model_id: u32,            // 受信模型/操作白名单，不是任意路径
    pub backend_id: u32,
}
```

| 字段 | 含义 | 为什么需要 |
| --- | --- | --- |
| `job_id` | 本次请求编号 | 关联提交、等待、完成和取消 |
| `owner_generation` | 拥有者身份代次 | 避免身份编号重用后误关联 |
| `class` | 经过授权的关键性 | 决定服务和降级顺序，不能信任用户自称 |
| `absolute_deadline_ns` | guest 时钟域中的绝对截止时刻 | 判断等待和执行是否过期 |
| `estimated_runtime_ns` | 预计执行时间提示 | 供策略参考，不能视为可信 WCET |
| `input_buffer` / `output_buffer` | 输入/输出对象句柄 | 进行权限、边界和在途引用检查 |
| `model_id` | 已认可模型/操作编号 | 不在内核解析任意用户模型路径 |
| `backend_id` | 实际执行后端编号 | 按真实能力选择定时、CPU 或设备路径 |

例：guest 本地时刻为 100 ms，希望 20 ms 内完成，相对期限是 20 ms，绝对 deadline 是 120 ms。WCET（Worst-Case Execution Time）是最坏情况执行时间上界；用户估计和实验观测最大值都不能自动当作已证明的 WCET。

队列按“受信关键性 → 类内绝对 deadline → 提交序号”稳定排序。对每个 owner 及全局设置 job 数、在途字节和队列长度上限；`estimated_runtime` 是提示，不是可信 WCET。资源准入要同时检查缓冲对象权限、输入/输出边界和后端能力。

假设三个尚未运行的请求中，A 是后台处理，B 是必要感知，C 与 B 同类但 deadline 更早，则先处理 C，再 B，最后 A；相同类别、相同 deadline 按提交序号保持稳定顺序。FIFO（First In, First Out）是先来先服务的请求队列，这里的 FIFO 不等于 Linux 的 `SCHED_FIFO` 线程调度类。线程 EDF 处理 CPU 执行次序，job 仲裁处理进入后端的次序，两层不能混为一个算法。

HI 模式拒绝新低关键请求、取消尚未运行的低关键 job，必要时降低上层推理释放率。防止低关键任务长期饥饿可在 LO 模式设置最大等待或周期性额度，但不能通过老化越过明确保留的高关键资源；记录丢弃、超时和降级原因。

### 8.3 取消、超时和故障状态机

```text
NEW -> QUEUED -> RUNNING -> COMPLETED
          |          |
          v          v
       CANCELED   CANCEL_PENDING -> CANCELED / COMPLETED / FAILED
          |
      释放引用

QUEUED 超过 deadline -> EXPIRED（尚未开始）
RUNNING 超过 deadline -> 记录 deadline_miss，发起取消请求
```

**用户等待超时不等于设备已经停止。** 对没有硬件抢占/取消能力的后端，只能取消排队 job；运行中的 job 保留输入输出引用，直到真实完成或受验证的复位。超时后的迟到中断要用 job generation 和设备 epoch 去重，保证只完成一次，不写入已复用对象。

| 状态 | 含义 | 资源处理 |
| --- | --- | --- |
| NEW | 已构造但尚未提交到执行队列 | 尚需校验与准入 |
| QUEUED | 已准入，等待后端 | 持有必要对象引用；可尝试取消 |
| RUNNING | 后端已开始 | 不能因调用者不再等待而释放输入输出 |
| CANCEL_PENDING | 已提出取消，尚未确认停止 | 保留在途引用，等待后端确认或完成 |
| COMPLETED | 正常完成 | 发布结果，按协议释放在途引用 |
| CANCELED | 已确认取消 | 提交唯一终态，回收可释放资源 |
| EXPIRED | 尚未开始就已过期 | 不再执行，记录原因并退还额度 |
| FAILED | 执行失败 | 按后端是否还会访问对象决定回收时机 |

设备 epoch 表示设备重置后的代次，用于拒绝旧执行实例的迟到事件。幂等表示重复操作不产生额外执行或重复释放；“唯一终态”要求取消与完成竞争时只能有一次最终提交。

单设备第一版一次仅运行一个 job。非抢占设备上高关键请求会受当前低关键 job 剩余时间阻塞；若没有可验证的最大执行时间，就不能声称该阻塞有硬上界。软件 CPU 后端可在固定块间检查取消；将最大块时间作为测量指标。内核 worker 不能长时间关中断或持全局锁做计算。

例：低关键请求已经开始，还需 15 ms；高关键请求随后到达，只剩 5 ms 期限。如果设备不能暂停当前执行，单纯改队列顺序无法挽救期限。Preemption（抢占）表示可在允许条件下暂停当前执行并切换；Non-preemptive（非抢占）表示要等完成或指定检查点；Starvation（饥饿）表示某些请求长期得不到服务。可限制低关键最大任务规模、软件分块或使用真实抢占能力，但不能把优先级队列包装成设备抢占功能。

### 8.4 建议后端接口

```rust
// [N] 设计草图；类型与异步事件集成需实现。
pub trait AcceleratorBackend {
    fn submit(&self, job: &ValidatedJob) -> Result<BackendToken, JobError>;
    fn request_cancel(&self, token: BackendToken)
        -> Result<CancelOutcome, JobError>;
    fn capabilities(&self) -> BackendCaps;
}

pub enum CancelOutcome { Canceled, Pending, NotSupported }
```

完成通知由 backend token 关联 job，在 manager 工作线程中提交状态变化并唤醒等待者。定时模型应支持可复现故障注入：延迟完成、永不完成、重复完成、迟到完成、设备复位。backend capability 必须区分“可取消排队”“可取消运行”“可抢占”，不能统一写成一个模糊的 cancel 标志。

### 8.5 K230 专用 QEMU 增强路线

核对提交已有以下路径：

```text
apps/starry/k230-kpu-nncase/c/src/
  k230_sdk_compat.*
  kpu_nncase_minimal.cc
  k230_yolov8n_demo.cc
apps/starry/k230-qemu/qemu-k230/kpu-nncase-runtime/
drivers/npu/k230-kpu/src/lib.rs
os/StarryOS/kernel/src/pseudofs/dev/kpu.rs
docs/docs/runtime/k230-kpu-nncase-runtime.md
```

已核对 KPU UAPI 包括 `GET_STATUS`、`CLEAR`、`PROGRAM_COMMAND`、`START`、`RUN`、`WAIT_DONE`、`GET_INFO`、`GET_IRQ_COUNT`；应直接引用驱动 UAPI 定义，不另抄一套数字。`WAIT_DONE` 参数语义要按驱动理解，不能误写为通用的纳秒超时接口。[驱动][T15]、[设备实现][T16]

实施顺序：

1. 按上游文档固定专用 QEMU 版本、SDK/NNCase、模型和图片等本地资产，先独立跑通上游 smoke/runtime case。
2. 保存设备探测、命令 run 次数、done/IRQ、输出 hash 和模型资产哈希。
3. 第一版让已有用户态 NNCase runtime 经受信 worker 领取 manager 授权串行执行；后续确有需求再把提交仲裁收敛进内核 KPU 路径。
4. 限制绕过仲裁直接打开原始设备的权限。用户态 daemon 协调只算集成演示；内核中的配额、状态机与在途对象管理才是本项目内核增量。
5. 缺 SDK、模型或专用 QEMU 时标记此增强项未完成，继续保留普通 virt 的完整三项机制实验。

上游文档描述了真实 `.kmodel` 经 NNCase 生成命令并交给**软件 KPU 模型**的链路，但也明确区分 runtime/device PASS 和完整 YOLO 后处理语义，并存在 fake-output/runtime scratch 等窗口。本文仅确认源码与说明存在，本次没有重跑，也不把该链路当作真实芯片精度或 LLM 能力证明。[K230 说明][T25]

### 8.6 三个创新点的收益、代价与归因

| 创新点 | 为什么新增这一层 | 必须实现的增量 | 可能收益 | 必须披露的代价 |
| --- | --- | --- | --- | --- |
| 混合关键性管理 | 原生调度不自动知道业务降级边界 | 画像授权、项目准入、计账、模式、受管释放和恢复 | 过载服务取舍可控，关键响应、恢复或信息新鲜度改善 | HI 预约保守、管理开销、AI/BE 服务下降 |
| 实时缓冲区 | 原生共享内存不自动管理关键性额度和跨 job 生命期 | 池、配额、预填充、在途租约、注销和最终回收 | 少复制、运行期波动可控、退出/取消不破坏在途数据 | 预留内存、元数据与同步开销、满载丢帧、潜在旧数据 |
| AI 资源管理 | CPU 调度不等于后端请求调度 | 有界队列、仲裁、后端能力、取消/超时/完成状态机 | 多请求竞争可解释，关键排队改善，生命周期安全 | 非抢占阻塞仍在，低关键等待/拒绝，后端管理开销 |

评价时必须匹配资源总量、输入和应用算法。若只是应用自觉降频，内核没有准入/计账/约束，贡献主要在运行时；若只验证定时模型，只能宣称管理机制正确。真实 CPU 计算用于验证计算竞争，真实 NPU 结果需要对应硬件。项目贡献是这些资源规则在同一内核中一致地实施并经强基线/消融验证，不是保证所有负载都更快。

## 9. 用户态接口与运行时

### 9.1 `/dev/embodied` 控制接口

新增字符设备 [N]，沿用现有 `DeviceOps::ioctl` 与安全用户内存读写模式。第一版命令按**调用者身份和对象句柄**授权；不假设现有 `DeviceOps` 自动提供每个 open 独立的私有状态。若后续需要会话级资源，另行扩展文件对象和 close 语义。

| 建议命令名 [N] | 语义 | 主要错误/约束 |
| --- | --- | --- |
| `EMB_IOC_REGISTER` / `UNREGISTER` | 当前线程注册/注销画像 | 未授权 HC、重复注册、带宽不足、退出中拒绝 |
| `EMB_IOC_UPDATE` | 在周期边界更新已注册参数 | 重新准入，不能刷新当前 job 预算 |
| `EMB_IOC_JOB_BEGIN` / `JOB_END` | 声明当前周期边界，记录计划释放和完成 | 序号单调；不能让不可信声明替代 CPU 计账 |
| `EMB_IOC_GET_PROFILE` / `GET_STATS` | 版本化快照 | 不泄露内核指针，不重置全局统计 |
| `EMB_IOC_ENTER_HI` / `EXIT_HI` | 管理者注入事件/请求恢复 | 权限控制与恢复条件校验 |
| `EMB_IOC_BUF_REGISTER` / `BUF_RELEASE` | 导入/撤销已认可共享对象 | seal、长度、所有者和配额校验；在途对象延迟回收 |
| `EMB_IOC_ACCEL_SUBMIT` / `WAIT` / `CANCEL` | 提交、等待、取消 job | 有界队列；超时不释放仍在运行的资源 |

数值编号为项目私有 ABI，实施时统一在一个头文件/绑定生成源定义，并用 `_IOW/_IOWR` 等规则生成，与现有命令避免冲突。以上名称尚未成为上游接口；不得直接把字符串命令当成可运行的 ioctl 编号。

### 9.2 固定宽度 ABI 示例

```c
/* [N] 建议放入运行时公共 include/embodied_uapi.h。 */
#include <stdint.h>
struct emb_profile_v1 {
    uint32_t abi_version;      /* 1 */
    uint32_t struct_size;      /* sizeof(struct emb_profile_v1) */
    uint32_t task_class;       /* 0=HC, 1=SC, 2=AI, 3=BE，内核显式校验 */
    uint32_t flags;            /* v1 必须为 0 */
    uint64_t runtime_lo_ns;
    uint64_t runtime_hi_ns;
    uint64_t deadline_ns;
    uint64_t period_ns;
    uint32_t cpu;
    uint32_t reserved0;        /* 必须为 0 */
};
_Static_assert(sizeof(struct emb_profile_v1) == 56, "profile ABI mismatch");
```

Rust 对应结构用 `#[repr(C)]`、固定宽度整数，显式断言长度和字段 offset；输入先复制到内核本地结构并验证，再访问对象。协议不能使用 `usize`、裸指针、Rust bool 或未校验 enum。`struct_size` 太小拒绝；扩展字段的零值规则、未知 flag 和版本错误必须文档化。

ABI（Application Binary Interface）约定二进制布局和调用规则，UAPI（User-space API）是内核向用户态提供的接口，ioctl（Input/Output Control）通过 fd 提交控制请求。`abi_version` 表示版本，`struct_size` 表示字节长度，`task_class` 是待校验整数标签，`flags` 是功能位，`reserved0` 是未来扩展保留字段。`u32/uint32_t` 为 32 位无符号整数，`u64/uint64_t` 为 64 位无符号整数。`repr(C)` 并不自动完成跨语言全部验证，仍需长度、对齐和 offset 断言。

接口实现还要覆盖：

- 用户地址不可访问返回 EFAULT；非法参数 EINVAL；无权限 EPERM；配额耗尽按具体接口返回 ENOSPC/ENOMEM；非阻塞满队列 EAGAIN；超时 ETIMEDOUT；不支持后端 EOPNOTSUPP。
- ioctl 重试、重复完成、重复注销与取消竞态必须有清楚的幂等语义。不能一次重试产生两个执行 job。
- 读取用户缓冲区不持调度器/manager 全局锁；取得快照后释放锁再 copy out；不在 spinlock 或 IRQ 内分配大对象、等待或做模型计算。
- `EMB_IOC_REGISTER` 不允许 caller 自行把任意线程号变成 HC。先仅允许当前线程、管理员授权类别；需要跨线程管理时另加 capability 和身份解析。

### 9.3 Runtime 组成

| [N] 组件 | 运行位置 | 职责 |
| --- | --- | --- |
| `libembodied` 或薄 C/Rust 封装 | guest 用户态 | ioctl、共享对象和错误码封装 |
| `edge-agent` | guest 用户态 | 接收目标、校验消息、启动/联络受控执行进程、上报事件 |
| `sensor` / `perception` / `controller` | guest 用户态 | 可复现负载及小型控制闭环 |
| `embodied-bridge` | host Linux | 对接现有 Pilot/Skill、限流、消息转换和任务回放 |
| `analyze` | host | 由原始 CSV/JSONL 生成统计与图表 |

测试优先使用 C11 静态用户态程序，以降低依赖和原子布局不确定性；Edge Agent 可采用 Rust，但须先验证其 libc/线程/网络调用在 guest 的兼容性。内核 Rust 使用 `core/alloc` 及现有内核设施，不能直接使用 host 的 `std::thread`。

## 10. QEMU 测试工程与程序设计

### 10.1 测试目录、安装与选择

所有下列子用例均为 [N]，复用已有 `qemu/system` 聚合工程：

```text
test-suit/starryos/qemu/system/
├── embodied-sched/
│   ├── CMakeLists.txt
│   └── src/{main.c,workload.c,workload.h,metrics.h}
├── embodied-buffer/
│   ├── CMakeLists.txt
│   └── src/{main.c,copy_benchmark.c,shared_ring.c,memory_pressure.c}
├── embodied-accel/
│   ├── CMakeLists.txt
│   └── src/{main.c,queue_test.c,timeout_test.c}
└── embodied-e2e/
    ├── CMakeLists.txt
    └── src/{main.c,replay.c,protocol.c}
```

调度子项目 CMake 模板：

```cmake
cmake_minimum_required(VERSION 3.20)
project(embodied-sched C)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)
add_executable(embodied-sched src/main.c src/workload.c)
target_include_directories(embodied-sched PRIVATE src)
target_compile_options(embodied-sched PRIVATE -Wall -Wextra -Werror)
install(TARGETS embodied-sched RUNTIME DESTINATION usr/bin/starry-test-suit)
```

参考上游[并发 mmap CMake][T26]：将测试二进制安装到 `/usr/bin/starry-test-suit`。聚合 runner 会运行该目录中的测试；`main` 必须返回非零表示失败。线程库依赖通过 CMake 的 Threads 配置补充，不在未验证环境中假定 `pthread` 已正确链接。

新增子用例后运行：

```bash
cargo xtask starry test qemu --arch riscv64 --list
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-sched
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-buffer
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-accel
cargo xtask starry test qemu --arch riscv64 -c qemu/system/embodied-e2e
```

上述名字只有在新增工程并接入后才可用。前文的 `qemu/embodied-sched` 可由当前发现逻辑映射为聚合子用例，但本文统一用包含 `system` 的完整路径，避免与独立 case 混淆。[发现实现][T20]

无需为这三个 C 子目录分别增加 `qemu-riscv64.toml` 或 build wrapper；它们继承已有 `qemu/system` 配置。**已有 build wrapper 位于 `test-suit/starryos/qemu/`，不是 `qemu/system/`。** 当前 system QEMU 配置声明 4 vCPU、512M RAM；单核实验应建立 [N] 独立 wrapper/运行配置并同时匹配构建核数、启动参数和 affinity，不能只修改测试描述。[现有构建配置][T27]、[运行配置][T28]

聚合 runner 默认单例超时为 120 秒。CI smoke 应小于该期限；长时间性能实验使用独立 app/case 和明确超时，不把长测塞进短回归后误判系统死锁。[runner][T29]

### 10.2 调度测试：绝对时间与真实 CPU 工作量

先启动 Controller、IMU、Perception 和 Planner。用 barrier 或共享启动时刻同步；需要竞争的线程绑定同一受管 CPU，并检查每个设置调用的返回值。若亲和性或 Deadline 准入被拒绝，记录失败，不能回落为 Fair 后继续标成 Deadline 结果。

以下 [N] 是独立的**周期测量骨架**，默认未设置策略；应先用于 A 组，再在启动测量前接入 B/C 的策略注册、亲和性、开始屏障和模式注入。`clock_gettime` 的线程 CPU 时钟支持也须在 guest 验证。

```c
#define _GNU_SOURCE
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

enum { JOBS = 100 };
static const uint64_t PERIOD = UINT64_C(10000000);
struct sample { uint64_t release, start, finish; };

static uint64_t ns(clockid_t id) {
    struct timespec t;
    if (clock_gettime(id, &t) != 0) { perror("clock_gettime"); exit(2); }
    return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}

static void sleep_until(uint64_t target) {
    struct timespec t = {
        .tv_sec = (time_t)(target / UINT64_C(1000000000)),
        .tv_nsec = (long)(target % UINT64_C(1000000000))
    };
    int rc;
    do { rc = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &t, NULL); }
    while (rc == EINTR);
    if (rc != 0) { errno = rc; perror("clock_nanosleep"); exit(2); }
}

static void control_work(void) {
    uint64_t begin = ns(CLOCK_THREAD_CPUTIME_ID);
    volatile uint64_t state = 1;
    do {
        for (unsigned i = 0; i < 256; ++i)
            state = state * UINT64_C(6364136223846793005) + 1;
    } while (ns(CLOCK_THREAD_CPUTIME_ID) - begin < UINT64_C(1000000));
}

int main(void) {
    struct sample samples[JOBS];
    unsigned n = 0, skipped = 0, misses = 0, k = 0;
    uint64_t epoch = ns(CLOCK_MONOTONIC) + UINT64_C(100000000);
    while (k < JOBS) {
        uint64_t release = epoch + (uint64_t)k * PERIOD;
        sleep_until(release);
        uint64_t start = ns(CLOCK_MONOTONIC);
        control_work();
        uint64_t finish = ns(CLOCK_MONOTONIC);
        samples[n++] = (struct sample){release, start, finish};
        if (finish > release + PERIOD) ++misses;
        ++k;
        /* 明确采用跳过已到期释放点的策略，禁止无记录地赶跑积压周期。 */
        while (k < JOBS && epoch + (uint64_t)k * PERIOD <= finish) {
            ++skipped; ++k;
        }
    }
    puts("release_ns,start_ns,finish_ns");
    for (unsigned i = 0; i < n; ++i)
        printf("%" PRIu64 ",%" PRIu64 ",%" PRIu64 "\n",
               samples[i].release, samples[i].start, samples[i].finish);
    printf("executed=%u skipped=%u late=%u planned=%u\n",
           n, skipped, misses, JOBS);
    return 0; /* 这里只测量；回归断言应由测试场景另行实施。 */
}
```

计划释放点始终为 `epoch+k*T`。指标中把 skipped 单独报告，并计入未按期服务比例；不能从违约率分母删除。以上是短测骨架，正式统计用预分配的大缓冲、合理的运行时长和离线分析。工作量按线程 CPU 时间校准；不能用 `sleep(1ms)` 假装消耗 1 ms CPU，也不能用墙钟自旋把被抢占的等待算作实际执行。

调度场景矩阵：

| 用例 | 注入方式 | 预期断言 |
| --- | --- | --- |
| 参数校验 | C=0、C_LO>C_HI、D≠T、超大整数 | 拒绝，无资源计账变化 |
| 准入/竞争注册 | 同时申请使 HI 预算超限 | 仅允许容量以内注册，失败回滚 |
| 过载 | HC 单 job CPU 消耗从 1 ms 增至 1.5 ms | 触发 HI 事件；记录检测延迟和 AI 降频 |
| 预算越界 | 单 job 消耗超过 2 ms | 底层 CBS 按其规则节流；系统仍能响应 |
| 模式恢复 | 移除过载、持续 K 窗口健康 | 按档位恢复，不在 LO/HI 间频繁抖动 |
| 退出/身份 | 注册后退出、TID 重用、重复注销 | 无错误继承、无预约泄漏 |
| 策略旁路 | 受管线程直接改 sched/affinity | 拒绝或重新准入，不扩大额度 |
| 并发安全 | 更新与退出、模式变化同时发生 | 不死锁，所有事务都有终态 |

### 10.3 缓冲区测试

| 用例组 | 具体程序设计 | 断言/记录 |
| --- | --- | --- |
| 普通复制 | producer 写 pipe，consumer 接收完整帧 | 处理部分 read/write、EINTR；计入所有 payload copy |
| 原生共享 | memfd、MAP_SHARED、相同 SPSC 协议 | 与复制组相同帧数、校验工作量和输入 |
| 受管共享 | 注册 manager、预填充、配额、job 租约 | 验证配额和生命期，而非只测 mmap |
| 一致性 | 每帧 sequence、固定种子数据、CRC | 无撕裂、无未初始化数据；CRC 成本三组一致 |
| 队列边界 | 空、满、消费者变慢、关闭 | 丢新帧计数准确，无覆盖在读帧 |
| 故障退出 | producer/consumer 被杀；带在途 job 注销 | 无 UAF；最后引用释放后退还额度 |
| 恶意输入 | 错误 fd、越界 offset、长度溢出、截断 memfd | 拒绝，内核不能 panic |
| 内存压力 | 背景进程分配/触碰内存并发运行 | 关键池额度保留；记录 OOM/拒绝，不隐瞒失败 |

建议帧大小 4 KiB、64 KiB、921,600 B、4 MiB，环容量 4/8/16。传感器以 20/30/60 FPS 释放，测 AoI（处理时数据年龄）、drop rate 与吞吐。测试序号接近 `UINT64_MAX` 时的回绕规则，并为无符号差值不变量编写纯算法测试。

### 10.4 AI job 测试

至少覆盖：同截止时间稳定排序；高关键 job 插队；全局/owner 队列满；无权限缓冲区；非法输出区间；QUEUED 取消；RUNNING 不支持取消；等待超时后完成；重复/迟到完成；owner 退出；设备永不完成；复位恢复；模式切换拒绝低关键 job。

断言每个 job 恰有一个终态，每个引用恰好释放一次。定时模型用于状态机测试，CPU 后端用于争用实验，两者结果分别标注。非抢占情况下，测试并报告高关键 job 被当前低关键 job 阻塞的时间，不能将仅有优先级队列写成运行中可抢占。

### 10.5 纯算法、内核与回归测试分层

- 将定点准入、模式状态机、句柄代际和队列排序拆成 host 可运行的纯逻辑测试；只覆盖真正不依赖平台的部分。
- 中断、调度、页表、用户地址访问和真实退出行为用 QEMU 集成测试，不用 host mock 的结果替代。
- 新测试必须与已有调度、memfd、mmap、锁页、futex 和退出回归一起运行。feature 关闭也运行一次基线回归。
- 参考 `cargo xtask test` 的 std 白名单与 `cargo xtask ktest` 的 axtest 入口；不要默认 `cargo test` 可直接执行整个内核。具体 package/test 由当前清单和 `--help` 确定。[测试命令说明][T30]

## 11. Semantic 测试场景与接入

### 11.1 场景选择：目标移动与抓取搬运扩展

基础教学与闭环演示采用第 3.6 节“移动到红色箱子前，遇到障碍停止”；抓取与搬运作为复杂度更高的扩展，任务为“识别目标物体，将 A 搬运到 B；出现障碍或感知超时时保持并请求重新规划”。两种场景共用执行边界和资源管理接口，不能用 host 完成全部动作后仅让 guest 上报成功。

| 步骤 | host Semantic/MuJoCo | guest EmbodiedOS | 可观察证据 |
| --- | --- | --- | --- |
| 理解任务 | Agent 产生受限动作计划 | 接收目标，不运行 LLM | task_id、动作序列 |
| 获取观测 | 在线时由 MuJoCo 提供观测；实验时可提供固定记录 | Sensor 接收或回放数据写 ring | sequence、采样/接收时间、丢帧 |
| 感知推理 | 可选重型语义/全局辅助，须单独说明 | Perception 实际处理图像/距离或运行已适配模型；独立计算负载作对照 | 排队、执行、deadline、模式 |
| 控制执行 | 应用 guest 输出并计算物理变化 | 局部规划与 Controller 周期计算运动目标和执行器输入 | 控制响应、轨迹误差、超时、保持事件 |
| 扰动恢复 | 重新规划或重试动作 | 模式切换、拒绝/取消/降级 | 闭环恢复时间、任务结果 |

离线测试中 Controller 可以使用简化状态模型；在线闭环中应根据真实仿真观测计算输出。二者都不宣称 guest 已经以 100 Hz 经宿主网络稳定驱动了真实机械臂。完整实现后的目标演示链见第 3.6 节，实际完成情况须由日志和执行记录证明。

### 11.2 从回放到完整联调的三步

**步骤 A：离线 trace（必做）。** host 保存或人工固定规范化任务 trace；guest 可直接读取本地文件。内核性能评估使用相同 trace 与随机种子，避免 LLM 输出波动影响 A/B/C 比较。

**步骤 B：host bridge（应完成）。** 优先保留现有 Pilot 与 Python Worker；在受控 Skill/Ability 适配层转发动作至 bridge，再由 guest Edge Agent 执行。这样不必第一版重写 Pilot 全协议。bridge 在 host 侧管理 TCP listener，guest 主动连接，减少入站端口配置。

**步骤 C：MuJoCo/可视化（增强）。** MuJoCo 保留在 host Linux x86_64。已检查的 RuntimeClient 有状态查询、轨迹命令和保持等接口；它们可用于轨迹级联调，不能据此认定已有高频执行器流接口。若要演示 guest 周期控制对运动的影响，需要在 Runtime/机器人适配层新增受控观测与执行器通道，按模型声明单位、限幅、唯一控制来源和失联回退。内核计时仍在 guest 本地单独采集。[RuntimeClient][S05] [命令与状态结构][S09]

新增代码建议置于 `tools/embodied/bridge/`、`tools/embodied/replay/` 与外部 Skill 包，**不要假称这些目录或动作契约已存在于 Semantic**。只有确需扩展框架接口时，才修改其 Pilot/Skill 相关代码并追加回归。[Pilot][S03] [RuntimeClient][S05]

已有 Runner 将动作路由到 AbilityFramework，并维护执行记录；因此推荐通过注册/绑定新的执行 Ability 进入 guest，再沿现有反馈契约返回。适配器仍需实现能力目录、输入输出和停止约定，不假设任意 HTTP 服务自动成为可调用 Ability。[Runner][S07] [Ability 客户端][S08]

### 11.3 自定义桥接协议示例

以下 JSON 是 [N] 的内部桥接消息，不是已核对的 Semantic 公共 API：

```json
{
  "version": 1,
  "task_id": "pick-0001",
  "sequence": 1,
  "action": "move_target",
  "arguments": {"target_id": "shelf-B"},
  "ttl_ms": 500,
  "profile_hint": "control"
}
```

采用长度前缀 + 有限大小 JSON 或紧凑二进制帧，设置最大消息长度、接收超时、动作白名单、重复 sequence 去重和结果幂等。`profile_hint` 只是提示，不能直接赋予 HC；实际类别来自 guest 本地授权映射。

host 与 guest monotonic 时钟不是同一时钟域。跨边界发送 TTL/相对期限，guest 在接收时转换为本地 deadline，并报告接收和执行时间；如要测从 host 规划开始的整体 SLA，另用 host 全链路计时并注明网络与仿真开销。不要直接相减两边的裸 monotonic 时间戳。

QEMU user networking 中 guest 到 host 常使用 `10.0.2.2`，但容器/WSL2/网络拓扑可能不同；将地址配置化并先做 ping/TCP 连通性探测，不把地址写死为平台事实。数据帧批量传输要限流，不能让大图像包挤占控制消息处理。

### 11.4 失败处理

连接断开、TTL 过期或上层失联时，guest 进入本地保持状态并输出事件；超时动作不得在重连后无条件重放。LLM/bridge 不得把任意 shell、模型路径或用户地址传入内核。若未来上真机，软件保持请求还必须配合独立硬件安全链路，本计划的 QEMU 演示不提供物理安全认证。

### 11.5 演示计时与控制来源约束

仿真若采用“等 guest 返回后才推进物理时间”的同步步进方式，适合验证闭环逻辑，却可能掩盖真实时间迟到的影响。控制时效实验应另行配置持续推进和明确的迟到/超时处理，并分别记录 guest 调度响应、网络往返、host 仿真处理与全链路控制时延。两种模式单列报告。

同一执行器只允许一个明确控制来源。暂停 guest 时应停止收到新输出并进入记录在案的回退；不能让 host 原有导航/控制逻辑接管后继续正常完成，再把结果归为 guest 成果。若使用已有轨迹执行器保留 host 伺服环，应明确 guest 只负责轨迹/规划层，其结果不能代表 guest 承担了全部低层控制。

## 12. 16 周实施路线

以第 1 周为项目实际启动周，不绑定未经确认的赛事日历。三项创新串行收敛，文档、回归和日志从第 1 周持续维护。

| 周次 | 主要任务 | 涉及代码/产物 | 周末验收 |
| --- | --- | --- | --- |
| 1 | 固定源码、容器、工具链；启动 StarryOS | baseline 清单、rootfs/ELF 哈希、串口日志 | 原始 guest 启动；明确测试失败/跳过列表 |
| 2 | 读调度/MM/设备/测试入口；建立四类用户负载 | workload、绝对时间测量、CSV | 相同种子可回放；A/Fair 与 B/原生 Deadline 基线可采集 |
| 3 | 定义画像、UAPI、权限和受管 CPU；实现注册准入 | embodied/abi、sched/profile、admission | 参数、越权、超额、并发注册测试通过 |
| 4 | 对接现有 CBS、运行时计账与 job 边界 | scheduler adapter、accounting | CPU 时间与墙钟分开；底层准入不可绕过 |
| 5 | 实现 LO/HI、低关键请求降级与恢复 | mode、manager、stats | 过载注入触发；检测/响应时延有日志 |
| 6 | 调度回归、退出/更新竞态；强基线比较 | embodied-sched、第一份实验报告 | 相比 B 的差异可解释；无新增已知泄漏/死锁 |
| 7 | 实现 buffer 导入/分配、seal、额度、预填充 | buffer/object、pool、policy | 配额、失败回滚和生命周期测试通过 |
| 8 | SPSC ring、在途租约、数据完整性 | shared_ring、CRC/序号检查 | 满空/关闭/回绕/慢消费者行为明确 |
| 9 | 内存压力与复制/共享/受管共享实验 | embodied-buffer、第二份报告 | 数据无损坏；引用归零后回到账；复制边界有证据 |
| 10 | 实现 AI job 队列、后端契约、定时模型 | accel/job、queue、backend、software | 排序、满队列、终态唯一性测试通过 |
| 11 | 取消、超时、迟到完成、CPU 模式与故障恢复 | embodied-accel、故障注入 | 取消不会提前释放运行中资源；系统持续可用 |
| 12 | 三模块联动；冻结第一版可交付内核 | embodied-e2e、离线 trace | 过载→HI→降级→恢复闭环；三项消融可运行 |
| 13 | Semantic host bridge + Edge Agent | tools/embodied、runtime、Skill 适配 | 任务和反馈连通，断网与重复命令行为正确 |
| 14 | MuJoCo 或 K230 模型二选一增强；缺依赖则不扩展 | 专项配置、资产清单或场景演示 | 明确增强项的验证边界，不阻塞主线 |
| 15 | 冻结实现；重复性能实验和兼容回归 | 固定实验配置、原始数据、图表 | 结果可复现；不挑样本；feature 开关均回归 |
| 16 | 冷启动复现、交付整理和答辩 | Docker digest、说明、报告、视频 | 新环境按说明构建/运行；贡献边界和限制清楚 |

关键路径为 `W1–2 底座 → W3–6 调度 → W7–9 缓冲 → W10–12 AI 管理 → W13–16 联调与交付`。如果 W6 尚不能稳定回归，应削减增强项，先修复主线。若参赛规则要求额外测试集，应从规则确认后即持续运行，不能等到 W16 才适配。

## 13. 阶段验收与发布门槛

### 13.1 阶段门禁

| 门禁 | 时间点 | 必须满足的可检查证据 | 不通过时处理 |
| --- | --- | --- | --- |
| G0 底座 | W2 | 固定 SHA/工具/镜像；原始启动日志；基线测试及已知失败清单；四类负载可运行 | 暂不改内核，先修环境或底座 |
| G1 调度 | W6 | 注册/权限/双层准入；LO/HI/恢复；退出回收；与原生 Deadline 同预算对照；全部新增正确性测试通过 | 降级为保守预留版本，停止动态预算扩展 |
| G2 缓冲 | W9 | 配额和 seal 校验；无撕裂/越界；最后映射及 job 引用释放后退还额度；压力实验数据 | 保留固定池 + SPSC，暂缓多消费者和异步撤销 |
| G3 AI 管理 | W12 | 排序、满队列、取消与迟到完成覆盖；每 job 唯一终态；三个 manager 联动 | 保留定时/CPU 后端，不等待专用 KPU |
| G4 场景 | W14 | 离线回放必过；在线 task/result 闭环；断网保持与去重；可选增强单独记录 | 用确定 trace 演示核心效果，明确在线缺口 |
| G5 交付 | W16 | 干净环境复现；源码/构建/测试/报告/数据齐全；现有功能无新增未解释回归 | 停止加功能，修复交付阻断项 |

### 13.2 可执行的正确性最低标准

- 新增确定性功能/边界测试全部通过，无未解释 panic、UAF、死锁或泄漏；失败日志完整保存。
- 建议在 smoke 之外执行至少 10,000 次注册/注销、buffer/job 提交/释放循环；管理对象计数、引用和预留额度应回到开始值。堆分配缓存另行解释，不能只看总空闲字节推断泄漏。
- 并发更新/退出、取消/完成、模式切换/提交各执行固定种子和多种竞态种子测试。
- 关键控制负载不因取消、buffer 释放或设备故障导致内核失去响应；记录压力上限和失败方式。
- 原有回归与 feature 关闭路径无新增未解释失败。基线已经失败的用例不能算作项目通过。

### 13.3 性能验收的解释边界

性能改进是待证假设，不在实施前填写“已提升 XX%”。在 W2 固定非饱和、中等压力、过载三个负载点，并在 W6 前冻结目标场景。拟定目标为：

1. 调度：过载场景中，相比同 HI 预算的原生 Deadline，关键任务违约率或 P99 响应有可重复改善，同时披露 AI/BE 服务损失；若 B 已零违约，改比较恢复时间、AoI 和受控资源占用，不能捏造改善。
2. 缓冲：共享通路中的跨进程 payload copy 计数低于复制通路；受管方案在内存压力下保持既定额度和正确生命期，报告预填充成本和峰值内存。
3. AI：混合请求负载中，高关键请求等待/超时改善；队列上限和低关键损失明确；定时模型不用于声称真实推理提速。
4. 集成：相同任务 trace 在各版本中可重放；过载、断网和后端故障都具有可解释终态。

如果必须设置量化项目目标，可在校准后约定例如“关键违约率相对 B 降低 20%，或在 B=0 时 P99 不恶化且恢复/AoI 改善”，但必须同时给出适用负载、重复实验和统计区间。该数字是内部目标，不是本文件已验证结论，也不是赛事评分承诺。

## 14. 性能实验与统计规范

### 14.1 对照与消融矩阵

A 是基础对照，B 是利用已有内核能力的强基线，C 是完整候选。B 与 C 的比较用于识别本项目新增价值；仅比较 A 与 C，可能把上游已有 EDF 或共享内存的收益错误归给本项目。消融实验表示每次关闭一项新增机制、保留其他条件，观察结果变化；它用来识别各机制贡献和相互作用。

| 组别 | 调度 | 数据通路 | AI 队列 | 用途 |
| --- | --- | --- | --- | --- |
| A | 全部 Fair | pipe/复制 | FIFO | 最低基线 |
| B | 原生 Deadline，HC/SC 使用同样 C_HI 预留 | 原生 memfd ring + 相同预触碰/锁页设置 | 普通 FIFO、有同样容量 | 强基线，避免把上游能力算增量 |
| C | Embodied 画像/准入/模式 | 受管 pool/ring | 关键性+deadline、有界取消 | 完整候选 |
| C-S | 关闭模式/降级，保留其余 | 同 C | 同 C | 分离调度管理收益 |
| C-M | 同 C | 原生共享，无关键性 pool 管理 | 同 C | 分离内核内存管理收益 |
| C-A | 同 C | 同 C | 关闭关键性排序，改 FIFO | 分离推理仲裁收益 |

同时增加单模块的 A/B/C 实验。B 与 C 的队列容量、内存总额度、预填充方法和 worker 数应尽量匹配；若策略必须改变，记录改变及其因果关系。用不同内存总量或不同 vCPU 数跑出的结果不能直接归因于算法。

### 14.2 指标定义

| 类别 | 指标 | 计算/解释 |
| --- | --- | --- |
| 调度 | 启动抖动 J | `start - planned_release` |
| 调度 | 响应 R | `finish - planned_release`；不是仅计算执行段 |
| 调度 | 未按期服务率 | `(完成但违约的 job + skipped job) / planned job`，另报各分项 |
| 模式 | 检测/切换/恢复时延 | 触发条件发生、观察、实施降级、恢复各时间点分开 |
| 数据流 | 吞吐/处理帧率 | 发送、接受、处理、丢弃帧分别统计 |
| 数据流 | AoI | 消费或控制使用时刻减 guest 内采样时间；跨时钟需转换 |
| 内存 | 复制字节、fault、锁页/池占用、峰值 | 使用可验证计数或新增探针；不可获取的指标标为未测 |
| AI | queue wait / service / turnaround | submit、start、finish 三点拆开 |
| AI | 超时、取消、拒绝、饥饿 | 区分排队过期、运行违约、等待超时和实际取消 |
| 系统 | manager 开销、CPU 时间、日志丢失 | 关闭/开启观测对照，报告追踪扰动 |

P50/P95/P99/P99.9 按明确的分位数方法计算，附样本数量。实测最大值只是“本次观测最大值”，不能写成 WCET 或最坏情况保证。缺页计数要区分总量、预热阶段和稳态；若 `/proc` 或 `getrusage` 不满足需求，应新增最小探针并说明，而不是默认可用。

例如“P99 响应为 4 ms”描述所统计样本约 99% 不超过该值，不是未来每次都满足 4 ms 的承诺。吞吐量描述单位时间完成的工作量，延迟描述一次工作花多久，AoI 描述所用信息有多旧，三者不能互相替代。低关键降频可能改善关键响应，同时降低总吞吐；报告应同时给出收益与服务损失。

### 14.3 实验负载扫描

- CPU：HC/SC 固定；背景总计算需求逐级从轻载增加到超过单核服务能力，AI 作业引入固定种子突发。区分“预约总带宽”和“实际提供负载”。
- 内存：固定 guest RAM，背景工作集逐级触碰，记录到达额度/申请失败/OOM 的状态；每组从相同镜像或相同初始状态开始。
- AI：固定 job 序列与执行时间分布；先统一后端，扫描到达率、deadline 和最大不可抢占块。
- 故障：固定周期注入超时、退出、网络断连、设备不完成和迟到事件，测恢复而非只做成功路径。
- SMP：单受管 CPU 竞争作为主实验；4 vCPU 场景用于并发、跨核唤醒和隔离研究。两类结果单列，不能混算。

### 14.4 运行与结果保存

短 smoke 与正式长测分开。正式测量建议每个配置至少 10 次独立运行，先预热再采样；随机化组别顺序，保留每次 run 的原始样本。调度长测建议每次约 10,000 个控制周期或更多，按选定 T 换算运行时长并设置独立超时；实际重复数由统计稳定性与资源条件决定。

```text
artifacts/embodied/<experiment-id>/
├── manifest.json       base/candidate SHA、容器 digest、工具版本
├── configs/            内核 feature、QEMU 参数、负载与种子
├── raw/run-XX.csv      job/frame 原始样本
├── logs/run-XX.log     启动、错误、拒绝、丢失计数
├── summary.csv         每 run 汇总，而非只留全局平均
├── figures/            响应分布、时间线、AoI、队列/内存占用
└── report.md           方法、结果、代价、限制、复现命令
```

报告以独立 run 为单位给出区间或配对比较，不能把同一次运行中高度相关的 10,000 个周期都当独立重复。展示完整分布、违约和服务损失，不只报告平均数。失败/超时运行应保留并解释；非预先规定的排除必须披露。

### 14.5 QEMU 结果的正确表述

QEMU 时延受到 TCG、宿主调度、WSL2/容器、宿主负载、虚拟时钟和设备模拟影响。固定环境可支持回归和相对比较，但不是硬实时平台证明。功能测试可单独使用确定性时钟/指令设置；使用 `icount` 等选项时应另列结果，不与普通时间模式的物理时延混用。

推荐成果表述：“在给定 host、QEMU 配置和负载下，关键控制任务的 P99 响应/违约率改善，代价为低关键任务降频。”禁止表述为“保证 10 ms 硬截止时间”“真实 NPU 加速若干倍”或“QEMU 观测最大值即真实硬件上界”。

## 15. 风险、降级路线与注意事项

| 风险 | 影响 | 处理与降级 |
| --- | --- | --- |
| 把应用框架当内核 | 工作偏向移植和 UI | 冻结项目边界：StarryOS 内核增量为主体，Semantic 供场景 |
| 重复上游已有能力 | 创新归因不足 | 提交 SHA、文件 diff、强基线与消融对应说明 |
| 混合关键性理论过度承诺 | 准入不等于可调度证明 | v1 限 D=T、单受管 CPU、HI 预留；扩展前独立论证 |
| 上游根域带宽与局部 affinity 不匹配 | 局部 CPU 超售 | 项目层按受管 CPU 校验，仍走底层准入；迁移重新准入 |
| 模式更新部分成功 | 预约和账本失配 | v1 预算不随模式扩大；修改事务串行、失败回滚 |
| 非抢占设备优先级反转 | 关键请求仍长时间阻塞 | 限低最大低关键 job 大小，报告阻塞；不假称支持抢占 |
| ring 并发/复用错误 | 撕裂、UAF、跨进程误读 | 先 SPSC；Acquire/Release；租约引用与确定性边界测试 |
| 锁页/预分配占满内存 | 伤害系统可用性 | 总量和 owner 双配额，启动时预留，不允许无限锁页 |
| 内核锁/IRQ 使用错误 | 死锁或控制延迟 | IRQ 只发布有界事件；工作线程处理；锁序固定、不锁内等待 |
| 宿主/虚拟化噪声 | 改善不可重复 | 固定配置、独立重复、随机顺序、保留全部数据 |
| K230 专用环境缺失 | 开发被 SDK/模型拖延 | 主线只依赖普通 virt；专用模型为增强项 |
| Semantic 大依赖/LLM 不稳定 | 无法按时联调 | 固定 trace 先行；host 保留应用栈；模型调用与内核实验分离 |
| 上游 dev 变化 | 路径/参数漂移 | 固定提交，单独分支验证更新；不在实验中途换底座 |
| 测试 runner/构建缓存误导 | 运行旧二进制 | 保存构建身份与产物哈希；在干净环境复现关键结果 |
| 赛事目标或测试要求变化 | 作品不满足提交门槛 | 第 1 周核对拟参赛届正式规则，建立逐项合规矩阵并持续回归 |

赛事方面，本文件不把前文的历史时间安排、平台选择和开源允许条款当作下一届既定规则。项目具备内核研究价值，但能否参赛、允许的基础工程、目标架构、必测集、提交环境及评分均须以当届正式技术规范为准。若需要 LoongArch，先对同一管理逻辑做第二架构 smoke，再评估平台适配成本。

原型的“高关键控制”只表示资源管理实验中的任务等级，不具备安全认证含义。未来连接真实机器人时，须额外验证时钟、中断延迟、DMA/cache、设备最坏阻塞、驱动超时以及独立硬件急停链路。

## 16. 最终交付清单

- [ ] 源码：保留 upstream、固定 base SHA、项目分支、license/NOTICE 和清晰增量提交。
- [ ] 内核：三项 manager、feature 开关、稳定且有版本号的 UAPI、错误码与权限说明。
- [ ] 运行时：guest 样例、Edge Agent、host bridge、固定任务 trace 与协议说明。
- [ ] 测试：参数/权限/并发/退出/故障覆盖；短 smoke 和独立长测；基线与候选原始日志。
- [ ] 环境：固定容器 digest、工具链、QEMU、rootfs、构建配置、资产来源与校验值。
- [ ] 实验：A/B/C、三项消融、原始 CSV/JSONL、重复运行统计、图表与限制。
- [ ] 报告：动机、总体架构、已有/新增能力、所有权不变量、算法及实现、方法、结果、代价和风险。
- [ ] 演示：一条正常目标移动闭环 trace（可扩展抓取/搬运）、一条过载降级恢复、一条故障/断网保持；可选 K230 证明单列。
- [ ] 复现：新环境按文档完成基线启动、构建、一个测试和完整演示；未完成项显式标注。

答辩应围绕可核查的贡献链条组织：具身负载带来何种竞争 → 上游现有能力尚缺哪层策略 → 本项目修改哪些内核路径 → 哪些实验隔离了新增机制效果 → 为此付出何种资源与服务质量代价。

## 17. 专有名词、缩写与参数速查

本章用于检索；机制解释见第 3、6～9 章。标为“项目自定义”的名称不代表 Linux 或 StarryOS 已有同名类别/API。

### 17.1 系统分层与执行实体

| 名词 | 全称或定义 | 本项目中的位置/注意点 |
| --- | --- | --- |
| host / guest | 主机 / 来宾机器 | host 运行 Linux 与 QEMU，guest 运行 EmbodiedOS |
| QEMU / virt / TCG | 模拟器 / 通用虚拟机器型号 / Tiny Code Generator 执行后端 | 普通 virt 不因此获得真实 NPU，TCG 和 host 调度会影响时延 |
| RISC-V64 | 64 位 RISC-V 目标架构 | 开发基线；实际赛事架构另核对 |
| WSL2 | Windows Subsystem for Linux 2 | Linux 开发与仿真宿主环境之一 |
| Process / Thread | 进程 / 线程 | 进程提供地址空间等资源边界，线程是调度执行实体 |
| Task / Job | 任务 / 一次具体执行 | 周期任务产生多个 job；AI job 是一次计算请求，不与线程身份混同 |
| User Space / Kernel Space | 用户态 / 内核态 | 感知控制算法在用户态，资源约束在内核态 |
| LLM | Large Language Model，大语言模型 | host 上理解任务、全局规划，不逐控制周期参与决策 |
| Agent / Workflow / Skill / Ability | 智能体 / 工作流 / 技能 / 能力执行单元 | Semantic 生态中的业务与执行层次；绑定到 guest 需新增适配 |
| Edge Agent / Bridge | guest 任务代理 / host 桥接程序，项目新增 | 收发目标、观测、输出和反馈，不代替内核授权 |
| MuJoCo | 机器人等物理系统的仿真引擎 | 计算受力、运动和传感器，guest 决定控制输出 |
| Telemetry / Trace | 运行观测数据 / 事件记录 | 关联任务、资源与场景；避免高频打印干扰测量 |

### 17.2 调度与关键性

| 名称 | 含义 | 约束或解释 |
| --- | --- | --- |
| Scheduler | 调度器 | 决定哪个可运行线程取得 CPU |
| EDF | Earliest Deadline First | 最早调度截止时间优先，上游已有 |
| CBS | Constant Bandwidth Server | 执行预算账本、节流与补充机制，上游已有 |
| Fair | 公平调度类 | 按权重等规则分享 CPU，不承诺每次业务期限 |
| `SCHED_DEADLINE` | Deadline 调度策略接口 | 预约参数与权限/准入都需要校验 |
| Criticality / Priority | 关键性 / 优先级 | 前者决定降级保留次序，后者影响当前服务次序 |
| HC / SC | 高关键控制 / 必要实时感知，项目自定义 | 不表示硬实时认证；名称与授权语义由本项目定义 |
| AI / BE | Artificial Intelligence / Best Effort | 可降级计算 / 尽力服务背景任务 |
| LO / HI / RECOVERING | 正常 / 优先保留关键服务 / 恢复中 | HI 不等于 CPU 时钟提高，也不是所有线程自动暂停 |
| Admission Control | 准入控制 | 检查是否还能作出新的资源预约 |
| Affinity | CPU 亲和性 | 允许线程在哪些 CPU 上运行；不等于 IRQ 或内存带宽隔离 |
| IRQ | Interrupt Request，中断请求 | 中断路径只做有界事件发布，复杂管理移到线程上下文 |
| SMP | Symmetric Multiprocessing，对称多处理 | 多 vCPU/多核情形，与单受管 CPU 实验分开 |
| WCET | Worst-Case Execution Time | 最坏情况执行时间上界，不等于估计或已观测最大值 |
| EDF-VD / AMC | EDF with Virtual Deadlines / Adaptive Mixed-Criticality | 文档提及的其他混合关键性方法名称，不代表本项目已实现这些算法 |

### 17.3 内存、共享与同步

| 名称 | 定义 | 容易混淆之处 |
| --- | --- | --- |
| Virtual / Physical Address | 虚拟 / 物理地址 | 某进程指针不是其他进程或设备可直接使用的地址 |
| Backing | 对象实际依赖的文件、页或设备存储 | 句柄关闭不等于所有 backing 引用消失 |
| Page / Page Fault | 页 / 缺页异常 | 首次建映射等也可触发缺页，不必然是程序错误 |
| VMA | Virtual Memory Area | 描述虚拟区域的映射、权限与属性 |
| Resident / Populate / Prefault | 驻留 / 预填充 / 预触碰 | 将部分页面准备工作前移，不证明所有内存访问有时限上界 |
| `memfd_create` / fd | 内存支持匿名文件创建 / 文件描述符 | fd 是进程内对象引用编号，不是页地址 |
| `ftruncate` / `mmap` | 设置长度 / 映射对象 | ftruncate 可扩可缩；映射还需要权限与同步 |
| `MAP_SHARED` / seal | 共享映射 / 对文件的约束 | seal 固定长度不等于禁止写帧数据 |
| `mlock` / `RLIMIT_MEMLOCK` | 锁页 / 锁页资源限额 | 驻留锁不是互斥锁，也不是 DMA pin |
| VFS | Virtual File System，虚拟文件系统层 | 提供文件/设备等统一抽象，新增映射文件需遵循其生命周期 |
| Ring Buffer / SPSC | 环形缓冲区 / Single Producer Single Consumer | 有限槽位；多生产者/消费者需要额外协议 |
| Payload / Metadata | 有效载荷 / 元数据 | 图像像素与长度、序号、时间戳分别管理 |
| Atomic / Acquire / Release / Relaxed | 原子操作及内存序 | 发布/观察关系保证并发可见性，但不赋予覆盖在读槽的权利 |
| Lease / In-flight Reference | 租约 / 在途引用 | 异步使用结束前保留对象和槽所有权 |
| Owner / Handle / Generation | 拥有者 / 句柄 / 代次 | 防止权限串用和编号重用误关联 |
| UAF | Use After Free，释放后使用 | 等在途任务停止、最后映射释放后才能销毁 backing |
| CRC | Cyclic Redundancy Check，循环冗余校验 | 测试内容一致性；不能代替边界与权限检查 |
| OOM | Out Of Memory，内存不足 | 需保留失败记录，不能隐藏或当作测试通过 |

### 17.4 计算设备与请求状态

| 名称 | 定义与作用 |
| --- | --- |
| CPU / GPU / NPU | 通用中央处理器 / Graphics Processing Unit / Neural Processing Unit |
| KPU / NNCase | 本文 K230 加速器 / 模型编译与运行工具链；不代表通用 virt 上已有真实设备 |
| Tensor / Backend | 模型多维数据 / 实际执行实现，如软件 CPU 或 KPU |
| DMA | Direct Memory Access，设备直接访问内存 |
| DMA-BUF / DMA Heap | 设备缓冲共享框架 / 相应分配接口 |
| IOMMU | Input-Output Memory Management Unit，设备地址映射管理单元 |
| MMIO | Memory-Mapped I/O，通过映射地址访问设备寄存器；不当成普通共享 RAM |
| Cache Maintenance / Fence | CPU/设备缓存维护 / 表示相关设备操作完成的同步对象 |
| FIFO | First In, First Out，请求先来先服务；本处不等于线程 `SCHED_FIFO` |
| Preemption / Non-preemptive | 抢占 / 非抢占；能否中断运行中的 job 由后端真实能力决定 |
| Starvation | 饥饿，请求长期得不到服务；LO 下的公平策略不能突破关键预留 |
| Timeout / Cancel / Completion | 等待或期限超时 / 请求取消 / 实际执行完成；三者是不同事件 |
| Epoch | 执行设备或实例的代次，用于识别复位前的迟到事件 |
| Idempotence / Rollback | 幂等 / 回滚；重复操作不产生额外执行，中途失败撤销本次资源占用 |

### 17.5 接口、单位与参数变量

| 参数或名称 | 含义 | 使用位置 |
| --- | --- | --- |
| ABI / UAPI / ioctl | Application Binary Interface / User-space API / Input-Output Control | 用户态和内核之间的数据布局与控制请求 |
| `u32` / `u64` | 32 / 64 位无符号整数 | UAPI 用固定宽度；`uint32_t/uint64_t` 为对应 C 类型 |
| `repr(C)` / offset / align | C 兼容布局 / 字段偏移 / 对齐 | 仍需跨语言静态断言，不能只凭注解认定 ABI 正确 |
| `abi_version` / `struct_size` | 接口版本 / 结构体字节长度 | 拒绝未知版本、太小结构体等输入 |
| `flags` / `reserved0` | 功能位 / 保留字段 | v1 的未知标志和非零保留字段按约定拒绝 |
| `τ_i` / `class` / `cpu` | 第 i 个任务 / 类别 / 受管 CPU 编号 | 调度画像 |
| `C_LO` / `C_HI` | 正常消耗阈值 / 较大预约预算 | 首版底层始终按 C_HI 预约 |
| `D` / `T` | 相对截止时间 / 周期 | 首版 D=T，0<C_LO<=C_HI<=D |
| `U_i` / `U_cap` / `Σ` | 单任务预约比例 C/T / 项目容量上限 / 求和 | 不是 CPU 实测利用率或完整可调度证明 |
| `K` | 连续健康窗口数量 | 恢复前条件，例 K=100 |
| `r_k` / `s_k` / `f_k` | 计划释放 / 实际开始 / 完成时刻 | 统计第 k 次执行 |
| `R` / `J` | 响应时间 f-r / 启动延迟 s-r | 与实际 CPU 执行消耗分开 |
| `N` / `p` / `c` | 环容量 / 生产发布序号 / 消费释放序号 | v1 N 为 2 的幂；p-c 为未释放槽位数 |
| `frame_size` / `data_len` / `sequence` | 槽/帧容量 / 实际有效长度 / 顺序编号 | 长度必须校验，不能信任共享页中的任意值 |
| `job_id` / `model_id` / `backend_id` | 请求 / 白名单模型或操作 / 执行后端编号 | 不是任意内核指针或任意模型路径 |
| `absolute_deadline_ns` | 本地时钟域中的绝对截止时刻 | 与任务画像中的相对 D 区分 |
| `estimated_runtime_ns` | 预计执行时间提示 | 不等于可信 WCET |
| `owner_generation` / `input_buffer` / `output_buffer` | 拥有者代次 / 输入句柄 / 输出句柄 | 权限、编号重用和在途引用管理 |
| ns / ms / s / Hz | 纳秒 / 毫秒 / 秒 / 每秒次数 | 1 ms=10^6 ns；100 Hz 的周期为 10 ms |
| B / MB / MiB / FPS | 字节 / 10^6 B / 2^20 B / 每秒帧数 | 921,600 B≈0.879 MiB；30 FPS 不等于 30 次控制循环 |

### 17.6 指标、实验与多义词辨析

| 名称 | 含义 | 解读限制 |
| --- | --- | --- |
| P50/P95/P99/P99.9 | 样本分位数 | 反映分布位置，不是未来每次的保证 |
| Deadline Miss | 错过截止时间 | 与超过 C_LO、等待超时和 CBS 节流分开记录 |
| Throughput / Latency | 吞吐量 / 延迟 | 完成数量多不代表每个请求及时 |
| AoI | Age of Information，信息年龄 | 使用时刻减采样时刻，跨时钟先转换 |
| Monotonic Clock | 单调时钟 | 用于间隔/期限；host 和 guest 不直接相减 |
| TTL / SLA | Time To Live，消息有效期 / Service-Level Agreement，服务目标约定 | 跨边界有效期和全链路服务目标不等于内核 CPU 预算 |
| Baseline / Ablation | 基线 / 消融 | 与已有能力匹配资源，并单项关闭新增机制以归因 |
| A/B/C、C-S/C-M/C-A | 实验组编号 | 实验组 C 不是预算 C；后缀分别表示关闭调度模式、受管内存或关键性仲裁 |
| Runtime（三种语境） | 执行预算 / 模型运行时 / 仿真服务 | `runtime_hi_ns`、NNCase Runtime、MuJoCo Runtime 不可互换 |
| Lock（三种语境） | 互斥/自旋锁 / 内存驻留锁 / 资源授权或业务占用 | mlock 不禁止并发写，持 spinlock 时不能阻塞等待 |

## 18. 参考源码与资料

以下 TGOSKits 链接固定于核对时 dev HEAD；Semantic 链接固定于核对时 main HEAD。路径清单是静态源码证据，实际运行状态应由实施过程补充日志。

| 编号 | 资料 |
| --- | --- |
| T01 | [TGOSKits 中文 README][T01] |
| T02–T05 | [策略定义][T02] · [CBS 状态][T03] · [带宽准入][T04] · [Deadline 队列][T05] |
| T06–T09 | [线程控制][T06] · [Starry 调度适配][T07] · [调度 syscall][T08] · [调度 ABI][T09] |
| T10–T14 | [共享后端][T10] · [memfd][T11] · [mmap/锁页/预填充][T12] · [DMA-BUF][T13] · [DMA Heap][T14] |
| T15–T18 | [KPU 驱动][T15] · [KPU 设备][T16] · [devfs 注册][T17] · [设备接口][T18] |
| T19–T24 | [聚合 CMake][T19] · [用例发现][T20] · [VM 工具][T21] · [工具链][T22] · [Starry 快速开始][T23] · [测试参数][T24] |
| T25–T30 | [K230 runtime 说明][T25] · [CMake 示例][T26] · [build wrapper][T27] · [QEMU 配置][T28] · [guest runner][T29] · [命令索引][T30] |
| T31–T34 | [内核模块入口][T31] · [线程退出实现][T32] · [运行时计账][T33] · [测试基础说明][T34] |
| S01–S06 | [Semantic README][S01] · [go.mod][S02] · [Worker Supervisor][S03] · [Skill Runtime][S04] · [Simulation Client][S05] · [MuJoCo 配置][S06] |
| S07–S09 | [动作 Runner][S07] · [AbilityFramework 客户端][S08] · [仿真命令与状态结构][S09] |
| Q01 | [QEMU RISC-V virt 官方说明][Q01]（滚动文档，需与实际 QEMU 版本对应） |
| G01–G04 | [Deadline 通用机制][G01] · [环形缓冲区][G02] · [memfd 手册][G03] · [mlock 手册][G04]（通用概念参考，不代表 StarryOS 完全等同行为） |

[T01]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/README_CN.md
[T02]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/components/ax-task/src/sched/policy.rs
[T03]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/components/ax-task/src/sched/policy/deadline.rs
[T04]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/components/ax-task/src/sched/algorithm/admission.rs
[T05]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/components/ax-task/src/sched/algorithm/queue/deadline.rs
[T06]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/components/ax-task/src/thread/handle/control.rs
[T07]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/kernel/src/task/scheduler_task.rs
[T08]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/kernel/src/syscall/task/schedule.rs
[T09]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/kernel/src/syscall/task/schedule_abi.rs
[T10]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/kernel/src/mm/aspace/backend/shared.rs
[T11]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/kernel/src/file/memfd.rs
[T12]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/kernel/src/syscall/mm/mmap.rs
[T13]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/kernel/src/file/dmabuf.rs
[T14]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/kernel/src/pseudofs/dev/dmaheap.rs
[T15]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/drivers/npu/k230-kpu/src/lib.rs
[T16]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/kernel/src/pseudofs/dev/kpu.rs
[T17]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/kernel/src/pseudofs/dev/mod.rs
[T18]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/kernel/src/pseudofs/device.rs
[T19]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/test-suit/starryos/qemu/system/CMakeLists.txt
[T20]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/scripts/axbuild/src/test/normal/starry/qemu_discovery.rs
[T21]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/vm/src/lib.rs
[T22]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/rust-toolchain.toml
[T23]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/docs/docs/quickstart/starryos.md
[T24]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/scripts/axbuild/src/test/normal/starry/args.rs
[T25]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/docs/docs/runtime/k230-kpu-nncase-runtime.md
[T26]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/test-suit/starryos/qemu/system/test-concurrent-mmap/CMakeLists.txt
[T27]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/test-suit/starryos/qemu/build-riscv64gc-unknown-none-elf.toml
[T28]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/test-suit/starryos/qemu/system/qemu-riscv64.toml
[T29]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/test-suit/starryos/qemu/system/common/starry_system_test_runner.c
[T30]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/docs/docs/build/commands.md
[T31]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/kernel/src/root.rs
[T32]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/os/StarryOS/kernel/src/task/ops.rs
[T33]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/components/ax-task/src/thread/handle/runtime_accounting.rs
[T34]: https://github.com/rcore-os/tgoskits/blob/3686ff71f00072fdf13edc3785c06a790899d47b/docs/docs/build/starry/test.md
[S01]: https://github.com/insightos-community/Semantic-Framework/blob/6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7/README.md
[S02]: https://github.com/insightos-community/Semantic-Framework/blob/6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7/go.mod
[S03]: https://github.com/insightos-community/Semantic-Framework/blob/6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7/internal/pilot/supervisor.go
[S04]: https://github.com/insightos-community/Semantic-Framework/blob/6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7/internal/pilot/runtime.go
[S05]: https://github.com/insightos-community/Semantic-Framework/blob/6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7/internal/simulation/client.go
[S06]: https://github.com/insightos-community/Semantic-Framework/blob/6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7/configs/runtimes.d/native-mujoco.yaml
[S07]: https://github.com/insightos-community/Semantic-Framework/blob/6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7/internal/pilot/runner.go
[S08]: https://github.com/insightos-community/Semantic-Framework/blob/6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7/internal/pilot/abilityframework.go
[S09]: https://github.com/insightos-community/Semantic-Framework/blob/6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7/internal/simulation/types.go
[Q01]: https://www.qemu.org/docs/master/system/riscv/virt.html
[G01]: https://docs.kernel.org/scheduler/sched-deadline.html
[G02]: https://docs.kernel.org/core-api/circular-buffers.html
[G03]: https://man7.org/linux/man-pages/man2/memfd_create.2.html
[G04]: https://man7.org/linux/man-pages/man2/mlock.2.html
