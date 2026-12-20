# AI 使用说明

## 一、概述

团队以 Codex 辅助代码阅读、实验排查和材料整理。自然语言搬运中的 DeepSeek 负责把任务编排成已有 Skill 的调用序列，用户审批后由 Pilot 执行。Workflow ID 关联每步 Skill 回执，MuJoCo 记录物体终态。

## 二、工具与大模型

| 工具 | 模型或服务 | 用途 |
|---|---|---|
| Codex | 分支协作记录确认了工具名称，未固定开发会话的模型版本 | 使用终端、Git、SSH 与日志定位代码路径并核验数字 |
| Semantic Robot Agent | 验收样本调用 DeepSeek | 澄清指代、生成可审批的计划；由 Pilot、Skill 和能力后端执行 |

## 三、使用场景

对照初版与优化桥接的提交，查找每个动作的 Worker 启动与 Hold 调用。阅读调度用例的释放和完成字段，确定 8 毫秒线程计算与墙钟响应的关系。通过测试摘要把箱体位姿和执行号对应，再生成对照表。

## 四、AI 成果范围与人工修改

团队确定迁移边界、负载、对照组和验收要求。AI 协助执行既有用例和整理证据。早期曾把两个接口的接受耗时直接并列；核对调用路径后，项目将平台比较的终点修订为动作完成且位姿稳定。

## 五、正确性保障与对抗式验证

先核对 Git 版本和 QEMU 配置，再看原始输出或验收摘要。控制样本同时保留响应分位数和超期次数。这样，即使分位数下降，也可以看出两个策略仍各超期 120 次。

例如，`docs/过程性资料/开发记录/runtime-baseline.md` 把调度对照写作 Linux Fair。检查用例才可确定普通线程是在与受管组相同的 Guest 中验证 `SCHED_OTHER`。同一个“Linux”词在基础动作实验又确实指原平台直连；文稿保留两种取样环境，并给出各自入口。[策略检查源码](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/source/tgoskits/test-suit/starryos/qemu/system/embodied-sched/src/main.c) · [基础动作对照](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/与类似项目对比分析.md)

## 六、仿真闭环

原生固定输入搬运将 Studio 的四次执行、Guest 的能力调用和同一代次的 MuJoCo 位姿相互对应。单次 HTTP 202、七个健康心跳或模型输出的一段计划，各自只能说明链路中的一个环节。

## 七、与 AI 的交互记录

下表按问题、工具协助和验证证据整理交互记录。原分支保留了[项目开发说明](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/AI使用说明.md)。

<a id="ai-summary"></a>

### 会话总览

| 工作单元 | 对应阶段 | AI 主要承担 | 团队要求与核验 |
|---|---|---|---|
| 桥接性能复盘 | 11 月基础动作对照 | 对照进程启动、适配器位置与 Hold 路径 | 用同一物理动作的执行终态与位置比较 |
| 内核用例 | 11 月资源策略基线 | 阅读 Fair、EDF/CBS 及软件队列的计时字段 | 同轮比较，列出样本数、超期与低关键任务代价 |
| 系统归属 | 平台移植与验收 | 梳理 Studio、Pilot、Ability 与 MuJoCo 的位置 | 核实实际能力端点，分别记录混合与原生配置 |
| 参赛材料 | 文档整理 | 关联任务 ID、场景代次和测量表 | 只有能追至 hmb 或 main 记录的数值才入表 |

### 贯穿始终的协作方式

**先核验接口。** 以计划释放、线程开始及计算完成的源码定义解释响应与抖动，以 Robot Command 和技能调用的实际路径确定平台计时口径。

**再核验物理结果。** 程序返回完成后查询箱体中心、夹具接触和托盘承载。发生断线时按同一调用 ID 查询执行记录；重新生成的任务不能替代原任务的终态。

**保留能推翻判断的记录。** 曾把平台接受请求的速度当作动作响应。对照接口后发现，接收命令、建立任务和物理到位处于不同阶段，因此改以位姿稳定作终点。另一处是内核实验：尾延迟下降而超期次数未减少，两项必须同时列出。前者修正计时边界，后者限制可以宣称的收益。[原协作摘要](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/AI交互记录摘要.md) · [三组用例结果](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/docs/runtime-baseline.md)

### 脱敏与记录留存

会话摘要保留提交、问题与判据。认证凭据和模型密钥留在实际部署环境。[分支协作记录](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/AI交互记录摘要.md) · [验收摘要](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/evidence/module-acceptance-20261205.json)

## 八、答辩解释范围

成员可沿报告给出的提交、用例和观测说明自己负责的环节。涉及原生自然语言搬运或视觉门控命中率时，以相应部署下的验收记录为准。
