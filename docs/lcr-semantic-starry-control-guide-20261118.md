# Semantic-Framework 与 StarryOS 连接、操作及验证报告

本报告于 2026-11-18 更新，用于本机启动、演示、切换项目、排查连接及复核代码和运行证据。环境是 Windows 下的 WSL 2 Ubuntu（发行版 `Ubuntu-20.04-D`）、本机 Native MuJoCo 与 QEMU RISC-V StarryOS。当前技能为 `starry-control@0.2.1`，平台模型端点为 `deepseek-v4-flash`，实际模型为 `deepseek-flash`。

## 1. 连接结果与职责

用户在 **Semantic Studio** 的原生对话里给 **R1 Pro Robot Agent** 发一句自然语言。DeepSeek Flash 将这句话转换成结构化动作，经平台审批后，**Pilot** 运行 `starry-control` 技能。WSL 中的 **Linux Bridge** 把获批目标和仿真实测状态交给 **StarryOS**。StarryOS 用户态 **Edge Agent** 根据反馈计算下一段目标，Linux 再把它交给 **MuJoCo** 执行。Studio 在 **Physics Viewer** 展示运动，在执行详情展示状态、实测值和 StarryOS 回执。

本轮实测覆盖从 Studio 出发的 1°、90°、360° 转向，25 cm 后退、左臂第一关节、空载左夹爪、绿色目标对齐以及保持和中途停止。自动项目重绑有本地回归验证，真实对话联调在 `Default Project` 的 `布局 001` 完成。另一项目 `WSL R1 Pro Physics Demo` 在核对时没有运行中的场景。

### 1.1 各组件运行的位置

| 位置 | 组件 | 在这套方案中负责什么 |
| --- | --- | --- |
| Windows 浏览器 | Semantic Studio | 对话、审批、仿真视图、执行记录 |
| WSL Ubuntu | Semantic Server、Web Gateway、Pilot 和 Python Skill Worker | 绑定项目与机器人，调用模型，创建并下发任务，运行技能，保存结果 |
| WSL Ubuntu | Linux Bridge | 校验获批任务，查询项目、场景与机器人，转发状态和图像，在世界坐标与命令格式之间转换，核验执行反馈 |
| WSL Ubuntu | MuJoCo Runtime | 保存仿真状态、渲染摄像头、驱动模型、推进物理时间并提供实测位置 |
| QEMU 的 StarryOS guest | `/usr/bin/embodied-edge-agent` | 计算普通动作的分段目标、到达判定，以及根据相机像素计算视觉转向 |
| DeepSeek 服务 | `deepseek-flash` | 解释自然语言、选择技能并给出动作参数。相机像素走本机图像通道 |

```mermaid
flowchart TD
    U["用户在 Semantic Studio 输入指令"] --> A["R1 Pro Robot Agent 调用 DeepSeek Flash"]
    A --> T["robot.run 与 Studio 审批"]
    T --> P["Semantic 创建 Robot Execution<br/>Pilot 启动 starry-control"]
    P --> B["WSL Linux Bridge<br/>核对执行、绑定场景、读取实测"]
    B --> G["QEMU 中的 StarryOS Edge Agent<br/>计算下一段目标或保持"]
    G --> B
    B --> M["WSL MuJoCo 执行物理步进"]
    M --> B
    M --> V["Studio Physics Viewer"]
    B --> R["Robot Execution 结果与证据"]
```

## 2. 如何启动

### 2.1 本机已经在运行时

打开 [Semantic Studio](http://localhost:3000/)。本报告核对时，`Default Project` 的 R1 Pro 场景处于 `running`，Pilot 在线，机器人空闲，`starry-control@0.2.1` 已安装启用。在项目里进入 **场景 → 现场**，展开 **Physics Viewer**，再按第 3 节操作。也可直接打开本机的 [Default Project](http://127.0.0.1:3000/projects/proj-default-usr_e23fb8cf27a6ee55/studio)。

要检查是否已有进程，先在 **WSL Ubuntu** 中查看端口。

```bash
ss -ltnp | grep -E ':3000|:803[456]|:1846[3478]'
```

| 端口 | 所属层 | 用途 |
| --- | --- | --- |
| `3000` | Semantic Web Gateway | 浏览器的 Studio，转发前端 API 和 WebSocket |
| `8034`、`8035` | Semantic Server | 后端 HTTP 与 WebSocket |
| `8036` | 本机 Native MuJoCo Runtime | 仿真状态与摄像头接口，当前安装的默认值 |
| `18463` | Linux Bridge | StarryOS 控制帧 |
| `18464` | Linux Bridge | Skill Worker 的运行与停止回调 |
| `18467` | Linux Bridge | StarryOS 独立 RGB 图像通道 |
| `18468` | WSL HTTPS 转发 | 当前机器的 DeepSeek 连接转发 |

检查命令使用 Ubuntu 自带的 `grep`。如果 `3000` 可访问、仿真和 Pilot 在线、且桥接已监听，直接进入第 3 节操作。

同时看到 `18463`、`18464`、`18467` 已被旧桥接进程监听时，继续使用该进程和它的输出目录。重复启动会发生端口占用，可能只留下空的 `qemu.log`。

### 2.2 冷启动或服务已停止时

前提是本机已有两个仓库、Semantic 发布包和 WSL 工具链。本机发布包目录为 `/home/oslab/.local/share/semantic/releases/0.1.0-musl.3`，启动文件 `Semantic-Framework/semantic-env.sh` 与 `EmbodiedOS-Sim/build/wsl-env.sh` 都已存在。前者设置已安装的 Semantic 工具路径，后者设置 Rust、RISC-V 交叉编译器与 QEMU 路径。以下命令在 **三个 WSL Ubuntu 终端**依次运行。可直接打开 Ubuntu，也可在每个 PowerShell 窗口先执行 `wsl.exe -d Ubuntu-20.04-D`。

**终端一，启动本机 DeepSeek HTTPS 转发。**

先确认监听者。`ss` 有输出时，`users` 一列会给出进程号。若该进程对应现有 `deepseek_transport.py`，转发已经启动，直接继续检查 Semantic。已有其他进程占用该端口时，应先查清用途。

```bash
ss -ltnp 'sport = :18468'
ps -eo pid,args | grep '[d]eepseek_transport.py'
```

仅在该端口空闲、且需要启动转发时执行下面的命令。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
python3 -u tools/bridge/deepseek_transport.py
```

等到 `DeepSeek TLS tunnel ready on 127.0.0.1:18468`。这台 WSL 曾出现 DeepSeek 请求发送大 TCP 分段时反复丢包的情况。这个转发只接收发往 `api.deepseek.com:443` 的 CONNECT，设置上游 TCP 最大分段为 1100 字节，Semantic 客户端仍校验 DeepSeek 官方 TLS 证书。在网络正常的其他环境，可由 Semantic 直接连接官方端点。

**终端二，启动 Semantic。**

```bash
cd /home/oslab/core_race/Semantic-Framework
source ./semantic-env.sh
HTTPS_PROXY=http://127.0.0.1:18468 \
NO_PROXY=127.0.0.1,localhost \
semanticctl start
```

然后在浏览器打开 [Studio](http://localhost:3000/)，激活演示项目。在场景面板选择 **R1 Pro 拆码垛 → 布局 001** 并启动，等待仿真运行和 Pilot 在线。本机管理员用户名是 `admin`。如需查看安装器提供的初始登录信息，可在本机运行 `semanticctl welcome`。密码和密钥由本机管理。

**终端三，启动桥接与 StarryOS。**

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

脚本会从本机凭据文件登录平台，找到运行中的活动场景，启动 `cargo xtask starry test qemu --arch riscv64 -c embodied-bridge`，等待 guest 握手并安装技能。终端先打印 `Waiting for StarryOS, see .../qemu.log`，随后应看到 `STARRY_CONTROL_READY skill=starry-control@0.2.1`。把终端三保留运行，记下 `--out` 路径。首次编译或准备 rootfs 需要等待，进度位于该目录的串口日志。

**首次部署到另一套本机安装。** 除模型配置和桥接启动外，还应把 `tools/bridge/control-skill/studio-robot-instructions.md` 的角色说明合并到安装目录的 `configs/agents/robot/AGENT.md`。本机已经部署并热加载。新安装应在启动 Semantic 前合并，同一小节保留一份当前版本即可。

### 2.3 DeepSeek Flash 配置

当前安装的设置文件在 `/home/oslab/.local/share/semantic/configs/semantic-server.yaml`。在 Studio 的 **设置 → 模型**可以看到系统默认端点。在 Agent 模型策略选**继承系统默认**。对话会保存自己的模型选择，已有覆盖值的会话可以在会话模型设置改回 Flash。

| 字段 | 本机值 |
| --- | --- |
| 系统默认端点 ID | `deepseek-v4-flash` |
| 服务与组件 | `deepseek` 和 `openai`（OpenAI 兼容接口） |
| Base URL | `https://api.deepseek.com/v1` |
| 实际模型名 | `deepseek-flash` |
| 能力标签 | `text`、`image`、`tool_call`、`reasoning_effort` |
| 密钥位置 | 平台密钥管理中的服务名 `deepseek`，或 Semantic 启动进程的 `SEMANTIC_LLM_API_KEY_DEEPSEEK` |
| 本机 Robot Agent | 继承 Flash，推理档位为 `low` |

## 3. 具体使用方法

1. 在活动项目确认 **现场 → Physics Viewer** 有 R1 Pro 画面，设备页显示机器人和 Pilot 在线。
2. 新建对话，接收者选 **R1 Pro 的 Robot Agent**，设备 ID 为 `r1_pro_tote_gripper-1`。
3. 每次输入一个动作。核对工具调用里的技能版本、动作、方向和数值，再在 Studio 审批。当前版本为 `starry-control@0.2.1`。
4. 在 Physics Viewer 看实际运动，再打开 **执行历史 / Robot Execution** 的本次结果。用 `rex-…` 找平台记录和桥接 JSON，用 `guest_task_id`、`guest_sequence` 找 StarryOS 串口回执。
5. 若需要中断正在运行的动作，从执行详情对**这条执行**请求停止。等状态变为 `stopped`、设备回到空闲后再发下一条。

| 自然语言示例 | 模型生成的技能输入 | 含义 |
| --- | --- | --- |
| 请让底盘后退 25 厘米，到位后保持 | `{"action":"move_base","value":-250}` | 以机器人当前朝向为参照，单位 mm，前进为正 |
| 原地向左转 90 度 | `{"action":"turn_base","value":1571}` | 从当前角度开始累计转向，单位 mrad，左转为正 |
| 原地向左完整旋转一圈 | `{"action":"turn_base","value":6283}` | 按分段实测累计一整圈 |
| 左臂第一关节到负 0.3 弧度 | `{"action":"left_joint","value":-300}` | 关节的绝对目标角，单位 mrad |
| 把空载左夹爪设到 30 毫米 | `{"action":"left_gripper","value":30}` | 夹爪绝对行程，单位 mm |
| 根据摄像头把画面里的绿色托盘转到中央 | `{"action":"center_green"}` | 读取新帧，逐步转动底盘对准绿色区域 |
| 保持当前位置 | `{"action":"hold"}` | 查询并确认保持，本例没有新增运动命令 |

`accepted` 或 `running` 表示任务已受理或运行中。以 Robot Execution 的 `completed` 和结果中的 `observed` 判断是否完成。 `in_hold` 是仿真返回的保持状态。手动展示时，可另开 [相机 JPEG 快照](http://localhost:8036/api/v1/robots/r1_pro_tote_gripper-1/sensors/camera.rgb/frames/latest/content)。它显示当前相机画面，刷新可读一张新图，和 Studio 的三维 Physics Viewer 是两个观察入口。

## 4. 普通控制和视觉控制怎样相连

### 4.1 从一句话到实际动作

1. **模型生成目标。** 比如「向左转 90 度」对应 `{"action":"turn_base","value":1571}`。Robot Agent 通过原平台的 `robot.run` 调用具体的技能版本。普通直接对话沿用 Studio 审批。
2. **平台保存获批任务。** Server 创建带 `rex-…` 执行编号的 Robot Execution，记录它关联的项目、机器人、输入和状态，再向 Pilot 下发。
3. **技能调用 Linux Bridge。** Worker 执行 `control_skill.py`，把执行编号和参数发到本机 `18464/control/run`。Bridge 向平台查回原任务，核对参数、机器人、技能版本和状态，并在锁内确认只有一个活动任务。场景按该次执行重新绑定。
4. **Bridge 给 StarryOS 发实测状态和目标。** 普通动作通过 `18463` 使用长度前缀与 JSON 控制帧。Edge Agent 以自增序号跟踪请求，对完全相同的最后一次重发返回缓存结果。Bridge 也检查回执的任务号、序号、版本和时效。
5. **StarryOS 计算一段动作，Linux 与 MuJoCo 执行。** 直线移动时，Linux 将相对距离按当前朝向投影为世界坐标终点。StarryOS 根据当前坐标、目标和限幅计算下一段。转向时，Linux 从实际姿态逐段累加转角，StarryOS 计算累计目标的下一段。有了 StarryOS 的 `step` 回执，Linux 将该段转换为仿真命令，MuJoCo 运行伺服和物理步进。
6. **读取反馈并判断完成。** Bridge 读回实际位姿，确认动作有进展，再发送下一次请求。StarryOS 返回 `reached` 后，Bridge 再检查是否达到容差，并请求仿真保持。结果经 Worker 和 Pilot 写回平台，Studio 显示 `observed`、`command_ids` 与 guest 回执编号。
7. **处理停止。** 平台将特定执行切换为 `stopping`，Pilot 调用技能的 `on_stop`。桥接停止发送后续动作，请求仿真保持，然后核对 `in_hold`。0.2.1 让停止回调负责收尾，避免普通执行回复与停止回复并发等待同一通知。平台保存安全结果后进入 `stopped`。

**90° 实测可以说明哪一部分在 StarryOS 计算。** 实际运行的第 5 号请求传入累计角度 `0` 与总目标 `1571 mrad`，guest 返回第一段 `160 mrad`。第 6 号请求把 MuJoCo 实测的 `152 mrad` 传回，guest 返回下一累计目标 `312 mrad`。第 16 号请求读回累计 `1568 mrad`，误差为 `3 mrad`，guest 返回 `reached`。这次动作有 11 条运动命令，底盘 XY 坐标保持在 `[-24, 47] mm`。

转整圈时，绝对姿态角会按 `[-π, π]` 折回。新版逐段计算相邻观测的角度差并累加，因而能从实际反馈区分转了一圈与保持同一朝向。终态 `base_yaw_mrad` 是当前朝向，`base_turn_mrad` 是本次累计实际转角。

### 4.2 从 MuJoCo 相机到 StarryOS 决策

```mermaid
flowchart TD
    M["MuJoCo camera.rgb<br/>640×480 RGB"] --> L["WSL Linux Bridge<br/>解封装、采样、校验场景"]
    L --> D["18467 图像连接<br/>EGV1 帧头和 57,600 字节像素"]
    D --> S["StarryOS Edge Agent<br/>验证 CRC32、逐像素找绿色、求质心"]
    S --> R["18463 控制回执<br/>返回质心与转向角"]
    R --> T["MuJoCo 执行这一段转向"]
    T --> M
```

1. `center_green` 触发取帧。Bridge 读取本机 MuJoCo 的 `camera.rgb` 数据。仿真端的图像是 `640×480` 的 RGB 数组，Bridge 解开 NPY/Base64 封装，并采样到 `160×120`。RGB888 每像素 3 字节，因此发往 guest 的像素有效载荷固定为 **57,600 字节**。
2. Bridge 在取帧前后都核对相机 Runtime 的 `active_instance_id` 与本次获批场景一致，并核对帧的场景代次和观测时间。这样即使两个项目里恰好都有代次 `1`，不同实例的相机帧也会被拦截。
3. 控制通道发出 `vision_align` 和请求序号，五个动作参数全是零。StarryOS 按序号连到独立图像端口 `18467` 取帧。32 字节帧头包含 `EGV1` 标记、序号、宽高、图像格式、像素长度、帧年龄和 CRC32。guest 从收到的像素重新计算 CRC32，并检查格式、长度、序号和时效。
4. StarryOS 的 `edge_find_target()` 遍历 RGB 像素，根据颜色差阈值筛出绿色像素。至少找到 25 个匹配像素才计算质心。横向误差以画面中心 `x=80` 为基准，误差在 `±8` 像素内即对齐。否则每像素按 `8 mrad` 计算转向，单次最大 `240 mrad`。
5. MuJoCo 执行该次转向，然后提供下一张实际画面。过程一直重复到 `vision_aligned`，或图像缺失、超时、反馈不符等异常触发保持和错误报告。

下表是 0.2.1 的真实视觉执行。CRC32 是数据一致性校验，每一行的两个值由 Linux 和 StarryOS 分别记录。

| guest 序号 | RGB 字节 | 宿主 CRC32 | StarryOS CRC32 | StarryOS 匹配像素数 | 质心 | 转向命令 |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| 29 | 57,600 | 3306707455 | 3306707455 | 732 | [115, 65] | −240 mrad |
| 30 | 57,600 | 2799593788 | 2799593788 | 624 | [96, 60] | −128 mrad |
| 31 | 57,600 | 1218221221 | 1218221221 | 596 | [87, 59] | 0 mrad，已对齐 |

例如第 30 帧，`(80 − 96) × 8 = −128 mrad`。第 31 帧只差 7 像素，guest 停止转动。相同 CRC32 和字节数用于核对传入像素，质心和转角随实际帧变化用于核对 StarryOS 的处理结果。

## 5. 切换项目后怎样继续或重新连接

### 5.1 保持现有桥接并自动绑定新项目

1. 完成旧项目里的动作，或者使用 Studio 停止旧执行。等设备空闲。平台原本会检查活动任务，跨项目切换也应在执行收尾后进行。
2. 在 Studio **激活目标项目**。打开项目页面是导航，控制以平台登记的活动项目为准。
3. 在目标项目启动兼容的本机 R1 Pro 场景。当前桥接接受场景键 `palletizing_depalletizing_tote_v1`，要求发现 `r1_pro_tote_gripper-1`。优先使用已验收的 `布局 001`。如果兼容场景还在别的项目使用同一运行时资源，先让旧场景正常释放，再启动新场景。
4. 确认目标项目中的 Pilot 在线，设备技能列表可使用 `starry-control@0.2.1`。选择这个项目中的 Robot Agent 发出短距离指令。先确认审批卡和执行编号属于目标项目，再批准。
5. 首条获批任务到达桥接后，桥接读取新的 `project_id`、`scene_id` 和 `scene_generation`。打开本次 `rex-….json` 核对这三项，再用 `guest_task_id` 和 `guest_sequence` 查当前 `qemu.log`。这就是确认重绑实际生效的方法。

同一桥接实例可以在**逐次任务之间**重新绑定项目。切项目、创建新场景、重置导致代次变化时，已开始执行仍按起始场景校验，旧任务不能接着驱动新场景。新版跨项目测试覆盖旧项目拒绝、新项目绑定和相机中途切换拒绝。本机第二个项目尚未进行真实跨项目联调。

### 5.2 需要重启桥接时

如果桥接或 QEMU 已经退出、技能没有部署成功，或要更改 `--camera-origin`，则重启桥接。先在旧终端确认动作已结束并按 `Ctrl+C`，等 `18463`、`18464` 和 `18467` 释放。让目标项目场景先运行，再执行第 2.2 节的**终端三**命令，并指定新的输出目录。平台和本机 HTTPS 转发在健康状态下可以继续使用。

视觉使用的 `--camera-origin` 要对准运行目标项目相机的本机 Runtime。默认端口为 `8036`。若该场景的 Runtime 更换了端口，确认新的地址，再执行下面的检查。

```bash
curl -fsS http://127.0.0.1:8036/api/v1/runtime | python3 -c \
  'import json, sys; print(json.load(sys.stdin)["active_instance_id"])'
```

替换命令中的端口后，返回的 ID 应与新场景实例 ID 一致。新启动的桥接用相同地址传给 `--camera-origin`。仅打开浏览器里的 JPEG 可以确认相机有响应，执行的场景归属以桥接和平台记录为准。

### 5.3 常见问题

| 现象 | 优先检查及处理 |
| --- | --- |
| Studio 对话没有生成、模型请求超时 | 检查系统端点和当前会话是否使用 Flash，确认本机转发 `18468` 和 Semantic 启动时的 `HTTPS_PROXY` |
| 机器人不动，平台停在等待输入 | 查看待处理交互或审批卡，核对参数后批准对应的 `robot.run` |
| 结果已完成但画面没动 | 看 `observed` 坐标和 `qemu.log`。旧 Physics Viewer 曾停在「连接中」，在新标签打开同一项目后恢复绿色「本地渲染」 |
| DeepSeek 转发提示 `[Errno 98] Address already in use` | 用 `ss -ltnp 'sport = :18468'` 核对占用进程。已有 `deepseek_transport.py` 时直接使用该进程。 |
| 新建的日志目录为空，启动提示端口占用 | 找到当前正在监听的 Bridge，继续使用其输出目录，或正常退出旧桥接后再启动 |
| 切换后显示 `execution does not belong to the active project` | 检查目标项目是否已激活，以及对话和执行是否从该项目创建 |
| 桥接在读取场景 `/snapshot` 时返回 HTTP 503 | 平台登录和项目查询已经完成，当前项目的 MuJoCo 场景快照不可用。先核对场景和 Pilot，并在 Ubuntu 检查 `ss -ltnp 'sport = :8036'`。刚启动的场景先等就绪。若旧场景显示运行但面板提示「Runtime 中断」，在目标项目的场景详情选择「清理中断场景并启动」，再等新实例和 Pilot 就绪后启动桥接。 |
| 提示选择运行中的 R1 Pro 场景 | 核对场景键、场景运行状态和机器人是否就绪 |
| 提示相机不属于当前场景，或视觉超时 | 核对 Runtime 的 `active_instance_id` 和 `--camera-origin`。首次渲染可能较慢，等 JPEG 快照能打开且目标在视野内，再重新发起视觉任务 |
| `verify.py --axes` 提示 `axis demo requires the scene's home pose` | 这是独立测试夹具的起始姿态要求。常驻 `serve_control.py` 使用当前实测姿态。复跑独立测试前按其说明准备空载和初始姿态 |
| 停止后下一条提示设备忙 | 等上一条执行和其对话 Run 都结束，设备显示空闲后再发指令 |

若本机 MuJoCo 正在为另一个项目运行新场景，先正常停止那个新场景，再恢复目标项目中的中断记录。已有其他项目的可用实例时，直接使用该项目可避免打断运行中的仿真。

独立验证器 `tools/bridge/verify.py` 与常驻桥接共用端口。需要复跑独立用例时，先结束常驻桥接或使用另行准备的测试环境。

## 6. 有哪些限制

| 类别 | 当前约束及来源 |
| --- | --- |
| 使用范围 | 已验收环境为本机 R1 Pro 拆码垛仿真。直接对话一条请求执行一个动作，依赖明确的动作、方向和单位 |
| 已取消的演示范围 | 0.1.0 使用的单条直线 40–200 mm、单条转向 50–500 mrad、左关节 ±200 mrad 和左夹爪 0–20 mm 已在 0.2 系列移除。控制循环也取消了固定的普通动作 8 次反馈和视觉 9 帧上限 |
| 当前行程 | 左臂第一关节目标为 −4450 至 +1309 mrad，空载左夹爪目标为 0–39 mm，来自当前 MuJoCo 型号行程。两轴动作会先检查仿真携物状态 |
| 分段与容差 | 客户输入是总目标。StarryOS 每段普通转向最多 160 mrad，默认到达容差 15 mrad。底盘直线段的曼哈顿长度最多 125 mm，默认到达容差 20 mm。关节与夹爪默认容差分别为 8 mrad 和 2 mm。小动作可收紧容差 |
| 运行保护 | 一份桥接同一时刻处理一个获批执行。普通动作循环使用 300 秒截止时间，视觉循环使用 42 秒。整数编码、命令跟踪和进度检查会约束极大目标。动作失败时会请求保持并核对实测状态 |
| 网络和运行拓扑 | Semantic API 和相机指向本机 HTTP，桥接监听本机回环。QEMU guest 通过 `10.0.2.2` 访问宿主。跨机器控制和设备认证需要单独部署设计 |
| 项目和场景 | 当前活动项目、兼容 R1 Pro 设备和运行中的场景是执行前提。每个任务绑定一个场景实例与代次。切换项目后仍需运行目标场景并等设备就绪 |
| 视觉范围 | 相机输入须为当前场景的 640×480 RGB，采样通道固定到 160×120 RGB888。帧最大年龄为 1500 ms。绿色目标须在视野内，多个绿色物体可能改变质心 |
| 平台原有约束 | 原有的项目归属、Robot Agent 绑定、技能状态、对话审批和机器人占用检查均适用。规划模式由平台限制实际动作 |
| 应用范围 | 本报告记录基础动作和绿色托盘视觉。后续的原生导航、抓取、放置接入见[原生技能接入与验证](lcr-semantic-starry-native-skills-20261119.md)。任意物体视觉搜索和真机控制仍需独立验收 |

对精度的理解应以实测为准。比如期望 90° 时，本轮观测约 89.84°，可在 `observed.base_turn_mrad` 看到累计实测。0.2 系列移除的是演示的总目标限制。分段和反馈检查仍决定每一步如何执行。

## 7. 实测、证据及如何查看

### 7.1 本机真实 Studio 联调

下表的「输入」来自平台工具调用，结果来自桥接记录中的 MuJoCo 实测与 StarryOS 回执。0.2.0 与 0.2.1 的 Edge Agent 源码指纹一致，0.2.1 在技能侧完善停止收尾。

| 技能版本 | 动作 | 实测及状态 | 平台执行编号 |
| --- | --- | --- | --- |
| 0.2.0 | 左转 1° | 累计 16 mrad，约 0.92°，`completed` | `rex-92757c27-84d1-44ef-8a40-3c8cfffb176f` |
| 0.2.1 | 左转 90° | 累计 1568 mrad，约 89.84°，`completed` | `rex-0178dfc3-164b-4e14-8741-2703631c991d` |
| 0.2.0 | 左转 360° | 累计 6280 mrad，约 359.82°，`completed`，共 42 段 | `rex-e9a6302d-8863-476c-b3cc-ec26e9d7a676` |
| 0.2.0 | 后退 25 cm | [214, 124] → [−24, 47] mm，位移约 250.15 mm，`completed` | `rex-5e1471f8-8d97-4ff5-8aca-f1c3538aef9b` |
| 0.2.0 | 左臂第一关节 −300 mrad | 实测 −299 mrad，`completed` | `rex-1e2532dd-4395-4c70-8eaf-be6edfa6acf2` |
| 0.2.0 | 左夹爪设为 30 mm | 实测 28 mm，达到 2 mm 容差，`completed` | `rex-eeb674b3-68f4-4e57-b633-8b355f47ccc9` |
| 0.2.1 | 对准绿色托盘 | 三帧 CRC32 逐帧一致，质心到 [87, 59]，`vision_aligned`，`completed` | `rex-44934be3-c27e-4ead-9aae-2d75f8b009f4` |
| 0.2.1 | 保持当前位置 | `holding`，`command_ids=[]`，`completed` | `rex-8820e3ee-f183-437a-9dc3-6446e17bd759` |
| 0.2.1 | 两次中途停止 | 两次均为 `stopped`，实测保持。设备释放后新的 90° 指令也完成 | `rex-db701fee-6140-4c18-ba91-3ff5445abda4`、`rex-08cffb57-3bb0-475a-a96c-a9efac05890e` |

0.2.0 的一次停止回归中，仿真已经保持，Pilot 已记录安全回执，平台仍停留在 `stopping`。恢复该测试任务后，0.2.1 连续两次通过中途停止并验证了后续执行。视觉在场景首次渲染时也记录过一次相机超时和保持。独立视觉用例覆盖过期帧、校验错误、格式与序号错误、截断、通道无数据和目标离开视野。

本地回归包含参数范围、批准值一致性、跨项目重绑、跨场景相机帧拒绝、整圈转角累计，以及机械轴和视觉回归。可用以下命令执行。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
python3 tools/bridge/test_control.py -v
python3 tools/bridge/test_axes.py -v
python3 tools/bridge/test_vision.py -v
```

### 7.2 证据地址

**WSL 中的目录**

```text
/home/oslab/core_race/EmbodiedOS-Sim/build/starry-control-evidence/expanded-control-20261118-205223
/home/oslab/core_race/EmbodiedOS-Sim/build/starry-control-evidence/expanded-control-20261118-203737
/home/oslab/core_race/EmbodiedOS-Sim/build/vision-evidence/combined-final
```

**Windows 文件资源管理器路径**

```text
\\wsl.localhost\Ubuntu-20.04-D\home\oslab\core_race\EmbodiedOS-Sim\build\starry-control-evidence
```

| 文件 | 可以证明什么 |
| --- | --- |
| `native-*/evidence.json` | Studio 对话、模型工具调用、审批与平台终态 |
| `rex-*.json` | 获批参数、项目及场景、每轮 guest 请求/回执、实测反馈、图像校验和保持确认 |
| `qemu.log` | StarryOS 启动、guest 程序启动、握手和每次 `EDGE_RESULT` |
| `guest.json` | guest 报告的协议版本、ABI 和源码 SHA-256 指纹 |
| `combined-final/evidence.json` | 独立视觉回归的有效帧和故障用例 |

以下命令在 WSL 中核对 0.2.1 的转向和视觉记录。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
run=build/starry-control-evidence/expanded-control-20261118-205223

grep -a -n -E 'Welcome to Starry OS|exec /usr/bin/embodied-edge-agent|EDGE_CONNECTED' "$run/qemu.log"
grep -a -n -F 'starry-2aba3437a0ed808045c8' "$run/qemu.log"
grep -a -n -F 'starry-6199eca714113824ea1d' "$run/qemu.log"
```

预期看到同一串口先出现 `Welcome to Starry OS!` 和 `root@starry` 下的程序启动，再看到 90° 的序号 16 为 `reached`，视觉序号 31 为 `vision_aligned`。桥接会核对由应用源码计算出的 SHA-256 指纹。联调中当前源码与两个跑次的握手指纹一致。

新运行的日志位置以启动命令的 `--out` 为准。演示时可在另一个终端执行下面的监听命令。

```bash
tail -n 0 -F "$run/qemu.log" | grep -a --line-buffered -E 'EDGE_(CONNECTED|RESULT|DISCONNECTED)'
```

## 8. 修改了哪些文件和内容

以下路径除标明的安装配置外，均相对于 `/home/oslab/core_race/EmbodiedOS-Sim`。实际运行由本机 WSL 工作树和安装配置提供。本轮核对时 `lcr` 基线为 `980c940`，下列桥接和 Edge Agent 源码仍在本地工作树。

| 文件 | 新增或修改内容 |
| --- | --- |
| `tools/bridge/serve_control.py` | 新增常驻桥接入口。启动 QEMU、接收握手、注册技能，并暴露本机运行和停止回调。核对平台执行、限制同一时刻一个任务、记录每次结果。0.2 系列改为按执行重新绑定活动项目与场景 |
| `tools/bridge/verify.py` | 封装控制帧、guest 握手、序号校验和平台读写。支持独立协议、底盘、机械轴、Pilot 与视觉测试。新增按批准任务重新解析场景、核对机器人和代次，以及按版本部署技能 |
| `tools/bridge/control_actions.py` | 实测状态驱动的闭环。将相对位移投影到世界坐标，累计相邻偏航差以支持整圈，执行回执给出的下一段并核验进度。控制结果保存 `base_turn_mrad` 等实测字段 |
| `tools/bridge/control_contract.py` | Skill Worker 和 Linux Bridge 共用的动作、单位、字段与参数校验。移除原演示范围，保留整数编码和当前 MuJoCo 型号行程。定义当前技能版本和运行超时 |
| `tools/bridge/vision.py` | 读取和解码 MuJoCo RGB，缩采样，封装 EGV1 帧并通过独立端口供 guest 取帧。记录时效、CRC32 和 SHA-256，核对相机在取帧前后的场景实例 |
| `tools/bridge/control-skill/SKILL.md` | 新增正式技能清单、输入说明、动作和停止入口。当前登记版本为 0.2.1 |
| `tools/bridge/control-skill/control_skill.py` | 定义 Worker 输入与结果契约，通过已批准的执行编号调用桥接。0.2.1 调整取消后的任务收尾，由 `on_stop` 完成停止回执 |
| `tools/bridge/control-skill/studio-robot-instructions.md` | 增加 Robot Agent 的技能选择、动作字段、单位和审批说明，让自然语言从 Studio 原生对话进入 |
| `tools/bridge/deepseek_transport.py` | 为这台 WSL 提供仅面向 DeepSeek HTTPS 的本机 CONNECT 转发，解决已观察到的网络分段问题 |
| `tools/bridge/skill/`、`tools/bridge/motion-skill/` | 新增独立保持和运动验证技能，分别提供 Python 入口和技能清单。 `skill/requirements.lock` 也用于正式技能打包 |
| `tools/bridge/test_control.py`、`test_axes.py`、`test_vision.py` | 验证批准输入、扩展范围、整圈累计、活动项目、空载机械轴和相机包及场景归属 |
| `tools/bridge/README.md`、`PROTOCOL.md` | 补充日常启动、测试入口、端口和报文约定。协议增加可选 `tolerance`，用于收紧小动作的到达判定 |
| `source/tgoskits/apps/starry/embodied-runtime/edge-agent/main.c` | 新增 StarryOS 用户态程序入口。读取 `/dev/embodied` ABI，连接宿主，解析协议、去重、分段与保持，接收 RGB 并返回决策。0.2 系列扩大动作目标并接收可选容差 |
| `source/tgoskits/apps/starry/embodied-runtime/edge-agent/vision.c`、`vision.h`、`vision_test.c` | 实现和验证 guest 绿色像素扫描、质心、误差到偏航转换、图像尺寸与有界转向 |
| `source/tgoskits/test-suit/starryos/embodied-bridge/` | 新增 RISC-V 构建与 QEMU 用例模板，CMake 将二进制安装到 guest 的 `/usr/bin`。运行期间生成 QEMU 配置和源指纹文件 |
| `docs/lcr-semantic-starry-control-guide-20261118.md` | 本报告 |

本机安装配置与凭据位置如下。

| 地址 | 内容 |
| --- | --- |
| `/home/oslab/.local/share/semantic/configs/semantic-server.yaml` | 全局默认指向 Flash，端点实际请求 `deepseek-flash` |
| `/home/oslab/.local/share/semantic/configs/agents/robot/AGENT.md` | 合并当前 `starry-control@0.2.1` 的 Robot Agent 指令 |
| `/home/oslab/.local/share/semantic/configs/agents/robot/role.yaml` | 本机 Robot Agent 的推理档位 `low` |
| `/home/oslab/.local/share/semantic/configs/secrets.json` | 桥接读取的平台登录配置，凭据内容由本机安装实例管理 |

原平台的项目、Robot Agent、`robot.run`、审批、设备与 Pilot 逻辑由现有 Semantic-Framework 提供。代码核对入口为 `/home/oslab/core_race/Semantic-Framework/internal/tool/builtin/robot.go`、`internal/security/middleware.go` 和 `internal/server/http/handlers/projects.go`。本次相连使用已有 StarryOS 内核及 `/dev/embodied`。新加入的图像处理和分段控制都在 guest 用户态 C 程序中。

## 9. 专有名词和缩写

| 术语 | 在本项目中的含义 |
| --- | --- |
| Semantic-Framework | 承载项目、对话、设备、技能、工作流和执行的框架 |
| Studio / Physics Viewer | Studio 是平台网页界面。Physics Viewer 是其中展示 MuJoCo 三维场景和机器人姿态的窗口 |
| Robot Agent / LLM | Robot Agent 是绑定具体机器人的对话角色。LLM 是大语言模型，这里使用 DeepSeek Flash 理解指令 |
| `robot.run` / Robot Execution | 前者是平台用于发起已安装机器人技能的工具，后者是一次正式执行记录，编号以 `rex-` 开头 |
| Robot Skill / Pilot / Worker | Skill 定义动作的输入、执行和结果。Pilot 接收平台任务。Worker 是 Pilot 启动的具体技能进程 |
| Bridge | WSL 中的 Linux 桥接程序，负责连接平台、StarryOS 与 MuJoCo |
| WSL / QEMU / RISC-V | WSL 是 Windows Subsystem for Linux。QEMU 用于运行虚拟机。RISC-V 是该 guest 使用的指令集架构 |
| Host / Guest / Edge Agent | Host 是运行 QEMU 和桥接器的 Ubuntu。Guest 是 QEMU 中的 StarryOS。Edge Agent 是 guest 内执行控制和像素处理的程序 |
| MuJoCo / Runtime | MuJoCo 是物理仿真引擎。Runtime 是提供场景、运动和相机接口的运行服务 |
| ABI / rootfs | ABI 是应用二进制接口。rootfs 是根文件系统，提供 guest 启动后使用的目录、程序与数据 |
| API / HTTP / TCP / TLS / WS | API 是程序接口。HTTP 用于调用平台和相机。TCP 用于可靠传输。TLS 用于 HTTPS 加密和身份验证。WS 指 WebSocket，可持续传送状态和姿态数据 |
| TCP MSS / TTL | MSS 是 TCP 最大分段报文长度。这里的 TTL 是一条控制请求允许的有效时长 |
| NPY / Base64 / RGB888 | NPY 是 NumPy 数组封装，Base64 将二进制数据用文本字符编码。RGB888 用三个 8 位通道表示每个像素 |
| CRC32 / SHA-256 | CRC32 帮助核对每帧收发内容是否一致。SHA-256 用作源码和像素的数据指纹 |
| 位姿 / 偏航 / mrad | 位姿包含位置与朝向。偏航是底盘绕竖直轴转动的角度。mrad 是毫弧度，1000 mrad 等于 1 rad |
| 质心 / 容差 | 质心是检测到的绿色像素平均位置。容差规定达到目标所需的允许误差 |
| 场景实例 / 代次 / 序号 | 实例标识一份正在运行的场景，代次用于区分场景重置或更换后的状态，序号用于关联 guest 请求和回执 |
| 闭环 / 伺服 | 闭环指控制决策使用执行后的实测反馈。伺服指仿真侧驱动模型跟踪一段目标的过程 |
