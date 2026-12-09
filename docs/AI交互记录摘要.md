# AI 交互记录摘要

## 一、会话总览

| 工作单元 | 对应阶段 | AI 主要承担 | 团队要求与核验 |
|---|---|---|---|
| 桥接性能复盘 | 11 月基础动作对照 | 对照进程启动、适配器位置与 Hold 路径 | 用同一物理动作的执行终态与位置比较 |
| 内核用例 | 11 月资源策略基线 | 阅读 Fair、EDF/CBS 及软件队列的计时字段 | 同轮比较，列出样本数、超期与低关键任务代价 |
| 系统归属 | 平台移植与验收 | 梳理 Studio、Pilot、Ability 与 MuJoCo 的位置 | 核实实际能力端点，分别记录混合与原生配置 |
| 参赛材料 | 文档整理 | 关联任务 ID、场景代次和测量表 | 只有能追至 hmb 或 main 记录的数值才入表 |

## 二、贯穿始终的协作方式

**先核验接口。** 以计划释放、线程开始及计算完成的源码定义解释响应与抖动，以 Robot Command 和技能调用的实际路径确定平台计时口径。

**再核验物理结果。** 程序返回完成后查询箱体中心、夹具接触和托盘承载。发生断线时按同一调用 ID 查询执行记录；重新生成的任务不能替代原任务的终态。

**保留能推翻判断的记录。** 曾把平台接受请求的速度当作动作响应。对照接口后发现，接收命令、建立任务和物理到位处于不同阶段，因此改以位姿稳定作终点。另一处是内核实验：尾延迟下降而超期次数未减少，两项必须同时列出。前者修正计时边界，后者限制可以宣称的收益。[原协作摘要](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/AI交互记录摘要.md) · [三组用例结果](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/docs/runtime-baseline.md)

## 三、脱敏与记录留存

会话摘要保留提交、问题与判据。认证凭据和模型密钥留在实际部署环境。[分支协作记录](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/AI交互记录摘要.md) · [验收摘要](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/evidence/module-acceptance-20261205.json)
