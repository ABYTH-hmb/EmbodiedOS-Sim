# EmbodiedOS-Sim 逐步实施指南

更新日期：2026-11-18

本指南从仓库当前代码开始执行。不要重复实现已有内核模块，也不要先开发Skill/Ability。第一目标是用一个Bridge和一个Guest Agent跑通Semantic—StarryOS—MuJoCo。

## 1. 当前状态

当前仓库已有：

- 完整TGOSKits，冻结于`3686ff71f00072fdf13edc3785c06a790899d47b`；
- `/dev/embodied`、ABI v1和feature门控；
- 任务画像、700‰项目级准入、计账、LO/HI/RECOVERING；
- buffer对象/配额和accel软件队列；
- runtime、sched、buffer、accel、e2e、ab六组QEMU用例；
- 构建、测试、实验和分析脚本。

当前没有：Semantic和mujoco-runtime源码、Host Bridge、Guest Agent、平台全链路。

## 2. 最终文件结构

只在现有结构上增加必要文件：

```text
source/tgoskits/
├── os/StarryOS/kernel/src/embodied/       # 已有，基线阶段不改
├── apps/starry/embodied-agent/            # 新增Guest Agent
│   ├── CMakeLists.txt
│   ├── embodied_uapi.h
│   └── main.c
└── test-suit/starryos/qemu/system/embodied-*/

platform/
├── semantic/                              # Semantic固定源码
├── mujoco/                                # mujoco-runtime固定源码
└── VERSIONS.md

tools/
├── bridge/
│   ├── bridge.py                          # 唯一Host桥接进程
│   ├── protocol.py                        # TCP帧和四类消息
│   ├── config.example.yaml
│   └── test_bridge.py
└── analyze/analyze.py                     # 已有

scripts/
├── build-baseline.sh                      # 已有
├── run-tests.sh                           # 已有
├── start-platform.sh                      # 新增
├── start-guest.sh                         # 新增
├── run-demo.sh                            # 新增
└── stop-all.sh                            # 新增
```

不新增Gateway、integration、workloads、artifacts或daily日志目录。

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

## 4. 导入平台源码

### 4.1 Semantic（xmj）

固定：

```text
URL=https://github.com/insightos-community/Semantic-Framework
commit=6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7
license=Apache-2.0
```

以vendor快照或git subtree放入`platform/semantic/`，不嵌套`.git`。验证：

```bash
test -f platform/semantic/go.mod
cd platform/semantic
go version                     # 需要Go 1.23+
make build
go test ./...
```

### 4.2 MuJoCo Runtime（lcr）

来源：

```text
https://github.com/insightos-community/mujoco-runtime
```

根据Semantic兼容清单固定精确commit，放入`platform/mujoco/`。场景和模型不普通提交，用下载脚本记录URL和SHA-256。

### 4.3 版本文件（hmb审核）

`platform/VERSIONS.md`只记录名称、URL、commit、许可证、用途和资产校验值。当天验收是其他成员全新clone后能获得源码和准确安装说明，不依赖个人HOME中的隐藏仓库。

## 5. 分别启动三套系统

### 5.1 StarryOS（hmb）

```bash
source ~/.cargo/env
FEATURES="starry-kernel/embodied" bash scripts/build-baseline.sh
bash scripts/run-baseline.sh 1200
```

日志需出现`Welcome to Starry OS!`和`embodied: devfs ready`。

### 5.2 Semantic（xmj）

```bash
cd platform/semantic
make build
make init
make run
```

健康检查：

```bash
curl -f http://127.0.0.1:8080/api/v1/system/healthz
```

通过`POST /api/v1/auth/login`取得Bearer token。token放环境变量`SEMANTIC_TOKEN`，不得写进仓库。

### 5.3 plugin-mujoco（lcr）

```bash
export SEMANTIC_MUJOCO_WORKDIR=/home/abyth/rust/EmbodiedOS-Sim/platform/mujoco
export SEMANTIC_MUJOCO_ASSET_ROOT=<实际资产目录>
export MUJOCO_GL=egl
cd "$SEMANTIC_MUJOCO_WORKDIR"
uv run --frozen plugin-mujoco
```

验证：

```bash
curl -f http://127.0.0.1:8090/healthz
curl -f http://127.0.0.1:8090/api/v1/runtime
curl -f http://127.0.0.1:8090/api/v1/scenes
```

在Semantic Studio创建Project并启动固定场景，记录：

```text
project_id
instance_id
robot_id
scene_generation
```

将这些值放本地`tools/bridge/config.yaml`；仓库只提交`config.example.yaml`。

## 6. 先验证Semantic现有Robot API

不写代码前，xmj和lcr共同用curl验证：

```text
GET  /api/v1/projects/{project}/simulation/instances/{instance}/robots
GET  /api/v1/projects/{project}/simulation/instances/{instance}/robots/{robot}/state
GET  /api/v1/projects/{project}/simulation/instances/{instance}/robots/{robot}/sensors
POST /api/v1/projects/{project}/simulation/instances/{instance}/robots/{robot}/commands
GET  /api/v1/projects/{project}/simulation/instances/{instance}/robots/{robot}/commands/{command}
POST /api/v1/projects/{project}/simulation/instances/{instance}/robots/{robot}/hold
```

请求头：

```text
Authorization: Bearer $SEMANTIC_TOKEN
Content-Type: application/json
```

先GET robots确认支持的command类型，再提交一条短`base_trajectory`。命令必须包含唯一`command_id`和当前`scene_generation`。验证成功、状态轮询和hold后，把实测JSON保存为`tools/bridge/testdata/`。不要凭文档猜字段。

Semantic会检查Project权限、generation、Robot能力和轨迹格式，再转发到plugin-mujoco。因此正式Bridge只访问Semantic的8080端口，不直接访问8090。

## 7. 编写最小通信协议（hmb）

`tools/bridge/protocol.py`只实现长度帧和四类JSON：

```json
{"type":"task","task_id":"demo-001","target_x":1.0,"target_y":0.0,"ttl_ms":30000}
{"type":"observation","task_id":"demo-001","seq":1,"x":0.2,"y":0.0,"yaw":0.0}
{"type":"action","task_id":"demo-001","seq":1,"linear":0.2,"angular":0.0,"mode":0}
{"type":"result","task_id":"demo-001","status":"completed","guest_us":820}
```

帧格式：4字节网络序长度＋UTF-8 JSON，最大64KiB。规则：

- 校验`type/task_id/seq`；
- 重复或倒退seq丢弃；
- 一个Task只产生一个终态；
- 连接断开或TTL到期触发hold；
- 首版只允许一个活动Task。

`test_bridge.py`至少测试正常帧、拆包、粘包、超长、非法JSON、旧seq和断线。

## 8. 实现Host Bridge（lcr主责）

`bridge.py`保持单文件、单进程、串行状态机，不引入消息队列和数据库。

需要的函数：

```text
login_or_read_token()
get_robot_state()
submit_base_trajectory()
wait_command()
hold_robot()
send_observation()
receive_action()
run_task()
```

`run_task()`执行：

1. 创建`task_id`，把目标发Guest。
2. 从Semantic读取RobotState。
3. 提取`state.base_pose.position`和朝向，发送Observation。
4. 等待Guest返回Action。
5. 检查task_id、seq、数值范围和TTL。
6. 把linear/angular转换为Runtime支持的短base trajectory。
7. 向Semantic提交Robot Command并轮询终态。
8. 成功后再次读取RobotState，循环。
9. 与目标距离小于阈值并连续3轮满足则completed。
10. 超时、失败或断线则调用hold并返回failed。

Bridge禁止计算控制动作，禁止直接访问MuJoCo内部状态。先用测试假Guest返回固定动作，验证机器人能够移动、查询终态和hold。

## 9. 实现Guest Agent（hmb主责）

创建`source/tgoskits/apps/starry/embodied-agent/`。`embodied_uapi.h`直接复用现有`embodied-runtime`测试中的结构和`_Static_assert`，与`kernel/src/embodied/abi.rs`保持一致。

Guest主流程：

```text
open /dev/embodied
→ GET_VERSION
→ 连接Bridge
→ 接收Task
→ REGISTER HC画像
→ 循环接收Observation
→ JOB_BEGIN
→ Guest内比例控制和限幅
→ JOB_END + GET_MODE
→ 返回Action
→ 完成/取消时UNREGISTER
```

基线只使用：

```text
IOC_GET_VERSION
IOC_REGISTER
IOC_JOB_BEGIN
IOC_JOB_END
IOC_GET_MODE
IOC_UNREGISTER
```

控制器采用简单确定性算法：计算目标距离和方向；角度误差较大时先转向；方向接近后前进；linear/angular分别限幅。不得在Bridge提前计算Action。

先在普通Linux编译协议和控制算法测试，再打包进StarryOS rootfs。验收：三组不同Observation返回正确方向；`jobs_completed`增加；重复seq不重复执行；断线后注销。

## 10. 跑通最小全链路

启动顺序：

```text
plugin-mujoco
→ Semantic Server/Studio
→ Studio启动固定scene
→ QEMU StarryOS/Guest Agent
→ Host Bridge
→ Bridge创建目标任务
```

观察顺序：

```text
Semantic RobotState
→ Bridge Observation
→ StarryOS JOB_BEGIN/控制计算/JOB_END
→ Bridge base trajectory
→ Semantic Robot Command
→ plugin-mujoco执行
→ 新RobotState
```

验收测试：

1. 正常到达目标；
2. 相同Task重复提交不重复执行；
3. TTL到期进入failed并hold；
4. Guest断线hold；
5. Runtime断线产生明确failed；
6. reset后连续10次成功不少于9次。

同一`task_id`必须出现在Bridge与Guest输出中，Guest必须调用`/dev/embodied`，MuJoCo位置必须真实改变。通过后打`baseline-e2e`标签。

## 11. 可选Pilot入口

基线通过后，如果答辩需要展示自然语言或Skill执行，再增加非常薄的入口：Skill只发`embodiedos.execute`；Ability只把start/status/cancel转给现有Bridge。Guest、内核和控制循环完全不改。

不要让Skill、Ability和Bridge分别保存一套机器人状态；Bridge仍是唯一控制会话。这个增强不是11月30日前的阻塞项。

## 12. 第二阶段：逐步完成内核创新

开始条件：`baseline-e2e`标签已经创建，最小全链路连续10次至少成功9次。创新开发全部放在feature后，每完成一项都重跑基线，不能把平台故障和内核故障混在一起。

### 12.1 先建立四类真实Guest负载

负责人：hmb定义画像，lcr实现负载，xmj检查输出。

在`embodied-agent`中把单一控制循环拆成四个可独立启停的线程，但仍保留一个程序：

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

### 12.2 把画像真正接入上游Deadline/CBS

负责人：hmb。当前`embodied/sched/admission.rs`只维护ΣC/T账本，REGISTER后底层仍可能是Fair，这是最先要补的创新缺口。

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
4. UNREGISTER与线程退出：释放项目准入，并恢复明确记录的原策略；不能假设所有线程原来都是默认nice=0。
5. 在注册项中保存应用状态/原策略或等价恢复信息，避免重复REGISTER覆盖恢复点。
6. `syscall/task/schedule.rs`增加旁路防护：已受管线程不能通过普通`sched_setscheduler`绕开画像事务；返回明确errno。

不要修改`components/ax-task`中的EDF、CBS、run queue或准入算法；这些是上游能力，本项目只做画像适配和策略联动。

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

验收：相同HC+干扰负载下，Deadline组的deadline miss与Fair组产生稳定差异；注册、更新、退出没有预算泄漏。

### 12.3 让LO/HI/RECOVERING真正影响全链路负载

负责人：hmb主责状态机，lcr调整Guest行为。

现有`mode.rs`已经实现过载进入HI、两级窗口恢复；`manager.rs`已经给出`class_allowed()`和`quota_scale_per_mille()`。不要重写状态机，只补Guest侧策略：

1. LO：HC、SC、AI、BE全部运行。
2. HI：HC和SC继续；AI停止提交新job；BE暂停；控制输出不等待AI。
3. RECOVERING：恢复AI，BE仍暂停；连续稳定后回LO。
4. 每次模式变化由Guest读取`GET_MODE`并写入CSV；Bridge只转发mode作为telemetry，不参与策略决策。
5. 注入一个超过`runtime_hi_ns`的HC job触发HI，随后运行足够的短job完成两级恢复。

验收：MuJoCo控制闭环不中断；HI期间AI/BE提交被拒绝或暂停；恢复后重新放行；日志能明确看到LO→HI→RECOVERING→LO。

### 12.4 使用现有buffer创新，不先做复杂共享内存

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

### 12.5 把现有accel软件后端接到模拟AI负载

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

### 12.6 建立A/B/C/C-S统一实验开关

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

## 13. 第三阶段：逐步适配边缘硬件

硬件型号尚未在仓库中固定，因此第一步必须先选目标，不能直接写死Orange Pi命令。TGOSKits当前源码中可见Orange Pi 5 Plus、ROCK 4D、VisionFive 2、SG2002等板级配置；优先选择上游已经有StarryOS启动、网卡和板测入口的设备。

### 13.1 硬件选型和准入检查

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

### 13.2 先跑上游原生硬件冒烟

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

### 13.3 验证硬件网络，不急着跑Guest

负责人：lcr。

1. 板端查看网卡和IP，Host端记录接口。
2. Host→板、板→Host分别测试ping或等价连通性。
3. Host监听一个TCP echo端口，板端连接并往返100条小消息。
4. 记录丢包、连接重建和平均往返时间。
5. 若板端StarryOS缺少所需网络能力，立即评估修驱动成本；12月13日前不能解决就切换保底拓扑。

验收：连续10分钟连接稳定，断线后Guest能重新连接，Bridge地址不再依赖QEMU专用地址。

### 13.4 构建带embodied feature的硬件镜像

负责人：hmb。

1. 在所选preset的构建命令中加入`starry-kernel/embodied` feature。
2. 编译后保存kernel、initramfs、DTB和SHA-256。
3. 部署前备份板上旧文件；确认目标路径，不覆盖无关分区。
4. 启动后检查串口中的`embodied: devfs ready`。
5. 运行版本握手、REGISTER/JOB_BEGIN/JOB_END/UNREGISTER冒烟。
6. 重启后再次验证设备节点和feature OFF镜像仍可启动。

验收：`/dev/embodied`存在，ABI版本为1，最小调度用例通过，关闭feature不影响板卡启动。

### 13.5 把Guest Agent从QEMU迁到硬件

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

### 13.6 在硬件上复验创新功能

负责人：三人共同。

硬件不重新做全量QEMU测试，只跑相关门禁：

- HC/SC画像注册和Deadline策略；
- 过载触发LO→HI→RECOVERING→LO；
- HI期间AI/BE降级；
- buffer create/query/destroy；
- accel软件job提交/取消/终态；
- Semantic—硬件Guest—MuJoCo完整闭环。

先降低负载，确认功能正确，再根据板卡性能重新标定runtime预算。不能把QEMU的毫秒预算直接复制到实板；调整后的预算必须记录在manifest中。

### 13.7 QEMU与硬件对比实验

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

### 13.8 硬件失败的三级保底

按12月13日状态选择并冻结，不再来回切换：

1. 最优：StarryOS和Guest Agent都原生运行在边缘板。
2. 次优：边缘板运行Bridge/协议代理，StarryOS Guest继续在QEMU；展示真实边缘网络部署。
3. 最低：全部QEMU，但保留板级交叉编译产物和启动失败分析；不宣称完成硬件适配。

无论采用哪一级，架构图、视频和报告必须标出每个组件真实运行位置。

## 14. 一键脚本与提交

最终脚本：

```text
scripts/start-platform.sh   # Semantic + plugin-mujoco
scripts/start-guest.sh      # QEMU或硬件
scripts/run-demo.sh         # Bridge + 一个目标任务
scripts/stop-all.sh         # hold后逆序停止
```

脚本不得硬编码token、密码和个人资产路径。停止顺序：结束Task→hold→停止Bridge/Guest→停止scene→停止Semantic/MuJoCo。

最终由非作者在干净clone中复现。提交源码、版本锁、脚本、关键证据、实验结果、架构说明、贡献地图、视频和PPT；不提交密钥、缓存、超大日志和无权分发资产。

## 15. 三人下一步

- hmb：验证现有内核→写protocol.py对应C协议→实现Guest Agent→全链路集成→EDF/CBS。
- lcr：固定mujoco-runtime→验证Semantic Robot API→实现bridge.py→轨迹转换与故障测试。
- xmj：固定Semantic→完成登录/Project/scene自动化→维护VERSIONS.md→可选Pilot薄入口→数据与演示。

第一周只追求一个结果：Semantic读出的RobotState进入StarryOS，StarryOS算出的Action通过Semantic Robot Command驱动MuJoCo。其他新增功能全部排在它之后。
