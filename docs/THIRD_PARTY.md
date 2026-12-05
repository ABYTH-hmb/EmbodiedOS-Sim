# 第三方组件与归属

## 一、基础项目

| 项目 | 来源 | 使用范围 |
| --- | --- | --- |
| TGOSKits 与 StarryOS | [TGOSKits 冻结版本](https://github.com/rcore-os/tgoskits/tree/3686ff71f00072fdf13edc3785c06a790899d47b) | 在 `source/tgoskits` 纳入上游源码，保留上游版权和许可文件 |
| Semantic Framework | [上游源码](https://github.com/insightos-community/Semantic-Framework) | 使用平台、Robot Agent、Pilot 和动作接口，项目仓库维护接入补丁 |
| AbilityFramework 和 R1 Pro Ability | [固定框架源码](https://github.com/insightos-community/AbilityFramework/tree/d2dfd22410437f7fdbf72f247847e8fcab420ed9) · [语义平台发布包](https://github.com/insightos-community/quick-start/releases/tag/v0.1.4) | 镜像准备时调整官方 R1 Pro worker 的模块加载顺序。软件仿真可配入带启动等待补丁的静态 AbilityFramework。 |
| MuJoCo | [官方仓库](https://github.com/google-deepmind/mujoco) | 仿真物理与反馈，经 Semantic 的运行时接入 |
| QEMU | [QEMU](https://www.qemu.org/) | 在 Ubuntu 上启动 RISC-V StarryOS 客户机 |

## 二、运行环境与工具

使用 Rust、C 交叉工具链、BusyBox 根文件系统以及 Python 桥接程序。复现时应登记实际环境和工具版本。发行组合包时以实际包含的文件、对应版本的上游许可和归属声明为准。

## 三、模型与数据

演示使用随平台配置的 R1 Pro 仿真模型和场景。自然语言模型由 Semantic 的部署配置提供。Edge Agent 的绿色目标对准使用颜色阈值和像素质心，实验负载也由仓库内代码生成。第三方场景资源与模型须按实际分发来源登记。

参考仓库仅用于核对文档结构和技术对照。 [参考仓库](https://github.com/rcore-os/tgoskits-aios-CSCC2026)
