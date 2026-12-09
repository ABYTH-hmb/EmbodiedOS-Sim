# 第三方组件与归属

| 组件 | 本项目使用范围 | 来源 |
| --- | --- | --- |
| TGOSKits、StarryOS、ArceOS 组件 | 内核、系统调用、调度与 QEMU 构建环境 | [冻结源码](https://github.com/rcore-os/tgoskits/tree/3686ff71f00072fdf13edc3785c06a790899d47b) |
| Semantic Framework、Pilot、Robot Bundle | 原版平台、设备管理、机器人技能和 SDK | [组件版本清单](https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json) |
| AbilityFramework | 加载能力实例、提供任务与心跳接口 | [固定源码](https://github.com/insightos-community/AbilityFramework/tree/d2dfd22410437f7fdbf72f247847e8fcab420ed9) |
| MuJoCo 与配套场景 | 动力学、接触、传感器和物体状态；R1 Pro 资产来自对应发行配置 | [MuJoCo](https://github.com/google-deepmind/mujoco) · [项目归属清单](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/docs/THIRD_PARTY.md) |
| QEMU | 运行 RISC-V 桥接 Guest 与 x86_64 平台 Guest | [QEMU](https://www.qemu.org/) |

本文档的首页栏目、专题文件组织参考 Posad 的 Markdown 仓库。系统图、任务说明与实验结论按 EmbodiedOS-Sim 的实现和回执编写。组件许可与第三方资产归属以各固定版本随附的声明为准。[Posad 仓库](https://github.com/rcore-os/tgoskits-aios-CSCC2026/tree/e86f75548e7e1fee03be3b0bfd9af4c2bb9f035d) · [项目增量](基础版本与增量贡献.md)
