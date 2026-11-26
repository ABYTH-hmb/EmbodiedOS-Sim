# Semantic-Framework 与 StarryOS 连接、启动和使用报告

2026 年 11 月 24 日。本报告汇总本机基础动作、视觉对准、Pilot常驻快路径和原生机器人技能接入，以 `starry-control@0.3.0` 及已接入 StarryOS 的 MuJoCo Pilot 为准。

## 1. 连接方式和职责

使用 Semantic-Framework 自带的 [Studio](http://localhost:3000/)。在活动项目选择 R1 Pro 的 Robot Agent，输入自然语言并审批工具调用。Semantic Server 通过 DeepSeek API 把文字转换为结构化技能调用。运行在 Ubuntu 的 Pilot 承接任务，Linux 桥接将相关数据送给 QEMU 内的 StarryOS。StarryOS 用户态程序回送控制结果，Ubuntu 把结果交给 MuJoCo 仿真，Studio 显示执行状态和三维画面。

| 运行位置 | 负责的工作 |
| --- | --- |
| Windows 浏览器 | 显示 Studio、审批卡、执行记录和 Physics Viewer |
| WSL Ubuntu | 运行 Semantic Server、Web Gateway、Pilot、技能 Worker、桥接和 MuJoCo。负责项目绑定、模型调用、技能编排、坐标转换、物理仿真、渲染和反馈 |
| DeepSeek 服务 | 实际执行 `deepseek-flash` 模型推理，从对话提取目标和参数 |
| QEMU 的 StarryOS guest | 运行 `/usr/bin/embodied-edge-agent`。计算基础动作的下一段目标、基于像素的转向以及原生技能每步的下发决策 |

基础控制回执可以直接给出下一个位置或角度。原生技能的回执给出任务状态和对具体动作的下发决定。原生技能的路径、逆运动学、接触与负载验证由 Ubuntu 现有技能和 Ability 执行。新增的分段计算、视觉处理和任务状态机位于 StarryOS 用户态。本次连接使用现有的 `/dev/embodied` 接口验证 guest 身份。

| 端口 | 作用 |
| --- | --- |
| `3000` | Studio 与平台 API 入口 |
| `8034`、`8035` | Semantic Server 的 HTTP、WebSocket 端口 |
| `8036` | 本机 MuJoCo Runtime 默认端口，提供场景状态和相机 |
| `18463` | Linux 桥接接收 StarryOS 控制连接，QEMU guest 使用 `10.0.2.2:18463` |
| `18464` | Pilot 和 Worker 的本机 HTTP 回调，处理 `/control/skill-step`、`/control/run` 和 `/control/stop` |
| `18467` | StarryOS 独立 RGB 图像连接 |
| `18468` | 本机 DeepSeek HTTPS 转发，仅用于对接上游模型服务 |

## 2. 如何从头启动

使用 Ubuntu 终端。也可以在各 PowerShell 窗口先运行 `wsl.exe -d Ubuntu-20.04-D`，进入 Ubuntu 后再执行 Bash 命令。本机两个仓库位于 `/home/oslab/core_race`，已有 Semantic 发布包、Rust、RISC-V 交叉工具链和 QEMU。各终端变量独立，示例中的 `run` 与桥接启动命令在同一个终端执行。

先用以下命令区分各服务。某一层已经正常监听时，继续使用原进程。

```bash
ss -ltnp | grep -E ':(3000|8034|8035|8036|18463|18464|18467|18468)[[:space:]]'
```

### 2.1 启动 DeepSeek 转发

本机曾遇到模型 HTTPS 请求受网络分段影响的问题，因此部署了本机转发。若 `18468` 空闲，在终端一运行下列命令，等出现 `DeepSeek TLS tunnel ready`。若端口已由自己的 `deepseek-proxy.py` 监听，使用已有实例。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
python3 -u scripts/deepseek-proxy.py
```

转发仅连接 `api.deepseek.com:443`。Semantic 客户端继续验证 DeepSeek 官方 TLS 证书。本机模型配置如下。

| 配置 | 值 |
| --- | --- |
| 提供方和接口组件 | `deepseek`、`openai`，使用兼容接口 |
| Base URL | `https://api.deepseek.com/v1` |
| Studio 默认端点 ID | `deepseek-v4-flash` |
| 请求发送的模型名 | `deepseek-flash` |
| Robot Agent 模型策略 | 继承系统默认，当前角色推理档位为 `low` |
| 密钥 | 设置中的 `deepseek` 服务密钥，或启动环境的 `SEMANTIC_LLM_API_KEY_DEEPSEEK` |

旧对话可能保留模型覆盖值。若希望都用 Flash，在 **设置 → 模型** 确认系统端点，在 Agent 策略选择继承默认，并检查当前对话是否另选过端点。

### 2.2 启动 Semantic、场景和 Pilot

终端二运行以下命令。本机 `semantic-env.sh` 默认设置 `SEMANTIC_STARRY_CONTROL=1`，使修改过的 MuJoCo Pilot 使用 StarryOS。

```bash
cd /home/oslab/core_race/Semantic-Framework
source ./semantic-env.sh
SEMANTIC_STARRY_CONTROL=1 HTTPS_PROXY=http://127.0.0.1:18468 \
  NO_PROXY=127.0.0.1,localhost semanticctl start
```

打开 [Studio](http://localhost:3000/)，激活目标项目，启动 **R1 Pro 拆码垛** 场景。原生技能完整搬运复验用的是 `layout_smoke`。基础控制可使用同一场景键下的兼容布局，例如 `layout001`。等待场景显示运行、设备 `r1_pro_tote_gripper-1` 的 Pilot 在线。初始账号信息可在本机用 `semanticctl welcome` 查看。

在队友的环境中，先按[桥接 README](../tools/bridge/README.md)将 [Pilot 源码补丁](../tools/bridge/semantic-pilot.patch)应用到 Semantic-Framework 的兼容基线。

如果刚重装或更新 Semantic 发布包，先确认本机的 MuJoCo bundle 使用带改动的 Pilot。需要重新部署时，在 Semantic 和场景离线的状态下运行下列命令。首次替换前保留原版文件。本机先前的原版备份位于 `.output/starry-control/semantic-pilot.release-original`。将 EmbodiedOS-Sim 的 `tools/bridge/skill/studio-robot-instructions.md` 合入安装目录下的 `configs/agents/robot/AGENT.md` 中同名章节，供 Studio 模型选择动作。已配置的本机只需在发布包覆盖修改时重新部署。

```bash
cd /home/oslab/core_race/Semantic-Framework
export PATH="$HOME/.local/opt/go-1.25.4/bin:$PATH"
bundle="$HOME/.local/share/semantic/current/robot-bundles/r1pro-mujoco-0.5.0-dev/bin"
(
  set -e
  mkdir -p .output/starry-control
  CGO_ENABLED=0 go build -o .output/starry-control/semantic-pilot ./cmd/semantic-pilot
  if [ ! -e .output/starry-control/semantic-pilot.release-original ]; then
    cp -p "$bundle/semantic-pilot" .output/starry-control/semantic-pilot.release-original
  fi
  install -m 755 .output/starry-control/semantic-pilot "$bundle/.semantic-pilot.starry-next"
  mv -T "$bundle/.semantic-pilot.starry-next" "$bundle/semantic-pilot"
)
```

### 2.3 启动桥接和 StarryOS

终端三运行，给 `--out` 一个尚未存在的新目录。桥接从本机安装的 `configs/secrets.json` 读取平台登录配置，默认使用回环地址访问 API。脚本会启动 RISC-V QEMU、核对 guest 握手并安装当前桥接技能。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
run="build/starry-control/session-$(date +%Y%m%d-%H%M%S)"
CARGO_PROFILE_RELEASE_LTO=false CARGO_BUILD_JOBS=1 \
  python3 -u tools/bridge/serve_control.py \
    --api http://127.0.0.1:3000/api/v1 \
    --camera-origin http://127.0.0.1:8036 \
    --out "$run"
```

看到 `STARRY_CONTROL_READY skill=starry-control@0.3.0` 后，保留该终端，并记住 `--out` 目录。首次构建或准备 rootfs 较慢时，可以在该目录读 `qemu.log`。在 Studio 的 R1 Pro 对话发出「保持当前位置」并审批，可验证调用、guest 回执和仿真保持。

## 3. 怎样操作与展示

1. 在活动项目打开 **现场 → Physics Viewer**。选择该项目中绑定 R1 Pro 的 Robot Agent，而后发送目标明确的指令。核对审批卡上的技能、单位、方向和目标。
2. 批准后用三维画面查看实际动作，用 Robot Execution 面板查看 `rex-…` 执行。 `accepted` 表示已受理，`completed` 表示平台完成。基础动作可进一步查看 `observed`、`guest_task_id` 和 `guest_sequence`。若要中断一条执行，从该执行详情请求停止并等待设备空闲。

| 示例指令 | 技能输入或原生技能 |
| --- | --- |
| 前进五厘米 | `{"action":"move_base","value":50}`，沿当前车头方向 |
| 后退二十五厘米 | `{"action":"move_base","value":-250}` |
| 原地向左转九十度 | `{"action":"turn_base","value":1571}`，正数向左 |
| 原地向左完整转一圈 | `{"action":"turn_base","value":6283}`，累加本次实测角度 |
| 左臂第一关节到负 0.3 弧度 | `{"action":"left_joint","value":-300}`，绝对角度 |
| 空载左夹爪设到 30 毫米 | `{"action":"left_gripper","value":30}`，绝对行程 |
| 根据相机把绿色托盘转到画面中央 | `{"action":"center_green"}`，托盘应在视野内 |
| 保持当前位置 | `{"action":"hold"}` |
| 导航到 tote-large-smoke 的抓取工位 | `semantic-navigation` |
| 拿起物体tote-large-smoke | `grasp-object` |
| 持箱到 pallet-b-slot-r1-c1 的放置工位，再放下 | 按顺序执行携物 `semantic-navigation` 和 `place-object`，也可用工作流表达依赖 |

完整搬运从合适的初始场景依次执行 **空载导航 → 抓取 → 携物导航 → 放置**。等待每步确认后再推进。新对话续接持物任务时附上抓取的 `rex-…`，让模型先从 `result.held_object` 核对前序结果，原生技能随后用实时负载和物体观测复核。若当前只能看到静态地图的旧位姿或 `holding_object=null`，需结合抓取执行结果及实时反馈确认是否持物。

[相机 JPEG 快照](http://localhost:8036/api/v1/robots/r1_pro_tote_gripper-1/sensors/camera.rgb/frames/latest/content) 用于在浏览器查看画面。Physics Viewer 展示三维现场，视觉控制使用独立的 RGB 图像连接。

## 4. 三条执行链路

### 4.1 基础动作闭环

1. 模型使用 `robot.run` 指定 `starry-control@0.3.0` 和输入。LLM只负责把自然语言转换为结构化动作；Pilot保留正式Execution、项目/机器人绑定、互斥、取消和终态管理，并通过常驻适配器直接调用桥接的`/control/run`，不为每条基础动作启动Python Worker。桥接再从平台核对已审批输入、版本、机器人和项目，并绑定当前仿真实例。
2. 以「前进五厘米」为例。假设起点为 `[0,0]` 毫米，车头朝场景的 `+X`，Linux 根据实测朝向将目标换算为 `[50,0]`。桥接把当前位置、目标和容差送给 guest。StarryOS 得到剩余距离 50 毫米，处于 125 毫米的单段上限以内，回传 `step` 和下一目标 `[50,0]`。这次容差由 Linux 从默认 20 毫米收紧到 12 毫米。
3. Linux 依回执准备底盘轨迹，MuJoCo 执行后再读取实际位置。若在下一次反馈中实际到达 `[47,0]`，StarryOS 算出的误差为 3 毫米，返回 `reached`。成功终态直接返回，不再额外Hold；失败、取消、断线或物理状态不确定时同步Hold并确认。示例坐标是用来说明计算的输入，实际执行以 `observed` 为准。

控制协议使用带长度的 TCP 帧，每次握手核对协议版本、从 `/dev/embodied` 读取的 ABI 和 Edge Agent 源码指纹。动作请求携带任务号和递增序号。guest 对完全相同的最近请求可回放缓存回执，错误序号或不匹配回执无法驱动下一段。

### 4.2 原生导航、抓取、放置

原生技能以前由 Pilot 直接调用 Ability。现在接入点位于 Pilot 的共用分发层。符合本机 MuJoCo 配置的技能和工作流动作使用以下顺序。

1. Pilot 发送任务开始信息。guest 收到技能、目标引用和输入摘要，登记任务身份。
2. Linux 原生技能提出具体 Ability，包括场景内定位、规划路线、移动末端、闭合夹具、抬升等。Pilot 在启动 Ability 前，将动作编号、类型、目标和摘要交给 guest。guest 用 `mission_dispatch` 放行，上一物理动作未确认时用 `mission_wait` 阻止后续物理动作。
3. Linux 执行获准的 Ability，采集结果和观测。Pilot 把终态回送 guest。guest 认可匹配的反馈，已确认失败时返回恢复状态，物理状态不明时阻止继续推进。正常的技能内部停止结果也会回传，让原生导航在需要时重新规划。
4. 技能完成后，Pilot 等到 `mission_complete` 再确认完成。紧急制动可由 Pilot 走现有停止路径。guest 失联时，待下发动作无法取得放行。

例如 `tote-large-smoke` 的名称与位置由 Linux 通过 MuJoCo 的场景快照解析。Linux 保留完整轨迹和观测，guest 收到目标、动作和状态以及对应摘要。按名称抓取因此经过 guest 的逐步控制，运动学和箱子定位仍由 Linux 完成。

### 4.3 相机 → StarryOS 像素 → 转向

1. `center_green` 触发获取 MuJoCo 的 `640×480` RGB 图。Linux 核对相机实例和代次，在读取前后检查场景，解出 NPY/Base64 封装并缩采样到 `160×120`。RGB888 每像素三个字节，传入 guest 的像素载荷为 `57,600` 字节。
2. StarryOS 收到 `vision_align` 后，通过独立的 `18467` 连接按序号取图。它校验 `EGV1` 帧头、长度、尺寸、时效和 CRC32。随后遍历原始像素，根据 RGB 阈值筛绿色，至少 25 个像素才计算质心。
3. 质心到画面中心的横向误差在 ±8 像素内时返回 `vision_aligned`。超出时按每像素 8 毫弧度算出转角，单段最多 240 毫弧度。Linux 根据回执转动仿真底盘，读取实际转角后再取一帧。图像缺失、损坏、过期或目标不可见时，控制结束并请求保持。

## 5. 切换项目之后

1. 先让旧项目的执行收尾，确认设备空闲。在 Studio **激活**目标项目，仅打开页面不足以切换活动项目。若旧场景和目标项目共享同一 MuJoCo Runtime，先让旧场景释放资源。
2. 在目标项目启动兼容的 R1 Pro 场景并等待 Pilot 在线。场景键必须是 `palletizing_depalletizing_tote_v1`，机器人 ID 必须是 `r1_pro_tote_gripper-1`。对话和审批都在目标项目发起。
3. 桥接和 QEMU 健康、API 和相机地址相同时，可以复用。桥接在下一条获批任务启动时重新绑定活动项目。先用「保持当前位置」验证，再核对新 `rex-…` 证据里的 `project_id`、`scene_id` 和 `scene_generation`。
4. 如果桥接已经退出、guest 会话到期、技能没有装好，或者相机地址变了，需要在新场景就绪后按第 2.3 节启动新的桥接会话，并使用新输出目录。相机地址改变时调整 `--camera-origin`。用下面的命令核对 Runtime 的实例和 Studio 所选实例一致。

```bash
curl -fsS http://127.0.0.1:8036/api/v1/runtime | python3 -c \
  'import json,sys; print(json.load(sys.stdin)["active_instance_id"])'
```

换项目可以复用连接，旧任务按原实例和代次核验。场景重置或换实例后，重新发起目标项目的指令。若旧场景仍显示运行、桥接读取快照返回 HTTP 503，先检查目标项目的场景与 Pilot。Studio 报告 Runtime 中断时，在该项目使用清理中断场景并启动的入口。若同一 Runtime 正为另一项目服务，先核对资源归属，避免误清理正在使用的场景。

## 6. 限制与排查

| 类别 | 约束或处理方式 |
| --- | --- |
| 兼容范围 | 当前连接验证覆盖本机 R1 Pro MuJoCo 场景与匹配的技能。其他车型、其他场景键、跨机器及真机需要各自的适配与验收 |
| 审批和资源 | 需要活动项目、匹配的 Robot Agent、已安装启用的技能与正常审批。同一控制桥接同一时刻处理一个活动执行，物理步骤需要终态反馈 |
| 基础动作 | 一次接受一个基础动作。底盘位移、转向仍受整数编码、分段、进度和超时约束。每段上限分别为底盘位移 125 mm、旋转 160 mrad、左臂关节 75 mrad、夹爪行程 15 mm。只开放左臂第一关节和空载左夹爪的轴控制。当前型号关节限位为 −4450 到 1309 mrad，夹爪行程为 0 到 39 mm |
| 时间 | 普通动作循环截止为 300 秒，视觉循环为 42 秒。常驻 guest 会话期限为 12 小时，到期需启动新的会话 |
| 视觉 | 绿色区域检测用于托盘对准。目标应可见，多处绿色会影响质心。支持的输入为本场景 RGB 帧，帧年龄上限 1500 毫秒。语义物体识别、三维姿态估计和图像抓取点计算需要另外实现 |
| 机器人不动 | 先看待审批卡、Robot Execution 状态和设备是否空闲。若出现 `STARRY_BEGIN_FAILED`，检查桥接是否就绪和 `18464` 是否监听 |
| 端口已占用 | 用 `ss -ltnp` 核对进程身份。已有正常的对应服务时使用原进程。独立 `verify.py` 与常驻桥接会使用相同端口 |
| 相机超时或画面属于旧场景 | 确认 `active_instance_id`、代次和 `--camera-origin`。新场景首次渲染可先查看 JPEG 快照 |
| `axis demo requires the scene's home pose` | 独立 `verify.py --axes` 的验收夹具要求起始姿态。日常桥接按当前实测位置运行 |

## 7. 怎样确认确实经过 StarryOS

打开桥接 `--out` 目录，将 Studio 的 `rex-…` 与桥接文件对照。

| 文件 | 查看的证据 |
| --- | --- |
| `guest.json` | 协议版本、设备 ABI 和运行中的 guest 应用指纹 |
| `rex-….json` | 基础动作的获批输入、每步请求和回执、MuJoCo实测，以及成功时跳过冗余Hold或异常时Hold确认。视觉任务包含`vision`和逐帧校验值 |
| `mission-rex-….jsonl` | 原生技能送到 guest 的目标、动作、状态，以及每条回执序号 |
| `qemu.log` | StarryOS 启动、程序握手和 `EDGE_RESULT` 串口输出。可用任务号与序号逐条匹配 |
| `studio-*.json`、`acceptance.json` | 测试用的 Studio 工具调用、审批、执行终态、仿真结果和证据索引 |

已保存的视觉执行中，质心横坐标为 `115 → 96 → 87`，回执为 `−240 → −128 → 0 mrad`，三个 RGB 帧收发校验均一致。原生技能最终复验中，空载导航、抓取、携物导航和放置分别有 16、58、28、52 条 guest 回执。抓取含 11 次物理动作放行，箱子抬高约 31 厘米。最终放置在 `pallet-b-slot-r1-c1` 稳定 1 秒，位置误差约 1.62 毫米。暂停 guest 的对照试验中，Studio 已审批的后退请求因开始决策超时而失败，底盘位移小于 1 毫米。

| 既往证据 | Ubuntu 中的位置 |
| --- | --- |
| 真实视觉执行 | `/home/oslab/core_race/EmbodiedOS-Sim/build/starry-control-evidence/expanded-control-20261118-205223/rex-44934be3-c27e-4ead-9aae-2d75f8b009f4.json` |
| 原生技能最终验收索引与串口日志 | `/home/oslab/core_race/EmbodiedOS-Sim/build/starry-control-evidence/native-skills-final-20261119-002302/evidence/` |
| QEMU 协议验证 | `/home/oslab/core_race/EmbodiedOS-Sim/build/starry-control-evidence/mission-protocol-20261119-000552/evidence.json` |

Windows 可在文件资源管理器访问 `\\wsl.localhost\Ubuntu-20.04-D\home\oslab\core_race\EmbodiedOS-Sim\build`。复测时，以那次启动的 `--out` 为准。

## 8. 修改文件和内容

| 位置 | 文件 | 本次连接实现的内容 |
| --- | --- | --- |
| EmbodiedOS-Sim | `tools/bridge/serve_control.py` | 桥接入口，启动 QEMU、绑定场景、握手、装载技能、提供本机回调并写执行日志 |
| EmbodiedOS-Sim | `tools/bridge/control_actions.py`、`control_contract.py` | 基础动作输入校验、位移投影、整圈累计偏航、分段执行和仿真反馈验证 |
| EmbodiedOS-Sim | `tools/bridge/mission.py`、`verify.py` | 检查获批执行和场景归属，封装原生任务及反馈。处理控制协议、技能安装和验收 |
| EmbodiedOS-Sim | `tools/bridge/vision.py` | 相机取帧、场景代次检查、缩采样、RGB 封装及视觉闭环验证 |
| EmbodiedOS-Sim | `tools/bridge/skill/{SKILL.md,control_skill.py,studio-robot-instructions.md}` | Agent发现所需的技能清单和输入Schema、旧Pilot兼容Worker，以及 Studio 的技能选择和单位说明 |
| EmbodiedOS-Sim | `scripts/deepseek-proxy.py` | 本机 DeepSeek HTTPS 转发 |
| EmbodiedOS-Sim | `tools/bridge/tests/` | 保持与运动验收Skill，以及基础控制、机械轴和图像回归测试。生产Skill不与这些夹具混放 |
| EmbodiedOS-Sim | `source/tgoskits/apps/starry/embodied-runtime/edge-agent/{main.c,vision.c,vision.h,vision_test.c}` | guest 启动、报文检查、基础分段计算、颜色检测与转向 |
| EmbodiedOS-Sim | 同目录的 `mission.c`、`mission.h`、`mission_test.c` | 原生技能决策、动作配对、终态与恢复测试 |
| EmbodiedOS-Sim | `source/tgoskits/test-suit/starryos/embodied-bridge/` | RISC-V 构建配置、QEMU 模板和 CMake。封装源码指纹并把应用装入 guest |
| EmbodiedOS-Sim | `tools/bridge/README.md`、`PROTOCOL.md`、本报告 | 启动、协议和验收说明 |
| EmbodiedOS-Sim | `tools/bridge/semantic-pilot.patch` | 保存 Semantic-Framework 侧的 Pilot 接入和回归测试，供另一个仓库应用 |
| Semantic-Framework | `cmd/semantic-pilot/main.go`、`internal/pilot/runtime.go`、`internal/pilot/starry.go` | 本机 MuJoCo 启用开关、`starry-control@0.3.0`常驻快路径、直接停止与Hold确认，以及原生Skill的guest gate |
| Semantic-Framework | `internal/pilot/starry_test.go`、本机 `semantic-env.sh` | 测试等待、无效回执、技能内部停止后恢复。本机启动脚本默认开启接入 |
| 本机安装 | `~/.local/share/semantic/configs/semantic-server.yaml`、`agents/robot/AGENT.md`、`agents/robot/role.yaml` | Flash 默认端点、Robot Agent 技能策略与推理档位。Agent 路径在同一 `configs/` 下 |
| 本机安装 | `~/.local/share/semantic/current/robot-bundles/r1pro-mujoco-0.5.0-dev/bin/semantic-pilot` | 本机 MuJoCo bundle 使用构建后的 Pilot |

## 9. 名词和缩写

| 名称 | 在本项目中的意思 |
| --- | --- |
| WSL 2、Ubuntu、Host | WSL 2 是 Windows 的 Linux 子系统。Ubuntu 承载本次项目，作为 QEMU 的宿主环境 |
| QEMU、Guest、RISC-V | QEMU 运行虚拟机。Guest 是虚拟机里的 StarryOS。RISC-V 是 guest 的指令集架构 |
| Studio、Robot Agent、LLM | Studio 是平台原生网页。Robot Agent 是绑定设备的对话代理。LLM 是大语言模型 |
| Pilot、Worker、Robot Skill、Ability | Pilot 承接机器人任务。Worker 运行技能。Skill 表达任务，例如抓取。Ability 提供单步能力，例如规划路线或闭合夹具 |
| Robot Execution、`rex-…`、`guest_task_id` | 前两者是平台的正式执行记录及编号，后者是同一次任务在 StarryOS 里的关联号 |
| MuJoCo、Physics Viewer | MuJoCo 推进物理仿真。Physics Viewer 显示场景、机器人和物体 |
| 场景实例、generation | 实例是一次运行的仿真场景，generation 是用于区分状态代次的编号 |
| ABI、rootfs、CMake | ABI 是应用二进制接口，rootfs 是 guest 根文件系统，CMake 用于配置 C 程序构建 |
| API、HTTP、WebSocket、TCP、TLS | API 是程序调用接口。HTTP 服务于平台与仿真请求，WebSocket 支持双向事件，TCP 承载本机控制帧和图像，TLS 保护模型 HTTPS 连接 |
| RGB888、NPY、Base64、EGV1 | RGB888 每像素用三个 8 位色彩通道。NPY 是图像数组封装，Base64 是二进制的文本编码，EGV1 是桥接图像帧标记 |
| CRC32、SHA-256、TTL | CRC32 核对像素数据一致性。SHA-256 用于源码指纹和消息摘要。TTL 是请求的有效时间 |
| mm、mrad、质心、逆运动学 | mm 是毫米，mrad 是毫弧度。质心是匹配像素的平均坐标，逆运动学用于从末端目标求关节位置 |
