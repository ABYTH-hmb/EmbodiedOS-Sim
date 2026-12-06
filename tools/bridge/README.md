# Semantic–StarryOS Bridge

Host Bridge连接Semantic/Pilot、StarryOS Guest Agent和MuJoCo。LLM只把自然语言转换为结构化动作；StarryOS参与控制决策与内核资源管理；MuJoCo负责物理执行和画面。

## 日常启动

```bash
cd /home/abyth/rust/EmbodiedOS-Sim
bash scripts/bridge-democtl.sh start
bash scripts/bridge-democtl.sh status
bash scripts/bridge-democtl.sh logs
bash scripts/bridge-democtl.sh stop
```

`start`使用`build/demo/manifest.json`中的prepared镜像，不重新编译内核，也不复制多GiB测试rootfs。内核、Edge Agent或bridge guest变化后，才需要重新执行完整测试并运行prepare。
常驻 Edge Agent 在 Guest 的控制台 shell 中作为子进程运行，控制连接可以长时间空闲。断线后仍会重连。同一请求的重放会返回原回执。

## 主要文件

```text
tools/bridge/
├── serve_control.py       # 常驻HTTP Bridge
├── prepared_guest.py      # prepared manifest生成与校验
├── verify.py              # Guest协议及Semantic物理反馈回归
├── bench_backends.py      # Linux直连与Starry完整链路对比
├── control_actions.py     # 底盘、关节和夹爪动作
├── control_contract.py    # Skill版本和输入约束
├── decision_backends.py   # Linux/Starry决策后端
├── mission.py             # 导航、抓取、放置的Guest放行
├── vision.py              # RGB帧和视觉闭环
├── semantic-pilot.patch   # Semantic Pilot接入补丁
├── skill/                 # starry-control Skill清单
└── tests/                 # Host协议、轴向和视觉测试
```

## 协议与仿真回归

只验证Bridge与真实StarryOS Guest协议：

```bash
python3 tools/bridge/verify.py --out build/bridge-test/protocol
```

Semantic场景已经运行时，验证底盘、机械臂、夹爪和视觉反馈：

```bash
python3 tools/bridge/verify.py \
  --semantic --axes --vision \
  --api http://127.0.0.1:3000/api/v1 \
  --out build/bridge-test/full
```

协议测试覆盖帧长度、序号、重复请求、TTL、断线重连和Guest源码指纹。Semantic模式还检查Guest分段目标与MuJoCo实测位置一致。结果写入指定目录的`evidence.json`和`qemu.log`。

## 自然语言演示

Studio选择当前R1 Pro Robot Agent，发送明确的单步指令，例如“前进5厘米”或“原地左转30度”。审批卡应调用`starry-control@0.3.0`。成功链路为：

```text
Studio → Robot Agent/LLM → Pilot → Bridge → StarryOS Guest
       → Bridge → Semantic Robot Command → MuJoCo → Studio
```

每次执行在当前Bridge会话目录生成`rex-*.json`，其中包含批准输入、Guest request/response、往返时间、MuJoCo反馈和最终结果。Guest串口日志中的`EDGE_RESULT`可证明StarryOS真实收到并处理了动作。

抓取和放置技能在下发实体动作前获取当前场景的 RGB 帧。StarryOS Edge Agent 使用 `IOC_VISION_CHECK` 校验帧龄。过期、缺失或校验失败时，Pilot 停止下发该步。`mission-*.jsonl` 记录相机帧校验值、帧龄及内核是否放行。

## 性能对比

完整平台与Guest均ready后：

```bash
python3 tools/bridge/bench_backends.py --runs 5 --distance-mm 50
```

主结论比较Linux直连Robot API与Starry完整链路。启动、编译和场景准备时间单独报告，不计入动作执行耗时。

## 双核视觉故障实验

`bench_vision_control.py` 通过本机 Semantic API 读取 R1 Pro 的 MuJoCo RGB 画面。实验按 100 ms 周期请求控制决策，注入 2.2 秒的图像传输停顿，并记录控制周期、视觉结果年龄、内核判定和实际偏航。每组结束后恢复起始偏航并保持静止。

四组分别是 Linux 原生用户进程、原单核桥接 guest、普通双核 guest、启用内核时间检查的双核 guest。桥接镜像支持最多两个 vCPU。日常演示用一个 vCPU，两种双核实验显式用两个 vCPU 启动同一镜像。CPU 0 处理控制请求，CPU 1 处理视觉。Linux 基线运行同一 C 程序和绑核布局，使用宿主的原生调度。

`--vision-gated` 通过 `/dev/embodied` 的 `IOC_VISION_CHECK` 请求内核检查观测时间。内核使用单调时钟返回检查时刻和许可位。观测时间为零、在未来或超过 1500 ms 时，内核返回拒绝。Bridge 转发前检查许可位和剩余有效期。原型采用 Guest Agent 提交的观测时间，MuJoCo 执行底盘动作。

```bash
cmake -S source/tgoskits/test-suit/starryos/embodied-bridge/c -B build/vision-mujoco/linux
cmake --build build/vision-mujoco/linux --target embodied-edge-agent
# 用 bridge-democtl.sh start-test / prepare 重新生成当前版本镜像，再停止演示进程。
# 原桥接清单记录第一版的内核、initrd、两个 rootfs 及 Edge Agent SHA。
python3 tools/bridge/bench_vision_control.py \
  --original-manifest build/vision-mujoco/baseline/original.json \
  --out build/vision-mujoco/experiment
```

实验要求本机已启动 R1 Pro 仿真场景，且相机画面中有偏离中心的绿色目标。默认四组包含历史单核镜像。当前版本只对照普通双核与门控双核时，添加 `--modes dual gated` 即可。

## 双核控制延迟对照

更新桥接 guest 镜像后，在 WSL 内运行下面的命令。选择 Linux 所见的两个不同核心上的 CPU。

```bash
python3 tools/bridge/bench_vision_latency.py --host-cpus 10 14 --blocks 8 \
  --cases shared split pinned-absolute host-collision --out build/vision-latency/run
```

每个实验块在同一个 guest 内交错执行各组。每组采样 200 个 10 ms 周期，记录控制周期开始延迟、开始后的控制计算时间、5 ms 超期次数、固定测试图的识别次数及宿主 vCPU 调度计数。`host-collision` 将两条 vCPU 线程绑定到同一个宿主 CPU，用于复现竞争。宿主绑核和绝对时间唤醒是可选的实验设置。

用同一宿主 CPU 配置复验 MuJoCo 闭环，可在 `bench_vision_control.py` 的双核组加 `--host-cpus 10 14`。绝对时间唤醒用于周期探针，MuJoCo 闭环的控制请求由 Bridge 驱动。
