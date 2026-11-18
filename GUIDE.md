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

## 12. 完善内核创新

### 12.1 hmb：接入上游EDF/CBS

当前REGISTER只做项目级ΣC/T准入，尚未改变底层调度。检查并适配：

```text
components/ax-task/src/sched/
os/StarryOS/kernel/src/task/thread.rs
os/StarryOS/kernel/src/task/scheduler_task.rs
os/StarryOS/kernel/src/syscall/task/schedule.rs
```

目标：准入成功后把period/runtime/deadline交给上游Deadline/CBS；UPDATE安全替换；UNREGISTER/exit释放；受管任务不能通过`sched_setscheduler`绕过。优先增加适配层，不重写上游算法。

### 12.2 lcr：让真实Guest负载使用已有buffer

先让控制、感知任务使用画像和job边界。小型RobotState继续走TCP；只有确实需要传大帧时才增加mmap/memfd数据面，避免为演示过度设计。

### 12.3 xmj：接入现有accel软件后端

用Guest模拟AI负载调用ACC_SUBMIT/QUERY/CANCEL，验证HI模式下AI/BE被限制。没有真实NPU时明确称为软件仿真后端。

### 12.4 正式实验

```text
A   fair
B   上游Deadline/CBS
C   B + LO/HI + buffer/accel联动
C-S C但关闭ABLATION_SCHED_LINK
```

固定scene、seed、目标和干扰，每组至少30次。使用`scripts/run-exp.sh`和`tools/analyze/analyze.py`输出成功率、deadline miss、P50/P95/P99、模式切换/恢复时间和CPU利用率。现有`g0-ab-baseline.csv`只作为早期证据。

## 13. 边缘设备适配

只改变Guest部署和Bridge地址：

1. 记录设备CPU、内存、网络、工具链和启动介质；
2. 交叉编译hello；
3. 验证TCP；
4. 运行Guest Agent；
5. 验证`/dev/embodied`；
6. 跑相同全链路30次并与QEMU比较。

12月13日前不能原生启动StarryOS时，采用“边缘设备Bridge＋QEMU StarryOS”保底，并明确其边界。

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
