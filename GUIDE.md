# EmbodiedOS-Sim 逐步实施指南

更新日期：2026-11-24

本指南以三分支当前真实代码为准。`lcr`的全链路已经跑通，并已把基础控制改为“LLM理解→Pilot常驻适配器→Bridge→StarryOS”的热路径；不再为每条`starry-control`执行启动Python Worker。下一步先部署并复测快路径，再继续调度实验、负载联动和边缘适配。

## 1. 当前状态

当前`lcr`分支已有：

- 完整TGOSKits，冻结于`3686ff71f00072fdf13edc3785c06a790899d47b`；
- `/dev/embodied`、ABI v1和feature门控；
- `embodied-runtime`四类Guest负载、SPSC/pipe对照、遥测和A/B入口；
- Host Bridge、自然语言正式Skill、视觉与原生任务转发；
- Semantic—StarryOS—MuJoCo真实闭环；
- `starry-control@0.3.0`的Pilot常驻快路径，保留执行身份、机器人互斥、取消、终态和异常Hold；
- prepared快速启动、单实例锁和安全停止。

已经合入`lcr`：`hmb`的画像、准入、计账、模式状态机、buffer、accel和sched/buffer/accel/e2e测试入口；画像到上游EDF/CBS的薄适配正在本分支回归。尚未合入：`xmj`的Semantic vendor源码和Robot API testdata。mujoco-runtime准确commit、许可证和复现安装方式仍需lcr固定。

## 2. 最终文件结构

只在现有结构上增加必要文件：

```text
source/tgoskits/
├── os/StarryOS/kernel/src/embodied/       # 合并hmb后为内核创新主体
├── apps/starry/embodied-runtime/          # Edge Agent、负载、遥测与tests
└── test-suit/starryos/embodied-*/         # runtime、bridge和内核用例

platform/
├── semantic/                              # 从xmj合入，并直接承接Pilot改动
└── VERSIONS.md                            # 固定Semantic/MuJoCo/资产

tools/
├── bridge/
│   ├── serve_control.py                   # 唯一Host桥接进程
│   ├── control_contract.py                # 控制输入与协议约束
│   ├── control_actions.py                 # Semantic动作适配
│   ├── mission.py / vision.py
│   ├── prepared_guest.py                  # 快速启动身份与产物检查
│   ├── skill/                             # Schema、安装清单与兼容Worker回退
│   └── tests/                             # 单元测试与验收Skill夹具
└── analyze/analyze.py                     # 从hmb/xmj合入

scripts/
├── build-baseline.sh                      # 已有
├── run-tests.sh                           # 已有
├── democtl.sh                             # prepare/start/status/logs/stop
├── deepseek-proxy.py                      # 仅在网络分段故障时使用
├── run-tests.sh                           # 从hmb合入
└── run-exp.sh                             # 从hmb/xmj合入
```

不新增Gateway、integration、artifacts、replay或daily日志目录。`build/`和本机部署目录不入Git。

## 3. 开工前检查

每人每天开始执行：

```bash
cd /home/abyth/rust/EmbodiedOS-Sim
git fetch origin
git status --short
git branch --show-current
git log -3 --oneline
pgrep -af 'run-tests|qemu-system' || true
```

要求：在自己的`hmb/lcr/xmj`分支工作；工作区无意外修改；一次只运行一个QEMU测试；禁止强推。

hmb先验证现有内核：

```bash
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-sched
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-e2e
```

预期与`evidence/g1a-embodied-sched.log`和`evidence/g3-embodied-e2e.log`一致。若失败先修环境，不改平台代码。

## 4. 第一阶段：现行全链路操作

### 4.1 三分支集成前边界

- `lcr`保留Bridge、Guest负载和仿真闭环；
- `xmj`提供`platform/semantic`、`platform/VERSIONS.md`、Robot API testdata和分析工具；
- `hmb`提供内核创新、内核测试、`run-tests.sh`与关键evidence；
- 集成时以本指南和`PLAN.md`为文档基线，不恢复旧的个人分工版Guide。

Semantic固定基线为`6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7`。合并`xmj`后，将
`tools/bridge/semantic-pilot.patch`应用到`platform/semantic`并运行Go测试。补丁中的`starry-control@0.3.0`快路径直接调用Bridge的`/control/run`和`/control/stop`；其他原生Skill仍使用Worker/Ability和mission gate。MuJoCo运行包、场景资产和许可证只记录在`platform/VERSIONS.md`，不把本机`semantic-stack`部署目录提交到Git。

### 4.2 当前虚拟机启动与状态

Semantic、MuJoCo和Pilot由`/home/abyth/semantic-stack`提供，StarryOS与Bridge统一由仓库脚本管理：

```bash
cd /home/abyth/rust/EmbodiedOS-Sim
bash scripts/democtl.sh status
bash scripts/democtl.sh start
bash scripts/democtl.sh logs
bash scripts/democtl.sh stop
```

`status`必须同时显示Semantic ready、Bridge ready、Guest live以及18463/18464/18467监听。脚本只停止状态文件记录的进程组，禁止用全局`pkill qemu`。

### 4.3 源码变化后的完整验证

内核、Edge Agent或`embodied-bridge`用例变化后，旧prepared清单会因身份不符被拒绝。按以下顺序更新：

```bash
bash scripts/democtl.sh start-test
# 等待：bash scripts/democtl.sh status 显示 bridge_state=ready
bash scripts/democtl.sh prepare
bash scripts/democtl.sh stop
bash scripts/democtl.sh start
```

`start-test`使用完整xtask隔离链路；`start`直接以QEMU snapshot读取已验证镜像。任何缓存命中都不能替代功能验收。

### 4.4 Bridge与Guest实际边界

生产Bridge入口是`tools/bridge/serve_control.py`。`tools/bridge/skill/`保留Semantic发现所需的Skill清单、输入Schema和未部署Pilot补丁时的兼容Worker；优化后的Pilot不会为`starry-control@0.3.0`逐次启动该Worker。控制协议、任务转发、视觉和prepared启动分别由同目录模块承担。

Guest位于`source/tgoskits/apps/starry/embodied-runtime/edge-agent/`。它读取`/dev/embodied` ABI、校验任务与序号，并在StarryOS内决定分段动作。Host负责Semantic身份授权、轨迹提交、反馈检查和异常hold，不伪装成内核控制器。

### 4.5 自然语言演示链路

在Studio选择当前R1 Pro Robot Agent，输入明确动作，例如“原地向左转90度”或“前进8厘米”。正确链路为：

```text
Studio自然语言
→ Semantic Agent/LLM生成结构化starry-control输入
→ Pilot常驻Starry适配器（不启动逐次Worker）
→ serve_control.py
→ StarryOS embodied-edge-agent
→ /dev/embodied与Guest决策
→ Semantic Robot Command
→ plugin-mujoco
→ 实际RobotState和执行结果返回Studio
```

Pilot仍负责执行ID、项目和机器人绑定、互斥、取消与终态；它不负责自然语言理解。正常完成直接返回已核对终态，不重复Hold；失败、取消、断线或物理状态不确定时必须同步Hold并确认。复杂导航、抓取和放置不走该基础控制快路径。

正式验收至少覆盖正常完成、重复序号、TTL、Guest断线、Runtime断线、取消和最终hold。连接、部署、端口与证据格式详见`docs/semantic-integration.md`，协议详见`tools/bridge/PROTOCOL.md`。

### 4.6 第一阶段完成标准

- 固定场景连续10次成功不少于9次；
- 同一任务标识贯穿Studio、Pilot、Bridge、Guest和证据；
- 暂停Guest后已审批动作不能绕过StarryOS执行；
- 断线、超时和取消均进入hold且只有一个终态；
- 新clone能根据`platform/VERSIONS.md`、本指南和脚本复现；
- 通过后再进入内核创新实验，不继续扩展Bridge目录。

## 5. 第二阶段：逐步完成内核创新

开始条件：`baseline-e2e`标签已经创建，最小全链路连续10次至少成功9次。创新开发全部放在feature后，每完成一项都重跑基线，不能把平台故障和内核故障混在一起。

### 5.1 先建立四类真实Guest负载

负责人：hmb定义画像，lcr实现负载，xmj检查输出。

在`source/tgoskits/apps/starry/embodied-runtime`中，把现有控制循环拆成四类可独立启停的负载；仍由同一个runtime统一启动和上报：

| 类别 | 内容 | 周期/截止期起始值 | 是否必须保障 |
|---|---|---|---|
| HC | 底盘控制计算和Action输出 | 20ms/20ms | 是 |
| SC | RobotState解析和传感摘要 | 50ms/50ms | 是 |
| AI | 模拟推理忙等或矩阵计算 | 100ms/100ms | 可降级 |
| BE | CPU干扰和后台统计 | 无硬截止期 | 可暂停 |

每个周期任务统一执行：release时间→`JOB_BEGIN`→真实计算→`JOB_END`→记录finish时间。先在LO模式运行，输出以下CSV字段：

```text
run_id,task_id,class,job_seq,release_ns,start_ns,finish_ns,deadline_ns,mode
```

验收：四类负载可单独开关；关闭AI/BE不影响控制闭环；CSV能被`tools/analyze/analyze.py`读取。

### 5.2 把画像真正接入上游Deadline/CBS

负责人：hmb。11月23日已增加`embodied/sched/apply.rs`：REGISTER把通过准入的HI预算映射为上游Deadline/CBS，UPDATE事务式更新，UNREGISTER恢复原策略，普通调度系统调用拒绝受管任务绕过。以下步骤既是实现说明，也是回归检查表。

先只读核对以下现有接口：

```text
components/ax-task/src/sched/policy.rs
components/ax-task/src/thread/handle/control.rs
os/StarryOS/kernel/src/pseudofs/dev/embodied.rs
os/StarryOS/kernel/src/embodied/sched/registry.rs
os/StarryOS/kernel/src/syscall/task/schedule.rs
```

上游已经提供`DeadlinePolicy::new(runtime_ns, deadline_ns, period_ns, flags)`和`ThreadHandle::set_policy()`。新增一个很薄的适配文件：

```text
os/StarryOS/kernel/src/embodied/sched/apply.rs
```

按以下顺序实现：

1. 将`EmbProfileV1.runtime_hi_ns/deadline_ns/period_ns`转换成上游`DeadlinePolicy`。使用HI预算预留，保证B组和C组拥有相同底层带宽。
2. REGISTER：先完成本项目画像校验和ΣC/T准入，再调用当前线程的`set_policy(Deadline)`；底层拒绝时回滚项目准入和注册表。
3. UPDATE：先构造并验证新策略；任何一步失败都保留旧画像和旧调度策略，不能出现半更新。
4. REGISTER同步设置StarryOS的`RESET_ON_FORK`元数据，使子线程先以Fair启动并显式注册自己的预算；UNREGISTER释放项目准入，并恢复明确记录的原策略和原reset标志，不能假设所有线程原来都是默认nice=0。
5. 在注册项中保存应用状态/原策略或等价恢复信息，避免重复REGISTER覆盖恢复点。
6. `syscall/task/schedule.rs`增加旁路防护：已受管线程不能通过普通`sched_setscheduler`绕开画像事务；返回明确errno。

原则上不改`components/ax-task`中的EDF、CBS、run queue或准入算法；这些是上游能力，本项目只做画像适配和策略联动。11月23日真实QEMU回归发现上游“当前线程Fair→Deadline后立即触发CBS到期”存在两个所有权边界缺口，因此仅在`deadline/registration.rs`增加：从`rq->curr`取得当前实体，以及调度切出完成前允许同一owner仍保持`on_cpu`。该兼容补丁必须独立说明并保留panic回归证据，不能扩展为自研EDF实现。

新增/扩展`sched`测试：

- REGISTER后调度策略确实是Deadline；
- runtime/deadline/period与画像一致；
- 底层准入失败时项目账本回滚；
- UPDATE失败保留旧策略；
- UNREGISTER和exit恢复/释放；
- 受管任务旁路调用被拒绝；
- feature OFF仍保持上游行为。

执行：

```bash
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-sched
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-e2e
bash scripts/run-tests.sh case qemu/pid1
```

`run-tests.sh`默认使用`target/starry-test-rootfs-cache`保存已校验根文件系统和用例注入缓存。第一次准备仍可能耗时约10分钟，后续用例不应重复解压；不要并行运行多个QEMU测试。

验收：相同HC+干扰负载下，Deadline组的deadline miss与Fair组产生稳定差异；注册、更新、退出没有预算泄漏。

### 5.2.1 产品主对照与辅助消融

产品主对照按比赛叙事比较原平台方法和本项目完整方法：

- Linux原平台：直接调用Semantic Robot Command API；
- StarryOS方案：自然语言→Pilot常驻适配器→Bridge→Guest→Semantic Command→MuJoCo。

固定相同位移、轨迹参数、场景和seed，分别报告请求接受、物理执行、总耗时、成功率和误差。不得把构建或QEMU冷启动混入单条在线动作延迟。

另保留同路径辅助消融：两组经过相同`starry-control`、Pilot快路径、Bridge、Semantic Command和MuJoCo，只切换输入中的`backend`：

- `linux`：Host内的等价分段决策；
- `starry`：经Guest连接交给StarryOS Edge Agent决策。

启动完整平台和Bridge且`democtl status`显示Guest live后执行：

```bash
python3 tools/bridge/bench_backends.py --runs 5 --distance-mm 50
```

脚本交错两组顺序并保存JSON到`build/bench/`。主对照回答“完整产品是否优于原平台”，辅助消融回答“额外耗时是否来自guest决策”；两类结论必须分开表述。

### 5.3 让LO/HI/RECOVERING真正影响全链路负载

负责人：hmb主责状态机，lcr调整Guest行为。

现有`mode.rs`已经实现过载进入HI、两级窗口恢复；`manager.rs`已经给出`class_allowed()`和`quota_scale_per_mille()`。不要重写状态机，只补Guest侧策略：

1. LO：HC、SC、AI、BE全部运行。
2. HI：HC和SC继续；AI停止提交新job；BE暂停；控制输出不等待AI。
3. RECOVERING：恢复AI，BE仍暂停；连续稳定后回LO。
4. 每次模式变化由Guest读取`GET_MODE`并写入CSV；Bridge只转发mode作为telemetry，不参与策略决策。
5. 注入一个超过`runtime_hi_ns`的HC job触发HI，随后运行足够的短job完成两级恢复。

验收：MuJoCo控制闭环不中断；HI期间AI/BE提交被拒绝或暂停；恢复后重新放行；日志能明确看到LO→HI→RECOVERING→LO。

### 5.4 使用现有buffer创新，不先做复杂共享内存

负责人：lcr。

现有buffer已经具备对象创建、配额、generation句柄、销毁和模式联动。第一轮只把它接入真实Guest负载：

1. 启动时为HC控制消息创建64KiB对象，为SC传感摘要创建一个对象。
2. 每轮QUERY检查handle、类别、大小和配额。
3. HI模式尝试创建AI/BE对象，预期被拒绝；HC对象仍可使用。
4. 任务完成和异常退出时DESTROY；旧handle再次查询必须失败。
5. 连续100次create/destroy后配额回到初始值。

小型RobotState仍通过TCP传输，buffer对象用于证明内核资源管理策略。只有实际引入图像帧且socket复制成为测得瓶颈后，才增加mmap/memfd；区域赛基线不以共享内存为前置条件。

执行：

```bash
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-buffer
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-e2e
```

验收：正常、超配额、HI拒绝、销毁、旧句柄和退出清理全部可解释，没有配额泄漏。

### 5.5 把现有accel软件后端接到模拟AI负载

负责人：xmj。

不接真实NPU，使用已有`accel/software.rs`模拟推理资源：

1. AI线程每次推理前ACC_SUBMIT，填写类别、相对deadline和预计duration。
2. 周期查询ACC_QUERY，直到COMPLETED/CANCELED/EXPIRED/FAILED。
3. Task取消时调用ACC_CANCEL；终态后重复取消必须被拒绝。
4. HI模式提交AI/BE job应被`manager::class_allowed()`拒绝；HC/SC仍可提交。
5. 将job id、排队时间、终态和完成时间写入同一实验CSV。

执行：

```bash
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-accel
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-e2e
```

验收：关键级排序、超时、取消、唯一终态和HI联动在真实Guest流程中均出现。报告中必须写“软件仿真加速后端”，不能写真实NPU加速。

### 5.6 建立A/B/C/C-S统一实验开关

负责人：hmb维护构建开关，xmj维护实验配置，lcr维护负载。

四组定义必须严格一致：

```text
A   embodied feature关闭，Fair调度
B   上游Deadline/CBS，使用runtime_hi预留，不启用LO/HI联动
C   B + 画像准入 + LO/HI恢复 + buffer/accel联动
C-S C，但设置ABLATION_SCHED_LINK，屏蔽下游联动
```

新增`configs`目录是不必要的；把四组参数写进`scripts/run-exp.sh`的明确选项或四个小包装脚本。每次run都生成manifest，至少记录：Git SHA、上游SHA、组别、feature、scene、seed、目标、负载参数、QEMU/硬件、开始时间。

正式实验步骤：

1. 固定同一scene、seed、机器人初始位姿和目标。
2. 固定HC/SC/AI/BE负载计算量；先预热3次，不计入结果。
3. A、B、C、C-S按交错顺序运行，避免把机器温度和缓存趋势全部偏给某一组。
4. 每组至少30个独立run；每个run重置scene和Guest状态。
5. 原始输出保存到`build/exp/`，只把最终CSV、摘要和必要日志复制进`evidence/`。
6. 用`tools/analyze/analyze.py`计算成功率、deadline miss、P50/P95/P99、模式切换和恢复时间。
7. C只有在强基线B之上改善关键指标，才能声称创新有效；同时报告吞吐或资源开销。

阶段门禁：

- G-I1：EDF/CBS适配与回滚测试通过；
- G-I2：四类真实负载和模式降级通过；
- G-I3：buffer/accel联动且无泄漏；
- G-I4：四组各30次数据完整，可由另一成员复跑。

任何创新导致基线闭环失败，先用feature或消融开关关闭该项，回到最近通过的标签，不允许为了保创新而伪造平台成功。

## 6. 第三阶段：逐步适配边缘硬件

硬件型号尚未在仓库中固定，因此第一步必须先选目标，不能直接写死Orange Pi命令。TGOSKits当前源码中可见Orange Pi 5 Plus、ROCK 4D、VisionFive 2、SG2002等板级配置；优先选择上游已经有StarryOS启动、网卡和板测入口的设备。

### 6.1 硬件选型和准入检查

负责人：hmb，截止12月11日上午。

新建`docs/hardware.md`，填写：

```text
设备型号/板卡编号
CPU架构和核心数
内存
启动介质（SD/eMMC/TFTP等）
串口设备名和波特率
有线/无线网卡及IP
宿主交叉工具链
TGOSKits preset/board配置
是否已有StarryOS网络驱动
恢复旧镜像的方法
```

准入条件：有串口控制台；能恢复原系统；上游有相同或接近的board preset；能提供Host可达网络。缺任一项就不要把它作为唯一演示设备。

### 6.2 先跑上游原生硬件冒烟

负责人：hmb。此时不带embodied改动，先证明上游能在板上启动。

如果目标是Orange Pi 5 Plus，可从上游已有入口开始：

```bash
cd source/tgoskits
source ~/.cargo/env
cargo xtask starry quick-start orangepi-5-plus build
cargo xtask starry quick-start orangepi-5-plus run --serial /dev/ttyUSB0
```

其他板卡使用其对应preset/board文档，不把Orange Pi命令机械套用。保留串口日志，确认CPU、内存、时钟、rootfs和shell。先备份板上原内核、DTB和启动配置，更新后执行`sync`再重启。

验收：冷启动3次均进入StarryOS shell；失败时能恢复旧镜像。

### 6.3 验证硬件网络，不急着跑Guest

负责人：lcr。

1. 板端查看网卡和IP，Host端记录接口。
2. Host→板、板→Host分别测试ping或等价连通性。
3. Host监听一个TCP echo端口，板端连接并往返100条小消息。
4. 记录丢包、连接重建和平均往返时间。
5. 若板端StarryOS缺少所需网络能力，立即评估修驱动成本；12月13日前不能解决就切换保底拓扑。

验收：连续10分钟连接稳定，断线后Guest能重新连接，Bridge地址不再依赖QEMU专用地址。

### 6.4 构建带embodied feature的硬件镜像

负责人：hmb。

1. 在所选preset的构建命令中加入`starry-kernel/embodied` feature。
2. 编译后保存kernel、initramfs、DTB和SHA-256。
3. 部署前备份板上旧文件；确认目标路径，不覆盖无关分区。
4. 启动后检查串口中的`embodied: devfs ready`。
5. 运行版本握手、REGISTER/JOB_BEGIN/JOB_END/UNREGISTER冒烟。
6. 重启后再次验证设备节点和feature OFF镜像仍可启动。

验收：`/dev/embodied`存在，ABI版本为1，最小调度用例通过，关闭feature不影响板卡启动。

### 6.5 把Guest Agent从QEMU迁到硬件

负责人：hmb+lcr。

代码不分叉，只增加运行配置：

```text
GUEST_MODE=qemu|hardware
GUEST_HOST=<board-ip>
GUEST_PORT=<port>
```

迁移顺序：

1. 板端运行Agent的协议自测，不连接Semantic。
2. Host Bridge发送Task和3条固定Observation，板端返回Action。
3. 验证板端`jobs_completed`和mode。
4. Bridge切换到真实Semantic RobotState，先运行单步命令。
5. 再运行10步短闭环，最后运行完整目标任务。
6. Guest断线时Bridge必须通过Semantic API调用hold；板端重连不能继续旧task_id。

验收：除endpoint外，QEMU和硬件使用同一Bridge、同一协议、同一Guest源码。

### 6.6 在硬件上复验创新功能

负责人：三人共同。

硬件不重新做全量QEMU测试，只跑相关门禁：

- HC/SC画像注册和Deadline策略；
- 过载触发LO→HI→RECOVERING→LO；
- HI期间AI/BE降级；
- buffer create/query/destroy；
- accel软件job提交/取消/终态；
- Semantic—硬件Guest—MuJoCo完整闭环。

先降低负载，确认功能正确，再根据板卡性能重新标定runtime预算。不能把QEMU的毫秒预算直接复制到实板；调整后的预算必须记录在manifest中。

### 6.7 QEMU与硬件对比实验

固定Semantic/MuJoCo Host、scene、seed、目标、Bridge和任务序列，只替换Guest执行位置。QEMU和硬件各至少30次，记录：

```text
任务成功率
端到端P50/P95/P99
Guest内部控制计算时间
网络往返时间
deadline miss
LO/HI切换与恢复时间
CPU利用率和峰值内存
```

报告只比较平台差异和可部署性，不把不同CPU架构的绝对性能差全部归因于内核创新。

### 6.8 硬件失败的三级保底

按12月13日状态选择并冻结，不再来回切换：

1. 最优：StarryOS和Guest Agent都原生运行在边缘板。
2. 次优：边缘板运行Bridge/协议代理，StarryOS Guest继续在QEMU；展示真实边缘网络部署。
3. 最低：全部QEMU，但保留板级交叉编译产物和启动失败分析；不宣称完成硬件适配。

无论采用哪一级，架构图、视频和报告必须标出每个组件真实运行位置。

## 7. 一键脚本与提交

统一脚本：

```text
scripts/democtl.sh          # StarryOS/Bridge prepare、start、status、logs、stop
scripts/run-tests.sh        # 合并hmb后运行内核门禁
scripts/run-exp.sh          # 合并hmb/xmj后运行正式实验
scripts/deepseek-proxy.py   # 仅网络分段故障时使用
```

脚本不得硬编码token、密码和个人资产路径。`democtl.sh stop`只停止自己记录的Bridge/QEMU；完整环境停止顺序为结束Task→hold→停止Bridge/Guest→停止scene→停止Semantic/MuJoCo。

最终由非作者在干净clone中复现。提交源码、版本锁、脚本、关键证据、实验结果、架构说明、贡献地图、视频和PPT；不提交密钥、缓存、超大日志和无权分发资产。

## 8. 三人下一步

- hmb：把内核创新和门禁合入集成分支，完成画像到EDF/CBS的真实接线并解释实验结果。
- lcr：维护已跑通Bridge/Guest闭环，固定mujoco-runtime版本与许可证，参与buffer联动和仿真故障实验。
- xmj：合入Semantic vendor源码与Robot API证据，维护VERSIONS.md，完成A/B/C/C-S分析和演示材料。

当前第一阶段链路已跑通。三人下一步先完成一次可回退的集成和10轮基线验收，再开始内核创新实验；任何改动破坏闭环都通过feature或分支回退。
