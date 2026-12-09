### 4.3 颜色匹配与方向计算

Guest 扫描每个像素，要求 G ≥ 65、G − R ≥ 35、G − B ≥ 15。匹配点少于 25 个时没有有效中心；否则按坐标均值求质心。水平偏差在中心左右 8 个采样像素以内即可停止对准，较大偏差产生有上限的单步转角。该闭环对准绿色目标，蓝箱抓放另由原版技能完成。[Guest 识别实现](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/source/tgoskits/apps/starry/embodied-runtime/edge-agent/vision.c)
