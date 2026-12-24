# EmbodiedOS-Sim 过程性资料

[实验记录](实验记录/README.md) · [实验数据](实验数据/README.md) · [设计文档](../设计文档.md) · [线上仓库提交记录](线上仓库提交记录.md)

项目从一条 50 毫米的底盘指令起步，先验证 StarryOS 能把动作传给仿真端，再把规划、感知和控制移入客户机。最后用连续两箱的搬运任务检查机器人能否在第一次放箱后继续接单。以下按当时要解决的问题列出实现、测试与提交。

## 开发历程

| 阶段 | 关键问题与进展 | 阶段资料 | 代表提交 |
|---|---|---|---|
| 11 月 14 至 18 日 · 建立基线 | 固定 TGOSKits 上游版本，跑通 QEMU 启动和基础负载采集，明确上游组件与团队改动的边界。 | [基础版本与增量贡献](../设计文档.md#ch2) | [1070b8b8](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/1070b8b81d4a8fedfb74361bc2ca5b9708910fa1)、[89a46ca8](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/89a46ca89cf121fc999aa527c55ef54f4c204a8d) |
| 11 月 23 至 30 日 · 动作桥接与内核实验 | 让执行进程常驻，减少重复启动。分别验证线程准入、缓冲区配额与软件作业仲裁，记录响应尾延迟和超期次数。 | [动作路径与调度对照](../设计文档.md#ch8) | [3ea705d4](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/3ea705d4bcad36ecc7b93d2cbdb85dab7697539b)、[d6daf7a6](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/d6daf7a64f358c41d06e4645997a6e20eb1222b6)、[5520dbb0](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/5520dbb0c9c65434b2aefc2f5a2bda17957badd0) |
| 12 月 4 至 6 日 · 平台移植 | 分步检查网页、服务、Pilot 和能力进程，解决启动争用，核对原生固定四步搬运的执行回执与落点。 | [模块实现](../设计文档.md#ch4) · [问题与修复](开发记录/问题与解决记录.md) | [6030626c](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/6030626c992ab0c9f70581229f65117e6700ecf1)、[ab1d0fe0](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/ab1d0fe0ac04ccc4f8f39f30c76f87c9743d4bf2)、[5a306d97](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/5a306d977dba076bee17e56b3ffc0b1612bd3a16) |
| 12 月 6 至 10 日 · 性能定位 | 建立六类实验，分别记录模型等待、控制响应与物理完成时间。验证 KVM 启动和双臂求解改动。 | [运行与分析指南](../../experiments/d2-history/实验记录/D2实验运行与分析指南.md) · [自然语言复验](../../experiments/d2-history/实验记录/D2_DeepSeek三组自然语言搬运复验报告_20261209.md) | [dcfaa87f](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/dcfaa87f487632692ea12355f2817ca35cc7dd67)、[56db45b5](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/56db45b5b6e8a02732efa5ab65277e6d4616d867)、[2aad363d](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/2aad363da4a34acbb0d9e198479749daf72effc2) |
| 12 月 11 至 16 日 · 五组对照 | 先归档 Linux、Fair、Opt1，再核对 Opt2 与联合组。保留未通过的轮次，区分单箱、连续双箱和并发调用。 | [前三组结果](../../experiments/d2-history/实验记录/D2_前三组实验结果与对比分析.md) · [五组汇总](../../experiments/d2-history/实验数据/d2-opt2-matched/README.md) · [断线重连](../../experiments/d2-history/实验数据/d2-opt2-matched/F2.md) | [120f980c](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/120f980c864dbd099b5b00d1dc4908cf5e037aca)、[ed50f4d7](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/ed50f4d7bc1f761a0c6c66c92c1785ad3658b7ed)、[6c6a367c](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/6c6a367ca84205c645bc3a9a1a79f1c8f3772f3d) |
| 12 月 18 至 20 日 · 设计与验收整理 | 按九个模块说明调用关系，补充同类项目对照、逐箱验收和内核检查路径。 | [系统架构](../设计文档.md#ch3) · [同类项目比较](../设计文档.md#ch8) · [逐箱验收](../设计文档.md#ch9) | [1d9a5a88](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/1d9a5a882b387336d4e5642779de0b8e09f56bde)、[252db55b](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/252db55be5a496aa0279e30e2313f1baea2525ba)、[e334e1a1](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/e334e1a12c9081528df7b686f48a2026f0357b8d) |
| 12 月 20 至 21 日 · 双核 v236 正式实验 | 固定双核版本，完成 A 至 F 的 38 个工况。按计划逐项核对 267 份回执和 705 条判定。 | [六组报告](实验记录/04_六组对照/StarryOS双核v236_正式实验与六组对比报告.md) · [实验数据](实验数据/README.md) | [39b8851d](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/39b8851db7698bbb19795f2ba8d8a23ab57bc620)、[70160bd7](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/70160bd77e026069eeb3410cd1a7cb729068bf1c) |

[提交记录](线上仓库提交记录.md)以 [26996e5f](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/26996e5fca8bcbe30157baaf46a605069280c126) 为截止点，当时主线可追溯到 **182 次提交**，其中 12 次为合并提交。明细给出每项的日期、作者、原始说明和仓库链接。

## 双核 v236 正式实验

| 材料 | 查看内容 |
| --- | --- |
| [实验记录](实验记录/README.md) | [主要结论](实验记录/01_结论与复核/01_实验结果与有效性分析.md) · [实验条件](实验记录/01_结论与复核/02_实验条件与复核方法.md) · [六组对照](实验记录/04_六组对照/StarryOS双核v236_正式实验与六组对比报告.md) |
| [实验数据](实验数据/README.md) | [38 个工况](实验数据/正式实验-38工况六组对照.csv) · [443 项指标](实验数据/正式实验-443项指标六组明细.csv) · [705 条判定](实验数据/正式实验-705项判定索引.csv) · [267 份回执索引](实验数据/执行记录与日志索引.csv) |
| [开发记录](开发记录/) | [问题与解决记录](开发记录/问题与解决记录.md) · [AI 使用说明](开发记录/AI使用说明.md) |

从仓库根目录运行 `python3 -B experiments/starry-v236/verify_final.py`，可核对[原始实验包](../../experiments/starry-v236/final_exp/README.md)。[历史实验](../../experiments/d2-history/README.md)保留设计文档引用的单核结果和 12 月 19 日的阶段复验。

<a id="original-plan"></a>

## 立项时的实施计划

下表保留移植初期的工作分解与验收条件。实际进度和测试结果见上方时间线。

本轮由 hmb 负责。区域赛提交日期为 2026 年 12 月 20 日。

| 阶段 | 工作 | 完成条件 |
| --- | --- | --- |
| 1. 清理并建结构 | 以 hmb 历史实现为对照，移除旧桥接、旧 Pilot 转发补丁和专用测试入口。准备官方平台发布包、Guest 初始化和 x86_64 QEMU。 | 一个启动入口，生产构建仅依赖 StarryOS、官方 Semantic 发布物和 Linux MuJoCo 接口。 |
| 2. 原生应用兼容 | 分别验证 Guest、MuJoCo、Semantic Server、Studio、SDK、AbilityFramework 和 Pilot。 | 每一层独立通过后供下一层使用，使用浏览器、实际场景和心跳确认。 |
| 3. 抓取闭环 | 先用固定输入完成导航、抓取、携物和放置，再接 DeepSeek 自然语言计划。检查动作终态、稳定持物和落点。 | 从干净环境启动全链路，复跑同一条真实抓放任务并冻结基线。 |
| 4. 内核能力 | 在实际控制、图像和规划任务的工作线程接入 libembodied，按同一平台配置验证受管调度、缓冲、双核视觉。 | 按特性开关对照实际应用路径，有真实负载和内核事件相互印证。 |
| 5. 提交 | 固定镜像、场景、组件版本和演示指令。复跑原平台、hmb 旧桥接和新 Guest。 | 独立记录全链路成功率、耗时和系统边界。部分完成时按已验证的范围提交。 |

首轮选择 x86_64，便于验证原版 CPython 与模型依赖。RV64 历史桥接版用于回归。内核效果比较使用同架构、同核数、同场景和同任务，并记录模型、审批等待、规划与仿真分段耗时。

具体操作见[平台装配与启动核查](../平台装配与启动核查.md)，验收条件见[连续作业可靠性与验收分析](../设计文档.md#ch9)。
