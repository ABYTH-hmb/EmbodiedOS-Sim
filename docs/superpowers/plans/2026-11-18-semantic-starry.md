# Semantic 与 StarryOS 联调验证

- 用独立 QEMU 用例安装 C11 Edge Agent。实现有界 TCP 帧、受限动作、重复和乱序处理、重新连接、保持与真实内核 ABI 探测。
- Linux 端先用确定性输入验证控制决策与异常传播，再通过本地 Semantic 模拟场景接口验证实际底盘位移闭环。每段控制目标由 guest 计算。
- 保持既有 C11 基线和内核不变。记录 Studio/Pilot/Skill 正式入口与各类执行功能的验收状态。仿真验证仅在本机现有 R1 Pro 模拟场景运行。
