### 4.2 采样与传输

Host 不必将全部相机像素送进 Guest 才能判断一个绿色标记位于画面哪边。对输出像素 (x, y)，实现读取原图 (4x + 2, 4y + 2) 处的三个通道。输出于是仍能直接按行扫描，无需在 Guest 中还原原始图像。

| 数据所处位置 | 形状 | 有效像素字节 |
|---|---|---:|
| MuJoCo 相机输出 | 640 × 480 × 3 | 921,600 |
| Host 发送的采样面 | 160 × 120 × 3 | 57,600 |

表中的十六倍差值是按格式算出的数据量。相机等待、复制、校验和 Host/Guest 往返均未计时，因此这里不报“速度提高十六倍”。图中同时标出采样和识别所在侧，便于定位延迟发生在读取相机之前，还是发生在送帧以后。

![桥接视觉采样、识别与转向路径](../../docs/figures/bridge-vision-pipeline.png)

*图 4　RISC-V 桥接版的数据路径。尺寸和阈值来自[Host 采样实现](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/tools/bridge/vision.py)与[Guest 识别实现](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/source/tgoskits/apps/starry/embodied-runtime/edge-agent/vision.c)。*
