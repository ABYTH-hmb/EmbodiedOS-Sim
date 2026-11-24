# EmbodiedOS-Sim

面向具身智能场景的StarryOS混合关键性扩展，参加操作系统内核赛道。项目以TGOSKits/StarryOS为内核基座，通过仿真验证任务调度、过载降级和资源管理，不依赖真实机器人硬件。

区域赛目标日期：2026-12-20。完整排期见[PLAN.md](PLAN.md)，逐步操作见[GUIDE.md](GUIDE.md)。

## 项目目标

最终答辩链路：

```text
Semantic Studio自然语言指令
→ Semantic Agent / LLM生成结构化动作
→ Pilot常驻Starry适配器
→ 常驻Host Bridge
→ StarryOS Guest Agent
→ /dev/embodied与Guest控制计算
→ Host Bridge
→ Semantic Robot Command API
→ plugin-mujoco → MuJoCo
→ 执行结果返回Semantic
```

开发时先跑通更短的Robot API基线，再增加自然语言入口：

```text
Semantic RobotState
→ Host Bridge
→ StarryOS Guest Agent
→ Guest计算Action
→ Semantic Robot Command
→ MuJoCo
```

Semantic负责平台编排和仿真展示，StarryOS参与真实控制计算和内核资源管理，MuJoCo负责物理仿真。StarryOS不负责Studio画面渲染。

`starry-control@0.3.0`走Pilot内置常驻快路径：保留平台执行ID、机器人互斥、取消和终态，但不为每条基础动作启动Python Worker。Skill目录继续提供Agent发现所需的Schema和兼容回退；导航、抓取和放置仍走原生Worker/Ability路径。成功动作不重复Hold，异常和取消必须确认Hold。

## 当前状态

截至2026-11-23，各分支状态如下：

| 分支 | 当前内容 | 状态 |
|---|---|---|
| `main` | TGOSKits固定基线、`/dev/embodied`骨架、基础脚本、最新Plan/Guide | 集成基线 |
| `hmb` | 画像准入、计账、LO/HI/RECOVERING、buffer、accel、QEMU用例和证据 | 已实现，待按PR合入main |
| `lcr` | 完整闭环、快速启动、公平后端A/B，以及选择性合入的内核创新与调度适配 | 集成验证中 |
| `xmj` | Semantic vendor源码、平台版本、Robot API证据和实验分析 | 已实现，待合并 |

`main`仍只是集成基线；完整闭环目前在`lcr`分支运行，`hmb`的内核创新主体已选择性合入`lcr`并开始QEMU回归，Semantic vendor源码仍在`xmj`。只有按Guide验收合并后，才可把这些能力表述为`main`已有。

已有内核增量的主要范围：

- `/dev/embodied`稳定ABI和feature门控；
- HC/SC/AI/BE任务画像与项目级准入；
- 画像到上游Deadline/CBS的事务式接线及当前线程策略切换兼容修复；
- job边界计账和LO/HI/RECOVERING状态机；
- buffer对象池、类别配额和generation句柄；
- AI job有界队列、排序、取消、超时和软件后端；
- sched、buffer、accel、e2e、runtime和A/B测试。

仍需重点完成：

- 将`xmj`的Semantic源码与`lcr`的Pilot改动合并为一份源码；
- 固定mujoco-runtime准确版本、许可证和安装方式；
- 完成画像到上游Deadline/CBS真实接线的QEMU回归；
- A/B/C/C-S正式实验和边缘设备适配。

## 简化后的目录

```text
EmbodiedOS-Sim/
├── source/
│   ├── UPSTREAM_COMMIT.txt
│   └── tgoskits/                         # 完整TGOSKits vendor树
│       ├── os/StarryOS/kernel/src/embodied/
│       ├── apps/starry/embodied-runtime/ # Edge Agent、负载、遥测与测试
│       └── test-suit/.../embodied-*/
├── platform/                             # 合并xmj后出现
│   ├── semantic/                         # 固定Semantic源码，直接包含Pilot改动
│   └── VERSIONS.md                       # MuJoCo运行包与资产也在此固定
├── tools/
│   ├── bridge/                           # Host Bridge、正式Skill与tests/
│   └── analyze/                          # 合并hmb/xmj后填充
├── scripts/                              # 构建、测试、启动和演示脚本
├── docs/                                 # 设计与报告
├── evidence/                             # 合并后保存关键证据
├── PLAN.md
├── GUIDE.md
└── README.md
```

不再扩展`integration/`、`artifacts/`或daily日志目录。Guest负载保留在`embodied-runtime/workloads`，Bridge不重复实现Guest控制决策。

## 固定上游

TGOSKits来源记录在`source/UPSTREAM_COMMIT.txt`：

```text
url=https://github.com/rcore-os/tgoskits.git
branch=dev
commit=3686ff71f00072fdf13edc3785c06a790899d47b
```

上游EDF/CBS、memfd和硬件驱动不能作为本项目原创。项目贡献是具身任务画像、准入适配、模式降级、buffer/accel联动及平台闭环。

## 当前可运行命令

在Ubuntu 22.04开发虚拟机中：

```bash
cd /home/abyth/rust/EmbodiedOS-Sim
source ~/.cargo/env

# 构建StarryOS基线
bash scripts/build-baseline.sh

# QEMU启动并保存串口日志，参数为超时秒数
bash scripts/run-baseline.sh 600

# 输出相对冻结上游的贡献差异
bash scripts/diff-upstream.sh

# 已准备环境的日常联调/答辩入口
bash scripts/democtl.sh start
bash scripts/democtl.sh status
bash scripts/democtl.sh logs
bash scripts/democtl.sh stop

# 完整平台已启动且Guest live后，公平比较两种决策后端
python3 tools/bridge/bench_backends.py --runs 5 --distance-mm 50
```

内核、Edge Agent或桥接Guest测试代码变化后，执行一次`start-test → prepare → stop`更新prepared清单，再恢复快速启动。

`lcr`已合入项目测试入口，可在当前集成分支执行：

```bash
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-sched
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-buffer
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-accel
FEATURES="starry-kernel/embodied" bash scripts/run-tests.sh case qemu/system/embodied-e2e
```

QEMU TCG下首个用例可能需要10—20分钟。`run-tests.sh`默认把已校验根文件系统保存在`target/starry-test-rootfs-cache`，后续用例复用；不要并行启动多个测试，否则会争用构建锁和镜像缓存。

## 三阶段路线

### 1. 全链路基线（11月18日—11月30日）

导入并启动Semantic和MuJoCo；实现Bridge与Guest Agent；通过Semantic现有Robot API跑通多步控制；最后增加答辩需要的自然语言→Pilot→薄Skill/Ability入口。

基线验收：固定场景连续10次至少成功9次；同一`task_id`贯穿链路；StarryOS真实计算Action；异常时通过Semantic调用hold。

### 2. 内核创新（12月1日—12月10日）

建立HC/SC/AI/BE真实负载；把画像接入上游Deadline/CBS；验证LO/HI恢复和buffer/accel联动；完成A、B、C、C-S每组至少30次的可复现实验。

### 3. 边缘硬件（12月11日—12月15日）

优先选择TGOSKits已有板级支持的设备；先跑上游硬件冒烟和网络，再部署带`embodied` feature的StarryOS及同一Guest Agent。只切换Bridge endpoint，不分叉协议和控制代码。

## 分工

| 成员/分支 | 主责 |
|---|---|
| hmb | StarryOS Guest、ABI、调度接线、集成和边缘启动 |
| lcr | mujoco-runtime、Host Bridge、轨迹转换和仿真故障测试 |
| xmj | Semantic部署、Project/scene自动化、自然语言入口和实验分析 |

公共协议和ABI修改必须同步两端测试。`main`只合入通过对应验收的PR，不直接堆叠未验证功能。

## 文档入口

- [PLAN.md](PLAN.md)：三阶段目标、时间和止损规则；
- [GUIDE.md](GUIDE.md)：从当前代码开始的完整操作步骤；
- [NOTES.md](NOTES.md)：开发环境、已知问题和历史验证；
- [docs/semantic-integration.md](docs/semantic-integration.md)：Semantic、Bridge、StarryOS与MuJoCo的接线说明；
- [docs/runtime-baseline.md](docs/runtime-baseline.md)：Guest runtime基线、实验结果和复现入口；
- [docs/EmbodiedOS_完整实施方案.md](docs/EmbodiedOS_完整实施方案.md)：较完整的设计背景。

## 表述边界

- QEMU数据只用于相对比较，不宣称真实硬实时保证；
- 当前accel是软件仿真后端，不宣称真实NPU加速；
- Studio画面来自MuJoCo Runtime，内核影响机器人控制行为而非Viewer渲染帧率；
- 未合入`main`或未取得实验证据的功能必须标记为“开发中”。
