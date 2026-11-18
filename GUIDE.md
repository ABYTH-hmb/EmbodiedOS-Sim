# EmbodiedOS 平台—仿真—内核全链路操作指南

本指南配合`PLAN.md`使用。所有代码进入同一个`EmbodiedOS-Sim`仓库；TGOSKits、Semantic-Framework和MuJoCo Runtime分别保留固定上游commit与许可证记录。

## 1. 开始前检查

```bash
cd /home/abyth/rust/EmbodiedOS-Sim
git status --short
git fetch origin
git branch -avv
git log --oneline --graph --decorate --all -20
```

当前各分支已有不同提交。先确认工作区干净，通过PR合并公共基线；不强推、不覆盖其他成员文件。不要运行会覆盖`source/tgoskits`增量的同步命令。

## 2. 导入平台源码

建议把固定版本以`git subtree`导入，或使用不含`.git`目录的vendor快照。第一次导入前核对许可证、仓库大小和Git LFS资产。

```text
platform/semantic-framework/
platform/mujoco-runtime/
platform/versions.lock
```

`versions.lock`至少记录名称、上游URL、commit、许可证和导入时间。场景模型和大型网格不直接普通Git提交；使用Git LFS，或在下载脚本中记录URL和SHA-256。若Semantic实际运行依赖其他源码仓库，逐项确认后放入`platform/`，不要只靠本机已安装但仓库中没有说明的组件。

## 3. 三套系统分别启动

### hmb：StarryOS/QEMU

```bash
cd /home/abyth/rust/EmbodiedOS-Sim
source ~/.cargo/env
bash scripts/build-baseline.sh
bash scripts/run-baseline.sh 600
```

确认guest可运行现有负载、访问`/dev/embodied`并建立到host的TCP连接。现有启动脚本可能结束匹配的QEMU进程，运行前确认没有队友正在使用。

### lcr：MuJoCo Runtime

从`platform/mujoco-runtime`固定版本README和代码确认实际启动命令、状态查询、动作命令、场景加载和重置接口。先完成四个独立探针：启动场景、查询状态、发送动作、重置场景。把验证过的命令和端点写入根README。

如果Runtime只有轨迹级接口，第一版让guest生成短轨迹或速度目标；不要在没有实际接口的情况下假设支持高频力矩控制。

### xmj：Semantic

从`platform/semantic-framework`固定版本启动Server和Pilot，检查实际端口、健康状态和Skill/Ability注册方式。只启动Server不算完成；必须让自定义Skill能被发现、执行、取消并返回结果。配置、密码和模型密钥放本地忽略文件或环境变量。

## 4. 项目协议

协议代码集中在`integration/protocol/`，包括schema、示例和错误码。第一版动作限制为`start_demo`、`cancel_task`和状态查询。

任务示例：

```json
{"version":1,"task_id":"demo-001","sequence":1,"action":"start_demo","ttl_ms":30000,"target":{"x":1.0,"y":0.0}}
```

仿真观测示例：

```json
{"version":1,"task_id":"demo-001","sequence":12,"type":"observation","pose":{"x":0.2,"y":0.0},"obstacles":[]}
```

guest动作示例：

```json
{"version":1,"task_id":"demo-001","sequence":12,"type":"action","velocity":{"linear":0.2,"angular":0.0}}
```

结果示例：

```json
{"version":1,"task_id":"demo-001","status":"completed","result":{"reached":true,"device_read":true},"error":null}
```

TCP帧使用4字节网络字节序长度前缀，控制消息最大64KiB。每条消息校验版本、长度、类型、task_id、sequence和TTL。重复sequence不重复执行；过期任务返回`expired`。地址和端口通过配置指定，不能把`10.0.2.2`当作所有环境的固定事实。

## 5. 分阶段联调

### A. Task通道

xmj让Semantic Skill调用Gateway；hmb让Edge Agent接收任务并返回确认。验收是Semantic执行记录与guest打印相同`task_id`。

### B. Simulation通道

lcr让simulation-adapter读取MuJoCo状态并发送Observation；hmb让guest基于观测运行Controller生成Action；lcr把Action转换为Runtime实际支持的命令。先绕过Semantic连续运行多个step，确认场景位置确实变化。

### C. 完整闭环

Semantic下发目标后，Gateway创建task上下文并启动仿真循环；guest每轮接收观测、执行工作负载、读取或调用`/dev/embodied`、返回动作；MuJoCo更新状态；达到目标或超时后，Gateway把结果交给Semantic Skill。四个通道使用同一task_id。

### D. 失败路径

分别测试重复任务、非法消息、任务TTL过期、guest断开、MuJoCo断开和Semantic取消。失败后清理task上下文，场景进入已记录的停止/保持状态，不返回虚假的成功。

## 6. 代码所有权

```text
hmb
├── integration/protocol/
├── source/tgoskits/apps/starry/embodied-runtime/edge-agent/
└── StarryOS内核接入和最终集成

lcr
├── platform/mujoco-runtime/中的项目适配修改
├── integration/simulation-adapter/
└── guest workloads与观测/动作闭环

xmj
├── platform/semantic-framework/中的Skill/Pilot修改
├── integration/semantic-skill/
├── integration/gateway/
└── 平台部署、结果回传、报告和演示
```

跨目录修改先通知Owner。协议变更必须同步更新Semantic、Gateway、simulation-adapter、Edge Agent及其测试。

## 7. 闭环后的内核创新

连续5次全链路成功并由另一成员冷启动复现后：hmb接入真实Deadline/CBS策略和CPU运行时间计账；lcr接入memfd共享映射、SPSC ring和引用释放；xmj完善AI job所有权、终态回收、取消和故障。每项增强合入后重跑专项测试和完整闭环。

## 8. 最少交付材料

README包含依赖版本、三平台启动顺序、一键演示和故障排查；`results/`保存关键原始CSV、汇总和图表；`platform/versions.lock`与贡献说明区分上游和自主代码；演示展示Semantic任务、MuJoCo真实状态变化、guest执行及内核统计。12月19日完成上传和下载回验。
