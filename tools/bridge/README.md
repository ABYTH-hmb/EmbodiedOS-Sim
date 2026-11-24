# 在本机验证 Semantic 与 StarryOS 的连接

日常联调优先使用仓库根目录的统一生命周期命令：

```bash
bash scripts/democtl.sh status
bash scripts/democtl.sh start
bash scripts/democtl.sh logs
bash scripts/democtl.sh stop
```

`start` 使用经过完整测试后生成的 prepared 清单，直接以 QEMU snapshot 模式读取已验证 rootfs，不执行
多GB测试镜像复制。内核、Edge Agent 或 bridge guest 测试代码变化后，运行一次
`start-test → prepare → stop` 更新清单。下面的 `verify.py` 和完整 xtask 流程仍用于协议回归和提交前验收。

在 EmbodiedOS-Sim 仓库根目录执行：

```bash
source build/wsl-env.sh
python3 tools/bridge/verify.py --out build/bridge-test/protocol
```

这个模式启动 RISC-V StarryOS 和 Linux Bridge，测试分帧、动作范围、去重、乱序拒绝、超长帧、无效 TTL、连接断开和重新连接。测试用例由脚本临时启用，由 `cargo xtask starry test qemu` 构建和运行。Edge Agent 在真实 guest 内核中读取设备 ABI，宿主比对 ABI、协议版本和当前程序源码指纹。

要测试真实仿真反馈，先启动本机 Semantic 服务，在 Studio 打开运行中的 R1 Pro 拆垛测试场景。机器人应处于空闲且接近初始姿态，测试时由此脚本独占场景控制。保护本机 `configs/secrets.json`，使用脚本的默认路径或 `--secrets` 指定路径。脚本从本地文件读取登录凭据，不打印凭据。

```bash
CARGO_PROFILE_RELEASE_LTO=false CARGO_BUILD_JOBS=1 \
  python3 tools/bridge/verify.py --semantic --axes --pilot-motion \
    --api http://127.0.0.1:3000/api/v1 --out build/bridge-test/full
```

- `--semantic` 在本机仿真中执行底盘往返和注入阻挡保持，用实际位姿反馈校验 StarryOS 算出的分段目标。
- `--axes` 验证空载左臂第 1 关节和左夹爪。关节起点须在 −30 至 +30 mrad，夹爪起点须在 0 至 6 mm。达到测试目标后回到本轮读取的起点，结果记录在 `axis_baselines` 和 `axis_final`。超出起始范围时日志会显示实测值，可在 Studio 重置演示场景后再跑。
- `--pilot-motion` 使用 Studio 的 Robot Skill 调试 API 下发 `starry-motion-demo`，在一次真实 Pilot 执行中启动运动、读取物理反馈并把 guest 回执写回平台。
- `--pilot` 使用独立的 `starry-hold-probe` 验证只读回执，也可和直接仿真接口的运动验证配合。
- `--pilot-motion --cancel-motion` 在底盘运动期间调用平台的停止接口，检查轨迹被取消、平台记录停止和场景实际保持。该用例会把机器人留在停止位置。
- `--external-qemu` 是调试入口，验证器仅管理 Linux 侦听套接字。调用方需另外提供带当前 Edge Agent 的真实 guest，并独立检查该 guest 的退出和串口日志。

`evidence.json` 记录任务号、序号、返回状态、仿真命令 ID、目标与实际值以及测试终态。默认运行同时记录 `qemu.log`。测试产物放在 `build/` 中。8 GB 左右的机器可使用命令中的非 LTO 配置减轻编译内存压力。该配置适用于功能验证，性能测试应继续采用原定构建参数。

验证协议见 [PROTOCOL.md](PROTOCOL.md)。底盘、机械臂和夹爪的底层执行由 Semantic 的仿真命令 API 承担。下文分别说明相机闭环和原生技能控制。

### 使用真实 RGB 画面控制底盘

在相同的 R1 Pro 拆垛测试场景中启用 `--vision`。建议起始朝向在场景默认方向附近，测试会摆放两个对照视角，并在正常完成后恢复原朝向。

```bash
CARGO_PROFILE_RELEASE_LTO=false CARGO_BUILD_JOBS=1 \
  python3 tools/bridge/verify.py --semantic --axes --pilot-motion --vision \
  --api http://127.0.0.1:3000/api/v1 --out build/bridge-test/vision
```

需要本机相机接口（默认 `http://127.0.0.1:8036`，可传 `--camera-origin`）。图像监听默认 `127.0.0.1:18467`，与控制和 Pilot 回调各用独立端口。需要手动启动 QEMU 时，向 guest 程序传入控制端口及图像端口，例如 `embodied-edge-agent 10.0.2.2 18463 18467`。验证器记录每一帧的宿主 SHA-256、CRC、采样时间、guest 质心及实际偏航结果。它还检查六类图像输入故障与目标缺失时的保持结果。

无需 OpenCV 或额外 Python 依赖。主机基本算法和封装检查可直接执行：

```bash
edge=source/tgoskits/apps/starry/embodied-runtime/edge-agent
cc -std=c11 -Wall -Wextra -Werror -fsanitize=undefined \
  "$edge/vision.c" "$edge/vision_test.c" -o build/edge-vision-test
build/edge-vision-test
python3 tools/bridge/tests/test_vision.py -v
python3 tools/bridge/tests/test_axes.py -v
```

## Studio 常驻控制

本机 Studio 支持两类控制。精确步进和绿色托盘对准使用 `starry-control@0.3.0`。抓取、放置和导航使用原生技能，由本机 MuJoCo Pilot 等待 StarryOS 决定后下发每个动作。

部署`semantic-pilot.patch`并设置`SEMANTIC_STARRY_CONTROL=1`后，基础控制使用Pilot内置的常驻适配器直接调用`/control/run`，不会为每次执行启动Python Worker。Pilot仍保存正式Execution、锁定机器人并处理`/control/stop`。`skill/control_skill.py`仅作为Schema/安装包内容和旧Pilot兼容回退。Bridge在成功终态不重复Hold；失败、取消或连接不确定时同步Hold并核对状态。

### 产品主对照和辅助后端消融

答辩主结果比较“Linux直接Robot API”与“自然语言→Pilot快路径→Bridge→StarryOS→MuJoCo完整链路”，两者使用相同动作、场景和轨迹参数；冷启动单独报告。

下面的脚本是辅助消融，两组都走相同平台链路，只隔离guest决策：

完整平台和Bridge启动、`democtl status`显示Guest live后执行：

```bash
python3 tools/bridge/bench_backends.py --runs 5 --distance-mm 50
```

两组都走同一个Pilot快路径、Bridge、Semantic Command和MuJoCo路径，仅输入的`backend`不同。脚本交错运行`linux`与`starry`，结果保存到`build/bench/`。主对照用于产品结论，辅助消融用于定位guest开销，不能混成一个指标。

### 构建带 StarryOS 接入的 Semantic Pilot

基础控制快路径以及原生导航、抓取、放置的mission gate都需要部署 Semantic-Framework 侧的 Pilot 改动。补丁以 Semantic-Framework 提交 `6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7` 为基线。以下命令假定两个仓库在同一父目录，且 Semantic-Framework 工作树尚未应用该补丁。

```bash
cd ../Semantic-Framework
git apply --check ../EmbodiedOS-Sim/tools/bridge/semantic-pilot.patch
git apply ../EmbodiedOS-Sim/tools/bridge/semantic-pilot.patch
CGO_ENABLED=0 go test ./internal/pilot ./cmd/semantic-pilot
CGO_ENABLED=0 go build -o .output/starry-control/semantic-pilot ./cmd/semantic-pilot
```

按[连接、启动和使用报告](../../docs/semantic-integration.md)部署到本机 MuJoCo bundle 并配置 Robot Agent。启动 Semantic Server 时设置 `SEMANTIC_STARRY_CONTROL=1`。如果没有本机的 `semantic-env.sh`，先将 Semantic 安装的 `bin` 目录加入 `PATH`。Ubuntu、Rust 和 QEMU 环境需使用本机已安装的工具链。报告中的 WSL 路径是联调机器上的实例路径。

### 启动常驻桥接

启动兼容仿真后，从 EmbodiedOS-Sim 仓库根目录执行下面的命令。

```bash
source build/wsl-env.sh
CARGO_PROFILE_RELEASE_LTO=false CARGO_BUILD_JOBS=1 \
  python3 -u tools/bridge/serve_control.py \
  --out "build/starry-control/session-$(date +%Y%m%d-%H%M%S)"
```

等候 `STARRY_CONTROL_READY`，在 Studio 选择 R1 Pro 的 Robot Agent，再发送例如「原地向左转 90 度」。技能接收相对距离或累计相对角度，StarryOS 根据实际反馈分段计算。短动作按目标收紧到达容差，长动作由执行超时和进度检查约束。关节与夹爪使用仿真型号的行程。

切换项目后，先运行该项目中的兼容 R1 Pro 场景并确认 Pilot 在线。桥接会在下一条获批任务开始时重新核对项目和场景，视觉任务还会校验相机所在的场景实例。每次执行的 `rex-*.json` 和 guest 串口 `qemu.log` 写到本次 `--out` 目录。


用 Studio 的 R1 Pro Robot Agent 输入「拿起物体 tote-large-smoke」。从初始姿态可先发出「导航到物体 tote-large-smoke 的抓取工位」，等待导航完成后再抓取。实际动作由 Studio 审批后启动。在运行中的桥接输出目录中，用 Studio 显示的执行 ID 查找 `mission-rex-*.jsonl`。记录按时间顺序包含已批准的目标、guest 放行序号和 MuJoCo 动作反馈。原生技能使用 Linux 中已有的几何、轨迹和仿真能力，StarryOS 维护任务身份及在途物理动作状态并决定能否继续。
