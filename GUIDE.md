# EmbodiedOS-Sim 具体实施指南（按当前代码现状编写）

更新日期：2026-11-18

本指南不是目标架构说明，而是从仓库当前提交开始的实际操作清单。执行顺序固定为：保护已有成果 → 部署并跑通Semantic/MuJoCo → 接入StarryOS闭环 → 补齐内核创新 → 适配边缘硬件 → 提交。

## 1. 当前代码审计结论

固定基线是TGOSKits `dev@3686ff71f00072fdf13edc3785c06a790899d47b`，完整上游树位于`source/tgoskits/`。相对vendor基线，仓库已有约4,700行比赛增量。

### 1.1 已经完成，禁止重复开发

- `embodied` feature及`/dev/embodied`字符设备已接入StarryOS。
- ABI v1已冻结：注册、更新、job边界、模式、buffer、accel、消融共15个ioctl。
- 已有任务画像、700‰项目级准入、运行时间计账、LO/HI/RECOVERING状态机。
- 已有buffer对象池、四类配额、generation句柄和HI模式联动。
- 已有AI job有界队列、关键级排序、取消、超时和软件后端。
- 线程退出会在`task/ops.rs`调用`registry::forget()`。
- 已有6个QEMU用例及证据：runtime、sched、buffer、accel、e2e、ab。
- `tools/analyze/analyze.py`可以统计CSV分位数和deadline miss。

### 1.2 目前真正缺失

- 仓库没有Semantic-Framework、mujoco-runtime、Skill、Ability源码。
- `tools/bridge/`和`tools/replay/`仍为空。
- 没有能通过网络收发Task/Observation/Action/Result的Guest Agent。
- 当前QEMU测试只验证内核内部闭环，不是Semantic—StarryOS—MuJoCo全链路。
- 画像尚未真正接入上游EDF/CBS；当前managed模式不会改变底层调度行为。
- buffer只有对象/配额控制面，没有mmap共享数据面。
- accel是软件定时后端，没有真实NPU；本项目第一阶段不需要真实NPU。

因此，接下来第一优先级不是继续写内核功能，而是冻结当前内核成果并补齐平台闭环。

## 2. 每次开发前的统一检查

在101虚拟机执行：

```bash
cd /home/abyth/rust/EmbodiedOS-Sim
git fetch origin
git status --short
git branch --show-current
git log -5 --oneline
pgrep -af 'run-tests|qemu-system' || true
```

要求：只能在自己的`hmb/lcr/xmj`分支提交；工作区必须干净；不要同时启动两个QEMU测试。单个用例在TCG下可能需要10—20分钟，构建阶段CPU不高不代表卡死。

先保存现有内核基线标签：

```bash
git tag -f kernel-baseline-c5fc41a c5fc41a
git push origin kernel-baseline-c5fc41a
```

三人开始工作前都验证现有用例：

```bash
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-sched
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-e2e
```

预期：sched 35/35、e2e 26/26；若与`evidence/`不一致，先修环境，不继续平台接入。

## 3. 第一步：把平台依赖放入仓库（11月18—19日）

负责人：xmj负责Semantic，lcr负责MuJoCo，hmb审核版本锁。

创建目录：

```text
platform/semantic-framework/
platform/mujoco-runtime/
platform/versions.lock
integration/skill/embodiedos-control/
integration/ability/embodiedos-control/
integration/protocol/
tools/bridge/
```

### 3.1 导入Semantic-Framework

固定已审计提交：

```text
https://github.com/insightos-community/Semantic-Framework
6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7
```

建议使用subtree或不带`.git`的vendor快照，不能只在个人HOME中clone而不入项目。导入后执行：

```bash
cd platform/semantic-framework
go version                 # 需要Go 1.23+
make build
go test ./...
```

构建产物应包括`semantic-server`、`semantic-pilot`和`semantic`。不要修改上游业务代码来绕过注册；本项目扩展优先放`integration/`。

### 3.2 导入MuJoCo Runtime

MuJoCo是独立生态仓库，不在Semantic Go进程中。来源为：

```text
https://github.com/insightos-community/mujoco-runtime
```

先根据Semantic兼容清单确定精确commit，再写入`versions.lock`；不得只写`main/latest`。同步记录Robot Skill SDK、AbilityFramework、Ability Python SDK的兼容版本。大型scene/model资产不普通提交，使用下载脚本和SHA-256。

`versions.lock`最少包含：name、URL、commit、license、用途、导入日期。验收命令：

```bash
test -f platform/semantic-framework/go.mod
test -f platform/mujoco-runtime/README.md
grep -E 'semantic|mujoco|ability|skill' platform/versions.lock
```

当天验收：其他成员全新clone后能够看到两套源码及固定版本，不依赖某个人未说明的目录。

## 4. 第二步：三套系统先独立运行（11月20日）

### 4.1 StarryOS（hmb）

当前脚本已存在，不重写：

```bash
source ~/.cargo/env
FEATURES="starry-kernel/embodied" bash scripts/build-baseline.sh
bash scripts/run-baseline.sh 1200
```

检查日志应有`Welcome to Starry OS!`和`embodied: devfs ready`。注意`build-baseline.sh`当前实际执行rootfs构建；测试用例会按需构建测试内核。

### 4.2 Semantic Server与Pilot（xmj）

在`platform/semantic-framework`执行上游初始化流程：

```bash
make build
make init
make run
```

使用生成的`.output/configs/`，密钥只放未跟踪`.env`。验证：Server HTTP健康；Pilot已连接；数据库可写；Pilot能启动Python Worker。Worker真实启动形式为：

```text
python -m semantic_robot_skill_sdk.worker --skill-dir <skill目录>
```

仅打开Studio页面不算Pilot成功。

### 4.3 plugin-mujoco（lcr）

按Semantic的`configs/runtimes.d/native-mujoco.yaml`配置：

```bash
export SEMANTIC_MUJOCO_WORKDIR=<mujoco-runtime目录>
export SEMANTIC_MUJOCO_ASSET_ROOT=<场景资产目录>
export MUJOCO_GL=egl              # 无GPU界面时按Runtime文档调整
cd "$SEMANTIC_MUJOCO_WORKDIR"
uv run --frozen plugin-mujoco
```

默认地址`http://127.0.0.1:8090`。依次探测：

```bash
curl -f http://127.0.0.1:8090/healthz
curl -f http://127.0.0.1:8090/api/v1/runtime
curl -f http://127.0.0.1:8090/api/v1/runtime-profiles
curl -f http://127.0.0.1:8090/api/v1/scenes
```

然后通过Runtime文档启动固定scene，取得`instance_id`、`robot_id`，验证state、sensors、短轨迹、hold、reset和stop。把经过实测的curl请求保存到`scripts/smoke-mujoco.sh`，不要在Guide中猜JSON字段。

当天验收：三套系统分别启动和停止，各自产生明确健康输出。

## 5. 第三步：冻结项目通信协议（11月21日）

负责人：hmb维护schema，lcr/xmj评审。

在`integration/protocol/`创建：

```text
task.schema.json
observation.schema.json
action.schema.json
result.schema.json
error-codes.md
examples/
```

首版只做一个“底盘移动到二维目标”场景。四类消息的最小字段：

```json
{"version":1,"type":"task","task_id":"demo-001","sequence":1,"ttl_ms":30000,"target":{"x":1.0,"y":0.0}}
{"version":1,"type":"observation","task_id":"demo-001","sequence":2,"pose":{"x":0.2,"y":0.0,"yaw":0.0},"sim_time":1.2}
{"version":1,"type":"action","task_id":"demo-001","sequence":2,"linear":0.2,"angular":0.0,"valid_for_ms":100}
{"version":1,"type":"result","task_id":"demo-001","status":"completed","reached":true,"guest_us":820}
```

Host—Guest使用4字节网络序长度＋UTF-8 JSON，单帧≤64KiB。必须校验版本、类型、`task_id`、序号和TTL。重复Task不重复执行；旧Observation不产生Action；每个Task只有一个终态；取消优先。

写`protocol-test`，至少覆盖合法往返、截断帧、超长帧、错误版本、重复sequence和未知类型。协议通过评审后才允许两端分别实现。

## 6. 第四步：实现Host Bridge的MuJoCo半链路（11月22—23日）

负责人：lcr，代码放`tools/bridge/`，不要放进StarryOS内核。

首版建议Python，目录：

```text
tools/bridge/
├── requirements.txt
├── config.example.yaml
├── protocol.py
├── mujoco_client.py
├── guest_server.py
├── task_session.py
└── main.py
```

`mujoco_client.py`只封装Semantic现有Runtime API：health、start/reset scene、robots、robot state、robot sensors、submit command、poll command、hold/stop。不要直接import MuJoCo Python库绕过Runtime，否则不是Semantic平台链路。

先不用Semantic，也不用Guest：用固定Action驱动Runtime，循环“读状态→发短轨迹→轮询完成→读新状态”10次。验收机器人位置发生变化，reset后回到确定初值。保存`scripts/test-mujoco-loop.sh`。

## 7. 第五步：实现StarryOS Guest Agent（11月22—24日）

负责人：hmb主责通信与内核ABI，lcr提供控制算法。

当前仓库没有`apps/starry/embodied-runtime`，因此先创建一个最小C程序，建议放：

```text
source/tgoskits/apps/starry/embodied-runtime/
├── CMakeLists.txt
├── include/embodied_uapi.h
└── src/main.c
```

`embodied_uapi.h`必须从当前`abi.rs`逐项对齐，复用现有QEMU测试中的结构和`_Static_assert`，不要复制旧文档中的句柄描述。

Agent执行顺序：

1. 打开`/dev/embodied`并`GET_VERSION`，不是v1立即退出。
2. 连接Host Bridge，发送hello/capability。
3. 收到Task后，为controller线程提交HC画像并REGISTER。
4. 收到Observation后调用JOB_BEGIN。
5. 在Guest内计算比例控制：位置误差→限幅线速度/角速度。
6. 调用JOB_END，读取GET_MODE和文本统计。
7. 发送Action和guest内部耗时。
8. 收到取消或终态后UNREGISTER并关闭连接。

第一版不传图片，只传机器人状态摘要；控制必须在Guest计算，Host不能提前算好Action。

先在普通Linux编译运行协议/控制单测，再接入StarryOS rootfs。参考现有`test-suit/.../embodied-runtime/src/main.c`的REGISTER/JOB_BEGIN/JOB_END代码，避免重新发明ABI调用。

验收：Host发三组Observation，Guest返回方向正确且限幅的Action；`cat /dev/embodied`中`jobs_completed`递增。

## 8. 第六步：跑通Guest—MuJoCo多步闭环（11月24—25日）

负责人：hmb+lcr。

Bridge维护唯一活动会话：

```text
task_id → scene_instance_id → robot_id → guest_connection
```

每轮严格执行：

1. Runtime读取RobotState；
2. Bridge转换为Observation并发Guest；
3. Guest在StarryOS内计算Action；
4. Bridge校验task_id、sequence、TTL和限幅；
5. Action转换成Runtime支持的短base/joint trajectory；
6. SubmitRobotCommand并轮询终态；
7. 读取新状态，进入下一轮；
8. 误差小于阈值且连续N轮满足则completed；超时/断线则hold并failed。

先完全绕开Semantic运行。固定layout、seed、目标和阈值，连续运行5次。验收日志必须同时出现Guest的JOB边界、Runtime command id和机器人状态变化。

## 9. 第七步：实现Semantic Skill与Ability（11月25—27日）

负责人：xmj，hmb提供Bridge API，lcr提供Runtime字段。

### 9.1 Skill

在`integration/skill/embodiedos-control/`创建manifest、输入/状态/结果模型和入口。Skill只做：接收目标→checkpoint→发出声明的`embodiedos.execute` Action→接收feedback→返回终态。

Skill禁止直接连MuJoCo和Guest。必须由Pilot用`semantic_robot_skill_sdk.worker`启动。

### 9.2 Ability

在`integration/ability/embodiedos-control/`使用兼容的Ability Python SDK建立manifest和实现，至少公开：

- `ExecuteControl`：创建Bridge task并立即返回invocation；
- `GetExecution`：返回feedback、observation和终态；
- `StopExecution`：通知Bridge取消并等待hold结果。

Pilot通过AbilityFramework的实例代理和`/api/task/start`调用Ability；不得把任意HTTP服务冒充已注册Ability。Ability内部可调用Bridge的本地HTTP/Unix socket接口，但这个接口只是项目适配层。

分三次验收：

1. Skill→假Ability：验证Pilot生命周期；
2. 真Ability→假Bridge：验证Action和取消；
3. 真Skill→真Ability→真Bridge：完整接入。

## 10. 第八步：Semantic正式全链路验收（11月28—30日）

启动顺序固定：

```text
1 plugin-mujoco
2 Semantic Server
3 semantic-pilot / AbilityFramework
4 QEMU StarryOS + Guest Agent
5 Host Bridge
6 注册Ability和Skill
7 reset场景
8 从Semantic发起任务
```

完整链路必须是：

```text
Semantic Server → Pilot → Skill → AbilityFramework → EmbodiedOS Ability
→ Bridge → StarryOS Guest → /dev/embodied → Guest Action
→ Bridge → Semantic Runtime API → plugin-mujoco → MuJoCo
→ RobotState → Bridge → Guest → Result/Feedback → Pilot → Server
```

四个门禁：

- G1：同一`task_id`到达Skill、Ability、Bridge和Guest。
- G2：Guest计算的Action真实改变MuJoCo状态，至少10轮。
- G3：completed/failed/cancelled能回到Semantic。
- G4：reset后连续10次成功率≥90%；重复Task、TTL、Guest断线、Runtime断线、取消都有唯一终态并hold。

通过后打`baseline-e2e`标签。11月30日前未通过，停止所有新内核功能。

## 11. 第九步：补齐真正能产生对比的内核创新（12月1—10日）

### 11.1 先接上游EDF/CBS（hmb，最高优先级）

当前`embodied/sched/admission.rs`只维护项目级ΣC/T账本，REGISTER后线程调度策略没有改变。需要沿上游现有接口核对：

```text
components/ax-task/src/sched/
os/StarryOS/kernel/src/task/thread.rs
os/StarryOS/kernel/src/task/scheduler_task.rs
os/StarryOS/kernel/src/syscall/task/schedule.rs
```

实现目标：画像准入成功后，把period/runtime/deadline映射到上游Deadline/CBS实体；UPDATE只在安全边界替换；UNREGISTER/exit释放；受管任务不能用`sched_setscheduler`绕过准入。优先写适配层，不直接改上游调度算法。

验收：相同干扰下managed组deadline miss显著区别于fair组；feature OFF保持上游行为。

### 11.2 把真实工作负载接入现有机制（lcr）

不要重写buffer对象池。先让Guest sensor/controller真正调用现有ioctl。若闭环需要大帧，再为`/dev/embodied`实现受限mmap或memfd引用数据面，并补充owner、mapping、in-flight和退出释放；小型RobotState继续走socket，避免为演示过度设计。

### 11.3 AI job联动（xmj）

现有accel软件后端已经够做仿真实验。把Guest的模拟推理任务提交ACC_SUBMIT并查询终态；在HI模式验证AI/BE拒绝或降级。除非已获得真实NPU设备，不把软件后端表述为硬件加速。

### 11.4 A/B/C实验

固定场景、seed、任务和干扰：

- A：feature OFF/fair；
- B：上游原生Deadline/CBS，使用相同HI预算；
- C：B＋画像准入＋LO/HI＋buffer/accel联动；
- C-S：打开`ABLATION_SCHED_LINK`，只有调度模式没有下游联动。

每组至少30个独立run，使用`scripts/run-exp.sh`和`tools/analyze/analyze.py`，保存deadline miss、P50/P95/P99、成功率、模式切换、恢复时间和CPU利用率。现有`evidence/g0-ab-baseline.csv`只能作为早期证据，不能代替接线后的正式数据。

## 12. 第十步：边缘硬件适配（12月11—15日）

先写`docs/hardware-target.md`记录设备型号、CPU架构、内存、网卡、启动介质和工具链。依次完成：交叉编译hello→网络连通→运行Guest Agent→访问`/dev/embodied`→接全链路。Bridge endpoint必须配置化，切换QEMU/硬件时不改协议代码。

相同任务在QEMU和硬件各运行30次，对比延迟、抖动和资源占用。若StarryOS不能原生启动，12月13日切换保底拓扑：`Semantic/MuJoCo Host↔边缘设备Bridge↔QEMU StarryOS`，并在报告中明确这不是内核原生硬件支持。

## 13. 一键脚本和最终交付（12月16—20日）

新增并验证：

```text
scripts/check-env.sh
scripts/start-mujoco.sh
scripts/start-semantic.sh
scripts/start-guest.sh
scripts/start-bridge.sh
scripts/register-components.sh
scripts/run-demo.sh
scripts/stop-all.sh
```

脚本不得硬编码密钥和个人绝对路径；配置放`.env.example`和`config.example.yaml`。`stop-all.sh`顺序为取消Task→hold机器人→停止Bridge/Guest→停止scene→停止Semantic/Runtime，避免QEMU或机器人状态残留。

最终由非作者成员在干净clone中按README复现，检查：版本锁、许可证、构建、全链路、故障路径、A/B/C数据、边缘部署、贡献地图、视频和PPT。12月19日冻结并上传，下载提交包重新验证；12月20日只处理提交平台异常。

## 14. 三人接下来立即执行的第一张任务单

### hmb

1. 给当前内核打baseline标签并复跑sched/e2e。
2. 建`integration/protocol`四类schema及测试。
3. 创建Guest Agent，先完成GET_VERSION、REGISTER、收Observation、回Action。
4. 与lcr联调Guest—MuJoCo；基线通过后再做EDF/CBS接线。

### lcr

1. 固定并导入mujoco-runtime及资产版本。
2. 完成health/scene/robot/state/command/reset六个探针。
3. 在`tools/bridge`实现RuntimeClient封装和多步仿真循环。
4. 给hmb提供确定性比例控制参数和轨迹转换规则。

### xmj

1. 导入并构建固定Semantic-Framework。
2. 列清Skill SDK、AbilityFramework、Ability SDK兼容版本并写`versions.lock`。
3. 先做最小Skill→假Ability，再实现正式EmbodiedOS Ability。
4. 将Bridge反馈映射为Pilot execution feedback/terminal，并负责Semantic端演示。

三人每天结束前只需更新PR验收结果，不再新增重复的日报目录。任何人修改ABI、协议或Runtime字段，都必须同时通知另外两端并更新测试。
