# 第三方组件与归属

## 一、基础项目

| 组件 | 来源与版本 | 使用方式 |
| --- | --- | --- |
| TGOSKits / StarryOS | [上游 `dev@3686ff71`](https://github.com/rcore-os/tgoskits/commit/3686ff71f00072fdf13edc3785c06a790899d47b) | 源码快照入库，保留上游许可和版权文件。 |
| Semantic Framework | [上游 `6ade97fb`](https://github.com/insightos-community/Semantic-Framework/commit/6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7) | `lcr` 的 `platform/semantic` 保存快照。项目补丁维护于 Host Bridge 目录。 |
| mujoco-asset | [`9dab3726`](https://github.com/insightos-community/mujoco-asset/commit/9dab3726d7a44b72c68f15e4097331c871e3d8ae) | 仓库外拉取仿真场景、机器人模型与网格。 |
| MuJoCo Runtime 与引擎 | [mujoco-runtime](https://github.com/insightos-community/mujoco-runtime) · [MuJoCo](https://github.com/google-deepmind/mujoco) | 提供仿真执行和相机，runtime 精确版本待在平台清单中登记。 |
| QEMU | [QEMU](https://www.qemu.org/) | 运行 RISC-V StarryOS Guest 并驱动内核测试。 |

## 二、运行环境与工具

测试环境使用 Rust、Clang/C 交叉工具链、Python、QEMU 与根文件系统中的工具。适配和发布时按实际源码、资产与二进制清单核对许可证、版权与分发条件。 [分支依赖清单](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/f88fe2c4540ed1b6b9a3f736eaa03c900d51668c/platform/VERSIONS.md)

## 三、模型与数据

R1 Pro 模型及场景来自外部仿真资产。自然语言模型由 Semantic 的部署配置提供。Guest 的绿色目标对准使用颜色阈值和质心计算。QEMU 对照使用项目生成的控制、感知、传感和背景负载。
