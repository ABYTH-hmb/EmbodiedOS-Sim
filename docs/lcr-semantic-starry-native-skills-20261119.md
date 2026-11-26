# Semantic Studio 抽象指令接入 StarryOS

## 现象和原因

「拿起物体tote-large-smoke」是一个目标描述。Linux 上的 Semantic Studio 让 DeepSeek Flash 选择已安装的 `grasp-object@0.4.23`，并把 `tote-large-smoke` 填入技能的目标。旧实现只在 `starry-control@0.2.1` 的 Worker 内主动连接 StarryOS。原生 `grasp-object`、`semantic-navigation`、`place-object` 由 Pilot 直接派发 Ability，绕过了桥接。旧执行 `rex-8932bf1e-d62b-49b5-9411-b7bba5bc5fd1` 是原生抓取完成的一个例子。

## 当前流程

1. 在 Semantic Studio 输入自然语言。Linux 中的 DeepSeek Flash 根据实际场景、技能契约和用户目标产生结构化技能调用。用户在 Studio 审批。
2. 支持 StarryOS 的 MuJoCo Pilot 提交已批准执行的技能、对象和目标位置。桥接核对任务 ID、项目、机器人、仿真实例与代际。协议发送目标引用和请求摘要，完整输入保存在 Linux 记录。
3. 每个 Ability 动作由 Pilot 先请求 StarryOS 决策。guest 检查任务目标和动作编号，输出下发、等待、恢复或停止推进。一个物理动作还有未确认的结果时，guest 会拒绝另一条新物理动作。StarryOS 失联时，待下发动作失败，Pilot 不直接放行。
4. 收到回执后，Pilot 调用 Linux 的 Ability Framework。原生技能复用场景定位、路径生成、运动学、接触与负载验证。MuJoCo 推进物理仿真，动作在 Studio 展示。Pilot 把确认后的状态回送 StarryOS，最后用 guest 回执确认任务收尾。
5. 用户点击停止时，Pilot 仍可直接走原有的制动和安全保持流程，无需等待 QEMU 或桥接恢复。

共用接入点覆盖此仿真 Pilot 的原生 Robot Skill，也适用于 Studio 工作流下发的技能。基础步进和绿色目标像素处理继续由原来的 StarryOS 程序计算。原生抓取的几何、逆运动学以及 MuJoCo 物理在 Linux。新的任务状态机位于 StarryOS 用户态 Edge Agent，本次未改内核。开放问答没有机器人动作，其他车型、未安装技能和真机控制需要相应能力。

## 使用

打开 [Semantic Studio](http://localhost:3000/)，使用当前项目的 R1 Pro Robot Agent，在仿真面板查看机器人和箱子。当前场景为 `layout_smoke`。从初始位置演示时，以下四句依次发送，每一步等待审批并确认完成。

1. 「导航到物体 tote-large-smoke 的抓取工位，到达后先停下。」
2. 「拿起物体tote-large-smoke」
3. 「保持抓住 tote-large-smoke，导航到 pallet-b-slot-r1-c1 的放置工位。」
4. 「把手中的 tote-large-smoke 放到 pallet-b-slot-r1-c1。」

续接持物任务时，保留同一对话并附上先前抓取的 `rex-...` 执行号。验收中，新对话里的模型使用地图上仍在源位置的旧位姿，又把 `holding_object=null` 解读为夹具空载。实际 MuJoCo 快照显示物体持续被双侧夹具托住。附上抓取 ID 后，模型读取了可验证的 `held_object`，原生携物技能再以实时负载和物体观测复核。本机的 Robot Agent 说明也已更新。

重启整套服务时，先在单独的 Ubuntu 终端运行 `python3 -u /home/oslab/core_race/EmbodiedOS-Sim/tools/bridge/deepseek_transport.py`。端口 18468 已有该转发时，继续用现有进程。初装或更新 Semantic 发布包后，先从这个工作区构建并部署已接入的 MuJoCo Pilot。现有安装的原始副本保存在 `/home/oslab/core_race/Semantic-Framework/.output/starry-control/semantic-pilot.release-original`。

```bash
cd /home/oslab/core_race/Semantic-Framework
export PATH="$HOME/.local/opt/go-1.25.4/bin:$PATH"
CGO_ENABLED=0 go build -o .output/starry-control/semantic-pilot ./cmd/semantic-pilot
bundle="$HOME/.local/share/semantic/current/robot-bundles/r1pro-mujoco-0.5.0-dev/bin"
install -m 755 .output/starry-control/semantic-pilot "$bundle/.semantic-pilot.starry-next"
mv -T "$bundle/.semantic-pilot.starry-next" "$bundle/semantic-pilot"

source ./semantic-env.sh
SEMANTIC_STARRY_CONTROL=1 HTTPS_PROXY=http://127.0.0.1:18468 \
  NO_PROXY=127.0.0.1,localhost semanticctl start
```

这台电脑的 `semantic-env.sh` 已默认给本机启动环境启用该开关。如果 Semantic 正在运行且启动时没有 `SEMANTIC_STARRY_CONTROL=1`，先在 Studio 结束任务与仿真，再运行 `semanticctl stop` 和上面的启动命令。激活目标项目、启动 R1 Pro 场景，等 Pilot 在线。新安装还需要将 [Robot Agent 说明](/home/oslab/core_race/EmbodiedOS-Sim/tools/bridge/control-skill/studio-robot-instructions.md) 合入 `$HOME/.local/share/semantic/configs/agents/robot/AGENT.md`。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
run="build/starry-control/session-$(date +%Y%m%d-%H%M%S)"
CARGO_PROFILE_RELEASE_LTO=false CARGO_BUILD_JOBS=1 \
  python3 -u tools/bridge/serve_control.py --out "$run"
```

等到 `STARRY_CONTROL_READY skill=starry-control@0.2.1`。切换项目时先结束当前任务，激活并运行目标项目的兼容场景。桥接在下一次任务开始时重新绑定。Studio 的 Robot Execution 面板显示执行进度，Physics Viewer 显示实际动作。

## 实测

用原生 Studio WebSocket 发送自然语言并走平台审批。新会话采用 `deepseek-flash`，同一场景实例为 `1780f09c-7f96-4ad1-aebd-ab2e6291e5e7`，代际为 1。

| 指令 | 执行 ID | guest 回执 | MuJoCo 检查 |
| --- | --- | ---: | --- |
| 保持 | `rex-a169c139-4778-42d6-9c70-087ba77d5db1` | 2 次任务回执，另有 1 次保持回执 | 底盘保持起点 |
| 导航到抓取工位 | `rex-6c220429-b004-4f4d-a295-cf98767cbcde` | 16 次，含 1 个物理动作放行 | `reached=true` |
| 拿起指定箱子 | `rex-1208c9ae-6855-42e0-8602-cd852e06aaf1` | 58 次，含 11 个物理动作放行 | 箱子高度由 0.3196 m 到 0.6292 m，双夹具检测到接触，结果为 `held_object` |
| 携物导航到放置工位 | `rex-243b0eba-75a9-45ac-b938-ddb830ef7f07` | 28 次，含 1 个物理动作放行 | 保持双侧抓持并到达，`reached=true` |
| 放置指定箱子 | `rex-475c6a76-2ece-4ef5-b3e5-77c6702cab67` | 48 次，含 9 个物理动作放行 | 稳定 1000 ms，平面位置误差约 1.33 mm，夹具已空，箱子在 `pallet-b` 上 |
| 暂停 QEMU 后请求后退 1 cm | `rex-528c9ba9-01b3-4e72-ad94-d8174546bf30` | 开始决策超时，无放行 | Studio 记录 `STARRY_BEGIN_FAILED`，实测底盘位置差小于 1 mm。恢复 QEMU 后保持成功 |

QEMU 协议测试 1/1 通过，包括目标被替换、上一步未结束、已确认失败后恢复、结果确认及收尾。Go 的 Pilot 测试覆盖放行、要求等待、回执类型错误三种情况，只有放行时调用了物理 Ability。回归测试也覆盖技能内部发起的停止，确认 guest 收到结束反馈后可以重新规划。

原始证据目录位于

```text
/home/oslab/core_race/EmbodiedOS-Sim/build/starry-control-evidence/native-skills-20261119-000911/evidence
```

- `studio-grasp-1795018259.json` 包含模型提交的技能参数、平台执行结果和前后仿真快照。
- `mission-rex-1208c9ae-6855-42e0-8602-cd852e06aaf1.jsonl` 包含任务目标、每条请求、StarryOS 回执和对应物理动作。
- 在同一目录的 `qemu.log` 中搜索 `task_id=starry-ad18c6da390f32717cee`，可逐条对应抓取回执。用 `guest.json` 中的具身设备 ABI 和源码摘要核对运行版本。
- `studio-place-1795018445.json` 记录最终槽位、位姿、稳定性及释放结果。

### 最终版本复验

修复技能内部停止与重新规划的反馈后，更换 Pilot 并重新启动测试场景 `5e4d53f3-8856-46d2-a34e-c4d924d820e4`。空载导航、抓取、携物导航、放置再次完成，分别有 16、58、28 和 52 条 guest 回执，逐条与本轮 QEMU 串口日志匹配。最终放置误差约 1.62 mm，确认稳定 1000 ms，夹具为空。核对运行中 Pilot 的 SHA-256 与最新构建相同。当前 Studio 保留的是本轮放置后的画面。

本轮汇总与链接索引见 `/home/oslab/core_race/EmbodiedOS-Sim/build/starry-control-evidence/native-skills-final-20261119-002302/evidence/acceptance.json`。本轮原句抓取执行是 `rex-04e03cff-cfac-459d-a7a1-ee0a6feeaec3`，guest 任务为 `starry-60bad51c34b9fd618d9c`，放置执行是 `rex-bda04527-eca6-4ea8-a62a-5aaf4ed31bdc`。

## 变更文件

| 仓库 | 文件 | 内容 |
| --- | --- | --- |
| Semantic-Framework | `cmd/semantic-pilot/main.go`、`internal/pilot/runtime.go`、`internal/pilot/starry.go` | 本机仿真开关、动作分发和反馈接入、回执校验 |
| Semantic-Framework | `internal/pilot/starry_test.go` | 缺少适当 guest 回执时阻止物理 Ability |
| EmbodiedOS-Sim | `edge-agent/main.c`、`mission.c`、`mission.h` | guest 任务状态、目标和动作关联、下发和收尾 |
| EmbodiedOS-Sim | `tools/bridge/mission.py`、`serve_control.py`、`verify.py`、QEMU 测试 CMake | 转发、项目绑定、证据、协议测试和构建摘要 |
| EmbodiedOS-Sim | `tools/bridge/control-skill/studio-robot-instructions.md` | 原生技能选择、持物任务的上下文 |

## 名词

- **Studio** 是 Semantic-Framework 自带的网页，集成对话、工具审批、执行记录和 Physics Viewer。
- **Pilot** 是 Linux 的机器人执行服务，加载 Robot Skill、调用 Ability，并管理执行终态和停止。
- **Robot Skill** 是面向目标的技能，例如抓取。**Ability** 是它分步使用的能力，例如移动末端、闭合夹具、确认负载。
- **Guest** 指 QEMU 中运行的 StarryOS。**Host** 指承载 QEMU、Semantic 与 MuJoCo 的 WSL Ubuntu。
- **ABI** 是应用二进制接口。Edge Agent 用它确认运行的内核暴露了预期具身设备接口。
- **SHA-256** 是摘要算法，用于关联 Pilot 提案或结果与 guest 回执。
