### 6.4 软件执行槽与线程诊断

一个长任务已经占槽时，仲裁只改变等待者的次序。按关键性、相对截止期和提交序号选取下一个任务，可以降低后来到达的高关键任务等待时间。这项实验使用单槽软件后端。12 月 7 日合并的 procfs 诊断另暴露系统调用与等待位置，以便把线程阻塞与 Pilot 任务、物理仿真进度对应。[内核测试基线](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/100c5c2352095306ad3b47d76a5b23d3bc22274b/docs/runtime-baseline.md) · [诊断提交](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/commit/100c5c235)
