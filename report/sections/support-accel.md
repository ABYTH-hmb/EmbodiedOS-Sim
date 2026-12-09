### 6.4 软件执行槽与线程诊断

软件后端一次只能执行一个作业。测试让 500 毫秒的 BE 先占槽，再先后排入 250 毫秒的 SC 和 20 毫秒的 HC。三个数字是工作负载设置。已经运行的 BE 会执行完，两种策略的分歧只在执行槽空出来以后出现。

| 选取规则 | 实际完成顺序 | 改变了什么 |
|---|---|---|
| FIFO | BE → SC → HC | HC 还需等待先到的 SC |
| 关键性、相对期限、提交序号 | BE → HC → SC | HC 提前占用下一槽，SC 后移 |

11 月 25 日的 HC 响应从 779.56 降至 526.37 毫秒，由错过 700 毫秒期限变为按期，SC 响应增加约 3.64%。这是等待顺序带来的取舍；软件槽不执行硬件 NPU 推理。[单槽用例](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/docs/runtime-baseline.md)

顺序组在同一 StarryOS 用例的用户态依次执行三段等待，按共同起点计响应；受管组按各作业的提交至完成计响应。两组均执行 BE、SC、HC 三项软件负载。[单槽对照源码](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/source/tgoskits/test-suit/starryos/qemu/system/embodied-accel/src/main.c)

**任务等待在哪里。** 12 月 7 日主线又提供线程系统调用和等待位置诊断。它补充了现场可见性，可将卡住的 worker 对应到技能记录；这次改动本身没有提供开关前后的延迟对照。[Guest 诊断提交](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/100c5c235)
