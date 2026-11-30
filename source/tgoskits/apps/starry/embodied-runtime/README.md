# Embodied Runtime

运行在StarryOS Guest中的具身任务程序。这里不实现Semantic网页、LLM或MuJoCo物理仿真；它负责Guest侧协议、控制决策和可复现负载。

## 目录

```text
embodied-runtime/
├── edge-agent/   # Bridge协议、Mission、视觉和动作决策
├── workloads/    # Sensor、Perception、Controller、Background及传输
├── telemetry/    # CSV、CPU校准和A/B结果检查
└── tests/        # Host合同测试和Guest源码指纹入口
```

## 构建Host测试

```bash
cmake -S source/tgoskits/apps/starry/embodied-runtime \
      -B build/controller-host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/controller-host --target all

python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_controller.py \
  --binary build/controller-host/wl-controller -v
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_runner.py \
  --build build/controller-host -v
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_spsc.py \
  --build build/controller-host -v
python3 source/tgoskits/apps/starry/embodied-runtime/tests/test_loads.py \
  --build build/controller-host -v
```

## 运行Guest测试

```bash
cd source/tgoskits
FEATURES="starry-kernel/embodied" \
  python3 apps/starry/embodied-runtime/tests/run_guest.py \
  --log ../../build/logs/embodied-runtime.log
```

`run_guest.py`会写入当前源码指纹、调用`qemu/system/embodied-runtime`，并检查Guest输出的源码身份，防止把旧镜像当成新结果。

## 负载

- `wl-sensor`：周期产生固定格式传感器帧。
- `wl-perception`：校验并消费帧，模拟感知处理。
- `wl-controller`：绝对周期控制任务，记录响应和CPU时间。
- `wl-background`：产生有界CPU与内存压力。
- `wl-runner`：统一启动、同步、停止和回收上述进程。

SPSC满时丢弃新帧，不覆盖正在读取的数据。pipe组用于复制开销对照，不宣称DMA或零拷贝。CPU工作量使用线程CPU时间校准，但QEMU结果只用于相对比较。

## 与内核创新的关系

Runtime产生真实的HC/SC/AI/BE风格负载；内核画像、准入、模式切换、buffer和accel实现位于`os/StarryOS/kernel/src/embodied/`。专用验证位于`test-suit/starryos/qemu/system/embodied-*`。
