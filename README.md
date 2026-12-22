# EmbodiedOS-Sim · 基于 StarryOS 的自然语言机器人搬运应用

2026 年全国大学生计算机系统能力大赛 · 操作系统设计赛 · 华东区域赛 · OS 应用开发赛道

[设计文档 V6.7](docs/设计文档.md) · [增量贡献](#增量贡献) · [六组实验对照](#六组实验对照) · [离线核验](#离线核验) · [构建与运行](#构建与运行) · [过程性资料](docs/过程性资料/README.md)

> 把 A 托盘上的蓝色大周转箱搬到 B 托盘第一行第一列空槽，按步骤执行并报告结果。

用户在 Studio 里输入这句话，确认搬运计划后，R1 Pro 双臂机器人依次完成**空载导航、抓箱、携箱导航和放箱**。两次导航都可能返回“已到达”，第二次还要确认机器人一路拿着同一个箱子。放箱后，系统还要核对夹爪是否松开、箱体是否在目标格内放稳。

我们将 **InsightOS Semantic 具身智能应用平台移植到国产开源操作系统 StarryOS**，让客户机负责从计划审批、技能调度到双臂关节求解的执行过程。为提高多步任务的效率与可靠性，我们改进了技能交接和双臂求解，并在内核中优化控制线程调度、图像缓冲和计算资源分配，让感知与计算从不同的核开始执行。项目在 MuJoCo 仓储场景中验证，实机性能仍待测试。

**满载实测。** 固定执行四步搬运时，单核 StarryOS Fair 和双核 v236 均严格通过 10/10 箱，整箱耗时中位数从 **523.87 秒降至 236.21 秒**。改用自然语言连续安排两箱时，整对通过数从 **4/5 降至 3/5**。任务执行更快，计划中的目标引用和异常恢复后的任务接续仍会影响连续交付。

## 提交材料

| 查阅内容 | 入口 |
| --- | --- |
| 应用设计与实现 | [需求与验收](docs/设计文档.md#ch1) · [总体架构](docs/设计文档.md#ch3) · [九个模块](docs/设计文档.md#ch4) · [同类应用对比](docs/设计文档.md#ch8) |
| 项目源码 | [StarryOS 源码树](source/tgoskits/) · [v236 内核差异](experiments/starry-v236/kernel236/src/) · [客户机装配与适配](platform/guest/) · [Semantic 源码](platform/semantic/) |
| 正式实验 | [实验设计](docs/设计文档.md#ch5) · [实验记录](docs/过程性资料/实验记录/README.md) · [数据与逐轮索引](docs/过程性资料/实验数据/README.md) · [v236 锁版与复核](experiments/starry-v236/README.md) |
| 开发历程 | [开发阶段](docs/设计文档.md#ch7) · [问题与解决记录](docs/过程性资料/开发记录/问题与解决记录.md) · [线上仓库提交记录](docs/过程性资料/线上仓库提交记录.md) · [主线提交历史](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commits/main/) |

## 基础版本

| 组件 | 采用版本 | 原有能力 |
| --- | --- | --- |
| [TGOSKits](https://github.com/rcore-os/tgoskits/tree/3686ff71f00072fdf13edc3785c06a790899d47b) | `dev` 分支 `3686ff71f` | StarryOS、ArceOS 组件、进程与网络服务、EDF/CBS 调度 |
| [InsightOS Semantic](https://github.com/insightos-community/Semantic-Framework/tree/7e484225d37ca33651cb48f9789e81b13d32c1f4) | 发行版 `0.1.4`，框架 `7e484225d` | Studio、Server、Pilot、计划审批与工作流 |
| [AbilityFramework](https://github.com/insightos-community/AbilityFramework/tree/d2dfd22410437f7fdbf72f247847e8fcab420ed9) 与 [R1 Pro 机器人包](https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json) | `r1pro-mujoco-0.5.0-dev`，CPython 3.13 | SDK、七类基础能力以及导航、抓取和放置技能 |
| [MuJoCo](https://github.com/google-deepmind/mujoco/tree/3.4.0) | `3.4.0`，仿真插件 `0.4.0-dev` | 关节运动、物体接触、相机图像与箱体位姿 |
| DeepSeek | 正式实验使用 DeepSeek Flash | 根据指令、场景和可用技能生成计划，目标含糊时请求澄清 |

[上游冻结记录](source/UPSTREAM_COMMIT.txt)和[平台版本清单](platform/guest/bundle.lock)标明移植起点。双核正式版 v236 在仓库的 `source/tgoskits` 上替换了 [8 个内核源码文件](experiments/starry-v236/version.json)，复现实验时需核对实际加载的内核。

## 一条指令如何变成机器人动作

[![系统架构。StarryOS 客户机执行任务和机器人能力，Ubuntu 宿主运行仿真，DeepSeek 在云端推理。](docs/figures/ch3-architecture.svg)](docs/figures/ch3-architecture.svg)

1. **生成并确认计划。** 浏览器中的 Studio 经客户机内的网关把指令发给 Semantic Server。Server 调用云端 DeepSeek，结合场景生成候选计划。用户核对机器人、箱体和目标格，批准当前修订版。
2. **调度技能。** StarryOS 客户机里的 Semantic Pilot 通过 `/ws/pilot` 领取步骤，调用 Robot Skills。技能按能力清单选定 AbilityFramework 实例，提交任务并用原 `task_id` 查询进度。
3. **求解并执行动作。** 能力进程在客户机里处理图像、规划路径，R1 Pro SDK 求解关节目标并向宿主机发送命令。Ubuntu 上的 MuJoCo 负责物理仿真和相机渲染，宿主还承担部分控制补偿。
4. **核对结果。** 平台按场景代次和箱体标识关联执行记录与物理观测。独立验收同时检查四步终态、举升、持箱、释放、稳定时间和落点。

以[满载连续搬运第 5 对的第 2 箱](docs/figures/ch3-workflow.svg)为例，从提交指令算起，**13.66 秒**出现首份计划，**39.09 秒**观测到底盘首次移动，**279.79 秒**完成整箱搬运，落点偏差 **1.57 毫米**。这是[单箱记录](docs/过程性资料/实验数据/B5_满载自然语言_38箱逐次记录.csv)，下文按组统计。

## 增量贡献

以下四类工作对应[设计文档第 2 章](docs/设计文档.md#ch2)的表 2-2 至表 2-5。

### 实验环境优化

- [镜像装配程序](platform/guest/prepare.py)按版本清单安装平台、Python 和机器人包。[启动脚本](platform/guest/init.sh)注册宿主仿真服务，重启后核查场景实例、Pilot 心跳与能力绑定。
- [启动器](scripts/democtl.sh)支持 TCG 或 KVM。实验另核对实际加速方式、虚拟处理器、内存和求解预算。[双核版启动记录](docs/过程性资料/实验数据/B2_双核10箱启动条件.csv)保留每轮使用的环境。

### 测试优化

- [实验脚本](scripts/bench/)分别从自然语言、固定四步和独立能力调用进入同一场景，定位耗时发生在计划生成、技能交接还是动作执行。
- [逐箱验收](build/bench/D2-hwaccel-verification/pairs.py)和[接触与稳定性检查](build/bench/D2-hwaccel-verification/settling.py)把任务回执与物理轨迹对齐。举升至少 80 毫米，举升后双爪持续接触至少 1 秒，释放后稳定至少 1 秒，箱心与目标格中心的水平误差不超过 5 毫米。
- [并发测试](scripts/bench/exp_d_mixed_concurrency.py)分别统计单个请求和整轮是否按期。[负载核对](build/bench/D2-hwaccel-verification/with_load.py)检查干扰是否覆盖前台动作，保留证据不足和未通过的原始试次。

### 平台桥接优化

| 运行中遇到的问题 | 改动与实现 |
| --- | --- |
| 服务可访问时，机器人可能仍未就绪 | [修复能力框架启动等待](platform/guest/patches/ability/ability-framework-startup.patch)，[按机器人包的就绪时限等待](platform/guest/patches/server/managed-startup-budget.patch)，再核对七类能力和三种技能。 |
| 查询超时时，原动作可能仍在执行 | [Pilot 保留原任务号](platform/guest/patches/pilot/task-status-retry.patch)，对可恢复的状态读取错误最多重试两次，避免重复下发动作。 |
| 上一步已完成，代理还在清理执行记录 | [可选交接补丁](platform/guest/patches/server/robot-skill-handoff.patch)保留任务占用，等待机器人空闲、旧执行号清空且能力框架就绪。装配时用 `EMBODIED_GUEST_WAIT_ROBOT_READY=1` 启用。 |
| 首次加载模型和双臂连续求解耗时较长 | 规划器[只解析碰撞几何](platform/guest/patches/ability/collision-only-kinematics.patch)，双臂求解器[复用上一条路点的解](platform/guest/patches/ability/bilateral-waypoint-step.patch)，根据关节限位和残差决定是否接受更新。 |

### 内核优化

应用通过 StarryOS 的文件、进程和套接字接口运行。受管能力进程还通过 [libembodied](source/tgoskits/apps/starry/embodied-runtime/libembodied/) 和 [`/dev/embodied`](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/pseudofs/dev/embodied.rs) 请求资源与动作许可。[附录 D](docs/设计文档.md#d5)按层列出 279 条接口记录，其中内核设备类 28 条，包含 `read`、`ioctl`、`mmap` 三种操作和 [25 条设备命令](source/tgoskits/apps/starry/embodied-runtime/libembodied/include/embodied_uapi.h)。

| 三项性能优化 | 内核如何处理 | 运行证据 |
| --- | --- | --- |
| [线程调度与周期管理](docs/设计文档.md#i1) | [准入](source/tgoskits/os/StarryOS/kernel/src/embodied/sched/admission.rs)要求各受管线程的保证预算与周期之比合计不超过 70%。[计时模块](source/tgoskits/os/StarryOS/kernel/src/embodied/sched/accounting.rs)分别记录墙钟和 CPU 时间。采样有效时，墙钟超过高预算且 CPU 用时达到高预算的 80% 才判过载。 | 满载导航中，`FollowRoute` 的 20 组登记与注销逐一对应。 |
| [缓冲区与计算资源管理](docs/设计文档.md#i2) | [缓冲池](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/embodied/buffer/pool.rs)核对编号和代次，防止槽位复用后读错图像。[软件作业队列](source/tgoskits/os/StarryOS/kernel/src/embodied/accel/queue.rs)按关键级、截止期和提交顺序分配执行槽，求解仍在用户态运行。 | 满载固定搬运期间，205 次后台规划拒绝均发生在过载保护窗口内。 |
| [感知与计算的双核协同](docs/设计文档.md#i3) | [调度适配层](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/embodied/sched/apply.rs)只为原本可用两颗核的 Fair 线程选择起始核。采集优先从 0 号核开始，计算优先从 1 号核开始，迁移后恢复原允许范围。 | 满载采集 30 次，18 次已在目标核，12 次迁移后均恢复原允许范围。 |

**过载保护与恢复。** [模式管理器](source/tgoskits/os/StarryOS/kernel/src/embodied/manager.rs)在控制线程过载时限制后台规划，把缓冲配额降至 50%。进入恢复阶段后，配额先升至 75%，连续观察通过后再恢复全额。

**动作下发前的安全检查。** [能力进程](platform/guest/managed_gate.py)通过 `VISION_FRAME_CHECK` 提交定位所用帧的代次、序号和采集区间。内核核对图像身份，并检查帧龄是否超过 1.5 秒，未获许可时应用暂缓动作并重新观测。[内核架构图](docs/figures/ch3-kernel.svg) · [三项优化与动作许可的运行证据](docs/设计文档.md#contributions)

## 六组实验对照

S4 强干扰同时施加 CPU 竞争、缓冲压力、后台规划和网页请求。下表取自[设计文档表 6-1a](docs/设计文档.md#ch6)。固定四步跳过语言规划。自然语言连续搬运从原句开始，每组计划 5 对、共 10 个箱位。表中用时和水平误差均取固定四步实验中**严格通过箱的中位数**，Linux 组的两项数值只覆盖通过的 6 箱。

| 部署配置 | 固定四步通过 | 固定四步用时（秒） | 水平误差（毫米） | 自然语言通过 / 已提交 | 双箱整对通过 | 并发请求按期 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 原生 Linux | 6/10 | 143.53 | 1.428 | 8/10 | 3/5 | 90/90 |
| StarryOS Fair | 10/10 | 523.87 | 2.422 | 8/10 | 4/5 | 77/90 |
| 调度组 | 9/10 | 529.78 | 2.381 | 7/10 | 3/5 | 84/90 |
| 资源组 | 7/10 | 558.48 | 1.490 | 8/9 | 4/5 | 55/90 |
| 单核联合组 | 6/10 | 423.67 | 1.904 | 5/8 | 2/5 | 54/90 |
| **双核联合组 v236** | **10/10** | **236.21** | **1.326** | **7/9** | **3/5** | **89/90** |

**固定四步的时间省在哪里？** 对比[两组均通过的 20 箱记录](docs/过程性资料/实验数据/B2_满载固定搬运_20箱逐轮记录.csv)，v236 相对 Fair 的整箱耗时中位数缩短 **54.91%**，落点误差中位数降低 **45.26%**。另按每组十箱的算术平均值计算，抓取和放置合计占整箱平均耗时差的 **76.5%**。两组同时改变了核数、内核策略、应用执行路径和宿主补偿，数据反映整套部署的差异。[分步复算方法](docs/设计文档.md#b) · [核心结果图](docs/设计文档.md#performance)

**连续双箱为什么只通过三对？** 第 3 对第一箱重新观测后已放稳，但原作业终态未通过核验，第二箱没有提交。第 4 对第一箱的首份计划缺少可核对的目标槽引用，第二箱仍通过。v236 因此在实际提交的 9 箱中通过 7 箱，按全部计划箱位计算为 **7/10**。[逐次记录](docs/过程性资料/实验数据/B5_满载自然语言_38箱逐次记录.csv) · [失败原因分析](docs/设计文档.md#ch9)

### 双核 v236 的七项验收

| 验收项目 | 实测结果 | 对照目标与待解决问题 |
| --- | --- | --- |
| 自然语言搬运 | 空闲 5/5 对，满载 3/5 对。满载平均连续完成 7.2 步 | 计划箱位通过率 70%，低于 90% 目标，连续步数低于 7.5 步目标。 |
| 固定四步搬运 | 空闲、满载各 10/10 箱，满载最大落点误差 1.614 毫米 | 达到本批固定输入的完成率、子目标和落点要求。 |
| 基础能力与独立导航 | 满载能力调用 196/210 次严格通过，导航到达 10/10 次 | 14 次调用缺少完整的压力或来源记录。首动和全程耗时的退化比均超过目标。 |
| 视觉时效 | 空闲和满载合计，用户态与内核检查各拦截 20/20 次过期输入，底盘位移 P99 均为 0 毫米 | 正常取帧仍需改善采样和时钟对齐。 |
| 并发响应 | 满载 89/90 个请求、29/30 轮按期，规划 30/30 次按期 | 末轮状态读取耗时 815.90 毫秒，超过 500 毫秒时限。 |
| 运动控制 | 底盘到达 10/10 轮，腕关节回位 30/30 轮 | 105 次底盘反馈均超过 20 毫秒。计入负载要求后，腕部满载严格通过 1/30 轮。 |
| 停止与恢复 | 空载急停 8/10，携物急停 7/10，断线重连 9/10，含糊指令澄清 10/10 | 仍有滑移超限、额外停止命令和离线事件核对失败。 |

[验收条件](docs/设计文档.md#ch1) · [六组 38 个工况](docs/过程性资料/实验数据/正式实验-38工况六组对照.csv) · [443 项指标明细](docs/过程性资料/实验数据/正式实验-443项指标六组明细.csv) · [56 条未通过记录](docs/过程性资料/实验数据/56项未通过判定.csv)

## 离线核验

在完整仓库根目录使用 Python 3.8 或更高版本。以下脚本只用标准库读取发布资料，无需启动仿真或配置模型密钥。核验按文件原始字节计算摘要。Windows 用户新克隆时可用 `git clone -c core.autocrlf=false https://github.com/ABYTH-hmb/EmbodiedOS-Sim.git` 保留换行符。

~~~bash
# 双核 v236 的源码、正式回执、结果表和失败记录
python3 -B experiments/starry-v236/verify_final.py

# 原生 Linux 与四组单核 StarryOS 的归档
python3 -B scripts/bench/verify_published_d2.py
~~~

第一条通过时输出 `Final v236 verified`，第二条输出 `D2 archive verified`。v236 的 [267 份执行回执](docs/过程性资料/实验数据/执行记录与日志索引.csv)对应 [705 条判定](docs/过程性资料/实验数据/正式实验-705项判定索引.csv)，其中 649 条通过、56 条未通过、计划内缺测 0 条。判定单位包括单次调用、并发轮次和双箱任务，计算搬运成功率时应使用对应工况的分母。分步复算见[附录 B](docs/设计文档.md#b)。

## 构建与运行

### 用已有镜像测试 Studio

准备支持 KVM 的 Linux 宿主机、QEMU、可访问的 MuJoCo 场景服务、已装配的 StarryOS 客户机镜像和模型凭据。仓库提供[发行包清单](platform/guest/bundle.lock)、[配置样例](platform/guest/config.env.example)和[装配步骤](docs/设计文档.md#a)，不含可启动磁盘和运行密钥。

在仓库根目录启动一次性测试实例。`start-test` 使用已准备好的内核与磁盘快照。

~~~bash
export EMBODIED_QEMU_ACCEL=kvm
bash scripts/democtl.sh start-test
bash scripts/democtl.sh status
~~~

1. 等待 `status` 输出 `HTTP ready`，在宿主机打开输出的地址，默认是 [http://127.0.0.1:3000/](http://127.0.0.1:3000/)。可在启动前用 `EMBODIED_STUDIO_PORT` 指定其他宿主端口。
2. 在 Studio 确认场景可见、Pilot 在线、机器人空闲，A 托盘有蓝箱且 B 托盘目标格为空。输入页首指令，核对箱体、目标格和计划后审批。
3. 查看四步执行记录，确认夹爪已释放、箱体在目标格放稳。若页面可打开但场景未就绪，先检查 `SIM_BASE_URL`、场景实例与代理心跳。参见[通信配置](docs/设计文档.md#d1)和[异常排查](docs/设计文档.md#d4)。
4. 用 `bash scripts/democtl.sh logs` 查看串口日志。测试结束后执行 `bash scripts/democtl.sh stop`。

### 构建双核 v236 内核

`democtl.sh prepare` 默认从 `source/tgoskits` 构建单核客户机。复现双核 v236 需要导出包含锁版改动的源码树，并将构建出的内核部署到匹配的镜像。仅将核数改为 2 无法复现这批实验。

以下命令在 Linux 仓库根目录执行。准备 Git、[指定 Rust 工具链](source/tgoskits/rust-toolchain.toml)、x86_64-linux-musl 工具和已缓存的离线依赖。导出目录须位于仓库外且尚不存在。

~~~bash
python3 -B experiments/starry-v236/verify.py --export-kernel "$HOME/starry-v236-kernel" &&
(
  cd "$HOME/starry-v236-kernel" || exit 1
  export PATH="$HOME/.cargo/bin:$HOME/local/bin:$PATH"
  export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=3 MALLOC_ARENA_MAX=2
  export FEATURES=starry-kernel/embodied
  cargo xtask starry build --preset qemu-x86_64 --smp 2
)
~~~

按[正式实验说明](experiments/starry-v236/README.md)核对内核摘要、KVM、2 vCPU、4 GiB 内存、3 秒单次求解上限、宿主控制补偿和场景参数。完整复跑还需匹配的服务与测试负载。

## 后续工作

- 核对首份计划里的目标格，重新观测后将恢复动作的回执关联到原作业，减少连续双箱中断。
- 分开测量控制线程等待、读取命令与写回反馈的时间，排查底盘反馈超时和携箱急停滑移。
- 固定核数、用户态程序和宿主控制配置，分别开关三项优化，测量各自对时延与任务成功率的影响。详见[后续实验设计](docs/设计文档.md#ch10)。

## 开源协议

本仓库保留 [TGOSKits 的 Apache-2.0 许可证](source/tgoskits/LICENSE)、[Semantic 许可证](platform/semantic/LICENSE)及其[适用范围](platform/semantic/LICENSE_SCOPE.md)。其他组件、模型和场景资源遵循各自许可。仓库根目录未另行声明统一许可证。

## AI 使用

团队使用 Codex 辅助代码阅读、调试和实验资料整理，依据提交历史、执行日志和物理轨迹复核结果。应用运行时，DeepSeek Flash 生成候选计划，由用户或实验程序审批，Pilot 调度执行。详见 [AI 使用说明](docs/过程性资料/开发记录/AI使用说明.md)。
