# EmbodiedOS-Sim 全流程实现指南

本指南对应`PLAN.md`，必须按顺序执行。任何步骤失败先修复，不跳到内核创新。命令和端口以固定版本源码为准，不把未经验证的假设写入最终脚本。

## 0. 先理解真实链路

Semantic中存在两条相关但不同的原生链路：

```text
正式任务：Server → Pilot → Python Skill Worker → Action → AbilityFramework
仿真管理：Server → simulation.RuntimeClient → plugin-mujoco:8090
```

Pilot管理Skill生命周期；Skill描述任务流程；Ability执行具体Action；`plugin-mujoco`是独立HTTP Runtime，管理场景、机器人、传感器和轨迹。项目新增的Ability/Guest Bridge把Action交给StarryOS，再通过现有Runtime API将StarryOS输出送入MuJoCo，不能另造平台替代原生机制。

## 1. 仓库与目录

```bash
cd /home/abyth/rust/EmbodiedOS-Sim
git fetch origin
git status --short
git branch -avv
```

三人在`hmb`、`lcr`、`xmj`开发，每个验收点一个小提交，通过PR合并；禁止强推和提交密钥。建议结构：

```text
platform/semantic-framework/       # 固定上游源码
platform/mujoco-runtime/           # plugin-mujoco源码/依赖
platform/versions.lock
integration/skill/embodiedos-control/
integration/ability/embodiedos-control/
integration/guest-bridge/
integration/protocol/
source/tgoskits/                   # TGOSKits + StarryOS
workloads/                         # Guest控制、感知、AI负载
scripts/  results/  PLAN.md  GUIDE.md
```

以vendor快照或`git subtree`导入，不嵌套`.git`。`versions.lock`记录URL、commit、许可证和导入日期；大资产用Git LFS或带SHA-256的下载脚本。

## 2. 独立启动三套系统

### 2.1 Semantic（xmj）

按固定提交README安装Go、Python、`uv`和Skill SDK，启动Server并确认Pilot可启动：

```text
python -m semantic_robot_skill_sdk.worker --skill-dir <skill目录>
```

验证Server健康、Pilot在线、Skill发现/执行/取消及终态回传。仅看到Web页面不算完成。

### 2.2 MuJoCo Runtime（lcr）

检查`configs/runtimes.d/native-mujoco.yaml`。默认端点是`http://127.0.0.1:8090`，启动命令是`uv run --frozen plugin-mujoco`。配置`SEMANTIC_MUJOCO_WORKDIR`、`SEMANTIC_MUJOCO_ASSET_ROOT`和`MUJOCO_GL`。

依次验证：`GET /healthz`；读取runtime/profile；列出并启动scene；取得instance和robot；读取robot state/sensors；提交短轨迹并轮询终态；最后验证reset、hold、stop。首版仅用Runtime已声明的joint/base trajectory、gripper、stop和hold，不假设支持高频力矩流。

### 2.3 StarryOS/QEMU（hmb）

```bash
source ~/.cargo/env
bash scripts/build-baseline.sh
bash scripts/run-baseline.sh 600
```

确认Guest启动、用户程序运行、`/dev/embodied`可访问且能连接Host。地址和端口全部配置化。三套系统都能冷启动后，把准确命令和健康检查写入README。

## 3. 定义端到端协议（hmb）

在`integration/protocol/`建立schema、错误码和示例，最少包含：

```json
{"version":1,"type":"task","task_id":"demo-001","sequence":1,"ttl_ms":30000,"target":{"x":1.0,"y":0.0}}
{"version":1,"type":"observation","task_id":"demo-001","sequence":2,"pose":{"x":0.2,"y":0.0},"sim_time":1.2}
{"version":1,"type":"action","task_id":"demo-001","sequence":2,"trajectory":{"frame_id":"world","points":[]}}
{"version":1,"type":"result","task_id":"demo-001","status":"completed","metrics":{"guest_us":820}}
```

Host—Guest首版使用“4字节网络序长度＋JSON”，单帧≤64KiB。校验`version/type/task_id/sequence/ttl`；重复Task不重复执行；旧Observation不产生新Action；取消优先。跨机器传TTL和序号，不直接相减两台机器的单调时钟。

状态机固定为`created→accepted→running→completed/failed/cancelled/timed_out`，每个Task只能产生一个终态。

## 4. 实现Semantic Skill（xmj）

在`integration/skill/embodiedos-control/`创建Skill声明、输入/状态/结果模型和入口：接收目标与超时；记录checkpoint；发出manifest声明的`embodiedos.execute` Action；接收feedback/observation；最终返回成功、失败、取消或超时。

Skill不得直接操作MuJoCo、连接Guest或生成轨迹。必须由Pilot真实启动Worker，验证非法输入、正常执行、取消和终态。

## 5. 实现EmbodiedOS Ability（xmj主责）

在`integration/ability/embodiedos-control/`创建manifest，至少注册`ExecuteControl`、`GetExecution`和`StopExecution`。收到ExecuteControl后生成invocation并保存`task_id`，调用Guest Bridge，持续返回accepted/running反馈。取消时先通知Guest，再调用MuJoCo hold/stop，确认后返回cancelled。网络结果未知时返回interrupted/failed，不能伪报成功。

验收标准：Pilot通过AbilityFramework的`/api/task/start`调用该Ability，而不是测试脚本直连。

## 6. 实现Guest Bridge（hmb主责）

Bridge只是Ability与StarryOS的传输适配器：接收Task；维护Guest连接；转发Task/Observation；接收Action/Telemetry；把Action交给MuJoCo客户端；把反馈和终态交回Ability。

维护`task_id→invocation_id→scene_id→robot_id`映射并串行化事件。连接断开后停止发动作并触发hold。第一版限定一个活动机器人和一个活动Task，稳定后再扩展并发。

## 7. 实现StarryOS Guest工作负载（hmb主责，lcr提供控制算法）

Guest Edge Agent依次：接收并校验Task；接收Observation；把sensor/controller任务注册到`/dev/embodied`；根据当前位置与目标生成下一段短轨迹；返回Action及Guest内部耗时；循环至到达、取消或超时；最后注销任务并释放资源。

基线可用确定性比例控制：计算目标方向、限制速度、生成短轨迹。不得在Host替Guest算好轨迹，否则无法证明内核承载机器人负载。为零距离、限速、旧序号和取消编写单元测试。

## 8. 接入MuJoCo闭环（lcr）

封装Semantic现有Runtime API：

```text
Health/Runtime → StartScene → Robots
→ RobotState/RobotSensors/SensorFramesURL
→ SubmitRobotCommand → RobotCommand
→ 新RobotState → 下一轮Observation
```

每轮执行“读取状态→转Observation→发Guest→收Action→校验→转RobotDebugCommand→提交并轮询→读取新状态”。到达条件固定，例如位置误差小于阈值且持续N轮；超时后hold。场景固定layout、seed和初始位置，确保实验可复现。

## 9. 四个联调闸门

### G1：Task通道

Semantic发任务，Pilot启动Skill，Skill发Action，Ability和Guest收到同一`task_id`，Guest返回accepted。

### G2：Guest—MuJoCo闭环

MuJoCo状态进入Guest，Guest计算的轨迹改变机器人位置，循环至少10步。Host不得代算动作。

### G3：正式全链路

从Semantic界面发起任务，依次经过Pilot、Skill、Ability、Bridge、Guest、Runtime和MuJoCo，最终结果返回Semantic；全程用同一`task_id`关联。

### G4：稳定与故障

重置场景后连续运行10次，再分别注入重复Task、TTL过期、Guest断线、Runtime断线和Semantic取消。成功率≥90%，每次只有一个终态，异常时机器人进入hold/stop。通过后打`baseline-e2e`标签，才允许做内核创新。

## 10. 加入内核创新

用Cargo feature或等价开关保留OFF/ON构建：定义HC控制、SC感知、AI推理、BE干扰四类画像；加入准入和运行时间计账；实现LO/HI/RECOVERING；HI模式保障HC并限制AI/BE；补齐AI任务优先级、超时、取消和回收。每个提交先跑专项测试，再跑G1—G4。

固定场景、seed、任务和干扰负载，feature OFF/ON各运行至少30次，输出成功率、deadline miss、P50/P95/P99、CPU利用率、模式切换与恢复时间CSV。报告同时说明收益与开销。

## 11. 适配边缘硬件

记录设备型号、CPU、内存、网络、工具链和启动介质；交叉编译后依次验证hello、网络、Guest Agent和完整链路。Bridge endpoint配置化，QEMU与硬件只切换地址。

验收：Semantic→设备Task、MuJoCo→设备Observation、设备→MuJoCo Action、设备→Semantic Result，以及取消/断线恢复。相同任务在QEMU和设备各运行30次，比较延迟、抖动和资源占用。

若StarryOS不能原生启动，保底拓扑为`Semantic/MuJoCo Host↔边缘设备Bridge↔QEMU StarryOS`。报告必须明确各组件位置，不能把Bridge部署等同于内核硬件支持。

## 12. 一键启动与最终交付

`scripts/`提供环境检查、启动Runtime、启动Semantic、启动QEMU/硬件Guest、注册Skill/Ability、重置场景、运行演示/实验和停止清理。启动顺序：依赖检查→plugin-mujoco→Semantic Server/Pilot→Guest→Ability/Bridge→Skill注册→场景重置→发起任务。停止顺序相反：取消Task→hold→停止Bridge/Guest→停止场景→停止Semantic/Runtime。

由非作者成员在干净环境按README复现。提交包包含源码、版本锁、脚本、测试结果、贡献边界、架构文档、视频和PPT；不得包含密钥、缓存、超大日志或无权分发资产。
