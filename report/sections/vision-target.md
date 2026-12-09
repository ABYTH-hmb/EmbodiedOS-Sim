### 4.3 颜色匹配与方向计算

Guest 顺序读取采样面中的红、绿、蓝三个通道。一个像素只有同时满足 G ≥ 65、G − R ≥ 35 和 G − B ≥ 15 才计入候选。程序边扫描边累计匹配点数及横纵坐标和，所以走到末尾就能求质心，不用保存一份新的目标掩码。

**从像素偏差到动作。** 匹配点少于 25 个时，结果保留无有效中心的状态。找到目标后，水平误差取“画面中心减去质心横坐标”。误差在 ±8 个采样像素内时不再校正；超出容差时每像素折算 8 毫弧度，单次转角限制为 ±240 毫弧度。下一帧重新决定是否转动，不能把一次质心测量当作最终航向。

这个检测器用于绿色目标对准。蓝箱的抓取验证查看原版 Skill 的任务和物理接触，把两项测试分开才能辨明哪个结果来自视觉算法。[颜色阈值与转向计算](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/source/tgoskits/apps/starry/embodied-runtime/edge-agent/vision.c) · [转角上限](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/ed8853712e82f20728d8b390ba96c349f761ae75/source/tgoskits/apps/starry/embodied-runtime/edge-agent/vision.h)
