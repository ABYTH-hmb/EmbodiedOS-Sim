# tools/embodied — host 侧工具（全部 [N]，方案 §9.3/§11.2）

本目录是 **host Linux 侧**的配套组件，与 guest 内核增量解耦；内核贡献不依赖它们运行，联调阶段（W13 起）才需要。

| 子目录 | 组件 | 职责 | 联调步骤 |
|---|---|---|---|
| `bridge/` | embodied-bridge | 对接现有 Pilot/Skill，动作白名单校验、限流去重、协议转换（长度前缀 + 有限 JSON）、trace 记录与回放。**只校验转发，不运行第二套控制算法** | 步骤 B（应完成） |
| `replay/` | replay | 离线任务 trace 固化与回放：相同 trace + 随机种子喂给 A/B/C 对照，隔离 LLM 输出波动 | 步骤 A（必做，W2 前就要能跑） |
| `analyze/` | analyze | 原始 CSV/JSONL → 统计与图表（响应分布、AoI、队列/内存占用） | 实验出数后 |

## 协议与时钟纪律（实现时必须遵守）

- host 与 guest monotonic 时钟不是同一时钟域：跨边界只发 TTL/相对期限，guest 接收时转换为本地 deadline；禁止两边裸时间戳直接相减。
- `profile_hint` 只是提示，**不能直接赋予 HC**；实际类别来自 guest 本地授权映射。
- guest 主动连接 host 的 TCP listener（减少入站端口配置）；地址配置化（如 QEMU user net 的 `10.0.2.2`），先连通性探测，不写死。
- 数据帧批量传输限流，不得挤占控制消息。
