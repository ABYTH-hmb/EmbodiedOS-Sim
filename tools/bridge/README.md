# Semantic–StarryOS Bridge

Host Bridge连接Semantic/Pilot、StarryOS Guest Agent和MuJoCo。LLM只把自然语言转换为结构化动作；StarryOS参与控制决策与内核资源管理；MuJoCo负责物理执行和画面。

## 日常启动

```bash
cd /home/abyth/rust/EmbodiedOS-Sim
bash scripts/democtl.sh start
bash scripts/democtl.sh status
bash scripts/democtl.sh logs
bash scripts/democtl.sh stop
```

`start`使用`build/demo/manifest.json`中的prepared镜像，不重新编译内核，也不复制多GiB测试rootfs。内核、Edge Agent或bridge guest变化后，才需要重新执行完整测试并运行prepare。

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

## 性能对比

完整平台与Guest均ready后：

```bash
python3 tools/bridge/bench_backends.py --runs 5 --distance-mm 50
```

主结论比较Linux直连Robot API与Starry完整链路。启动、编译和场景准备时间单独报告，不计入动作执行耗时。
