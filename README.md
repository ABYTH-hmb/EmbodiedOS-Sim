# EmbodiedOS-Sim

具身智能仿真平台在 StarryOS 内运行。Linux 宿主承载 QEMU，并由原版 MuJoCo Runtime 提供场景、传感器、轨迹执行与反馈。浏览器打开 Guest 内的 Studio，Guest 内的 Semantic Server 可调用外部 DeepSeek。

~~~text
浏览器 → StarryOS Studio / Semantic Server → Pilot → Skill → Ability → Robot SDK
                                                                         ↕
                                                                       MuJoCo
~~~

## 代码位置

| 位置 | 职责 |
| --- | --- |
| platform/semantic/ | 与官方 0.1.4 发布配套的 Semantic Framework 源码快照 |
| platform/guest/ | 官方发布包的离线装配、Guest 启动与远程 Runtime 配置 |
| source/tgoskits/ | StarryOS 内核、libembodied 和独立内核实验 |
| scripts/democtl.sh | x86_64 Guest 准备、运行、检查和停止 |

部署沿用原版 Pilot、Robot Bundle 和 SDK。原版 Server 直接访问 MuJoCo 的场景及图像接口，Guest 中的 SDK 直接提交机器人命令并轮询反馈。旧桥接版本可从 hmb 的历史提交 50bd159 对照复现。

安装见 [GUIDE.md](GUIDE.md)，实施节奏见 [PLAN.md](PLAN.md)。按 [模块接入与验收](docs/模块接入与验收.md) 逐层验证，最终以 StarryOS 中的真实技能执行和 MuJoCo 的物理反馈验收。

[Semantic Framework 固定版本](https://github.com/insightos-community/Semantic-Framework/tree/7e484225d37ca33651cb48f9789e81b13d32c1f4) · [官方组件版本清单](https://github.com/insightos-community/quick-start/blob/v0.1.4/repo-versions.json)
