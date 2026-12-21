# EmbodiedOS-Sim · 基于 StarryOS 的自然语言机器人搬运系统

> 在 Studio 里输入“把 A 托盘上的蓝色大周转箱搬到 B 托盘第一行第一列空槽”，审批计划后，由 StarryOS 调度双臂机器人在 MuJoCo 中完成搬运。

2026 年全国大学生计算机系统能力大赛 · 操作系统设计赛 · 华东区域赛 · OS 应用开发赛道

| 项目 | 内容 |
| --- | --- |
| 应用场景 | R1 Pro 双臂机器人在 A、B 托盘间搬运周转箱 |
| 目标平台 | x86_64 StarryOS · QEMU/KVM · 2 个虚拟 CPU · 4 GiB 内存 |
| 正式实验版本 | [双核 v236](experiments/starry-v236/README.md) · 2026 年 12 月 21 日归档 |
| 开发记录 | [hmb、lcr、xmj 的分支协作与提交记录](docs/过程性资料/线上仓库提交记录.md) |

我们将 InsightOS Semantic 的网页网关、语义服务、Pilot、技能和能力进程移入 StarryOS 用户态，并通过 `/dev/embodied` 接入内核的线程调度、图像缓冲和作业仲裁。DeepSeek Flash 在云端生成候选计划，Linux 宿主运行 MuJoCo，提供相机图像、关节反馈和箱体位姿。[运行架构图](docs/过程性资料/实验记录/04_六组对照/v236正式实验运行边界.md)展示了各端的分工。

在满载固定四步搬运中，单核 StarryOS 对照组和双核 v236 均完成 **10/10 箱**，整箱中位用时从 **523.87 秒降至 236.21 秒**。自然语言连续搬运两箱时，整对通过数从 **4/5 降至 3/5**。两项试验分别考察动作执行效率和连续接单的可靠性。

## 提交材料

| 材料 | 入口 |
| --- | --- |
| 设计文档 | [应用设计与实现 V6.2](docs/设计文档.md) · [系统架构](docs/设计文档.md#ch3) · [同类项目对比](docs/设计文档.md#ch8) |
| 项目源代码 | [StarryOS 基线](source/tgoskits/) · [双核内核改动](experiments/starry-v236/kernel236/src/) · [平台移植](platform/guest/) · [实验脚本](scripts/bench/) |
| 正式实验 | [实验记录](docs/过程性资料/实验记录/README.md) · [实验数据](docs/过程性资料/实验数据/README.md) · [六组对照报告](docs/过程性资料/实验记录/04_六组对照/StarryOS双核v236_正式实验与六组对比报告.md) |
| 过程性资料 | [开发历程](docs/过程性资料/README.md) · [问题与解决记录](docs/过程性资料/开发记录/问题与解决记录.md) · [完整提交历史](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commits/main/) |

设计文档 V6.2 引用的是 [12 月 16 日的五组实验](experiments/d2-history/README.md)。12 月 21 日的六组对照在原五组基础上增加了双核 v236，保留最初的单核联合版作为参照。下文采用这批正式实验的结果。

## 基础版本

| 组件 | 上游与版本 | 在项目中的作用 |
| --- | --- | --- |
| 操作系统 | [rcore-os/tgoskits](https://github.com/rcore-os/tgoskits/tree/3686ff71f00072fdf13edc3785c06a790899d47b) · `dev` 分支 `3686ff71f` | 提供 StarryOS、ArceOS 组件及 EDF/CBS 调度机制 |
| 自然语言应用 | [InsightOS Semantic Framework](https://github.com/insightos-community/Semantic-Framework/tree/7e484225d37ca33651cb48f9789e81b13d32c1f4) · `0.1.4` · `7e484225d` | 提供 Studio、Server、Pilot 和工作流执行框架 |
| 机器人能力 | [AbilityFramework](https://github.com/insightos-community/AbilityFramework/tree/d2dfd22410437f7fdbf72f247847e8fcab420ed9) · [R1 Pro 机器人包](https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json) `r1pro-mujoco-0.5.0-dev` | 提供机器人 SDK、七类能力与导航、抓取、放置技能 |
| 物理仿真 | [MuJoCo](https://github.com/google-deepmind/mujoco) `3.4.0` · 仿真插件 `0.4.0-dev` | 模拟关节运动、夹爪接触、相机观测和箱体落点 |

[内核上游记录](source/UPSTREAM_COMMIT.txt)和[平台版本清单](platform/guest/bundle.lock)给出基础版本。[v236 版本清单](experiments/starry-v236/version.json)列出实跑内核相对仓库基线替换的 8 个源码文件。

## 完成情况

| 阶段 | 状态 | 验收依据 |
| --- | --- | --- |
| 移植具身应用平台 | 已完成 | [九个模块](docs/设计文档.md#ch4)协同工作，StarryOS 在客户机内运行任务服务并通过 SDK 连接仿真端 |
| 打通自然语言搬运 | 已完成 | 从提交原句到审批、空载导航、抓取、携物导航和放置，双核版[空闲单箱](docs/过程性资料/实验记录/01_结论与复核/01_实验结果与有效性分析.md#language) 5/5 通过，整箱中位用时 202.73 秒 |
| 接入内核资源管理 | 已完成 | 工作线程向内核登记预算，图像处理和规划作业经过受管接口，动作下发前校验帧龄 |
| 完成对照实验 | 已归档 | [38 个工况](docs/过程性资料/实验数据/正式实验-38工况六组对照.csv)覆盖能力调用、搬运、视觉、并发、运动控制和故障恢复，保留全部[未通过判定](docs/过程性资料/实验数据/56项未通过判定.csv) |

搬运验收同时检查工作流终态和物理轨迹。抓取要确认双侧接触和举升，转运要确认持续持有同一箱体，放置要确认目标格、托盘承载、夹爪释放和落点稳定。连续任务中，两箱都通过才算整对成功。

## 关键结果

S4 满载时，前台搬运与处理器竞争、图像缓冲压力、后台规划和网页访问同时进行。下表节选自[六组工况表](docs/过程性资料/实验记录/04_六组对照/正式实验-38工况六组对照.md)和[443 项指标明细](docs/过程性资料/实验数据/正式实验-443项指标六组明细.csv)。Fair 是采用原始调度策略的单核 StarryOS 对照组。

| 工况与指标 | Linux | StarryOS Fair | StarryOS v236 |
| --- | ---: | ---: | ---: |
| A7 · 空闲自然语言单箱，通过箱数 | 3/5 | 5/5 | 5/5 |
| B2 · 满载固定四步，通过箱数 | 6/10 | 10/10 | 10/10 |
| B2 · 通过箱的整箱用时中位数 | 143.53 秒 | 523.87 秒 | 236.21 秒 |
| B2 · 通过箱的落点误差中位数 | 1.428 毫米 | 2.422 毫米 | 1.326 毫米 |
| B5 · 满载自然语言连续双箱，通过对数 | 3/5 | 4/5 | 3/5 |
| D2 · 满载规划、定位和状态查询均按期完成的轮数 | 30/30 | 23/30 | 29/30 |

**固定四步搬运。** 预先指定动作顺序，跳过自然语言规划。与 Fair 相比，v236 整箱用时中位数缩短 54.91%，落点误差中位数降低 45.26%。Linux 的两项中位数只覆盖 6 个通过箱。三组的核数、执行链和宿主控制配置存在差异，表中数据反映整套部署的表现。[查看 20 箱逐轮记录](docs/过程性资料/实验数据/B2_满载固定搬运_20箱逐轮记录.csv) · [查看时间与落点分布图](experiments/starry-v236/final_exp/01_结论与复核/图1_满载固定搬运逐箱分布.png)

**自然语言连续双箱。** v236 第 3 对中，机器人重新取帧后完成了第一箱的物理搬运，原作业却未通过终态核验，第二箱没有提交。第 4 对中，第一份计划的记录不足以确认目标槽。两次失败都保留在[逐次记录](docs/过程性资料/实验数据/B5_满载自然语言_38箱逐次记录.csv)和[失败分析](docs/过程性资料/实验记录/01_结论与复核/01_实验结果与有效性分析.md#language)中。

**统计口径。** 267 份回执对应 705 条判定，649 条通过、56 条未通过，计划内缺测 0 条。判定单位有单次调用、并发轮次和搬运任务对，搬运成功率应按对应工况计算。

## 增量贡献

| 位置 | 项目改动 | 代码入口 |
| --- | --- | --- |
| StarryOS 用户态 | 将平台发行包、CPython 和机器人组件装入客户机，统一启动网关、语义服务和能力进程 | [镜像装配](platform/guest/prepare.py) · [服务启动](platform/guest/init.sh) |
| 用户态与内核接口 | 通过 `libembodied` 和 `/dev/embodied` 传递线程预算、图像缓冲和作业请求 | [C 接口](source/tgoskits/apps/starry/embodied-runtime/libembodied/include/libembodied.h) · [设备实现](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/pseudofs/dev/embodied.rs) |
| 内核调度 | 为符合条件的传感和计算线程选择起始 CPU，随后恢复原亲和性。按 EDF/CBS 管理已登记线程的预算，记录实际 CPU 用时和预算耗尽次数 | [调度策略](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/embodied/sched/apply.rs) · [线程登记](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/embodied/sched/registry.rs) |
| 内核内存管理 | 按用途管理缓冲配额，当传感线程写入内存触发缺页时，为满足条件的内存区域预先映射相邻页 | [缓冲池](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/embodied/buffer/pool.rs) · [缺页处理](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/task/user.rs) · [地址空间](experiments/starry-v236/kernel236/src/os/StarryOS/kernel/src/mm/aspace/mod.rs) |
| 内核作业仲裁 | 让真实规划回调申请执行槽，在过载保护期间限制后台作业。满载固定搬运第 4、5 轮共记录 205 次后台规划拒绝 | [作业队列](source/tgoskits/os/StarryOS/kernel/src/embodied/accel/queue.rs) · [规划回调](platform/guest/managed_accel.py) · [时间戳复核](docs/过程性资料/实验记录/01_结论与复核/01_实验结果与有效性分析.md#mechanisms) |
| 视觉与动作校验 | 保留深度帧采集时间，提交动作前请求内核检查帧龄。满载过期帧内核组拦截 10/10 次，底盘最大位移 0 毫米 | [帧时间记录](platform/guest/managed_vision.py) · [动作前检查](platform/guest/managed_gate.py) · [分项结果](docs/过程性资料/实验记录/01_结论与复核/01_实验结果与有效性分析.md#other) |
| 实验复核 | 按执行批号关联调度记录、回执和日志，为失败试次保留复核依据 | [离线核验](experiments/starry-v236/verify_final.py) · [日志索引](docs/过程性资料/实验数据/执行记录与日志索引.csv) |

## 后续工作

- **连续双箱交接**　对齐重新取帧、原作业终态和下一箱接单的时刻，核对失败恢复时有无重复下发。
- **内核优化对照**　固定核数、用户态、控制器与求解预算，分别开关线程调度、图像预映射和作业仲裁，测量各项改动对尾延迟和按期完成率的影响。
- **真实机器人验证**　保留现有审批和技能接口，用相机、夹爪与关节反馈验证持箱和释放。当前结果限于 MuJoCo 仿真。

## 其它文档

| 查阅内容 | 文档 |
| --- | --- |
| 架构和接口 | [系统架构设计](docs/设计文档.md#ch3) · [v236 运行环境与分工](docs/过程性资料/实验记录/04_六组对照/v236正式实验运行边界.md) |
| 实验条件与判据 | [实验条件与复核方法](docs/过程性资料/实验记录/01_结论与复核/02_实验条件与复核方法.md) · [四组消融设计](docs/过程性资料/实验记录/02_实验设计与消融/10_D2原生移植架构_具身智能仿真消融实验与指标设计_四组实测.md) |
| 指标与失败复核 | [443 项指标分章对照](docs/过程性资料/实验记录/04_六组对照/正式实验-443项指标分章对照.md) · [705 条判定索引](docs/过程性资料/实验数据/正式实验-705项判定索引.csv) |
| 移植过程 | [关键技术难点](docs/设计文档.md#ch7) · [基础版本与增量贡献](docs/设计文档.md#ch2) |

## 构建与运行

### 离线核验正式实验

在完整仓库根目录使用 Python 3.8 或更高版本运行。核验只依赖标准库，无需镜像、机器人或云端密钥。

~~~bash
python3 -B experiments/starry-v236/verify_final.py
~~~

核验覆盖源码摘要、报告、数据表和逐轮回执。成功时末尾会输出 `Final v236 verified`，其中应包含 267 个执行批次和 705 条判定。

### 构建双核 v236 内核

Linux 构建环境需要 Git、[指定的 Rust 工具链](source/tgoskits/rust-toolchain.toml)、x86_64-linux-musl 工具和已缓存的离线依赖。以下命令从仓库根目录导出独立源码树，目标目录须位于仓库外且尚不存在。

~~~bash
python3 -B experiments/starry-v236/verify.py --export-kernel "$HOME/starry-v236-kernel"
(
  cd "$HOME/starry-v236-kernel" || exit 1
  export PATH="$HOME/.cargo/bin:$HOME/local/bin:$PATH"
  export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=3 MALLOC_ARENA_MAX=2
  export FEATURES=starry-kernel/embodied
  cargo xtask starry build --preset qemu-x86_64 --smp 2
)
~~~

### 启动已装配的 Studio 测试环境

完整运行还需 Linux 宿主上的 QEMU/KVM、可用的 MuJoCo 场景服务、客户机镜像和模型凭据。仓库提供[配置示例](platform/guest/config.env.example)和[镜像装配脚本](scripts/democtl.sh)，不包含可启动磁盘和密钥。`democtl.sh prepare` 默认从 `source/tgoskits` 构建。上一步导出的双核内核需要单独部署，请按[正式内核与构建参数](experiments/starry-v236/README.md)核对实际启动的版本。

已有配套镜像时，在仓库根目录启动一次性测试实例。

~~~bash
export EMBODIED_QEMU_ACCEL=kvm
bash scripts/democtl.sh start-test
bash scripts/democtl.sh status
~~~

等 `status` 显示 `HTTP ready` 后，在宿主机浏览器打开输出的地址，默认是 `http://127.0.0.1:3000/`。进入 Studio，确认场景中的 A 托盘有蓝箱、B 托盘目标格为空，再输入页首指令。核对计划中的箱体和目标格后审批，观察释放后的落点和工作流终态。用 `bash scripts/democtl.sh logs` 查看串口日志，测试结束后执行 `bash scripts/democtl.sh stop`。

## 开源协议

仓库保留 [TGOSKits 的 Apache-2.0 许可证](source/tgoskits/LICENSE)以及 [Semantic 的许可证](platform/semantic/LICENSE)和[适用范围说明](platform/semantic/LICENSE_SCOPE.md)。第三方依赖、模型及场景资源按各自的许可使用。仓库根目录未另行声明覆盖全部代码和文档的统一许可证。

## AI 使用

团队使用 Codex 辅助阅读代码、排查运行问题和整理实验记录，并用提交历史、执行日志与物理轨迹复核结果。运行阶段由 DeepSeek Flash 生成可审批的候选计划，Pilot 和技能进程负责执行。详见 [AI 使用说明](docs/过程性资料/开发记录/AI使用说明.md)。
