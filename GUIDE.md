# EmbodiedOS-Sim 最简全链路实施指南

更新日期：2026-11-18

本指南依据当前EmbodiedOS-Sim代码和Semantic-Framework固定提交`6ade97fb`的749个文件重新审计后编写。目标是用最少新增代码把Semantic、StarryOS内核和MuJoCo真实连通。

## 1. 最终采用的最简架构

基线阶段不修改Semantic Server、Pilot和MuJoCo Runtime，也不自建Skill或Ability。直接复用Semantic Server已经提供的Robot调试API：

```text
Semantic Studio/Server
  │ 现有 /api/v1/projects/{project}/simulation/... API
  ▼
Host Bridge（新增，单进程）
  │ Task / Observation / Action / Result
  ▼
StarryOS Guest Agent（新增，单程序）
  │ ioctl
  ▼
/dev/embodied（已有）
  │ Guest计算控制动作
  ▼
Host Bridge
  │ Semantic现有Robot Command API
  ▼
Semantic Server → plugin-mujoco → MuJoCo
```

只新增：

```text
tools/bridge/bridge.py
tools/bridge/config.example.yaml
tools/bridge/protocol.py
source/tgoskits/apps/starry/embodied-agent/main.c
source/tgoskits/apps/starry/embodied-agent/embodied_uapi.h
integration/protocol/messages.md
```

不新增中心Gateway，不复制Semantic RuntimeClient，不修改MuJoCo物理引擎。Pilot/Skill/Ability放到基线跑通后的可选增强，不阻塞比赛主线。

## 2. 为什么这样接

Semantic源码中已经存在以下完整接口：

```text
GET  /api/v1/projects/{project}/simulation/instances/{instance}/robots
GET  /api/v1/projects/{project}/simulation/instances/{instance}/robots/{robot}/state
GET  /api/v1/projects/{project}/simulation/instances/{instance}/robots/{robot}/sensors
POST /api/v1/projects/{project}/simulation/instances/{instance}/robots/{robot}/commands
GET  /api/v1/projects/{project}/simulation/instances/{instance}/robots/{robot}/commands/{command}
POST /api/v1/projects/{project}/simulation/instances/{instance}/robots/{robot}/commands/{command}/stop
POST /api/v1/projects/{project}/simulation/instances/{instance}/robots/{robot}/hold
```

这些端点不是随意透传：Semantic会检查用户权限、Project归属、scene generation、Robot能力、轨迹点、资源和数值，再由`internal/simulation/client.go`转发给`plugin-mujoco`。因此Bridge只需调用现有API，不需要改Semantic源码。

## 3. 当前仓库已有能力

不要重复实现以下内容：

- `/dev/embodied`和`embodied` feature已经完成。
- ABI v1已有REGISTER、UPDATE、JOB_BEGIN/END、GET_MODE、buffer、accel和消融ioctl。
- 已有任务画像、项目级准入、LO/HI/RECOVERING、buffer配额和AI job软件后端。
- 已有`sched/buffer/accel/e2e/ab/runtime`六个QEMU用例。
- 现有证据中sched 35/35、buffer 11/11、accel 24/24、e2e 26/26通过。

真正缺少的只有：Semantic/MuJoCo部署、Host Bridge、Guest Agent以及二者之间的小协议。

## 4. 第0步：保护当前内核基线

负责人：hmb。

```bash
cd /home/abyth/rust/EmbodiedOS-Sim
git status --short
git log -3 --oneline
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-sched
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-e2e
```

预期：工作区干净，两个用例与`evidence/`结果一致。单个用例在TCG下可能需要10—20分钟，不要并行启动两个测试。

## 5. 第1步：部署Semantic和MuJoCo

负责人：xmj部署Semantic，lcr部署MuJoCo。

### 5.1 固定源码

Semantic固定：

```text
https://github.com/insightos-community/Semantic-Framework
commit 6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7
```

MuJoCo Runtime来源：

```text
https://github.com/insightos-community/mujoco-runtime
```

根据Semantic兼容清单固定mujoco-runtime精确commit。源码分别放`platform/semantic-framework/`和`platform/mujoco-runtime/`，在`platform/versions.lock`记录URL、commit和许可证。不能只clone在个人HOME。

### 5.2 启动Semantic

```bash
cd platform/semantic-framework
go version                 # 需要Go 1.23+
make build
make init
make run
```

验证：

```bash
curl -f http://127.0.0.1:8080/api/v1/system/healthz
```

通过`POST /api/v1/auth/login`取得Bearer token，Bridge后续只读取环境变量`SEMANTIC_TOKEN`，不提交密码或token。

### 5.3 启动MuJoCo Runtime

Semantic已有`configs/runtimes.d/native-mujoco.yaml`，默认端点`127.0.0.1:8090`：

```bash
export SEMANTIC_MUJOCO_WORKDIR=<platform/mujoco-runtime绝对路径>
export SEMANTIC_MUJOCO_ASSET_ROOT=<资产目录>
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

再从Semantic Studio创建Project、启动固定场景，记录`project_id`、`instance_id`、`robot_id`和`scene_generation`。Bridge只使用这些ID，不自己启动第二套场景生命周期。

验收：Semantic页面看到运行场景和机器人；上述Robot state接口返回真实状态。

## 6. 第2步：冻结最小协议

负责人：hmb。只定义四种消息，不引入复杂schema框架：

```json
{"type":"task","task_id":"demo-001","target_x":1.0,"target_y":0.0,"ttl_ms":30000}
{"type":"observation","task_id":"demo-001","seq":1,"x":0.2,"y":0.0,"yaw":0.0}
{"type":"action","task_id":"demo-001","seq":1,"linear":0.2,"angular":0.0}
{"type":"result","task_id":"demo-001","status":"completed","guest_us":820}
```

Host—Guest使用TCP，帧格式是4字节网络序长度＋JSON，最大64KiB。必须检查`type/task_id/seq`；旧seq丢弃；连接断开立即hold；每个Task只有一个终态。协议说明放`integration/protocol/messages.md`，两端各写一个编码/解码测试。

## 7. 第3步：实现一个Host Bridge

负责人：lcr主责Semantic/MuJoCo API，hmb主责Guest连接。

只建三个文件：

```text
tools/bridge/protocol.py
tools/bridge/bridge.py
tools/bridge/config.example.yaml
```

配置内容：Semantic Server URL、token环境变量名、project/instance/robot ID、Guest监听地址、目标点、控制周期和到达阈值。

`bridge.py`只做一个串行循环：

1. 调Semantic Server的Robot State接口。
2. 从`state.base_pose.position`提取x/y，并携带generation发给Guest。
3. 等Guest返回linear/angular。
4. 将动作转换成Runtime支持的短`base_trajectory`。
5. 生成唯一`command_id`，携带当前`scene_generation`提交commands端点。
6. 轮询command状态至`succeeded/failed/cancelled`。
7. 成功后读取新状态，进入下一轮。
8. 距离目标小于阈值并持续3轮，返回completed。
9. 超时、Guest断线或命令失败，调用hold并返回failed。

不要在Bridge里计算控制动作；不要直接请求`127.0.0.1:8090`，正式演示必须经过Semantic Server的受保护API。

先用一个20行的假Guest返回固定小动作，验证Bridge能让MuJoCo机器人移动并能hold。通过后删除假Guest或仅保留在tests中。

## 8. 第4步：实现一个StarryOS Guest Agent

负责人：hmb，lcr提供比例控制参数。

创建：

```text
source/tgoskits/apps/starry/embodied-agent/
├── CMakeLists.txt
├── embodied_uapi.h
└── main.c
```

直接复用现有`test-suit/starryos/qemu/system/embodied-runtime/src/main.c`里的ABI结构和ioctl调用，不写新的内核接口。

Agent流程：

1. `open("/dev/embodied")`。
2. `IOC_GET_VERSION`，不是v1就退出。
3. 连接Host Bridge。
4. 收到Task后以HC画像执行`IOC_REGISTER`。
5. 每次收到Observation先`IOC_JOB_BEGIN`。
6. 在Guest内计算：位置误差→目标方向→限幅linear/angular。
7. `IOC_JOB_END`，再`IOC_GET_MODE`。
8. 把Action、Guest耗时和mode发回Bridge。
9. 完成/取消/断线后`IOC_UNREGISTER`并退出。

基线只传位姿，不传图片、不做共享内存、不接accel。这样内核对接只涉及现有6个ioctl：GET_VERSION、REGISTER、JOB_BEGIN、JOB_END、GET_MODE、UNREGISTER。

验收：Host发送三个不同位置，Guest动作方向正确且限幅；`cat /dev/embodied`显示`jobs_completed`增加。

## 9. 第5步：跑通最小闭环

启动顺序：

```text
1 plugin-mujoco
2 Semantic Server/Studio
3 Studio启动固定scene
4 QEMU StarryOS和embodied-agent
5 Host Bridge
6 Bridge创建demo task
```

必须观察到：

```text
Semantic RobotState
→ Bridge Observation
→ StarryOS JOB_BEGIN/控制计算/JOB_END
→ Bridge base_trajectory
→ Semantic Robot Command
→ plugin-mujoco执行
→ 新RobotState
```

验收门槛：相同场景reset后连续10次，成功至少9次；`task_id`贯穿Bridge/Guest；Guest确实调用`/dev/embodied`；机器人位置真实改变；断开Guest后Semantic收到hold请求。

这一阶段完成即证明“Semantic仿真平台—自主操作系统内核—MuJoCo”的全链路基线，不需要Pilot/Skill/Ability。

## 10. 可选增强：接入Pilot任务编排

只有最小闭环稳定后、且比赛展示确实需要“自然语言→Skill”时才做。

不要新写整套Ability。优先保留现有Bridge，将一个非常薄的Skill/Ability入口转换成Bridge的`start/cancel/status`三个调用；控制循环仍只有Bridge一份，Guest和内核完全不改。

Semantic源码已经提供：

- Pilot启动`semantic_robot_skill_sdk.worker`；
- AbilityFramework精确实例调用；
- `semantic-pilot skill run`本地真实Skill调试；
- execution feedback、stop和Robot hold。

最薄适配只负责：Skill发`embodiedos.execute`；Ability调用Bridge开始任务；GetExecution读取Bridge状态；StopExecution请求Bridge hold。不要让Skill、Ability、Bridge各保存一套控制状态。

## 11. 基线后再补内核创新

当前最大内核缺口是REGISTER画像尚未真正下发上游EDF/CBS。基线完成后，hmb再检查：

```text
components/ax-task/src/sched/
os/StarryOS/kernel/src/task/thread.rs
os/StarryOS/kernel/src/task/scheduler_task.rs
os/StarryOS/kernel/src/syscall/task/schedule.rs
```

通过适配层把period/runtime/deadline交给上游Deadline/CBS，并防止受管任务绕过准入。不要重写上游调度算法。

正式实验：A=fair、B=原生Deadline/CBS、C=B＋LO/HI及buffer/accel联动、C-S=关闭联动。固定scene/seed/目标/干扰，每组至少30次，统计deadline miss、成功率、P50/P95/P99和模式恢复时间。现有A/B CSV只作早期证据。

## 12. 边缘硬件与最终脚本

边缘适配只替换Guest运行位置和Bridge endpoint，协议及Semantic接口不变。先hello和TCP，再运行Guest Agent，最后接`/dev/embodied`。若StarryOS无法原生启动，使用“边缘设备Bridge＋QEMU StarryOS”保底，并如实说明。

最终只需这些脚本：

```text
scripts/check-env.sh
scripts/start-platform.sh       # Semantic + plugin-mujoco
scripts/start-guest.sh
scripts/run-demo.sh             # 启动Bridge和一个目标任务
scripts/stop-all.sh             # hold后逆序停止
```

## 13. 三人立即分工

- hmb：最小协议、Guest Agent、`/dev/embodied`调用、后续EDF/CBS接线。
- lcr：部署mujoco-runtime、实现Bridge的Semantic Robot API和轨迹转换。
- xmj：部署Semantic、完成登录/token/Project/scene自动化、后续可选Pilot薄入口。

第一周共同目标只有一个：不用Skill/Ability，先让Semantic RobotState经过StarryOS计算后以Robot Command回到MuJoCo。任何不服务于这条链路的新模块暂缓。
