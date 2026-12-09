### 5.2 双臂抓取与举升

夹爪闭合只说明执行器到达了某种状态，箱体可能仍由原托盘承重。一次隔离抓取中，接近轨迹、预抓取校验和闭爪均已完成；左钩仍缺少接触与受力，举升调用返回 `LOAD_NOT_STABLE`。重新验证后，允许的后续操作只剩中止，该轮没有进入运输。

![原生抓取失败分支与通过分支](../../docs/figures/grasp-state-branches.png)

*图 6　两次原生运行的承载校验。上、下两路分别是失败与通过记录，不是一次动作的前后两段。[逐项回执](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md)*

**通过样本用了哪条路径。** 原版 Skill 先尝试 `left_extract_first`，左侧先接触后重算为 `direct_bilateral-1`，建立双侧承载后，两段举升均成功。对同一箱体读取举升前、后的中心高度，差为 0.3093 米，超过 0.08 米门槛。下图的虚线是初始高度加门槛；两根柱子是实际物体高度。

![举升前后箱体中心高度及门槛](../../docs/figures/native-lift-height.png)

*图 7　12 月 6 日固定输入原生样本。柱高使用场景坐标，验收使用两次高度之差。[抓取执行记录](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/模块接入与验收.md#native-transport-acceptance-20261206)*
