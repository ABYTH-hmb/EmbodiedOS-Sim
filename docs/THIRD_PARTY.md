# 第三方组件与归属

## 一、基础项目

| 组件 | 来源与版本 | 使用方式 |
| --- | --- | --- |
| TGOSKits / StarryOS | [上游 `dev@3686ff71`](https://github.com/rcore-os/tgoskits/commit/3686ff71f00072fdf13edc3785c06a790899d47b) | 源码快照入库，随附 Apache-2.0 许可。 |
| Semantic Framework | [上游 `6ade97fb`](https://github.com/insightos-community/Semantic-Framework/commit/6ade97fbde4bc6f4e76b3af0d490ffb6653a91b7) | `lcr` 的 `platform/semantic` 保存快照。快照随附 Apache-2.0 许可与 NOTICE，项目补丁维护于 Host Bridge 目录。 |
| mujoco-asset | [`9dab3726`](https://github.com/insightos-community/mujoco-asset/commit/9dab3726d7a44b72c68f15e4097331c871e3d8ae) | 仓库外拉取仿真场景、机器人模型与网格。 |
| MuJoCo Runtime 与引擎 | [mujoco-runtime](https://github.com/insightos-community/mujoco-runtime) · [MuJoCo](https://github.com/google-deepmind/mujoco) | 提供仿真执行和相机，runtime 精确版本待在平台清单中登记。 |
| QEMU | [QEMU](https://www.qemu.org/) | 运行 RISC-V StarryOS Guest 并驱动内核测试。 |

## 二、随应用构建或部署的运行组件

| 组件 | 部署位置 | 清单或许可来源 |
| --- | --- | --- |
| RISC-V C 用户程序与运行库 | 交叉编译时静态链接，Edge Agent 安装到 Guest 的 `/usr/bin` | CMake 保存链接方式，构建机登记实际工具链及其附带的运行库清单。 [CMake 配置](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/f88fe2c4540ed1b6b9a3f736eaa03c900d51668c/source/tgoskits/test-suit/starryos/embodied-bridge/c/CMakeLists.txt) |
| QEMU 测试根文件系统 | 由测试配置准备，`prepare` 登记已验证的镜像及内核 | 镜像使用的发行物及许可跟随实际镜像来源。 [镜像清单生成](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/f88fe2c4540ed1b6b9a3f736eaa03c900d51668c/tools/bridge/prepared_guest.py) |
| MuJoCo Runtime / robot bundle | Ubuntu 上的 Semantic 安装环境 | 以部署包所附许可为准，runtime 提交待在项目清单中固定。 [平台版本清单](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/f88fe2c4540ed1b6b9a3f736eaa03c900d51668c/platform/VERSIONS.md) |

## 三、模型与数据集

| 组件 | 用途与归属 |
| --- | --- |
| R1 Pro 与仿真物体资产 | 场景、网格和模型来自仓库外的 `mujoco-asset` 固定版本。使用范围参照该仓库的 `LICENSE`、`LICENSE_SCOPE.md` 与 `ASSET_PROVENANCE.md`。 |
| 自然语言模型 | 由 Semantic 所配置的外部服务将指令转成结构化技能参数。历史部署报告记录了 DeepSeek 接入。 [部署记录](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/f88fe2c4540ed1b6b9a3f736eaa03c900d51668c/docs/semantic-integration.md) |
| 绿色目标对准与性能数据 | 视觉判断使用项目编写的颜色阈值与质心计算。调度实验使用生成的控制、传感、感知及背景负载。 |
