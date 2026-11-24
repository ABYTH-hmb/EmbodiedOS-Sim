# EmbodiedOS-Sim 三阶段计划

更新日期：2026-11-24

截止日期：2026-12-20（12月19日内部冻结）

团队：hmb、lcr、xmj，每人每天约3小时

## 1. 项目目标

先用最少代码跑通Semantic—StarryOS—MuJoCo基线，再完善已有内核创新，最后适配边缘设备。

```text
Studio自然语言 → Semantic Agent/LLM → 结构化starry-control输入
 → Pilot常驻Starry适配器（保留身份、互斥、取消和终态）
 → 常驻Host Bridge
 → StarryOS Guest Agent
 → /dev/embodied与Guest控制计算
 → Host Bridge
 → Semantic Robot Command API
 → plugin-mujoco → MuJoCo
 → 新RobotState回到Guest
```

Linux直接Robot API是原平台性能基线。答辩主链保留自然语言和Pilot管理能力，但`starry-control@0.3.0`不再为每次动作启动Python Worker，而由Pilot常驻适配器直接调用Bridge；复杂原生Skill继续走Worker/Ability路径。Bridge仍是唯一控制会话，MuJoCo核心不修改。

## 2. 简化后的项目结构

```text
EmbodiedOS-Sim/
├── source/
│   ├── UPSTREAM_COMMIT.txt
│   └── tgoskits/                         # 已有完整TGOSKits
│       ├── os/StarryOS/kernel/src/embodied/
│       ├── apps/starry/embodied-runtime/ # Edge Agent、负载、遥测与测试
│       └── test-suit/.../embodied-*/     # 内核、runtime与bridge测试
├── platform/                             # 从xmj合并
│   ├── semantic/                         # 固定Semantic源码并承接Pilot改动
│   └── VERSIONS.md                       # Semantic、MuJoCo运行包和资产版本
├── tools/
│   ├── bridge/                           # Host Bridge、一个正式Skill、tests/
│   └── analyze/                          # 从hmb/xmj合并
├── scripts/                              # 构建、启动、演示、测试
├── docs/                                 # 架构、实验和报告
├── evidence/                             # 少量关键日志、CSV和图表
├── PLAN.md
├── GUIDE.md
└── README.md
```

不再新增`integration/`、`artifacts/`、`replay/`或daily日志目录。Guest负载集中在已有`embodied-runtime/workloads/`；生产Bridge与测试夹具分目录，不强行合成单文件。

## 3. 第一阶段：跑通基线

时间：11月18日—11月30日。

截至11月24日，`lcr`已跑通Semantic Studio自然语言→Pilot→Host Bridge→StarryOS Edge Agent→MuJoCo，并针对实测瓶颈增加Pilot常驻快路径：基础控制跳过每次Python Worker启动，成功终态不重复Hold，失败、取消和断线仍同步Hold。当前先部署并复测快路径，再固定MuJoCo版本、合入Semantic vendor源码并进行10轮基线验收。

1. 固定并导入Semantic与mujoco-runtime源码和许可证。
2. 独立启动Semantic、plugin-mujoco和StarryOS/QEMU。
3. lcr实现Bridge：通过Semantic API读取RobotState、提交Robot Command、查询终态和hold。
4. hmb实现Guest Agent：接收位姿，在Guest内调用`/dev/embodied`并计算限幅动作。
5. xmj完成Semantic登录、Project、scene及ID配置自动化。
6. 跑通RobotState→Guest→Action→Semantic→MuJoCo多步循环。
7. 测试成功、超时、重复任务、Guest断线、Runtime断线和取消。
8. 测量Linux直连API与Starry完整自然语言链路；热路径目标为请求接受不超过300ms、额外编排不超过800ms，guest两次决策不超过50ms。

验收：Semantic真实管理场景；StarryOS真实计算动作；MuJoCo状态真实变化；同一`task_id`贯穿链路；固定场景连续10次成功不少于9次；异常时机器人hold且只有一个终态。

分工：hmb负责Guest、内核ABI和总集成；lcr负责MuJoCo及Bridge；xmj负责Semantic部署、配置和演示入口。

## 4. 第二阶段：完善内核创新

时间：12月1日—12月10日。

当前画像、准入、LO/HI/RECOVERING、buffer配额和AI job软件后端已经存在。下一步只补关键缺口：

1. hmb把已准入画像接入上游EDF/CBS，并阻止受管任务绕过准入；QEMU已暴露并修补当前线程Fair→Deadline时的CBS定时器所有权兼容问题，正在回归。
2. lcr让真实Guest控制/感知负载使用现有画像和buffer；小消息继续走socket，不强行上共享内存。
3. xmj让模拟AI负载使用现有accel接口，并采集平台终态和数据。
4. 产品主对照使用“Linux直接Robot API”与“自然语言→Pilot快路径→Bridge→StarryOS→MuJoCo完整链路”；同一Skill链路仅切换`linux`/`starry`后端作为辅助消融，用于分离平台编排和guest决策开销。随后运行A=fair、B=原生Deadline/CBS、C=完整联动、C-S=关闭联动的内核实验。

指标：任务成功率、deadline miss、P50/P95/P99、模式切换与恢复时间、CPU利用率。每组至少30个独立run，保持场景、seed、目标和干扰一致。

## 5. 第三阶段：边缘设备适配

时间：12月11日—12月15日。

只替换Guest运行位置和Bridge地址，Semantic、MuJoCo和协议不变。依次验证交叉编译、网络、Guest Agent、`/dev/embodied`和完整闭环；对比QEMU与设备的延迟、抖动和资源占用。12月13日前StarryOS不能原生启动，则使用“边缘设备Bridge＋QEMU StarryOS”保底，并在报告中如实说明。

## 6. 提交冲刺

- 12月16日：功能冻结，只修缺陷。
- 12月17日：完成报告、贡献地图和干净环境复现。
- 12月18日：录制正式演示和备用视频。
- 12月19日：冻结并上传源码、数据、PPT和视频，下载回验。
- 12月20日：仅处理提交平台异常。

止损：11月24日Guest—MuJoCo未通则只做base trajectory；11月27日Semantic链路未通则全员联调；11月30日基线未验收则停止内核新功能；任何创新破坏闭环立即用feature关闭。
