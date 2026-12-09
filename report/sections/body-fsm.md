### 5.3 搬运状态与终态

| 状态 | 12 月 6 日原生执行号前缀 | 物理结果 |
|---|---|---|
| 接近 | `rex-8c00df46` | 到达抓取工位 |
| 建立承载 | `rex-b1ce0d8c` | 双侧接触，抬升 0.3093 米 |
| 携物导航 | `rex-c6b5d0bf` | 移动约 1.19 米，106 个途中采样均保持双侧钩和夹爪接触 |
| 放置与复位 | `rex-1d325b4a` | B 托盘第一行第一列，平面误差约 1.5 毫米，托盘承载稳定 1,000 毫秒后确认恢复行走姿态 |

四次调用使用同一第 2 代场景、种子 7、单核 WHPX、1.5 GiB Guest，均达到 `completed`。12 月 5 日使用 Linux 能力后端的固定输入样本另有 283 个持物采样，落点误差 3.48 毫米。两个样本的轨迹不同，不能用误差比值估计迁移收益。[四步回执](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md#native-transport-acceptance-20261206) · [前一日独立样本](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/evidence/module-acceptance-20261205.json)
