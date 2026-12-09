### 4.4 帧龄与内核许可

双核桥接用例让 CPU 0 服务控制、CPU 1 处理视觉。测试按 100 毫秒周期请求控制，向图像传输注入 2.2 秒停顿。普通绑核仍可能使用停顿前的最后一帧；开启门控后，零时间、未来时间或帧龄超过 1,500 毫秒会触发拒绝。原生版本可用 `--vision-gate` 将末端、姿态和夹爪等动作接入时间检查。周期、停顿和阈值是配置量；该合并没有公布原生搬运整轮拦截率。[桥接故障用例](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/tools/bridge/README.md) · [原生检查](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/platform/guest/vision_gate.py)
