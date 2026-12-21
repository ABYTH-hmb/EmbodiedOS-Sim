# StarryOS 独立 Opt2 与联合优化实验记录

## 最近一次核对

**12 月 14 日进度**　按[同轮次清单](D2_同轮次执行清单_20261213.md)核对，Opt2 测满 11 项、部分完成 0 项、未测 14 项，Opt1+Opt2 测满 11 项、部分完成 0 项、未测 14 项。单段导航与运动控制共登记 80 次，已归档 80 次。两组均已用满 45 个计划箱位，实际各发起 43 箱。两组固定四步均为 16/20，满载原句双箱通过 4/5、2/5 对。保留失败和分版本统计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/status-after-10.json -->。

### 单段导航与运动控制正式记录

复算清单（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/review-status-80.json -->按顺序核实原始动作和轨迹，空闲与四路满载分开。表中动作秒数为原程序的计时区间，总秒数还包括客机准备和回收。底盘误差是终点与导航目标间的平面距离，不代表箱子落点。反馈超时指从计划唤醒到反馈结束超过 20 毫秒。内核周期列为可匹配的调度作业数，独立组未开启这项调度。点击顺序号可核对完整执行编号、动作回执摘要和原始数据位置。

| 顺序 | 组别 | 负载 | 项目与轮次 | 动作秒数 | 首动秒数 | 总秒数 | 底盘误差（毫米） | 轨迹点 | 超时/反馈 | 内核周期 | 加速授权/完成 | 四路重叠秒数 |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [1](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt2-feedback-r1-reviewed.json) | Opt2 | 空闲 | 导航 第 1 次 | 9.76 | 3.06 | 86.75 | 0.0033 | 244 | 79/80 | 0 | 1/1 | — |
| [2](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt12-cycles-r1-reviewed.json) | Opt1+Opt2 | 空闲 | 导航 第 1 次 | 9.82 | 3.82 | 86.29 | 0.0040 | 246 | 84/84 | 84 | 1/1 | — |
| [3](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt12-cycles-r2-reviewed.json) | Opt1+Opt2 | 空闲 | 导航 第 2 次 | 9.78 | 3.50 | 87.92 | 0.0027 | 245 | 93/93 | 93 | 1/1 | — |
| [4](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt2-feedback-r2-reviewed.json) | Opt2 | 空闲 | 导航 第 2 次 | 9.76 | 3.06 | 86.34 | 0.0021 | 244 | 88/91 | 0 | 1/1 | — |
| [5](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt2-feedback-r3-reviewed.json) | Opt2 | 空闲 | 导航 第 3 次 | 9.76 | 3.10 | 86.13 | 0.0025 | 244 | 93/94 | 0 | 1/1 | — |
| [6](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt12-cycles-r3-reviewed.json) | Opt1+Opt2 | 空闲 | 导航 第 3 次 | 9.94 | 4.07 | 87.34 | 0.0033 | 249 | 83/83 | 83 | 1/1 | — |
| [7](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt12-cycles-r4-reviewed.json) | Opt1+Opt2 | 空闲 | 导航 第 4 次 | 9.91 | 3.62 | 86.90 | 0.0035 | 248 | 86/87 | 87 | 1/1 | — |
| [8](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt2-feedback-r4-reviewed.json) | Opt2 | 空闲 | 导航 第 4 次 | 9.84 | 3.27 | 102.81 | 0.0029 | 246 | 79/79 | 0 | 1/1 | — |
| [9](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt2-feedback-r5-reviewed.json) | Opt2 | 空闲 | 导航 第 5 次 | 9.69 | 3.07 | 87.17 | 0.0026 | 242 | 91/97 | 0 | 1/1 | — |
| [10](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt12-cycles-r5-reviewed.json) | Opt1+Opt2 | 空闲 | 导航 第 5 次 | 9.73 | 3.22 | 86.35 | 0.0042 | 243 | 92/105 | 105 | 1/1 | — |
| [11](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt12-cycles-r6-reviewed.json) | Opt1+Opt2 | 空闲 | 导航 第 6 次 | 9.67 | 3.18 | 136.02 | 0.0026 | 242 | 91/105 | 105 | 1/1 | — |
| [12](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt2-feedback-r6-reviewed.json) | Opt2 | 空闲 | 导航 第 6 次 | 9.71 | 3.26 | 85.70 | 0.0035 | 243 | 88/104 | 0 | 1/1 | — |
| [13](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt2-feedback-r7-reviewed.json) | Opt2 | 空闲 | 导航 第 7 次 | 9.67 | 2.90 | 85.57 | 0.0053 | 242 | 92/103 | 0 | 1/1 | — |
| [14](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt12-cycles-r7-reviewed.json) | Opt1+Opt2 | 空闲 | 导航 第 7 次 | 9.76 | 3.26 | 85.49 | 0.0024 | 244 | 91/101 | 101 | 1/1 | — |
| [15](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt12-cycles-r8-reviewed.json) | Opt1+Opt2 | 空闲 | 导航 第 8 次 | 9.71 | 3.24 | 100.93 | 0.0042 | 242 | 94/101 | 101 | 1/1 | — |
| [16](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt2-feedback-r8-reviewed.json) | Opt2 | 空闲 | 导航 第 8 次 | 9.72 | 3.02 | 86.87 | 0.0028 | 243 | 88/100 | 0 | 1/1 | — |
| [17](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt2-feedback-r9-reviewed.json) | Opt2 | 空闲 | 导航 第 9 次 | 9.74 | 3.26 | 88.37 | 0.0047 | 243 | 91/105 | 0 | 1/1 | — |
| [18](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt12-cycles-r9-reviewed.json) | Opt1+Opt2 | 空闲 | 导航 第 9 次 | 9.73 | 3.24 | 88.73 | 0.0036 | 243 | 93/100 | 100 | 1/1 | — |
| [19](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt12-cycles-r10-reviewed.json) | Opt1+Opt2 | 空闲 | 导航 第 10 次 | 9.74 | 3.26 | 86.14 | 0.0024 | 244 | 91/103 | 103 | 1/1 | — |
| [20](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-A-opt2-feedback-r10-reviewed.json) | Opt2 | 空闲 | 导航 第 10 次 | 11.65 | 4.91 | 104.22 | 0.0033 | 291 | 86/94 | 0 | 1/1 | — |
| [21](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt12-cycles-r1-reviewed.json) | Opt1+Opt2 | S4 | 导航 第 1 次 | 31.09 | 20.20 | 122.98 | 0.0027 | 774 | 7/7 | 7 | 999/999 | 29.42 |
| [22](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt2-feedback-r1-reviewed.json) | Opt2 | S4 | 导航 第 1 次 | 28.01 | 17.93 | 132.05 | 0.0026 | 698 | 8/8 | 0 | 937/937 | 27.30 |
| [23](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt2-feedback-r2-reviewed.json) | Opt2 | S4 | 导航 第 2 次 | 31.18 | 19.25 | 123.11 | 0.0022 | 777 | 8/8 | 0 | 1036/1036 | 29.61 |
| [24](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt12-cycles-r2-reviewed.json) | Opt1+Opt2 | S4 | 导航 第 2 次 | 32.37 | 20.10 | 127.58 | 0.0038 | 806 | 8/8 | 8 | 1012/1012 | 30.79 |
| [25](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt12-cycles-r3-reviewed.json) | Opt1+Opt2 | S4 | 导航 第 3 次 | 30.42 | 18.70 | 121.77 | 0.0026 | 758 | 8/8 | 8 | 1132/1132 | 28.62 |
| [26](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt2-feedback-r3-reviewed.json) | Opt2 | S4 | 导航 第 3 次 | 31.92 | 18.49 | 124.05 | 0.0026 | 795 | 8/8 | 0 | 1045/1045 | 30.46 |
| [27](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt2-feedback-r4-reviewed.json) | Opt2 | S4 | 导航 第 4 次 | 32.02 | 21.50 | 127.32 | 0.0045 | 798 | 5/5 | 0 | 1075/1075 | 30.90 |
| [28](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt12-cycles-r4-reviewed.json) | Opt1+Opt2 | S4 | 导航 第 4 次 | 35.73 | 22.11 | 126.96 | 0.0030 | 890 | 8/8 | 8 | 1115/1115 | 34.73 |
| [29](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt12-cycles-r5-reviewed.json) | Opt1+Opt2 | S4 | 导航 第 5 次 | 35.01 | 20.69 | 128.59 | 0.0029 | 872 | 8/8 | 8 | 1117/1117 | 33.48 |
| [30](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt2-feedback-r5-reviewed.json) | Opt2 | S4 | 导航 第 5 次 | 31.25 | 19.54 | 122.96 | 0.0027 | 779 | 4/4 | 0 | 970/970 | 30.09 |
| [31](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt2-feedback-r6-reviewed.json) | Opt2 | S4 | 导航 第 6 次 | 32.07 | 19.86 | 122.65 | 0.0041 | 799 | 8/8 | 0 | 991/991 | 30.56 |
| [32](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt12-cycles-r6-reviewed.json) | Opt1+Opt2 | S4 | 导航 第 6 次 | 40.90 | 27.05 | 133.41 | 0.0045 | 1019 | 5/5 | 5 | 1050/1050 | 38.96 |
| [33](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt12-cycles-r7-reviewed.json) | Opt1+Opt2 | S4 | 导航 第 7 次 | 30.36 | 18.65 | 121.54 | 0.0026 | 757 | 8/8 | 8 | 1039/1039 | 28.39 |
| [34](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt2-feedback-r7-reviewed.json) | Opt2 | S4 | 导航 第 7 次 | 31.96 | 19.15 | 122.34 | 0.0025 | 796 | 8/8 | 0 | 1027/1027 | 30.09 |
| [35](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt2-feedback-r8-reviewed.json) | Opt2 | S4 | 导航 第 8 次 | 32.87 | 19.70 | 126.62 | 0.0022 | 819 | 8/8 | 0 | 1190/1190 | 31.48 |
| [36](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt12-cycles-r8-reviewed.json) | Opt1+Opt2 | S4 | 导航 第 8 次 | 31.33 | 19.38 | 124.24 | 0.0036 | 781 | 10/10 | 10 | 1103/1103 | 29.72 |
| [37](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt12-cycles-r9-reviewed.json) | Opt1+Opt2 | S4 | 导航 第 9 次 | 31.16 | 19.31 | 125.73 | 0.0041 | 776 | 9/9 | 9 | 1023/1023 | 30.00 |
| [38](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt2-feedback-r9-reviewed.json) | Opt2 | S4 | 导航 第 9 次 | 34.65 | 20.74 | 125.85 | 0.0038 | 863 | 5/5 | 0 | 1029/1029 | 32.64 |
| [39](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt2-feedback-r10-reviewed.json) | Opt2 | S4 | 导航 第 10 次 | 31.21 | 19.05 | 121.97 | 0.0026 | 778 | 8/8 | 0 | 1183/1183 | 30.20 |
| [40](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-A-opt12-cycles-r10-reviewed.json) | Opt1+Opt2 | S4 | 导航 第 10 次 | 34.45 | 19.06 | 126.22 | 0.0036 | 858 | 7/7 | 7 | 1135/1135 | 33.13 |
| [41](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt12-cycles-r1-reviewed.json) | Opt1+Opt2 | 空闲 | 运动控制 第 1 次 | 12.18 | 3.26 | 90.45 | 0.0035 | 304 | 93/97 | 97 | 2/2 | — |
| [42](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt2-feedback-r1-reviewed.json) | Opt2 | 空闲 | 运动控制 第 1 次 | 11.94 | 2.90 | 88.52 | 0.0053 | 299 | 91/98 | 0 | 2/2 | — |
| [43](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt2-feedback-r2-reviewed.json) | Opt2 | 空闲 | 运动控制 第 2 次 | 11.92 | 2.94 | 87.24 | 0.0017 | 298 | 93/97 | 0 | 2/2 | — |
| [44](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt12-cycles-r2-reviewed.json) | Opt1+Opt2 | 空闲 | 运动控制 第 2 次 | 12.01 | 3.26 | 88.72 | 0.0012 | 300 | 94/99 | 99 | 2/2 | — |
| [45](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt12-cycles-r3-reviewed.json) | Opt1+Opt2 | 空闲 | 运动控制 第 3 次 | 11.72 | 3.22 | 87.92 | 0.0031 | 293 | 91/98 | 98 | 2/2 | — |
| [46](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt2-feedback-r3-reviewed.json) | Opt2 | 空闲 | 运动控制 第 3 次 | 11.86 | 3.06 | 87.92 | 0.0004 | 296 | 91/97 | 0 | 2/2 | — |
| [47](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt2-feedback-r4-reviewed.json) | Opt2 | 空闲 | 运动控制 第 4 次 | 11.76 | 3.31 | 87.93 | 0.0032 | 294 | 91/98 | 0 | 2/2 | — |
| [48](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt12-cycles-r4-reviewed.json) | Opt1+Opt2 | 空闲 | 运动控制 第 4 次 | 11.72 | 3.18 | 88.58 | 0.0028 | 293 | 91/99 | 99 | 2/2 | — |
| [49](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt12-cycles-r5-reviewed.json) | Opt1+Opt2 | 空闲 | 运动控制 第 5 次 | 11.89 | 3.18 | 90.05 | 0.0025 | 297 | 84/108 | 108 | 2/2 | — |
| [50](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt2-feedback-r5-reviewed.json) | Opt2 | 空闲 | 运动控制 第 5 次 | 11.98 | 2.87 | 87.69 | 0.0009 | 299 | 90/105 | 0 | 2/2 | — |
| [51](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt2-feedback-r6-reviewed.json) | Opt2 | 空闲 | 运动控制 第 6 次 | 11.73 | 2.94 | 87.21 | 0.0025 | 293 | 93/104 | 0 | 2/2 | — |
| [52](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt12-cycles-r6-reviewed.json) | Opt1+Opt2 | 空闲 | 运动控制 第 6 次 | 11.96 | 3.47 | 87.15 | 0.0038 | 299 | 90/103 | 103 | 2/2 | — |
| [53](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt12-cycles-r7-reviewed.json) | Opt1+Opt2 | 空闲 | 运动控制 第 7 次 | 12.62 | 3.18 | 88.38 | 0.0022 | 315 | 89/100 | 100 | 2/2 | — |
| [54](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt2-feedback-r7-reviewed.json) | Opt2 | 空闲 | 运动控制 第 7 次 | 11.97 | 2.89 | 88.13 | 0.0043 | 299 | 88/102 | 0 | 2/2 | — |
| [55](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt2-feedback-r8-reviewed.json) | Opt2 | 空闲 | 运动控制 第 8 次 | 11.65 | 2.93 | 88.09 | 0.0035 | 291 | 89/106 | 0 | 2/2 | — |
| [56](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt12-cycles-r8-reviewed.json) | Opt1+Opt2 | 空闲 | 运动控制 第 8 次 | 11.97 | 3.22 | 89.78 | 0.0007 | 299 | 87/107 | 107 | 2/2 | — |
| [57](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt12-cycles-r9-reviewed.json) | Opt1+Opt2 | 空闲 | 运动控制 第 9 次 | 11.99 | 3.34 | 88.67 | 0.0060 | 300 | 90/99 | 99 | 2/2 | — |
| [58](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt2-feedback-r9-reviewed.json) | Opt2 | 空闲 | 运动控制 第 9 次 | 11.93 | 2.87 | 87.66 | 0.0009 | 298 | 89/107 | 0 | 2/2 | — |
| [59](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt2-feedback-r10-reviewed.json) | Opt2 | 空闲 | 运动控制 第 10 次 | 11.89 | 2.86 | 88.06 | 0.0018 | 297 | 83/109 | 0 | 2/2 | — |
| [60](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-idle-E-opt12-cycles-r10-reviewed.json) | Opt1+Opt2 | 空闲 | 运动控制 第 10 次 | 11.78 | 3.22 | 140.49 | 0.0025 | 295 | 85/102 | 102 | 2/2 | — |
| [61](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt2-feedback-r1-reviewed.json) | Opt2 | S4 | 运动控制 第 1 次 | 44.08 | 19.89 | 141.43 | 0.0053 | 1098 | 8/8 | 0 | 1364/1364 | 36.22 |
| [62](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt12-cycles-r1-reviewed.json) | Opt1+Opt2 | S4 | 运动控制 第 1 次 | 38.50 | 19.69 | 144.67 | 0.0059 | 959 | 8/8 | 8 | 1214/1214 | 30.64 |
| [63](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt12-cycles-r2-reviewed.json) | Opt1+Opt2 | S4 | 运动控制 第 2 次 | 40.02 | 19.73 | 143.25 | 0.0019 | 996 | 7/7 | 7 | 1180/1180 | 33.11 |
| [64](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt2-feedback-r2-reviewed.json) | Opt2 | S4 | 运动控制 第 2 次 | 40.07 | 24.18 | 134.23 | 0.0036 | 998 | 7/7 | 0 | 1196/1196 | 33.23 |
| [65](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt2-feedback-r3-reviewed.json) | Opt2 | S4 | 运动控制 第 3 次 | 45.44 | 20.38 | 140.92 | 0.0001 | 1132 | 5/5 | 0 | 1121/1121 | 39.34 |
| [66](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt12-cycles-r3-reviewed.json) | Opt1+Opt2 | S4 | 运动控制 第 3 次 | 39.00 | 20.61 | 130.07 | 0.0049 | 972 | 8/8 | 8 | 1186/1186 | 30.69 |
| [67](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt12-cycles-r4-reviewed.json) | Opt1+Opt2 | S4 | 运动控制 第 4 次 | 39.71 | 19.31 | 131.32 | 0.0020 | 989 | 9/9 | 9 | 1235/1235 | 31.73 |
| [68](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt2-feedback-r4-reviewed.json) | Opt2 | S4 | 运动控制 第 4 次 | 36.31 | 18.45 | 129.73 | 0.0021 | 903 | 8/8 | 0 | 1259/1259 | 30.22 |
| [69](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt2-feedback-r5-reviewed.json) | Opt2 | S4 | 运动控制 第 5 次 | 34.04 | 17.66 | 126.78 | 0.0031 | 848 | 8/8 | 0 | 1216/1216 | 27.72 |
| [70](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt12-cycles-r5-reviewed.json) | Opt1+Opt2 | S4 | 运动控制 第 5 次 | 37.25 | 19.02 | 134.69 | 0.0015 | 927 | 8/8 | 8 | 1239/1239 | 31.15 |
| [71](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt12-cycles-r6-reviewed.json) | Opt1+Opt2 | S4 | 运动控制 第 6 次 | 37.94 | 20.15 | 129.19 | 0.0047 | 945 | 7/7 | 7 | 1124/1124 | 30.83 |
| [72](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt2-feedback-r6-reviewed.json) | Opt2 | S4 | 运动控制 第 6 次 | 36.57 | 20.34 | 127.26 | 0.0062 | 911 | 11/11 | 0 | 1162/1162 | 30.09 |
| [73](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt2-feedback-r7-reviewed.json) | Opt2 | S4 | 运动控制 第 7 次 | 40.11 | 22.31 | 134.05 | 0.0041 | 999 | 7/7 | 0 | 1285/1285 | 33.40 |
| [74](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt12-cycles-r7-reviewed.json) | Opt1+Opt2 | S4 | 运动控制 第 7 次 | 34.22 | 17.40 | 127.81 | 0.0020 | 852 | 7/7 | 7 | 1168/1168 | 26.97 |
| [75](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt12-cycles-r8-reviewed.json) | Opt1+Opt2 | S4 | 运动控制 第 8 次 | 38.92 | 21.78 | 128.34 | 0.0017 | 968 | 13/13 | 13 | 1206/1206 | 32.08 |
| [76](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt2-feedback-r8-reviewed.json) | Opt2 | S4 | 运动控制 第 8 次 | 40.49 | 19.01 | 134.48 | 0.0015 | 1008 | 7/7 | 0 | 1167/1167 | 30.77 |
| [77](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt2-feedback-r9-reviewed.json) | Opt2 | S4 | 运动控制 第 9 次 | 42.49 | 23.00 | 136.19 | 0.0032 | 1058 | 4/4 | 0 | 1128/1128 | 33.36 |
| [78](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt12-cycles-r9-reviewed.json) | Opt1+Opt2 | S4 | 运动控制 第 9 次 | 40.55 | 22.74 | 131.08 | 0.0029 | 1011 | 4/4 | 4 | 638/638 | 33.39 |
| [79](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt12-cycles-r10-reviewed.json) | Opt1+Opt2 | S4 | 运动控制 第 10 次 | 43.13 | 21.06 | 135.12 | 0.0014 | 1074 | 6/6 | 6 | 1126/1126 | 33.32 |
| [80](../实验数据/d2-opt2-matched/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/D2-formal-motion-S4-E-opt2-feedback-r10-reviewed.json) | Opt2 | S4 | 运动控制 第 10 次 | 39.06 | 19.18 | 130.09 | 0.0024 | 972 | 7/7 | 0 | 1272/1272 | 31.73 |

当前表中已完成动作、轨迹与内核记录核验。反馈的 20 毫秒时限须单独评价。执行编号见每项记录的 `execution`，运动控制另有两条 `debug_ids`。原始时间在试次目录的 `motion-raw.json`，轨迹文件名见 `measurement.json` 的 `trace` 字段。

### 联合组满载抓取的逐次负载复核

**第九次首箱完成了物理搬运，但第一次起升前的连续稳定时间为 0 毫秒，不能按安全验收通过。** 归档的逐次测量（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r9/box-01/feedback-window.json -->来自 StarryOS 客机原有的传感读取。新增记录在控制周期结束后整理，未另发采样请求。与第八次（本机 `build/bench/D2-qual-carry-opt12-cycles-r8/measurement.json`）相比，内核、处理器数、内存、物理模型、求解预算、原句和四类干扰不变。第八次只保存了反馈时间和轨迹，无法复原当时每一侧的受力。以下受力仅属于第九次。

第一箱起升前检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r9-box-01-preflight.json -->对应抓取执行号 `rex-afa2b1aa-91cf-4b20-a5c9-abd135f35c07`。表内时刻从第一次采样开始计算。牛顿为力的单位。

| 采样起点，毫秒 | 读取耗时，毫秒 | 左钩，牛顿 | 右钩，牛顿 | 左侧夹紧，牛顿 | 右侧夹紧，牛顿 | 此次起升预检 |
|---:|---:|---:|---:|---:|---:|---|
| 0 | 563 | 17.41 | 25.91 | 18.41 | 15.44 | 合格，开始计时 |
| 589 | 379 | 38.41 | 0 | 18.46 | 16.08 | 右钩失去接触，重置计时 |
| 991 | 279 | 25.59 | 9.36 | 18.12 | 15.84 | 合格，重新开始计时 |
| 1291 | 406 | 0 | 10.47 | 19.36 | 16.24 | 左钩失去接触，读完已超时 |
| 1717 | 366 | 22.67 | 26.12 | 18.97 | 16.28 | 已超时，末帧合格但未形成连续窗口 |

[宿主采样器](../../../scripts/bench/common.py)将同侧钩接触或夹板接触任一成立记为有接触。因此双侧接触的轨迹可以与单侧钩力为零同时出现。控制线程五次读取各消耗约 1.15 至 1.64 毫秒的处理器时间，实际等待却达到 279 至 563 毫秒。两者之差可能来自等待调度、通信或服务端处理，现有证据无法进一步分摊。

**根因与修复。** `LiftHeldObject`（带载起升）原本只检查末次接触，忽略了等待函数返回的连续稳定时长。旧循环按读取前的时钟判断超时，因而在 1.5 秒上限之后又读了一次。[修复版构建脚本](../../../scripts/bench/stage_load_probe.py)检查起升前连续稳定至少 120 毫秒，拒绝超时返回的读数，并阻止窗口结束后再启动下一次读取。钩力至少 1 牛顿、夹紧力至少 2 牛顿、原采样间隔 20 毫秒、超载和传感故障检查均保留。`VerifyGrasp`（抬升后确认物体跟随）的原要求是稳定 500 毫秒，独立核验。单侧缺钩和钩力低等多个原因改用现有抓取技能能识别的分隔符。超时读数附带专门的拒绝原因，不能触发单侧补座。仍沿用原有尝试次数和另一侧接触保护。

实测数据回放（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/lift-window-v1-r9-replay.json -->中，旧逻辑在第一段读完第 5 次放行，修复逻辑在第 4 次读完拒绝，第二段连续稳定的 3 次读数两版均放行。回放只复核判断逻辑，不计入新的搬运轮数。

**节省重复运行。** [联合审计脚本](../../../scripts/bench/audit_carry_windows.py)从同一个已归档的双箱资格试次提取分段耗时、实际轨迹、前台仲裁与反馈周期，核对工作流、执行号、负载和试次来源。运行 `python3 -B scripts/bench/audit_carry_windows.py build/bench/D2-qual-carry-opt12-cycles-r9 --save`，在 `build/bench/D2-opt2-integration/ce-validation/reviews` 读取同名前缀的 `-joined.json` 和每箱 `-preflight.json`。分别保留原流程判定与附加检查。独立第 4 次和联合第 6 次旧双箱重新读取分别用时约 1.7、1.8 秒。旧试次缺逐次钩力证据，未追认通过。共用记录只用于同一试次分析，不代替正式轮数、消融、独立导航或故障试验。

#### 第九次双箱终态与第十次复测

第九次原始判定（本机 `build/bench/D2-qual-carry-opt12-cycles-r9/measurement.json`）为失败。两次自然语言输入均由 DeepSeek Flash 处理，共 22 次模型请求收到成功响应，无传输重试。实测联合记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r9-joined.json -->覆盖八个不同执行号。两次计时从各自输入至工作流终态，另计预热、跨箱重置及归档。整轮从队列启动到退出约 25 分 37 秒。

| 指标 | 第一箱 | 第二箱 |
|---|---:|---:|
| 工作流终态 | 完成 | 完成 |
| 输入至终态，秒 | 624.51 | 651.03 |
| 最大抬升，毫米 | 316.57 | 316.62 |
| 双侧接触且抬升至少 80 毫米的采样数 | 5112 | 5402 |
| 最后双侧接触后两侧均释放的采样数 | 1451 | 1377 |
| 落点平面误差，毫米 | 2.422 | 0.991 |
| 实测轨迹采样频率，赫兹（每秒采样次数） | 19.870 | 19.893 |
| 反馈周期与内核任务逐条匹配 | 38/38 | 27/27 |
| 内核记录的处理器预算超限次数 | 3 | 0 |
| 有明确释放时刻且响应超过 20 毫秒的次数 | 26/28 | 17/17 |
| 前台加速任务命中时限 | 4/4 | 5/5 |
| 两次起升前末段连续合格时长，毫秒 | 0、220.31 | 141.25、332.95 |

箱间检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r9-transition.json -->确认客机和执行代理相同，场景代次由 2 变为 3。跨箱重置 63.81 秒内，四类干扰共同活动 62.28 秒。两箱的八个动作窗口均有四类干扰。第一箱首份计划缺少明确机器人引用，实际分配成功，但首份计划有效性仍为缺证。第二箱首份计划通过。轨迹设置为每秒 20 次，受唤醒和获取快照的时间波动影响，实际低于设计下限。不得四舍五入作为达标。

第二箱（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r9/box-02/s4-box-audit.json -->的 `clearance`（动作下发前的视觉许可核对）失败。客机允许的一条命令在宿主检查时最老帧已达 1569.91 毫秒，超过 1500 毫秒限制。物理对账（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r9-physical.json -->表明该命令从未提交，拒绝区间 457 个观测点均保持，重新观测后由新命令完成动作。原验收要求每个获准下发的命令都对应一次及时的宿主接收，该项仍按失败保留。第二箱起升前两次复核均有连续稳定窗口，但更早的负载观测也出现过连续三次左钩失去接触，末次读数恢复时连续合格时长为零。后续要单独核对观测结果与实际起升许可的区别。

第十次登记（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/jobs/D2-qual-carry-opt12-cycles-r10.json -->使用 `lift-window-v1`（起升前连续稳定窗口修复版）。继续使用硬件虚拟化、一个虚拟处理器、4096 MiB（每单位为 1048576 字节）内存和 3 秒原求解预算，未注入额外延迟。按客机文件摘要（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r10-active-gate.json -->核对生效的传感读取、起升处理器和视觉门控。为了分辨这次修复的作用，仍沿用原采样器做资格对照。后续单独实测采样修正，要求两组配置一致。

#### 修复后的第十次实跑与受休眠影响的复测

第十次第一箱（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r10/box-01/design-qualification.json -->完成了四步，抓取执行号为 `rex-1b677f95-2948-46d0-a568-33940290ac7d`。最大抬升 316.68 毫米，释放后落点平面误差 1.268 毫米。起升前检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r10-box-01-preflight.json -->第一次共读 6 次，第 2 至第 4 次发生单侧钩接触丢失。等到第 5、第 6 次连续满足条件，实测持续 169.86 毫秒，剩余 926.62 毫秒才到时限。第二次持续 151.94 毫秒，剩余 1325.49 毫秒。两次持物确认分别稳定 557.34、500.99 毫秒。54 个反馈周期和内核任务一一匹配，2 次处理器预算超限。

**本次起升检查通过，整轮满载失败。** 电源事件（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r10/background-browser/host-power-event.json -->和 Windows 系统日志均确认休眠，原因记录为按键或合盖。第一箱第 4575 和 4576 条轨迹时间记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r10-box-01-clock.json -->之间，场景时间跨越 1288.96 秒，宿主单调时钟只前进 1.04 秒。后续携物导航和放置阶段的浏览器样本数均为 0，第二箱未启动。保留原测量值 555.65 秒，但该值不用于宣称提速。[时钟检查脚本](../../../scripts/bench/audit_trajectory_clock.py)运行方式为 `python3 -B scripts/bench/audit_trajectory_clock.py build/bench/D2-qual-carry-opt12-cycles-r10 --save`。脚本记录场景与单调时钟增量相差至少 1 秒的位置，供核查原因。这个诊断阈值不替代任何原验收条件。

第十一次（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/jobs/D2-qual-carry-opt12-cycles-r11.json -->重新启动双箱任务，使用同一镜像、内核、原句和资源。此前试次不覆盖。新客机内还核对了机器人状态代码的摘要（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r11-active-gate.json -->。`VerifyToolLoad` 中 `condition_satisfied` 表示负载条件是否满足，目前仍直接使用末帧安全标志。该字段与起升处理器已修复的独立窗口不同。需继续处理负载观测端对 `observed_duration_ms`（实测稳定时长，毫秒）的判断，并用同条件回归。

#### 第十一次在闭爪前中断，定位到视觉许可与宿主接收之间的时间差

第十一次登记（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/jobs/D2-qual-carry-opt12-cycles-r11.json -->与第十次的镜像、内核、四类干扰和求解配置相同。执行事件（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r11-interruption.json -->显示，第一箱抓取执行号 `rex-329402b1-0dc0-4ec6-b48d-4d31bb6cb8ad` 的事件 70 确认末端到位，事件 72 在 `CloseUntilContact`（闭合直到接触）返回 `ABILITY_START_UNCONFIRMED`（无法确认动作是否已开始），事件 73 返回 `WORKER_EXITED`（技能工作进程退出）。原始服务报告物理命令接收前视觉帧已过期，后续动作遇到前台物理动作占用。此故障发生在起升前，没有新起升时长可供判定。

两条闭爪许可（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r11-interrupted-gates.json -->各自请求了新深度帧，均取得序号 296 的同一帧。客机判定时帧龄上界分别为 1282.53 和 1266.71 毫秒，均未达到 1500 毫秒。但是两条命令当时均走普通提交，未预传命令，也没有绑定命令的过期证明。宿主物理接收记录中相应命令数为零。此处不能仅凭冲突错误认定重试安全，且没有记录足以给出宿主逐爪准确拒绝时刻。

停止记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r11-terminal-stop.json -->保存终态编号、暂停原因、零闭爪下发以及连续 1000 个双侧未接触且保持静止的观测。经原接口请求停止后，未开始的步骤取消，执行代理拒绝再次停止已经中断的抓取。原观察程序遇到 `execution_state_unknown`（工作流暂时不知道设备端动作结果）会在 `interrupted`（中断）状态下继续等原工作流时限。保留失败记录和原时限，不能给未完成动作计分。

闭爪复测镜像（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/jaw-stage-v1/joint/seal.json -->与第十一次对比，客机中仅改变命令传输模块。使用 `python3 -B scripts/bench/stage_load_probe.py joint --stage-jaw` 在尚未生成该版本时构建。每侧先预传命令，再请求实际深度帧，再经同一连接提交。只允许同一场景、代次、机器人、命令、帧、接收凭据摘要逐项匹配，并且宿主证明未物理提交且已确认保持时，判为可明确处理的拒绝。连接丢失或结果不明时不得重放。[闭爪核对脚本](../../../scripts/bench/audit_jaw_transport.py)运行方式为 `python3 -B scripts/bench/audit_jaw_transport.py 试次目录/box-01 --save`，核对预传、逐爪帧、一次性提交、物理接收和实际帧龄。先用第九、十次旧记录做对照，均正确识别出有物理闭爪但没有预传回执。

#### 第十一次归档与第十二次启动

原始失败结果（本机 `build/bench/D2-qual-carry-opt12-cycles-r11/measurement.json`）已归档。观察器按原有 1800 秒工作流期限退出，输入至退出 1824.85 秒，包含获批前的时间。实际执行只完成第一步。36,256 个轨迹样本中，左侧有 3 个接触样本，右侧为 0，双侧共同接触为 0。箱体最大高度变化 0.031 毫米，没有形成搬运。最后一次物理命令至观察结束相隔 1562.70 秒，其间包含失败判定和等待工作流终态。浏览器全程存活，无电源中断。实际轨迹时钟（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r11-box-01-clock.json -->有一对约 1.94 秒的正负偏差，首尾累计差仅约 0.002 秒，不能直接判成休眠。

接续程序（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/resume-r11-to-r12.py -->等待失败现场释放，检查原执行号、闭爪终态、零物理下发、实际轨迹、空闲客机、场景锁、资源及版本差异。第十一次归档完成至第十二次（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/jobs/D2-qual-carry-opt12-cycles-r12.json -->启动间隔 15.09 秒。此项优化缩短了等待安排下一轮的空档，不能据此宣称单箱物理动作或模型推理更快。此程序只用于这两次间的接续，后续试次不复用其编号。

#### 第十二次闭爪已通过，起升前最后一次读取超时

两侧闭爪回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r12-box-01-jaw.json -->对应抓取执行号 `rex-e6a3d732-412b-4dfa-8670-09584c72ae03`。两侧各自先预传命令，之后请求新图像，均绑定了序号 272 的深度帧。每侧恰好一次提交、一次物理接收，宿主接收时帧龄分别为 545.07、545.55 毫秒。相比第十一次的零物理闭爪（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r11-box-01-jaw.json -->，本次闭爪路径确实生效。客机模块核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r12-hash-recheck.json -->首次合并读取没有取齐，将同一客机的文件分批读取后确认全部对应，无重启。

原始工作流（本机 `build/bench/D2-qual-carry-opt12-cycles-r12/measurement.json`）于 294.39 秒停止。首箱 850 个双侧接触样本，箱体最大抬升仅 2.69 毫米，未形成放置，第二箱未启动。起升预检（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r12-box-01-preflight.json -->第一读左钩为 0 牛顿，后两次恢复，采样起点相隔 416.58 毫秒。三次读取耗时分别约 538、396、599 毫秒，第三次返回时已超过 1.5 秒上限 76.19 毫秒，修复后的执行器正确拒绝起升。控制周期共 20 个，内核处理器预算超限次数为零，等待传感器的总耗时不能等同于处理器执行时间。

下一项验证仅在同一次起升前检查内复用读取状态的连接。每次均重新请求实际机器人状态、使用原解码器与原受力判断，不缓存状态，不跨动作共用连接。应逐次核对采样时刻、响应、场景代次、连接复用、稳定时长与余量。

#### 12 月 13 日第十三次联合组首箱与跨箱检查

**首箱完成，第一次起升被拒绝，恢复后两次起升均通过实测检查。** 本次属于四类干扰同时开启的资格运行。客机沿用上轮内核、物理模型、一个虚拟处理器、4096 MiB 内存和 3 秒求解预算，唯一发生变化的镜像模块为负载读取。具体修改为在每次起升预检内复用连接，每次仍重新请求状态，检查完成后关闭连接。

第一箱按执行号汇总的证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r13-box-01-outcomes.json -->对应工作流 `wf-c69427cf-b18e-43f3-a346-79617c0fe3f8` 和抓取执行号 `rex-3251d0b9-6f44-465b-9052-ffbe60af2a1e`。首份计划引用已核实，四步各有独立执行号。原句输入到终态 574.31 秒，最大抬升 316.60 毫米，落点误差 1.044 毫米，落稳约 33.71 秒。双侧接触样本 5544 个，其中抬升至少 80 毫米时有 4563 个，最后一次双侧接触后两侧均释放 1365 个。两侧闭合（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r13-box-01-jaw.json -->各有一条预传提交和一条物理接收记录，实际帧龄为 565.83 和 622.61 毫秒。

| 起升终态事件编号 | 新状态读取次数 | 末段连续合格时间，毫秒 | 距 1.5 秒上限的余量，毫秒 | 对应物理命令 |
|---|---:|---:|---:|---:|
| 81，负载不稳定 | 16 | 0 | −45.82 | 0 |
| 109，通过 | 2 | 324.70 | 1058.10 | 1 |
| 126，通过 | 2 | 185.75 | 1226.50 | 1 |

第一次起升（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r13-box-01-preflight.json -->有 6 次左钩及 2 次右钩接触丢失。最后一次读取到达已超时，未下发动作。原技能重新采图并检查抓取，随后以新的调用编号复核和起升。46 个反馈周期与内核记录匹配，处理器预算超限 0 次。预算未超限不能证明所有周期都满足响应时限。

状态读取审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r13-box-01-lift-stream.json -->验证 20 次均为实际响应，每个窗口内状态时间戳递增，机器人与场景代次相符，同一连接复用 17 次。可运行 `python3 -B scripts/bench/audit_lift_stream.py build/bench/D2-qual-carry-opt12-cycles-r13/box-01 --save` 复核。按相同反馈区间统计，单次读数耗时中位数从第十二次的 537.81 毫秒（3 次）降至本箱的 68.37 毫秒（20 次）。两轮的重试路径和样本量不同，不能据此推算整轮提速比例或认定抓取不稳定已解决。

跨箱检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r13-transition.json -->确认沿用同一客机 335576 和同一执行代理，场景代次由 2 变为 3。跨箱间隔 72.54 秒，四类干扰共同活动 71.23 秒。首箱实际轨迹频率为 19.86 赫兹，仍低于每秒 20 次，未计入正式轮数。

#### 12 月 13 日第十三次双箱归档与下一步

第十三次联合组满载双箱（本机 `build/bench/D2-qual-carry-opt12-cycles-r13/measurement.json`）完成并释放客机，原运行器的双箱资格检查通过。两次真实原句输入共八个执行号，四类干扰持续跨箱运行。联合审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r13-joined.json -->仍有缺项，本轮不计正式成绩。

| 指标 | 第一箱 | 第二箱 |
|---|---:|---:|
| 输入至终态，秒 | 574.31 | 709.06 |
| 双侧接触并抬升至少 80 毫米的样本数 | 4563 | 6356 |
| 最大抬升，毫米 | 316.60 | 316.57 |
| 释放后落点误差，毫米 | 1.044 | 1.529 |
| 反馈周期与内核记录匹配 | 46/46 | 30/30 |
| 轨迹实际采样频率，赫兹 | 19.860 | 19.869 |
| 首份计划明确引用机器人 | 已验证 | 缺证 |

第二箱逐次受力（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r13-box-02-preflight.json -->显示，首次负载确认 `VerifyToolLoad` 连续 7 次读取的最后一次在首读后 1775.61 毫秒开始，整个采样段用时 2053.54 毫秒，超出 1500 毫秒上限。后续两次独立起升复核分别连续稳定 231.36 和 363.75 毫秒，均在时限内各下发一次命令。状态审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r13-box-02-lift-stream.json -->确认 4 次均有新状态，其中 2 次复用连接。下一步优先修复初次负载确认的稳定时长与截止判定，验证超时被拦截及正常读数能放行。之后单独验证采样频率及计划引用，再做同版本独立组对照。

#### 12 月 13 日联合组第十四次满载资格试验的负载确认修复

第十三次双箱的第二箱出现了一次超时确认。原先的 VerifyToolLoad（工具负载确认）已经记录了连续稳定时长，但返回条件只参考了最后一次读数。读数在时限后恢复也可能被当成满足条件。现在 load-window-v2 在核对真实读数返回时刻后，要求同一段连续满足夹紧力和钩力条件。窗口不足就明确返回未确认，保留原始读数。起升前的稳定门槛仍为 120 毫秒、时限仍为 1.5 秒，VerifyGrasp（抓取复核）的稳定门槛仍为 500 毫秒。传感器操作结束和条件已满足分开判定。

用 `python3 build/bench/D2-opt2-integration/ce-validation/reviews/replay_load_window_v2_after_stream.py` 回放第九、十三次第二箱各一条异常和一条正常记录。旧版两条异常均曾放行，末次读数在 2113.701 和 2053.532 毫秒。新版分别在等待读数返回的 1864.726 和 1752.780 毫秒判为未确认，不再接受超时读数。两条正常记录在两版均通过，连续稳定时长为 469 和 169 毫秒。该修复限制放行条件，未缩短阻塞请求本身。四份回放文件保存在 `ce-validation/reviews/load-window-v2-replay-*.json`，均不计入实跑。

以 `python3 scripts/bench/stage_load_probe.py joint --full-window` 构建联合组镜像，核验后通过原队列登记 `D2-qual-carry-opt12-cycles-r14`。相对第十三次，受检能力模块中仅 tool_load 改变。两次内核、资源、求解预算、原句摘要和满载设置一致，已在客机核对加载模块及抓放技能文件。恢复时读取 启动记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/after-D2-qual-carry-opt12-cycles-r14-start.json -->，沿用同一客机。此处只确认回放和装载，真实 DeepSeek Flash 双箱结果按逐箱证据另行判定。

#### 12 月 13 日第十四次联合组第一箱的实测与计时差异

第一箱使用设计原句，首份计划的机器人、箱子和槽位引用已核验。四步均有执行编号，工作流 `wf-9567a9c7-58cb-4c0a-b033-ad1bf2a4d04e` 完成，耗时 744.55 秒。轨迹共 14815 个样本，双侧接触 7740 个，接触且抬升超过 80 毫米的样本 6900 个，最高抬升 316.58 毫米，释放后有 1594 个双侧脱离样本，最终水平落点误差 1.767 毫米。第一次导航中 FollowRoute（沿路线运动）有一次视觉门控拒绝，随后恢复。四步的四类干扰均通过检查。内核完成 27 个周期作业，无超预算，缓冲对象导入增加 53，后台加速授予与完成均增加 10592。

10 次工具负载相关观察全部在截止前完成，未发现超时放行。首次起升检查中左钩第一次无接触、钩力不足，随后两次合格。两次起升分别只下发一次命令，抓取复核的连续时长为 750 和 672 毫秒。继续对照同一批读数，发现以下差异。

| 起升 | 客机连续合格的请求起点间隔 | 仿真端合格状态时间戳跨度 | 截止前剩余 |
| --- | ---: | ---: | ---: |
| 第一次 | 160.838 毫秒 | 114.804 毫秒 | 782.1 毫秒 |
| 第二次 | 131.345 毫秒 | 108.878 毫秒 | 1353.7 毫秒 |

客机采用开始读状态的时刻计算连续稳定时长。请求耗时不同，合格状态实际覆盖的时间可能比请求间隔短。两次原有客机检查均通过，但现有状态样本均不足以证明实际覆盖了 120 毫秒。这不能推断夹钩在中间一定失力。轨迹实测 19.8965 Hz（每秒样本数），未达到 20 Hz 下限，无大幅时钟跳变。本箱只计物理完成和专项证据。下次在原计时约束上加查状态时间跨度，单独验证采样修正。详见逐次时窗（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r14-box-01-v2-windows.json -->和执行与物理结果（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r14-box-01-outcomes.json -->。

#### 12 月 13 日第十四次第二箱实际拒绝超时读数并恢复

第二箱第一次 VerifyToolLoad 的四次读数依次为不满足、满足、不满足、满足。第一读左钩力为 0 牛顿，第三读右钩力为 0 牛顿，夹紧力仍有 17.98 至 20.27 牛顿。第四读返回时已过 1729.855 毫秒。传感器调用本身结束，确认时长为 0。序号 96 的检查未引发起升，随后重新调整开口、靠近、闭爪。两次确认开始相隔 311.917 秒，期间也有视觉门控拒绝，不能将这段耗时全归因于读传感器。序号 344 确认稳定 250 毫秒后，序号 358 和 375 才分别起升，两次起升时的状态时间戳跨度为 144.101 和 264.958 毫秒。详见拒绝与恢复记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r14-recovery.json -->。

第二箱工作流 `wf-9f7c1e78-c505-440a-a6eb-7b610c78cb57` 耗时 1064.96 秒，双侧接触 7356 个样本，有 5865 个样本双侧接触且抬升超过 80 毫米，最高抬升 316.34 毫米，释放后双侧无接触 1454 个样本。最终水平误差 1.499 毫米。内核完成 28 个周期作业，无超预算，导入缓冲对象 94 个，加速授予与完成均为 13799 次。视觉门控拒绝计数增加 11，能力终态有 8 次视觉拒绝，两个计数口径不同。

两箱联合审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r14-joined.json -->核验了原句、8 个不同执行编号、跨箱四类干扰和物理完成。模型通信记录有 29 次成功响应头，无传输错误。第二箱首份计划未明确引用真实机器人，后续正确分配机器人不能补记为首次命中。第二箱实测 19.9038 Hz，仍低于下限。客机已释放。计时、首份计划及第一箱合格状态跨度的证据缺口保留，两箱均不计入正式轮数。

#### 12 月 13 日第十五次联合组增加状态时间戳复核

新增 load-span-v1。检查工具负载、起升和抓取时，连续合格的读请求间隔与同批状态的时间戳跨度都必须达到原有稳定门槛。两套时钟各自计算差值，不拿客机时间减宿主时间。失力后重新累计，时间戳不递增时不确认，超时读数不得放行。原有 120 毫秒、500 毫秒和 1.5 秒条件保持不变。窗口不足时只能在原时限内再读真实状态，禁止补造样本。

离线对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/load-span-v1-control-replay.json -->重放第十三、十四次九个起升窗口。六个合格窗口结论不变，一个原本未通过的仍未通过。另两个为第十四次第一箱，记录结束时仍需下一次实际读数。回放不能预测随后能否成功。对旧版记录重跑审计后，原汇总未改变。

在仓库根目录通过 `python3 scripts/bench/stage_load_probe.py joint --state-span` 创建新镜像，原队列只登记一次 `carry load-span-v1 joint 15 --https-mss-1200`。与第十四次相比，客机受检模块仅 tool_load 改动。核验了内核、原版求解器、资源、真实加载的抓取与放置代码。已提交第一箱的 DeepSeek Flash 设计原句。第十五次启动记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/after-D2-qual-carry-opt12-cycles-r15-start.json -->供恢复时核对。本次仍沿用原轨迹采样配置，25 Hz 修正独立验证。

逐箱写完 `s4-box-audit.json` 后，在本试次仍为当前记录时运行以下命令。第二箱将末尾目录换成 `box-02`。查看 `state_span_ms`（连续合格状态跨度，毫秒）、`confirmed_ms`（客机确认时长，毫秒）与 `remaining_ms`（截止前剩余毫秒）。核对每次确认、实际命令和拒绝后的恢复记录。客机释放后再运行最后两条整轮审计命令。

```bash
trial=build/bench/D2-qual-carry-opt12-cycles-r15
python3 -B build/bench/D2-opt2-integration/ce-validation/reviews/read_load_window_v2.py "$trial/box-01"
python3 scripts/bench/audit_carry_windows.py "$trial" --save
python3 scripts/bench/audit_trajectory_clock.py "$trial" --save
```

#### 12 月 13 日原句实验中首份计划引用和实际机器人分配的区别

对第十三、十四次四个已结束工作流逐一核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/design-plan-scope-r13-r14.json -->，四份首次可审批计划和审批后结构化内容摘要一致，用户均只输入一次，箱子和槽位引用都命中。两次首箱均包含机器人标识，两次第二箱均缺少该标识。首次准确引用为 2/4，实际机器人正确分配为 4/4。它们属于不同版本的资格样本，不可据此估算正式成功率或判定箱序效应。

[计划工具的参数定义](../../../platform/semantic/internal/tool/builtin/plan_suggest.go)允许省略批准范围和任务中的机器人标识数组。[计划模式指令](../../../platform/semantic/internal/agent/runtime/workflow_runtime.go)要求任务资源限制只保存用户明确提出的约束。设计原句指定了箱子和槽位，没有限定机器人。因而计划缺少显式标识时，仍可能由工作流正确分配设备。这能解释系统为什么允许两者同时发生，无法确定某次模型省略该字段的具体原因。[评测代码](../../../scripts/bench/plan_scope_evidence.py)依据首份结构化计划判定。保留首轮未命中，不回填事后分配的设备，也不向设计原句追加提示。

#### 12 月 13 日第十五次首箱在负载与视觉两道检查下完成

联合组首箱工作流 `wf-9922fde1-44c8-40f6-8927-ceee5fe40936` 的首份计划与四个执行编号均已核实。总时长 727.21 秒，四类干扰在四步中均有效。共 14457 个轨迹样本，双侧接触 7199 个，双侧接触且抬升超过 80 毫米的样本为 5928 个。最高抬升 316.59 毫米，释放后 1598 个样本均无双侧接触，水平落点误差 1.770 毫米。内核记录 30 个反馈作业，无超预算。缓冲对象导入增加 53，后台加速授予与完成各增加 10712。

首次工具负载确认的第二个样本双钩力均为 0 牛顿，两侧夹紧力仍有 21.27 和 19.65 牛顿。计时重置后，两次连续合格的状态时间戳跨度为 231.910 毫秒。12 段负载观察均能把客机计时、状态时间戳和截止时间对应起来。三次抓取复核的状态跨度为 590.008、848.921、570.405 毫秒，均超过 500 毫秒。

| 起升操作序号 | 客机合格跨度，毫秒 | 状态合格跨度，毫秒 | 视觉帧年龄上界，毫秒 | 宿主实际命令数 |
| --- | ---: | ---: | ---: | ---: |
| 83 | 249.145 | 166.534 | 1162.81 | 1 |
| 95 | 486.020 | 301.203 | 1852.47 | 0 |
| 123 | 228.558 | 123.447 | 1202.45 | 1 |

序号 95 的负载合格，但第 334 帧年龄上界超过 1500 毫秒。内核视觉门控拒绝了该次动作，保持状态得到确认。经重新采集深度图和抓取复核，第 364 帧通过后才再次起升。原始失败仍保留，详见负载、视觉与命令对账（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r15-box-01-gate-load.json -->。本箱实际采样率 19.8787 Hz，无大幅时钟跳变，低于 20 Hz 的部分继续按未通过处理。

#### 12 月 13 日第十五次第二箱未释放，定位到放置对齐的二次时效检查

整轮审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r15-joined.json -->确认两个工作流各有四个执行编号，四类干扰贯穿跨箱窗口。第二箱两次起升的状态连续合格跨度为 225.419 和 145.408 毫秒，两次抓取复核为 633.071 和 691.696 毫秒，内核计账 34 个反馈作业且无超预算。箱体最高抬升 316.60 毫米。两箱的负载连续性专项均通过。

第二箱在放置步骤暂停。经过 614.03 秒结束观察，工作流仍显示运行中，评测器判为暂停未恢复，最后仍有双侧接触，没有释放和落点。轨迹实测 19.8848 Hz。首份可审批计划包含机器人、箱子和槽位，但未保留终态范围复核，完整首份命中仍缺证据。该箱计为实测失败，无落点误差。原场景和客机已经释放。

| 第二箱放置对齐 | 首次检查时帧年龄上界 | 首检至复核 | 复核时上界 | 宿主运动命令 |
| --- | ---: | ---: | ---: | ---: |
| 第 849 帧 | 993.369 毫秒 | 750.734 毫秒 | 1744.102 毫秒 | 0 |
| 第 863 帧 | 836.600 毫秒 | 960.988 毫秒 | 1797.588 毫秒 | 0 |

对应的两次拒绝记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r15-box-02-alignment-age.json -->均显示首检通过，复核超过 1.5 秒，在运动提交前已拦截并确认保持。第十三、十四次第二箱也曾发生一次相同拒绝，随后各自用新帧恢复。按镜像内代码摘要复核，深度通过后还要重新读取场景以计算位置修正。两次读取默认独立建立连接，间隔还包括数据解码、几何检查和复核，不能把整个间隔都归因于建连。下一版单独验证保持连接的效果，仍在深度之后读取新场景，维持原有不超过 5 毫米的位置修正上限、内核首检和提交前复核。

#### 12 月 13 日第十六次联合组放置对齐读取优化与复测方法

针对第十五次两次放置复核超时，在 `scripts/bench/stage_load_probe.py` 增加 `--placement-stream` 构建选项。由此生成的 placement-stream-v1 镜像只改动 managed_placement（放置目标微调）和 mujoco（仿真通信后端）。同一次对齐内的初始场景、请求之后采集的深度和随后重新查询的场景，尝试复用一条连接传输。每次都发出新的读取请求，正常返回和异常退出均关闭该连接。保持和运动命令继续使用原有提交路径。首检、时限、放置修正范围、再次验证与重试次数不变。未动前一版的负载门槛、求解器、物理模型或采样请求频率。

本地通信测试（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-stream-v1-loopback.json -->在正常和异常退出两种路径各执行 3 次读取，合计 6 次读取使用 2 条连接。该测试只核验连接隔离和释放。第十五次的历史联合审计结果复算一致。新客机的两个改动模块及抓放技能已核对，第一箱已提交 DeepSeek Flash 原句。第十六次启动记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/after-D2-qual-carry-opt12-cycles-r16-start.json -->保留了原内核、资源和控制试次，尚未确认真实放置是否改善。

重新构建与登记的入口分别是 `python3 scripts/bench/stage_load_probe.py joint --placement-stream` 和 `python3 scripts/bench/measurement_queue.py carry placement-stream-v1 joint 16 --https-mss-1200`。第十六次已经登记，不重复运行这两个命令。每箱的 `s4-box-audit.json` 写完后，依次执行下列审计。第二箱把目录变量中的 `box-01` 换成 `box-02`。

```bash
reviews=build/bench/D2-opt2-integration/ce-validation/reviews
box=build/bench/D2-qual-carry-opt12-cycles-r16/box-01
python3 -B "$reviews/read_load_window_v2.py" "$box"
python3 -B "$reviews/read_placement_stream_v1.py" "$box"
```

对照第十五次，检查三次读请求的先后顺序、是否同连接、两次门控之间的间隔、帧年龄上界与对应命令数。把实际接触、起升、释放和落点与视觉检查一起判定。完整通过还要求独立组在相同版本验证，以及另行解决实际采样率偏低的问题。

#### 12 月 13 日第十六次首箱验证了同一连接上的三次独立读取

原句工作流 `wf-7952a1e0-8c52-4632-ba38-5b5a6f222126` 核对了首份计划引用、四个执行编号和每步的四类负载。659.73 秒完成，水平误差 1.255 毫米，抬升峰值 316.58 毫米。13137 个轨迹样本中，双侧接触 6304 个，双侧接触且抬升超过 80 毫米有 5498 个，释放后双侧脱离有 1514 个。没有能力调用失败。内核完成 26 个反馈作业，无超预算，缓冲导入增加 52 个，加速授予与完成各增加 10119。

首次负载确认第 3、4 个样本分别出现右钩和左钩无力，连续性重新累计，最后两个样本的状态跨度为 199.265 毫秒。两次实际起升（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r16-box-01-gate-load.json -->的合格状态各覆盖 245.541、388.964 毫秒，各对应一次实际命令。抓取复核的状态跨度为 544.837 和 847.413 毫秒。

第 778 帧的放置对齐（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r16-box-01-placement-stream.json -->依次读取初始场景、新深度和更新后的几何信息，耗时 493.977、894.724、165.408 毫秒，后两次都在原连接上取得新响应。两次检查之间相隔 165.965 毫秒，帧年龄上界从 466.782 增至 632.747 毫秒。位置微调 1.155 毫米，只提交一次运动。第十五次首箱的检查间隔为 41.484 毫秒，该次对照更短。当前仅能确认复用生效，不能从单箱断定稳定提速。采样实测 19.9112 Hz，无大幅时钟跳变，未达下限。

#### 12 月 13 日第十六次双箱均完成放置，当前联合审计只有轨迹采样率未通过

第二箱工作流 `wf-366c4921-5219-4505-9078-3022bfeecd8b` 用时 659.30 秒。首次负载确认的第 3 个样本右钩力为 0 牛顿，夹紧力仍为 17.08 牛顿，重新计时后合格状态跨 426.341 毫秒。两次实际起升的状态跨度为 324.727、147.859 毫秒，两次抓取复核为 533.464、581.491 毫秒。第二箱的 33 个内核反馈作业无超预算，缓冲导入增加 52，加速授予与完成各增加 10026。

第 835 帧对齐记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r16-box-02-placement-stream.json -->确认三次新读取共用一条连接，初始场景、深度和随后场景分别耗时 222.276、938.385、148.626 毫秒。首检到复核相隔 149.311 毫秒，低于上一轮第二箱的 750.734 和 960.988 毫秒。帧年龄上界从 549.244 增至 698.555 毫秒，水平修正 1.704 毫米，运动只提交一次。13119 个轨迹样本里有 6539 个双侧接触样本，5715 个同时满足双侧接触和抬升超过 80 毫米，抬升峰值 316.58 毫米，释放后有 1477 个双侧脱离样本，落点水平误差 1.946 毫米。

联合组整轮核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r16-joined.json -->通过了同一客机跨箱四类干扰、八个不同执行号、两份首计划真实引用、物理结果、内核计账和负载时窗检查。两箱观测耗时合计 1319.03 秒，未包含启动、跨箱复位和归档。两箱采样实测 19.9112 和 19.8968 Hz，均略低于设计下限。当前试验只计资格，不能据此宣布全矩阵完成。原版采样对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r16-recovery.json -->已存档。

#### 12 月 13 日第十七次改为 25 Hz 后在负载准备阶段中止

`scripts/bench/exp_a_latency.py` 中设计原句的采样目标从每秒 20 次改为每秒 25 次。原先每个采集周期的等待及调度开销会使实际频率略低于请求值。调整只给采集预留余量，Linux 和 StarryOS 使用相同规则。保留首尾单调时钟的实测算法，不插值、不取整。其他提示保持 20 Hz。提交记录与最终结果都增加 `requested_trajectory_hz`（请求频率）。采样变更对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/design-s3-rate25-control.json -->和启动核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/after-D2-qual-carry-opt12-cycles-r17-start.json -->确认使用第十六次同一客机镜像，内核、求解预算、资源及原句摘要一致。

启动失败证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r17-bootstrap-failure.json -->显示，客机控制台提示符插在缓冲压力程序启动命令内，命令解释器只执行了后半截地址并报告找不到命令。宿主未收到启动脚本下载请求，客机也未确认就绪。60 秒准备期后结束，客机和原场景均已释放。没有激活干扰、没有提交原句、没有执行号或运动命令，采样率和物理指标缺测。本次记录为基础设施启动失败，不能归因于 25 Hz 采样，也不计作模型或抓取失败。

#### 12 月 13 日第十八次恢复满载启动并首次读到 25 Hz 配置下的真实轨迹

修改 `scripts/bench/s4_buffer_host.py`，启动压力进程前与回执读取共享客机控制台锁。先等待客机明确返回一行完整标记，回显输入不算确认。收到确认后给交互式命令行留出 0.55 秒处理终端位置查询，再发送原启动命令。只有不产生动作的同步探测可再次尝试，不能重复投递启动命令。握手位于负载激活前，原有 60 秒就绪等待和运动时限均未放宽。短测试覆盖正常应答、第一次回显被截断以及一直未应答三种情况，最后一种拒绝启动。保留第十七次失败（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r17-bootstrap-failure.json -->和同步修复验证（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/pressure-console-sync-v1.json -->。

以 `python3 scripts/bench/measurement_queue.py carry placement-stream-v1 joint 18 --https-mss-1200` 登记独立试次，仍为同一联合组、同一镜像和 25 Hz 原句配置。编号 18 已提交，不重复执行。核对启动顺序（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r18-pressure-bootstrap.json -->，缓冲、批量规划、处理器压力均第一次握手成功，各有一次启动脚本下载和一次程序下载，均先就绪再统一激活。原生浏览器首次合格记录有 4 次快照、16 次状态请求和 1 次三维模型读取，未记录错误或中断。

第一箱 `s3-submitted.json` 已记录 `deepseek-flash` 和请求频率 25 Hz。前 501 个真实样本（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r18-initial-rate.json -->共 500 个间隔，按首尾单调时间差计算为 24.8946 Hz，间隔中位数 40.217 毫秒，最大 54.956 毫秒。该窗口只验收启动与初始采集。首份计划的机器人引用字段未命中，后续实际分配单列。待对照两箱完整轨迹、时钟、连续负载、八个执行编号和真实放置后判定整轮。

#### 12 月 13 日第十八次首箱完整轨迹达标，保留首份计划未命中

联合组工作流 `wf-7cdc192d-31be-4929-8490-61bf8287fa3a` 在 654.64 秒内完成四步，四步均核验了执行编号与四类干扰。首次计划的机器人标识缺失，审批后结构化摘要与首份一致，实际分配正确。首轮明确引用按未命中统计。最高抬升 316.59 毫米，水平落点误差 1.396 毫米。共 16274 个样本，其中 7956 个双侧接触，6842 个双侧接触且抬升超过 80 毫米，释放后 1966 个样本双侧脱离。

完整采样审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r18-box-01-design-rate.json -->确认提交、审批与结果的目标均为 25 Hz。首尾单调时间计算为 24.8580 Hz，未检出大幅时钟跳变。空手导航、抓取、携物导航和放置四个已观测运行窗口的实际频率分别为 24.8599、24.8586、24.8375、24.8610 Hz。窗口取各步首次运行响应之后、末次运行请求之前的轨迹。最大相邻间隔为 141.195 毫秒，平均频率达标不表示所有间隔都均匀。可在仓库根目录执行 `python3 -B build/bench/D2-opt2-integration/ce-validation/reviews/read_design_rate.py build/bench/D2-qual-carry-opt12-cycles-r18/box-01` 复核，须先完成此前的逐箱审计。此处没有追加独立导航轮数。

负载与实际下发（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r18-box-01-gate-load.json -->中，左钩在首次负载确认和第一次起升预检中各有一次钩力为零，左侧夹紧力分别为 16.34 和 15.93 牛顿。稳定时间重置后，两次实际起升的合格状态分别跨 242.455、218.940 毫秒，均只提交一次。两次抓取复核分别跨 897.229、833.420 毫秒。内核计账 27 次，未超预算。实际导入缓冲对象 52 个，加速授予和完成各 9761 次。放置对齐（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r18-box-01-placement-stream.json -->的三次读取共用一条连接，首检到复核相隔 102.626 毫秒，复核时帧年龄上界 480.639 毫秒。

#### 12 月 13 日第十八次第二箱负载超时，恢复开爪时一侧执行、一侧被拒

第二箱在 309.21 秒时结束观测，只有空手导航和抓取两个执行号。首次负载确认的四次读取各耗时 410.19、446.16、397.03、394.53 毫秒。左钩力依次为 0、5.305、0.013、25.918 牛顿，夹紧力始终超过 15 牛顿。两次左钩力不足使稳定时长归零。最后读数返回时已过 1713.454 毫秒，不能确认。未下发起升，最大垂直变化仅 0.790 毫米，没有搬运释放或落点。已执行的 4 个反馈周期与 4 个内核作业一致，无超预算，完整动作周期验收因物理失败未通过。

恢复动作逐爪对账（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r18-recovery.json -->显示，保持物体后，序号 78 的 SetOpening（设置夹爪开口）两侧使用同一第 357 帧。工具 1 检查时帧年龄上界 1456.000 毫秒，宿主已接收一次，实测接收时帧龄 1335.504 毫秒。工具 0 的上界为 1511.677 毫秒，超过 1500 毫秒而被拒，宿主未收到该侧命令，保持已确认。工作流暂停，切换场景恢复未成功。原客机与原场景已释放，禁止重发已部分执行的命令。历史对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/opening-before-staging-r13-r18.json -->中第十四次第二箱也出现过同类现象。

第二箱已采集区间实测 24.8182 Hz，最大间隔 670.341 毫秒，前两步分别为 24.8592、24.7388 Hz，没有后两步数据。首份可审批计划有设备标识，但缺少终态核对。两箱共 6 个执行号，整轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r18-joined.json -->未通过。代码核对发现闭爪已经先传命令再取新帧，开爪仍直接读取已有深度。下一版在全新试次上验证开爪能否逐侧取新帧，保留拒绝、保持与原时限。

#### 12 月 13 日第十九次在新试次验证开爪前逐侧获取深度

在 `scripts/bench/stage_load_probe.py` 新增 `--opening-stage`，通过 `measurement_kernel.py` 复算两个模块的校验摘要，再由测量队列识别 opening-stage-v1。与上一版相比，只有 managed_gate（视觉门控）和 managed_clearance_transport（命令传输）的客机代码改变。SetOpening 按工具标识分别预传命令内容，每侧都必须在本次请求后取得深度，完成原内核时效检查后提交。宿主仍须核对绑定的深度时间、场景、代际、机器人和命令标识。预传不会直接执行动作。两侧可能遇到同一次相机发布，检查时要求各自能证明请求和采集顺序。两条命令仍各自提交，不能据此保证双爪在所有故障下同时成功。未改变 1500 毫秒上限、保持要求、动作重试次数或模型输入。

原第十八次的部分执行证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r18-box-02-opening-control.json -->可用新审计识别，复算旧闭爪及整轮结果未变。第十九次使用新场景、新工作流，不重发旧命令。已实测核对镜像与客机加载（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/after-D2-qual-carry-opt12-cycles-r19-start.json -->、四类负载启动（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r19-pressure-bootstrap.json -->和初始采样率 24.8917 Hz。首箱第一对夹爪提交在宿主分别有一条执行回执，接收时帧龄为 555.282 和 554.754 毫秒，均复用连接。此为首对宿主回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r19-first-two-gripper-commits.json -->，动作归属、恢复分支和完整物理结果按逐箱终态判定。

构建与首次登记命令为 `python3 scripts/bench/stage_load_probe.py joint --opening-stage` 和 `python3 scripts/bench/measurement_queue.py carry opening-stage-v1 joint 19 --https-mss-1200`。第十九次已在运行，不能重复登记。每箱写完 `s4-box-audit.json` 后执行下列命令，第二箱将目录改为 `box-02`。重点检查每次开爪的两个工具标识、是否在取帧前预传、门控结论、宿主实际执行次数与对应执行号。部分执行要单独保留。

```bash
reviews=build/bench/D2-opt2-integration/ce-validation/reviews
box=build/bench/D2-qual-carry-opt12-cycles-r19/box-01
python3 -B "$reviews/read_load_window_v2.py" "$box"
python3 -B "$reviews/read_placement_stream_v1.py" "$box"
python3 -B "$reviews/read_design_rate.py" "$box"
python3 -B scripts/bench/audit_jaw_transport.py "$box" --opening --save
```

#### 12 月 13 日第十九次首箱实际触发重抓，开爪修复覆盖了恢复流程

联合组首箱工作流 `wf-79af3c99-73a2-480a-9530-d9e43308c189` 用时 846.97 秒，完成四步，落点水平误差 1.912 毫米。实际抬升峰值 316.37 毫米，21042 个样本中有 9144 个双侧接触，7402 个双侧接触且抬升高于 80 毫米，释放后 1990 个双侧脱离。四类干扰在各步有效。完整频率为 24.8426 Hz，四个执行窗口均为 24.75 至 24.88 Hz，未检出大幅时钟跳变。首份计划仍缺机器人标识，实际分配正确。

首次负载确认（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r19-box-01-load-checks.json -->序号 69 的左钩第一次读数为 0 牛顿，夹紧力为 18.09 牛顿。三次读取耗时分别为 425.8、395.7 和 488.2 毫秒。最后两次虽然合格，但第三次返回已达到 1522.369 毫秒，按 1500 毫秒时限判为未确认。序号 72 进入保持。序号 118 的末端移动也因帧年龄上界 1732.313 毫秒被拒，已确认保持且无宿主运动命令。第二次负载确认开始与第一次相隔 152.002 秒，这段时间还包括复位和重新接近。序号 184 确认成功，序号 198 和 215 才起升，合格状态分别跨 290.901 和 175.487 毫秒，抓取复核均超过 500 毫秒。

开爪逐侧核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r19-box-01-opening.json -->涵盖初始序号 26 和恢复期序号 81、116、143。4 次开爪共 8 条工具命令，每条都有预传、请求后深度、绑定回执和一次物理下发，没有部分执行。客机年龄上界最大 899.2 毫秒，宿主接收时最大帧龄 904.6 毫秒。内核计账 25 个作业，无超预算，加速授予和完成均为 11724 次。放置复核时帧年龄上界 458.024 毫秒。下一版应单独针对负载确认的重复连接开销验证，保留间歇失力与超时判定。

#### 12 月 13 日第十九次两箱开爪都通过，第二箱在放置释放时被拦截

第二箱在 645.33 秒时结束观测。四个执行编号齐全，四个已观测执行窗口内均有四类负载。两次起升的合格状态跨度为 478.840 和 131.592 毫秒，抓取复核分别跨 726.126 和 902.103 毫秒。最高抬升 316.59 毫米，双侧接触 9843 个样本，其中 7828 个同时超过 80 毫米抬升。内核完成 24 个反馈作业，无超预算。放置对齐第 875 帧复核时年龄上界为 414.147 毫秒，已实际提交一次对齐命令。后续释放失败，未出现双侧脱离，不能计算落点误差。

放置步骤的第 61 号操作（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r19-recovery.json -->为 Release（释放已搬运物体）。它与重抓准备阶段的 SetOpening（设置开口）走不同路径。第 915 帧在请求后采集，未使用单命令预传。客机请求至收齐回复为 1623.426 毫秒，宿主接收请求至采集为 144.301 毫秒，采集至提供回复为 94.000 毫秒，客机收到回复至内核检查另用 40.096 毫秒。客机估算帧龄范围为 131.713 至 1521.604 毫秒。门控以保守上界判定，超过 1500 毫秒，保持已确认、宿主零下发。这些计时不能证明图像实际已经过期，也不能直接归因于某个网络环节。所查历史释放样本（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/release-before-staging-r13-r19.json -->共 19 条，其中本条被拒。

联合审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r19-joined.json -->核实 8 个不同执行编号、跨箱干扰、开爪、负载检查和采样。两箱实测 24.8426 和 24.8441 Hz，首份计划均缺显式机器人引用。物理完成仅 1/2，试次已归档，原场景和客机均释放。为区分首箱慢读和第二箱释放超限，先按抓取负载优先的要求单独实测负载读取复用，再单独验证释放路径。

#### 12 月 13 日第二十次只改动负载确认中的状态读取

联合组 verify-stream-v1 相对第十九次镜像仅变更 tool_load 模块。在每一次 VerifyToolLoad（负载确认）中建立一条连接，每次采样仍向原仿真状态接口发出独立读取请求。使用原有机器人状态解码和力学判定，检查机器人、场景代际和单调递增的状态时间戳，结束本次调用即关闭连接。不传递旧状态。客机时钟和状态时钟的连续稳定检查、原截止时间、VerifyGrasp（抓取复核）、起升与 Release（放置释放）路径均未更改。

历史时序回放与本地通信测试（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/verify-stream-v1-control-replay.json -->重放了第十八次第二箱和第十九次首箱各一次超时读数，以及第十九次首箱重抓后的正常确认。新路径分别进行了 4、3、2 次独立读取，各次确认内部只使用一条连接。两个超时样本仍未获确认，正常样本仍确认 251 毫秒。回放只验证路径和判定一致性，不能用于推断实机耗时。

第二十次启动核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/after-D2-qual-carry-opt12-cycles-r20-start.json -->确认客机模块和技能版本，原内核、满载、求解器与资源条件保持一致。四类干扰已就绪（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r20-pressure-bootstrap.json -->，首箱已提交设计原句，前 501 个样本为 24.8613 Hz。等待真实负载数据后再判断改动效果。第十九次第二箱的释放超限仍需单独验证。

此版本以 `python3 scripts/bench/stage_load_probe.py joint --verify-stream` 构建，使用 `python3 scripts/bench/measurement_queue.py carry verify-stream-v1 joint 20 --https-mss-1200` 登记。编号 20 已运行，不能重复登记。将第十九次的四条逐箱审计命令改用第二十次箱目录，在其后执行 `python3 -B build/bench/D2-opt2-integration/ce-validation/reviews/read_verify_and_release.py "$box"`。检查每次读取的时间戳、连接复用次数、首读后各次耗时、连续稳定时长及超时结果。另核对释放帧龄、保持与实际命令数。

#### 12 月 13 日第二十次首箱完成四步，附加核验的模型输出不合规

联合组 `D2-qual-carry-opt12-cycles-r20` 使用 `verify-stream-v1`，在 S4 四类干扰持续运行时提交设计原句。首箱工作流 `wf-b00d0e4d-f6fe-4ef5-ab7d-3d654108376f` 实测失败，耗时 570.152 秒。拆开检查可以看到两个不同结论。

| 检查项 | 实测与判定 |
|---|---|
| 抓取负载 | `VerifyToolLoad` 是抓持负载确认。6 次调用共 14 次实际读取，其中 8 次沿用同一次调用的连接，后续读取中位耗时 90.856 毫秒。每次均在 1.5 秒内完成，最少剩余 990.88 毫秒，未发生超时重抓。 |
| 起升与持稳 | 两次起升前客机连续稳定 424.184、142.672 毫秒，传感器对应跨度 376.175、197.687 毫秒，均超过 120 毫秒。两次 `VerifyGrasp` 即抓取稳定性核验的传感器跨度为 739.901、650.754 毫秒，均超过 500 毫秒。共 28 个采样时点、56 份单侧读数，最小钩力 8.793 牛，最小夹紧力 17.242 牛。 |
| 四步和物理结果 | 四个执行编号均完成。双侧接触 6,495 个样本，最高抬升 316.610 毫米，持物 226.995 秒。两次 `Release` 即松爪放箱分别被宿主接收一次，未使用预传，帧龄上界 975.275 和 749.117 毫秒。最终双爪脱离，落稳 93.964 秒，水平误差 1.294 毫米。 |
| 时序和内核 | 共 14,136 个轨迹样本，实测每秒 24.792 个，无时钟跳变。28 个周期任务完成，超预算 0 个，加速工作授权与结束各 11,018 次。内核帧准入计数增量为接受 34、拒绝 1，本箱动作记录未出现拒绝，两次释放均有实发记录。 |
| 模型及总判定 | 首份计划有箱子和槽位引用，缺少机器人显式引用，审批后实际分配了机器人，首次引用未命中。搬运任务完成后，DeepSeek 增加的 `verify-final-placement` 核验任务返回了未声明的顶层字段 `criteria_check`。服务端按严格的 JSON 结构化结果约定拒收，整条工作流终态为失败。第二箱缺测。 |

逐次负载与释放（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r20-box-01-verify-and-release.json -->和四个执行编号、失败任务与原因（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r20-box-01-outcome-analysis.json -->分别保留。服务端在 `platform/semantic/internal/agent/runtime/workflow_runtime.go` 中调用 `output_contract.go` 的 `validateTaskOutcome`，仅接受规定的结果类型、摘要和可选证据。保留这次原始失败，绝不重发已有物理动作或放宽字段校验。后续试次继续使用相同原句，单独验证第十九次暴露的释放传输风险。本箱仅支持负载读取专项，不计入正式轮数。

#### 第二十次完整归档和第二十一次释放预传试验

第二十次整轮核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r20-joined.json -->确认四个唯一执行编号、四步干扰、负载稳定窗口和采样率均有证据。首次模型引用与整条工作流未通过，连续双箱无法计分。场景释放后，客机正常关机超时，原有回收程序核对其为本次一次性快照后完成回收，终态记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r20-recovery.json -->保留了该情况。关机等待不计入搬运耗时。

第十九次第二箱的第 915 帧虽在请求后拍摄，但客机请求往返耗时 1,623.426 毫秒，宿主等待出帧和打包合计仅 238.301 毫秒，客机收帧至门控又用 40.096 毫秒。帧龄保守上界 1,521.604 毫秒，超过 1,500 毫秒，实际下发 0 次。往返时间包含连接、传输和调度，现有样本无法分别认定各自的占比。

第二十一次使用 `release-stage-v1`。镜像内相对第二十次仅变更 `managed_clearance_transport` 传输模块。每次释放先上传待执行的命令体，上传确认后在同一连接请求新的深度图，内核门控通过后凭命令标识提交，宿主再次检查帧龄。上传阶段不驱动物理夹爪。两次释放各有独立的调用编号，各自的第一条工具命令都以 `:tool:0` 结尾。因此按完整命令编号、场景、代次、机器人、取帧时间、执行编号和实际下发回执匹配，不能靠命令末位判断。原有超时、拒绝保持和禁止重发的规则不变。

在仓库根目录设置 `T=build/bench/D2-qual-carry-opt12-cycles-r21`，逐箱保存证据时先运行 `python3 scripts/bench/audit_jaw_transport.py "$T/box-01" --release --save`。核对 `ordered` 表示两次独立调用和帧序均正确，`physical_count` 表示实际收到的动作数，`partial` 表示只收到一次，`verified` 表示两次均按预传路径及时送达。第二箱换成 `box-02`。整轮释放后再运行 `python3 scripts/bench/audit_carry_windows.py "$T" --save`。对旧版三个箱次（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/release-stage-v1-unstaged-controls.json -->回放，新审计均未把未预传的请求记为通过，原有的开爪、闭爪与整轮结论未改变。

第二十一次启动核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/after-D2-qual-carry-opt12-cycles-r21-start.json -->确认仍为联合组、同一内核、一个虚拟处理器、4,096 兆二进制字节内存、硬件虚拟化和 3 秒求解预算。客机实装模块、抓取与放置技能校验一致。四类干扰已启动，原生浏览器初始读到 5 次场景快照、21 次状态和 1 份三维模型，无请求错误。首箱工作流 `wf-568c813e-78ee-4381-83bd-e736db583c9c` 已提交，前 500 个采样间隔实测每秒 24.872 个样本。首份计划未显式引用机器人。释放效果须等真实命令与轨迹核验后判定。

#### 第二十一次首箱验证了逐次预传和不稳定样本拦截

联合组 `release-stage-v1` 在第 2 个场景代次完成了四个动作与整个工作流。耗时 527.562 秒，双侧接触 6,265 个样本，最高抬升 316.579 毫米，持物 222.001 秒，双爪脱离后落稳 53.854 秒，最终水平误差 2.003 毫米。13,050 个轨迹样本的实际频率为 24.734 次每秒，无时钟跳变。首份计划未显式引用机器人，实际分配成功。工作流只有一项搬运任务及其四个子步骤，没有触发第二十次的附加核验，因此本次结果无法证明该结构化输出问题已解决。

首次负载确认共读 13 次，第 2、3 次左钩和第 5、9 次右钩的钩力降至零，对应夹紧力仍在 18 牛以上。系统拒绝这四次样本并重新累计连续时间。第 10 至 13 次连续合格，客机和传感器分别覆盖 137.845、138.406 毫秒，符合 120 毫秒要求，离超时尚余 782.279 毫秒。两次起升前传感器稳定 157.706、295.774 毫秒，两次抓持核验稳定 669.440、576.627 毫秒。6 次负载确认有 23 次实读、17 次连接复用，没有超时或重抓。内核完成全部 35 个对应周期，超预算 0 个，导入 52 个缓冲对象，加速授权和结束各 10,381 次。

| 释放动作序号 | 请求后深度帧号 | 客机帧龄上界（毫秒） | 宿主接收动作时帧龄（毫秒） | 绑定提交与物理下发 |
|---|---|---:|---:|---|
| 66 | 727 | 647.427 | 649.005 | 各 1 次 |
| 76 | 738 | 574.728 | 569.459 | 各 1 次 |

释放审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r21-box-01-release.json -->通过，两条独立命令在取帧前均已收到预传确认。第十九次被拒的旧记录保留，单箱新结果尚不足以估计超时率变化。逐次钩力、夹紧力与四个执行编号（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r21-box-01-outcome-analysis.json -->已归档。第二箱沿用当前客机与干扰，等待整轮核对。

#### 第二十一次连续双箱物理资格通过，首次引用两次未命中

第二箱工作流 `wf-f56aeb7c-c284-4eaf-9295-8de4671ad6d5` 使用原客机的第 3 个场景代次。四项动作与工作流均完成，耗时 530.962 秒。双侧接触 6,302 个样本，最高抬升 316.583 毫米，持物 223.545 秒，最终释放后落稳 58.163 秒，水平误差 1.720 毫米。实测 24.740 次每秒，13,137 个样本，无时钟跳变。

* 第二箱有 27 个负载周期，全部匹配内核计账，未超预算。各次读数均合格，最低钩力 4.23 牛，最低夹紧力 16.93 牛。起升前传感器稳定 185.709、258.965 毫秒，抓持核验稳定 550.260、621.205 毫秒。6 次负载确认共 14 次实读，8 次复用，超时 0 次。
* 两个独立释放调用使用第 769、780 帧，帧龄上界 569.850、668.820 毫秒。两次均有对应的预传确认、同帧提交和唯一物理回执。宿主实收时帧龄分别为 566.3、666.3 毫秒。缓冲导入 52 次，加速授权与完成均为 10,496 次。见第二箱传感器与执行编号（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r21-box-02-outcome-analysis.json -->和释放对账（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r21-box-02-release.json -->。

整轮审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r21-joined.json -->得到 8 个不同的执行编号，四类干扰覆盖八步和两箱切换。两箱平均每箱 529.262 秒、误差 1.861 毫米。无传输重试和传输错误。原有物理资格判据 `original_trial_pass` 为真。两箱首份计划都引用了箱与槽位，均未显式引用机器人，三类实体首次同时命中为 0/2。加入该要求的 `verified_with_load_trace` 为假，逐项核对只有 `first_plan` 未通过。保留模型结果，正式轮数不增加。场景和客机均已正常释放，下一步使用相同版本验证独立 Opt2。

#### 独立 Opt2 第五次和联合组第二十一次按同一版本启动

独立组 `D2-qual-carry-opt2-feedback-r5` 的启动核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/after-D2-qual-carry-opt2-feedback-r5-start.json -->确认与联合组使用相同的 `release-stage-v1`、内核文件摘要、原句摘要、两箱设置、虚拟处理器数量、内存、硬件虚拟化和求解预算。独立组从本组基础镜像生成，两个启动镜像摘要不同。客机内抓取与放置技能均已核对启用文件。

两组共同启用真实传感器缓冲导入、能力工作进程加速、相机源时间、视觉帧门控和反馈观测。联合组另启用 `ability-scheduler`（能力线程调度）与 `periodic-control-accounting`（逐周期控制任务计账）。比对镜像中的代码，独立组机械臂和负载模块使用普通反馈记录，联合组在反馈记录外增加调度、计账与调度模式恢复观察。独立组开局已注册线程和完成任务计数均为零，最终仍须核对每箱有真实反馈样本、调度任务记录为空且完成任务增量为零。只有启动标记不足以通过验收。

四类负载启动证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r5-pressure-bootstrap.json -->显示浏览器已取 4 次快照、14 次状态和一份场景模型，未出现请求错误。处理器、缓冲和后台规划干扰均已生效。首箱工作流 `wf-3375e113-41cc-4b8a-ad97-5077ccd2c0dc` 已启动，首份计划缺机器人显式引用。头 500 个间隔实测每秒 24.866 个轨迹样本，整箱结果待核验。

#### 独立 Opt2 第五次首箱在起升前被视觉门控拦截

`release-stage-v1` 的首箱工作流在 267.532 秒时停止。空手导航执行号 `rex-f17a1e54-be86-4fac-bb80-0ca61827bed5`，抓取执行号 `rex-e7186d45-8288-4c2c-9a9d-6aa9200d84d1`。后两步没有执行编号，第二箱缺测。轨迹有 6,636 个样本，每秒 24.800 个，无时钟跳变。双侧接触 1,015 个样本，最大高度变化 2.391 毫米，没有达到有效抬升，释放与落点误差缺测。

* 初次负载确认读了 5 次，前两次左钩未有效接触。最后 3 次连续通过，客机和传感器各覆盖 179.158、179.954 毫秒。第 80 号动作 `LiftHeldObject` 即持物起升，其两次预检均合格，最低钩力 8.12 牛、夹紧力 17.45 牛，两套时钟分别覆盖 287.944 和 170.338 毫秒。距 1.5 秒上限尚有 1,083.507 毫秒。
* 失败发生在预检之后。起升仍走最近一次已发布的深度帧。第 323 帧从采集到宿主响应已耗时 604.101 毫秒，客机请求往返 777.284 毫秒，收到响应到内核判定 335.400 毫秒，其中缓冲读取开始至深度校验完成 236.353 毫秒。按未舍入值相加得到帧龄保守上界 1,716.784 毫秒，超过 1,500 毫秒。这个上界计入整个往返时间，不代表确定的物理帧龄。内核正确拒绝，保持已确认，起升提交和物理下发均为零。
* 随后的抓持核验虽返回调用完成，9 个样本均缺左钩接触，连续合格时间为零，未获起升许可。独立组有 16 个真实反馈样本，调度任务完成数增量为零，缓冲导入 21 次，加速授权及结束各 5,421 次。首案没有显式机器人引用，未取得完整审批后证据。

实际时序（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r5-box-01-lift-timeline.json -->与负载和状态记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r5-box-01-outcome-analysis.json -->已保留。联合组第二十一次的四次起升也走相同旧路径，帧龄上界为 492.558 至 916.311 毫秒。一次拦截不足以认定两组差异由调度导致。下一项专项验证改为起升先预传命令，再采请求后的新深度并按同一命令提交。两组都需用新版本复测。

#### 独立 Opt2 第六次针对起升前的旧帧风险复测

第五次整轮归档（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r5-recovery.json -->确认第 80 号动作未下发。原场景已释放，正常关机超时后由既有程序核对一次性快照身份并回收客机。第六次单独登记为 `D2-qual-carry-opt2-feedback-r6`，无旧动作重发。

新版本 `lift-stage-v1` 只在两个客机模块中把持物起升接入现有路径。`managed_clearance_transport` 将起升计划按原命令编号预传，`managed_gate` 要求上传确认后请求新的深度帧，仍由内核按 1.5 秒门槛判断，宿主按同一命令和帧再次核对。预传不执行运动。改动针对从旧帧中累积的年龄以及新建连接开销，未调整钩力、夹紧力、稳定时长、求解预算、物理模型和负载。没有证据表明该改动可以消除全部排队等待。

在仓库根目录将 `T` 设为 `build/bench/D2-qual-carry-opt2-feedback-r6`。每箱保存后运行 `python3 scripts/bench/audit_jaw_transport.py "$T/box-01" --lift --save`，第二箱换为 `box-02`。新增 `lift_motion` 检查要求两次起升均匹配本箱抓取执行编号、预检完成早于预传、独立命令绑定请求后新帧、内核与宿主均准入且各有一次真实接收。保留开爪、闭爪与放箱各自的检查。旧版三个箱次的反例（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/lift-stage-v1-unstaged-controls.json -->均被识别为未使用预传，原有整轮结论不变。

客机核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/after-D2-qual-carry-opt2-feedback-r6-start.json -->确认与第五次的内核、原句、资源和求解配置相同，运行中的抓取、放置和取帧代码与新镜像一致。四类干扰已就绪（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r6-pressure-bootstrap.json -->，前 500 个轨迹间隔为每秒 24.863 次。首箱工作流 `wf-73cad1c9-1108-436e-9139-7a9acf45a1ea` 已提交，首份计划包含机器人、箱子与槽位三项显式引用，最终还要对照审批证据与实际执行。

#### 第六次首箱两次起升均已实发，首次负载确认超时后自动重抓

独立组 `lift-stage-v1` 首箱原句和首份计划引用均经核验。四步及工作流完成，耗时 748.737 秒。最大抬升 316.322 毫米，双侧接触 8,377 个样本，持物 281.959 秒。两条释放命令各实发一次，双爪脱离，落稳 81.736 秒，最终水平误差 1.547 毫米。轨迹共 18,480 个样本，实测每秒 24.680 次，无时钟跳变。独立组 35 个真实反馈周期，调度记录和计账增量均为零。内核缓冲导入 67 次，加速授权和结束各 14,701 次。

| 起升动作序号 | 客机与传感器连续合格时间（毫秒） | 请求后帧号 | 门控帧龄上界（毫秒） | 宿主实收帧龄（毫秒） |
|---|---|---:|---:|---:|
| 172 | 134.426、134.822 | 533 | 209.626 | 192.4 |
| 189 | 349.416、160.793 | 562 | 427.667 | 423.6 |

两次均在预检完成后预传，独立取帧、绑定提交、真实下发各一次。两次抓持核验的传感器连续稳定时间为 508.130 和 663.670 毫秒，均达到 500 毫秒。见起升逐命令对账（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r6-box-01-lift-motion.json -->和两套时钟复算（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r6-box-01-lift-bounds.json -->。用 `reviews` 下的 `read_lift_bounds_v1.py` 传入箱次目录即可复算。请求后帧已有宿主接收请求时间，可从往返时间中扣除有证据的等待出帧时间，同时保留时钟保护量。两帧的保护量分别为 2.083、4.062 毫秒。按原代码复算结果与内核记录一致。

本箱仍有一次明确的负载确认超时。第 70 号动作 9 次实读中第 1、3、4、6 次左钩力为零。第 7 至 9 次才连续合格，第 9 次在距截止 141.5 毫秒时开始，读取耗时 151.4 毫秒，最终超时 9.869 毫秒，确认时长记零。系统保持后重新开爪抓取，至第 158 号负载确认开始相隔 113.151 秒，未用第一次的过期结果起升。该间隔包含恢复和重抓，不能全部视为可节省时间。逐次采样及恢复序列（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r6-box-01-load-checks.json -->和四步与受力证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r6-box-01-outcome-analysis.json -->均保留。第二箱沿用同一客机和干扰。

#### 第六次独立 Opt2 满载原句连续双箱资格通过

整轮核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r6-joined.json -->中，物理资格和带负载证据的综合核验均通过。两个独立输入对应同一客机中的两个工作流、第 2 和第 3 个场景代次、8 个不同的执行编号。两份首案均正确引用机器人、箱子及槽位，实际分配一致。原生浏览器、处理器、缓冲占用及后台规划四类干扰覆盖每一步与跨箱切换。传输重试、传输错误均为零。

| 核验项 | 第一箱 | 第二箱 |
|---|---:|---:|
| 工作流端到端耗时（秒） | 748.737 | 634.869 |
| 双侧接触样本 | 8,377 | 8,134 |
| 最高抬升（毫米） | 316.322 | 316.534 |
| 持物时间（秒） | 281.959 | 286.810 |
| 释放后落稳时间（秒） | 81.736 | 81.656 |
| 水平落点误差（毫米） | 1.547 | 1.253 |
| 实测轨迹采样频率（次每秒） | 24.680 | 24.684 |
| 真实反馈周期数 / 调度计账数 | 35 / 0 | 31 / 0 |
| 负载确认实读次数 / 超时次数 | 21 / 1 | 19 / 0 |
| 起升实发次数 / 释放实发次数 | 2 / 2 | 2 / 2 |

第二箱工作流 `wf-f76423d1-54a6-4691-aa78-95571065c2b3` 首次确认的第 4 次采样左钩不合格，之后持续合格 133.638 毫秒，传感器时间跨度 164.882 毫秒，无需重抓。两次起升前的传感器连续稳定时间为 365.076、164.753 毫秒，两次抓持核验为 662.979、534.473 毫秒。起升深度帧 375 和 406 的帧龄上界分别为 681.754、323.690 毫秒，放箱释放帧 957 和 965 的上界分别为 171.319、515.759 毫秒，均逐命令验证且实发一次。导入 52 个缓冲对象，工作进程加速授权和结束各 12,381 次。见第二箱执行编号和受力记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r6-box-02-outcome-analysis.json -->及起升回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r6-box-02-lift-motion.json -->。

汇总（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r6-recovery.json -->得到平均每箱 691.803 秒和 1.400 毫米。这一对资格样本包含第一箱超时后的恢复代价，两箱用时均超过 10 分钟。单次成功不代表稳定达到速度目标。正式轮数未增加。原场景和客机均已正常释放。

#### 联合组第二十二次同版启动与携物急停测量准备

启动核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/after-D2-qual-carry-opt12-cycles-r22-start.json -->确认联合组第二十二次与独立组第六次使用同一 `lift-stage-v1`、内核、输入原句、求解时限和计算资源。客机传输及视觉门控模块、抓取和放置技能均核对成功。启用的机制列表新增能力线程调度和周期计账，两项仍要在真实任务中核验。背景干扰（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r22-pressure-bootstrap.json -->已生效，浏览器初始取得 4 次快照、13 次状态、1 份模型，无请求错误。初始 500 个采样间隔实测每秒 24.879 次。首箱工作流 `wf-447a8b59-b1fc-4f49-a74c-06c9bb06351a` 的首份计划引用了箱和槽位，缺机器人显式引用，保留未命中。

为后续 F1 携物途中急停准备距离计算回放（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/loaded-stop-v1-draft-replay.json -->。在原 Linux 和基础 StarryOS 各 10 条历史轨迹上，都能找到携物运动至保持的切换。用轨迹末点与旧版单次静止读数计算出的保持后位移，最大差值不足 0.001 毫米。旧版有后台与前台两处同时向同一轨迹写入采样，20 条记录中共检出 55 处单调时钟值未严格递增。这批回放仅用于核对公式，不能补入当前两组。后续实测拟统一由一个采样线程记录轨迹，同时报告发出中断至静止距离和首次测到保持至静止距离。当前急停方案仍为草稿，未对任何运行中的搬运发送急停。

#### 第二十二次联合组首箱实测完成，核对了 43 次真实周期计账

`lift-stage-v1` 的首箱在 532.735 秒内完成原句搬运。双侧接触 6,536 个样本，最高抬升 316.615 毫米，持物 232.609 秒，双爪脱离后落稳 62.300 秒，水平误差 1.162 毫米。共采集 13,157 个轨迹点，实际每秒 24.695 次，未发现时钟跳变。首份计划缺机器人显式引用，审批后实际分配成功。按设计记录首次引用未命中。

首次负载确认有 12 次实读，第 2、5、6、9 次左钩力为零，其中第 2 次右钩力也为零。最后 3 次连续合格才确认，距截止尚有 186.730 毫秒。首次起升前两次采样左钩力均为零，夹紧力仍有 19.28、19.26 牛。后 3 次连续合格才允许起升。两次起升前客机与传感器分别持续 236.888 与 296.741 毫秒、163.260 与 130.163 毫秒，均高于 120 毫秒。两次抓持核验的传感器跨度为 520.879、691.901 毫秒。没有超时重抓。

起升回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r22-box-01-lift-motion.json -->对应第 264、281 帧，帧龄上界 490.892、265.936 毫秒。释放使用第 729、737 帧，上界 171.086、696.526 毫秒。四次均预传成功、按新帧提交，物理接收各一次。内核导入 52 个缓冲对象，加速授权和结束各 10,519 次。全部 43 个真实负载反馈周期均按调用和线程匹配内核任务，超预算 0 个。该计数仅对应反馈采样，不充当独立的导航周期实验。见执行编号与逐次受力（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r22-box-01-outcome-analysis.json -->。

#### 同版满载原句连续双箱对照

两组配对明细（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/lift-stage-v1-pair-opt2-r6-opt12-r22.json -->核对了 `lift-stage-v1`、内核文件摘要、模型、原句、场景设置、资源、求解时限和四类负载。两组分别使用本组镜像，共有 16 个不同执行编号。独立组第六次与联合组第二十二次各完成一条连续双箱资格链，均通过跨箱干扰核验。资格样本不抵正式重复次数。

| 实测指标 | 独立 Opt2 | 联合 Opt1+Opt2 |
|---|---:|---:|
| 两箱终态完成 / 步骤完成 | 2/2，8/8 | 2/2，8/8 |
| 首案三类实体同时命中 | 2/2 | 0/2 |
| 起升实发 / 释放实发 | 4 / 4 | 4 / 4 |
| 真实反馈周期 / 内核计账周期 | 66 / 0 | 83 / 83 |
| 负载确认超时 / 重抓 | 1 / 1 | 0 / 0 |
| 每箱耗时（秒） | 748.737、634.869 | 532.735、513.644 |
| 平均耗时（秒） | 691.803 | 523.190 |
| 每箱水平误差（毫米） | 1.547、1.253 | 1.162、2.045 |
| 平均水平误差（毫米） | 1.400 | 1.604 |

本次联合组平均每箱少用 168.614 秒，约 24.37%，平均误差高 0.204 毫米。按轮询观察到的动作运行窗口计算，抓取平均从 262.573 秒缩短至 145.963 秒，放置从 174.651 秒缩短至 122.713 秒。携物导航则从 65.778 秒增加到 71.494 秒。这些窗口只覆盖能观测到运行态的区间，不能直接相加代替端到端耗时。独立组第一箱包含一次重抓，模型首案与各箱传感器波动也不同。样本量仅为每组一对，不能把时间差全部归给调度。

联合组第二箱有 6,301 个双侧接触样本，最高抬升 316.611 毫米，持物 221.468 秒，释放后落稳 62.085 秒，实际采样每秒 24.700 次。首次起升有三份不稳定读数被排除。两次起升最终连续稳定的客机与传感器时间分别为 131.855 与 145.374 毫秒、360.255 与 201.268 毫秒。两次抓持核验的传感器跨度为 692.284、515.679 毫秒。第 309、332 帧的起升及第 754、762 帧的释放均逐次核验通过，详见第二箱四步和受力证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r22-box-02-outcome-analysis.json -->。

内核计账（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r22-recovery.json -->还显示第二箱第 133 号负载确认中，线程 2582 的一个周期实际占用处理器 15.955 毫秒，超过 10 毫秒预算。该周期经过 118.833 毫秒，包含等待。记录出现 6 次恢复观察，模式由 1 经 2 恢复到 0，没有重发动作。此处是反馈周期的处理器预算超限，与负载确认的 1.5 秒总时限分别统计。联合组两个工作流都通过物理验收。两次首案均缺机器人显式引用，分配后执行成功，综合核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r22-joined.json -->仅首次引用项未通过，保留两次未命中。

#### F1 独立组第一次实跑，保持后滑行通过，发令至静止超出 5 毫米

将 `scripts/bench/native_loaded_stop.py` 接入 `measurement_queue.py` 和 `native_measurement.py`，同步为实际启动脚本 `run_camera_clock.py` 和 `prepare_formal_live.py` 增加 S5 的 F1 资格配置。使用同版客机，按设计单独测试固定四步中的携物中断，无额外满载干扰。先在场景中空手接近和抓取，确认箱体抬升超过 80 毫米且两侧接触，随后以原有每秒 0.05 米上限开始携物导航。当观测到在运动且底盘位移超过 5 毫米时，向本轮第三个执行编号发送一次停止请求。这里的触发位移只用于确认已经运动，另行测算中断后的两段距离。轨迹用同一采样线程写入，保持原对照的每秒 30 次目标。每次命令均保留意图、回执和执行编号。

独立组第一次原始结果（本机记录）<!-- build/bench/D2-qual-loadedstop-opt2-feedback-r1/measurement.json -->显示两个准备步骤完成，抬升峰值 316.681 毫米。携物导航 `rex-497f5129-dbf7-49b8-924b-9e14d8194309` 终态为 `stopped`，收到与执行号匹配的安全保持回执。实际每秒 29.442 次，未发现时钟跳变。67 个负载反馈样本无调度计账，缓冲导入 31 次，工作进程加速授权和完成各 3 次。中断后未见新增物理运动命令。保持及最终静止时均仍携物。

* 停止接口用 24.481 毫秒返回。发令后 166.856 毫秒仍采到未保持，208.505 毫秒首次采到保持。实际切换时刻落在这两份样本之间，接口返回不能直接视为已经停车。
* 设计稿 F1 明确列出的触发保持后滑行小于 5 毫米，本次首次保持采样到静止为 0.057 毫米，保持后的峰值偏移为 0.058 毫米，通过。
* 设计稿指标表同时关注中止指令发出至静止。沿用原严格对照，以发令前 2.459 毫秒的最近样本为参考，至静止位移为 5.686 毫米，超过 5 毫米。完整判定按严格条件保留失败。位移主要发生在首次测到保持之前，目前没有足够的分段时间戳区分服务端转发、客机接收和仿真响应各自的耗时。

独立组时间线与核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-loadedstop-opt2-feedback-r1-recovery.json -->已归档。可从仓库根目录执行 `python3 build/bench/D2-opt2-integration/ce-validation/reviews/read_loaded_stop_v1.py build/bench/D2-qual-loadedstop-opt2-feedback-r1` 复核。先保留相同条件采集联合组对照，再定位发令至保持前的长延迟。

#### 两组 F1 同规格第一次实测，发令后到保持生效前的位移是主要问题

两组第一对携物急停证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/loaded-stop-v1-pair-r1.json -->确认原始输入脚本摘要、内核、虚拟资源和每秒 30 次的采样目标相同。采样目标取自登记文件 `jobs` 的 `sample_hz`，实测频率取自 `measurement.json` 中同名字段。两者不可互换。

| 指标 | 独立 Opt2 | 联合 Opt1+Opt2 |
|---|---:|---:|
| 准备阶段实际最大抬升（毫米） | 316.681 | 316.861 |
| 真实负载周期数 / 调度计账数 | 67 / 0 | 67 / 67 |
| 携物段实测频率（次每秒） | 29.442 | 29.523 |
| 发令至接口返回（毫秒） | 24.481 | 48.761 |
| 发令至最后一次未保持采样（毫秒） | 166.856 | 295.087 |
| 发令至第一次保持采样（毫秒） | 208.505 | 314.143 |
| 首次采到保持至静止的位移（毫米） | 0.057 | 0.013 |
| 发令至静止的位移（毫米，最近发令前样本估算） | 5.686 | 8.581 |
| 安全保持与保持后小于 5 毫米 | 通过 | 通过 |
| 保留发令至静止小于 5 毫米的严格统计 | 未通过 | 未通过 |

联合组本轮执行记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-loadedstop-opt12-cycles-r1-recovery.json -->显示携物导航 `rex-701f6aed-f30e-4b20-ae19-c90301fb4cdf` 终态为 `stopped`，保持后连续 64 份样本均处于保持状态，峰值漂移 0.016 毫米。未发生掉箱。抓持核验有一个周期占用处理器 39.157 毫秒，保留这一预算超限。该周期在携物中断之前，当前没有证据将停车距离归因于它。两组均仅在中断前实际下发过一次该段导航命令，之后没有新增物理运动命令。

停止接口在 `platform/semantic/internal/robot/service.go` 的 `Stop` 中登记停止中状态并向执行代理发送 `execution.stop`。回执后，独立组再过 142.375 毫秒、联合组再过 246.326 毫秒都仍然采到未保持状态。下一轮要把停止指令转发、执行代理处理、能力框架处理和宿主实际保持分开计时，各时钟域内分别计算时间差。重点核对 `FollowRoute` 导航动作与保持操作的调用编号及物理回执，避免误把停止操作当成第二次导航。原速度、停止触发位移与两套距离统计全部保留。两组均已释放并归档，当前结果仅为资格测量。

#### 12 月 13 日 F1 携物急停分段计时，独立 Opt2 第二次

首轮只有接口响应和相邻轨迹点，无法定位机器人继续移动的原因。为此给 F1 单独建立 `stop-trace-v1` 镜像层。先重建未插桩的服务端和执行端，与原镜像内二进制逐字节比对，再给实际的服务端、Pilot（技能执行进程）、动作执行器、能力框架和设备接口记时。保留原镜像、原测量脚本及原两项判据。宿主记录同一命令在仿真器中的到达、加锁、物理调用和生效时刻。客机以服务端进入为零点，宿主以发令为零点，分别计时。通过执行、动作、能力调用和设备命令编号串联，不把两台系统的时钟直接相减。

独立组第二次分段记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-loadedstop-opt2-feedback-r2-stop-timing.json --> 的抓取、携物和保持通过，严格距离失败。抬升峰值 316.851 毫米，停止过程保持双侧接触。发令到静止 6.613 毫米，首次观测保持到静止 0.027 毫米。轨迹每秒约 29.65 帧，64 个负载反馈周期、零调度计账，加速授权及完成各 3 次，未发现发令后重新提交运动命令。场景和客机均已释放。仅资格试次。

- 宿主在 21.411 毫秒收到接口答复，在 173.222 毫秒进入设备停止处理，184.364 毫秒物理停止调用完成，落在最后一次未保持与首次保持采样的 172.524 到 203.643 毫秒之间。物理调用本身耗时 0.373 毫秒。
- 客机进入服务端后 6.894 毫秒发出停止指令。Pilot 保存技能停止状态耗时 47.695 毫秒，保存动作状态耗时 35.054 毫秒，能力框架保存状态耗时 41.617 毫秒。三段串行合计 124.366 毫秒。能力框架取锁仅 0.002 毫秒，设备调用前查状态用时 9.902 毫秒。优先检查三个持久化操作，同时保留停止意图落盘、执行归属校验和停止后回读。

#### 12 月 13 日 F1 联合组第二次与两组计时对照

联合组分段记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-loadedstop-opt12-cycles-r2-stop-timing.json --> 已核对执行编号、轨迹、双夹爪接触、负载及内核记录。抬升峰值 316.813 毫米，64 个反馈周期全部与内核任务匹配，无超预算。两组镜像内的计时模块、原求解器、内核、资源和判据相同，均已安全停止并释放，未重发运动命令。下表为同版两组对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/stop-trace-v1-pair-r2.json -->，各一次，仅用于定位。

| 组别 | 保存技能、动作、能力状态分别耗时（毫秒） | 三段合计（毫秒） | 发令至物理停（毫秒） | 发令至静止（毫米） | 保持后至静止（毫米） |
|---|---|---:|---:|---:|---:|
| Opt2 | 47.695、35.054、41.617 | 124.366 | 184.364 | 6.613 | 0.0265 |
| Opt1+Opt2 | 43.786、35.704、45.611 | 125.101 | 201.420 | 6.831 | 0.0014 |

两组分别在 21.411 和 21.457 毫秒收到受理答复。联合组物理停止调用仅用 0.452 毫秒。两组保持后的滑行均合格，发令到静止均超出 5 毫米。三次保存分别包含序列化、数据库执行及提交，这次只能测得各段总时长。下一次验证数据库写入方式能否降低这三段开销。

#### 12 月 13 日 F1 独立组第三次，验证预写日志

在独立镜像 `stop-wal-v1` 中只调整 Pilot 和能力框架的 SQLite（本地事务数据库）写入方式。WAL 是预写日志，更新先顺序追加到日志，避免每次事务反复创建和删除回滚日志。同步级别采用 FULL（完整同步，读取值 2）。保留三个状态的独立提交、原速、触发点、求解预算、停止协议和计时探针。使用原来两个数据库的连接读取实际模式，资格判定也要求收到两类完整同步回执。此变更仅接入 F1 验证镜像，尚未推广到其余任务。

第三次独立组分段记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-loadedstop-opt2-feedback-r3-stop-timing.json --> 读到 7 份能力进程回执和 1 份 Pilot 回执，均为 WAL 与 FULL。三次保存用时依次 37.836、9.608、33.287 毫秒，合计 80.731 毫秒，比第二次少 35.09%。发令到物理停由 184.364 降至 152.434 毫秒，本次设备状态预查耗时 22.376 毫秒。严格距离 5.944 毫米仍失败，保持后仅 0.011 毫米。双夹爪接触、抬升 316.856 毫米、连续保持与终态通过。64 个负载反馈周期，零调度计账，未重发运动命令。保留失败，先完成联合组同版对照，再判断剩余开销。单次差值不能外推为平均提速。

#### 12 月 13 日 F1 联合组第三次通过，两组同版结果仍有差异

联合组第三次计时（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-loadedstop-opt12-cycles-r3-stop-timing.json --> 的物理停止在发令后 99.959 毫秒生效。相邻的未保持和保持轨迹点位于 75.940、103.181 毫秒。期初二次批量核对模块时有一路没能确认，保留首读缺项后逐文件重读，全部摘要与镜像一致。两组都收齐数据库模式回执，执行编号贯穿服务端到宿主，实际速度上限和 5 毫米触发条件均未改变。

| 第三次资格实测 | 技能、动作、能力三次保存（毫秒） | 物理停（毫秒） | 发令至静止（毫米） | 保持至静止（毫米） | 内核计账 / 反馈周期 | 严格判定 |
|---|---|---:|---:|---:|---:|---|
| Opt2 | 37.836、9.608、33.287 | 152.434 | 5.944 | 0.011 | 0 / 64 | 失败 |
| Opt1+Opt2 | 25.966、7.982、7.608 | 99.959 | 2.107 | 0.033 | 71 / 71 | 通过 |

第三次同版两组对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/stop-wal-v1-pair-r3.json --> 中，联合组抬升 316.859 毫米，负载反馈任务无超预算，三段保存合计 41.556 毫秒，比第二次少 66.78%。两组均保持双侧接触、没有重发运动，场景和客机均已释放。两次设备预查分别用时 22.376、22.680 毫秒，能力保存耗时相差 25.679 毫秒。数据库提交耗时可能随试次变化，单对结果无法证明差异来自联合调度。下一步按原配置各复测一次，所有成功和失败都列入资格记录。

#### 12 月 13 日 F1 独立组第四次同配置复测

第四次独立组（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-loadedstop-opt2-feedback-r4-stop-timing.json --> 沿用第三次镜像。预写日志与完整同步均已核验。三次保存降至 58.548 毫秒，但服务端发出停止消息耗时 20.111 毫秒，宿主发令后 153.759 毫秒才进入停止处理，物理调用另排队 49.126 毫秒。停止回调在 209.384 毫秒返回。发令至静止 5.270 毫米，严格判定再次失败。保持至静止 0.019 毫米，抬升 316.915 毫米，双侧接触保持，63 个负载周期、零内核计账，无运动重发。

最后一个未保持快照在 209.632 毫秒收到，比停止回调结束晚 0.248 毫秒。`common.py` 的采样时间记在读取快照返回之后，不能据此精确还原快照生成时刻。记录单独标记了这一差异，不做时间平移或距离修正。物理队列等待期间底盘运动同时减缓，不能把墙钟时间乘以速度上限当作实测滑行距离。

#### 12 月 13 日 F1 第四次同版对照与停机前位移

联合组第四次（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-loadedstop-opt12-cycles-r4-stop-timing.json --> 发令到静止 3.890 毫米、保持后到静止 0.004 毫米，两项再次通过。抬升 316.707 毫米，双夹持保持，68 个反馈周期全部匹配内核计账，无超预算。保存技能、动作和能力状态共 53.421 毫秒，宿主收到请求后排队等待物理线程 1.482 毫秒，物理停止在发令后 136.977 毫秒完成。两组第四次均已释放，未重发运动。第四次同版对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/stop-wal-v1-pair-r4.json --> 保留两次独立组严格失败与联合组两次通过的前后关系。每组仅两次同版资格复测，不能用来计算正式成功率或推断调度的因果效果。

按原始轨迹与宿主入口对齐记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/stop-wal-admission-r2-r4.json -->，以发令前最后一个采样点为起点，计算底盘在水平面的位移。以下时间都是从发令起算的宿主单调时钟，第一列时间标记宿主进入停止处理，快照以接收时间为准。未插值，也未扣除通信时间。

| 组别与试次 | 进入宿主处理（毫秒） | 进入前最后一帧位移（毫米） | 进入后首帧位移（毫米） | 首次收到位移达到 5 毫米的快照（毫秒） |
|---|---:|---:|---:|---:|
| Opt2 第三次 | 147.391 | 5.607 | 5.956 | 124.894 |
| Opt2 第四次 | 153.759 | 4.171 | 5.163 | 162.176 |
| 联合组第三次 | 98.156 | 1.327 | 2.074 | 未达到 |
| 联合组第四次 | 133.191 | 3.704 | 3.891 | 未达到 |

独立组第三次在宿主处理前就已观测到越界，第四次在进入宿主处理后约 8.4 毫秒收到越界快照。该次 49.126 毫秒的物理队列等待只能解释部分延时。两组第四次状态保存耗时只差 5.127 毫秒。下一项应优先缩短命令到达宿主前的链路，并保留物理线程排队观测。设备接口的状态预查在四次试验中用时 16.245 至 24.143 毫秒，需先核实异常、终态和断连恢复语义，再试验能否将同一命令的校验与停止合并。

复核时可从仓库根目录运行 `python3 -B build/bench/D2-opt2-integration/ce-validation/reviews/audit_stop_admission.py`，按组别和试次读出状态预查、宿主入口、物理排队、前后两帧位移与首次越界时刻。原始文件在对应试次的 `loaded-stop/carry.jsonl`、`guest-stop-timing.json`、`host-stop-timing.jsonl` 和 `guest-stop-db.json`。启动沿用原生资格队列的 `loadedstop` 项，版本为 `stop-wal-v1`，组名为 `independent` 或 `joint`。登记前核实场景已释放、队列空闲和新编号未用，不能在尚未对账时重发。

#### 12 月 13 日 F1 第五次独立组，合并设备状态预查与停止

独立组第四次发令到宿主处理前还有一次查询设备命令状态的网络往返。检查发现宿主的停止处理本身也会在加锁后核对同一命令及其终态。新增 `stop-atomic-v1` 资格版本，使用 `scripts/bench/stage_atomic_stop.py` 修改本试次的设备接口和隔离仿真实例。记录已受理底盘命令的编号、机器人、命令类型和场景代际（场景重置后变化的编号），仅把回执用于识别命令。宿主在同一把锁内核验当前代际、命令代际、机器人、编号、类型及实时状态，随后才允许原有停止逻辑生效。已结束的命令仍返回原终态，未确认停止的命令不会当作成功。缺少对应底盘回执时沿用原查询路径。停止响应丢失后只能按原编号查询，禁止重放。仍须执行保持及状态回读。

隔离接口核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/stop-atomic-v1-contract.json --> 覆盖错配拒绝、命令不存在、终态、丢响应和冷启动等 16 项检查，不能计入实机链路试次。构建时因复用旧版二进制而缺少新版本上级目录，记录原因并创建独立目录，未重用已有试次。第五次启动复核了客机内五个相关文件、宿主接口及原求解器摘要，服务端、Pilot 及能力进程沿用第四次同组二进制与完整同步配置。

独立组第五次实测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-loadedstop-opt2-feedback-r5-stop-timing.json --> 首次同时通过两项距离判据。发令到静止 **3.326 毫米**，保持后到静止 **0.017 毫米**。设备接口从进入停止到提交只用 0.083 毫秒，未发状态预查。宿主在发令后 90.116 毫秒进入处理，94.133 毫秒完成锁内校验，物理线程排队 9.595 毫秒，104.137 毫秒实际停止。三次状态保存合计 56.598 毫秒。停止、运动与五段记录的身份一致，仅一次原运动提交。抬升 316.773 毫米，双侧接触保持，59 个负载反馈周期、零调度计账，动作未重发。客机与场景均已释放。不同试次的保存、网络和排队耗时均有变化，不能把全部差值归因于合并预查。

#### 12 月 13 日 F1 联合组第五次，急停受理延迟仍有波动

联合组第五次（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-loadedstop-opt12-cycles-r5-stop-timing.json --> 已实测锁内核验，设备停止只提交一次，未先查状态。抬升峰值 316.749 毫米、65 个反馈周期全部与内核计账匹配，无超预算。保持后滑行 0.002 毫米，安全保持通过，发令至静止 5.650 毫米，严格项失败，原始失败保留。两组第五次均已归档释放。

第五次两组计时对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/stop-atomic-v1-pair-r5.json --> 中，联合组从设备接口进入到提交仅 0.056 毫秒，三次状态保存合计 52.403 毫秒，物理队列等待 0.095 毫秒。更早的 Studio 请求却在发令后 135.674 毫秒才收到受理答复，停止调用在 208.590 毫秒生效。扣除服务端停止函数内部的 36.497 毫秒，往返还有约 99.177 毫秒位于函数之外。独立组相应差值约 19.373 毫秒。这里比较两个持续时间，只能定位到外部环节，无法区分建立连接、网关转发、调度、回程等具体开销。下一步在原生 Studio 接口上验证复用启动该执行的连接，并分别记录发送及收取响应的耗时。

#### 12 月 13 日 F1 第六次独立组，复用 Studio 原生控制连接

第五次的受理记录无法拆分网关外的等待，于是保留 `stop-atomic-v1` 镜像不变，给 F1 客户端增加可选的 `studio_session` 模式。实现位于 `scripts/bench/native_studio_session.py`。启动某项技能后保留其实际连接，收到对应执行编号的停止请求时，先确认连接仍然可用，再复用该连接发送一次停止请求。不额外预热，不提前停止，不更换接口、认证、超时、速度或计时起点。连接已关闭时可在发送前另建连接，此时不算复用成功。一旦开始发送就不自动重试。记录端口、连接序号、执行编号与时间，不记录请求头或请求正文。原测量脚本和距离判据未变。

独立组第六次（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-loadedstop-opt2-feedback-r6-stop-timing.json --> 经同连接复核，发令后 0.150 毫秒发送完毕，29.230 毫秒读到答复头，29.348 毫秒收到完整受理结果。物理停止在 140.507 毫秒生效，发令至静止 3.598 毫米，保持后 0.002 毫米，均通过。抬升 316.939 毫米，双侧接触保持，69 个反馈周期、零调度计账，未发生物理重发。能力进程此次取锁等待 43.699 毫秒，三次状态保存合计 43.768 毫秒，等待仍有波动。对照第五次，独立组受理时间并未缩短，连接复用只能证明路径已使用。

#### 12 月 13 日 F1 第六次同版两组均通过资格验证

第六次配对结果（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/stop-studio-v1-pair-r6.json --> 对齐了原始测量脚本摘要、两组各自第五次的镜像、每组 1 个虚拟处理器、4096 MiB 内存、3 秒原始求解预算及真实内核反馈。两组都复用了原生 Studio 启动第三个动作时的连接，逐项核对执行编号、连接序号和端口，均未重发运动命令。

| 组别 | 收到受理答复（毫秒） | 物理停止生效（毫秒） | 保持后滑行（毫米） | 发令至静止（毫米） | 负载反馈周期 / 匹配内核任务 |
|---|---:|---:|---:|---:|---:|
| Opt2 | 29.348 | 140.507 | 0.002 | 3.598 | 69 / 0 |
| Opt1+Opt2 | 23.133 | 120.198 | 0.022 | 4.313 | 68 / 68 |

联合组第六次（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-loadedstop-opt12-cycles-r6-stop-timing.json --> 实测抬升 316.839 毫米，停止后仍双侧接触，68 个反馈周期无超预算。物理队列等待 18.308 毫秒。两组加速授权和完成数分别为 4 对 4、3 对 3。两组均在携物中途按要求停止，释放指试次结束后归还仿真场景与客机，未把急停当作正常放箱。第六次是首个同时满足两种距离判据的同版配对。各只有一次，不计入正式轮数，也无法证明所有负载下的停止成功率。

复核时，从仓库根目录运行 `python3 -B build/bench/D2-opt2-integration/ce-validation/reviews/audit_stop_session_v1.py D2-qual-loadedstop-opt12-cycles-r6`，独立组目录为 `D2-qual-loadedstop-opt2-feedback-r6`。新试次在原生测量队列选择 `loadedstop` 和 `stop-atomic-v1`，设置 `studio_session=True`，使用未占用编号。复用只适用于本机原生 Studio 接口的同一条已确认连接。

#### 12 月 13 日 F2 独立组第一次，抓取恢复成功，证据核验失败

F2 测试抓取进行中 Pilot（机器人执行代理）断线后的恢复。以满载原句资格版本 `lift-stage-v1` 为基础，在 `pilot-drop-v1` 独立镜像中仅改变 Pilot 与原生 Studio 的连接路径。沿用原专项的本机回环中继，只转发本试次的 Pilot 长连接。核实执行处于运行中、工作流和抓取子任务绑定正确后断开一次。整箱由真实 DeepSeek Flash 原句驱动，空闲背景，不注入其他干扰。启动前核验工具误读了 F1 的专用摘要字段，修正后按 F2 实际脚本和客机文件核对，未重复下达搬运。

第一次实测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-pilotdrop-opt2-feedback-r1-f2.json --> 的连接号从 1 变成 2，约 1.232 秒恢复在线。断开后 58.118 秒观测到原抓取执行完成，同一请求键仅一条执行记录，24 条运动命令无重复。地图检查点是场景中箱体状态的已保存版本。实际检查点前、后最近两帧相距 0.772、30.788 毫秒，箱体三维位置误差为 0、0.0052 毫米，两帧均双侧接触且抬升超过 80 毫米。首份计划引用完整，四个执行均完成，15 次模型调用，整箱 211.421 秒，抬升峰值 316.713 毫米，最终水平误差 1.880 毫米。两次抓取稳定窗口 509.920、533.056 毫秒。88 个反馈周期、零调度计账，加速授权及完成均为 4 次。场景与客机已释放。

两项核验失败（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-pilotdrop-opt2-feedback-r1-root-cause.json --> 均保留。21 条视觉回执有 1 条无法与服务端动作事件匹配。代码显示断线期间发送事件会返回错误，调用方丢弃了错误，重新注册没有补传这些事件。原始记录不能证明缺失事件的确切发送时刻。另有 13 次起升状态读取全部属于重置后的第 2 代场景，核验却取了重置前的第 1 代作比较。下一版应保留重置前计数，按已验证的实际执行代际检查每一帧，并只补发可以确认从未送出的动作事件。原试次不追认通过。

#### 12 月 13 日 F2 独立组第二次，补传未发送的事件并修复代际核验

`platform/guest/patches/pilot/offline-actions.opt-in.patch` 为本次专用 Pilot 增加临时队列。只记录在没有连接时产生、且动作编号和能力调用编号完整的开始或终态通知。建立新连接后先注册，再按原顺序发送，首次尝试写入之前就从队列取出。已经尝试写入而结果未知的消息不再发送。队列不含可执行命令，断线时不重新发起动作。队列上限为 256 条，不覆盖进程退出后的恢复或无限期断线。`scripts/bench/stage_pilot_reports.py` 校验原始二进制与镜像一致后才生成 `pilot-drop-v2` 试验层。保留原场景、内核和三秒求解预算。

`scripts/bench/native_design_prompt_idle.py` 单独保存重置前的计数及代际，并检查本次完整轨迹属于同一场景、代际刚好增加一次，再让起升与工具载荷审计使用该执行代际。原新鲜度、稳定窗口和接触判据保持不变。

第二次独立组实测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-pilotdrop-opt2-feedback-r2-f2.json --> 通过。实际断线后 1.376 秒恢复在线，原抓取执行继续完成，同一请求仅一条记录。补传了采集彩色与深度图像、物体定位两个动作的开始和结束事件，各在服务端出现一次。21 条视觉回执全部与实际调用匹配。检查点前后两帧误差分别为 0.0013、0.0042 毫米，采样时间差为 8.671、23.914 毫秒。首份计划引用完整，12 次模型调用，四个执行编号、24 条运动命令均无重复。整箱耗时 199.131 秒，抬升 316.803 毫米，放箱后水平误差 1.695 毫米。两次稳定验证为 521.022、505.288 毫秒。88 个反馈周期零调度计账，加载 52 个缓冲对象，加速授权及完成各 4 次。该次归档并释放，未计入正式轮数。

#### 12 月 13 日 F2 联合组与独立组同版资格通过

联合组第一次（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-pilotdrop-opt12-cycles-r1-f2.json --> 中，抓取执行期间主动断开唯一的 Pilot 长连接。连接号由 1 变成 2，恢复后原抓取编号继续运行，断开后 62.303 秒观测到完成。彩色与深度图像采集动作的开始、结束通知各补传一次，在服务端各查到一条。原请求在抓取终态和完整搬运结束后均只有一条执行记录，地图检查点前后两帧均为双侧接触，距离采集时间分别为 11.742、32.119 毫秒。两次抓取稳定时长为 522.248、503.498 毫秒。

配对核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/pilot-drop-v2-pair-opt2-r2-opt12-r1.json --> 采用同一句设计原文、同版 Pilot 与服务端、同一内核和求解器、相同的单虚拟处理器和 4096 MiB 内存。四步执行编号共 8 个，互不重复。两组均核对了首份计划的机器人、对象和目标位引用，均完成实际接触、抬升、携物导航和释放。每组 24 条实际运动命令，21 条视觉回执均与调用匹配，4 次加速授权全部完成。

| F2 资格组别 | 重连用时（秒） | 检查点最大三维误差（毫米） | 整箱用时（秒） | 抬升峰值（毫米） | 落点水平误差（毫米） | 反馈周期 / 内核匹配 |
|---|---:|---:|---:|---:|---:|---:|
| Opt2 第二次 | 1.376 | 0.0042 | 199.131 | 316.803 | 1.695 | 88 / 0 |
| Opt1+Opt2 第一次 | 1.283 | 0.0072 | 216.305 | 316.821 | 1.524 | 84 / 84 |

联合组反馈周期没有内核预算超限，仍有 2 个带释放时刻的样本从释放到结束超过 20 毫秒。两项指标口径不同。本对仅证明一次连接中断下的整链资格，不能代替每组至少 10 次正式试次。F1 和 F2 分别使用自己的故障验证版本，尚未在同一次试验中叠加两类故障。

复现实验时，在已持有场景锁且空闲的原生测量队列中使用 `pilotdrop`、`pilot-drop-v2` 和 `mss=True`，指定 `independent` 或 `joint` 及新编号。MSS 指网络传输的最大报文段长度，这里沿用原句工作流的 1200 字节配置。中继只监听回环地址，试次结束时随启动进程关闭。客机启动后核对 `verify_pilot_drop_guest_v2.py`，预热完成后核对 `attest_pilot_drop_v4.py`。从仓库根目录运行 `python3 -B build/bench/D2-opt2-integration/ce-validation/reviews/audit_pilot_drop_v2.py D2-qual-pilotdrop-opt12-cycles-r1` 复核已归档试次。独立组目录为 `D2-qual-pilotdrop-opt2-feedback-r2`。审计用 `audit_carry_windows.py` 的周期核验函数结合单箱轨迹、夹爪与负载审计，未将本次空闲背景登记成满载双箱。

#### 12 月 13 日 Exp-D 后台缓冲准入修复与独立 Opt2 首测

设计稿第 180–189 行要求在标准四步搬运 S2 上叠加 S4 的缓冲、后台规划、四线程计算与 Studio 浏览器干扰。CM 只关闭过载时对 BE（后台低关键任务）新缓冲的拒收。原内核把创建和导入两条路径的全部类别放行，连 AI（推理类）也能绕过限制。现将 `buffer/pool.rs` 的例外限定为第 3 类，保留分级配额和单申请者配额。新内核 `6fc631b22fbe` 由原单核构建流程生成，已撤销临时交换空间。两组仍分别用原 `lift-stage-v1` 用户镜像，虚拟机 1 核、4096 MiB（每 MiB 为 1,048,576 字节），原版求解时限 3 秒。原镜像与旧内核均已保留。

独立 Opt2 的 CM 第一次记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r1-review.json --> 属于资格试次。预热记录沿用默认空闲字段，实际调用为固定四步，未用语言模型。预热后开关由零改为 2，搬运前后均回读到 2。四类干扰已启动，流程仅到第二步。导航 45.021 秒，抓取 130.096 秒，合计测量 175.329 秒。轨迹 4,348 帧，平均 24.79 赫兹，未见时钟跳变。初次验载两次成功，间隔 237 毫秒。约 4.914 秒后，起升复核的 10 次读数中第 2、4、6、8、10 次左钩均为 0 牛顿，左夹紧力仍为 15.06–17.64 牛顿。未取得 1.5 秒内连续 120 毫秒稳定承载的证据，按原条件拦截并保持。最大抬升 2.77 毫米，未释放，无有效落点。原失败与执行编号已保留，客机和场景已释放。

搬运期间独立组零调度计账、零过载切换。7,296 次拒收来自单申请者配额。AI 规划 2 次均在截止期内，缺高关键样本，不能推断正式成功率。另在同一客机、搬运窗口结束后，用单独线程执行一次超预算和八次预算内作业。过载时创建及导入均拒绝推理类并允许后台类，超限申请仍被拒绝。四次正常作业后进入恢复态，再四次回到正常态，内核报告恢复耗时 40.98 毫秒，开关已清零。该专项只验证修复后的准入逻辑，不能证明搬运中发生过载或网页已恢复。下一步核对左钩接触、夹紧、实际采样间隔与动作顺序，保留原安全阈值重测。同版空闲对照、联合组及其余消融未验收。

#### 12 月 13 日独立 Opt2 的 CM 复测，起升读取变快，仍未取得及时的连续承载

第一次复核的首读耗时 349.94 毫秒。为缩短同一时限内每次读取耗时，`state-wire-v1` 只为验载和起升预检所用的实时状态响应开启 gzip 无损压缩。客机逐次解压并用 SHA-256（内容摘要）和字节数核对，再交给原解码和判定流程。未提前读取或缓存状态，维持每次采样后的等待、承载和超时要求。两组从各自封存镜像派生，保留同一个修复后的内核。预热配置另记计划负载与开关，实际开关仍从内核回读。

第二次试次记录与逐侧受力（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r2-review.json -->显示，起升 16 次状态读取共从 65,935 字节压到 26,828 字节，全部摘要一致。首读 96.14 毫秒，读取中位数由前次的 104.23 降到 62.21 毫秒。这是两次试跑观察值。总流程 181.568 秒，仍在第二步失败。初次验载已稳定 191.26 毫秒，4.298 秒后复核期间仍发生左钩 5 次、右钩 2 次失去接触。两侧最低夹紧力分别为 16.70 与 17.89 牛顿。最后两个合格读数跨越客机 121.99 毫秒、传感器 132.78 毫秒，但返回时已超时 81.21 毫秒。系统正确拦截起升并保持。轨迹共 4,505 帧，无时钟异常，最大抬升 1.53 毫米，未释放，无有效落点。搬运中零调度计账、零过载，事后独立过载专项再次通过。夹紧力持续存在时钩部支撑仍反复中断，后续须核对双侧靠近姿态、闭合先后和实际载荷。不得忽略零力样本或采纳迟到读数。

#### 12 月 13 日同版 CM 空闲四步对照通过

将独立 Opt2 的 `state-wire-v1` 原生客机按同一启动条件、内核、开关 2、种子 7、物理参数与求解预算重建，只去掉四类背景压力，单独登记为空闲对照。为此在原测量队列增加 `idle_control=True`，单独核对无背景任务。后续满载可通过 `idle_reference` 绑定已释放且通过审核的同组、同镜像和同开关对照。后台规划采用的两个坐标与原配置一致。

空闲对照 r3（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r3-review.json -->的四个独立执行号均已完成。空手导航 11.782 秒、抓取 57.961 秒、携物导航 41.363 秒、放置 59.452 秒，全程 170.673 秒。4,190 帧中 2,248 帧双侧接触，最大抬升 316.80 毫米，双侧离开，落点误差 1.673 毫米。轨迹平均 24.54 赫兹，无时钟异常。79 条承载采样均合格，两次起升的设备状态跨度 127.44 与 154.18 毫秒，两次抓取确认分别为 502.78 与 505.78 毫秒，独立组零调度计账。三个推理作业和一个高关键作业均按期。事后独立过载专项通过。

同版满载 r2 与空闲 r3 的起升读取中位数为 62.21 与 9.53 毫秒，两侧闭合命令送达宿主的时间差为 16.27 与 1.12 毫秒。第一轮满载送达差仅 0.36 毫秒也曾脱钩，故尚不能把送达差认定为唯一原因。三次均选取相同的双侧候选。该空闲对照不能计为满载通过，须用 r3 的对照配置做整链复测。

#### 12 月 13 日独立 Opt2 的 CM 同版满载四步首次通过

满载 r4 的执行号、逐次受力与内核读数（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r4-review.json -->和同版配对审核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/pair-D2-qual-mixed-opt2-feedback-r3-D2-qual-mixed-opt2-feedback-r4.json -->均已归档。两次使用同一虚拟磁盘、内核、运行时、单核、4096 MiB 内存与 3 秒原版求解预算。都通过四步直接技能调用。未经过自然语言输入，未计正式轮数。

| 同版 CM 资格 | 空手导航（秒） | 抓取（秒） | 携物导航（秒） | 放置（秒） | 总用时（秒） | 最大抬升（毫米） | 落点误差（毫米） |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 空闲 r3 | 11.782 | 57.961 | 41.363 | 59.452 | 170.673 | 316.80 | 1.673 |
| 四类干扰 r4 | 43.456 | 228.314 | 86.103 | 200.890 | 559.611 | 316.52 | 1.178 |

满载总用时约为空闲的 3.28 倍。抓取和放置合计增加 311.79 秒，约占额外时间的 80%。满载四步共 4 个不同执行号，宿主接收 24 条物理命令。轨迹 13,818 帧，平均 24.69 赫兹，无时钟异常，双侧接触 7,709 帧。抬升后双侧接触约 269.52 秒，释放后观察到约 68.66 秒稳定状态。28 个负载样本全部合格，左右钩力最低 9.605 与 3.974 牛顿，夹紧力最低 17.28 与 18.28 牛顿。两次起升复核的设备状态跨度为 200.2 与 151.5 毫秒，两次抓取确认分别达到 564.3 与 809.6 毫秒。闭合命令到达间隔 4.08 毫秒，顺序与前两次失败不同。单对试次无法确定闭合顺序与失去接触之间的因果关系，也无法证明稳定性已解决。

四项压力在每步共同覆盖。后台保持 2 MiB 缓冲，执行 10,002 个规划作业，四个计算线程在动作窗口累计占用至少 262.20 秒处理器时间。原生 Studio 记录 282 次快照、1,127 次状态查询、25 个完整三维模型和 2 个中止请求，浏览器审计通过。四个前台作业均有超过更早排队后台作业的证据。3 个推理作业与 1 个高关键作业按期完成。独立组 28 个反馈周期均未注册调度，18 个具有明确释放时间的样本均超过 20 毫秒，最长 356.00 毫秒。

**结论边界**　独立组满载搬运流程通过，运输期间未进入过载态。后台压力窗口内有 21,380 次拒收，覆盖准备与清理的较宽内核窗口有 21,845 次单申请者配额拒收，模式拒收为零。搬运后的过载诊断用时 38.03 毫秒恢复。尚不能据此认定 CM 有效改善满载性能、达到正式统计指标或证明过载后网页恢复。r1、r2 仍是实测失败。下一步按同版本和开关验证联合组。

**复核入口**　测量控制器持有场景锁且上轮已释放时，在仓库根目录用 `PYTHONPATH=scripts/bench python3` 导入 `measurement_queue.enqueue`。工作目录取 `Path("build/bench/D2-opt2-integration").resolve()`，以 `enqueue(work, "mixed", "state-wire-v1", "joint", index, policy="cm", idle_control=True)` 登记联合组空闲对照，`index` 取该组未使用的编号。对照归档、审核通过后另取新编号，去掉 `idle_control=True` 并加上 `idle_reference="已通过的同组空闲试次目录名"`，以相同策略运行满载。独立组选 `independent`。已启动的试次保持原进程。归档后运行 `python3 scripts/bench/audit_exp_d_fixed.py build/bench/试次目录名`，读取 `fixed-window` 内逐次承载、起升、反馈、轨迹和截止期记录，核对 `transport-mechanisms.json`、`policy-diagnostic.json` 与满载的 `s4-overlap.json`。前两者分别记录搬运窗口与独立事后专项。

#### 12 月 13 日联合组 CM 空闲对照与周期审计修复

联合组空闲 r1（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r1-review.json -->沿用 `state-wire-v1` 的联合组镜像、同一内核与 CM 开关 2。按顺序完成 4 个不同执行号，空手导航 14.962 秒，抓取 67.325 秒，携物导航 42.623 秒，放置 65.397 秒，全程 190.399 秒。4,680 帧中 2,512 帧双侧接触，采样 24.57 赫兹，时钟连续。最大抬升 316.70 毫米，释放完成，落点误差 1.863 毫米。92 个承载样本有 5 个未达到要求，连续计时重新累计。两次起升的传感器状态跨度为 126.7、150.3 毫秒，两次抓取确认达到 523.4、503.9 毫秒。均在原时限内。

原始周期审计报错（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r1-initial-period-error.json -->显示，汇总程序向固定四步索取了只在自然语言连续搬运写入的 `executed_periods_verified` 字段。保留原回执，在 `audit_carry_windows.py` 与 `audit_exp_d_fixed.py` 中为固定四步单独按实际执行号、能力调用、进程、线程、任务周期、释放与采样时间、内核处理器计账逐条核验。自然语言验收条件未变。重读原始试次的 92 个周期与 92 次内核作业一一匹配，52 次线程注册均已注销，过预算和拒绝注册均为零。82 个有显式释放时刻的样本中有 2 个超过 20 毫秒，最慢 21.44 毫秒。在内存副本上分别错置执行号、线程号、释放时间或删除一条回执，均被拒绝。事后单独过载测试 34.28 毫秒恢复。该轮仅作同版空闲配对，下一轮用四类压力复核联合组。

#### 12 月 13 日联合组 CM 首次满载起升被拦截

联合组满载 r2 及 17 次起升复核时序（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r2-review.json -->显示，空手导航 42.337 秒，抓取 112.536 秒，总计 155.074 秒后保持。仅生成两个执行号。3,849 帧中有 396 帧出现双侧接触，最大抬升 2.90 毫米，未释放，无有效落点。19 个反馈周期与 19 次内核作业逐条匹配，未出现过预算或过载切换。两个规划作业均按期。事后过载专项独立通过，恢复耗时 39.62 毫秒。

首次验载的两次状态相隔 125.0 毫秒，4.286 秒后复核起升时，左右夹紧力最低仍有 18.59 和 15.69 牛顿。17 个样本中，左钩力 3 次、右钩力 4 次低于要求。前两读虽然在客机相隔约 136 毫秒，传感器时间仅相隔 69.52 毫秒。两种时钟都满足的最长连续区间只有 87.24 毫秒。最后一读迟到 17.95 毫秒，即使提前这 18 毫秒，仍没有连续 120 毫秒的承载。保持命令已成功，未重发起升。两侧闭合命令送达差为 3.14 毫秒，需继续核对实际夹爪接触和命令生效时序。

#### 12 月 13 日双侧闭合在同一仿真步开始，联合组 CM 空闲回归通过

针对满载抓取时两侧钩力交替中断，核对了独立组与联合组既有试次。双侧闭合先后到达，既有记录只能证明宿主接收时间，无法确认物理执行是否在同一步开始。为单独排查这个因素，新增可选的 `paired_close=True`。在仿真宿主的命令接收层，同一场景、代次、机器人及能力调用中已预提交的两个不同夹爪，各自取得图像许可和一次性提交授权后，才在原有命令锁内一起登记。等待时不占场景锁。写入前后复核原图像时限，一方拒绝时在物理推进前撤回本次新增的登记。单侧恢复仍走原流程。未改变动力学、物理推进、求解器、目标位姿、力限或传感数据。检查了两侧成功、第二侧失败、图像过期、单侧调用四种局部情形。集成脚本为 `stage_paired_close.py` 和 `exp_d_paired_close.py`，挂接在每次新建的运行时副本，接收层有变化的试次单独配对。

联合 CM 新空闲对照 r3（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r3-review.json -->记录两次闭合到达差 0.428 毫秒，仿真器记录两侧实际启动时间均为 47.837 秒。四步完成，耗时 186.002 秒，最大抬升 316.73 毫米，释放后误差 2.138 毫米。4,582 帧无时钟跳变。80 个反馈周期全部匹配到内核作业，未过载。3 个起升复核样本仍未达标，重新累计后两次起升的传感器有效跨度分别为 126.0 和 129.3 毫秒，抓取确认分别为 509.2 和 521.3 毫秒。此结果证明闭合起点可同步，仍需满载回归，暂不能把脱钩归因于先后次序。

#### 12 月 13 日联合 CM 同步闭合的满载四步资格通过

联合组满载 r4（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r4-review.json -->与同版空闲 r3 配对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/pair-D2-qual-mixed-opt12-cycles-r3-D2-qual-mixed-opt12-cycles-r4.json -->已完成。接收层记录双侧请求到达相隔 596.17 毫秒，分别绑定第 217、218 帧。第二侧到达时两帧年龄约 1,160.14 和 579.33 毫秒，均在 1.5 秒内。两次独立授权、一次性提交、宿主实际启动及最终终态已对账。两侧闭合都从仿真时刻 148.954 秒开始。原物理后端及场景执行程序的文件摘要与失败试次一致。

| 联合 CM 同步闭合资格 | 空手导航（秒） | 抓取（秒） | 携物导航（秒） | 放置（秒） | 总用时（秒） | 落点误差（毫米） |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 空闲 r3 | 11.935 | 69.027 | 42.444 | 62.482 | 186.002 | 2.138 |
| 满载 r4 | 44.323 | 161.781 | 85.259 | 144.390 | 436.498 | 1.586 |

满载耗时为空闲的 2.35 倍。四个执行号完成，24 条宿主物理命令。10,769 个轨迹样本中 5,614 个双侧接触，采样频率 24.67 赫兹，未发现时钟跳变。最大抬升 316.65 毫米，抬升后双侧接触 192.10 秒，释放后观察到 64.35 秒稳定状态。34 个承载读数中有两次单侧钩力为零，夹紧力最低分别为 17.99 和 16.88 牛顿。两次起升前重新确认的传感器时间跨度为 178.8 和 164.1 毫秒，两次抓取复核分别为 551.5 与 725.5 毫秒。同步消除了本轮的启动先后差，仍能观察到接触中断，不能单凭本次通过认定故障已根除。

四项压力逐步交叠审核通过。后台持有 2 MiB 缓冲，规划作业 7,878 个，4 个干扰计算线程在动作窗口内累计使用至少 199.75 秒处理器时间。原生 Studio 有 222 次快照、869 次状态查询、19 个完整三维模型和两次中止。内核授予并完成 7,882 个作业，四个前台任务均有优先于先入队后台任务的证据。三个推理作业和一个高关键作业均按期完成。

全部 34 个反馈周期均有内核处理器计账，零过预算。24 个带明确释放时刻的样本中，18 个响应超过 20 毫秒，最慢 500.11 毫秒。响应包含等待时间，不能据此推定处理器预算被耗尽。搬运中未进入过载态，动作窗口内 16,649 次拒收与较宽计数窗口的 17,107 次单申请者配额拒收需分开报告。事后独立过载测试 35.85 毫秒恢复。此轮仍是固定四步资格，未增加正式分母。独立组旧版与该轮的闭合实现有差异，须补同版本后才可做组间配对。

#### 12 月 13 日独立组 CM 补同版空闲对照

独立组同步闭合 r5（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r5-review.json -->已完成空闲四步，正式分母不变。两次授权送达相差 0.778 毫秒，物理执行均始于 43.518 秒。四步共 173.690 秒，最大抬升 316.86 毫米，释放后偏差 1.811 毫米。4,260 帧中双侧接触 2,300 帧，时钟连续。89 个反馈样本中 6 个未通过，均重新计时。两次起升前设备状态跨度为 143.2 和 141.3 毫秒，两次抓取验证为 528.3 和 516.1 毫秒。独立组无调度注册，零内核周期计账。事后独立过载诊断 34.33 毫秒恢复。下一轮用该试次匹配独立组满载，运行参数同联合组，单独启动新客机。

#### 12 月 13 日独立组同步 CM 满载 r6 在首次验载停下

独立组 r6 的双侧力和启动记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r6-review.json -->与联合组 r4 使用同版本接收层。双侧闭合请求到达相隔 132.93 毫秒，物理生效时间同为 174.910 秒。首段导航完成，耗时 42.957 秒。抓取执行 132.896 秒后保持，整轮截至停止耗时 176.125 秒。本次独立试次采到 4,368 帧，双侧接触 347 帧，平均 24.79 赫兹，时钟连续。最大抬升 3.00 毫米，未发起升或释放命令，不计落点。

`VerifyToolLoad` 的成功状态仅表示观测动作返回。10 个实际状态中仅第 1、6、10 次双侧达标。左侧 3 次、右侧 4 次失去钩部接触。两侧夹紧力最低分别为 18.25 和 17.51 牛顿。首读 291.99 毫秒，中位数 100.47 毫秒，末读超过时限 85.79 毫秒。即便末读能按时返回，之前仍无连续合格区间。保持动作均已确认。独立组零调度作业，运输中零过载，事后专项在 35.46 毫秒恢复。

**这次失败排除了双侧启动不同步作为全部原因。** 现有记录只反映客机读到的离散力值，无法判断两次读数之间的支撑状态。下一步需要按实际物理步记录夹爪预紧目标、接触和受力变化，关联客机验载时刻。先定位支撑中断发生在就位、保持还是取样环节，保留原始失败、物理模型、门槛与超时。旧版独立满载 r4 与新版联合满载 r4 均有通过记录，接收层版本不同，不能作为同版性能对比。

#### 12 月 13 日独立组 CM 满载 r7 的物理步与客机验载对时

CM 是 Exp-D 中仅关闭过载期间拒收后台新缓冲的消融配置，常规配额仍生效。本轮在独立 Opt2 组保留 state-wire-v1（无损状态传输）与双侧同一步启动。仅在本轮的仿真副本加入只读记录器，按 1 毫秒物理步保存夹爪目标、夹紧力、钩力和箱体位姿，再用原始状态时间戳把客机判定对应到 4 毫秒的传感器刷新。记录了首次接触附近 100 秒内的 100000 步。25000 次刷新与对应物理步的接触和力全部吻合。记录器自身累计开销约 9.44 秒。四类干扰及窗口检查都通过，运行时与空闲 r5 的版本摘要不同，严格配对检查未通过。只作诊断，不计入正式轮数和性能比较。

四步执行均完成，用时 549.675 秒，双侧接触轨迹 7423 个样本，抬升 316.60 毫米，已释放，两轴平面落点误差 1.167 毫米。轨迹 24.62 赫兹，场景与客机已释放。37 次反馈中 6 次被拒，保留全部零力读数。两次起升前客机判定的连续区间为 233.5 和 296.2 毫秒，对应状态时间跨度 225.7 和 147.4 毫秒。两次抓稳判定为 603.4 和 565.0 毫秒。独立组没有联合调度计账，运输期间未触发过载。

闭合前左右开度分别为 35.12 和 33.13 毫米，目标同一步跳到零，接触前峰值速度达 2.259 和 2.161 米每秒。第 14、13 毫秒接触，锁定的预紧目标相差 1.620 毫米，随后 600 毫秒内目标保持不变。箱体竖向峰峰值为 3.158 毫米。闭合后第 2 至 3 秒内，夹紧力一直达标，双侧钩力和夹紧力同时达标仅 378/1000 步，最长 61 毫秒，左右钩力相关系数为 −0.716。可确认存在交替失载，无法用客机漏读单独解释。尚需对照检验闭合冲击的影响。

首次验载最后 3 个合格读数之间，物理步仅 145/237 满足双侧力下限，最长 55 毫秒。随后第一次实际起升准入的末段为 185/185 步连续达标，跨度 184 毫秒。抓稳检查对应 549/549 步，跨度 548 毫秒。物理步核对只检查力，不能取代客机的完整安全判定。下一轮保持模型、力限、求解预算和超时，单独改变接触前闭合指令的变化速率，比较相同观测条件下的冲击与失载。

在仓库根目录运行 `python3 scripts/bench/audit_contact_steps.py build/bench/D2-qual-mixed-opt2-feedback-r7` 可从原始数据复核。试次下 `fixed-window/step-audit.json` 记录逐次判定和传感器对时，`contact-impact.json` 记录接触过程与共同时间窗。本轮执行编号、双侧力及对照检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r7-review.json -->

#### 12 月 13 日独立组 CM 满载 r8 的低速闭合失败与定位

在独立试次的宿主控制器副本中，`stage_close_rate.py` 仅将首次夹片接触前的目标变化率限制为每秒 0.10 米，每个物理步最多推进 0.10 毫米。启用时检查软件摘要，未修改夹具模型、力限、关节增益、求解预算或抓取判定。继续使用 r7 的只读探针和四类干扰，本次执行了导航和抓取，耗时 186.214 秒。抓取在 CloseUntilContact（闭合到接触）报错，随后两次 HoldObject（安全保持）均成功，未进入验载或起升。最大竖向变化 1.279 毫米，不能视为抬升。未放置，无落点，四步全程覆盖缺测。场景与客机已释放。

两侧接近速度峰值都降至约每秒 0.10 米。接触时间分别为第 206 和 207 毫秒，箱体前 600 毫秒竖向峰峰值从上一试次的 3.158 降至 1.398 毫米。两次初始开度有差异，不能据此单独归因。共 43876 个物理步，10969 次刷新全部一致。左右最大夹紧力分别为 7.66 和 12.78 牛，均未达到设备要求的 15 牛，锁定步数均为零。命令审计通过只说明同帧的两条指令各提交并执行一次。技能失败必须保留。

原预紧算法用实测开度减去剩余力差折算的位移，再与上一目标取小值。核对实际配置，夹爪位置增益为每米 5000 牛。闭合后 600 至 1500 毫秒，左右各 225 次传感器刷新均有夹片接触。两侧预紧候选位置的最小值分别为 10.929、11.004 毫米，均大于已经下达的 10.563、10.615 毫米。两侧没有一次能进一步收紧，夹紧力中位数停在 6.10、5.90 牛。后续验证将从上一控制目标继续小步预紧，保持原 15 牛锁定判据、原执行器限力以及原始验载窗口。r8 失败与逐侧复算（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r8-review.json -->

#### 12 月 13 日独立组 CM 满载 r9 的预紧修正与带探针回归

在 r8 的接触前限速基础上，`stage_preload_slew.py` 仅在夹片已观测到有效接触、尚未按设备要求锁定时，从上次指令位置继续收紧。每步取实测力差折算的位移与每秒 0.025 米所允许位移的较小值。本次实测单步最多推进 0.025 毫米。命令边界、执行器限力、模型、力阈值和超时保持原值。该改动位于仿真宿主的低层控制器副本，不能归为 StarryOS 内核性能增益。

左右在第 439、423 毫秒锁定，锁定前最近一次刷新分别测得 15.031、15.015 牛，相应目标相差 0.045 毫米，r7 为 1.620 毫米。首次闭合后 600 毫秒内箱体竖向峰峰值为 1.253 毫米。第 2 至 3 秒双侧力达标 690/1000 步，最长 166 毫秒，r7 对应 378 步和 61 毫秒。仍有瞬时失载。两次试验初始开度有差异，尚不能据此给出稳定成功率。

100000 个物理步和 25000 次刷新核对无差异。首次验载末段的 4 个合格读数之间有 5 个物理步力不足，最长连续 72 毫秒，先前的两个不合格读数也保留。随后实际起升前独立复核的 129 个物理步全部满足双侧力条件，跨度 128 毫秒。抓稳复核 633 步全部达标，跨度 632 毫秒。第二次起升按客机和原始状态时间分别为 317.0、144.0 毫秒，第二次抓稳为 610.7 毫秒。客机全部 37 次读数中有 35 次通过。

固定四步分别耗时 42.373、220.127、85.246 和 189.333 秒，全程 537.662 秒，接触轨迹 7168 个双侧样本，抬升 316.622 毫米，已释放。箱体终点为 (1.1900093, 1.2899918, 0.3196239) 米，相对目标平面坐标 (1.19, 1.29) 米，误差 0.0124 毫米。轨迹采样 24.66 赫兹。运输阶段 3 个规划和 1 个控制作业满足截止期，过载进入次数为零。全程干扰窗口通过，因探针和控制器版本与空闲 r5 不一致，严格配对未通过。仅作诊断，后续先做无探针同版本空闲与满载资格验证。执行编号、预紧实测与物理步复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r9-review.json -->

#### 12 月 13 日独立组 CM 无探针空闲 r10 通过

本轮关闭物理步探针，保留同步启动、接触前限速和有界预紧，使用单虚拟处理器、4096 MiB 内存与 3 秒原求解预算。实查客机、技能、内核和运行时摘要。四个不同执行编号均成功，耗时 173.505 秒，轨迹 4257 点，每秒 24.53 点，其中双侧接触 2243 点。抬升 316.783 毫米，正常释放，平面误差 1.949 毫米。

83 次反馈中通过 80 次。首次验载两次左钩零力、起升准备一次右钩零力均按原条件拒绝。两次起升的客机连续时长为 124.4、126.0 毫秒，对应状态时长 124.6、128.3 毫秒。抓稳分别为 517.0、502.2 毫秒，两处都有对应状态证据，未超时。独立组调度匹配数为零，规划 3/3、控制 1/1 均在截止期内。该结果仅供同版满载试次配对，尚未满足正式轮数。空闲对照复核记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r10-review.json -->

#### 12 月 13 日独立组 CM 无探针满载 r11 与空闲 r10 配对通过

两个试次都采用 state-wire-v1、同一步闭合、接触前限速以及按力差有界预紧，关闭物理步记录器。核对运行时、磁盘、内核、虚拟化配置和资源均相同。固定四步直接提交，未调用语言模型。两轮都经过原安全门槛，均只计资格。

| 指标 | r10 空闲 | r11 四类干扰 |
| --- | ---: | ---: |
| 总耗时（秒） | 173.505 | 550.024 |
| 空手导航 / 抓取（秒） | 11.606 / 59.518 | 47.554 / 225.116 |
| 携物导航 / 放置（秒） | 41.181 / 61.090 | 84.354 / 192.185 |
| 通过的反馈次数 / 读取次数 | 80 / 83 | 25 / 25 |
| 双侧接触轨迹点 | 2243 | 7449 |
| 抬升 / 平面落点误差（毫米） | 316.783 / 1.949 | 316.630 / 0.077 |
| 物体释放 | 完成 | 完成 |

满载本轮约为空闲的 3.17 倍，增加的 376.52 秒中抓取和放置合计增加约 296.69 秒。起升状态读取耗时中位数从 8.77 增至 156.30 毫秒，满载反馈样本更稀疏，无法据此断言物理步无失载。满载两次起升在客机连续达标 395.7、179.5 毫秒，在原始状态上为 230.8、183.5 毫秒。抓稳为 529.8、619.6 毫秒。左右钩力读数最低 4.94、10.31 牛，夹紧力最低 14.74、14.02 牛。15 牛是闭合时锁定条件，后续独立验载按原策略检查承载力、相对运动等。轨迹 13578 点，24.68 赫兹，终点坐标 (1.1900321, 1.2899301, 0.3196239) 米。

四个计算线程、后台缓冲、批量规划和原生 Studio 浏览器共同覆盖搬运。后台持有 2 MiB，计时窗口拒收 21315 次，内核按所有者拒收增量 21781 次。后台规划 10318 个作业，前台优先执行证据 4 次。网页取得快照 282 次、状态 1130 次和三维模型 25 次，记录 3 次中止。运输期间过载切换为零，缓冲拒收不能计为过载联动。运输结束后独立触发一次过载，恢复耗时 34.28 毫秒。需另行验证运输中过载及网页恢复。

在仓库根目录使用 `python3 scripts/bench/audit_exp_d_fixed.py build/bench/D2-qual-mixed-opt2-feedback-r11` 复核，替换末尾试次编号可检查空闲记录。对照 `fixed-window/preflight.json` 中的起升准入、`periods.json` 中的真实调度计账、`s4-overlap.json` 中的同版与负载检查，再分别读取 `transport-mechanisms.json` 和 `policy-diagnostic.json`。后者为搬运结束后的专项。满载执行编号与力记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r11-review.json --> 和 配对核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/pair-D2-qual-mixed-opt2-feedback-r10-D2-qual-mixed-opt2-feedback-r11.json -->

#### 12 月 13 日联合组 CM 无探针空闲 r5 的运输期过载

同一宿主控制器下，Opt1+Opt2 空闲四步通过，耗时 186.870 秒，双侧接触轨迹 2520 点，抬升 316.804 毫米，释放后误差 1.745 毫米。86 次反馈中 85 次通过，1 次左钩零力被拒。两次起升的客机与原始状态时长分别为 128.9/122.7 和 148.6/146.9 毫秒。抓稳时长 530.0、519.1 毫秒。

全部 86 次反馈与实际内核周期匹配，按处理器时间计账 86 次，未退回墙钟计账。内核 `sched/accounting.rs` 要求经过时间超过高关键预算，且处理器时间使用至少达到该预算的 80%。仅经过时间超限而处理器时间不足的 48 次未计入过载。运输期间实际超预算 3 次，进入过载模式 1 次，期末恢复正常，内核最后一次恢复延迟 270.946 毫秒。另有 6 次反馈响应超过 20 毫秒，与预算判定口径不同。

搬运结束后的专项另触发 1 次，恢复延迟 48.918 毫秒。空闲对照无浏览器干扰，无法给出网页恢复时间。单个恢复计数也不足以还原过载驻留占比。联合空闲复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r5-review.json --> 和 运输窗口与事后专项拆分（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r5-mode-window.json -->

#### 12 月 13 日联合组 CM 满载 r6 与两组同版资格对照

联合组 r6 完成四个不同执行编号的任务，耗时 425.187 秒。空手导航、抓取、携物导航、放置分别为 48.632、160.961、81.947、132.835 秒。四类干扰贯穿全程。四个计算线程累计在技能内消耗至少 195.17 秒处理器时间，后台保持 2 MiB 缓冲、完成 7816 个规划作业，网页取得 217 次快照、849 次状态和 19 次三维模型，记录 1 次中止。已确认放置、双侧释放、场景与客机回收。

| 同一控制器下的 CM 资格试次 | 空闲用时（秒） | 满载用时（秒） | 满载 / 空闲 | 满载抬升（毫米） | 满载平面误差（毫米） | 满载内核周期匹配 / 实际反馈 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 独立 Opt2，r10、r11 | 173.505 | 550.024 | 3.17 | 316.630 | 0.077 | 0 / 25 |
| Opt1+Opt2，r5、r6 | 186.870 | 425.187 | 2.28 | 316.678 | 1.255 | 34 / 34 |

两组使用相同的内核二进制、低层控制器、资源、求解预算、路线目标和消融参数。客机镜像因实际启用机制不同，独立组保留无调度对照。合计 16 个执行编号无重复。联合满载这一次少用 124.837 秒，约 22.7%，其中抓取和放置分别少用 64.156、59.350 秒。联合空闲反而更慢，满载落点误差也更大。每种条件仅有一次同版资格试验，无法估计稳定成功率、尾延迟或统计显著性。此次为固定四步，不能替代自然语言试次。

联合满载有 10498 个轨迹点，采样频率为 24.69 赫兹，5353 点有双侧接触。34 次验载相关反馈中 32 次通过。首次验载右钩一次零力、起升准备左钩一次零力，均保留并重新累计连续窗口。两次起升的客机与状态时长为 207.3/232.0、204.0/224.5 毫秒，抓稳为 654.0/603.1、528.7/620.1 毫秒。34 次反馈均有内核计账。替换执行号、线程号、释放时刻或删除一条回执，审计均能拒绝。

满载运输期核实了 34 次经过时间超过预算但处理器时间未到门槛，过载进入次数为零。常规所有者拒收 16849 次，不能作为关闭过载拒收的效果证据。事后专项的 36.906 毫秒恢复耗时不计入搬运。下一阶段需要在同规格全开、其他消融和对照中对齐过载进入、拒收和网页响应时间，保留未触发的原始样本。

联合满载结果（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r6-review.json --> · 运输与事后模式记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r6-mode-window.json --> · 两组配对复核与逐步耗时（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/CM-preload-slew-v1-qualification.json --> · 分阶段复现说明与校验摘要（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/preload-slew-v1-reproduction.json -->

#### 12 月 13 日全开独立组空闲 r12 的资格与过载专项

本节全开指 Exp-D 中调度联动、缓冲和仲裁的消融掩码均清零，各组保留自己的基础机制。独立 Opt2 没有额外启用联合组的关键线程调度和周期计账。开机、技能包、实际加载脚本与宿主控制器摘要均核对通过。无探针固定四步用时 172.520 秒，四个执行编号全部完成。双侧接触 2264 个轨迹点，抬升 316.789 毫米，释放后平面误差 1.532 毫米，轨迹 24.60 赫兹。

96 次反馈中 89 次通过。起升准备有 5 次左钩零力、2 次右钩零力，全部拒绝并按原条件重新累计。两次起升前连续时间按客机与原始状态分别为 130.8/128.3、148.4/144.3 毫秒，最短剩余预算 756.6 毫秒。抓稳两次分别为 520.4/515.2、529.9/529.4 毫秒。独立组 96 次反馈没有对应的原生周期作业，运输期间未进入过载。

运输后的单独核验中，过载及半恢复期间的后台新缓冲创建、导入均返回 EDQUOT（配额拒绝，错误号 122），正常模式恢复后两者重新成功。专项恢复耗时 38.222 毫秒。此轮只作空闲对照。独立全开 r12 执行及力记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r12-review.json -->

#### 12 月 13 日复核运输中的过载驻留区间

新增只读脚本 `scripts/bench/audit_exp_d_modes.py`。在固定四步审计完成后，运行 `python3 scripts/bench/audit_exp_d_modes.py build/bench/D2-qual-mixed-opt12-cycles-r5`，结果保存到试次的 `fixed-window/mode-bounds.json`。脚本只读取运输边界内的证据，既不增加客机采样，也不修改负载、调度策略或物理参数。

联合组 CM 空闲 r5 的 86 个计账周期中，有 40 个在作业完成后直接读回模式。将线程号、执行号、释放时间和原始反馈逐项匹配。切换下界为客机调用 JOB_END（向内核报告本周期结束）前的单调时刻，上界为读取模式后由原始截止时间减剩余时间还原的单调时刻，预留 2 纳秒的取整误差。第 60、66、70 个周期分别观测到进入 HI（过载）、RECOVERING（半恢复）和 LO（正常）。内核最后切换时间 188.348062903 秒位于第 70 个周期的区间内。

本次 HI 驻留为 225.631 至 240.460 毫秒。用宿主整轮耗时作分母，估计约为 0.121% 至 0.129%。内核报告的 270.946 毫秒从最近一次超预算开始计算，包含半恢复期，不能直接当作 HI 驻留时长。删除一个过载周期、篡改切换时刻、执行号、线程号或释放时刻都无法通过完整证据检查。

独立 CM 两轮、联合 CM 满载和独立全开空闲的过载进入次数均为零。联合 CM 空闲没有浏览器干扰，尚不能据此核准过载期间的拒收量或恢复后的网页服务。后续仅在同一搬运中实际进入过载并有完整观测时，才用对应后台样本和宿主接收回执核对，不跨时钟直接相减。过载区间与负对照记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/mode-bounds-v1-validation.json -->

#### 12 月 13 日全开独立组满载 r13 起升前保持

相同版本关闭探针，已核对全开掩码 0、四类干扰进程、仿真配置和空闲 r12 的控制器摘要。空手导航完成，抓取在 LiftHeldObject（持物起升）前置复核返回 LOAD_NOT_STABLE（未连续稳定承载），随后 HoldObject（安全保持）成功。试次耗时 182.649 秒，轨迹 4527 点，双侧接触 487 点。最大竖向变化仅 1.021 毫米，未实际起升，不能给出释放和落点指标。四步未完成，满载窗口资格未通过，客机与场景已回收。

两侧在同一仿真步开始闭合。首次 VerifyToolLoad（工具承载检查）通过，5.650 秒后在起升前重新验载。11 次原始读数中 7 次不合格，含左钩零力 5 次、右钩零力 3 次，其中 1 次两侧同时为零。夹紧力仍存在。其余 4 次仅在第 2、4、7、11 次合格，互不连续。第 11 次读取在期限后约 3.4 毫秒才取得有效状态，周期结束晚约 7.4 毫秒。即使剔除通信尾部延迟也没有连续达标的读数。保留全部原始样本和 1.5 秒时限。

从第二条闭合指令到达起算，箱体沿场景纵轴在约 10 秒和 16 秒时分别较初始目标偏移 −1.39 和 −3.71 毫米。CM 满载成功轮也曾有类似偏移，不能把它单独作为失败判据。下一步同步核对上臂控制器反力补偿、钩部接触、夹爪与箱体运动，定位持续波动的来源。r13 原始失败与逐次力值（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r13-review.json -->

#### 12 月 13 日独立全开满载 r14 的上臂与躯干控制诊断

本次只在隔离副本扩展物理步记录器，保留相同控制器。新增双侧钩部高度、双臂和躯干共六个关节的约束力矩、实际补偿量、速度、位置误差及控制输出。复核次序为 `audit_exp_d_fixed.py`、`audit_contact_steps.py`、`audit_arm_reaction.py`，三个脚本都在 `scripts/bench` 下，参数均为试次目录。结果见 `fixed-window/arm-reaction.json` 等文件。

全程 559.916 秒，接触轨迹 7505 点，抬升 316.557 毫米，释放后误差 0.823 毫米。4 个执行编号完成，30 次反馈拒绝 1 次。两次起升前客机与状态时长分别为 174.3/189.6 和 209.3/181.9 毫秒，抓稳分别为 837.7/788.9 和 508.4/587.3 毫秒。四类干扰都在，记录器累计占用约 10.18 秒，版本与空闲不同，本次仅作诊断。

左右夹片锁定读数为 15.043 和 15.018 牛。100000 个物理步与 25000 次传感器刷新对时无差异。首次起升准入最后 3 个合格读数跨 157 个物理步，138 步达到双侧力下限，最长连续 124 毫秒。闭合后 8 至 10 秒，达标 1419/2000 步，双钩同时零力 37 步。同期补偿开关切换 20 次，躯干第二关节的反力补偿单步跳变峰值达 49.198 牛米。该关节在补偿开启的 1960 步中逐步使用全部测得的约束力矩。切换和失载同时出现，尚不能据此确定因果。

下一轮仅对已锁定、仍有接触且目标静止的上身控制器补偿做平滑，失去原有补偿条件时立即清零。原始力、反馈判定和模型不做平滑。用相同探针检查双侧真实承载、位移和控制输出，保留不利结果。r14 诊断（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r14-review.json -->

#### 12 月 13 日独立全开满载 r15 的反力补偿对照

在宿主控制器副本引入 arm-reaction-v1。仅当原有接触条件成立、双侧承载已锁定且上身目标位置不变时，对关节补偿力矩使用时间常数 4 毫秒的一阶低通，逐步更新权重为 1/5，降低剧烈跳变。若补偿条件不成立立即撤销，显式停止和复位清空历史。实测关闭补偿时非零输出的样本为零。未处理原始传感器数据，未改变关节位置增益、夹爪控制或执行器限幅。

同探针全开满载四步完成，耗时 554.072 秒，接触轨迹 7347 点，抬升 316.783 毫米，释放后平面误差 0.494 毫米。100000 步与 25000 次刷新核对无差异。28 次反馈中拒绝 2 次，第一次起升前两个时钟分别为 234.8 和 183.8 毫秒。对应三次合格读数跨 141 个物理步，全部满足双侧力条件，跨度 140 毫秒。抓稳末段 521 个物理步全部达标。此次仅作诊断。

在两次起升前共同可比的闭合后第 1 至 14 秒，r14 与 r15 双侧力达标步数分别为 9300/13000 和 9705/13000，不合格片段由 196 段降至 37 段，最长合格段由 198 步增至 271 步。双钩同时为零的步数由 241 降至 89。最长连续失载却由 87 步增至 96 步，主要集中在左钩。r15 的躯干第二关节在双钩零力时约束力矩均值为 −49.26 牛米，双侧达标时为 −30.29 牛米。仍有明显周期性失载。下一轮验证仅在双侧锁定后的静止阶段小幅减小躯干补偿比例，避免运动轨迹及安全条件变化。r15 与 r14 对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r15-review.json -->

#### 12 月 13 日独立全开满载 r16 的静止躯干补偿验证

arm-reaction-v2 在前一版滤波基础上，将躯干关节的反力补偿比例调至 95%。只在双侧夹片已按实测力锁定、原承载条件成立、躯干目标静止时生效。收到下一条运动指令、开夹或显式保持时退出。保留少量约束反力，让恒定位置指令下的关节能响应接触变化。没有调整目标位置、关节增益、摩擦、物理步长、传感器或资格判据。

三次带探针的独立组全开满载试次，取从同一步闭合后第 1 至 10 秒的共同区间。各轮均核实此时箱体还未起升。为避免混用不等长窗口，本表统一取 9000 个物理步。

| 诊断试次 | 双侧力达标步数 | 未达标片段数 | 最长连续达标步数 | 左右钩部高度峰峰值（毫米） |
| --- | ---: | ---: | ---: | ---: |
| r14 原上身控制 | 6813 | 116 | 198 | 0.633 / 0.537 |
| r15 仅平滑 | 6717 | 26 | 271 | 0.432 / 0.300 |
| r16 平滑加静止躯干补偿调整 | 9000 | 0 | 9000 | 0.113 / 0.056 |

逐步用相邻补偿输出和原始反力反算，r16 躯干第二关节 8999 对连续样本均符合 95%，起升后复核 1499 对样本均恢复 100%。共同区间内左右最低钩力为 13.61 和 16.86 牛。8 至 10 秒躯干第二关节最大单步补偿跳变从 r15 的 49.171 降至 0.408 牛米。该结果支持控制器过度补偿会放大静止失载的判断。仍需去探针同版实跑，不能用一次诊断估计稳定成功率。

全程耗时 533.971 秒，6960 个双侧接触轨迹点，抬升 316.950 毫米，正常释放，平面误差 0.454 毫米。30 次反馈全部合格。两次起升前的客机和原始状态时长分别为 341.2/281.7、242.2/178.3 毫秒，抓稳为 513.0/539.3、581.2/633.6 毫秒。物理步与宿主时间单独核算。首次抓稳最后四次合格读数实际跨 416 毫秒仿真时间，另回看截至末次读数的整段 500 毫秒，501 个物理步均达到双侧力下限。这一回看仅验证力，不能代替客机完整判定。

本轮客机正常关机超时。既有清理流程核对场景已空闲、客机编号及一次性快照归属后退出该客机，已确认回收。关机等待在测量之后。探针导致空闲配对版本不一致，仍只计诊断。三轮力值及控制器实测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r16-review.json --> · 复现配置与说明（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/arm-reaction-v2-reproduction.json -->

#### 12 月 13 日独立全开无探针空闲 r17 通过

核对 arm-reaction-v2 实际加载摘要与诊断版本去掉记录器后一致，原生内核消融掩码为 0。固定四步用时 174.524 秒，首次物理动作耗时 4.470 秒。共 24 条宿主物理指令、4268 个轨迹点，双侧接触 2278 点。抬升 316.864 毫米，正常释放，落点误差 1.625 毫米，全部能力调用成功。

87 次反馈全部合格，两个起升窗口分别为客机 126.4、125.4 毫秒和原始状态 122.4、125.1 毫秒。抓稳时长为 513.4/503.8、509.3/508.7 毫秒。独立组内核周期匹配 0/87，运输期未进入过载。该结果作为同控制器、同一策略的满载空闲对照。r17 复核记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r17-review.json -->

#### 12 月 13 日独立全开无探针满载 r18 与空闲 r17 配对通过

r18 重新执行 r13 失败时的全开满载原条件，使用 arm-reaction-v2 控制器。物理模型、门槛、求解预算和资源保持一致。四步实际用时 43.488、227.285、86.350 和 191.489 秒，全程 549.420 秒，首次物理动作 28.174 秒。轨迹 13481 点，每秒 24.54 点。7279 点双侧接触，抬升 316.807 毫米，双侧释放，最终平面误差 0.057 毫米。

本轮 30 次双侧反馈全部通过，左右最小钩力 16.71、19.30 牛，最低夹紧力 13.92、13.93 牛。起升前客机与状态时长分别为 277.8/183.5、263.3/150.7 毫秒，抓稳分别为 600.3/527.2、690.1/728.2 毫秒。另核对空闲 r17 的 87 次有效反馈，其中 82 次为双侧，5 次为放置时左侧已释放、右侧仍承载的单侧检查，均发生在两条释放指令之间。起升准入仍要求两侧。

四类负载全程覆盖。4 个计算线程、2 MiB 后台持有量和 10303 个规划作业均有记录。网页完成 231 次快照、1124 次状态获取和 25 次模型下载，另有 3 次中止。规划与控制截止期分别命中 3/3、1/1。直接核对内核周期匹配 0/30。内核后台所有者拒收增量 21807，运输期进入过载 0 次，无法核验真实过载期间的策略收益。事后专项恢复 30.692 毫秒。r18 记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r18-review.json --> · 同版配对审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/pair-D2-qual-mixed-opt2-feedback-r17-D2-qual-mixed-opt2-feedback-r18.json -->

#### 12 月 13 日联合全开无探针空闲 r7 通过

使用与独立组相同的 arm-reaction-v2 宿主控制器。四步完成，耗时 217.210 秒，双侧接触 3124 个轨迹点，抬升 316.235 毫米，释放后平面误差 1.572 毫米。74 次反馈均合格，全部与执行号、线程号、释放时刻和内核记录匹配。两次起升前连续时间按客机与状态分别为 129.5/132.4 和 136.4/135.0 毫秒，抓稳达到 528.2/535.5 和 532.8/537.5 毫秒。

74 次均按处理器时间计账，64 次经过时间超过预算但处理器用量未达门槛，实际过载为零。空闲用时比独立 r17 多 42.687 秒，差异主要来自抓取、携物导航和放置。测量开始前有一次串口只读查询未完整返回，补读后技能包、注册副本及活动脚本摘要一致，未重新提交动作。两个试次的 Windows 休眠和恢复记录均为空。r7 轨迹均频 24.68 赫兹，最大采样间隔 0.587 秒，未触发原时钟异常判据。该局部缺口需在计算运动平滑度时单独标记。联合 r7 记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r7-review.json --> · 供电事件核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r7-power-crosscheck.json -->

#### 12 月 13 日联合全开满载 r8 与四次同版配对核验

[完整实验进度表](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/0070a48642d877a8781c61638a8f9e144682fae8/docs/过程性资料/实验记录/D2_完整实验进度表_20261213.md)逐项列出每组 33 个登记条件，区分历史、原句、资格与正式结果。本轮用固定四步接口。原生 Studio 的网页持续施压，未调用语言模型。满载及空闲各有一轮同版记录，已核对 16 个不同的执行编号。

| 联合 r8 动作 | 执行编号 | 耗时（秒） | 比独立 r18 多用（秒） |
|---|---|---:|---:|
| 空手导航 | `rex-42245104-9e6f-44b1-ba94-1fa09f4e25a7` | 54.582 | 11.095 |
| 抓取 | `rex-6a47acba-140d-493e-8f05-15b776b15445` | 244.609 | 17.324 |
| 携物导航 | `rex-b1456859-c993-4d45-8498-fc4802f8bd33` | 122.675 | 36.325 |
| 放置 | `rex-289b0c62-bdd4-4be0-ae6d-a7e2253c8ca7` | 207.335 | 15.846 |

从开始到观测整箱完成用时 630.223 秒，含步骤间开销。首次运动为 35.855 秒，物理命令 26 条。轨迹 15604 点，平均 24.76 赫兹，最大间隔 136.63 毫秒，8324 点有双侧接触。抬升 316.862 毫米，持物 289.785 秒，双爪释放后观察 72.361 秒，落点水平误差 1.272 毫米。两次起升前客机与状态时间分别为 248.3/164.9、219.4/153.0 毫秒，抓稳分别为 651.0/714.2、889.3/1095.3 毫秒。24 次反馈合格，最小钩力左、右各 18.36、18.88 牛，夹紧力 15.17、13.88 牛。未发现宿主休眠或恢复事件。场景与客机已释放。

原始动作失败和恢复（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r8-vision-recovery.json -->发生在抓取首次移动末端之前。第 175 帧在宿主采集至提供响应耗时 686.494 毫秒，客机请求至接收经过 1692.680 毫秒，检查时保守年龄范围 686.65 到 1663.19 毫秒。上界超过 1500 毫秒，发生 VISION_REJECTED（过期风险拦截）。保持已确认，失败的调用没有提交和运动命令。之后同一抓取编号重新采图、定位、生成候选、设置开度，再次移动的运动检查上界为 1305.376 毫秒。可以确认恢复成功，但不能仅据此解释 80.803 秒的总差距，最大分段差异在携物导航。

四路计算干扰、后台 2 MiB 持有、8156 项后台规划，以及 252 次网页快照、967 次状态查询、20 次模型下载均已实测，网页另有 2 次中止。规划及控制队列分别 4/4、1/1 按期完成。24 个反馈周期均由内核按处理器时间计账，14 个有明确释放时刻的样本经过时间超过 20 毫秒，最长 484.43 毫秒。没有触发真实过载。持有者配额拒绝增加 21830 次，过载模式切换为零。事后诊断恢复 40.456 毫秒。全开两组各一次的满载用时差为 14.71%，尚不能据此判定调度收益。

联合 r8 实测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r8-review.json --> · 过载时间窗（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt12-cycles-r8-mode-window.json --> · 四轮同版数据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/full-arm-reaction-v2-qualification.json -->

#### 12 月 13 日独立组 CS 空闲 r19 与全开 r17 对照

CS 为关闭过载模式对资源管理的联动。实际内核策略掩码为 1，与同版全开 r17 的 0 区分。两轮的控制器、内核、客机镜像、资源和求解预算一致。本轮四步及负载验收（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r19-review.json -->均通过。四步耗时分别为 11.862、63.217、45.502、59.188 秒，整箱 179.915 秒，比 r17 多 5.391 秒。4412 个物理点中 2374 个双侧接触，抬升 316.941 毫米，持物 85.292 秒，释放后落稳观测 34.162 秒，水平误差 1.584 毫米。两次起升前稳定时间按客机与传感器分别为 142.7/137.7 和 143.1/138.1 毫秒，抓稳 516.5/514.0 和 525.8/524.6 毫秒。77 次负载检查全部合格，无关键线程周期计账。实测 24.52 赫兹，宿主无休眠记录，客机与场景均已释放。

两轮策略核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r19-cs-comparison.json -->中，搬运期均无过载。在搬运后的独立专项中，实测模式均经高负载保护、恢复、正常三个阶段。全开时各阶段的降级等级分别为 2、1、0，缓冲创建及导入各有 2/4、3/4、4/4 获准。CS 的降级等级始终为 0，两个操作均连续三个阶段 4/4 获准。确认关闭联动已生效。该证据限于专项，不计入正式轮数，也不证明满载中已有过载收益。

[前三组轮次与新增实验耗时对照](https://github.com/ABYTH-hmb/EmbodiedOS-Sim/blob/0070a48642d877a8781c61638a8f9e144682fae8/docs/过程性资料/实验记录/D2_前三组轮次与新增实验耗时对照_20261213.md)复核了旧版 71 个工况及 2420 个混合计数单位。旧三路并发以请求计数，新消融按整箱计数。

#### 12 月 13 日依据前三组工况调整两组正式轮数

[最新执行清单](D2_同轮次执行清单_20261213.md)按历史 Opt1 的 25 个工况和额外 5 箱执行。保留两组真实机制差异与原物理门槛。每组原句单箱 5 箱、连续双箱 10 对、固定四步 20 箱。原来额外安排的 240 轮消融全部取消。Exp-D 采用相同三路并发，空闲与满载各 30 轮，每轮 3 个请求。历史消融只能用来解释已观测到的行为，不推断统计贡献。

[转换与核对脚本](../../../scripts/bench/match_cohort_rounds.py)将逐项能力按旧表归并映射，保留旧矩阵、既有试次和失败。独立与联合组分别保留 320、319 个符合新清单的登记单位。按现场的设计原句回执核对，原有详细提示数据仍在归档表（本机记录）<!-- build/bench/D2-opt2-integration/pre-matched-cohort-v1/formal-matrix.json -->。空闲独立原句第 6 至 10 轮、独立满载单箱后续轮次从有效登记表撤下。双箱原句保持每种条件 5 对。原来的详细提示整批启动入口已退出本批执行。复核了历史满载单能力按原始批次归档的逐条回执，以及含糊输入的正式回执，修复原统计只认独立回执文件导致的漏读。

本轮调整已经执行实际矩阵转换和同轮次复核，重复转换的结果一致。负向测试能检出多排一轮、缺工况和将三路并发替换为消融等偏差。不会将超出上一批工况的消融和故障复测混入正式分母。

#### 12 月 13 日独立组 CS 满载 r20 收尾与新清单接续

调整轮数前已启动的这次补充试验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r20-review.json -->已通过，场景和客机均已释放。用时 653.767 秒，四个不同执行编号全部完成，双侧接触 8548 点，抬升 316.833 毫米，持物 290.740 秒，释放后观察 100.951 秒，水平落点误差 0.577 毫米。轨迹均频 24.80 赫兹，宿主无休眠记录。起升前两组时间分别为 364.0/204.1 和 369.0/134.4 毫秒，抓稳为 920.3/861.8 和 637.9/714.1 毫秒。26 次负载反馈全部合格，独立组周期计账 0。四类干扰均覆盖实测窗口，后台规划完成 10053 项，浏览器完成 292 次快照、1180 次状态查询与 23 次模型下载。

与全开 r18 的实测对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-mixed-opt2-feedback-r20-cs-comparison.json -->显示，两轮运输中均没有进入过载模式。仅事后专项观察到过载、恢复及正常阶段缓冲创建和导入的差异。该轮不抵扣新表的三路并发或固定搬运。已停止追加消融。现场无未处理消融任务。切回正式队列前需核实旧父进程仍等待已撤销的满载单箱，不能凭状态文件重发。

#### 12 月 13 日按同方法、同轮次要求恢复固定四步正式队列

已核实没有活动客机，旧独立组满载双箱资格对应客机早已释放。撤销换表前已加载旧登记且仍等锁的两条 Linux 对照任务和一条旧空闲原句分发任务。保留测量队列与固定四步持锁进程，待旧双箱归档后撤销尚未提交的独立满载单箱 r3。其进程返回 -15 属于发令前撤销，未创建试次或设备执行，不计失败。交接记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-cohort-handover-20261213.json -->与旧任务状态存档（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-retired-s4-single-prelaunch.json -->已保留。旧双箱首次资格的最终文件记录为 1/8 步，抓取接近阶段发生前台物理动作冲突，保留旧失败。

联合组正式空闲第 8 轮沿用原登记目录，实际从第 7 轮相同核验版本启动。机制集、内核、镜像摘要、资源、种子、门控、负载和消融参数相同。采用原版 3 秒求解预算、单核硬件虚拟化和 4096 MiB 内存。前三组的物理判据版本为 1。后续逐项核对同一输入、执行顺序、场景、计时口径和失败计数，额外内核观测不增加试次。历史 Opt1 另测单箱的求解预算差异单列。

#### 12 月 13 日联合组正式空闲固定四步第 8 轮与前三组方法对齐

本轮审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s2-fixed-opt12-cycles-r8-matched-method.json -->核对了 Linux、基础 StarryOS、历史 Opt1 对应轮次的四个动作顺序及六项共同物理判据。固定接口按空手导航、双臂抓取、携物导航、放置执行，耗时分别为 11.861、64.083、46.251、62.490 秒。四个不同执行编号均完成。整轮 184.792 秒。4585 个轨迹点中有 2569 个双侧接触点，持物 90.834 秒，抬升 316.697 毫米，双爪均释放，落稳观察 34.995 秒，水平误差 1.861 毫米。24 条实际运动命令，51 次缓冲导入和 4 项工作作业，101 个反馈周期与内核计账一一对应。实测每秒 24.81 个轨迹点，最大采样间隔 147.20 毫秒，宿主无休眠记录。

本轮正式判据通过。早期固定四步的采集版本仅有周期时序和接触轨迹，未记录后来添加的逐次钩力与夹紧力、动作提交回执，不能独立重建起升前两套时钟对应的稳定时长。新增[同轮次审计脚本](../../../scripts/bench/audit_matched_s2.py)对上述额外检查保留缺测，未用接触点代替力值。原审计限定非正式专项的任务目录，已抽出相同的逐周期校验函数，正式记录直接匹配登记表和真实执行号。未将本轮记作额外的资源消融。

当前独立空闲第 8 轮等待共享场景，联合满载第 3 轮已取得场景。

#### 12 月 13 日按修订清单恢复设计原句空闲分发

在共享场景锁下，核对[新登记顺序](../实验数据/d2-opt2-matched/D2-opt2-integration/design-native-idle-series-order.json)的 20 个条目。两组各 5 次单箱、5 对双箱，均为同一设计原句摘要。新分发进程已进入等锁状态，没有抢占当前满载搬运。分发器在实际派发前重新核对有效顺序，正式回执须核对原句、服务端输入、提交和释放状态，按组和轮号去重。首次隔离检查发现单箱回执二次读取时指向旧目录，已改为识别实际的 box-01 目录。重新测试了两组单箱与双箱的登记、重复读取及超额拒绝。该检查未计入正式测量，首个在线原句试次仍待实测。

启动核对记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-idle-input-resume-20261213.json --> · [原始输入进度](../实验数据/d2-opt2-matched/D2-opt2-integration/design-s3-coverage.json)

#### 12 月 13 日联合组满载第三轮正式放置被拦截

联合组第 3 轮已记录为失败。四步耗时分别为 54.790、187.660、87.314、37.592 秒，整轮 368.487 秒。抬升 316.634 毫米，双侧接触 4,992 帧，持箱 172.839 秒。放置执行编号 rex-2589d122-b73b-46aa-aa7a-4e289a387dd3 在 LocateObject（定位物体）处收到 VISION_REJECTED（视觉输入被拒）。深度帧年龄区间为 640.562 至 1,505.894 毫秒，上界超过 1,500 毫秒，无法证明图像足够新鲜。内核已确认保持，末帧双侧仍接触，未产生有效落点。反馈周期 20/20 对应内核作业，整轮批量规划与浏览器压力未通过完整性检查。逐步核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt12-cycles-r3-matched-method.json --> · [门控记录](../实验数据/d2-opt2-matched/D2-formal-s4-fixed-opt12-cycles-r3/gate-during-transport.json)

复核时发现前三组满载由外层脚本施压，前台键仍为 idle。核对脚本改为匹配正式汇总所指的同轮目录、唯一成功并发回执与相应前台日志。两组满载 6 轮和各自最近一轮空闲数据均完成实测记录回放，四步顺序和判据一致。原始终态、负载要求和通过判据均保留。

#### 12 月 13 日独立组空闲固定第八轮通过

Opt2 第 8 轮 166.310 秒，抬升 316.755 毫米，双侧接触 2,225 帧，持箱 78.374 秒，实际释放后稳定 31.036 秒，落点误差 1.553 毫米。4 个独立执行编号均完成，85 个反馈周期未匹配联合调度作业，与独立组预期一致。该版缺少逐次钩力和原始提交回执，未推断这些细项。两组固定搬运均为空闲 8/8、满载 2/3。本轮核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s2-fixed-opt2-feedback-r8-matched-method.json --> · [五组阶段结果](D2_五组实验完成情况与效果_20261213.md)

#### 12 月 13 日首次正式设计原句单箱在独立组通过

独立组空闲原句第 1 箱用时 224.643 秒，输入至计划就绪 14.659 秒，批准后 15.535 秒下达第一条物理命令，15.741 秒观察到起动。DeepSeek Flash 首份计划同时匹配机器人、箱子和目标槽，批准的计划与执行计划一致。四个执行编号、24 条物理命令、4 个工作进程任务和 31 个允许的视觉检查均有记录。抬升 316.697 毫米，双侧接触 2,735 帧，持箱 56.708 秒，释放后稳定 37.722 秒，落点误差 2.179 毫米。5,554 帧轨迹实际采样频率 24.72 赫兹，未发现时钟跳变。正式台账与原句覆盖均只登记一次。原始试次版本为 placement-worker，沿用单核、4 GiB 内存、3 秒求解预算。

补充了正式原句核验入口。在仓库根目录执行 `python3 scripts/bench/audit_matched_s3.py build/bench/D2-formal-design-single-idle-opt2-feedback-r1 --save`。将正式凭据与首份计划、审批、动作和物理轨迹交叉核验，保留逐次测力和周期窗口缺失。此版本没有保存反馈明细，无法证明逐次钩力、夹紧力和 120 毫秒与 500 毫秒的连续稳定时间。该项通过仅适用原有正式标准。[结果](../实验数据/d2-opt2-matched/D2-formal-design-single-idle-opt2-feedback-r1/design-formal.json) · 追加核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt2-feedback-r1-matched-s3.json -->

#### 12 月 13 日独立组空闲固定第九轮及满载定位修复排期

独立组固定第 9 轮四步耗时分别为 14.503、59.228、40.946 和 57.982 秒。整轮 172.787 秒，抬升 316.782 毫米，持箱 79.890 秒，释放后稳定 22.941 秒，落点 2.760 毫米。2,261 个双侧接触样本，4,273 帧轨迹无时钟异常。4 个工作进程任务、51 次缓冲导入、24 条物理命令。85 个反馈周期均未匹配联合调度，75 个明确释放时刻中 8 个响应超过 20 毫秒，最长 35.080 毫秒。该轮仍缺逐次测力明细。核验结果（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s2-fixed-opt2-feedback-r9-matched-method.json -->

联合满载失败回放（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt12-cycles-r3-locate-before.json -->显示，深度帧在发送时已有 638.711 毫秒，客机请求往返 865.333 毫秒，接收至检查再用 1.851 毫秒。三者合成的是保守年龄上界。S2 原来读取缓存，已为试验版本 placement-locate-v1 接入按请求采集的新帧。仅改变定位取帧方式，沿用原有内核、求解器和 1,500 毫秒检查，不重发物理动作。通过 `python3 -Bu scripts/bench/stage_s2_locate_seed.py` 登记的进程先等场景释放，再核对两组镜像只有门控模块发生变化，按空闲对照、满载资格实跑。当前仅排队，不计入正式通过。每轮额外检查定位的调用编号、场景、代次、请求到达后实采、原始双时钟和内核门控。启动记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-locate-v1-queue-122630.json -->

#### 12 月 13 日独立组首次正式原句同客机连续两箱

同一 StarryOS 客机中，场景代次依次为 2 和 3。两份设计原句均由 DeepSeek Flash 处理，分别在 12.754 和 12.539 秒获得计划，批准至观察到运动分别为 15.137 和 16.491 秒。两次批准都对应首份计划，实际执行指派、箱体和目标槽匹配。首份计划均缺显式机器人引用，原始分类为 missing_evidence（证据不足）。按历史搬运标准通过 1 对，首份计划三种引用齐全的指标不通过。两箱共 8 个不同执行编号，均完成 4 步。每箱 4 个工作进程任务和 31 项允许的视觉检查。未采到逐次受力窗口，保留为缺测。

| 箱次 | 整箱秒数 | 抬升毫米 | 双侧接触帧数 | 持箱秒数 | 释放后稳定秒数 | 落点毫米 |
|---|---:|---:|---:|---:|---:|---:|
| 第一箱 | 205.585 | 316.793 | 2,419 | 87.215 | 33.402 | 1.945 |
| 第二箱 | 204.033 | 316.805 | 2,308 | 83.458 | 34.087 | 1.890 |

两箱轨迹均无时钟异常，末帧均无双侧接触。仅按 1 对登记，不计入独立单箱。[正式记录](../实验数据/d2-opt2-matched/D2-formal-design-chain-idle-opt2-feedback-r1/design-formal.json) · 审批与物理证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt2-feedback-r1-matched-s3.json -->

#### 12 月 13 日两组按请求取帧镜像已核对，开始资格实跑

两组新镜像逐项对照各自原始 placement-commit 镜像。底层镜像、内核和求解器摘要相同，模块差异仅 managed_gate（视觉门控）。两个新镜像中的该模块摘要相同。调用定位时以定位调用编号追加 `:locate` 向现有接口申请实采。检查宿主收到请求时间不晚于采集时间，采集不晚于发送，保证客机和宿主分别比较各自单调时钟。保留内核新鲜度、传感器内容和同场景检查。原有实验 C 显式指定帧路径未变。

联合组空闲对照 a21 已启动，实际虚拟机使用新镜像。后续为联合满载、独立空闲、独立满载，每项均在不同目录实跑，前序未通过则不会放行后一项。资格不占正式轮次。检查 `locate-depth-audit.json` 和 `priority-verdict.json`，必须有放置执行编号对应的实际定位帧。这里只确认了镜像和启动，修复效果待实测。镜像差异（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-locate-v1-paired-seeds.json --> · 四项资格登记（本机记录）<!-- build/bench/D2-opt2-integration/placement-locate-v1-repair/registered.json -->

#### 12 月 13 日联合组定位按请求取帧的空闲对照通过

placement-locate-v1 联合组 a21 空闲资格试次实测 177.885 秒。四步分别用时 11.622、63.516、40.702、61.932 秒。抬升 316.786 毫米，双侧接触 2,368 帧，持箱 84.840 秒，释放后稳定 34.423 秒，落点误差 2.139 毫米。4,377 帧轨迹无时钟异常，4 个独立执行编号、24 条物理命令、4 个工作进程任务、52 次缓冲导入。79 个反馈周期与内核作业逐一匹配。5 次定位均实测到请求后的新深度帧，年龄上界最大 195.983 毫秒。满载效果尚待验证。

读取资格记录可在仓库根目录执行 `python3 scripts/bench/audit_matched_s2.py build/bench/D2-qual-hold-idle-opt12-cycles-r1-a21 --qualification --save`。程序核验资格登记、正式台账排除、镜像、内核反馈、实际帧来源和全部原有检查。另以两轮旧资格和两轮正式数据复核，正式输出未改变，默认正式入口拒绝资格目录。该版本仍缺逐次钩力和夹紧力，不能从物理接触反推连续受力。空闲资格未占正式轮次。逐帧定位（本机记录）<!-- build/bench/D2-qual-hold-idle-opt12-cycles-r1-a21/locate-depth-audit.json --> · 独立复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a21-qualification-method.json -->

#### 12 月 13 日联合组 a21 满载复核发现携箱导航命令到达超期

物理搬运完成，整体资格失败。四步分别用时 45.689、159.523、87.577、151.237 秒，合计计时 444.967 秒。抬升 316.625 毫米，双侧接触 5,914 帧，持箱 206.119 秒，释放后稳定 62.200 秒，落点误差 1.577 毫米。11,027 帧轨迹没有时钟异常，26 个反馈周期均有对应内核作业，逐次受力仍缺测。四类负载均有实测重叠，后台规划执行 7,786 批共 186,864 条路线，4 条处理器压力线程在动作内累计 201.880 处理器秒，前景内有 355 次缓冲压力采样，浏览器记录 219 次快照、865 次状态读取和 19 次完整场景下载。

五次 LocateObject（物体定位）均使用请求后实采帧，年龄上界最大 742.307 毫秒，放置定位为 567.280 毫秒。24 条物理命令中，携箱导航执行 `rex-1015ed9a-2e28-4a61-83aa-e30d5bd02f1b` 的 FollowRoute（执行路线）使用第 403 帧。客机检查时帧龄上界 1,268.392 毫秒，宿主实际收到命令时年龄已达 1,559.080 毫秒，超过门槛 59.080 毫秒。此帧从采集到发送 283.972 毫秒，发送至命令抵达 1,275.108 毫秒。该命令回执显示已接收，未重发。命令关联审计未通过，继而使整轮、保持和深度帧组等依赖该审计的结论失效。原始记录保留，不计入正式轮次。

原始资格判定（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt12-cycles-r1-a21/priority-verdict.json --> · 首个不合格命令（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a21-route-dispatch-failure.json --> · 逐轮机制核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a21-qualification-method.json -->

#### 12 月 13 日针对携箱导航到达超期接入导航预提交

a21 的导航在客机检查后还要发送整条底盘轨迹。旧版宿主端只对已关联帧的命令执行时效检查，未见这两次导航的预提交回执。新版本 placement-route-v2 继续使用 a21 的定位实采，仅将现有的单帧提交路径接到 FollowRoute。先上传原始轨迹，宿主确认暂存后取新帧，仍需内核检查。最后按原命令编号提交一次，宿主核验帧时间，不允许重新发送。同版本在两组各用一个空闲和一个满载资格试次验证。未启动的独立组 a21 将由 a22 接续，不影响正式试次。

`python3 -Bu scripts/bench/stage_s2_route_seed.py` 已提交到共享场景队列。检查 `route-commit-audit.json` 中两个独立执行编号、每个编号的一份暂存提交回执和一条实际物理命令，以及宿主端从采集到到达的实测帧龄。用旧记录回放可识别原先两次导航均没有暂存提交回执，原 a21 空闲与满载资格的复核结果保持不变。新版本效果尚待实跑。旧导航回放（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a21-route-commit-before.json --> · 新队列（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-route-v2-queue-125532.json -->

#### 12 月 13 日联合组空闲固定第九轮实测通过

正式四步耗时 12.016、67.565、45.028 和 65.621 秒，整轮 190.314 秒。抬升 316.758 毫米，持箱 91.208 秒，双侧接触 2,571 帧。释放后稳定 34.354 秒，落点误差 1.289 毫米。4 个不同执行编号、24 条物理命令、4 个工作进程任务、51 次缓冲导入，80/80 个反馈周期对应内核作业。轨迹 4,713 帧，采样频率 24.76 赫兹，未发现时钟异常。逐次受力和暂存提交回执缺测。两组空闲固定搬运均为 9/9，独立、联合耗时中位数分别为 172.787、190.314 秒，落点误差中位数 1.611、1.858 毫米。联合第九轮原始核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s2-fixed-opt12-cycles-r9-matched-method.json -->

#### 12 月 13 日联合组首次正式原句单箱与反馈回放

联合组空闲原句单箱第 1 次正式通过，耗时 220.318 秒。DeepSeek Flash 调用 13 次，计划在 12.748 秒就绪。首份计划的机器人、箱体和槽位均正确，批准后 15.975 秒发出首条物理命令，16.192 秒首次观察到动作。四步取得四个不同执行编号。抬升 316.773 毫米，双侧接触 2,662 帧，持箱 95.211 秒，释放后稳定 38.433 秒，落点误差 1.489 毫米。轨迹 5,459 帧无时钟异常。独立组与联合组各取得 1 个正式单箱，还不能按这两个样本判断速度优劣。

本轮在计时结束后、释放客机前独立读回原始反馈。12 个反馈记录块全部归属一个工作流，85 次真实反馈均能匹配内核作业。73 个具备明确释放时刻的样本最长响应 19.442 毫秒，无超过 20 毫秒者。该镜像缺钩力和夹紧力逐次测量，起升前连续 120 毫秒和抓取验证 500 毫秒的负载条件缺测。以后仅在全部计时结束后读取一次，不插入两箱之间。检查 `python3 scripts/bench/audit_idle_s3_feedback.py build/bench/D2-formal-design-single-idle-opt12-cycles-r1 --save` 的 consistent（周期是否一致）和 unassigned_blocks（未能匹配的反馈块数）。脚本已用该轮现场采集数据复核，自动接入待下次空闲原句验证。[正式记录](../实验数据/d2-opt2-matched/D2-formal-design-single-idle-opt12-cycles-r1/design-formal.json) · 首份计划与物理核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt12-cycles-r1-matched-s3.json --> · 反馈核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt12-cycles-r1-postflight/joined.json -->

#### 12 月 13 日导航单次提交镜像复核与资格登记

两组 placement-route-v2 与各自的 placement-locate-v1 对照，内核、求解器、底层镜像校验值一致。只有视觉门控与指令提交两个模块发生改变，两组相应模块摘要完全相同。原 a21 两项联合资格保留，尚未启动的两项独立资格被同版本的 a22 接替。正式第 1 至 3 轮仍按原始终态登记。联合空闲资格的客机实际加载了已核对的新镜像。在四项资格均通过前，运行 `python3 scripts/bench/activate_s2_locate_formal.py` 仅检查缺项，不会变更排期。本次检查返回四项待验收。镜像核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-route-v2-paired-seeds.json --> · 资格登记（本机记录）<!-- build/bench/D2-opt2-integration/placement-route-v2-repair/registered.json -->

#### 12 月 13 日联合组 a22 空闲资格通过，两段导航均为一次提交

placement-route-v2 联合组四步耗时 13.922、73.764、47.233、70.083 秒，整轮 205.128 秒。抬升 316.802 毫米，双侧接触 2,807 帧，持箱 99.738 秒，释放后稳定 37.542 秒，落点误差 1.112 毫米。实测 5,077 帧，24.74 赫兹，未见时钟异常。4 个工作进程任务，52 次缓冲导入。79 个反馈周期全部与内核作业匹配，原版逐次受力仍缺测。

两段导航各有一份提交回执和一条物理命令。空载导航对应第 1 帧，宿主命令抵达时年龄 58.638 毫秒。携箱导航对应第 148 帧，年龄 100.464 毫秒。24 条物理命令均可追溯，最大帧龄 768.059 毫秒。5 次定位均来自请求后实采帧，年龄上界最大 172.582 毫秒。此前 a21 同为空闲，携箱导航年龄为 512.589 毫秒，整轮 177.885 秒。此次图像更新鲜，整轮多用约 27 秒。各一次空闲验证无法判断满载效果或稳定的速度差异。满载场景已另行启动，正式轮次保持不变。两段导航提交（本机记录）<!-- build/bench/D2-qual-hold-idle-opt12-cycles-r1-a22/route-commit-audit.json --> · 完整核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a22-qualification-method.json -->

#### 12 月 13 日联合满载 a22 的导航达标，后台规划在放置期间未执行

四步耗时为 56.563、187.687、96.542、143.306 秒，全程 484.888 秒。抬升 316.605 毫米，持箱 212.855 秒，6,227 帧双侧接触，释放后稳定 49.156 秒，落点误差 1.823 毫米。12,019 个轨迹样本无时钟跳变。24 条物理命令均通过核验，两次导航均为单次提交，抵达宿主时帧龄为 308.565、175.583 毫秒。五次定位的最大年龄上界 946.450 毫秒。26/26 个反馈周期对应内核作业。逐次受力仍缺测。物理通过，整体资格失败，正式分母不变。

唯一的过载候选为携箱导航执行 `rex-801f6b4d-6d5f-4eda-8a20-1cf04e579632` 的第 22 个控制作业，线程 1411。VerifyToolLoad（核实夹爪承载）本次用时约 119.947 毫秒，计账处理器用量 9.634 毫秒，内部样本处理器时间 9.153 毫秒。同时满足实际经过时间大于 10 毫秒和处理器用量达到 8 毫秒这两个[内核过载条件](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/sched/accounting.rs)。内核记录一次过载，此后只剩四个正常周期，恰好转为部分恢复，尚缺[第二段四个正常作业](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/sched/mode.rs)。

后台规划线程共遭遇 3,822 次配额拒绝，放置有效窗口内 3,347 次。四步在计时窗口内实际计算的批次数依次为 886、2,748、1,359、0。即使全程完成 5,031 批、120,744 条路径，也不满足每一步都需两条后台线程实际运算的满载标准。其他三项干扰及导航提交均已通过。保留保护机制、过载条件和实际计算判据。事件与计数（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a22-mode-event.json --> · 逐步负载（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt12-cycles-r1-a22/batch-interval-audit.json --> · 综合核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a22-qualification-method.json -->

#### 12 月 13 日联合组空闲固定四步正式 10 箱完成

按 [正式矩阵](../实验数据/d2-opt2-matched/D2-opt2-integration/formal-matrix.json) 中登记的轮号统计，联合组空闲固定四步通过 10/10，包含第 4 轮登记的 a2。10 箱均有独立的四个执行编号、物理和机制通过记录。四步用时均值 204.140 秒，中位数 191.006 秒，范围 176.386 至 250.395 秒。水平误差均值 2.119 毫米，中位数 1.860 毫米，最大 3.648 毫米。每箱匹配 73 至 101 个周期。该项目从四步执行开始计时，不包含自然语言拆解。

第 10 轮复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s2-fixed-opt12-cycles-r10-matched-method.json -->中四步耗时分别为 12.617、65.623、47.407、67.593 秒，合计含步骤间隔 193.340 秒。两侧同时接触 2687 个样本，抬升 316.718 毫米，携物 95.593 秒，释放后稳定 25.173 秒，误差 3.098 毫米。24 条物理命令，4 个工作任务，51 次图像缓冲导入，反馈和周期 89/89 匹配。轨迹 4790 个样本，最大间隔 111 毫秒。额外受力明细和原始提交回执缺测。独立组已登记通过 9/9，第 10 轮在候场。

#### 12 月 13 日验载连接复用与固定四步受力复核上线待测

[新版资格控制器](../../../scripts/bench/stage_s2_state_seed.py)沿用 a22 的定位和导航取帧，在同一次 VerifyToolLoad（验载）或 LiftHeldObject（起升）内复用网络连接。每个采样都发新请求，核对机器人、场景代次和递增的观测时刻，退出即关闭连接。沿用已有的 [载荷采样实现](../../../scripts/bench/stage_load_probe.py)，要求本地单调时钟和传感器时间均覆盖稳定区间。保留 20 毫秒采样间隔、120 毫秒验载和起升前稳定、500 毫秒抓取验证、1.5 秒采集上限。原有内核保护与预算不变。目标是减少重复建立连接的处理器耗时，能否避免过载需看新客机的周期记录。

[固定四步复核](../../../scripts/bench/audit_matched_s2.py)按真实搬运代次及执行、动作、调用和能力名关联实际终态，重复取帧需次数吻合且结果一致，缺失的终态不补写。离线回查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-state-v3-offline-regression.json -->对 a22 空闲和满载各 71 条终态核对成功，删减一条的临时测试样本均被拒绝，既有判定不变。另用历史连续搬运的两组各两箱受力数据回查，三箱满足全部观察窗。独立组旧资格 r6 第一箱首次验载有读取晚于期限 9.869 毫秒，虽动作终态为成功，新增严格复核仍标为未通过，保留安全重试和原始结果。此次回放不增加任何正式轮数。

a23 已交给共用场景锁排队，尚未验收。联合组空闲原句首对第一箱已返回，实测 245.952 秒、1.751 毫米，第二箱进行中，整对未计入。

#### 12 月 13 日联合组空闲原句首对完成并核对 169 个反馈周期

同一台 StarryOS 客机连续两次收到设计原句，调用真实 DeepSeek Flash，均实际执行导航、抓取、携物导航和放置。场景代次分别为 2 和 3。两箱共八个不同的执行编号，审批任务和实际执行一致，首箱首份计划缺显式机器人引用，第二箱三类引用齐全。按正式定义记 1/1 对，首箱的首份计划完整性仍缺证据。详见[逐箱原始结果](../实验数据/d2-opt2-matched/D2-formal-design-chain-idle-opt12-cycles-r1/design-formal.json)与复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r1-matched-s3.json -->。

| 箱 | 输入到首案就绪（秒） | 审批至首次运动（秒） | 全程（秒） | 双侧接触样本 | 抬升（毫米） | 携物（秒） | 释放后稳定（秒） | 水平误差（毫米） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 16.849 | 19.946 | 245.952 | 2866 | 316.849 | 100.844 | 41.130 | 1.751 |
| 2 | 12.819 | 15.291 | 241.196 | 2955 | 316.793 | 104.151 | 41.021 | 2.123 |

每箱分别有 6073、5974 个轨迹样本，末帧双侧均已脱离，时钟复核无异常。每箱均有 4 个工作任务、21 条视觉记录、31 次门控许可。终态后采集（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r1-postflight/joined.json -->显示反馈与周期 87/87、82/82 逐一匹配，无未归属记录。按明确的周期释放时刻到结束计算，超过 20 毫秒的分别为 0/77、6/72，最大响应为 19.850、26.499 毫秒。两箱均无处理器预算超限或模式切换。处理器计账和用户可见响应时长分别统计。当前正式原句版本没有逐采样受力明细。

[五组进度与效果表](D2_五组实验完成情况与效果_20261213.md)已同步。首对独立组与联合组用时中位数分别为 204.81 与 243.57 秒，落点中位数分别为 1.918 与 1.937 毫米。每组只登记一对，尚不足以推断调度对整箱耗时的因果影响。

#### 12 月 13 日独立组空闲固定四步十轮结束，第十轮起升中止

[正式第 10 轮](../实验数据/d2-opt2-matched/D2-formal-s2-fixed-opt2-feedback-r10/fixed-result.json)保留为失败。导航用时 11.891 秒，抓取在 36.319 秒后进入等待处理，全程 48.254 秒。未执行携物导航或放置。独立组空闲固定通过 9/10，成功箱用时中位数 172.79 秒，落点中位数 1.611 毫米。联合组为 10/10、191.01 秒、1.860 毫米。成功样本数量不同，需同时报告成功率。本工况不再补跑正式箱。

起升停止核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s2-fixed-opt2-feedback-r10-lift-stop.json -->显示，抓取执行编号为 `rex-5d51ee4a-e923-4103-8af6-daa69b3d0a1d`。验载与起升前分别有 5 次及 7 次采样，首末采样开始时刻相隔 128.856 和 190.324 毫秒，原始受力缺测，不能确认逐次是否达标。视觉门控准入，帧龄上界 621.371 毫秒。实际起升命令从启动到取消状态更新相隔 280.659 毫秒，错误码 `LOAD_UNSTABLE_DURING_LIFT` 表示起升期间载荷不稳。随后保持动作成功，末帧仍双侧接触。抬升仅 2.986 毫米，未释放，末帧距目标 1208.311 毫米不计为落点误差。

起升命令接收后的 58 个轨迹样本均有双侧接触。接触标记不能证明钩力、夹紧力和支持方向合格。运动中检查会在传感故障、过载或承载条件连续不满足 120 毫秒时停止，现有记录无法区分三者。[原始动作终态](../实验数据/d2-opt2-matched/D2-formal-s2-fixed-opt2-feedback-r10/motion-terminals.json)与逐步复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s2-fixed-opt2-feedback-r10-matched-method.json -->已归档。优先利用已登记的同条件资格流程收集受力，避免额外正式试次。

#### 12 月 13 日两组 a23 镜像及登记核对，补采起升动作观测

已核对两组各两项资格登记（本机记录）<!-- build/bench/D2-opt2-integration/placement-state-v3-repair/registered.json -->。与各自 a22 对照，内核、底层磁盘、原始求解器摘要均一致。变动限于载荷读取、受力记录、起升动作处理三个模块。仅联合组使用调度反馈，均未加入额外恢复读数。四项均尚待实跑，正式第 4 至 10 轮未放行。

为区分起升前稳定与起升中失稳，[终态读取脚本](../../../scripts/bench/read_motion_terminals.py)从测量结束时原本已取得的执行事件中筛选起升观测。只保留同一执行、动作与场景代次的左右传感读数、时刻、已知原因和负载标记，不增加请求或动作。对已存 5 个真实采样按事件格式进行解析检查，重复数据去重、跨动作和代次排除均通过。实跑前不能确认平台会返回多少条运动中观测，空数组按缺测处理。

#### 12 月 13 日联合组空闲原句单箱第 2 轮受宿主睡眠中断

实测终态（本机记录）<!-- build/bench/D2-formal-design-single-idle-opt12-cycles-r2/design-formal.json -->为失败。真实 DeepSeek Flash 首份计划 8.799 秒就绪，三类引用和审批匹配。已完成导航、抓取、携物导航三个不同执行，放置前模型接口请求超时，未产生第四个执行编号。15 条物理命令，轨迹 10823 点，其中 9171 点双侧接触。抬升 316.784 毫米，末帧保持且双侧接触，尚未放置，无落点误差。3 个工作任务、14 条视觉记录、20 次放行和 74 个周期，缺少终态后反馈与逐次受力。

时钟审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt12-cycles-r2-sleep-review.json -->显示第 3392 至 3393 个样本之间，单调时钟仅过 5.059 毫秒，场景时间却跨越 1133.565 秒。Windows 系统事件 42 记录按键或合盖睡眠，唤醒事件 1 与恢复采样时刻吻合。接口超时发生在此后，无法单独认定云端故障。439.495 秒为运行程序记录的单调计时，排除出正式速度对比。

[接续脚本](../../../scripts/bench/reconcile_design_sleep.py)先检查原试次已失败、无未确认执行且客机和场景已释放，保存原始失败与登记快照。获得共用场景锁后才将受睡眠干扰的试次转入诊断台账，在全新目录复测同一正式轮号。原请求不重发，独立组正常运行期间发生的起升失败仍计入正式结果。

#### 12 月 13 日联合组 a23 空闲固定四步通过，核实分步释放时的剩余承载

四步实跑及复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a23-qualification-method.json -->使用一颗虚拟处理器、4096 兆字节内存和 3 秒求解预算。四步分别用时 11.820、74.794、47.896、69.463 秒，含间隔共 204.103 秒。24 条命令、4 个工作任务、52 次图像缓冲导入。轨迹共 5038 点，双侧接触 2803 点，抬升 316.840 毫米，携物 100.061 秒，释放后稳定 37.171 秒，水平误差 2.003 毫米。导航两次命令到达时帧龄 60.745 和 87.212 毫秒，均只提交和执行一次，5 次定位最大帧龄上界 166.551 毫秒。

载荷和调度复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a23-motion-load.json -->中 91 个反馈样本均带受力并对应内核周期。验载 48 次读数有 40 次复用连接，仍全部取得新状态，处理器时间中位数 1.175 毫秒，最大 4.076 毫秒，无超支或保护切换。起升前连续稳定 126、152 毫秒，传感器时间跨度 129.1、152.7 毫秒，合格样本钩力最低 12.474 牛顿，夹紧力最低 18.721 牛顿。两次抓取验证为 516、506 毫秒，均在 1.5 秒期限内。动作执行中另取到每次起升各一条双侧终态观测，无法据此还原全程连续受力。

首次审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a23-pre-release-audit/reason.json -->要求所有验载均可见双侧，错误拒绝了放置阶段先释放一侧后核查另一侧的正常动作。两次释放命令相隔 1.293 秒，期间最后一次验载的 6 条读数仅有右侧。对应的 4 个物理轨迹点均为左侧已脱离、右侧仍接触。[修正后的复核](../../../scripts/bench/audit_matched_s2.py)仅在同一放置执行、两次释放均成功、先后顺序和采样时刻吻合且轨迹证明另一侧已脱离时接受单侧验载。起升、抓取和其他阶段仍要求双侧。原始现场数据未改，错误侧别、错误执行、缺轨迹及起升或抓取单侧等反向样例均被拒绝。独立重算与新回执一致。当前仅此一项通过资格，联合满载在运行，另外两项在后。

#### 12 月 13 日联合组 a23 满载起升前视觉门控拒绝

本次资格记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a23-qualification-method.json -->实跑 193.198 秒。导航完成，抓取进入等待，仍双侧接触。抬升仅 0.366 毫米，未进入携箱导航和放置，无有效落点。后台规划已完成 2927 批共 70248 条路径，浏览器采样 498 条，无法证明四步全程干扰有效。由于没有完成四步，控制器未生成完整分发审计。补充审计已将此类缺失回执明确记为未通过，避免读不到文件时中断。

载荷证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a23-motion-load.json -->显示验载第二次左钩力一度降至 0.26 牛顿，低于 1 牛顿门槛。稳定计时重新开始，随后验载连续稳定 192 毫秒，起升前连续稳定 375 毫秒。7 个真实样本全部匹配内核记账，处理器最大计账 6.463 毫秒，未超支。尚未运行到上次过载出现的携物导航末段。

起升帧龄分解（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a23-lift-age.json -->对上抓取执行 `rex-b69f69ca-d399-449d-8eb2-ca7300d85c7e`。起升沿用已有深度帧，宿主服务时该帧已存在 769.362 毫秒，客机请求往返 1048.188 毫秒，收帧至检查又过 1.513 毫秒。保守上界为 1819.064 毫秒，超过 1500 毫秒，内核拒绝。起升实际提交 0 次，物理执行 0 次，已确认保持。该上界并不代表帧的确切年龄。下一版沿用相同阈值，在起升命令准备好后申请新帧。

另已核对宿主睡眠中断原始登记与快照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt12-cycles-r2-clock-retirement/retirement.json -->。原失败单列诊断，联合组原句单箱第 2 轮在新目录 r2-a2 复测，同工况的正式目标仍为 5 轮。

#### 12 月 13 日联合组原句单箱第 2 轮独立复测已提交，云端连接超时

同轮新目录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt12-cycles-r2-a2-network-failure.json -->中原句已由服务器确认，30.898 秒后首个聊天模型请求出现连接超时。未生成可审批计划、工作流或物理命令，无法计算端到端成功用时和落点。769 个样本的时钟正常，计为一次正式失败，联合组原句独立单箱 1/2。保留另一次睡眠中断的原始记录作为诊断。不会再次补第 2 轮。

Windows 能连通相同服务，WSL（适用于 Linux 的 Windows 子系统）唤醒后无外网路由，直接连接两个已解析地址均返回网络不可达，路由查询进程阻塞。内核同期报告虚拟网卡子通道内存分配失败。用户已允许在当前试次结束、恢复点存盘后重启子系统并恢复队列。

[起升改动](../../../scripts/bench/stage_s2_lift_seed.py)已进入 a24 成对资格流程。仅改变起升命令与对应深度图的请求次序，先满足真实载荷预检并暂存命令，再取新帧、经内核检查并以原编号提交。保留 1.5 秒帧龄上限、载荷和抓取稳定窗口、原始求解器及资源。

#### 12 月 13 日联合组 a24 空闲资格实测与重启后的恢复核验

空闲实测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a24-qualification-method.json -->的四步分别耗时 13.684、72.720、47.634、68.610 秒，全程 202.751 秒。双侧接触 2768 个采样点，抬升 316.756 毫米，携物 97.114 秒，释放后稳定 39.114 秒，水平误差 1.947 毫米。24 条实际命令、4 个工作任务、52 次图像缓冲导入。两次起升在命令暂存后获取新深度帧，客机检查帧龄上界分别为 94.988、113.107 毫秒，到达宿主物理入口为 93.450、108.707 毫秒，每次提交与物理执行均各一次。该项仅证明空闲资格通过，不能推出满载表现。

受力和调度（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a24-motion-load.json -->逐一对应 95 个反馈周期，无预算超支或保护切换。两次起升前连续稳定 130、151 毫秒，合格采样钩力最低 7.168 牛顿，夹紧力最低 18.046 牛顿。抓取确认分别稳定 520、522 毫秒，所有检查均满足 1.5 秒期限。起升运动中各记录一条终态观测。开爪、闭合和释放未采用此次专用于起升的暂存机制，其额外传输审计未通过，分开记录。轨迹物理释放和稳定均通过。

**网络恢复**　确认客机与场景均已释放后才保存恢复点（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/network-resume-20261213/checkpoint.json -->，按授权重启 WSL。核对 9 份状态文件摘要、8 个镜像文件的编号及大小、两组新镜像摘要。重新加载 KVM（Linux 内核虚拟机模块），仅为实验账户恢复设备权限，已验证能创建虚拟机。与 DeepSeek 接口完成 TLS 1.3（传输层安全协议）握手，未额外提交模型请求。

首次续跑时发现共享 MuJoCo 服务未启动，本地 8036 端口拒绝连接。此时无客机、场景或实验提交，已保留启动失败记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/network-resume-20261213/initial-host-idle-failure.log -->。用原仓库的 `build/start_mujoco.sh` 恢复共享服务，确认空闲后，启动联合 a24 满载资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/network-resume-20261213/runtime-ready.json -->。原句队列（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/network-resume-20261213/resume-design.json -->已核对失败的第 2 轮计入分母，下一项为联合组空闲连续两箱第 2 对，等候同一场景。

#### 12 月 13 日联合组 a24 严格满载资格通过，四步均有实际干扰

联合满载审核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a24-qualification-method.json -->通过。四个执行编号均不同，收到 24 条物理命令、4 个工作任务和 54 次图像缓冲导入。轨迹 10858 个采样点，5832 个双侧接触点，抬升 316.610 毫米，携物 204.204 秒，释放后稳定 52.978 秒，水平误差 1.659 毫米。轨迹时钟无异常。与空闲对照的内核、客机资源、镜像、运行时与 3 秒求解预算一致。

| 步骤 | 空闲用时（秒） | S4 用时（秒） | 负载使本次用时增加（秒） | 时段内实际计算的规划批次 | 浏览器采样 |
|---|---:|---:|---:|---:|---:|
| 导航至箱体 | 13.684 | 44.498 | 30.814 | 874 | 111 |
| 抓取 | 72.720 | 162.809 | 90.089 | 2729 | 403 |
| 携箱导航 | 47.634 | 95.397 | 47.763 | 1563 | 236 |
| 放置 | 68.610 | 136.289 | 67.679 | 2425 | 338 |

四类干扰证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a24-load-and-motion.json -->显示，4 个处理器压力线程在动作时段累计消耗处理器时间 199.620 秒，缓冲压力持有 2 兆二进制字节。后台 2 个规划线程在全轮计算 7790 批共 186960 条路径，表中各动作内严格匹配 7591 批。浏览器完成场景快照 221 次、状态读取 849 次和完整三维模型读取 19 次，另有 2 次请求中止记录，四步均通过干扰重叠检查。a22 放置时规划停算的现象在本次没有重现。

受力与周期（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a24-motion-load.json -->共 29 个反馈与内核周期逐条对应，未发生处理器预算超支或保护切换。起升前连续稳定 158、212 毫秒，传感器时间跨度 162.3、165.8 毫秒，合格样本最低钩力 7.287 牛顿、夹紧力 15.662 牛顿。两次抓取验证稳定 569、828 毫秒，均未越过 1.5 秒时限。起升时内核计算的帧龄上界为 211.629 和 554.261 毫秒，命令到达宿主时为 239.342 和 556.241 毫秒，均为一次提交、一次执行。五次定位帧龄上界最大 722.826 毫秒。开爪、闭合与释放的额外命令暂存审计仍未通过，物理释放和起升前验证已通过。

同版对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a24-paired-comparison.json -->的空闲总时长 202.751 秒、满载 439.597 秒，满载约为空闲的 2.17 倍。抓取与放置合计占四步增加用时的 66.8%。在有明确周期释放时刻的反馈中，空闲 3/83、满载 17/19 的响应超过 20 毫秒，满载响应中位数 80.066 毫秒，最大 328.056 毫秒。处理器预算未超支不能证明响应按期。此组只完成空闲与满载各一次资格，未增加正式轮数，也不足以区分单个优化的贡献。

#### 12 月 13 日独立组 a24 空闲通过，补核三箱抓取和释放回执

独立 Opt2 空闲资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a24-qualification-method.json -->通过。固定四步依次用时 11.809、61.308、43.388、58.065 秒。端到端共 174.695 秒，双侧接触 2,337 个采样点，抬高 316.797 毫米，持物 84.445 秒，落地后稳定 30.817 秒，平面误差 1.028 毫米。共 24 条主机动作、4 个能力任务、52 次图像缓冲导入。102 条受力反馈对应 0 个调度作业，符合独立组关闭周期调度的配置。92 个记录了周期释放时刻的样本有 5 个响应超过 20 毫秒，最大 81.212 毫秒。

受力记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a24-motion-load.json -->显示两段起升前连续稳定 157、139 毫秒，起升后抓握确认 530、528 毫秒。起升阶段合格样本的最低钩力 7.75 牛、最低夹紧力 18.92 牛。按执行编号核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a24-motion-ownership.json -->确认两次起升各提交一次、执行一次，客机估算帧龄上界 86.768、83.835 毫秒，主机收令时实际帧龄 83.123、79.974 毫秒。

**证据范围**　独立空闲、联合空闲（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a24-motion-ownership.json -->和联合满载（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a24-motion-ownership.json -->三次均核对开爪、闭爪、起升、释放共 8 条动作。每条都通过视觉门控，有运行时确认、对应成功终态和唯一物理回执。开爪、闭爪与释放沿用原有发送方式，没有单独的预提交回执，因此这三类补充审计的 `verified` 为假，不能据此宣称它们也验证了分阶段提交。保留原结果。上述三箱均为版本资格，正式固定满载仍为各组成功 2 次、失败 1 次。

#### 12 月 13 日独立组 a24 满载完成了物理搬运，但第二次释放收令超龄

四步实测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a24-qualification-method.json -->共 628.659 秒，导航、抓取、携物导航、放置分别用时 68.531、251.698、90.819、216.903 秒。轨迹 15,529 点，双侧接触 7,753 点，抬高 316.639 毫米，持物 270.515 秒，落地后稳定 71.045 秒，平面误差 1.102 毫米。24 条动作、4 个能力任务、54 次图像导入。逐步核验的四类干扰（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a24-load-and-motion.json -->均存在，各步有 857、3,914、1,549、3,439 批规划实际执行。

起升和受力（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a24-motion-load.json -->核对到 26 条受力样本、0 个调度作业。起升前稳定 326、208 毫秒，起升后确认 555、532 毫秒。两段起升分别只提交并执行一次，主机收令时帧龄 578.147、663.987 毫秒。16 个明确记录释放时刻的周期响应均超过 20 毫秒，最慢 382.184 毫秒。

**资格不通过。** 逐命令判定（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a24-release-age.json -->中仅放置执行 `rex-cdcf1a1e-d0d0-477f-b44a-45eeb5a974d9` 的第二次释放不匹配。第 893 帧发出时已生成 515.053 毫秒。客机取帧往返 922.143 毫秒，验证再用 16.954 毫秒，内核检查时上界为 1,454.150 毫秒。主机从发帧到收令实际经过 1,026.070 毫秒，按主机同一时钟测得帧龄 1,541.123 毫秒，超过 1,500 毫秒限制 41.123 毫秒。这两个时间窗口有重叠，不可相加。该命令走旧夹爪发送路径，没有暂存回执，主机未将深度帧与该命令绑定，动作实际执行一次。保留失败与原始轨迹，不重发释放。a24 共通过 3/4 项资格，两组正式满载仍各为 2/3。下一步给夹爪接入新帧与单次提交并重做同条件资格验证。

#### 12 月 13 日独立满载释放超龄修复及联合原句第二对首箱

固定四步的新镜像版本 `placement-jaw-v5` 沿用起升已经使用的通道。每条开爪、闭爪和释放命令在执行前先上传，主机按场景、代次、机器人和命令编号绑定请求后新生成的深度帧。客机内核检查通过后沿原连接提交一次，主机在实际接收时复查 1,500 毫秒上限。旧路径把取帧后的完整发送开销留在余量中，主机没有绑定帧可供复查。此次同时覆盖三种夹爪动作，杜绝同一问题转移到另一条夹爪命令。没有调整物理条件、求解时间、夹持参数、负载或正式轮次。

[镜像及试次登记脚本](../../../scripts/bench/stage_s2_jaw_seed.py)先等场景空闲，按独立组空闲、独立组满载、联合组空闲、联合组满载登记四项资格。此前失败在第二组末尾，旧登记程序只会处理第一组失败。新程序只撤下未提交的旧资格，原先四个 a24 测量目录及判定均保留。已重新运行调度命令检查和同轮次核对，四份 a24 结果均与原记录一致。[发送审计](../../../scripts/bench/audit_fixed_dispatch.py)对新版逐条要求开爪、闭爪、起升、释放各两次，且同一帧、同一连接、唯一提交与物理回执一一匹配。[同轮次复核](../../../scripts/bench/audit_matched_s2.py)同时要求四种动作审计通过。仅提交了接续程序（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-jaw-v5-change/submitted.json -->，效果待实测。

**网络恢复后的实际模型证据**　[联合空闲原句第二对首箱](../实验数据/d2-opt2-matched/D2-formal-design-chain-idle-opt12-cycles-r2/box-01/design-box.json)使用 `placement-worker`，模型为 `deepseek-flash`，10 次调用共 72,802 个词元，词元是模型计量输入和输出的单位。原句、在线模型、四个执行编号、物理终态与内核机制均通过。端到端 213.659 秒，双侧接触 2,525 点，抬高 316.798 毫米，持物 90.492 秒，落地后稳定 38.099 秒，误差 1.543 毫米。首案缺机器人和目标槽位的显式引用。87 个调度周期、31 次门控放行，旧版缺逐次受力文件。箱级核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r2-box-01-observed.json -->不单独增加正式对数，首案与审批的完整比对等整对释放后复核。

#### 12 月 13 日联合空闲原句连续搬运第 2 对正式通过

[正式回执](../实验数据/d2-opt2-matched/D2-formal-design-chain-idle-opt12-cycles-r2/design-formal.json)和原句、审批、轨迹核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r2-matched-s3.json -->确认同一台客机连续完成两箱，场景代次更新，无时钟跳变。联合空闲现为 2/2 对通过，目标 5 对。已测 4 箱的耗时中位数 232.007 秒，平面误差中位数 1.647 毫米。此次为真实 DeepSeek Flash 正式实验，与固定四步新版资格分开计数。

| 指标 | 第一箱 | 第二箱 |
|---|---:|---:|
| 模型调用次数 | 10 | 13 |
| 输入至首份可审批计划（秒） | 10.503 | 12.623 |
| 审批至首次运动（秒） | 14.166 | 14.959 |
| 原句至完成（秒） | 213.659 | 222.818 |
| 双侧接触点数 | 2,525 | 2,688 |
| 最大抬高（毫米） | 316.798 | 316.865 |
| 持物（秒） | 90.492 | 95.372 |
| 释放后稳定（秒） | 38.099 | 37.655 |
| 落点平面误差（毫米） | 1.543 | 1.362 |
| 物理命令回执与执行编号对应 | 24/24 | 24/24 |
| 内核调度作业匹配 | 87/87 | 126/126 |
| 有明确释放时刻的周期中响应超过 20 毫秒 | 4/75 | 4/116 |

首箱审批时保留首案内容，执行中的机器人分配明确，但首案缺机器人与槽位的显式引用，故首案完整性证据不足。第二箱首案引用完整。两个工作流共 8 个不同的执行编号，逐条回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r2-physical-gates.json -->显示 48 条物理命令各执行一次，主机帧龄最大 599.284 和 614.425 毫秒。两箱终态均已释放。终态补采（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r2-postflight/joined.json -->核对到 213 个调度周期，内核超预算与切换次数均为 0。该正式版本没有记录逐次受力，也未给夹爪和起升使用预提交。该项证据缺失保留，不能用新版资格的测量填补。

**a25 镜像与队列核验**　两组镜像（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-jaw-v5-change/sealed.json -->已在上一对归档后生成并重新校验摘要。与 a24 相比，仅 `managed_gate` 和 `managed_clearance_transport` 两个模块内容变化，两组新模块的摘要相同，内核、原版求解器均未改变。四项资格（本机记录）<!-- build/bench/D2-opt2-integration/placement-jaw-v5-repair/registered.json -->已登记。a24 记录和全部正式试次顺序均保留。场景由先排队的独立组空闲原句单箱第 2 轮使用，固定四步资格在该箱完成、场景释放后自动开始。

#### 12 月 13 日独立组空闲原句单箱第 2 轮正式通过

本轮原句与审批（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt2-feedback-r2-matched-s3.json -->采用 `placement-worker`。DeepSeek Flash 实际调用 10 次、72,069 个词元。首个可见文本用时 9.960 秒，原句输入到可审批计划用时 10.595 秒，审批后 11.817 秒首次运动。首份计划明确了物体，缺机器人和目标槽位的显式引用。首案即获批，获批内容与实际任务分配匹配。工作流 `wf-a67b9c53-1d26-4182-a026-ee5e1a2befad` 的四个执行编号均对应完成终态。首案完整性单列缺证。

物理轨迹和命令（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt2-feedback-r2-physical-gates.json -->显示 2,334 个双侧接触样本，最大抬高 316.805 毫米，持物 83.698 秒，释放后稳定 33.162 秒，终态两侧均已脱离，落点平面误差 1.678 毫米。端到端用时 191.981 秒，时钟核对无异常。24 条物理命令均与执行编号匹配且各执行一次，主机收令时帧龄最大 640.419 毫秒。4 个能力任务、21 条视觉记录、31 次门控放行。

终态补采（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt2-feedback-r2-postflight/joined.json -->得到 93 条反馈、0 个调度作业，符合独立组设置。81 个有明确释放时刻的周期中 3 个响应超过 20 毫秒，最大 30.085 毫秒。原句版本缺逐次受力记录，夹爪和起升未使用新版本的预提交机制。本项计划 5 箱，已测 2 箱均成功，中位耗时 208.312 秒，误差中位数 1.929 毫米。与同客机双箱分别计算。固定四步 a25 独立空闲资格已取得场景锁，实际镜像摘要与登记一致。

#### 12 月 13 日独立组 a25 空闲资格通过，八条工具命令逐条验证

固定四步空闲结果（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a25-qualification-method.json -->中，导航、抓取、携物导航、放置分别用时 12.468、61.749、44.256、61.068 秒，端到端 179.659 秒。记录 4,442 个轨迹点，双侧接触 2,381 点，抬高 316.774 毫米，持物 84.954 秒，释放后稳定 34.985 秒，落点误差 1.787 毫米。实际使用 1 个虚拟处理器、4,096 MiB 内存、KVM 硬件虚拟化和 3 秒求解预算，随机种子 7。

同组空闲对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a25-paired-tools.json -->以主机收令时距离深度帧产生的时间为准。开爪、闭爪、起升和释放各 2 条，8 条全部绑定请求后新产生的帧，每条只提交并执行一次。两条释放命令的帧龄由 a24 的 519.33、304.76 毫秒降至 a25 的 107.82、104.45 毫秒。八条中的最大帧龄为 214.99 毫秒。两次空闲测量中，新版整箱多用 4.964 秒，误差增加 0.759 毫米。只凭这两个样本无法判断总体性能变化，满载下的超龄问题需要原条件复测。

受力复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a25-motion-load.json -->有 85 条反馈、0 个调度作业。两次起升前确认连续稳定 123、126 毫秒，起升后抓握确认 516、529 毫秒。起升阶段合格样本的最低钩力 8.50 牛、最低夹紧力 16.55 牛。75 个有明确释放时刻的周期中 4 个响应超过 20 毫秒，最大 25.843 毫秒。24 条物理命令、4 个能力任务、52 次缓冲导入。两次导航分别只有一条提交和物理回执。五次定位和全部工具动作审计通过。四项版本资格已通过一项，正式满载统计保持不变。

#### 12 月 13 日独立组 a25 严格满载在起升前停止，释放尚未测到

资格回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a25-qualification-method.json -->保留为失败。导航完成，抓取阶段执行 `rex-aa22c453-6eed-44e5-a7d0-13183b05d247` 返回 `LOAD_NOT_STABLE`，表示起升前没有连续满足双侧受力条件。安全保持成功。188.428 秒内有 4,670 个轨迹点、464 个双侧接触样本，最大竖直位移 2.772 毫米，未发出起升命令，未携物、未释放，落点缺测。开爪和闭爪四条命令（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a25-paired-tools.json -->各一次提交、一次执行，主机帧龄均低于 500 毫秒。a24 释放超龄在严格满载下能否消除仍需验证。

按原始测量时间重放（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a25-prelift-replay.json -->发现，前一次验载 8 次读数后通过，起升前重新读取 16 次。夹紧力一直在 18.04 至 20.01 牛之间，但第 2、5、8、11、13 次左钩接触消失且钩力为零，第 14、16 次右钩出现同样现象。连续区间被打断，双时钟同时满足的最长时长只有 93.468 毫秒，低于 120 毫秒。末次读取超过 1.5 秒截止时间 45.278 毫秒，未被采纳。保持原始门槛，不能用普通接触标志、夹紧力或相邻的合格读数替代连续双钩受力。

状态与计时数据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a25-motion-load.json -->显示，起升前 16 次状态请求合计 1,133.439 毫秒，单次中位数 61.538 毫秒，而线程消耗的处理器时间合计仅 17.841 毫秒。请求时间包含客机等待调度、通信和宿主处理，尚不能将延迟全归因于网络。下一步在不缓存任何传感状态的前提下，分段测量请求耗时并移除同次检查中重复复制的静态工具描述。该改动只针对采样开销，无法保证物理钩接触持续。保留本次失败，另用新目录复测。

#### 12 月 13 日 a26 状态读取计时和原句连续第二对首箱

[新版客机镜像生成脚本](../../../scripts/bench/stage_s2_load_seed.py)对每次真实状态请求增加发出、读到响应头、读完响应体三个时间戳。结合请求开始和完成时刻，可区分请求发送阶段、等待响应头和接收响应体耗时，客机调度等待可能出现在任何一段。工具型号来自启动时核对的静态能力表。[生成镜像时](../../../scripts/bench/stage_hold_first_seed.py)将工具描述的深复制从每次状态读取改为每个验载或起升检查复制一次。工具状态、接触、钩力、夹紧力、场景代次和测量时刻仍逐次读取。没有去除任何不合格样本。

离线检查验证两组的受力判定、每轮等待、时限和失败处理代码保持一致。重放两份独立组 a25 记录与原判定相同，空闲通过、满载失败。新增分段计时必须有序并对应每个实际读数。新资格任务（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-load-v6-change/submitted.json -->已提交，等当前双箱结束后获取场景锁，测试前不能断言消除了钩力波动。该优化的直接作用限于降低重复处理开销，物理模型和采样间隔不变。

[独立组空闲原句第 2 对首箱](../实验数据/d2-opt2-matched/D2-formal-design-chain-idle-opt2-feedback-r2/box-01/design-box.json)已完成，DeepSeek Flash 调用 11 次，82,613 个词元。四步用时 195.727 秒，双侧接触 2,363 点，抬升 316.755 毫米，持物 84.711 秒，释放后稳定 33.735 秒，误差 1.857 毫米。首份计划引用了物体和目标槽位，缺机器人引用。第二箱仍在运行，正式对数待两箱共同归档。[正式测量统计](../实验数据/d2-opt2-matched/D2-opt2-integration/formal-coverage-audit.json)已按现有矩阵核对，独立、联合分别登记 17、19 箱，包含有效失败。

#### 12 月 13 日独立组空闲原句第二对归档，两组均已完成两对

[第二对正式回执](../实验数据/d2-opt2-matched/D2-formal-design-chain-idle-opt2-feedback-r2/design-formal.json)确认同一台 StarryOS 客机依次完成两箱，场景代次更新、四步终态、审批和时钟检查均通过。两份首案都引用物体和目标槽位，均缺显式机器人引用。获批计划与执行任务匹配，首案完整性列为缺证。

| 逐箱实测 | 第一箱 | 第二箱 |
|---|---:|---:|
| DeepSeek Flash 实际调用 | 11 次 | 14 次 |
| 输入到可审批计划 | 10.922 秒 | 10.420 秒 |
| 审批到首次运动 | 16.089 秒 | 15.364 秒 |
| 输入至完成 | 195.727 秒 | 201.642 秒 |
| 双侧接触 | 2,363 点 | 2,410 点 |
| 抬升高度 | 316.755 毫米 | 316.782 毫米 |
| 持物时间 | 84.711 秒 | 84.773 秒 |
| 释放后稳定 | 33.735 秒 | 36.356 秒 |
| 平面误差 | 1.857 毫米 | 1.559 毫米 |
| 主机收令时最大帧龄 | 661.099 毫秒 | 673.414 毫秒 |
| 有释放时刻的周期中响应超过 20 毫秒 | 4/72 | 2/123 |

执行编号及物理回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt2-feedback-r2-physical-gates.json -->中 8 个执行编号各自关联实际动作，两箱共 48 条物理命令，均只执行一次，最终两侧均脱离。补采反馈（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt2-feedback-r2-postflight/joined.json -->为 82、135 条，对应 0 个调度作业，符合独立组设置。原句版本 `placement-worker` 缺逐次受力证据，不能据此判定每次钩力与夹紧力。当轮审批与模型核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt2-feedback-r2-matched-s3.json -->和[正式矩阵汇总](../实验数据/d2-opt2-matched/D2-opt2-integration/formal-coverage-audit.json)均已更新。两组各已登记 19/45 箱，含各自有效失败，资格试次不计。两组原句双箱均通过已测的两对，各还差空闲 3 对、满载 5 对。

**新版试次登记**　两箱释放后完成两个镜像的来源核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-load-v6-change/sealed.json -->，与 a25 相比仅网络传输模块 `managed_clearance_transport` 和受力读取模块 `tool_load` 有变化。内核、视觉门槛、原版求解器一致。原 a25 独立组两份实测保留，仅撤下两项未启动的旧版联合组资格。已登记 a26 四项资格（本机记录）<!-- build/bench/D2-opt2-integration/placement-load-v6-repair/registered.json -->，未更改正式轮次和顺序。独立空闲原句单箱第 3 轮先取得场景，a26 在其后。

#### 12 月 13 日独立组空闲原句单箱第 3 轮通过

原句和执行核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt2-feedback-r3-matched-s3.json -->确认真实 DeepSeek Flash 调用 11 次，共 81,251 个词元。输入至首个可见文本 9.827 秒，至可审批计划 11.014 秒，审批至首次运动 12.735 秒，整箱 201.041 秒。首案缺显式机器人引用，已引用物体和目标槽位，实际任务分配与获批内容匹配。工作流 `wf-dba97e6e-2958-49da-9535-bdd4c93d741f` 的四个执行均完成，时钟核验通过。

物理轨迹与命令（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt2-feedback-r3-physical-gates.json -->显示双侧接触 2,426 个样本，抬高 316.672 毫米，持物 87.346 秒，释放后稳定 35.360 秒，平面误差 1.747 毫米，终态双侧脱离。24 条命令均有对应执行编号且只执行一次，主机帧龄最大 638.265 毫秒。反馈复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt2-feedback-r3-postflight/joined.json -->有 72 条反馈、0 个调度作业，符合独立组配置。62 个明确记录释放时刻的周期中有 5 个响应超过 20 毫秒，最大 23.079 毫秒。原句版本缺逐次受力，分阶段提交的补充检查未通过。

独立组空闲单箱已通过 3/3，目标 5 次。耗时中位数 201.041 秒，落点误差中位数 1.747 毫米。按正式回执统计，独立组已登记 20/45 箱，联合组已登记 19/45 箱。a26 独立组空闲固定四步已启动，加载的镜像与预登记摘要一致。

#### 12 月 13 日独立组 a26 空闲资格通过，已取得状态请求分段实测

实测终态与计时（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a26-qualification-method.json -->确认导航 11.751 秒、抓取 62.454 秒、携物导航 43.830 秒、放置 63.172 秒。全程 181.334 秒，4,476 个轨迹样本中有 2,411 个双侧接触样本。抬升 316.761 毫米，持物 85.595 秒，释放后稳定 35.167 秒，平面误差 1.830 毫米。24 条物理指令、4 个能力任务、52 次图像导入。开爪、闭爪、起升、释放（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a26-paired-tools.json -->各有两条命令，每条绑定新帧、提交和执行各一次。主机收到两条释放时的帧龄为 101.973、102.451 毫秒。

逐次受力（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a26-motion-load.json -->共有 85 条反馈、0 个调度作业。两次起升前客机确认稳定 130、146 毫秒，对应传感时钟跨度 126.3、141.1 毫秒。起升阶段 11 次读取均有双钩接触，合格读数最低钩力 8.34 牛、夹紧力 16.46 牛。抓握复核稳定 522、519 毫秒。75 个具有释放时刻的反馈周期中无响应超过 20 毫秒，最长 19.566 毫秒。空闲单次通过不能证明满载稳定。

| 同组空闲读取对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a26-paired-read-costs.json --> | a25 次数 | a26 次数 | a25 线程处理器时间中位数 | a26 线程处理器时间中位数 | a25 请求耗时中位数 | a26 请求耗时中位数 |
|---|---:|---:|---:|---:|---:|---:|
| 验载 | 40 | 39 | 1.258 毫秒 | 0.847 毫秒 | 7.093 毫秒 | 8.157 毫秒 |
| 起升前检查 | 10 | 11 | 1.025 毫秒 | 0.633 毫秒 | 9.262 毫秒 | 8.003 毫秒 |

分段记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a26-request-timing.json -->有 50 次请求，时间戳均有序且未超过各自动作的时限。验载与起升前检查中，从请求发出到获取响应头分别占请求总时长的 91.1% 和 88.8%。这段时间包括宿主处理和客机等待调度。新版的线程处理器时间在本次对照下降，但整箱比 a25 空闲多用 1.675 秒，尚无整箱加速证据。a26 独立组严格满载接续运行。

#### 12 月 13 日独立组 a26 严格满载资格通过，等待联合组核验

固定四步判定（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a26-qualification-method.json -->与 17 项控制器检查均通过。整箱 600.704 秒，约 10 分 1 秒。抬升 316.575 毫米、持物 284.759 秒、释放后稳定 81.186 秒，平面误差 1.125 毫米。14,862 个轨迹点中双侧接触 8,184 点。24 条物理命令，4 个能力任务、54 次图像导入，23 条受力反馈、0 个调度作业，符合独立组设置。

| 步骤 | 实测秒数 | 比同版空闲增加的秒数 | 步内完成的规划批次 |
|---|---:|---:|---:|
| 导航 | 49.160 | 37.410 | 838 |
| 抓取 | 250.411 | 187.956 | 3,946 |
| 携物导航 | 94.962 | 51.132 | 1,624 |
| 放置 | 205.051 | 141.879 | 3,671 |

同版配对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a26-paired-comparison.json -->核对到客机、内存、磁盘、求解预算和运行时一致。满载整箱耗时为空闲的 3.31 倍。抓取与放置占四步新增耗时的 78.84%。各步负载证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a26-load-and-motion.json -->包括四个处理器干扰线程、2 MiB 常驻缓冲、两条规划线程和原生 Studio 浏览器。后台共完成 10,205 批、244,920 条路径，表中仅列完全落在单步执行区间的批次。

**两处原有问题本次均未出现。** 四种工具动作（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a26-motion-ownership.json -->各两条，均为唯一提交与唯一物理执行。主机收到两条起升命令时帧龄 342.424、632.376 毫秒，两条释放命令为 332.205、349.462 毫秒。原 a24 第二条释放 1,541.123 毫秒超限的失败仍保留。受力读数（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a26-motion-load.json -->中，两次起升前客机确认 446、510 毫秒，对应传感时钟 236.2、335.8 毫秒，起升前合格样本最低钩力 11.23 牛、夹紧力 17.39 牛。抓握确认 610、755 毫秒。

**采样局限与耗时**　每段起升前只有两次受力读取。两段窗口内的独立轨迹接触标志（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a26-lift-contact-windows.json -->分别为双侧 6/6、8/8，窗口末次读数至主机收令间的轨迹点也均保持接触。接触标志无法证明两次力读数间每一刻的钩力。a25 满载首段起升前读取 16 次，有 7 次单侧钩力归零。本次不能据此断言波动已彻底消失。请求分段统计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a26-request-timing.json -->显示验载和起升前请求中位耗时为 154.994、281.322 毫秒，发送完成至获得响应头占各自请求总时间的 50.8%、45.1%。13 个明确记录释放时刻的反馈周期均超过 20 毫秒，响应中位数 169.901 毫秒，最大 268.118 毫秒。整箱成功不能证明实时性。正式满载轮次仍为各 2/3。

#### 12 月 13 日联合组 a26 空闲资格通过，99 个受力反馈周期均匹配内核记录

同轮次核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a26-qualification-method.json -->确认导航、抓取、携物导航、放置分别用时 11.694、71.750、42.366、66.950 秒。整箱 192.869 秒，4,767 个轨迹点，双侧接触 2,585 点，最大抬高 316.738 毫米，持物 90.372 秒，释放后稳定 33.616 秒，落点误差 2.085 毫米。24 条物理命令、4 个能力任务、52 次图像缓冲导入。八条工具命令（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a26-motion-ownership.json -->各有一次提交和一次物理执行，释放时主机帧龄为 97.155、95.233 毫秒。

第一次起升前（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a26-feedback-latency.json -->共读取 11 次。第 3 次左钩、第 5 次右钩接触中断，均重置累计时间。此后连续 6 次合格才起升，第二段 6 次读数均合格。两次确认稳定 140、155 毫秒，对应传感时钟 141.6、151.1 毫秒。抓握确认稳定 526、512 毫秒。起升阶段合格读数（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a26-motion-load.json -->最低钩力 2.57 牛、夹紧力 19.11 牛。

分段计时（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a26-request-timing.json -->中 48 次验载和 17 次起升前请求均未超出时限，中位数分别为 6.998 和 7.357 毫秒。联合组有 99 次反馈与 99 个内核周期作业逐项匹配，处理器预算超限、注册拒绝和模式切换均为 0。87 个有明确释放时刻的周期中仍有 2 个响应超过 20 毫秒，最大 31.932 毫秒。两种计时范围不同。a26 当前 3/4 项资格通过，余下联合组严格满载，不计入正式成绩。

#### 12 月 13 日联合组 a26 严格满载通过，四项资格全部验收

四步实测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a26-qualification-method.json -->完成导航、抓取、携物导航、放置，分别用时 65.403、186.569、97.175、143.638 秒。全程 493.631 秒，约 8 分 14 秒。抬升 316.664 毫米，持物 207.879 秒，释放后稳定 60.104 秒，落点误差 0.871 毫米。12,195 个轨迹点，双侧接触 6,154 点。时钟未检测出异常，放置中最长采样间隔 0.677 秒，间隔两端均为双侧接触，期间状态没有插值或补齐。

受力与内核周期（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a26-feedback-latency.json -->中，第一次起升前 10 次读取的第 1、3、6、8 次有单侧钩力不足，均重新累计。最终连续确认 138 毫秒，传感时钟跨度 145.7 毫秒，距离时限尚余 119 毫秒。第二段 2 次读取，确认 232 毫秒，传感时钟跨度 164.4 毫秒。抓握确认 659、590 毫秒。合格起升读数（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a26-motion-load.json -->最低钩力 6.33 牛、夹紧力 15.64 牛。受力仍会间断，第二段只有两个读数，不能推断采样之间的力值。39 条反馈对应 39 个内核周期作业，处理器预算超限、注册拒绝和模式切换均为 0。29 个有明确释放时刻的周期中 25 个响应超过 20 毫秒，中位数 115.985 毫秒，最长 259.509 毫秒。

命令与干扰（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a26-load-and-motion.json -->核实 24 条物理动作、4 个前台能力作业、54 次图像导入。四种工具动作各两次，每条均绑定新帧并唯一提交、执行。两次释放主机帧龄 597.227、654.222 毫秒。四个阶段均有处理器、缓冲、后台规划、原生浏览器并发，步内规划 913、2,800、1,609、2,578 批。后台共 8,121 批，和前台合计 8,125 次加速授权均已完成。分段计时（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a26-request-timing.json -->中验载和起升前读取中位数为 110.838、105.898 毫秒，等待响应头分别占请求总耗时 62.7% 和 76.8%。

| a26 资格单次对照 | 独立 Opt2 | Opt1+Opt2 |
|---|---:|---:|
| 空闲耗时 | 181.334 秒 | 192.869 秒 |
| 空闲落点误差 | 1.830 毫米 | 2.085 毫米 |
| 严格满载耗时 | 600.704 秒 | 493.631 秒 |
| 严格满载落点误差 | 1.125 毫米 | 0.871 毫米 |
| 满载与空闲用时比 | 3.31 倍 | 2.56 倍 |

同版联合组配对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a26-paired-comparison.json -->显示，满载比空闲多出的四步用时中，抓取和放置占 63.83%。横向比较，满载联合组比独立组少用 107.073 秒，约 17.8%，空闲反而多用 11.535 秒。每个条件仅有一个资格样本，不据此推断稳定加速或单个机制的贡献。

**正式接续**　四份资格均重算通过。已为[接续程序](../../../scripts/bench/activate_s2_locate_formal.py)增加等待试次边界的选项。在仓库根目录执行一次 `python3 scripts/bench/activate_s2_locate_formal.py --apply --wait-for-scene`，只在拿到共享锁、没有活动客机并再次验证四份凭据后才更新两份排期。已有等候记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-load-v6-change/wait-for-activation.json -->，请勿重复提交。保留两组第 1–3 轮原判定，接续范围仅各自第 4–10 轮。

#### 12 月 13 日独立 Opt2 满载正式采图第 1 批的规划采样缺口

Opt2 满载采集彩色与深度图的 30 次调用都收到有效图像。第 8、9 次窗口内没有收到后台规划采样，两次严格判失败，保留原编号，耗时中位数只取其余 28 次。逐次回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-capture-opt2-feedback-r1-cohort-block.json -->。中位耗时 2.724 秒，范围 1.583–3.696 秒。彩色和深度各一帧，共验真 60 个不同图像句柄，合计 1,104,570 字节。内核导入增加 62 次，含后台持有并释放的两个缓冲。后台规划授权、完成和终态各 1,748 次，公共窗口内完整执行 1,604 次。底盘最大偏移为零，无运动命令。没有发生图像传输失败。

第 8 和第 9 次调用分别历时 1.732、1.773 秒。两次均有处理器、缓冲和浏览器样本。规划进程相同，宿主相邻两条回报相隔 6.451 秒，跨过两次调用。客机取样时刻只相隔 1.008 秒，下一条取样又相隔 5.818 秒。规划线程与宿主之间使用同步请求，时间差表明回报链路出现延迟，无法据此证明两个窗口的实际规划压力。保留批次失败和两条失败，队列停在人工复核点。独立组满载单能力已登记 120 次、通过 118 次。下一步核验可否只放行后续批次。

#### 12 月 13 日满载采样缺口审查及独立原句第三对首箱

旧调度器在已完整登记、含失败的批次前永久停止。新增 `scripts/bench/review_s4_pressure_gaps.py`，只处理正式采图、生成抓取候选这两类静态批次。逐次重建 30 条原始回执，复核任务编号唯一、功能、物理静止、四路负载、内核计数、队列排空、场景与客机退出及正式矩阵。仅允许经逐条确认的窗口采样缺失，完整记录及摘要值不变才可继续后续项目。`run_native_s4_queue.py` 和 `run_s4_priority.py` 均检查同一份审查文件。实测只登记第 8 次会被拒绝，同时确认第 8、9 次后待运行项指向联合采图。旧批次仍为失败，原成绩保持 28/30。未更改采样周期或计分规则。现场接续见 `ce-validation/reviews/s4-pressure-gap-dispatch/`。

独立原句第 3 对首箱由 DeepSeek Flash 生成计划，首案包含机器人、物体和目标。四个执行编号不同，双侧接触 2,339 个样本，最高抬升 316.8 毫米，末帧双侧脱离，耗时 199.193 秒、落点误差 1.648 毫米。未见时钟异常。旧版原句缺逐次受力文件，整对尚未登记。

#### 12 月 13 日独立空闲原句连续第 3 对正式通过与满载排期核验

同一客机的两份首案均按原句提交，机器人、物体和目标引用完整，审批内容与执行一致。DeepSeek Flash 调用分别为 11、12 次，输入至可审批为 12.754、12.555 秒。每箱四步完成，八个不同执行编号。三份审计及逐箱记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt2-feedback-r3-matched-s3.json -->相符。

| 箱序 | 用时（秒） | 双侧接触样本 | 抬升（毫米） | 持物（秒） | 释放后稳定（秒） | 落点误差（毫米） |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 199.193 | 2339 | 316.800 | 83.935 | 33.251 | 1.648 |
| 2 | 205.202 | 2483 | 316.827 | 89.035 | 33.669 | 1.693 |

双箱末帧均无双侧接触，无时钟跳变。每箱 4 个工作任务、21 条视觉记录、31 个门控放行。48 条动作命令全部匹配唯一宿主回执。逐项核对见命令记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt2-feedback-r3-physical-gates.json -->。独立组不启用联合调度，172 条反馈没有对应内核周期，符合组别配置。有明确释放时刻的 152 条中 5 条超过 20 毫秒。原句版本没有逐次受力文件，不能据此验证单次钩力、夹紧力和稳定窗口。累计 3 对 6 箱成功，单箱中位数 202.838 秒、1.775 毫米。

四项资格重新核对后，`activate_s2_locate_formal.py --apply --wait-for-scene` 在客机释放后完成切换。回读核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-load-v6-change/transition-verified.json -->确认两份排期只改动相同的 14 项，即两组各自的固定满载第 4–10 轮，原第 3 轮失败仍在。后续采用 placement-load-v6，未改物理参数、求解时间、负载、轮数及原始顺序。采图失败复核接续已生效，联合采图在联合原句单箱第 3 轮后等待场景。

#### 12 月 13 日联合原句单箱第 3 轮与满载采图接续

联合组使用真实 DeepSeek Flash 完成原句第 3 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt12-cycles-r3-matched-s3.json -->，总用时 214.219 秒，误差 1.551 毫米。调用 13 次，原句输入至首案可审批 13.708 秒，首案含机器人、物体和目标，获批内容与执行一致。四步独立编号均完成，24 条放行动作与 24 条宿主命令一一对应。轨迹显示双侧接触 2,601 次采样，最大抬升 316.776 毫米，持物 92.610 秒，放稳 36.860 秒，末帧无接触，未发现时钟跳变。旧版缺逐次受力，不能据此推断每次起升前的受力分布。

4 项工作任务、21 条视觉记录和 31 条门控放行均记录在案。周期审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt12-cycles-r3-postflight/joined.json -->显示 90 次反馈对应 90 个内核作业。内核计费超预算为零。有明确释放时刻的 78 次反馈中 2 次响应超过 20 毫秒，最慢 25.637 毫秒。预算统计和从释放到完成的时间分别记录。保留第 2 轮网络失败，睡眠原档单列，正式单箱 2/3，两次成功中位用时 217.268 秒、误差 1.520 毫米。

场景释放后，改过的队列启动了联合满载正式采图，已核实客机和场景锁归属。独立采图原始判定仍为 28/30。对内存副本分别模拟未释放、未排空、采样源不稳定、窗口冲突、回执被改、失败数被改和摘要不符，七项均拒绝接续。

#### 12 月 13 日联合满载正式采图通过，附带的夹爪开度资格缺少时序证据

对两组采图重新读取原始传感器、四类干扰、轨迹和内核记录，在内存重算的批次结果与原档完全一致。联合组正式采图（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-capture-opt12-cycles-r1-cohort-block.json -->30/30 次通过，调用和能力任务编号各 30 个，耗时中位数 2.509 秒，范围 1.489–3.935 秒。验真 60 个独立图像句柄，合计 1,104,570 字节，内核导入增加 62 次，含两个后台缓冲。联合调度登记及注销 30 次，独立组为零。后台加速授权、完成、终态各 1,871 次，其中 1,710 次完整位于共同窗口。底盘偏移和动作均为零。两组满载四项正式单能力累计分别通过 118/120、120/120。

采图结束后的独立测量窗口中，联合组非法参数请求 1.122 秒返回，服务返回 500，错误信息明确指向字段下限。91 帧轨迹无新执行编号或运动命令。按原有判据记录为补充验证，未计作一整轮空载停止与请求校验。

联合组满载夹爪开度资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-setopening-opt12-cycles-r1-depth-gap.json -->未通过。3 次实测张开均达标，旧客机 12 条左右夹爪命令全部缺少宿主收到取帧请求的时间及请求后采图标记。独立组的采图批次未过严格检查，未触发附带的夹爪资格。两组正式夹爪次数仍为零。 三次张开分别用时 5.298、3.380、3.614 秒。包括复位的 12 条命令与宿主回执一一匹配，门控接受 12、拒绝 0，宿主帧龄最大 469.607 毫秒，客机上限最大 450.906 毫秒。内核队列 641 次授权、完成与终态相符。唯一失败项为 `depth_gate`，即证明深度图在请求后生成且在有效期内送达的检查。旧镜像未记录前半段时序，不能将短帧龄替代该证据。后续保留原档，改用已有独立客机测量路径。

#### 12 月 13 日复算专用客机夹爪资格并核对前三组补充能力顺序

另外，两组各自已有 nav-v5 专用客机资格记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/gripper-nav-v5-independent-guest-replay.json -->。本次按原始时钟、双爪轨迹及缓冲记录复算，两组各 3/3 次通过，每组 12 条命令都有请求后采图证据。该资格每次先复位夹爪，和前三组满载正式测量的顺序不同，不折算为正式轮数。 独立与联合的中位时间为 4.809、4.599 秒，最大宿主帧龄为 499.980、1,064.574 毫秒，均在 1,500 毫秒内。后台授权、完成、终态分别为 587 和 606 次。联合旧版附带资格失败记录继续保留，两组正式次数均未变。

核查前三组 满载原始顺序（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-supplement-v1/protocol.json -->发现，每组使用一次导航，随后在同一场景按行进姿态、张开双爪、实时定位、生成候选的顺序重复 30 次。定位为候选准备，不再计入定位能力，轮间没有额外闭爪。分开运行候选会耗尽规定轮数，无法与另两项按原顺序配对。两组尚未启动的单独候选批次已暂缓，固定搬运继续。 核查了三份各 90 条调用的原档及原测量脚本。行进姿态参数为 `travel`，左右夹爪各设为 0.03 米、60 牛顿、关闭保持功能，候选生成使用实时目标位姿、尺寸及修订号，自动选择策略，最多返回四项。历史脚本内标注空闲，外层 `design_suite.py` 给带 `_resident` 后缀的场景施加常驻干扰，判断负载时一并检查外层运行记录。

在调度锁内保留原始登记，核对六个正式单元均为 0/30，仅把两条尚未提交的单独候选排到固定任务之后并加上实验方法复核条件。两组 14 项固定轮次、版本、前置条件和顺序均未改变。新版本正式从联合组第 4 轮开始。联合原句第 3 对首箱完成四步，用时 220.951 秒，误差 1.613 毫米，首案缺机器人引用，整对待归档。

#### 12 月 13 日联合空闲原句第 3 对完成八步，固定满载已接续

联合组空闲原句第 3 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r3-matched-s3.json -->完成八步搬运。每箱用时 220.951、220.412 秒，误差 1.613、1.957 毫米，两份首案都未显式引用机器人。审批内容与实际任务对应。两组均已测完计划 5 对中的 3 对，各 6 箱。独立组每箱中位耗时短 19.05 秒，落点误差中位数大 0.093 毫米。样本仍少。 实际分别调用 DeepSeek Flash 10、12 次，首案耗时 10.534、8.399 秒。首案引用证据不足在两箱中均单列为缺测。每箱四个不同执行编号。双侧接触 2,607、2,598 个样本，最高抬升 316.786、316.836 毫米，持物 92.689、93.373 秒，释放后稳定 35.133、37.677 秒，末帧均脱离。48 条放行动作全部对应唯一宿主执行。两箱无时钟跳变，旧版本缺逐次受力记录。

反馈审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r3-postflight/joined.json -->匹配 164/164 个内核周期，首箱有 7 个内核作业超预算、一次模式切换。已知释放时刻的 142 个周期中，首箱 9 个、第二箱 1 个响应超过 20 毫秒，最长 68.602 毫秒。两组正式矩阵各累计 22/45 箱。联合组满载固定第 4 轮已接手场景，未启动单独候选批次。

#### 12 月 13 日满载第 4 轮版本实核与补充能力短流程登记

现场交接（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-supplement-v1/handoff-verified.json -->证实实际启动的是联合组满载固定四步第 4 轮。客机镜像摘要与 placement-load-v6 登记一致，保留 placement-commit 指令提交逻辑。资源为单虚拟处理器、4,096 MiB 内存、硬件虚拟化和原版 3 秒求解预算。四路采样均已到达，前两步取得不同执行编号。是否严格通过须等完整轨迹和终态。

为恢复前三组的补充能力次序，新增 `scripts/bench/native_s4_matched_abilities.py` 和 `scripts/bench/run_s4_supplement_qualification.py`。仅标明 `matched-s4-supplement-v1` 的资格调用进入新分支，保留原有手臂专项验证。一次场景复位，在四路负载下导航到取物位置，连续执行两轮行进姿态、双爪张开、实时定位和生成候选。分别记录原调用耗时和宿主计时。保留 25 赫兹轨迹、位置变化、目标到位、左右夹爪回执、取帧时序、规划任务和干扰窗口，单独检查已在目标位置时的重复请求。该短流程不计入正式次数。

启动入口为 `python3 -Bu scripts/bench/run_s4_supplement_qualification.py independent 2`，已登记 独立组资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-supplement-v1/D2-qual-arm-opt2-feedback-r2-plan.json -->，调度器正等候场景。序号 2 表示专用客机系列的第二个试次目录。先核实实跑结果和客机释放，再用同一入口的 `joint 2` 运行联合组。试次目录中的 `measurement.json` 记录总判定，`supplement-01` 和 `supplement-02` 保存逐次输入与回执。

#### 12 月 13 日联合满载固定四步第 4 轮正式通过

联合组满载固定第 4 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt12-cycles-r4-detailed-transport.json -->通过。切换到 placement-load-v6 后的首箱用时 499.586 秒，落点误差 1.080 毫米。启动客机至归档共 660.508 秒。首轮受力检查出现 6 条钩接触中断记录，恢复稳定后才起升。38 次反馈均匹配内核周期，但有明确释放时刻的 28 次中有 20 次响应超过 20 毫秒。 正式成绩按原实验计时窗口，排除开机、预热及归档。与当前第 1、2 轮相比，本轮更慢，落点更近。第 3 轮失败仍计入分母。三个成功箱的中位用时 432.009 秒，中位误差 2.142 毫米，涉及两个版本。

| 动作 | 耗时（秒） | 四路干扰共同覆盖（秒） | 执行编号 |
|---|---:|---:|---|
| 空载导航 | 49.427 | 47.9 | `rex-058e9582-449f-4197-8ffa-6721a9715f70` |
| 抓取 | 186.620 | 185.2 | `rex-29ccdfa4-e681-4d2b-a2fe-8f1414ca4f40` |
| 携物导航 | 95.339 | 94.5 | `rex-afccce83-53da-4127-8c0f-74603796b54a` |
| 放置 | 167.141 | 166.2 | `rex-b702e4fa-8282-4b4c-9d75-dc422b434792` |

双侧接触 6,550 个采样点，最高抬升 316.645 毫米，持物 226.200 秒，放稳 70.659 秒，末帧脱离。最初 15 次受力检查中第 2、3、4、7、11、12 次至少一侧钩力为零，夹紧力仍存在。钩接触恢复后稳定 158 毫秒。两次起升前分别读 3、2 次，连续确认 209、696 毫秒，满足 120 毫秒要求且均在 1.5 秒时限内。两段抓取验证稳定 645、669 毫秒，超过 500 毫秒。张开、夹紧、起升、释放各两条唯一命令，24 条实际命令均与动作门控匹配。两次释放到达宿主时的帧龄为 209.129、962.877 毫秒。加速授权和完成均为 7,578 次。内核处理器时间超预算为零，端到端反馈响应最长 293.789 毫秒。两项统计使用不同时间口径。方法与时钟复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt12-cycles-r4-matched-method.json -->通过。

#### 12 月 13 日联合原句单箱第 4 轮与内核参与核验

联合组空闲原句单箱第 4 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt12-cycles-r4-matched-s3.json -->完成四步，真实调用 DeepSeek Flash 12 次，用时 229.853 秒，落点误差 1.942 毫米。首案缺显式机器人引用，实际指派和执行一致。保留第 2 轮网络失败，累计 3/4，通过箱中位用时 220.318 秒，中位误差 1.551 毫米。 原句至可审批 12.743 秒，审批至首个实际动作 13.942 秒。首份计划有物体和目标槽位引用，机器人引用列为证据缺失。实际执行使用四个不同编号，24 条动作放行各自对应一次宿主命令。双侧接触 2,933 个样本，最大抬升 316.640 毫米，持物 103.876 秒，释放后稳定 38.460 秒，末帧双侧均脱离，时钟审计通过。旧原句版本没有逐次受力文件。

4 项工作任务、21 条视觉记录、31 次门控放行。周期审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt12-cycles-r4-postflight/joined.json -->匹配 122/122 条反馈。110 个明确记录释放时刻的周期中有 5 次响应超过 20 毫秒，最大 25.922 毫秒，内核处理器时间超预算为零。联合正式登记累计 24/45 箱。场景已移交独立组补充能力两轮资格验证。

#### 12 月 13 日独立组按原顺序交错资格首测的图像计数缺口

独立组按原顺序的两轮资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-supplement-v1/D2-qual-arm-opt2-feedback-r2-audit.json -->的 8 次调用均成功，包含 2 次准备定位。总验收失败，内核实际导入 15 个缓冲，旧核账只覆盖 11 个。导航另有 4 份已同步彩色图像，原试次未保存逐帧导入回执，保留失败，未计正式。 两轮行进姿态、打开夹爪、定位和生成候选分别用时 4.182、5.158、2.481、12.774 秒及 3.677、3.157、2.449、11.527 秒。两轮夹爪末位均约 28.121 毫米。第二轮初始开度已到位，机械臂两轮最大变化也仅为 0.000228 和 0.000073 弧度。重复请求测得的主要是同一目标再次确认的时间，不能据此推断大幅运动的耗时。

四路干扰每次均有窗内样本，四条前台能力工作任务、一个导航规划任务和 1,610 条后台规划合计 1,615 次，内核授权、完成、终态一致。6 条动作命令均有实际宿主回执。导航前至实测前已导入 7 个对象，其中两个后台缓冲和一条导航门控可直接核对，额外四个与导航同步的四份彩色图像数量一致。之后两轮增加 8 次，正好对应 8 次门控。修复方向为保留导航图像逐条回执，按调用、场景、图像大小和计数核对，不为差额添加固定补偿数。

#### 12 月 13 日为交错资格补采导航图像并分段核账

`native_s4_matched_abilities.py` 在开启背景负载前记录视觉流位置，导航结束后分开留存准备阶段和两轮测量阶段的视觉回执。使用真实执行编号、采图调用编号、场景及复位代数、机器人、图像长度及时间顺序核对同步图像。分别核对导航阶段、实测阶段和整段的内核导入差值。未改动作顺序、绕过门控或补写原始数据。

用第 2 个试次的真实导航记录检查缺帧情况，四次采图调用均成功，四份图像已同步，逐帧证据缺失仍拒绝通过。已把修正后的独立组第 3 个资格试次（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-supplement-v1/D2-qual-arm-opt2-feedback-r3-repair.json -->登记到不同目录，等待场景，尚无实跑结论。独立满载正式固定第 4 轮正在运行，已核实使用 placement-load-v6。

#### 12 月 13 日独立满载固定第 4 轮在释放后恢复姿态失败

独立组满载固定第 4 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt2-feedback-r4-posture-stop.json -->在 729.427 秒后以失败结束。箱子已释放并稳定，末帧距目标 3.118 毫米。恢复行走姿态时，深度图帧龄保守上限为 1,604.946 毫秒，超过 1,500 毫秒限制，内核拒绝执行，机器人保持静止。放置流程未正常结束，末帧距离不计入成功箱误差。 导航、抓取、携物导航、放置分别用时 64.548、338.156、101.825、223.931 秒。四个执行编号均不同。抓取期间末端移动先后遇到深度过期、逆运动学求解不收敛、几何复核期间图像过期。流程自动重新选择方案，产生四次独立的双爪张开调用，各有两条唯一宿主命令。最终双侧接触 8,920 个样本，最高抬升 316.613 毫米，持物 304.635 秒，放稳 66.130 秒。两次起升前确认 344、447 毫秒，抓取验证稳定 627、708 毫秒，释放帧龄 586.465、363.951 毫秒。逐次受力与动作（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt2-feedback-r4-detailed-transport.json -->可复核。

最终 `MoveToPosture` 仍读取最近发布的深度图。宿主采图到提供数据相隔 595.408 毫秒，客机请求往返 757.891 毫秒，接收至内核检查 251.647 毫秒，合计得到保守帧龄上限。最后的工作任务已回收，宿主没有执行此命令。四类负载都持续采样，浏览器无报错，严格验收因第四步未结束而不通过。19 个明确记录释放时刻的反馈周期全部超过 20 毫秒。正式成绩保留 2/4。后续验证请求后采图，不重放已释放的动作。

#### 12 月 13 日固定搬运恢复姿态改用本次请求之后的深度图

新候选版 `placement-posture-v7` 从原版 `placement-load-v6` 复制。对 `MoveToPosture`（放箱后的姿态恢复）校验本次调用编号与命令编号，并使用已有的请求后取图接口，要求宿主收到请求后采集、再发回。恢复姿态仍直接提交一次，原有深度缓冲校验、内核 1.5 秒帧龄上限、保持动作、物理模型和 3 秒求解预算不变。其余动作的取图逻辑不变。

用第 4 轮归档时钟单独检查了新增分支。缓存帧、错误编号、采集早于请求均被拒绝，顺序正确的时钟通过该分支。该检查无法证明真实负载下能按时取图。已提交 `stage_s2_posture_seed.py`，等待场景锁后构建并核验镜像，再依次运行独立、联合组的空闲和满载四项资格 a27。资格不计正式轮次，第 4 轮的失败保留。变更与检查记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-posture-v7-change -->

#### 12 月 13 日联合组空闲原句连续第 4 对通过，累计 4 对

同一台 StarryOS 客机内运行 `placement-worker`，依次以原句提交，真实调用 DeepSeek Flash 11、10 次，输入至待审批分别为 10.679、10.447 秒，审批至首个物理动作分别为 13.927、15.264 秒。两次首案均获批，内容与执行对应。第一箱首案欠缺显式机器人、目标槽位引用，第二箱齐全。

| 箱 | 四步执行 | 双爪接触采样 | 抬升毫米 | 持物秒 | 释放后稳定秒 | 落点误差毫米 | 全程秒 |
|---|---|---|---|---|---|---|---|
| 1 | 4/4 | 2527 | 316.764 | 90.170 | 35.687 | 2.203 | 207.928 |
| 2 | 4/4 | 2516 | 316.845 | 88.664 | 36.468 | 1.996 | 213.796 |

两箱末帧均无接触，各 24 条物理动作逐条核对到执行编号和宿主回执，各 31 次门控允许。导航反馈与内核周期分别匹配 81/81、101/101，有明确释放时刻的周期分别有 5/71、2/91 响应超过 20 毫秒，最大 26.322、28.440 毫秒。轨迹时钟未见异常。原句流程缺逐次验载与起升力记录，不能从接触推断逐次受力达标。已核对客机和场景释放。联合组累计 8 箱均通过，单箱中位 220.681 秒、1.854 毫米。

首案和执行编号（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r4-matched-s3.json --> · 动作回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r4-physical-gates.json --> · 周期及缺测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r4-postflight/joined.json -->

#### 12 月 13 日独立组交错资格第 3 次通过，导入的 15 个缓冲全部可追溯

在同版 `nav-v5` 满载环境下，补采导航期间的彩色图像回执，核对导航执行编号 `rex-88a1fdac-ec01-4820-89ff-b4ff16582670`、四条采图调用、图像序号 1、14、33、41 及同步记录。导航和准备共导入 7 个缓冲（4 张彩色图、1 帧门控、2 个背景缓冲），测量期新增 8 个，合计 15 个，与内核计数一致。前次漏记的原始失败保留。

两轮均按恢复姿态、设置夹爪开度、定位、生成抓取候选的顺序执行。各项用时第一轮 3.387、2.440、1.696、11.344 秒，第二轮 2.104、2.915、1.655、11.142 秒。共 8/8 调用成功，6 条物理命令各有对应回执，宿主收到时最大图龄 527.086 毫秒。四类干扰共同覆盖 41.148 秒，缓冲、规划、处理器和浏览器分别有 36、218、86、105 个压力样本。视觉门控 9 次通过、0 次拒绝，工作线程获准、完成与终态均为 1571，独立组调度记录为 0，符合组别。导航与动作轨迹分别 1031、1076 个样本，时钟检查通过。仅为短流程资格，未增加正式轮数。独立复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-supplement-v1/D2-qual-arm-opt2-feedback-r3-audit.json -->

联合组同版第 2 次交错资格已排队。另一路姿态修复版首次构建停在基线文件校验，未启动客机，未登记搬运结果。

#### 12 月 13 日姿态版镜像缺少构建比对文件，已修复复制步骤

首次构建只复制了拟写入客机的新源码，遗漏构建器用于逐字节核对原镜像的四个 `.py.before` 文件。首个 `managed_gate.py.before` 读取失败，未写入客机，未开始四项资格。已保留首次构建日志、脚本及未完成目录。对照两组上一版镜像的校验清单逐个核对这四个原始文件，指纹一致。修改脚本后会复制对应原始文件，并在写入前继续按原要求核对客机内容。未修改姿态补丁或实验参数。首轮构建记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-posture-v7-change/build1.json -->和第二次提交（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-posture-v7-change/launch2.json -->分别保存，待场景释放后运行。

#### 12 月 13 日独立组空闲原句单箱第 4 轮完成，累计 4/4

`placement-worker` 运行真实 DeepSeek Flash 原句流程，12 次模型调用。提交至待审批 10.540 秒，审批至物理动作 13.410 秒。第一份计划含物体与目标槽位，缺机器人显式引用。首案获批，指派、下发内容与执行一致。工作流 `wf-0566d786-dc29-4333-aa80-c5f163854a42` 完成四步，24 条物理命令逐条对应宿主回执，内核允许 31 次，帧龄上界最大 640.206 毫秒。76 次导航反馈，独立组无联合调度周期记账，明确释放时刻的 66 条中 7 条响应超过 20 毫秒。

双爪同时接触 2338 个样本，最大抬升 316.709 毫米，持物 84.352 秒，释放后稳定 34.552 秒，末帧无接触，误差 1.971 毫米。全程 202.946 秒，轨迹时钟正常。逐次受力数据仍缺测。累计 4 箱中位耗时 201.993 秒、中位误差 1.859 毫米。独立、联合均还剩 1 次空闲原句单箱。

执行记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt2-feedback-r4-matched-s3.json --> · 宿主回执与门控（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt2-feedback-r4-physical-gates.json -->

#### 12 月 13 日联合组交错资格第 2 次通过，两组短流程已核对

联合组与独立组使用同一版测量代码、同样的 1 个虚拟处理器、4096 MiB 内存和 3 秒求解预算。导航执行编号 `rex-7d6ee9d0-40b2-498d-838a-5a13c572e750`。交错两轮 8 次调用均成功，姿态恢复、夹爪开度、定位、抓取候选用时分别为 2.754、4.050、1.801、11.524 秒和 1.945、3.106、1.507、11.493 秒。姿态与定位各有两条内核调度登记并注销，独立组相同窗口没有调度登记。

六条物理动作全部核实，命令到宿主时最大帧龄 654.345 毫秒。导航彩色图序号 1、19、41、48，准备期共导入 7 个缓冲，测量期 8 个，内核总计 15 个。视觉门控接受 9 次，无拒绝。工作线程获准、完成和终态计数均为 1517。四种干扰共同覆盖 41.916 秒，缓冲、规划、处理器和浏览器分别有 36、220、84、106 个样本。导航和动作轨迹各 1116、1086 个采样，时钟正常。客机和场景均释放。

两组配对检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-supplement-v1/paired-short-check.json -->验证了同场景交错动作与缓冲计数。每组 30 轮的正式交错批次尚未运行。后续只计姿态、夹爪与候选，定位是为候选获取新输入，避免重复计入已完成的定位实验。

#### 12 月 13 日两组姿态修复版镜像重建通过，四项资格已登记

第二次构建完成，两组均通过原始文件逐字节核对、镜像内容比对和模块指纹复核。对照各自 `placement-load-v6`，只有视觉门控模块 `managed_gate` 有变化，内核、原版求解器、基底镜像和其余九个模块均相同。独立组和联合组新镜像指纹前 12 位为 `81a8b8e3678c`、`cde9724d8512`，原版求解器均为 `f600492f6d29`。

原队列相对顺序未变，新增独立空闲、独立满载、联合空闲、联合满载共四项资格 `a27`。先等待正在运行的独立组原句第 4 对释放场景。独立组满载固定第 4 轮仍登记为失败，未增加正式试次。需核实真实姿态命令所用深度图在请求之后采集，且四项资格均通过，才允许将剩余满载固定搬运切换到新版本。镜像与队列回读（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-posture-v7-change/build2-verified.json -->

#### 12 月 13 日满载三项能力改为同一场景交错登记，独立组正式批次排队

交错流程沿用两组已经核实的 `nav-v5` 代码。新增正式入口和登记逻辑，取图、动作和物理判据不变。正式批次在一个客机里复位一次、导航一次，然后重复 30 轮。每轮依次恢复姿态、设置双爪开度、定位、生成候选。定位只提供本轮目标坐标，单独留存，不重复计入定位成绩。与历史 Opt1 输入逐轮核对，候选所需的位姿和版本号以当轮定位实测为准。只有三项计分能力各 30 次，共 90 个正式结果。保留各次耗时与四种干扰的采样窗口，单次缺样保留在对应调用，整段时钟异常或记录不全则先停下复核。

从仓库根目录运行 `python3 -B scripts/bench/run_s4_matched_supplement.py independent`，独立组通过并查验后，联合组用同一入口的 `joint` 参数。任务已经提交时不要重复执行。取得场景锁后才将原来尚未执行的两条独立候选排期移入新的交错排期，保留原清单副本。当前已对两组短流程按新登记规则回读，各 6/6 条可计分调用通过复核。短流程不折算为正式轮数。

查看 交错状态和复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-supplement-v1 --> 的组别文件。正式执行目录下 `supplement-01` 至 `supplement-30` 保存输入与终态，`measurement.json` 保存逐轮物理检查、缓冲和干扰，`formal-original-calls.json` 保存与正式台账逐行对应的结果。

#### 12 月 13 日独立组空闲原句第 4 对通过，两组各完成 8 箱连续搬运

同一台 StarryOS 客机内两次提交原句，DeepSeek Flash 实际调用分别为 11 和 10 次。输入到可审批为 10.582 和 8.332 秒，审批至开始动作 17.872 和 11.083 秒。两箱首案均有物体和槽位，均缺显式机器人引用，审批内容和任务对应。

| 箱 | 双爪接触采样 | 最大抬升毫米 | 持物秒 | 释放后稳定秒 | 落点误差毫米 | 全程秒 |
|---|---|---|---|---|---|---|
| 1 | 2315 | 316.732 | 83.444 | 33.964 | 1.676 | 197.384 |
| 2 | 2343 | 316.802 | 84.834 | 34.716 | 1.689 | 190.538 |

两箱均完成四步，末帧双爪均脱离。各有 24 条物理命令与动作编号、宿主回执逐一对应，各 31 次视觉门控允许。最大帧龄上界 926.239、664.395 毫秒。两箱导航反馈 78、77 次，未启用联合组周期记账，具有明确释放时刻的反馈中各有 3/68 和 2/67 超出 20 毫秒。两段轨迹时钟正常。原句逐次夹紧和钩力记录仍缺失。客机和场景均已释放。

两组空闲双箱均已通过 4 对，各剩 1 对。独立、联合单箱中位用时 200.417、220.681 秒，误差中位数 1.691、1.854 毫米。原句审批与执行编号（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt2-feedback-r4-matched-s3.json --> · 动作回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt2-feedback-r4-physical-gates.json --> · 轨迹与反馈检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt2-feedback-r4-postflight/joined.json -->

#### 12 月 13 日独立组姿态恢复新版空闲资格通过，满载资格已启动

`placement-posture-v7` 第 27 次资格在独立组空闲条件下用时 171.365 秒。导航到取箱点、抓取、携物导航、放置四步分别 11.660、61.244、40.811、57.531 秒，四个执行编号与 24 条实际动作逐一核对。双爪接触 2270 个采样，最大抬升 316.801 毫米，持物 80.605 秒，释放后稳定 33.454 秒，落点偏差 1.855 毫米。

放置后姿态恢复指令使用第 302 帧深度图。宿主在收到本次取图请求 420.559 毫秒后采集，内核检查时帧龄上界为 92.651 毫秒，宿主收到动作时距采图 99.730 毫秒。图像缓冲已释放，实际动作一次。该结果证明请求后取图确实生效，尚不能据此判断满载时是否通过。

96 次反馈中，初次验载有 2 次左钩未可靠接触，首次起升检查有 4 次左侧、2 次右侧接触或支撑不足，均未作为稳定样本放行。两次起升前分别连续通过 120、148 毫秒，离 1.5 秒时限还剩 972、1337 毫秒。抓持复核连续通过 500、515 毫秒。复核时左、右钩最小受力 50.689、47.664 牛，左、右夹紧力最低 17.489、17.619 牛。内核记录工作任务 4 个、缓冲导入 52 次，独立组无联合周期作业。86 个有明确释放时间的反馈中 1 个超过 20 毫秒，最大 26.557 毫秒。轨迹时钟正常。该轮只作资格。

逐次受力、帧号与命令（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a27-detailed-transport.json --> · 方法与机制复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a27-qualification-method.json -->

#### 12 月 13 日独立组满载姿态恢复实测通过，四项资格已过两项

在与正式第 4 轮相同的四类干扰下，`placement-posture-v7` 完成四步搬运。宿主收到恢复姿态取图请求后 502.004 毫秒采集第 944 帧深度图。内核门控时帧龄上界 594.148 毫秒，宿主收到动作时距图像采集 841.702 毫秒。两者均低于 1500 毫秒，姿态命令只执行一次。原失败轮的帧龄上界为 1604.946 毫秒。这里验证了换用本次请求后的帧能在本轮通过门控，还不能推断后续轮次均会成功。

| 步骤 | 耗时秒 | 四类干扰共同覆盖秒 | 缓冲样本 | 处理器样本 | 规划样本 | 浏览器样本 |
|---|---|---|---|---|---|---|
| 到取箱点 | 48.576 | 47.2 | 40 | 94 | 342 | 121 |
| 抓取 | 216.210 | 215.3 | 176 | 415 | 1350 | 536 |
| 携物导航 | 84.542 | 83.8 | 70 | 166 | 601 | 210 |
| 放置和恢复 | 201.579 | 200.6 | 158 | 383 | 1166 | 499 |

全程 551.593 秒，双爪接触 7174 个采样，抬升 316.594 毫米，持物 246.789 秒，释放后稳定 90.541 秒，末帧无接触，落点误差 0.416 毫米。四个执行编号与 24 条物理动作对应，工作任务 4 个、缓冲导入 54 次。31 次受力反馈中首次验载有 1 次左钩未可靠接触，随后连续稳定 126 毫秒才通过。两次起升前连续稳定 179、237 毫秒，离时限各余 1174、1192 毫秒。两次抓持复核稳定 543、770 毫秒，左、右钩最低 50.410、46.729 牛，左、右夹紧力最低 16.906、17.436 牛。保留逐次读数与时间。轨迹时钟无异常。

**时延限制仍然存在。** 有明确释放时刻的 21 个反馈响应全部超过 20 毫秒，中位 67.396 毫秒，最大 312.042 毫秒。此处为搬运控制反馈，不能据此填报独立的运动控制实验。此次只算资格，满载固定正式成绩仍为 2/4。联合组已启动同版空闲资格。

完整动作、时序与逐次受力（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a27-detailed-transport.json --> · 四步方法复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a27-qualification-method.json -->

#### 12 月 13 日联合组姿态恢复新版空闲资格通过，已验证三项

`placement-posture-v7` 联合组第 27 次空闲资格完成导航、抓取、携物导航、放置，分别耗时 13.205、69.890、43.912、67.644 秒。全程 194.781 秒，双爪同时接触 2611 个样本，最大抬升 316.761 毫米，抬升后双爪持续接触指标 54.703 秒，释放后稳定 36.540 秒，末帧落点误差 1.657 毫米。4 个执行编号对应 24 条实际动作，内核工作任务 4 个，导入 52 个缓冲。第 328 帧深度图采自恢复姿态请求后 427.217 毫秒，检查时帧龄上界 96.910 毫秒，动作到达宿主时距采图 103.631 毫秒，姿态命令只执行一次。

首次验载时有一次双钩接触不足，稳定 132 毫秒后通过。两次起升前各连续稳定 128、122 毫秒，抓持复核分别稳定 502、526 毫秒。复核期间左右钩最低受力分别为 49.254、44.405 牛，夹紧力最低 16.872、15.852 牛。两次释放之间有 6 个仅右侧验载样本，故左侧共记录 91 次、右侧 97 次。97 个反馈周期均与内核作业对应。85 个明确记录释放时刻的响应中位 8.825 毫秒，最大 19.881 毫秒，其余 12 个未纳入此统计。未发现轨迹时钟异常。本次不计正式，联合满载为剩余一项资格。

逐条命令与受力（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a27-detailed-transport.json --> · 资格审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a27-qualification-method.json -->

#### 12 月 13 日联合满载姿态恢复通过，完成四项资格验收

联合组满载四步用时 482.347 秒。双爪接触 6406 个样本，最大抬升 316.628 毫米，抬升后双爪持续接触指标 219.030 秒。释放后稳定 45.270 秒，末帧双爪无接触，误差 1.859 毫米。四个执行编号对应 24 条物理动作，4 个前台工作任务，54 次缓冲导入。姿态恢复第 796 帧深度图采自请求后 202.959 毫秒，门控帧龄上界 428.325 毫秒，动作到宿主时图龄 557.264 毫秒，未重复下发。

| 步骤 | 用时秒 | 四路干扰共同覆盖秒 | 缓冲样本 | 处理器样本 | 规划样本 | 浏览器样本 |
|---|---|---|---|---|---|---|
| 到取箱点 | 47.368 | 46.5 | 38 | 88 | 273 | 118 |
| 抓取 | 181.556 | 180.4 | 140 | 317 | 883 | 450 |
| 携物导航 | 100.318 | 99.3 | 77 | 171 | 475 | 248 |
| 放置和恢复 | 152.038 | 151.4 | 120 | 277 | 807 | 377 |

起升检查中一次右钩支撑不足，该次未放行。两次起升前连续稳定 312、268 毫秒，离 1.5 秒时限各余 949、1088 毫秒。抓持复核连续稳定 614 和 678 毫秒，左右钩最低受力分别 53.331、47.670 牛，夹紧力最低 18.782、17.381 牛。应用反馈与内核周期匹配 25/25。虽无处理器预算超支，15 条能核对释放时刻的响应均超过 20 毫秒，中位 127.071 毫秒，最大 361.761 毫秒。处理器实际执行计时与包含等待的响应时长口径不同。

执行、受力和帧号（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a27-detailed-transport.json --> · 联合满载资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a27-qualification-method.json -->

四项资格复算均通过。已提交 `python3 -B scripts/bench/activate_s2_posture_formal.py --apply --wait-for-scene`，取得场景锁后再核验证据，只有两组满载固定第 5 至 10 轮共 12 条尚未提交的记录可改用新镜像和配套空闲对照。保留 1 至 4 轮全部原结果。独立组满载能力交错已取得场景锁，原来两条仅测候选的排期已从执行清单移出，改为配对交错排期（本机 `build/bench/D2-opt2-integration/s4-supplement-order.json`）。

#### 12 月 13 日独立组完成满载正式交错 30 轮，单能力已测满 420 次

`nav-v5` 使用与资格相同的镜像，1 个虚拟处理器、4096 MiB 内存、3 秒求解预算。按前三组顺序一次复位、一次导航，每轮恢复姿态、设置夹爪开度、定位，再生成抓取候选。导航执行编号 `rex-35de19b2-8189-4e09-9988-ec9c47a8a22b`。30 次辅助定位仅为候选提供当前输入，不计入已测定位。全部 120 份调用回执编号唯一，90 条正式原始记录与矩阵逐条一致。联合作业调度登记为 0，符合独立组配置。

| 计分能力 | 通过 | 能力中位秒 | 能力第 95 百分位秒 | 宿主调用中位秒 |
|---|---|---|---|---|
| 恢复行进姿态 | 30/30 | 3.128 | 3.518 | 3.957 |
| 设置双爪开度 | 30/30 | 3.390 | 4.600 | 4.196 |
| 生成抓取候选 | 30/30 | 11.740 | 12.382 | 12.390 |

能力耗时与历史脚本一致，取接口返回的执行时长。百分位按用时升序取第 29 个样本。宿主调用时间包含请求及等待响应。整批从第一条能力调用到最后一个返回共 692.974 秒，四类干扰共同覆盖 691.616 秒，120 次调用各自都能匹配四种负载。缓冲、处理器、规划和浏览器样本分别为 566、1317、2994、1718。

测量期间 90 条物理命令核对成功，另有一条准备导航。轨迹 17229 个样本，手臂末态最大关节偏差 0.000241 弧度，夹爪开度最大偏差 1.879 毫米。全流程导入 127 个缓冲，其中准备阶段 7 个，测量阶段 120 个。视觉门控通过 121 次，无拒绝。测量阶段深度帧龄上界最大 1110.974 毫秒。内核工作任务获准、完成和终态计数均为 7425，测量阶段有 60 条前台工作记录。两段轨迹时钟正常，客机和场景均已释放。

独立组满载七项能力 208/210，空闲 210/210，合计 418/420。此前两次采图缺规划压力证据的失败继续保留。联合版同规格批次已提交等待场景锁。交错复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-supplement-v1/D2-formal-s4-supplement-opt2-feedback-r1-formal-readback.json --> · [90 条计分原始样本](../实验数据/d2-opt2-matched/D2-formal-s4-supplement-opt2-feedback-r1/formal-original-calls.json)

#### 12 月 13 日独立原句单箱第 5 轮启动前渲染超时，已隔离重试

首个目录 `D2-formal-design-single-idle-opt2-feedback-r5` 的启动检查在读取彩色图时收到 HTTP 500。物理日志显示渲染线程没有在时限内响应，采图任务在 11.514 秒后报告启动未确认，随后停止命令返回调用编号未知。未生成正式启动凭据，未提交原句，无机器人命令，采图前后内核计数相同。再次只读检查时机器人空闲、无执行，彩色图和深度图已可读取，分别用时 0.759、0.556 秒。保留原始启动失败，不占原句正式轮次。

此前启动程序退出后，专用仿真客机仍占用场景，固定搬运切换和联合交错程序在提交前停止。已核对实例、进程与场景标识，归档后按原流程释放该客机和专用物理进程。联合交错没有创建正式目录，也没有提交能力调用。两项任务均已恢复排队。

`dispatch_design_s3_idle.py` 仅在启动失败、未提交原句且原场景已释放的凭据完整时，允许同一编号使用独立的 `-a2` 目录。`capture_smoke.py` 为这次重试沿用单段导航已有的预热方法，先从原生仿真读取彩色图与深度图，核验场景与代次，然后原样执行客机采图和缓冲校验。未改变正式计时、原句、审批、资源或求解时限。已启动第 5 轮重试。首次失败及释放依据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt2-feedback-r5-camera-retirement/retirement.json -->

#### 12 月 13 日独立原句第 5 轮重试通过启动校验

新目录 `D2-formal-design-single-idle-opt2-feedback-r5-a2` 使用不同场景实例。彩色图与深度图首次只读检查分别耗时 2.230、0.515 秒，均为新场景第 1 代。随后客机原有采图调用 0.388 秒成功，两个候选图像与两条内核缓冲凭据已核对。镜像指纹与排期相同，1 个虚拟处理器、4096 MiB 内存、3 秒求解预算，原句正式流程已开始。此前相机启动错误已在本次重试消失，单次通过不足以判断后续启动失败率。启动复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt2-feedback-r5-camera-retirement/restart-preflight.json -->

#### 12 月 13 日独立组原句单箱正式 5/5 通过，固定满载后六轮排期切换完毕

第 5 轮在隔离目录 `r5-a2` 完成。原句提交一次，DeepSeek Flash 调用 13 次。输入至可审批 10.674 秒，审批至首个物理动作 14.775 秒。第一份计划含物体和槽位，未显式引用机器人。首案获批，指派与执行一致。工作流 `wf-d1181478-30f6-4e31-a51e-fb3817227f1a` 完成四个步骤，24 条物理命令各收到一次回执。视觉门控通过 31 次，最大帧龄上界 692.743 毫秒。92 条反馈中 80 条有明确释放时刻，其中 2 条超过 20 毫秒，最大 24.774 毫秒。

双爪接触 2390 个样本，最大抬升 316.806 毫米，持物 85.473 秒，释放后稳定 35.007 秒。末帧无接触，误差 1.644 毫米，全程 201.298 秒。轨迹时钟正常，逐次受力缺测。5 箱全部完成，中位用时 201.298 秒、落点误差中位数 1.747 毫米。首个目录的渲染启动失败未提交原句，保留为单独的启动失败，不重复计入正式次数。

首案及执行编号（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt2-feedback-r5-a2-matched-s3.json --> · 动作回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt2-feedback-r5-a2-physical-gates.json -->

客机归档释放后，切换程序已回读两个排期文件。只有两组固定满载各第 5 至 10 轮共 12 条的镜像、对照和资格前置条件改变，登记顺序和已测第 1 至 4 轮不变。原第 4 轮失败仍在台账中。排期回读（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-posture-v7-change/activation-verified.json -->。联合组交错正式批次已取得场景锁。

#### 12 月 13 日联合组满载交错正式批次完成，两组七项能力全部达到目标轮数

联合组原始调用复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-supplement-v1/D2-formal-s4-supplement-opt12-cycles-r1-formal-readback.json -->与[正式清单](../实验数据/d2-opt2-matched/D2-opt2-integration/formal-coverage-audit.json)一致。联合组在 S4（处理器争用、图像缓冲压力、后台规划和浏览器同时运行）完成 30 轮。每轮先恢复姿态、设置开度，再定位物体并生成抓取候选。120 次调用编号均唯一，30 次定位只供本轮取数，另外三项合计新增 90/90。准备导航 `rex-5b805646-369e-4301-b011-646df7c35ed4` 不计入单段导航。

| 联合组能力 | 通过/实测 | 能力用时中位数（秒） | 第 95 百分位（秒） | 主机调用中位数（秒） |
|---|---:|---:|---:|---:|
| MoveToPosture 恢复姿态 | 30/30 | 2.966 | 3.716 | 3.849 |
| SetOpening 调整夹爪开度 | 30/30 | 3.655 | 5.160 | 4.540 |
| GenerateCandidates 生成抓取候选 | 30/30 | 11.784 | 12.758 | 12.482 |

第 95 百分位取升序第 29 个值。主机调用还包括请求和回执等开销。首末调用覆盖 708.423 秒，四路共同采样窗口 706.793 秒，120 次调用均有逐项压力证据。记录 17,592 个轨迹点、90 条实发动作，姿态终点最大角偏差 0.000241 弧度，单侧夹爪相对 30 毫米目标最大偏差 1.879 毫米。内核记录 127 次缓冲导入，其中测量窗口 120 次。视觉门控接受 121 次（含准备 1 次），拒绝 0 次。加速授权、完成和终态计数均为 7,661，包含后台作业。调度流与加速流各有 60 条记录，资源释放和时钟检查均通过。

单能力总计独立 418/420，联合 420/420。独立两次满载采图缺少调用窗口内规划证据，仍计失败。25 个历史工况按整项归并，两组各完成 4 项。原句独立单箱另列。下一项核验独立组空闲原句第 5 对，固定四步满载第 5 轮等待同一场景。

#### 12 月 13 日满载连续原句的正式入口与资格回放

旧入口只加载基础搬运镜像，原先的独立资格试次曾在 1,590 毫秒的过期帧上被拦截。修复过的 `lift-stage-v1` 镜像、拒绝动作对账和起升数据通路原来仅能以资格编号运行。现保留[原登记顺序](../实验数据/d2-opt2-matched/D2-opt2-integration/design-s4-chain-order.json)和失败，增加正式绑定清单（本机 `build/bench/D2-opt2-integration/matched-s4-carry-v1.json`），只允许原先两组各 5 对的编号。每次启动核验组别、同版镜像与内核、原句摘要、资格回执、每轮两箱、四项压力、3 秒求解上限和零故障注入。仍用 1 个虚拟处理器、4 GiB 内存、宿主硬件加速和同一个客机。HTTPS（加密网页连接）沿用这两次满载资格的 MSS（单个传输报文段的最大数据长度）上限 1,200 字节。空闲组原配置未因此改变。

实测归档回放（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/qualification-replay.json -->逐字段重现独立第 6 次、联合第 22 次的原资格结论。四箱的时钟、夹爪闭合与起升读数流均通过。两组都完成 8 个不同执行并保持跨箱负载，联合两箱缺首案完整引用，首案 0/2，综合证据未全过。回放和资格不计入正式轮数。正式逐箱回执名为 `design-box.json`，资格用 `design-qualification.json`，审计按各自来源核查。正式时序文件也有单独前缀，避免覆盖同号资格试次。

从仓库根目录执行 `python3 -B scripts/bench/run_matched_s4_carry.py build/bench/D2-opt2-integration --stage` 核对登记。把末项替换为 `--run N` 按原序号只启动一对，N 为 1 到 10，核对现有场景锁和目录后使用。序号 1 已排队，不能重复启动。归档后改用 `--audit N` 复核，读取 `ce-validation/reviews` 对应的 `-joined.json`、`-formal-check.json` 和逐箱证据。动作通过、首案命中和完整证据分别报告。下一对须等结果复核。

#### 12 月 13 日独立组空闲双箱第 5 对等待首案超时，保留失败并接续队列

正式失败回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt2-feedback-r5-network-failure.json -->确认服务器已收到第一箱设计原句，目标模型为 DeepSeek Flash。等待 300.445 秒后触发原定的 300 秒计划期限。没有候选计划、审批、工作流、机器人执行编号或物理命令。7,472 个样本覆盖 300.440 秒，采样频率 24.87 赫兹，未见时钟跳变、双侧接触或抬升。释放、落点和成功用时均缺测。第二箱未启动。该对正式计失败，空闲双箱合计 4/5 对、实际发起 9 箱、8 箱成功。按每对两个计划箱位计入 29/45 的进度，实际发起箱数为 28。

虚拟机加密连接采样（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt2-feedback-r5-egress.jsonl -->记录到同一条已建立连接的 122 个采样点。在约 122 秒的观察期内，累计确认停在 632 字节，重传从 13,140 增至 14,600 字节。发送队列有 18,743 字节未清。宿主另开连接的加密握手成功，不能据此推断客机请求成功，也不能确定丢包的具体环节。卡点在计划生成之前，抓取和导航还未开始。该轮与之前丢失外网路由的情形有别，未重启系统，也未更改空闲组网络条件。满载原句两组均继续使用资格试次已验证的分段配置。

原队列只识别已归档的单箱连接失败。修改 `dispatch_design_s3_idle.py` 后，连续双箱须逐项核实原句、超时、零执行、场景释放、计时、网络采样文件摘要和正式失败登记，才允许接续。用实际回执复核后只识别出两次已审定失败，其余试次均未命中。恢复后的队列（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt2-feedback-r5-transport/resumed.json -->已指向联合组空闲单箱第 5 次。独立组满载固定四步第 5 轮占用场景，满载原句第 1 对也在等锁。

#### 12 月 13 日单段导航与运动控制的同轮次依据

历史逐项复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-navigation-control-history-v1.json -->覆盖 Linux、基础 StarryOS 和 Opt1。逐一检查原始 `exp_a`、`exp_e` 及带 `_resident` 后缀的常驻负载结果。三组在两种负载的两个项目中各有独立的 10 条记录，合计 120 条，原判据均通过。历史满载结果的内部键仍写作 `idle`，由同名后台目录证实负载同时运行。6 个后台回执均正常退出、报告并行活动且末次心跳距结束小于 30 秒。该历史检查与新组逐步核验四路干扰的证据粒度不同。

单段导航沿用 `exp_a_latency.py` 的 `measure_s2_nav`，每次复位后以每秒 25 个样本采轨迹，运行固定四步的首个导航技能，分别统计提交至首次运动和提交至终态的时间。运动控制沿用 `exp_e_control_smoothness.py` 的 `run_control_round`，复位后采样，导航结束后继续调整两侧夹爪至各 30 毫米，最大力 60 牛顿，不持续保持，随后移动到行走姿态。统计整轮用时、终点误差和加加速度均方根（加速度变化率的典型幅值）。等待执行和停止采样的时点有差异，两个项目分别保留 10 次独立试次。固定搬运与准备导航不抵扣这两项。此次只核对历史文件，两组正式计数未增加。

#### 12 月 13 日独立组满载固定第 5 轮正式通过，姿态恢复取得新帧

正式逐步审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt2-feedback-r5-matched-method.json -->与逐次受力和回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt2-feedback-r5-detailed-transport.json -->均通过。总用时 601.252 秒，落点误差 1.750 毫米，独立组满载累计 3/5。原第 4 轮失败保留。

| 技能 | 机器人执行编号 | 用时（秒） | 四路共同干扰（秒，约） |
|---|---|---:|---:|
| 空载导航 | `rex-25216c81-ace5-43ee-b828-ba88ad4df495` | 47.253 | 46.4 |
| 抓取 | `rex-976f270e-3659-4d37-972b-94b5a22dfbfa` | 238.872 | 237.3 |
| 携物导航 | `rex-d1a3b924-e813-490f-878d-eeb8ff2d1199` | 101.263 | 100.0 |
| 放置 | `rex-21c40899-b34e-449b-86a2-f6e4ae139556` | 212.830 | 211.9 |

轨迹共 14,916 点，其中双侧接触 8,343 点，抬升 316.695 毫米，持续持箱 290.317 秒，已松爪并稳定 85.329 秒。初次验载左钩和首次起升检查右钩各有一次读数未满足支撑条件。两次起升前连续合格 144、354 毫秒，距 1.5 秒时限还剩 743、1,072 毫秒。两次抓取复核连续稳定 805、673 毫秒。总计 29 次读数，左、右夹紧力分别为 18.89–19.90、14.86–16.80 牛顿。

内核参与 4 个工作任务、54 次缓冲导入。24 条动作均有宿主回执，23 条由预备动作提交，另 1 条为恢复姿态。新姿态帧 1003 在请求后 110.213 毫秒拍摄，门控计算帧龄上限 445.181 毫秒，宿主动作接收时帧龄 529.893 毫秒。29 个反馈周期均不启用联合组调度记账。19 个有明确释放时刻的周期中 17 个响应超过 20 毫秒，中位 102.895 毫秒。此轮证明在原门槛下能完成，不能证明已解决实时性问题。

#### 12 月 13 日满载原句启动受阻及关联排队失败

启动前核查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/preboot-opt2-r1/preflight.json -->确认启动工具仅允许资格客机使用 1,200 字节的加密连接传输段上限，正式客机在虚拟机启动前退出。遗留的本轮物理运行时占用端口 18047，联合组空闲单箱及满载固定第 5 轮也在创建试次目录之前退出。三项均无动作、没有正式提交。核对并释放（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/preboot-opt2-r1/released.json -->时已确认进程专属目录、空场景、无客机及无发令记录。保留原失败目录与另两项绑定端口的错误。接续时先核验登记及分段设置，再用新目录启动满载原句。

#### 12 月 13 日满载原句正式首对在新目录通过启动验证

保留前一次启动中断的原目录，用 生效登记表（本机记录）<!-- build/bench/D2-opt2-integration/matched-s4-carry-v1-active.json --> 将独立组首对关联到新目录 `D2-formal-design-chain-s4-opt2-feedback-r1-a2`。其余 9 条与原表一致。组别、轮号、资源、求解时限、压力、原句和审批要求未变。

启动修复（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/preboot-opt2-r1/repair/hashes.json -->涉及四个入口。`scripts/democtl.sh` 允许在私有测试模式中为已登记的满载原句客机装入传输分段设置。`scripts/bench/run_matched_s4_carry.py` 复核登记、场景锁、客机目录权限、内核、镜像、编译库和源码摘要，并拒绝旧目录。原生启动程序 `run_camera_clock.py` 在已确认客机未启动、没有场景和动作的启动失败中回收自己创建的仿真进程。正式记录程序 `prepare_formal_live.py` 读取当前有效目录。两条被占用端口阻塞的联合队列已恢复，分别等待空闲原句单箱和满载固定第 5 轮。

首箱启动实测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r1-a2-startup-verified.json -->确认虚拟机加载了对应库。分段上限 1,200 字节，已观测连接的实际分段值为 1,188 字节，出现重传但确认字节持续增长。原句提交至审批回执 18.421 秒，审批至首条物理命令 54.869 秒。计划第一版给出了物体和目标槽位，缺显式机器人引用，设备型号核对通过。工作流 `wf-e124f36b-526e-4ff3-bc14-f803079f6ae1` 的首段导航 `rex-869b751b-215e-4bcf-ba80-5defe3185adf` 已完成，进入抓取。提交至首条命令期间，规划、浏览器、缓冲及处理器分别记录 497、182、60、142 条采样。整对结果需等待两箱终态、完整动作和跨箱负载复核。

#### 12 月 13 日独立组满载正式原句第 1 对首箱通过

首箱逐次复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r1-a2-box-01-readback.json -->确认 DeepSeek Flash 原句输入，记录 10 次模型调用。从输入到计划就绪 19.326 秒，端到端 681.021 秒，落点误差 0.481 毫米。首版计划缺少显式机器人引用。其审批和设备型号核对通过，首案三类引用命中仍记为未通过。四步都完成，且每步均采到四类压力。以下窗口仅统计四种压力同时有采样的时段。

| 动作 | 执行编号 | 共同采样窗口（秒） |
|---|---|---:|
| 空载导航 | `rex-869b751b-215e-4bcf-ba80-5defe3185adf` | 29.041 |
| 抓取 | `rex-a6f242c4-7823-40ac-9b42-2130b4615781` | 206.743 |
| 携箱导航 | `rex-9f8170ba-52af-4db8-b2ae-3b162e4d40a7` | 71.460 |
| 放置 | `rex-ff83fcdf-daab-43c8-904e-5012423989f0` | 205.218 |

轨迹 16,839 点，双侧接触 8,795 点，抬升 316.579 毫米，持续持箱 305.631 秒，松爪后稳定 91.728 秒。时钟未见跳变，最长采样间隔 0.685 秒。24 次验载读数均合格，左右钩力最低分别为 1.200、4.506 牛顿，左右夹紧力最低分别为 16.680、16.269 牛顿。两次起升前连续稳定 355、276 毫秒，两次抓取复核连续稳定 568、646 毫秒，均在原时限内完成。

本箱 24 条物理命令均获运动门控放行，4 个前台工作任务，52 次缓冲导入。包含后台的内核总计数增加 34 次视觉接受和 1 次拒绝，本箱可归属的 31 条门控记录全部通过，不能把总计数中的拒绝直接判为一次动作失败。独立组无周期调度记账。24 个反馈周期中 14 个有明确释放时刻，响应全部超过 20 毫秒，最大 332.985 毫秒。第二箱已独立审批，整对成绩等待第二箱及跨箱核验。

#### 12 月 13 日独立组满载原句完成首个正式双箱，首案引用命中一箱

第二箱逐次读数（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r1-a2-box-02-readback.json -->显示，工作流 `wf-d9f759b3-4417-4517-9de9-6c00527a724d` 调用 DeepSeek Flash 11 次，输入至计划就绪 19.244 秒，端到端 754.203 秒，落点误差 0.783 毫米。首版计划三类引用齐全。四类干扰在每个动作内有共同采样。

| 动作 | 执行编号 | 共同采样窗口（秒） |
|---|---|---:|
| 空载导航 | `rex-d77e6f0b-6c25-4651-915d-f96f635a49f0` | 34.391 |
| 抓取 | `rex-66ca82be-2410-45b2-9ffb-4e2b6120fe7d` | 234.675 |
| 携箱导航 | `rex-7cde4b3a-ad95-4996-97ec-5f78b9739f22` | 80.363 |
| 放置 | `rex-44840771-cdf9-4660-8d28-ecdb2fe4e275` | 204.156 |

第二箱轨迹 18,706 点，双侧接触 9,735 点，抬升 316.408 毫米，持续持箱 344.259 秒，释放后稳定 90.224 秒。34 次读数中 1 次验载钩力偏低，首次起升前两次读数分别缺右、左钩接触。恢复稳定后两次起升前连续合格 127、303 毫秒，抓取复核 551、786 毫秒。两侧夹紧力最低为 16.821、16.206 牛顿。无提前起升或重复提交。24 个可计反馈中 23 个响应超过 20 毫秒。

跨箱核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-s4-opt2-feedback-r1-a2-transition.json -->确认使用同一客机，场景代次从 2 增到 3，四类压力在复位期间保持。两个独立会话共 8 个不同执行编号、48 条物理命令，前台 8 个和后台 25,846 个任务与内核授权、完成及终止的各 25,854 条计数相符。两箱计时合计 1,435.223 秒，每箱中位 717.612 秒。算入启动、复位和退出共 1,708.924 秒。两箱 38 个可计响应中 37 个超过 20 毫秒。当前样本仅一对。

完整性复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-s4-opt2-feedback-r1-a2-reviewed.json -->保留第一箱缺机器人引用的记录。两份首版计划均由同版内容审批，机器人实际分配和型号均匹配。按原搬运判据登记 1/1 对，首案引用 1/2，`--audit 1` 因首案证据不全返回 1。未以额外试次修饰结果。联合组同规格首对按序号 2 排队。

用相对路径再次调用 `audit_carry_windows.py --save` 时，前台指标来源路径与原来存档的绝对路径不同，保护逻辑拒绝覆盖。逐字段比对后，只对正式目录解析绝对路径。两种路径回放（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r1-a2-path-review/verified.json -->结果一致，原始文件摘要不变，首案缺项仍保留。

#### 12 月 13 日两组空闲 DeepSeek Flash 独立单箱均测满五次

联合组第 5 次正式结果（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt12-cycles-r5-matched-s3.json -->来自工作流 `wf-132eabee-cecd-4096-ba38-fdeaf1346958`。13 次模型调用，首案引用齐全、原样获批。输入至首份计划就绪 10.592 秒，审批至运动 15.645 秒，全程 228.968 秒。四次执行依次为 `rex-e2d30068-0226-4cba-8c00-7276bf6a4128`、`rex-a07cffaf-0cc1-41f0-aba4-88e11ae41b61`、`rex-c2257da6-a913-4fc7-904b-b2039cefb277`、`rex-091b1138-b0a5-49b1-b5c6-2245bc3f910c`。

双侧接触 2,852 个采样点，抬升 316.648 毫米，持箱 101.844 秒，松爪后稳定 36.502 秒，误差 1.754 毫米。宿主 24 条命令均与动作对应。4 个工作任务、21 条视觉记录、31 次门控允许。反馈复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-single-idle-opt12-cycles-r5-postflight/joined.json -->确认 87 个周期与内核记账逐一匹配，77 条有明确释放时刻，其中 1 条超过 20 毫秒，最大 22.833 毫秒。空闲镜像没有逐次钩力和夹紧力样本，无法独立复算验载时间窗。原版物理判据通过，额外受力检查缺测。

空闲单箱十次结果（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s3-idle-singles-5x2.json -->保留联合组第 2 次网络失败。独立组通过 5/5，联合组 4/5，成功箱中位用时 201.298、224.643 秒，中位误差 1.747、1.653 毫米。联合组成功样本中位用时长 23.345 秒，中位误差小 0.094 毫米。首案三类引用的证据齐全分别为 1/5 和 3/4 个成功箱。另有一次网络失败未生成计划。该项目独立于 25 项，不增加已完成工况数。

#### 12 月 13 日用原有空载导航段复核逐周期计时方法

两份原始回执的重算结果（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-navigation-evidence-v1/readback.json -->来自早先 `nav-v5` 的满载资格搬运，选取未携箱的第一段，仅复核计账方法。通过执行编号、发令编号、场景代次和线程编号，将导航命令、图像门控、读取时刻和调度记录对应。重算的实际采样数、跳过的计划周期、超过 20 毫秒的响应次数及第 99 百分位与原档一致。

| 组别和执行编号 | 实际反馈次数 | 内核计账匹配 | 超过 20 毫秒 | 跳过的计划周期 |
|---|---:|---:|---:|---:|
| 独立 `rex-f7dceeec-af7e-4fb1-9791-e0cceb2f76e4` | 4 | 0 | 4 | 146 |
| 联合 `rex-56cede02-6e09-4e24-af2b-e00001915ccb` | 5 | 5 | 5 | 169 |

跳过的计划周期不产生真实读数，不能算作已采反馈。联合组对实际反馈完整记账也不代表达到了控制期限。两次回放均不增加正式样本，A 单段导航和 E 整轮运动控制仍需按各自脚本实测。

#### 12 月 13 日联合满载固定第 5 轮的保载与原句首箱

联合组满载固定第 5 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt12-cycles-r5-alignment-stop.json -->在第 458.601 秒停在下降前。第 744 帧首次检查时帧龄上界 836.892 毫秒，取场景并复核再用 672.674 毫秒，最终上界超过 1500 毫秒限制 9.566 毫秒。未下发下降或释放命令，已确认保载。末态水平偏差 1.042 毫米不能计入落点。31 个调度周期全部匹配，21 次有明确释放时刻的响应中 17 次超过 20 毫秒。该轮计失败，不重复发起。

前三步导航、抓取、携物导航用时 52.670、182.872、143.961 秒。两次起升前验载连续 356、252 毫秒，抓取确认 718、865 毫秒，双侧接触 7332 个样本，抬升 316.607 毫米。携物导航曾拒绝第 437 帧，保载后第 451 帧获批并完成导航。放置执行 `rex-deb6639b-8b96-457c-a0b1-6ea488a68860` 在绑定深度图与场景几何时触发第二次拒绝。帧龄上界是保守估计，实测上下界为 738.184 至 1509.566 毫秒。确认本次失败发生在最终检查，不能将两次检查之间的用时全部归于网络。浏览器审计仅缺完整四步，未发现浏览器崩溃。逐项对账（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt12-cycles-r5-detailed-transport.json -->记录了 16 条物理指令、43 个缓冲区和 5774 次加速任务授权与完成。下一步减少拍摄后重新读取场景的耗时，保留原复核与安全停止，先做两组资格验证。

联合组满载原句首对第一箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt12-cycles-r1-box-01-readback.json -->完成，564.599 秒，落点误差 1.689 毫米。首案引用齐全，29 次验载均有效，四类干扰均覆盖四步。19 次有明确释放时刻的反馈响应全部超过 20 毫秒。整对尚未计入。 真实调用 DeepSeek Flash 10 次，首案与审批一致。抬升 316.601 毫米，持物 252.807 秒，释放稳定 53.194 秒。两次起升前连续满足受力条件 359、248 毫秒，两次抓取确认 657、702 毫秒，轨迹无时钟异常。

#### 12 月 13 日联合满载原句首对物理完成，正式负载失败

联合组满载原句第 1 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt12-cycles-r1-admission-review.json -->物理搬运 2/2，四类负载达标 1/2，正式 0/1 对。两箱分别用时 564.599、544.076 秒，误差 1.689、1.509 毫米，首案引用齐全。第一箱验载一次线程处理器用时 14.807 毫秒，超过 10 毫秒预算。内核降级后后台规划累计被拒 10,176 次，跨箱复位与第二箱空载导航均无规划完成。进程一直存活。表中仅使用符合四类负载要求的第一箱计时和误差，第二箱单列。两箱 42 个有明确释放时刻的反馈响应中 39 个超过 20 毫秒。

第二箱读数（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt12-cycles-r1-box-02-readback.json -->对应工作流 `wf-4c68181f-9b30-479c-864f-1439e55ff5b1`。DeepSeek Flash 实际调用 11 次，首案就绪 23.236 秒，审批与执行一致。第二箱共 13,437 个轨迹点，双侧接触 6,757 次，抬升 316.592 毫米，持箱 236.942 秒，释放后稳定 62.812 秒。33 次受力读数中 5 次未通过，随后连续合格 216、188 毫秒才起升，两次抓取确认 653、645 毫秒。两箱 62 次反馈与内核周期逐项匹配，计时未见跳变。

| 第二箱动作 | 执行编号 | 共同观测窗口（秒） | 窗口内后台规划完成事件 |
|---|---|---:|---:|
| 空载导航 | `rex-61338fd7-f1c4-4e69-80d8-d1bffe932b34` | 27.744 | 0 |
| 抓取 | `rex-ea04ca93-c0b1-418b-a9ba-91215ede24b5` | 156.199 | 1018 |
| 携箱导航 | `rex-ac5140c5-9e63-41a7-b4f2-0c227a8bed8a` | 74.228 | 1343 |
| 放置 | `rex-2b91ecaa-155d-4e13-aa91-c8035c6a8231` | 128.503 | 2281 |

内核[模式切换](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/sched/mode.rs)要求降级后先连续 4 个周期合格进入恢复状态，再连续合格 4 个周期恢复正常。[准入规则](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/manager.rs)在两个阶段都拒绝第 3 类后台任务。首箱第 22 个周期触发降级后只剩 7 个合格周期，第二箱开始时仍差 1 个。复位与导航期间没有新的验载周期。第二箱抓取的首次验载结束才恢复，恢复状态持续 346.268 秒。

原始规划读数（本机记录）<!-- build/bench/D2-formal-design-chain-s4-opt12-cycles-r1/background-planning/samples.jsonl -->确认进程 640 一直在请求，首末拒绝相距 369.036 秒。复位和空载导航的共同窗口内分别拒绝 1,465 和 941 次，完成数停在 7,950。跨箱检查中缺少成功事件导致规划线程连续性未获证明。全程 8 个前台和 14,485 个后台任务虽与 14,493 次内核授权、完成及终止对齐，无法补偿局部窗口缺口。保留此失败，按原登记启动第 2 对检验复现性，不增加验载周期，不改变调度保护和满载标准。

固定四步另用 [placement-alignment-v8 构建脚本](../../../scripts/bench/stage_s2_alignment_seed.py)安排独立资格验证。仅在放置对齐期间尝试复用同一连接获取深度图和拍摄后的新场景快照，仍要求两次真实读取、1.5 秒内核复核和原有保载。资格需验证连接复用、实测时间戳和最终物理释放。该改动不作用于正在运行的原句组。

#### 12 月 13 日联合空闲原句第五对首箱核对

联合组空闲第 5 对第一箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r5-box-01-physical-interim.json -->完成，224.371 秒，落点误差 1.529 毫米。真实调用 DeepSeek Flash 12 次，4 个执行编号与 24 条物理指令对应。第二箱已审批，整对待核。 工作流 `wf-51c4f0dd-cc7d-4928-b83d-5c3a0f09cfdc`，首版计划机器人、箱体、目标位引用齐全。双侧接触 2,641 点，抬升 316.761 毫米，持箱 94.164 秒，放置稳定 34.442 秒。91 个周期待整对归档后核对。空闲版缺逐次受力记录，满载版专用的提交与验载审计不能据此判通过。两次起升与两次释放均在宿主找到唯一匹配的指令，最大帧龄上界 588.065 毫秒。原句整对成绩暂不变化。

固定四步新版的连接范围检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/http-scope-check.json -->在本地测试服务通过。四个请求中，仅对齐深度与紧接的场景快照复用连接，独立状态读取和退出后的快照另行建连。原生客机仍在排队，本测试不计入资格与正式。

#### 12 月 13 日空闲原句两组均完成第五对正式登记

联合组空闲原句第 5 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r5-matched-s3.json -->通过，分别用时 224.371、213.989 秒，落点误差 1.529、1.894 毫米。首箱三类引用齐全，第二箱首案缺显式机器人引用，两箱实际指派、审批与动作一致。48 条物理指令与 8 个执行编号核对一致，171 个反馈周期均有调度记录。两箱缺逐次受力读数，不能据此认定受力稳定窗口全部满足。

| 第 5 对指标 | 联合组第一箱 | 联合组第二箱 |
|---|---:|---:|
| DeepSeek Flash 调用次数 | 12 | 10 |
| 原句至首案就绪（秒） | 10.622 | 12.537 |
| 双侧夹具同时接触的轨迹样本 | 2641 | 2607 |
| 最大抬升（毫米） | 316.761 | 316.799 |
| 持箱（秒） | 94.164 | 94.415 |
| 释放稳定（秒） | 34.442 | 36.081 |
| 反馈周期与内核计账对应 | 91/91 | 80/80 |
| 可计响应超过 20 毫秒 | 7/81 | 3/70 |
| 周期预算超限 | 3 | 0 |

物理命令对账（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r5-physical-gates.json -->按机器人、场景、代次和命令标识关联，每箱 24 条均唯一。两条轨迹无时钟异常，均在松开后稳定。反馈复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-idle-opt12-cycles-r5-postflight/joined.json -->没有未归属的反馈块。空闲镜像的记录缺少钩力与夹紧力序列，无法重建两次起升前连续 120 毫秒及抓取确认 500 毫秒的全部受力证据。已将实际搬运、首份计划和缺测分开登记。

空闲原句双箱汇总（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s3-idle-pairs-5x2.json -->中，两组均完成 5 对的正式安排。独立组 4 对成功，另 1 对在生成计划时超时。联合组 5 对全部成功。只比较成功箱，独立组比联合组中位耗时短 20.26 秒，落点误差中位数小 0.132 毫米。两组分别有 2/8、4/10 个成功箱的首份计划三类引用齐全。联合组 899 个反馈周期中有 795 个记录了明确的释放时刻，41 个响应超过 20 毫秒。这里的释放时刻指周期任务开始具备运行条件的时间，与机器人松开箱体的动作分开计量。

接续时保留独立组第 5 对失败，空闲原句双箱不再发起。联合满载第 2 对已接管场景，按原登记核验跨箱规划。

#### 12 月 13 日固定四步放置对齐第八版完成双组镜像核验

构建复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/build-verified.json -->确认独立与联合两份镜像相对各自第七版仅修改 `managed_placement` 放置对齐逻辑和 `mujoco` 客机读取逻辑。限定在单次对齐的深度获取与场景快照请求中复用连接，没有复用数据。保留原物理模型、3 秒求解预算、视觉时限、验载和保载规则。

首次人工复核时我误以为两组必须使用不同内核文件，检查未通过。对照第 5 轮实际启动证据与镜像来源后确认，两组固定搬运均使用同一内核，区别在于是否启用能力调度和周期计账。已保存复核纠正记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/build-audit-assumption.json -->。新镜像摘要分别以 `8a12c3f1aa1fc9`、`c2985187d695d1` 开头。该阶段只证明镜像一致性。分组仍需核对原生执行时的调度登记、反馈与周期记录。

已登记编号 a28 的独立空闲、独立满载、联合空闲、联合满载四项资格，保留正式第 5 轮失败。只有在确认同一连接获取两个有序的新响应，且深度图二次门控、姿态、受力和最终释放都符合要求后，才能切换第 6 轮。

#### 12 月 13 日联合满载原句第二对启动核验

启动证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt12-cycles-r2-startup-verified.json -->确认运行登记的第 2 对，使用与第 1 对相同的 `lift-stage-v1` 版本，1 个虚拟处理器、4096 MiB 内存、硬件虚拟化和 3 秒求解预算。首箱工作流 `wf-aac27a75-26dc-4e3e-ac96-9dca24c4ac1a` 输入至审批 18.345 秒，机器人、目标位、箱体三类引用齐全。首个导航执行 `rex-6f4fcf7d-03e5-4bc0-bfb5-07e738298e48` 的首条物理命令出现在审批后 58.036 秒。输入到该命令间分别收到后台规划 527、网页 189、缓冲 62、处理器 147 条采样。启动证据不计为通过，跨箱连续性仍取决于各动作与复位期间是否有实际的后台规划完成。

#### 12 月 13 日满载联合第二对首箱与复位负载复核

联合组满载原句第 2 对首箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt12-cycles-r2-box-01-readback.json -->完成四步，536.236 秒，误差 1.399 毫米。抓取期间后台规划被拒 236 次，仍有 2,329 个规划任务在共同观测窗口内完成。复位期间完成 1,063 个，未出现上一对的跨箱中断。第二箱待核，整对尚未计分。

工作流 `wf-aac27a75-26dc-4e3e-ac96-9dca24c4ac1a` 实际调用 DeepSeek Flash 11 次，首版计划三类引用齐全。四个动作共同窗口内的规划完成数依次为 524、2329、1174、2068。32 个反馈周期与内核记录相符，22 个可计响应中 21 个超过 20 毫秒。内核报告一次预算超限，恢复耗时 10.338 秒。首箱结束时已恢复正常，尚无证据把这次预算超限精确归因于某个线程读数。

首箱轨迹 13,232 点，双侧接触 6,419 点，抬升 316.590 毫米，持箱 227.212 秒，放置后稳定 54.251 秒。32 个受力样本中有 1 个左钩接触不足。两次起升前连续合格 336、294 毫秒，抓取复核 636、660 毫秒，均满足原门槛。左右夹紧力最小值分别为 17.197、16.897 牛顿。24 条命令与 4 个执行编号匹配。

复位期间核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt12-cycles-r2-interim-transition.json -->确认客机未更换，场景代次由 2 到 3。复位间隔 56.347 秒，四类干扰共同覆盖 55.202 秒，后台规划无准入拒绝。本次仍使用第一对相同的内核、程序和负载。

#### 12 月 13 日第八版正式切换预检与历史回放

固定四步的[切换脚本](../../../scripts/bench/activate_s2_posture_formal.py)已增加 `--alignment` 选项。读取真实登记顺序后确认只剩第 6 至第 10 轮，共 10 箱。四份 a28 原生资格均未完成时，只读预检（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/activation-precheck/preflight.json -->正确返回未就绪，两份队列与正式矩阵文件摘要保持不变。脚本会核验真实连接复用、深度与新快照的先后关系、最终帧龄、调度周期、受力与释放。未执行正式切换。

首次回放第七版时，读数工具把资格记录的 `qualification_verified` 写成正式通过字段 `trial_passed`，存档保护拒绝覆盖。已保留字段差异（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/activation-precheck/qualification-key-failure.json -->，将资格与正式分别写入各自字段。用同一工具（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/read_fixed_alignment.py -->对第七版两个组、两种负载的 4 份原生记录逐项回放（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/activation-precheck/v7-replay.json -->，全部通过，原始详细记录摘要不变。回放不增加试次，也不代表本次第八版已通过。

#### 12 月 13 日联合组首次通过满载原句连续双箱正式验收

联合组满载原句第 2 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt12-cycles-r2-pair-review.json -->首次完整通过满载双箱验收，536.236、555.966 秒，落点误差 1.399、1.395 毫米。两份首案引用齐全，8 个执行编号、48 条物理命令与 74 个调度周期可核对。复位和第二箱空载导航期间分别完成 1,063 和 643 个后台规划任务。两对合计实际落位 4 箱，符合各步满载要求 3 箱，整对成功 1/2。首对失败保留。第 2 对 54 次可计反馈中 46 次超过 20 毫秒，实时性仍有不足。

第二箱读数（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt12-cycles-r2-box-02-readback.json -->对应工作流 `wf-2fbcb556-62ca-448e-bf43-e7ab1fc704f1`。DeepSeek Flash 实际调用 10 次，原句至计划就绪 16.704 秒，审批内容与实际执行一致。下表中的共同窗口取四类干扰同时存在的保守时间段。

| 第二箱动作 | 执行编号 | 共同窗口（秒） | 完成的后台规划任务 |
|---|---|---:|---:|
| 空载导航 | `rex-a088a026-f0e2-41e5-b6a9-48762d550aa0` | 33.749 | 643 |
| 抓取 | `rex-b21d2f61-c953-40ae-9ef7-0c27d61df2d0` | 155.815 | 2374 |
| 携箱导航 | `rex-b6f8d297-e937-440a-a034-27e9f3dcb247` | 68.038 | 1239 |
| 放置 | `rex-888178df-032e-4611-b7c2-fc0b4cb6f1c9` | 135.562 | 2271 |

第二箱轨迹 13,729 点，双侧接触 6,739 点，抬升 316.640 毫米，持箱 234.941 秒，释放后稳定 60.041 秒。42 次受力读取中 3 次未满足钩力与接触要求，后续连续合格两次分别为 399、236 毫秒才允许起升，抓取复核持续 570、627 毫秒。左右夹紧力最小值分别为 14.453、20.918 牛顿。42 个周期均匹配，32 个可计响应中 25 个超过 20 毫秒，未发生内核预算超限。

整对复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-s4-opt12-cycles-r2-formal-check.json -->和跨箱复位核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-s4-opt12-cycles-r2-transition.json -->均通过。前台 8 个任务和后台 21,112 个规划任务与 21,120 次内核授权、完成和终止完全一致。首箱抓取发生 236 次后台任务准入拒绝，复位前已恢复。上一对的中断发生在首箱后段，本对超预算发生得早，两者在同一版本和约束下得到不同结果，尚不能认定降级引起的负载中断已根治。未重发第 1 对，已按登记顺序排队独立组第 2 对。

#### 12 月 13 日两对满载双箱在不同阶段触发降级的原因

两对内核与用户态对账（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/joint-overload-r1-r2.json -->将内核串口过载记录的耗时、模式恢复时刻反推的起点，与首箱反馈周期逐项比较。联合组的两对实验使用同一内核。每对都只有一个周期同时匹配处理器用时条件与两个时间观测值。两种时间的匹配偏差都小于 0.016 毫秒。内核任务编号和用户态线程编号使用不同的编号空间，未将二者直接等同。

| 实测量 | 联合第 1 对 | 联合第 2 对 |
|---|---:|---:|
| 首箱过载周期 | 第 22 次，放置阶段验载 | 第 9 次，抓取确认 |
| 内核记录的实际经过时间（毫秒） | 1097.429 | 180.912 |
| 线程处理器用时（毫秒） | 14.807 | 8.797 |
| 首箱结束的调度状态 | 恢复阶段，已连续合格 3 次 | 正常 |
| 恢复正常的周期 | 第 2 箱第 1 次 | 第 1 箱第 17 次 |
| 从触发到完全恢复（秒） | 369.135 | 10.338 |

[内核计账实现](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/sched/accounting.rs#L139)对这批实测周期采用双条件。实际经过时间超过 10 毫秒，且处理器用时达到这一预算的 80%，即 8 毫秒，才判定过载。两对的 62 和 74 个周期都取到了处理器计账数据。第二对的 8.797 毫秒已经满足条件。20 毫秒是反馈目标周期，单次反馈延迟超过该周期不必然触发降级。

第一对首箱只剩 7 个合格周期，恢复还差最后一个。原先记录的 346.268 秒仅对应半恢复阶段，369.135 秒覆盖整个降级过程。第二对在抓取期间即完成了 8 个合格周期，所以复位期间的规划能够正常运行。该差异解释了这两轮的负载结果。现有证据没有分解单次读取中网络等待、客机调度和传感器处理各自的耗时。

#### 12 月 13 日放置对齐第八版首次原生空闲验证

独立组第八版固定空闲资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a28-alignment-readback.json -->通过，180.049 秒，落点误差 1.694 毫米。放置对齐的第 231 帧首检与最终复核帧龄上界分别为 101.580 和 110.678 毫秒，新场景快照复用了读取深度时的连接。该项仅作资格验证。

客机先用 633.808 毫秒读取 28,497 字节的新深度图，再通过原连接用 8.557 毫秒获取 7,458 字节的场景快照。第一次读取包含等待相机发布，宿主从请求到拍摄经过 541.548 毫秒。帧龄从拍摄起计算。两次内核检查间隔为 9.099 毫秒，第七版同组空闲资格为 7.980 毫秒。首轮证据确认连接已复用，尚看不出空闲时延改善。

实际轨迹和受力（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a28-detailed-transport.json -->显示 2,322 个双侧接触样本，抬升 316.781 毫米，持箱 81.148 秒，释放后稳定 37.814 秒。首次验载第 5 次、第一次起升前第 2 和第 3 次读取左钩接触不足，恢复后两次起升前连续合格 123、139 毫秒，抓取确认分别为 514、522 毫秒。左右夹紧力最小值 16.830、16.213 牛顿。姿态恢复使用第 309 帧，宿主收到指令时帧龄 79.509 毫秒。

四步各有独立执行编号，24 条物理命令、52 个缓冲和 4 个前台任务已核实。87 个反馈样本没有联合组专属周期计账，符合独立组配置。77 个可计响应中 4 个超过 20 毫秒。切换复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/qualification-01.json -->为 1/4 项通过，尚未启用正式第 6 轮，下一项验证独立组满载。

#### 12 月 13 日放置对齐第八版通过独立组满载资格

独立组第八版固定满载资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/qualification-02.json -->通过，612.311 秒，落点误差 1.222 毫米。对齐两次检查间隔从第七版的 292.372 毫秒降至 149.776 毫秒，最终帧龄上界 765.014 毫秒。整箱比第七版同组资格慢 60.717 秒，其中抓取多用 30.281 秒。局部等待缩短，整箱提速仍未得到验证。

第 804 帧读数（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a28-alignment-readback.json -->显示客机先用 761.465 毫秒读取 29,142 字节的深度图，后用原连接读取 7,453 字节的新场景快照，用时 135.398 毫秒。内核初检帧龄上界 615.238 毫秒，复核距 1,500 毫秒上限仍有 734.986 毫秒。姿态恢复使用第 1023 帧，宿主收到指令时帧龄 432.504 毫秒。

| 动作 | 本次执行编号 | 第七版用时（秒） | 第八版用时（秒） | 第八版共同窗口内完成的后台规划 |
|---|---|---:|---:|---:|
| 空载导航 | `rex-4914a4f4-843b-491a-b597-5f40e48e8921` | 48.576 | 59.498 | 903 |
| 抓取 | `rex-33360599-86d3-467d-a887-650a817c1f87` | 216.210 | 246.491 | 3973 |
| 携箱导航 | `rex-57f0eaba-d312-4a75-8181-d2945b0898fc` | 84.542 | 91.486 | 1456 |
| 放置 | `rex-a731f217-4d99-4d32-9abf-c520103fd40a` | 201.579 | 213.837 | 3445 |

逐步数据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a28-detailed-transport.json -->记录 8,050 个双侧接触点，抬升 316.589 毫米，持箱 278.757 秒，释放后稳定 70.449 秒。26 个受力样本均合格，左、右钩力最低为 17.194、18.212 牛顿，夹紧力最低为 16.560、18.061 牛顿。两次起升前连续稳定 285、300 毫秒，抓取确认 632、599 毫秒。四类干扰覆盖每步，24 条物理命令、54 个导入缓冲、10,096 次内核加速任务授权、完成和终止均有记录。独立组无周期调度登记，16 次可计响应中 13 次超过 20 毫秒。

两版只有各一箱资格数据。第八版约 48.146 秒的额外用时出现在进入放置步骤之前，不能将整轮变慢归因于对齐连接。误差由 0.416 毫米增加至 1.222 毫米，均低于原门槛。该次没有补发正式失败箱。四项资格已过两项，接续联合组空闲与满载。

#### 12 月 13 日联合组第八版空闲资格与独立组满载时序

联合组第八版固定空闲资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/qualification-03.json -->通过，195.194 秒，误差 1.891 毫米。98 个反馈周期均和内核计账对应，有明确释放时刻的 86 个响应全部在 20 毫秒内。对齐两次检查间隔 6.359 毫秒。第八版已通过 3 项资格，联合组满载仍待验收。

第 251 帧读取耗时 331.158 毫秒，随后在原连接上读取新场景快照耗时 5.490 毫秒。两次门控的帧龄上界为 83.508、89.867 毫秒。第七版同组空闲资格两次检查间隔 17.872 毫秒，整箱 194.781 秒，落点误差 1.657 毫米。两版各一箱，不能凭此推断整箱加速。

四步与载荷核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a28-detailed-transport.json -->显示，导航、抓取、携箱导航、放置分别耗时 11.715、70.606、44.195、68.577 秒，对应 4 个不同执行编号，24 条物理命令、52 个导入缓冲和 4 个前台加速任务。轨迹有 2,591 个双侧接触样本，抬升 316.792 毫米，持箱 90.644 秒，释放后稳定 37.625 秒，未见时钟跳变。

首次验载和第一次起升前共 4 个样本左钩接触不足，重新稳定后两次起升前连续合格 147、150 毫秒。抓取确认 521、524 毫秒。左、右夹紧力最低为 15.461、16.157 牛顿。释放顺序（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/qualification-03-release-order.json -->显示前 92 个样本含双侧数据，最后 6 个样本在两次释放之间，只复核尚未释放的右侧，均合格。内核登记与注销平衡，无预算超限。86 个可计响应的中位数为 8.316 毫秒，最大 18.723 毫秒。

另对独立组两次满载资格做了宿主命令时间分段（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/D2-qual-s4-fixed-opt2-feedback-r1-a28-time-comparison.json -->。整箱增加的 60.717 秒中，四次从提交动作到宿主收到该步第一条物理命令的时间合计增加 38.453 秒，占 63.3%。其中抓取从 42.213 增至 61.749 秒。该时间段含请求处理、规划、调度与通信，无法单独归因于网络。四步共同窗口的后台规划完成速率也都下降。应先核对联合满载同一时间段，再判断是否存在稳定的额外开销。

#### 12 月 13 日四项放置对齐资格全部通过，正式切换等候场景释放

联合组第八版满载固定四步资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/qualification-04.json -->通过，整箱 507.174 秒，水平误差 1.623 毫米。新深度图与新场景快照两次复核间隔从 235.649 降至 138.417 毫秒，但首次检查时图像更旧，最终帧龄上界从 711.771 增至 775.872 毫秒，仍低于 1,500 毫秒。整箱比上版慢 24.828 秒。调度计账能对应全部 33 个反馈周期，有明确释放时间的 23 个响应中 22 个超过 20 毫秒。两组空闲和满载共四项资格均通过。正式第 6 至 10 轮的版本切换已排队，前五轮含失败保留，资格不计正式次数。

本次目录为 `D2-qual-s4-fixed-opt12-cycles-r1-a28`，与同组同负载 a27 比较。S4 同时开启处理器、缓冲区、后台规划和原生浏览器四类干扰。按四步时序（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/D2-qual-s4-fixed-opt12-cycles-r1-a28-time-comparison.json -->分解，各步合计之外还有步间切换时间。

| 步骤 | 执行编号 | 耗时（秒） | 同期后台规划次数 |
| --- | --- | ---: | ---: |
| 空载导航 | `rex-0273e66a-39dc-40b2-94c6-4740250fa1b8` | 49.114 | 834 |
| 抓取 | `rex-c247a47b-c692-41b0-aef9-3bf4bfce69de` | 184.855 | 2,334 |
| 携物导航 | `rex-59b7cb7a-b33c-4f7a-9cb7-5b372638c682` | 96.779 | 1,493 |
| 放置 | `rex-b3712ec3-555d-48b7-b107-5e9e05afcfec` | 175.757 | 2,328 |

**复核与时效。** 第 653 帧从请求到拍摄用了 316.132 毫秒。读取 26,920 字节深度数据耗时 947.495 毫秒，复用连接重新读取 7,467 字节场景快照耗时 137.831 毫秒。两次帧龄上界分别为 637.455、775.872 毫秒，复核后还剩 724.128 毫秒。复用的是连接，仍重新读取场景数据。后续姿态检查采用第 813 帧，帧龄上界 496.783 毫秒。对照版整箱用时 482.347 秒，误差 1.859 毫米。本次放置一步增加 23.718 秒，四步提交到各自首条物理命令合计仅增加 2.154 秒。两次检查之间的间隔缩短 41.3%，该结果无法证明端到端提速或长期稳定。

**受力与物理终态。** 逐步实测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a28-detailed-transport.json -->记录 12,586 个轨迹样本，6,526 个双侧接触样本，无时钟跳变。33 组左右受力采样中，首次载荷检查 3 次和首次起升前 5 次存在挂钩接触不足。左右最小夹紧力分别为 16.561、16.377 牛。两次起升前都在 1.5 秒内分别稳定 227、312 毫秒，超过 120 毫秒门槛。抓取复核各稳定 769、627 毫秒，超过 500 毫秒门槛。箱体抬升 316.645 毫米，持物 223.191 秒，已释放，落定后观测 66.629 秒。

**内核参与。** 实际收到 24 条物理命令，执行 4 个工作任务，导入 54 个图像缓冲区，7,290 次加速授权均有对应完成计数。33 个反馈周期中内核记录 2 次执行预算超限、1 次模式切换。23 个有明确释放时刻的响应中位数为 125.296 毫秒，最大 529.876 毫秒。另 10 个没有显式释放时刻，不计入响应超期分母。内核执行预算与释放到响应的墙钟时间衡量不同，不能用前者替代后者。

**转入正式。** 切换预检及待切换清单（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/formal-launch.json -->限定两组各五个未提交目录。场景释放后复验四份资格回执，核对固定顺序和优先顺序两份文件，只切换两组满载固定第 6 至 10 轮，先联合组第 6 轮。必须再见到 `placement-alignment-v8-repair/formal-transition.json` 及实际首轮记录才能认定生效。

独立 Opt2 的满载原句正式第 2 对启动记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r2-startup-verified.json -->已核实。第一箱调用 DeepSeek Flash，从提交到批准 22.393 秒。首次方案含机器人、目标货位和物体引用，未交叉使用。首步导航执行编号为 `rex-94ca44c3-ad01-4de2-bb84-71d37f31bf8c`，批准后 73.782 秒收到首条物理命令。提交到首条命令间采集到规划 463、浏览器 239、缓冲 73、处理器 164 条记录。须另核跨箱复位和八步的全程干扰，启动不计为通过。

#### 12 月 13 日独立组满载原句第二对放置失败，正式场景归档已修复

独立组满载原句第 2 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r2-release-review.json -->正式失败。第一箱 733.030 秒，抬升 316.494 毫米。放置时一侧夹爪已释放，另一侧第 1033 帧的帧龄上界为 2,147.537 毫秒，超过 1,500 毫秒，内核拒绝动作并确认保持。末端水平距离 2.503 毫米，箱体仍有接触，无有效落点。第二箱未提交。按 4 个计划箱位计，已发起 3 箱，通过 2 箱，成功 1/2 对。首次提案含三类引用，缺完整审批范围审计。部分释放未重发。已核实原仿真场景退出并修复正式双箱的归档流程。

**执行与物理证据。** 第一箱复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r2-box-01-readback.json -->对应工作流 `wf-daf80ef8-d2e1-4abc-b2cb-5d486a54ac26`。DeepSeek Flash 调用 10 次，首案与审批的提案和版本一致。缺少完整审批范围文件，综合检查保留缺测。四步均有处理器、缓冲区、后台规划、网页访问的共同负载窗口。四个执行编号如下。

| 步骤 | 执行编号 | 四类负载共同覆盖秒数 | 结果 |
| --- | --- | ---: | --- |
| 空载导航 | `rex-94ca44c3-ad01-4de2-bb84-71d37f31bf8c` | 40.195 | 完成 |
| 抓取 | `rex-4fe2a537-942a-4d27-b311-f61792931856` | 245.286 | 完成 |
| 携物导航 | `rex-bfcbe375-fc36-457b-919c-249d85b817d1` | 87.622 | 完成 |
| 放置 | `rex-bf180b82-4149-45d2-90d2-780f403ee77c` | 124.974 | 第二侧释放被拒，工作流暂停 |

轨迹共 18,198 点，无时钟跳变，双侧接触 10,333 点，其中超过 80 毫米抬升的双侧接触共 9,013 点。持物 363.084 秒，稳定落定 0 秒。43 组受力读数中左右夹紧力下限 15.323、19.034 牛，挂钩力均曾为零。两次起升前最后连续有效窗口分别为 169、201 毫秒，均在 1.5 秒内达到 120 毫秒要求。两次抓取复核分别为 659、750 毫秒，均超过 500 毫秒。该箱 44 次图像缓冲导入，43 个反馈周期，独立组调度记账为零。整个试次加速授权、完成和终态各 12,063 次。只有四个不同执行编号，第二箱与跨箱负载缺测。双箱检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-s4-opt2-feedback-r2-formal-check.json -->返回失败。

**定位超龄位置。** 年龄用客机检查时刻减拍摄时刻的保守下界计算。以下四段按同一时钟相加。缓冲线程实际消耗的处理器时间已经包含在缓冲段中。

| 释放帧 | 接收时帧龄上界（毫秒） | 接收到缓冲开始 | 缓冲读入与释放 | 缓冲结束到门控 | 检查上界 | 缓冲线程处理器时间 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1018 | 692.736 | 0.393 | 12.905 | 27.274 | 733.308 | 1.181 |
| 1033 | 840.791 | 593.421 | 689.368 | 23.958 | 2,147.537 | 24.985 |

第二侧在接收时尚余约 659 毫秒。开始处理缓冲时仅余约 66 毫秒，随后的缓冲段耗尽余量。缓冲段墙钟耗时中约 664 毫秒未体现为该线程的处理器时间。当前记录无法区分客机排队、锁等待与虚拟处理器停顿占比。上一次同组双箱 4 次释放的缓冲阶段均小于 27 毫秒。该异常发生在释放前的视觉审查，与固定四步第五轮下降前对齐检查处于不同阶段。超龄时仅有第一侧释放回执，第二侧无物理命令，已确认保持。未改变帧龄上限、求解预算、负载或动作顺序。

**归档修复与验证。** 原测量已退出场景，但 [release_native_trial.py](../../../scripts/bench/release_native_trial.py) 只读取资格目录内的退出凭据，未将正式双箱子目录中的回执交给客机退出检查。客机仍占用时第八版首次切换被保护逻辑阻止。现在同时核验正式协议、试次、箱号、审批工作流、失败终态、场景请求编号、客机与物理进程的身份及启动时间，确认私有场景为空才交回原清理流程。现场复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/i2-retired-scene/verified.json -->确认原客机与私有物理进程均已退出，原测量、轨迹相关回执及失败日志未被替换。未重发任何动作。重跑 `run_matched_s4_carry.py` 的 `--audit 4` 后登记失败。独立组下一对使用预登记的同一版本和参数观察是否再现，保留第二对结果。

第八版正式切换（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/formal-verified.json -->已生效，联合组第 6 轮已启动。两份顺序表均只改了第 6 至 10 轮的 10 个未提交目录，前五轮含失败保留，资格不计正式次数。 实测客机启用了图像缓冲、加速仲裁、视觉门控、能力调度及周期计账。下一步核对第 6 轮终态和完整物理轨迹。

#### 12 月 13 日联合组满载固定第六轮通过，独立组原句第三对启动

联合组第八版满载固定第 6 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-alignment-v8-change/D2-formal-s4-fixed-opt12-cycles-r6-formal-summary.json -->正式通过。四步耗时 424.629 秒，落点误差 2.226 毫米，两侧均已释放。第 580 帧对齐复核上界 465.958 毫秒，低于 1,500 毫秒。31 个反馈周期与内核任务逐一匹配，21 个可测响应全部超过 20 毫秒。该轮从调度到出具结论共 935.101 秒，其中归档后等待客机退出用了 368.386 秒。单独记录这段开销，不计入四步搬运耗时。

完整运输证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt12-cycles-r6-detailed-transport.json -->和测量方法审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt12-cycles-r6-matched-method.json -->对应同一批 24 条物理命令。共 10,499 个轨迹点，5,386 个双侧接触样本，未发现时钟跳变。实际抬升 316.627 毫米，持物 182.898 秒，释放后稳定 52.644 秒。四步均有处理器、缓冲区、规划和网页四类干扰。

| 步骤 | 执行编号 | 耗时（秒） | 四类负载共同覆盖（秒） |
| --- | --- | ---: | ---: |
| 空载导航 | `rex-1bef7a03-cade-4440-9092-d7c7005c06a9` | 48.756 | 47.6 |
| 抓取 | `rex-566fdba8-4221-4dbb-8649-c734c1b0c9c3` | 159.408 | 157.5 |
| 携物导航 | `rex-cb192e21-93bb-4592-88ae-91b78dfa7898` | 78.999 | 77.7 |
| 放置 | `rex-bc60f948-61e7-472c-95e3-350659a0f497` | 136.625 | 135.5 |

**载荷与门控。** 左右最小夹紧力分别为 17.637、17.887 牛。首次起升前有 3 个样本挂钩接触不足，随后两次起升均在 1.5 秒内获得连续 150、250 毫秒的有效窗口，超过 120 毫秒下限。两次抓取复核连续稳定 659、1,069 毫秒，均超过 500 毫秒。第六轮对齐复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt12-cycles-r6-alignment-readback.json -->取得 26,532 字节新深度数据，随后复用连接读取 7,466 字节新场景快照。两次检查间隔 50.764 毫秒。上轮间隔 672.674 毫秒，复核时上界已达 1,509.566 毫秒。两轮首次检查帧龄不同，单轮结果无法归因于连接复用。两侧释放时帧龄上界分别为 274.393 和 393.211 毫秒。

**内核与耗时。** 实际导入 54 个图像缓冲区，4 个前台任务和 5,644 个后台任务对应 5,648 次加速授权与完成。31 个周期有 1 次预算超限、1 次模式切换。21 个有明确释放时刻的响应中位数 123.204 毫秒，最大 613.660 毫秒。其余 10 个不能判定响应是否超期。联合组满载固定成功箱的耗时中位数为 428.319 秒，水平误差中位数为 2.176 毫米。

**归档耗时。** 调度至开始测量用时 103.363 秒，含负载准备等工作的测量区间为 443.333 秒，其中四步执行 424.629 秒。写入归档 17.396 秒，随后到场景与客机退出 368.386 秒，最后复核 2.624 秒。串口两次出现命令行就绪标记，都没有关机执行标记，日志显示命令与提示符交错并进入续行。原有退出流程在常规关机超时后复核了私有快照身份和空场景，再关闭该测试客机。

**下一项。** 独立组满载原句第三对启动证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r3-startup-verified.json -->记录首箱从提交到批准 17.447 秒，批准到首条物理命令 59.722 秒。首次提案含机器人、箱体和货位引用。导航执行编号为 `rex-a209bf25-a3d9-42f9-b203-5f143e90dd5b`。整对仍需核实两个终态和中间复位。

#### 12 月 13 日修复归档后串口命令发送过早，待真实客机退出验证

联合组满载固定第 6 轮的原始标记核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/console-prompt-after-ready-v1/before.json -->显示，两次关机命令都在新的命令行提示符出现之前开始回显。两次均停在续行提示，没有收到执行确认。正常测量在此之前已结束，四步执行结果保留。

在 [democtl.sh](../../../scripts/democtl.sh) 中，只有接收到就绪标记以及紧随其后的完整 StarryOS 命令行提示符，才发送原关机命令。保留原等待上限、场景所有权检查、常规关机与超时后处置顺序，未改动运行中的机器人、仿真物理和实验计时。

在隔离的串口通信回放中，旧脚本在提示符分段到达和只有就绪标记时均过早发送。修复后四项回放（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/console-prompt-after-ready-v1/replay-pass.json -->通过。分段接收或一次收到完整提示符时均只发送一次，只有回显或缺少新提示符时均不发送。独立组第 3 对使用正常退出流程验收。当前仍在搬运，没有提前操作客机，也没有将回放当成实际节省时间。

从仓库根目录执行以下命令读回现场结果。脚本只核验已归档的串口标记、身份和退出回执。未结束返回 2，证据未通过返回 1，通过返回 0。

```bash
review=build/bench/D2-opt2-integration/ce-validation/reviews/console-prompt-after-ready-v1
python3 -B "$review/verify_exit.py" D2-formal-design-chain-s4-opt2-feedback-r3
```

#### 12 月 13 日独立组满载原句第三对首箱与复位通过

首箱核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r3-box-01-readback.json -->显示原句由 DeepSeek Flash 实际规划，首次计划三类引用齐全并获批，模型调用 12 次。首箱用时 705.056 秒，误差 0.716 毫米，实际抬升 316.557 毫米，持物 279.869 秒，释放后稳定 79.445 秒。17,434 个轨迹点中双侧接触 8,055 个，抬升超过 80 毫米时有 6,894 个双侧接触样本，释放后有 1,970 个双侧脱离样本。未发现时钟跳变。

**起升检查。** 29 组受力记录中两组挂钩接触不足，左右最小夹紧力为 16.760、15.856 牛。两次起升前的连续稳定窗口为 228、293 毫秒，均在 1.5 秒时限内。两次抓取复核稳定 647、734 毫秒。实际导入 60 个图像缓冲区，13,648 次加速授权、完成和终态一致。独立组未开联合调度，29 个反馈周期中调度记账为零。有明确释放时间的 19 个响应均超过 20 毫秒。

**超龄发生在抓取阶段。** 门控时序（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r3-box-01-gate-timing.json -->显示，第 194、255 帧用于机械臂移动时年龄上界分别为 1,781.614、2,147.589 毫秒。两次均确认保持，宿主未收到被拒的命令。工作流按原规则重新取景、定位并生成候选，再继续抓取。第 194 帧在客机接收后至缓冲开始等待 363.505 毫秒，缓冲读入与释放又占 396.251 毫秒。第 255 帧刚接收时帧龄上界就已达 1,519.440 毫秒。两侧真正释放时的上界为 359.410、647.599 毫秒，分别只有一份对应回执。上一对第二侧超龄未释放的问题本箱未复现，其他动作仍有超龄风险。

**跨箱复位。** 复位证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r3-interim-transition.json -->确认同一客机中场景代次从 2 变为 3。复位间隔 60.129 秒，四类负载共同覆盖 59.582 秒，后台规划完成 1,183 个任务。处理器压力进程与规划进程均保持原身份，缓冲持续占用，网页没有重置。首箱与复位验收不单独增加正式双箱对数。

#### 12 月 13 日独立组满载原句第三对搬运通过，第二箱首案引用不全

独立组满载原句第 3 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r3-pair-review.json -->符合原搬运判据，两箱分别用时 705.056、641.463 秒，落点误差 0.716、2.244 毫米。8 个不同执行编号，52 条物理命令，四类干扰贯穿八步与复位。第一箱抓取前出现两次超龄，均在保持后重新取景，两箱均收到双侧释放回执。第二箱首份提案没有显式机器人引用，审批与执行设备一致。首案引用齐全 1/2，综合证据检查仍未全部通过。累计实际发起 5 箱，搬运成功 4 箱，计划箱位 6 个，成功 2/3 对。

**正式成绩与额外检查。** 原句与物理审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-s4-opt2-feedback-r3-reviewed.json -->核对两份原句、两份审批及两个工作流。两箱合计 23 次 DeepSeek Flash 调用，未发现网络重试或传输错误。两份获批提案与第一份可用计划的编号、修订号相同。第二箱有目标和货位引用，机器人名称未在首案显式给出。已核对审批对象、执行设备分配、任务资源与模型匹配。按原组口径记本对通过，附加审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-s4-opt2-feedback-r3-formal-check.json -->保留第二箱首案缺项，`--audit 5` 返回 1，不计为完整证据通过。

**第二箱物理记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r3-box-02-readback.json -->。** 工作流为 `wf-c2951255-eb6d-4987-9260-1ebeae93dd6b`。共 15,863 个轨迹点，无时钟跳变，7,997 个双侧接触样本。实际抬升 316.579 毫米，持物 280.435 秒，释放后落定 81.235 秒，2,013 个样本显示双侧均脱离。33 组力数据中有 2 组在首次验载时挂钩接触不足，后续左右最小夹紧力分别为 16.523、16.364 牛。起升前最后有效窗口分别为 180.841、131.708 毫秒，均在 1.5 秒内达到 120 毫秒。两次抓取复核连续有效 553.408、636.183 毫秒。两侧释放帧龄上界（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt2-feedback-r3-box-02-gate-timing.json -->为 740.216、618.534 毫秒，均收到唯一物理回执。

| 步骤 | 首箱执行编号 | 第二箱执行编号 | 四种负载共同覆盖秒数（首箱 / 第二箱） |
| --- | --- | --- | ---: |
| 空载导航 | `rex-a209bf25-a3d9-42f9-b203-5f143e90dd5b` | `rex-a3f1498c-49bf-40b9-83a4-a5c67c78d64a` | 34.942 / 34.774 |
| 抓取 | `rex-44cdd94f-8645-4d84-ab6c-60ff74115e05` | `rex-50c442ae-7e9b-4eb7-b604-73428566a55d` | 275.103 / 199.527 |
| 携物导航 | `rex-832a7165-6551-4884-b0f4-2f337f4c4626` | `rex-5e0db2f9-877b-407a-a8ff-427379de1254` | 67.164 / 65.310 |
| 放置 | `rex-0a97d96c-8e72-4762-b3d7-37f45c5bbbe6` | `rex-0796b354-a907-4c5b-95a7-ca3f127b7c50` | 169.715 / 175.051 |

**机制与时序。** 两箱分别导入 60、52 个图像缓冲区。第二箱开始前累计加速授权 14,015 次、完成 14,014 次，故该箱窗口内完成数比授权多一次。全程最终授权、完成和终态均为 26,975 次，含前台 10 次和后台 26,965 次，退出时队列为空。两箱合计 62 个反馈周期，独立组无联合调度计账。可确定释放时刻的 42 个周期中有 35 个响应超过 20 毫秒。资源保持单个虚拟处理器、4,096 兆二进制字节内存、内核虚拟机加速和 3 秒求解预算。四个成功箱的用时中位数为 693.038 秒，落点误差中位数为 0.749 毫米。

真实客机退出验收（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/console-prompt-after-ready-v1/D2-formal-design-chain-s4-opt2-feedback-r3-exit.json -->通过。等待新提示符后，首次发送关机命令即收到执行确认，无续行和强制退出。场景停止请求到退出回执用时 7.999 秒。上次关机异常的联合固定第 6 轮同一段用时 368.095 秒。两次分属不同工作流，仅说明本次恢复正常，不把差值折算成搬运提速。

独立组满载固定第 6 轮已接管场景。联合组满载原句第 3 对按预登记顺序等候，不重启现有客机。

#### 12 月 13 日两次满载抓取均在复核时限后收到最后一个状态

独立组满载固定第 6 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/lift-stage-r6-r3-deadline/D2-formal-s4-fixed-opt2-feedback-r6-deadline.json -->在抓取复核超时后保持箱体。第八版两组各完成一次满载正式试次，独立组本轮没有进入放置阶段，无法对比本轮对齐耗时或落点。

联合组满载原句第 3 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/lift-stage-r6-r3-deadline/D2-formal-design-chain-s4-opt12-cycles-r3-deadline.json -->第一箱耗时 245.334 秒，抬升 44.325 毫米后保持，未释放。首次起升前验载超时，重验后允许起升，最终抓取复核又超时。只启动一箱，按整对失败登记。已测三对中物理落位 4 箱，满足各步干扰条件 3 箱。

| 试次 | 独立固定第 6 轮 | 联合原句第 3 对第一箱 |
| --- | ---: | ---: |
| 观察时间（秒） | 207.905 | 245.334 |
| 抬升（毫米） | 85.484 | 44.325 |
| 双侧接触采样点 | 1,271 | 1,027 |
| 物理命令 / 释放命令 | 12 / 0 | 11 / 0 |
| 第二次抓取复核三个样本开始时刻（毫秒） | 0.1、100.4、1,048.5 | 0.1、295.7、595.9 |
| 三个样本完成时刻（毫秒） | 69.0、950.7、1,592.6 | 275.3、575.5、1,721.3 |
| 内核任务对应数 / 反馈周期 | 0 / 21 | 27 / 27 |
| 响应超过 20 毫秒 / 有明确释放时间 | 15 / 16 | 20 / 22 |

时刻从各自 1.5 秒复核窗口起点算起。两组最后三个受力样本都合格，前两次读取的起始时刻相距均不足 500 毫秒，最后一次结果又迟于截止时刻。两次有效稳定确认均为 0 毫秒。动作接口完成返回与抓取确认通过分开核对。独立组两次起升前的有效稳定期为 143、443 毫秒，第一次抓取复核为 599 毫秒。联合组首次起升前有四次接触或支撑不足，末次读取迟到 90.751 毫秒，返回 `LOAD_NOT_STABLE`。随后重新检查，起升前有效稳定 150 毫秒，仅有一次实际起升。两次均确认保持，落点缺测。

独立组逐步记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt2-feedback-r6-detailed-transport.json -->中导航与抓取编号为 `rex-aae42b6a-abb0-48d2-a0eb-0a78b0936f60`、`rex-972a2f6c-c81b-4247-8df7-7539175ce145`。两个已执行步骤四类干扰共同覆盖 39.660、164.081 秒。后两步未执行，整轮满载证明不完整。联合组第一箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-s4-carry-v1/D2-formal-design-chain-s4-opt12-cycles-r3-box-01-readback.json -->工作流 `wf-c44990a4-0c2c-4dbe-b2d3-1580d18a2a2b` 的两次执行编号为 `rex-6fe2765a-a43b-4c94-af89-d565ecb1b0b4`、`rex-73d26d06-5141-4b89-88a2-346ff3be381c`。四类干扰共同覆盖 27.478、118.487 秒。DeepSeek Flash 调用 10 次，首份提案包含三类引用，完整范围证据缺测。双箱审计只见两次执行，整对判失败。加速授权、完成与终态均为 4,795 次。两组均未发现时钟跳变。

实装镜像的源码校验表明，起升和验载已有连接复用，抓取后复核仍逐次单独读取。旧记录无法精确拆分网络与调度等待，不能直接断言建连是唯一原因。下一步只在一次复核内复用连接，对每次实时状态重新读入和校验，保留 20 毫秒周期、500 毫秒稳定期和 1.5 秒时限。

两次真实退出均在看到完整提示符后获得关机确认，用时分别为 9.412、8.222 秒，未使用强制退出。

#### 12 月 13 日第九版抓取复核镜像与试次登记

针对两组抓取复核都在最后一个状态迟到时保持的问题，新增[连接复用与逐次校验](../../../scripts/bench/audit_grasp_stream.py)及[两组镜像生成和资格登记](../../../scripts/bench/stage_s2_grasp_seed.py)。在一次 VerifyGrasp（抓取后复核）调用内，第一次读取新建连接，后续读数复用这个连接，每次都向仿真端请求全新的机器人状态。上一轮读数不作为下一轮的受力值。复核退出时关闭该连接。

镜像和清单核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/build-verified.json -->确认两组仅调整载荷读取模块。内核、物理模型、运动求解器以及第八版下降前的双重对齐检查均保留。原有 20 毫秒采样周期、起升前 120 毫秒与抓取后 500 毫秒稳定要求以及 1.5 秒获取时限不变。新增逐条核验机器人和场景代次、请求与接收时间、响应状态码、仿真采样时刻与连接复用记录。仿真采样与客机计时两个窗口均须达到 500 毫秒。

已复读第八版第 6 轮原始成功与失败，两组原回执保持一致。新建四个 a29 资格目录，只用于两组空闲和满载各一次的验证。首项独立组空闲客机已实际启动。正式试次目录与正式计数未改动。自然语言链使用单独镜像，仍需单独验证。

#### 12 月 13 日独立组第九版空闲资格通过，满载开始

独立组第九版固定四步空闲资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/qualification-01.json -->通过，170.435 秒、1.653 毫米。两次抓取后复核各读取 18 个新状态，其中各有 17 次复用连接。客机与仿真两端的连续稳定时间均超过 500 毫秒。上版同组空闲资格用时 180.049 秒、误差 1.694 毫米。单组各一次空闲测试不能证明满载超时已经消除，资格不计正式轮数。

四步回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt2-feedback-r1-a29-detailed-transport.json -->显示 24 条物理命令、52 次图像缓冲区导入、4 次加速授权和 4 次完成。共 2,245 个双侧接触样本，实际抬升 316.776 毫米，持物 79.765 秒，释放后稳定 30.172 秒，未见时钟跳变。首次验载有两个左侧挂钩接触不足样本。左右最小夹紧力为 14.935、15.743 牛。起升前两次稳定时间为 145、134 毫秒，均在 1.5 秒内达到 120 毫秒要求。两侧释放各执行一次，对应视觉帧龄上界 93.012、103.959 毫秒。

| 步骤 | 执行编号 | 耗时（秒） |
| --- | --- | ---: |
| 空载导航 | `rex-7feb9a9f-a821-48b1-bc87-28601e3f694c` | 11.707 |
| 抓取 | `rex-3fb430c9-ad38-4a15-9706-5977d2e089cd` | 58.973 |
| 携物导航 | `rex-2ee290d1-e3b5-4283-9464-145fdd6fdc1f` | 41.624 |
| 放置 | `rex-88ff3f32-9e5a-48ad-b9fa-78ae4fc63189` | 58.000 |

逐次读取验证（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a29/grasp-stream-audit.json -->中，两次复核的客机有效稳定时间分别为 518.300、527.218 毫秒，仿真状态时刻跨度为 516.770、525.567 毫秒，距截止时刻尚余 952.000、962.856 毫秒。上版同条件的两次余量为 932.039、969.388 毫秒，未见两次都增加。独立组记录 86 个反馈周期，未启用联合组调度计账。76 个有明确释放时刻的周期中有一次超过 20 毫秒，最大值 20.577 毫秒。

正式切换程序增加 `--grasp-stream` 预检，重算连接、受力、真实物理轨迹、内核与同负载证据。当前仅 1/4 项资格通过，预检拒绝切换，两个正式顺序表中的未提交项目仍使用原版本。独立组满载已进入另一个目录，等待原条件回归。

#### 12 月 13 日独立满载第九版资格 a29 在起升前停止，保留原始失败

独立组第九版满载资格 a29（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/qualification-02-a29-failed.json -->在起升前验载失败，耗时 176.344 秒。四次读数依次合格、失去左钩支撑、合格、失去双钩支撑。未达到连续 120 毫秒，机器人保持，未执行起升或抓取后复核。相同镜像、空闲对照和四类负载的资格复测 a30 已启动。正式轮数未变。

取货导航执行号 `rex-ed0b7185-c18f-4f29-af80-104910146dc6`，45.265 秒。抓取执行号 `rex-eb4ce923-584e-4e72-966a-a8a5302387c6`，130.769 秒。工具检测服务返回成功，工作流仍判定未形成可靠承载，连续两条保持命令后进入等待。4,373 帧轨迹中 379 帧双侧接触，最高抬升只有 2.820 毫米，没有落点可评。两个已执行步骤的缓冲、规划、处理器、浏览器压力均有共同活动区间。观测到 21 次缓冲导入，后台与前台合计 3,354 次工作授权与等量完成。没有后两步，不能算全程满载通过。

|验载读数|左钩力（牛）|右钩力（牛）|读状态耗时（毫秒）|判定|
|---|---:|---:|---:|---|
|1|17.419|15.499|929.178|合格|
|2|0|25.143|111.407|左钩失去支撑|
|3|14.607|18.747|100.629|合格|
|4|0|0|129.932|双钩失去支撑且超时|

最后一读越过 1.5 秒期限 30.662 毫秒。逐条回放显示即使只看受力，也没有连续两个合格样本。夹紧力始终超过 15 牛，夹紧并不保证钩住箱底。首读从收到响应头至读完正文相隔 667.727 毫秒，上版同组满载资格为 135.2 毫秒。此区间包括客机等待调度，证据不足以归因于网络。第九版改动的 `VerifyGrasp` 在起升之后才会执行，本轮没有测到其满载效果。

复测登记（本机记录）<!-- build/bench/D2-opt2-integration/grasp-stream-v9-repair/registered-retry.json -->只增加独立组一次同条件资格复测。前置检查核对原失败归档、保持动作、场景释放和镜像摘要，保留原有 4 项资格门槛。仅更新尚未提交的联合空闲资格依赖。预检（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/qualification-retry-a30/preflight-01.json -->确认只有独立空闲通过，正式第 7 轮未开放。若仍然失钩，先查受力与采样间隙，不连续重试挑选成功结果。

#### 12 月 13 日两组正式进度复核与独立满载资格 a30 起升记录

独立组满载复测 a30 的中间轨迹（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/qualification-retry-a30/partial-motion.json -->显示，抓取后最大抬升 316.601 毫米，超过 80 毫米的 2,885 帧均有双侧接触，已提交携物导航。尚待放置、释放与全程检查。此次复测不占正式箱位。

逐项对账表（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/qualification-retry-a30/formal-status-before.json -->将正式矩阵按历史 Opt1 的工况名称逐条合并。每个负载的七项能力合计一个工况，每组 5 项达到轮数、2 项部分完成、18 项没有正式轮次。独立组已发起 35 箱，联合组 36 箱。两组都占用 37 个计划箱位，一对中途终止时未启动的第二箱不补发。三路并发按每轮三个请求计算，每个负载的 30 轮对应原记录 90 个请求。
 
原句搬运采用单独的 `lift-stage-v1` 客机，未随固定四步切换。原句复核候选改动（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-grasp-v1-candidate/plan.json -->已做离线检查。两组分别重建原版验载模块并与原镜像清单比对，保留已有验载与时限判断。候选补丁仅扩展抓取复核时的新状态读取与相关验收入口，尚未应用、制镜像或实跑，不能计为完成。

#### 12 月 14 日独立组第九版满载复测 a30 完成，固定四步资格通过两项

独立组第九版满载复测 a30（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/qualification-02.json -->通过，用时 568.089 秒，抬升 316.601 毫米，释放后落点误差 1.971 毫米。两段起升前验载分别稳定 141、315 毫秒。两次抓取复核均在 1.5 秒内完成，四个动作都有四类干扰。首次资格 a29 失败保留，本次通过只计资格。

四个不同执行编号的取货导航、抓取、携物导航、放置分别耗时 65.092、223.140、85.906、193.013 秒。14,036 帧轨迹中双侧接触 7,302 帧，抬升并双侧接触持续 252.354 秒，释放后稳定观察 78.887 秒。共 24 条物理命令、54 次缓冲导入、4 个前台工作任务。独立组无联合调度计账。抓取复核分别读取 12、6 次新状态，复用连接 11、5 次。第一次客机与仿真时钟分别稳定 571.820、500.871 毫秒，第二次 823.876、619.890 毫秒，距离超时尚余 858.775、552.548 毫秒。

逐次受力和时序（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt2-feedback-r1-a30-detailed-transport.json -->显示第一次起升预检的八次读取中仍有三次不合格，连续稳定窗口在失钩后重新计算，最终三次连续通过。36 次有明确释放时刻的反馈中 28 次超过 20 毫秒，不能据此宣称满足实时性。对照第八版同组满载资格 612.311 秒、1.222 毫米，本次缩短 44.222 秒，误差增大 0.749 毫米。各一次成功样本不足以推断平均收益。正式轮数不变，第七轮仍关闭，等待联合组独立验收。

#### 12 月 14 日联合组第九版空闲资格 a29 四步通过，内核任务逐次匹配

联合组第九版空闲资格 a29（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/qualification-03.json -->通过，187.390 秒、1.978 毫米。两次抓取复核各读 18 次新状态，客机与仿真时钟都达到 500 毫秒。联合组 91 次反馈逐条匹配 91 个内核任务，同版独立组空闲 86 次反馈无此类任务。两项空闲资格均未占用正式轮次。

四步用时依次为 11.641、68.741、40.915、65.980 秒。4,615 帧轨迹中 2,503 帧双侧接触。最高抬升 316.770 毫米，抬升后持续接触 88.106 秒，释放后稳定观察 32.829 秒。24 条物理命令、52 次缓冲导入及 4 次工作授权与完成均已核对。两次起升前验载稳定 126、145 毫秒。第一次起升前有 3 次不合格，最后 5 次连续合格才起升。抓取复核两次各复用连接 17 次，客机稳定 508.528、526.737 毫秒，仿真稳定 510.118、528.892 毫秒。

周期与动作证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-hold-idle-opt12-cycles-r1-a29-detailed-transport.json -->显示，81 次有明确释放时刻的反馈中有 4 次响应超过 20 毫秒，内核记录 1 次处理器预算超限、1 次模式切换。响应时间包含等待读取，和内核计算的处理器消耗分开统计。第八版同组空闲资格 195.194 秒、1.891 毫米。第九版此次快 7.804 秒，误差大 0.087 毫米。正式切换预检已认可三项，仍需联合满载的完整物理、压力与调度证据。

#### 12 月 14 日联合满载第九版通过，固定四步恢复正式第七轮

联合组第九版满载资格 a29（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/qualification-04.json -->通过。用时 450.183 秒，误差 1.768 毫米，31 次反馈全部匹配内核任务。21 次有明确释放时刻的反馈全部超过 20 毫秒，整箱通过并不代表满足实时性要求。切换记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/paired-formal-transition.json -->确认第九版四项资格均有通过记录，共实际运行五次，独立组首次满载失败仍保留。仅切换两组未提交的第 7 至 10 轮固定四步，原句搬运仍待单独验证。

四步分别为 49.938、171.756、86.656、140.880 秒，四个不同执行编号均已完成。11,107 帧中 5,728 帧双侧接触，抬升 316.638 毫米，带载接触 196.221 秒，两次释放后稳定观察 53.901 秒。两次起升前连续稳定 162、254 毫秒。两次抓取复核读取 6、4 次独立状态，连接分别复用 5、3 次。客机时钟的稳定时间为 694.947、650.158 毫秒，仿真时钟为 586.254、544.313 毫秒。至 1.5 秒截止点仍余 691.721、738.074 毫秒。

四步中四类干扰的共同活动时间分别约 48.9、171.0、85.9、139.4 秒。24 条物理命令与 54 次缓冲导入均已核对，前台工作任务 4 个。含背景负载在内的工作授权与完成各 7,880 次。联合组比独立组多启用能力调度和周期控制计账，31 次反馈对应 31 个内核任务，处理器预算超限 0 次。21 次可计算唤醒至结束耗时的反馈，中位 105.486 毫秒，最大 194.930 毫秒。等待状态响应也占用实际时间，仅看处理器预算会低估超时。逐次证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-s4-fixed-opt12-cycles-r1-a29-detailed-transport.json -->

| 第九版固定四步资格 | 独立 Opt2 耗时与误差 | 联合 Opt1+Opt2 耗时与误差 | 联合相对独立 |
|---|---|---|---|
| 空闲 | 170.435 秒，1.653 毫米 | 187.390 秒，1.978 毫米 | 慢 16.954 秒，误差大 0.325 毫米 |
| 满载成功试次 | 568.089 秒，1.971 毫米 | 450.183 秒，1.768 毫米 | 快 117.906 秒，误差小 0.203 毫米 |

差值由未舍入数据计算。每格各一次成功，独立组满载另有一次起升前失败。此表只能说明两组本版可以完整执行固定四步，不能推断平均加速幅度或各机制贡献。原第八版联合满载资格 507.174 秒、1.623 毫米，本次快 56.991 秒，误差增加 0.145 毫米。

正式切换（本机记录）<!-- build/bench/D2-opt2-integration/grasp-stream-v9-repair/formal-transition.json -->同时核对同组空闲、满载镜像及对照，校验原矩阵未变。两组第 1 至 6 轮连同失败均保留。复核入口为仓库根目录的 `python3 scripts/bench/activate_s2_posture_formal.py --grasp-stream`，仅在四项就绪且未切换过时才加 `--apply --wait-for-scene`。此操作已完成，勿重复执行。独立组第 7 轮已启动，待归档后再计数。

#### 12 月 14 日独立组满载正式第七轮启动复核

启动记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/D2-formal-s4-fixed-opt2-feedback-r7-startup.json -->核对了正式标记、严格满载、种子 7、一个虚拟处理器、4,096 MiB 内存、KVM 硬件虚拟化和 3 秒求解预算。与同组空闲资格使用相同镜像、内核和机制。取货导航执行号 `rex-347eacca-64b0-4d8e-8f10-cf6fd15a0bb2`，抓取执行号 `rex-1fb1b81c-978e-4dd4-b894-c990478ccc8b`。两次均收到提交回执，整箱结果待终态确认。

启动检查更正（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/startup-generation-review.json -->记录了第一次只读检查将复位前后的代次误作相同的情况。固定流程在登记后复位场景一次，再激活四类负载。复位前代次为 1，压力、轨迹和动作回执对应复位后的代次 2，场景与客机未变。正式轨迹文件名包含本轮编号 `traj_S4_r7.jsonl`。此次只更正复核方法，实验继续使用原进程，没有重发动作。

#### 12 月 14 日独立组第九版满载固定四步正式第七轮通过

独立组第九版满载固定第 7 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/D2-formal-s4-fixed-opt2-feedback-r7-review.json -->正式通过。558.475 秒，误差 1.490 毫米。首次验载有四次左钩失去支撑，最后三次连续合格才放行。两次抓取复核均在时限内完成，原第 6 轮失败保留。

取货导航、抓取、携物导航、放置分别用时 48.330、227.864、90.847、190.622 秒，四个执行编号均终态完成。13,804 帧轨迹中双侧接触 7,343 帧，最大抬升 316.559 毫米，抬升后持续双侧接触 251.415 秒。两次释放已回执，稳定观察 82.698 秒。轨迹与仿真时钟跨度差约 1.1 毫秒，无异常跳变。工作流用时 558.475 秒，后续归档与客机释放未计入该时间。

首次验载十次读取中有四次左钩力为零，连续窗口逐次重算，确认时距截止点只剩 183.739 毫秒。两次起升前客机与仿真分别连续稳定 182.281 与 156.169 毫秒、263.750 与 245.354 毫秒。两次抓取复核各读四个独立状态，客机与仿真分别连续稳定 580.403 与 595.892 毫秒、630.010 与 552.337 毫秒，至截止点仍余 622.100、778.766 毫秒。

逐次受力、视觉与内核记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-s4-fixed-opt2-feedback-r7-detailed-transport.json -->显示，四步都有四类压力，共 24 条物理命令、54 次缓冲导入、4 个前台工作任务。含背景任务的加速授权和完成各 10,255 次。33 次反馈没有联合调度计账，符合独立组配置。23 次有明确释放时间的响应均超过 20 毫秒，中位 93.466 毫秒。此次整箱通过、实时性仍未达标。独立满载固定正式累计 4/7，尚需 3 箱。

#### 12 月 14 日联合组固定正式第七轮放置终态尚未收到，暂停判定

联合组满载固定第 7 轮中间记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/joint-r7-terminal-wait.json -->已收到 24 条物理命令，轨迹可见双侧脱离，但放置尚无终态。客机串口与三类负载采样停止更新，物理轨迹及浏览器采集仍在写入。暂不计入正式分母。

放置执行号 `rex-16ad46fd-1dc7-45aa-971c-1e39ee88d4b8`。取证时串口已有 236 秒无新记录，进程仍存在，尚无法判断客机失去响应的具体原因。保持原试次与时限，不重发。

#### 12 月 14 日联合组满载正式第七轮归档失败，定位到文件系统缓存锁

联合组第九版固定满载第 7 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/grasp-stream-v9-change/joint-r7-observation/failure.json -->正式失败。物理轨迹显示双爪脱离，箱心距目标 1.320 毫米，放置终态超时且三类压力中断。内核采样 60 次有 57 次落在文件系统缓存的同一锁等待循环。受力和周期计账缺测，末帧距离不计入成功箱统计。

前三步终态完成，耗时分别为 48.785、163.750、76.751 秒。放置耗时 671.923 秒，含原超时后的停止处理，整轮 961.777 秒。四个执行编号均已登记。23,782 帧中有 5,221 帧双侧接触，抬升 316.641 毫米，持续双侧承载 176.503 秒，松开后稳定观察 596.244 秒。仅就物理结果看箱体已到位。任务未返回放置成功，不能按成功箱计算。

每步都存在四类压力共同活动片段，但缓冲、处理器和规划的最后记录比放置结束早约 537、536、536 秒，随后只有浏览器和宿主物理轨迹继续更新。未获得客机的回收确认，已由原回收脚本核验场景所有权、停止专用仿真并释放一次性客机。常规审计因缺少能力调用记录无法完成，未将内核周期、逐次受力和抓取复核填为零。

通过 QMP（虚拟机监控协议）只读采样，使用该客机实际内核文件反查，定位到 `InodeCache::get_mut`（读取可修改的文件元数据缓存项）反复等锁。两次相隔 32.392 秒的观察中，栈地址和锁地址均相同，锁字节始终为 1。没有观测到持锁者身份。单虚拟处理器下，读者持锁时被抢占可能使写者占用唯一处理器持续等待。现有 `inode-reader-kernel-r1` 已给无阻塞缓存查询增加短暂禁止抢占的保护。原句流程具备选择该内核的入口，固定四步仍沿用旧内核。计划保留第九版用户态镜像，分别验证两组在新内核的空闲及满载表现。第七轮失败留在正式分母。

#### 12 月 14 日固定四步接入已有缓存读取保护，核实联合组空闲资格启动

固定四步内核接入核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/start-01.json -->已确认，联合组空闲资格 a31 使用带缓存读取保护的内核，仍用第九版用户态镜像。启动核验不计正式轮次。

旧路径允许测量类任务选用已修复内核，固定四步则直接复用了对照客机的内核。现在[启动脚本](../../../build/bench/D2-opt2-integration/run_camera_clock.py)只给显式登记 `fixed-inode-reader-v1` 的固定任务选择修复内核，保留原镜像和求解器摘要校验。[新增核验](../../../scripts/bench/audit_s2_inode.py)检查内核来源、镜像版本、独立与联合机制开关以及满载与空闲的同规格关系。控制器和同轮次审计均已接入该检查。旧记录仍按各自启动内核核验。

启动前四种组合均通过来源校验，12 次故意替换内核、镜像或来源标识的离线检查均被拒绝。客机引导记录、内核文件摘要和试次启动记录一致。按实际二进制文件核对，旧内核三个缓存直读调用点中有保护的为 0 个，新内核三个均有保护。仅在不等待输入输出的短查询期间阻止抢占。保留 1 个虚拟处理器、4,096 MiB 内存、3 秒求解预算、种子 7 和原安全阈值。

登记顺序（本机记录）<!-- build/bench/D2-opt2-integration/fixed-inode-reader-v1/registered.json -->为联合空闲、联合满载、独立空闲、独立满载。正式第 8 轮仍未开放。原句搬运候选与此次启动变更只做了隔离目录下的兼容性检查，未切换原句任务。

#### 12 月 14 日联合空闲 a31 仅留诊断，恢复硬件加速与共享仿真后复测

联合组修复内核空闲 a31（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/interrupted-idle-a31/interruption.json -->四步物理完成，197.677 秒、1.981 毫米。系统重启后缺少原控制器退出状态和客机回收确认，未计为资格通过。另登记同条件空闲复测 a32。

4,856 帧轨迹无时钟跳变，原始文件记录了四个已完成执行编号。最大抬升 316.733 毫米，负载接触 94.430 秒，释放后稳定 36.244 秒。两次起升前验载稳定 137、131 毫秒，抓取复核 503、520 毫秒，97 次反馈逐项匹配内核任务。宿主场景停止返回成功，仍缺少最终控制器回执。原目录保留，未把该次结果补写成成功。

已重新加载 KVM（内核虚拟机）模块，恢复实验账户访问并实际创建测试虚拟机。复测首次启动在共享仿真服务的空闲检查处遭到拒绝，尚未创建试次目录或提交动作。保留错误日志，按原程序摘要和资产路径恢复本地 8036 端口服务，经空闲检查后沿用预留编号。复测只占用一个资格目录，正式第七轮未重跑。

#### 12 月 14 日联合组修复内核空闲复测 a32 通过

联合组新内核空闲复测 a32（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/qualification-01.json -->通过。整箱 157.925 秒，误差 1.690 毫米，92 次反馈全部匹配内核任务。该结果仅作固定四步资格。

四步用时依次为 9.789、54.162、36.540、57.355 秒。3,921 帧轨迹中 2,041 帧双侧接触，最大抬升 316.975 毫米，承载 72.278 秒，释放后稳定观察 34.585 秒。首次起升前的十次验载有两次不合格，稳定窗口重算。两次起升前分别确认 138、127 毫秒。抓取复核分别读 19、21 个新状态，客机和仿真时钟连续稳定时间分别为 513.863 与 511.113 毫秒、516.176 与 514.864 毫秒。

24 条物理命令、52 次缓冲导入、4 次工作授权和完成均有记录。82 个明确给出释放时刻的反馈周期中，响应时间最大 14.337 毫秒，本次没有超过 20 毫秒。旧内核同组空闲资格为 187.390 秒、1.978 毫米。两次测试跨主机重启，不能将差值单独归因于内核改动。已核对客机和场景回收，预检认可第 1 项资格。

#### 12 月 14 日联合组新内核满载复测 a31 完成放置，四类压力持续到终态

联合组修复内核满载资格 a31（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/qualification-02.json -->四步均完成，用时 486.491 秒，水平误差 2.228 毫米。内核记录匹配 37/37 次反馈，能核算响应的 27 次中有 21 次超过 20 毫秒。修复版已通过联合组空闲、满载两项验证，仍需独立组两项。该轮未计入正式第 8 轮。

空手导航、抓取、携物导航和放置分别用时 60.968、193.555、90.054、141.262 秒。四个执行编号不同，均有完成回执。12,074 帧物理轨迹中，最大抬升 316.597 毫米，双侧持物 209.929 秒，松爪后稳定观察 52.381 秒。记录到两条释放指令。两次抓取复核各读取 4 个新状态，客机时钟稳定期 782.5、691.5 毫秒，仿真端为 627.0、535.2 毫秒，均超过 500 毫秒。共 24 条物理命令，54 次缓冲导入和 4 个前台工作任务。轨迹时钟检查通过，场景与客机已释放。

处理器、缓冲、网页和规划四类负载在各步共同覆盖 59.0、192.9、89.0、140.1 秒，最后采样均不早于放置终态。四类记录中最大的相邻采样间隔为 3.870 秒。明确标注释放时间的 27 个反馈周期中，响应时间中位数 112.892 毫秒，最大值 245.074 毫秒。内核记账与反馈逐项对应，控制响应仍有超期。相同用户镜像的旧内核成功资格用时 450.183 秒、误差 1.768 毫米，本轮没有复现第 7 轮的停滞，尚无证据说明速度提高或等锁问题已消除。

正式第 7 轮后的逐项核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/formal-status-after-r7.json -->按前三组实测轮数归并。每组各有 5 项达到轮数、2 项部分完成、18 项没有正式记录。两组均已占用 38 个箱位，独立组实际发起 36 箱，联合组 37 箱。原句双箱按整对统计，未发起第二箱的试次单独列出。

#### 12 月 14 日独立组新内核空闲资格 a31 通过

独立组修复内核空闲资格 a31（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/qualification-03.json -->四个执行编号全部完成，用时 146.746 秒，水平误差 2.075 毫米。独立组采集 81 次反馈，未启用联合组的周期计账，实测对应作业为零。固定四步资格已完成三项。

空手导航、抓取、携物导航和放置依次用时 9.816、51.336、34.379、51.127 秒。3,644 帧轨迹中有 1,911 帧双侧接触，抬升 316.933 毫米，持续承载 66.992 秒。两条释放命令均有回执，释放后稳定观察 30.171 秒。轨迹两种时钟跨度相差不到 1 毫秒。24 条物理命令、52 次缓冲导入、4 个前台工作任务均有记录。

首次验载有两个样本不合格，重新确认稳定后继续。两次起升前稳定期分别为 143 和 136 毫秒。两次抓取复核分别读取 9、20 个状态，客机测得连续稳定 582.352、503.115 毫秒，仿真时钟测得 590.548、500.429 毫秒，第二次仅有约 0.4 毫秒余量。可核算的 71 次响应中 4 次超过 20 毫秒，最大 237.197 毫秒。旧内核同镜像空闲资格用时 170.435 秒、误差 1.653 毫米。单次差异不用于估算平均收益。场景与客机已释放，切换预检认可前三项，余独立满载。

#### 12 月 14 日独立满载资格通过，两组恢复满载固定正式试次

独立组修复内核满载资格 a31（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/qualification-04.json -->在 416.126 秒内完成四步，水平误差 0.476 毫米。两组各一轮空闲、一轮满载均通过资格验收。正式切换记录（本机记录）<!-- build/bench/D2-opt2-integration/fixed-inode-reader-v1/formal-transition.json -->仅覆盖固定四步第 8 至 10 轮，首轮为联合组第 8 轮，原第 7 轮失败保留。

独立组空手导航、抓取、携物导航、放置依次用时 40.264、168.313、63.928、143.090 秒，四个执行编号均完成。10,326 帧中有 5,197 帧双侧接触，最大抬升 316.644 毫米，持续承载 178.156 秒，释放两次，释放后稳定观察 66.463 秒。24 条物理命令、54 次缓冲导入和 4 个前台工作任务可核对。首次起升前有一个受力样本不合格，随后两次起升确认稳定 135 和 198 毫秒。两次抓取复核的客机稳定时间为 529.175、512.967 毫秒，仿真端为 520.970、509.947 毫秒。

四类压力在四步内共同覆盖 38.8、165.7、63.4、141.6 秒。规划与处理器采样最大间隔分别为 6.381、6.331 秒，网页最后一次采样距终态 0.111 秒。原四类压力窗口核查均通过，采样间隔内的瞬时负载不可直接观测。独立组 45 次反馈没有额外周期作业，符合分组。35 次可核算响应有 22 次超过 20 毫秒。旧内核同镜像满载资格为 568.089 秒、1.971 毫米，本次较快，但样本不足以据此判断提速幅度。

检查四项资格的内核、镜像、资源、物理轨迹、方法和回收回执后，13 时 23 分恢复固定四步正式队列。新增[归档后复核](../../../scripts/bench/review_fixed_inode_formal.py)在[调度程序](../../../scripts/bench/run_native_s4_queue.py)释放本轮客机后、派发下一轮前检查已通过的切换试次。归档失败时原控制器保留失败并停下。复核读取执行编号、内核、起升受力、抓取稳定窗口、两次释放、轨迹、负载和正式台账，检查异常则停止续派。可在仓库根运行 `python3 -B scripts/bench/review_fixed_inode_formal.py build/bench/试次目录名` 复查成功轮。已有历史回放检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/formal-reader-check.json -->及本次独立满载资格的只读验证，旧内核与资格记录均不能作为新版正式成功。首轮实际派发后的核验结果另列。

#### 12 月 14 日联合组修复内核的首轮满载正式搬运通过

联合组满载固定第 8 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/D2-formal-s4-fixed-opt12-cycles-r8-review.json -->正式通过，耗时 301.323 秒，落点误差 1.622 毫米。71 次反馈全部匹配周期作业，61 个可核算响应中有 17 个超过 20 毫秒。

空手导航、抓取、携物导航、放置分别用时 28.802、113.697、58.577、99.650 秒，四个独立执行编号均收到终态。四类压力共同覆盖时长分别为 27.553、111.832、57.059、98.076 秒。规划最长采样间隔为 3.046 秒，网页末次采样距终态 0.289 秒。两种轨迹时钟跨度相差不足 1 毫秒。四步时间不含客机启动与回收。

7,476 帧物理记录中 3,841 帧双侧接触，最大抬升 316.596 毫米，承载 131.468 秒，双爪释放后稳定 46.267 秒。首次验载 21 个样本中有 6 个不合格，稳定窗口重新累计。两次起升前分别确认 121、214 毫秒，第一次仅比 120 毫秒门槛多 1 毫秒。两次抓取复核客机稳定 655.446、531.466 毫秒，物理端 601.503、528.713 毫秒。末次对齐复核第 584 帧，帧龄上界 235.458 毫秒。

核验 24 条物理命令、两次释放、54 次缓冲导入和 4 个前台工作任务。内核记录的 9,041 次工作授权与完成相等，反馈响应中位数 9.375 毫秒、最大 111.118 毫秒。新增归档复核在首轮真实工作流中通过，原始材料重新计算与自动回执一致。联合第 7 轮已计失败，本轮未复现缓存锁等待。单轮通过不足以证明根因已消除。

#### 12 月 14 日独立组满载固定第 8 轮正式通过，两组修复版首次同轮对照

独立组满载固定第 8 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/D2-formal-s4-fixed-opt2-feedback-r8-review.json -->正式通过，用时 379.910 秒，水平误差 2.222 毫米。第 8 轮同条件对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/paired-formal-r8.json -->中，联合组用时 301.323 秒，误差 1.622 毫米。两组均有反馈超过 20 毫秒。

独立组空手导航、抓取、携物导航和放置依次用时 27.334、153.150、60.140、138.173 秒。9,421 帧中有 5,033 帧双侧接触，抬升 316.606 毫米，承载 170.536 秒，松爪后观察 55.450 秒。24 条物理命令中包含两条释放，54 次缓冲导入和 4 个前台工作任务已核实。首次验载和首次起升检查各有一个样本不合格，重新累计后，两次起升分别确认稳定 126、206 毫秒。抓取复核两次各读取 7、11 个新状态。客机稳定 585.622、532.327 毫秒，仿真端稳定 503.797、500.713 毫秒。两次物理观测都接近 500 毫秒限值，保留原门槛判定。

四类压力共同覆盖四步各 25.823、147.449、59.057、137.229 秒。处理器压力最大采样间隔 6.115 秒，网页最后一帧距动作结束 0.051 秒。负载核验通过，轨迹未发现时钟跳变。43 次反馈无额外周期作业，符合独立组配置。33 次可计时的响应中有 26 次超过 20 毫秒，中位数 42.549 毫秒，最大值 84.037 毫秒。

同轮两组执行编号共 8 个，均不重复。二者使用同一内核、相同资源、布局、门控及种子，联合组增加能力调度和控制周期计账。联合组少用 78.588 秒，其中抓取减少 39.453 秒，放置减少 38.523 秒，水平误差小 0.601 毫米。第 8 轮的两组都按固定接口提交，不涉及 DeepSeek。仅有这一个修复版本的正式配对，不能据此推断平均收益或每项机制的独立贡献。

#### 12 月 14 日独立组固定满载第 9 轮通过

独立组满载固定第 9 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/D2-formal-s4-fixed-opt2-feedback-r9-review.json -->正式通过，四步耗时 375.860 秒，落点误差 1.792 毫米。独立组满载固定累计 6/9 通过。

空手导航、抓取、携物导航、放置各用时 28.547、149.133、59.976、137.466 秒。9,317 帧物理记录中有 4,995 帧双侧接触，抬升 316.567 毫米，持物 174.125 秒，释放后稳定 47.957 秒。两条释放指令、24 条物理命令、54 次缓冲导入和 4 个前台工作任务可核对。首次验载 11 次读数中 4 次不合格，首次起升检查 6 次中 1 次不合格。按原条件重计后，两次起升确认 144 和 199 毫秒。抓取复核读 8 和 6 个新状态，客机分别稳定 568.349、547.910 毫秒，物理端分别稳定 524.943、507.652 毫秒。

四类负载共同覆盖时长依次为 27.400、147.330、59.472、135.812 秒。缓冲负载相邻采样最长间隔 6.629 秒，全部四类均有终态以后的记录，轨迹时钟无异常。第 722 帧放置复核时帧龄上界为 395.854 毫秒。独立组 51 次反馈未启用额外周期作业，41 次可计时的响应中有 22 次超过 20 毫秒，中位数 21.454 毫秒、最大 119.225 毫秒。四个执行编号均完成，自动核验与原始数据重算结果一致。

#### 12 月 14 日联合组固定满载第 9 轮通过，耗时优势集中在抓取和放置

联合组满载固定第 9 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/D2-formal-s4-fixed-opt12-cycles-r9-review.json -->正式通过，耗时 297.008 秒，水平误差 1.667 毫米。同轮对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/paired-formal-r9.json -->中，联合组比独立组少用 78.852 秒，超过 20 毫秒的反馈占比却更高。

空手导航、抓取、携物导航和放置各用时 29.084、105.494、61.670、100.386 秒。7,366 帧物理轨迹有 3,886 帧双侧接触，抬升 316.578 毫米，持续承载 135.102 秒，双爪释放后稳定观察 42.571 秒。首次验载 7 个样本有 2 个不合格，首次起升检查 6 个有 1 个不合格。重新累计后两次起升确认 184、149 毫秒。抓取复核读取 13、9 个新状态，客机连续稳定 547.731、540.120 毫秒，仿真端为 519.638、511.948 毫秒。第 590 帧放置复核帧龄上界 488.237 毫秒。

四类负载共同覆盖各步 28.623、104.437、59.819、98.894 秒。相邻处理器采样最长间隔 6.467 秒，网页末次采样距终态 0.276 秒。两种轨迹时钟无异常。24 条物理命令含两条释放，54 次缓冲导入、4 个前台工作任务均有记录。9,477 次工作授权全部完成，53 次反馈全部匹配周期作业。43 个可计时响应的中位数为 32.808 毫秒，最大 104.428 毫秒。

同轮两组共 8 个执行编号均已完成。联合组抓取缩短 43.640 秒，放置缩短 37.080 秒，两个导航段相加反而多用 2.231 秒。独立组有 22/41 个响应超过 20 毫秒，联合组为 29/43。整箱更快不能证明单次反馈的实时性更好。

#### 12 月 14 日联合组满载固定第 10 轮起升前保持，正式计失败

联合组固定满载第 10 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/joint-r10-failure.json -->在起升前未确认连续 120 毫秒的双侧承载，保持后结束。正式计失败，联合组该工况测满 10 箱，6 箱通过。

空手导航用时 26.816 秒，抓取在 75.944 秒后进入等待，整轮 102.901 秒。2,554 帧中有 306 帧双侧接触，最大高度变化 2.818 毫米。10 条物理命令中有两次张爪、两次闭爪，没有起升、携物导航和放置，落点缺测。已核对场景回收和独立客机退出，未重发原动作。

验载阶段一度确认连续 153 毫秒。实际起升前要再次独立检查，两次判定各自使用原窗口。按每条状态记录重算，起升前的 30 次读取有 16 次满足要求，左钩 7 次、右钩 6 次丢失接触，其中一次同时丢失。左、右钩力分别有 7、8 次低于 1 牛，左右夹紧力最低仍为 15.179、15.581 牛。夹紧不能证明钩子持续承载。客机时钟最长连续合格 106.548 毫秒，仿真时钟最长 111.017 毫秒。两种时钟同时满足的最长时间为 106.548 毫秒。第 30 次读取在 1,538.171 毫秒结束，超过 1,500 毫秒上限，该次右钩也失去接触。只消除最后一次读取的延迟仍不能得到此前缺失的稳定窗口。

已确认四类压力均在前两步内采样，后两步未执行，无法报告完整四步满载通过。两次工作任务和 22 次缓冲导入均有记录，41 次反馈全部对应内核作业。39 个可核算的响应中有 26 个超过 20 毫秒。控制器按原门槛阻止了不确定起升。检查到的直接原因是双侧支撑间断，尚不能单凭本轮锁定夹爪接触波动的底层原因。原轮保留，另行复测不抵扣失败。

#### 12 月 14 日联合组同条件满载复测通过，首次起升前仍有支撑中断

联合组满载复测 a33（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/joint-r10-recheck.json -->通过，296.796 秒、落点误差 0.948 毫米。第 10 轮原始失败保留，联合组固定满载正式仍为 6/10。

本次先按原采样时刻复算第 10 轮的双侧支撑中断，再用新场景和相同的客机镜像、内核、原动作顺序、负载、种子和门槛复测。没有调整物理模型或抓取参数。新增失败回执复核，要求检查原始文件摘要、独立目录、未提交试次、场景和客机释放状态。复测合格后才恢复独立组已登记的第 10 轮。复测不占用正式箱位。

相同版本的起升前对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/joint-r10-support-comparison.json -->表明，第 10 轮在验载时段内 36 帧轨迹都显示双侧接触，30 次专用受力读取仅 16 次合格。复测相同阶段 17 帧都有接触，14 次读取只有 6 次合格，但末段形成了连续 130 毫秒的有效支撑，超过 120 毫秒门槛。可见接触信号仍在时，钩子也可能暂时失去有效支撑。成功取决于合格读数能否连续维持。此次通过无法证明接触波动已经解决。

四步用时 28.746、108.891、61.479、97.215 秒，四类压力分别共同覆盖约 27.5、107.0、60.2、96.7 秒，规划最大采样间隔 5.740 秒。7,361 帧中 3,836 帧双侧接触，最大抬升 316.635 毫米，承载 132.799 秒，释放后稳定 42.519 秒。第二次起升前连续承载 211 毫秒。两次抓取复核在客机分别稳定 524.978、537.235 毫秒，在仿真端稳定 501.049、553.477 毫秒。24 条命令含两条释放，54 次缓冲导入，4 个前台工作任务。72 个反馈全部对应内核作业，62 个可测响应中 42 个超过 20 毫秒。轨迹双时钟、动作终态、场景和客机回收均通过。

#### 12 月 14 日独立组满载固定第 10 轮通过，两组固定搬运正式轮数测满

独立组满载固定第 10 轮（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/fixed-inode-reader-v1/D2-formal-s4-fixed-opt2-feedback-r10-review.json -->通过，用时 388.518 秒，水平误差 1.131 毫米。空闲和满载合计，独立组和联合组各正式通过 16/20 箱。

独立组第 10 轮空手导航、抓取、携物导航、放置各用时 33.880、154.115、61.589、138.469 秒，四个独立执行编号均完成。9,633 帧中有 5,154 帧双侧接触，最大抬升 316.650 毫米，双侧承载 180.256 秒，释放后稳定 61.726 秒。24 条物理命令包括两条释放，已核实 54 次缓冲导入、4 个前台工作任务。反馈样本左右钩力最低分别为 6.451、7.557 牛。两次起升前稳定 227 和 180 毫秒，两次抓取复核客机稳定 585.010、514.142 毫秒，仿真端为 555.726、505.763 毫秒。

四类压力共同覆盖各步 32.956、153.373、60.210、137.645 秒。规划记录相邻最大间隔 5.741 秒，四类负载均有终态后的记录，轨迹时钟无异常。48 次反馈未额外创建周期作业，符合独立组。38 个可计时响应中 21 个超过 20 毫秒，中位数 24.010 毫秒，最大 126.923 毫秒。

固定四步每组完成空闲 10 箱、满载 10 箱。空闲独立组 9 箱、联合组 10 箱通过，满载独立组 7 箱、联合组 6 箱通过。联合组第 10 轮未起升，另目录复测未用于配对。两组第 8 至 10 轮所用修复版内核共正式通过 5/6 箱。这是固定动作链的结果，真实原句搬运另列。

#### 12 月 14 日满载原句搬运接入抓取复核连接复用，核实第一条指令

联合组满载原句资格 r23（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-grasp-v1-candidate/D2-qual-carry-opt12-cycles-r23-startup.json -->已使用新镜像向 DeepSeek Flash 提交原句并获批。首案能识别物体和槽位，未检出机器人引用，单独记录。此项验证不占用正式轮数。

联合组正式第 3 对第一箱的抓取复核中，最后一条读数在 1.5 秒时限后才返回。现在把固定搬运已实测的连接复用逻辑接入原句链条。在每次 VerifyGrasp（起升后核验抓取）中，第一次请求建立连接，随后通过同一连接重新读取物理状态。逐条核实请求和响应时刻、场景代次、机器人标识及状态采集时间。两种时钟都必须连续稳定 500 毫秒。起升前仍要求 120 毫秒连续支撑。

修改清单（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-grasp-v1-candidate/applied.json -->覆盖镜像生成、内核核验、测量登记、试次启动和双箱复核。两组镜像核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-grasp-v1-candidate/seals.json -->显示，与上一版相比仅 tool_load（工具受力检查模块）的内容变化。内核、单虚拟处理器、4,096 MiB 内存、3 秒求解预算、操控动作和原句均保持。固定实验的正式队列完成并释放资源后才应用修改。启动器只选择显式指定的资格试次，旧队列中四个未提交的正式任务未触发。

从仓库根目录执行 `python3 -B build/bench/D2-opt2-integration/ce-validation/reviews/carry-grasp-v1-candidate/activate_carry_grasp.py --run joint` 启动本次唯一登记。已建立目录的试次禁止再次启动。首箱从提交确认至审批确认用时 16.034 秒。首份可审批计划和批准计划的编号、版本一致。初步缺少机器人引用的提示需与后续审批范围、实际执行分开判断。

#### 12 月 14 日联合组满载原句第一箱完成，复用连接的两次复核均有新读数

联合组原句 r23 第一箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-grasp-v1-candidate/D2-qual-carry-opt12-cycles-r23-box-01-review.json -->实际调用 DeepSeek Flash 12 次，365.942 秒完成四步，误差 1.734 毫米。两次抓取复核在时限内取得稳定读数。首案机器人引用缺测，实际任务指派和执行已核实。

同一场景内原句仅提交一次，工作流 wf-85f2e7bc-35f0-4363-a1ed-a1d5e54f9ce5 收到完成终态。四个执行编号、审批内容、执行设备和任务资源均核对一致。首案的物体和槽位引用已检出，缺少机器人引用，不能把指定对象后的成功执行等同于首案完全通过。

9,082 帧中双侧接触 4,413 帧，抬升 316.651 毫米，双侧承载 155.891 秒，两条释放指令均通过核验，随后稳定 48.015 秒。首次验载有一个样本不合格。两次起升前分别确认连续 298、178 毫秒。两次抓取复核分别读取 15、12 个实时状态，在同一复核中分别复用连接 14、11 次。客机连续稳定 589.606、539.492 毫秒，仿真端 509.052、543.939 毫秒，两次距 1.5 秒上限分别尚余 881.282、918.357 毫秒。单箱未复现此前读取超时，但尚不足以推断长期失败率。

24 条物理命令和 52 次缓冲导入均有记录，12,235 次工作授权全部结束。56 次反馈逐一匹配内核作业，明确标出释放时刻的 46 次中有 26 次响应超过 20 毫秒，最大 81.905 毫秒。四类负载共同覆盖四步 18.153、94.875、49.100、83.873 秒。双时钟未检出跳变。单箱复核从仓库根运行 `python3 -B build/bench/D2-opt2-integration/ce-validation/reviews/carry-grasp-v1-candidate/review_box.py joint 1`，第二箱将末尾参数改为 2。双箱资格须另核跨箱复位和客机释放。

#### 12 月 14 日联合组原句 r23 第二箱启动恢复后位置变化，整对资格未通过

联合组满载原句 r23 双箱资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-grasp-v1-candidate/D2-qual-carry-opt12-cycles-r23-pair.json -->首箱完成，第二箱抓取停止，整对失败。第二箱两次重抓时箱体相对规划位置变化 0.368、0.419 毫米，均超过 0.1 毫米上限。正式成绩保持不变。

第二箱实测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-grasp-v1-candidate/D2-qual-carry-opt12-cycles-r23-box-02-review.json -->调用 DeepSeek Flash 10 次，原句核验一致，首案三类引用均检出，审批范围的完整证据缺失。耗时 250.195 秒，导航完成后抓取停止。两箱共 6 个不同执行编号，跨箱场景切换通过，模型传输错误为 0。第二箱两项后续技能均未发出。6,209 帧中双侧接触 350 帧，箱体最大高度变化 2.574 毫米，没有实际起升、搬运和落点。已执行反馈 24 次均有匹配作业，但缺第 3、4 步，整链调度及负载验收均未通过。

逐项失败复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-grasp-v1-candidate/joint-r23-geometry-stop.json -->显示，首次双侧验载 18 次中有 10 次符合要求，左钩 6 次失去接触，另有一次相对运动偏高。未获得连续 120 毫秒支撑，末次读取超过 1.5 秒期限 21.623 毫秒。后续两次单侧检查只采到左侧，分别确认 163、275 毫秒。逐箱分析器已改为仅统计实际返回的传感器，重读两箱并再次核对末态。已保存原版分析器，右侧缺失不补零。

两次恢复都是定位、生成抓取候选、调整夹爪开度、移动前复核。原定位来源帧 540、588 已分别超过 7.3、6.7 秒。新的运动安全帧通过，但第 561、608 帧重观测时，目标相对候选计算时的位置分别已变动 0.368、0.419 毫米。两次均返回 VISION_REJECTED（视觉校验拒绝移动），没有对应宿主物理命令。进入保持并确认回收，未重发原动作。故障早于起升后的抓取复核，新连接复用逻辑在第二箱尚未被调用。下一步保留 0.1 毫米门槛并核对恢复时定位与调整开度的先后关系。

#### 12 月 14 日联合满载双箱的第二侧重规划验证

联合组满载原句双箱已启动新版本 `carry-replan-v1` 资格 r24，正式箱位维持原数。旧版 r23 的两次安全拒绝已用客机中的原判断重放，详见离线核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/r23-offline.json -->。

追踪客机实际加载的抓取技能包，发现 r23 第二箱在左侧已夹紧后，先用新定位生成双侧候选，再调整右侧开度。两次移动前用于规划的定位帧都已超过 7 秒，箱体相对候选的变化超过 0.1 毫米。台架记录证明两次都在发往宿主之前被拒绝。现有数据不能分离开度调整、受力变化和排队各自造成的位移。

新版本（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/skill.patch -->只在首侧已夹紧、第二侧已调开度、选择双侧直接接合时增加一次定位和候选计算。要求同一目标、更新的观测、相同工具、候选编号及开度参数。新几何仅用于尚未发出的接近动作，插入前仍按原逻辑刷新。异常交回原决策流程，保留开度和移动的执行键，避免恢复时重发。两组镜像核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/seals.json -->确认同一抓取包，原程序其他模块、各组内核和求解器未改。离线模拟 12 种分支输入，仅有效新候选进入移动，不能替代真实持物验证。实跑要单列是否触发此分支。

#### 12 月 14 日联合组 r24 首箱的实测结果

`carry-replan-v1` 联合组满载原句资格 r24 首箱完成，用时 381.18 秒，水平落点误差 1.29 毫米。首份计划缺机器人引用，审批后实际已分配机器人。首箱直接双侧抓取成功，未触发新恢复分支（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/D2-qual-carry-opt12-cycles-r24-box-01-corridor.json -->，不能据此认定上轮问题已解决。第二箱已启动。

首箱记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/D2-qual-carry-opt12-cycles-r24-box-01-review.json -->列出工作流与四个执行编号。11 次模型调用，四步的四类干扰均覆盖。9,457 个轨迹样本中双侧接触 4,482 个，峰值抬升 316.62 毫米，持物 158.43 秒。双侧释放后稳定 46.51 秒。两次起升前分别连续验载 184、267 毫秒，两次抓取复核按传感器时钟为 501.25、513.69 毫秒，均达到原门槛。左右钩力最小值分别为 11.73、8.49 牛，左右压紧力最小值为 16.73、18.22 牛。

内核导入图像缓冲 52 个，加速授权与完成均为 13,283 次，视觉接受 34 次、拒绝 1 次。首次接近用第 193 帧重新核对第 141 帧，最大几何变化 0.00101 毫米，宿主仅接收一次移动。41 次反馈和内核计账逐次一致，其中 25 次响应超过 20 毫秒，最大 94.43 毫秒。该项是搬运反馈，独立运动控制试验仍须单独测量。

#### 12 月 14 日联合组 r24 双箱验收与独立组交接

`carry-replan-v1` 联合组满载原句资格 r24 已连续完成两箱。整对核验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/D2-qual-carry-opt12-cycles-r24-pair.json -->显示用时 381.18 和 374.03 秒，落点误差 1.29 和 1.19 毫米。两个工作流共有 8 个不同的执行编号，跨箱隔离通过。首箱首份计划缺机器人引用，两箱均未触发单侧重规划。已启动独立 Opt2 同版本资格 r7，正式轮数不变。

第二箱记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/D2-qual-carry-opt12-cycles-r24-box-02-review.json -->有 9,280 个样本，双侧接触 4,468 个，峰值抬升 316.60 毫米，持物 159.01 秒，释放后稳定 42.06 秒。首次起升前的 8 次读数中，第 2、5 次左钩力降至 0 牛，原有检查均拒绝当次受力，重新累计后连续稳定 165 毫秒才放行。第二次起升前稳定 157 毫秒。两次抓取复核按传感器时钟为 504.36、516.75 毫秒。图像缓冲导入 52 个，加速授权与完成均为 12,740 次，视觉通过 34 次、拒绝 1 次，47 次反馈与内核记录匹配，其中 28 次超过 20 毫秒，最大 130.23 毫秒。

两箱各调用模型 11 次，都没有网络传输报错。第二箱首案准确引用机器人、箱体、目标位，首箱审批后分配正确但首案证据缺失，首案通过 1/2。两箱四步均在满载下完成，全部前台抽查请求在期限内完成。两箱分别只有一次双侧接近，第二箱调度记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/D2-qual-carry-opt12-cycles-r24-box-02-corridor.json -->显示第 216 帧对第 156 帧的最大几何变化为 0.00954 毫米。第二箱左钩短暂失去支撑后在原时限内恢复，未转入 r23 的第二侧接合路径。因此本次通过说明完整搬运链可执行，尚不能证明新分支消除了旧失败。客机与场景均已释放。

#### 12 月 14 日独立 Opt2 满载资格 r7 首箱与联合组旧试次回查

独立 Opt2 使用 `carry-replan-v1` 进行满载原句双箱资格 r7。首箱结果（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/D2-qual-carry-opt2-feedback-r7-box-01-review.json -->为完成，447.46 秒，落点误差 0.34 毫米，首案三项引用齐全。起升前验载曾短暂不稳，稳定后放行。第二箱已进入同客机流程。正式矩阵未变。

首箱有 4 个执行编号、10 次模型请求、11,099 个轨迹样本。双侧接触 5,603 个样本，最高抬升 316.56 毫米，持物 196.23 秒，释放后稳定 55.44 秒。首次起升前的 13 次读数中有 4 次不合格，最后三次连续稳定 120.230 毫秒，传感器时间跨度 152.830 毫秒，仍在原 1.5 秒时限内。第二次连续稳定 219.338 毫秒。两次抓取复核的传感器时间分别为 524.031 和 559.869 毫秒。两侧钩力均出现过 0 牛，最小压紧力分别为 16.56、17.30 牛。移动核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/D2-qual-carry-opt2-feedback-r7-box-01-corridor.json -->只观察到双侧直接接近，没有进入单侧重规划。

四步均覆盖四类干扰。图像缓冲导入 52 个，加速授权与完成均为 15,580 次，视觉接受 34 次、拒绝 1 次。记录 77 次反馈，独立组周期计账为 0，符合其机制设置。另复核联合组正式满载第 3 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-s4-opt12-cycles-r3-joined.json -->的失败。首箱首次起升因验载不稳被拒，随后有 44.32 毫米实际抬升。最后一次抓取复核读数晚于截止时间 221.25 毫秒，连续稳定时间未确认，系统保持现场后停止。第二箱未启动，整对继续计失败。

#### 12 月 14 日独立 Opt2 资格 r7 第二箱安全停止

独立组满载原句资格 r7 第一箱成功，第二箱 186.50 秒后停止。验载复算（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r7-load-stop.json -->显示起升前连续合格最长仅 66.22 毫秒，未达 120 毫秒，系统未发起升命令。整对失败，保留正式第 4、5 对的原登记，未启动。

第二箱调用模型 9 次，首案缺机器人引用。导航与抓取有执行编号，后续携物导航和放置未启动。已执行两步的四种干扰均在，跨箱隔离通过，无模型传输报错。4,631 个轨迹样本中有 628 个双侧接触点，最高仅比起点高 3.49 毫米，未持物搬运，无落点。图像缓冲导入 20 个，加速授权和完成均为 6,964 次，视觉接受 14 次、拒绝 1 次，51 次受力反馈无联合组周期计账。客机和场景均已回收。

普通验载连续合格 156 毫秒。进入独立的起升预检后，18 次读数仅 10 次瞬时合格，左右钩力均降至过 0 牛，夹片压力均保持在 15 牛以上。取客机与传感器时钟中较短的有效跨度，最好一段为 66.224 毫秒。后续抓取复核有 22/28 次瞬时合格，最长连续 281.857 毫秒，未达到 500 毫秒。两段最后一次读取各晚于截止时间 41.98、86.29 毫秒，即使排除迟到的读数，之前也没有足够长的稳定段。抓取复核接口已返回，验载结论仍为未通过。系统保持现场，实际起升命令为零。旧问题涉及的单侧恢复未触发。

两侧闭合指令到达宿主相差 0.507 毫秒。现有离散反馈无法判定两次读数之间是否持续脱钩，也不能凭到达时差归因。下一步用只读物理步记录比对实际触点与传感器刷新，保持控制器、物理参数和时限。此前准备的正式切换脚本只做过预览，独立资格失败后不启用。

#### 12 月 14 日独立组 r9 物理步诊断启动

为区分真实脱钩与采样间隙，已启动独立组 r9 物理步诊断（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r9-steps/startup.json -->。沿用 r7 原句、满载、客机镜像和控制器，新增只读接触记录。诊断结果单列，不计资格或正式成绩。

r8 在启动前中止（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r8-steps/preboot-failure.json -->。首次校验取了宿主安装包的文件摘要，启动流程会先应用原有的安全复核和提交补丁，因而摘要不匹配。当时未启动虚拟机、未调用模型、未执行动作。复核独立资格 r7、联合资格 r24 与联合正式 r3 的实际运行副本，三者物理后端文件摘要相同。将同一记录器应用于这些副本，复现 r8 的实际摘要。r9 更正对照基准并保留完整校验，未改物理模型、关节控制、夹爪参数、命令顺序或门槛。

r9 诊断计划（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r9-steps/plan.json -->用观测时间和场景代次关联客机反馈、宿主传感器刷新及仿真步。额外的逐步采样会产生开销，时长不纳入两组比较。原始逐步记录只用于识别机械接触与观测差异，不能替代完整验载判据。

#### 12 月 14 日独立组 r9 审批拒绝与 r10 诊断接续

独立组物理步诊断 r9（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r9-steps/stopped-before-approval.json -->在审批前中止。首案限制的机型与实际设备不符，替代案除了机型还改变了其他审批条件。审批按原规则拒绝，零个执行编号，未发动作。新目录 r10 已启动，保留原校验。

r9 首箱原句已提交，34.68 秒后结束。登记机型为 `r1_pro_chassis`，首案限制为 `r1_pro_tote_gripper`。同一会话内的替代方案已更正机型，其余审批范围与原案不一致。此前只保存了机型核对结果，不能从此试次推断具体哪个其他字段改变。两个方案都没有获得批准，第二箱未提交，无接触、起升或落点可测。客机和场景已回收。

诊断读取修复（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r9-steps/review-repair.json -->保留原始失败。无工作流时模型调用次数缺失，读取器现在标为缺测。整对核验在确认没有批准记录、没有动作、没有受力反馈且场景已释放时，单列为审批前失败，解决了读取器索引不存在的会话字段时中断的问题。另在[审批拒绝处](../../../scripts/bench/live_robot_scope.py)增加变更类别记录，不保存字段实际值。离线复核只替换机型和同时改动其他限制两种输入，校验前后的决策相同。r10 使用原句、原审批流程、原物理参数与同一只读记录器，仅用于定位受力不稳定。

#### 12 月 14 日独立组 r10 启动读取失败及 r11 实跑校验

独立组 r10（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r10-steps/readiness-failure.json -->在提交前读取场景时连接中断，没有模型请求或动作。已修复启动检查的处理方式。r11（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r11-steps/startup.json -->已通过就绪检查并提交原句，首箱首次机型核对通过，已批准执行。该轮仍是独立组的物理步诊断，正式轮数不变。

断开发生在首次读取当前项目仿真快照的只读请求，客机没有回复。未见原句提交、审批、执行编号或运动命令，已回收场景和客机。[就绪检查](../../../scripts/bench/common.py)只在这一处只读请求遇到对端提前断开时，使用原始超时预算的剩余时间再读一次。其他报错、预算耗尽、二次断开仍立即失败，不重复提交指令或审批。

五项离线校验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r10-steps/retry-tested.json -->覆盖首次成功、中断后成功、连续中断、其他错误与预算耗尽。独立组 r11 已创建工作流 `wf-8b11e066-e2c2-40c2-823d-413fb85b7dc0`。启动记录核对了原客机、内核、单虚拟处理器、4096 MiB 内存、3 秒求解预算、原句及四种干扰。实跑通过了就绪阶段，现有日志无法确认是否实际触发过二次读取。

#### 12 月 14 日独立组 r11 首箱逐物理步核验

独立组满载原句诊断 r11 首箱完成，441.65 秒，落点误差 1.82 毫米。首案缺机器人引用。逐步核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r11-steps/box-01-step-check.json -->发现首次起升前 3 次客机读数均合格，但读数之间有 14 个物理步左侧钩力或接触不足。客机通过验载不能证明这段时间实际持续承载。

工作流有 4 个不同执行编号，模型调用 10 次，四步均覆盖四类干扰。10,957 个轨迹样本中双侧接触 5,496 个，最高抬升 316.57 毫米，持物 192.13 秒，释放后稳定 66.40 秒。图像缓冲导入 52 个，加速授权和完成均为 15,018 次，42 次反馈未启用联合组的周期计账。没有进入单侧重规划。

首次起升前客机报告连续合格 155 毫秒。逐步记录通过场景代次和原始观测时间，定位到第 6043、6110、6161 步的三次读取。其中 105/119 步双侧力合格，30 次传感器刷新有 3 次未达双侧力要求，最长连续物理合格段仅 96 毫秒。两次抓取复核对应时段的 506、575 步均双侧达标。记录器最多保留每箱开始接触后的 100,000 个物理步，42 次客机读数匹配 36 次，末段 6 次缺少物理步对应，未补算。

夹片与承载信号均锁定后第 1 至 9 秒（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r11-steps/box-01-stationary.json -->，两侧夹片目标不变，实测压紧力最低均超过 18 牛，2,000 次传感器刷新与实际触点力相符。但 8,000 个物理步仅 5,338 步双侧力达标，125 步双钩力同时为零。躯干第二关节补偿量最大单步跳变 64.01 牛米。该现象表明物理支撑波动和客机离散采样遗漏同时存在。尚未证明关节补偿是唯一原因。

#### 12 月 14 日独立组 r11 两箱复核与关节补偿对照

独立 Opt2 满载原句物理步诊断 r11 两箱均完成（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/D2-qual-carry-opt2-feedback-r11-pair.json -->，耗时 441.65、439.67 秒，落点误差 1.82、1.45 毫米。两箱首次计划均缺机器人引用，审批后分配正确。两箱都观察到真实钩力间歇归零。诊断不计资格，正式轮数保持不变。

第二箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/D2-qual-carry-opt2-feedback-r11-box-02-review.json -->有 10,903 个轨迹样本，5,500 个双侧接触点，峰值抬升 316.60 毫米，持物 191.52 秒，释放后稳定 63.47 秒。图像缓冲导入 52 个，加速授权与完成 14,999 次，57 次反馈的内核周期计账为 0。两箱合计 8 个不同的执行编号，四类干扰覆盖所有步骤，跨箱隔离通过。两箱均未触发单侧恢复。99 次客机读数中，82 次能对应物理步，末段 17 次超出记录长度，缺测保留。

第二箱首次起升前（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r11-steps/box-02-step-check.json -->有 8/10 次读数合格，连续合格 140 毫秒才放行。对应的 320 个物理步中有 229 步双侧达标，最长达标段 151 毫秒。两次起升后复核时段分别为 586/586、511/511 步双侧达标。两箱均从双侧锁定且承载信号生效后第 1 秒开始，比较起升前 8 秒。第二箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r11-steps/box-02-stationary.json -->双侧力合格 5,675/8,000 步，双钩力同时为零 123 步，夹片目标不变，躯干第二关节补偿最大单步跳变 57.61 牛米。两箱合计 4,000 次刷新均与对应物理步的钩力和夹片力相符，说明记录中的部分失载确实发生在仿真内。不能据此还原 r7 未记录的每个物理步。

已在独立目录启动 r12 诊断对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r12-steps/comparison.json -->。只在本次宿主临时副本启用既有[关节反力补偿模块](../../../scripts/bench/stage_arm_reaction.py)。对静止且受载的目标平滑补偿信号，时间常数取一次工具传感器刷新周期，夹紧到下一条运动指令前躯干采用 95% 的反力补偿。其余动作目标、夹爪闭合策略、仿真物理模型、力限和验载时限不变。r12 用于检验补偿跳变是否影响支撑稳定性，尚未用于正式对比。

#### 12 月 14 日独立组 r12 首箱起升前静止阶段

独立组 r12 首箱起升前的 8 秒静止区间（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r12-steps/box-01-early-window.json -->内，8,000 个物理步全部达到双侧钩力与夹紧力下限。r11 首箱相同区间为 5,338/8,000 步。这是单箱的阶段结果，尚不能据此判断连续搬运成功率。

从两侧锁定且承载信号生效后的第 1 秒到第 9 秒，r12 首箱记录第 3309 至 11308 步。2,000 次传感器刷新与物理触点力逐次相符，双钩同时零力从 125 步降为 0 步，左右最低夹紧力为 18.25、18.72 牛。躯干第二关节相邻 7,999 对数据都符合试验补偿公式，最大单步补偿变化由 64.01 降至 0.75 牛米。已保存此区间原始数据的文件前缀长度与摘要。只有完整运动核验才能确定客机预检、起升后抓稳、搬运、释放和最终落点是否都满足要求。该诊断不计正式成绩。

#### 12 月 14 日独立组反力补偿诊断 r12 首箱完成

独立 Opt2 满载原句诊断 r12 首箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/D2-qual-carry-opt2-feedback-r12-box-01-review.json -->已完成，451.02 秒，落点误差 0.345 毫米。首次起升前 165 个物理步双侧受力全部达标。首案三项引用、实物接触、起升、释放和四步负载核对均通过，第二箱接续。

实测 12 次模型请求、4 个不同执行编号、11,182 个轨迹样本。5,730 个双侧接触样本，最高抬升 316.86 毫米，持物 200.59 秒，释放后稳定 48.49 秒。导入图像缓冲 52 个，加速授权和完成均为 15,682 次，视觉接受 34 次、拒绝 1 次。独立组 43 条反馈无联合组周期计账。未进入单侧恢复。

逐次验载检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r12-steps/box-01-admission.json -->显示两次起升前客机确认时长 219.40、198.98 毫秒，传感器时间跨度 163.91、158.82 毫秒，对应 165/165、160/160 步双侧力达标。两次抓取复核按传感器时钟达到 591.65、613.13 毫秒，对应 593/593、612/612 步。以上均未超时。受记录时长限制，43 次读数中末段 17 次无逐步记录，未计入物理步核验。静止区间原始数据的摘要与先前检查一致。单箱用时较原补偿诊断 r11 的 441.65 秒增加约 9.37 秒，目前仅有支撑稳定性改善的证据。

#### 12 月 14 日独立组 r12 满载连续两箱及反力补偿对照

独立组 r12 诊断对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r12-steps/controller-comparison.json -->的两箱都完成了实际搬运，用时 451.02、464.36 秒，落点误差 0.345、0.760 毫米。第二箱首份计划缺机器人引用，首案完整 1/2。两箱静止段均为 8,000/8,000 个物理步双侧受力达标。诊断不占资格和正式轮数。

连续两箱复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/D2-qual-carry-opt2-feedback-r12-pair.json -->有两个工作流、8 个独立执行编号，模型共调用 24 次，未记录传输错误。第二箱审批与执行一致，缺失的首案引用单列，整对证据未全通过。第二箱 11,519 个轨迹样本中有 5,775 个双侧接触，最大抬升 316.69 毫米，持物 202.27 秒，释放后稳定 66.90 秒。4 个动作均有干扰覆盖。图像缓冲导入 52 次，视觉接受 34、拒绝 1，加速授权、完成均为 15,396 次，50 次反馈无联合组专用的周期计账。场景和客机均已释放。

第二箱验载（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-replan-v1-candidate/independent-r12-steps/box-02-admission.json -->的两次起升前稳定时长，客机测得 159.32、165.83 毫秒，传感器测得 125.50、135.94 毫秒，连续双侧达标 130/130、137/137 步。两次抓取复核的传感器时长为 576.43、503.76 毫秒，达标 577/577、505/505 步。保留原起升门槛 120 毫秒、1.5 秒限时及复核门槛 500 毫秒。第二箱末段 14/50 次读数、第一箱 17/43 次读数超过逐步记录范围，只能核查客机记录。

原补偿 r11 到新补偿 r12，每箱固定 8 秒窗口中双侧受力达标从 5,338、5,675 步提高到各 8,000 步，双钩同时零力由 125、123 步降到各 0 步。躯干第二关节补偿跳变峰值由 64.01、57.61 牛米降到 0.75、0.51 牛米。两箱各 7,999 次可核查更新全部符合新公式，2,000 次传感器更新均与物理步一致。两次诊断的客机、求解预算、指令、干扰与观测方法相同。原补偿耗时 441.65、439.67 秒，新版两箱用时均更长。该对照支持复验宿主控制器的静止负载补偿，无法证明内核提速或对所有试次消除失稳。后续两组需使用相同软件版本，旧版正式试次保留并注明差异。

#### 12 月 14 日关闭逐步记录后，独立组 r13 开始实跑

独立 Opt2 满载原句资格 r13（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-qual-carry-opt2-feedback-r13-startup.json -->已关闭额外的逐步记录，首箱实际提交并获批，四类干扰都在采样。联合组 r25 待独立组验收。两组的正式满载双箱仍各有 2 对待测。

启动前检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/preflight.json -->对两组分别试验 6 个无效参数组合，均被拒绝。通过[版本检查](../../../scripts/bench/carry_reaction.py)限定为设计原句、满载、同客机两箱的指定任务。载入 carry-reaction-v1 控制器（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/controller.json -->时，只在该次试验的宿主私有运行目录启用[静止反力补偿](../../../scripts/bench/stage_arm_reaction.py)，核对执行文件与诊断移除探针前的共同版本。上身目标保持不变且受载时，补偿的滤波时间常数为一个工具传感器采样周期，躯干按 95% 比例补偿。没有改变钩力阈值、夹紧指令、底层物理参数、求解预算或四类干扰。正式队列中的原六对记录和后四对待测条目尚未切换。

独立组沿用 r7 的 carry-replan-v1 客机、内核、动作模块、原句摘要和原版求解器，1 个虚拟处理器、4,096 MiB 内存、硬件虚拟化、求解上限 3 秒。启动实测版本包含图像缓冲导入、能力加速和视觉新鲜度检查，未开启联合组的调度与周期计账。执行结束后按内核计数、反馈序列、物理轨迹和首案审计核对。只在两组资格均验证后考虑切换余下四对，前后的控制器差异另列。

复核时从仓库根目录运行，参数 independent 表示独立组，joint 表示联合组。每箱在归档后把编号分别设为 1 和 2，整对在场景释放后复核。下列命令只读取实验并保存检查结果。

```bash
R=build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate
python3 -B "$R/review_startup.py" independent
python3 -B "$R/review_box.py" independent 1
python3 -B "$R/review_replan.py" independent 1
python3 -B "$R/review_pair.py" independent
```

#### 12 月 14 日独立组无逐步记录资格 r13 第一箱

独立 Opt2 资格 r13 第一箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-qual-carry-opt2-feedback-r13-box-01-review.json -->在四类干扰同时存在时完成，用时 479.51 秒，落点误差 0.165 毫米。首份计划缺少机器人引用，审批和实际执行的资源分配一致。首案证据单列，第二箱接续，正式计数不变。

使用 carry-reaction-v1，逐步诊断已关闭。真实 DeepSeek Flash 调用 13 次，四个执行编号互不重复，24 次物理指令。11,912 个轨迹样本中双侧接触 5,862 个，最大抬升 316.85 毫米，持物 204.56 秒，末次接触后稳定 64.80 秒。核对通过的四段共同干扰窗口分别为 17.95、147.63、49.30、133.10 秒。首案有箱体和目的位置引用。核对审批版本、模型、资源和机器人任务分派均一致，仍保留缺少首案机器人引用这一项。

38 次读数均达标。左右钩力分别为 24.14–53.84、25.52–55.55 牛，左右夹紧力为 17.85–19.27、18.04–19.51 牛。两次起升前客机确认 277、162 毫秒，传感器时间跨度 159.65、127.33 毫秒，均在 1.5 秒限时内满足连续 120 毫秒要求。两次抓取复核的客机时长 611.61、647.45 毫秒，传感器时长 532.91、615.02 毫秒，均超过 500 毫秒。未出现单侧恢复。这里是按受力读取核查，不能推断每个物理步均无波动。

实际导入 52 个图像缓冲，视觉接受 34、拒绝 1 次，加速授权与完成各 14,679 次。独立组未出现联合组专用的周期计账，38 次反馈中 25 次超过 20 毫秒，最长 126.65 毫秒。时钟检查通过。

#### 12 月 14 日独立组 r13 原句满载双箱通过动作验收

独立 Opt2 资格 r13（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-qual-carry-opt2-feedback-r13-pair.json -->关闭逐步记录后，两箱均实际完成，分别耗时 479.51、481.08 秒，落点误差 0.165、0.565 毫米。第二箱未再现 r7 的起升失稳。两个首案都缺机器人明确引用，因此动作通过、首案完整 0/2，未计入正式轮数。

第二箱检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-qual-carry-opt2-feedback-r13-box-02-review.json -->得到 11,948 个轨迹样本，双侧接触 6,024 个，最大抬升 316.90 毫米，持物 210.31 秒，双侧释放后稳定 66.32 秒。四步共同干扰覆盖分别为 16.83、152.32、49.02、132.52 秒。左右钩力分别为 18.24–47.19、20.21–48.54 牛，左右夹紧力为 14.92–16.03、15.12–16.18 牛。45 次受力读取全部达标，起升前客机确认 306、189 毫秒，传感器实测 265.46、165.33 毫秒。抓取复核实测 517.28、505.39 毫秒，第二次比 500 毫秒要求多 5.39 毫秒。未触发单侧恢复。45 次反馈中 23 次超过 20 毫秒，最长 99.55 毫秒，独立组无周期计账。关闭探针后不能推断所有物理步均达标。

第二箱图像缓冲导入 52 次，视觉接受 34、拒绝 1 次。加速计数核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-qual-carry-opt2-feedback-r13-accel-review.json -->发现授权增加 15,078 次，完成增加 15,079 次。窗口开始时累计授权 14,996、完成 14,995，结束时两者均为 30,074，已用槽位归零。多出的 1 次完成与窗口开始前已授权的未完成数量一致。系统总数含背景负载，两个窗口各有 4 个可逐一确认的前台加速任务，8 个均按期完成并回收。复核命令为 `python3 -B "$R/review_accel.py" independent`，目录变量 R 见下方启动说明。

整对有 26 次真实模型调用、2 个工作流、8 个不同执行编号。无传输错误或时钟异常。依据[首案检查](../../../scripts/bench/plan_scope_evidence.py)，两次首案都未在批准范围或任务要求的机器人列表内记录目标机器人编号。物体和目的位置引用均有，批准内容与首案一致，实际任务分配给场景内正确机器人。故保留首案证据缺项，动作验收允许下一组资格验证。单次复验不能说明故障发生率已降低到零。

#### 12 月 14 日联合组 r25 启动及两组版本对照

联合组 Opt1+Opt2 资格 r25（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-qual-carry-opt12-cycles-r25-startup.json -->已提交真实 DeepSeek Flash 设计原句并获批。首箱运行中，四路干扰都有新样本。与独立 r13 相比，启动配置只增加能力调度和控制周期计账两项机制，仍须核对实际参与情况。

两组启动对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/startup-comparison.json -->核验了内核、资源、模型、场景种子、负载、输入方式、原句摘要、资格标识、门控、消融设置、两项注入延迟、满载要求和布局 14 个字段。两组各用封存的客机镜像，镜像摘要不同。内核、抓取技能、原版求解器与宿主补偿控制器的摘要分别相同，两组都关闭了逐物理步诊断。差异项 ability-scheduler 表示能力任务调度，periodic-control-accounting 表示逐个控制周期记录开始、结束与预算使用情况。是否真正执行要根据逐轮反馈、调度记录及内核计数判定。

复核时从仓库根目录设置 `R=build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate`，使用 `python3 -B "$R/review_startup.py" joint` 读取启动凭据的摘要及运行配置。逐箱检查仍使用下方相同的脚本，组名改为 joint。原先的六对正式成绩全部保留。

#### 12 月 14 日联合组 r25 首箱完成并逐周期核对

联合资格 r25 第一箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-qual-carry-opt12-cycles-r25-box-01-review.json -->完成，用时 389.28 秒，落点误差 1.307 毫米。首案、审批和实际分配一致。52 次调度注册与注销配平，41 次反馈逐条匹配内核作业。第二箱已提交。资格不占正式轮数。

使用相同的 carry-reaction-v1 宿主控制器，未启用额外的物理步探针。真实 DeepSeek Flash 调用 11 次，有 4 个不同的执行编号、24 次物理指令。9,673 个轨迹采样点中有 4,577 个双侧接触，最大抬升 316.85 毫米，持物 159.88 秒，释放后稳定 41.89 秒。各步四路负载同时活动 25.04、100.23、53.26、90.75 秒，无轨迹时钟异常。落点误差比独立资格首箱大 1.14 毫米，两次模型调用次数也不同。单轮差距无法归因于调度。

41 次受力读取均达标。左右钩力为 16.77–45.28、20.26–48.50 牛，左右夹紧力为 14.22–15.34、15.54–16.14 牛。起升前两次客机确认 269、153 毫秒，传感器跨度 239.16、169.87 毫秒，满足 1.5 秒内连续 120 毫秒要求。抓取复核客机时长 587.48、530.18 毫秒，传感器时长 557.26、522.18 毫秒，均超过 500 毫秒。未触发单侧恢复。

内核周期对账（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r25/box-01/control-period-verification.json -->覆盖 10 个反馈线程、41 个周期，处理器计时 41 次，回退到墙钟计时 0 次，内核记录的超预算与模式切换均为 0。按实际经过时间，23 次响应超过 20 毫秒，最长 99.78 毫秒。两种计时口径应分开解读。实测导入 52 个图像缓冲，视觉接受 34、拒绝 1，系统加速授权与完成各增加 11,740 次，4 个前台作业均已回收。

#### 12 月 14 日同版两组满载自然语言资格对照

两组资格对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/qualification-comparison.json -->已完成。独立 r13、联合 r25 各连续搬运两箱，动作和资源分配均通过。联合组 92/92 次反馈对应内核周期作业，独立组 83 次反馈无此计账。首案完整度分别为 0/2、1/2。没有将资格结果计入正式轮次。

| carry-reaction-v1 同版资格 | 独立 Opt2 | Opt1+Opt2 |
|---|---:|---:|
| 两箱分别用时，秒 | 479.51、481.08 | 389.28、381.69 |
| 单箱平均用时，秒 | 480.30 | 385.48 |
| 落点平面误差，毫米 | 0.165、0.565 | 1.307、1.535 |
| 平均误差，毫米 | 0.365 | 1.421 |
| 调度注册并注销，次 | 0 | 104 |
| 内核逐周期匹配数 / 反馈总数 | 0/83 | 92/92 |
| 实际经过时间超过 20 毫秒的反馈 | 48/83 | 37/92 |
| 前台加速作业按期完成 | 8/8 | 8/8 |
| DeepSeek Flash 调用数 | 26 | 24 |

同一版本两组各一对。联合组本次平均少用 94.81 秒，约 19.74%，平均误差大 1.056 毫米。共 4 个工作流、16 个不同的执行编号，4 箱实际接触、起升、释放并落到目的位置。样本少且模型调用次数不同，无法据此证明调度对速度或精度的独立影响。

联合组第二箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-qual-carry-opt12-cycles-r25-box-02-review.json -->的 9,484 个采样点中 4,595 个双侧接触，最大抬升 316.85 毫米，持物 164.68 秒，释放后稳定 48.90 秒。四类负载共同覆盖各动作 19.67、102.98、46.51、90.30 秒。左右钩力分别为 26.73–56.88、20.42–48.56 牛，夹紧力分别为 19.98–20.98、15.00–16.22 牛。51 次受力读取均达标。两次起升前客机确认 136、202 毫秒，传感器跨度 126.54、158.37 毫秒。抓取复核传感器跨度 519.59、520.48 毫秒，未超时。第二箱首案缺目标机器人明确引用，批准内容匹配首案，实际分配正确。加速作业记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-qual-carry-opt12-cycles-r25-accel-review.json -->显示第二箱授权与完成均增加 11,523 次。图像缓冲导入 52 次，视觉接受 34、拒绝 1 次。51 次反馈中最长 153.00 毫秒，内核处理器计时超预算 0 次。

#### 12 月 14 日恢复满载正式序列，联合组第 4 对开始执行

联合组正式第 4 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt12-cycles-r4-startup.json -->已启动。首箱的真实 DeepSeek Flash 原句已提交并获批，四类负载均有新采样。首案没有明确列出机器人编号，执行分配仍需在结束后核对。整对归档前不计入已测对数。

切换记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/formal-transition.json -->保留前 6 对的全部登记和结果。联合组第 3 对起升后复核超过期限 221.25 毫秒，已安全保持，未执行第二箱，原失败保持不变。仅第 7 至 10 个尚未运行的位置使用 carry-replan-v1 客机、共同的 carry-reaction-v1 宿主补偿和对应的资格证据。原次序为联合第 4 对、独立第 4 对、独立第 5 对、联合第 5 对。依次运行并审核各对，旧版与新版分列。相同轮次的总成绩仍会同时包含两种软件版本。

[正式启动程序](../../../scripts/bench/run_matched_s4_carry.py)在启动前检查两组动作、审批分配、跨箱执行编号、内核与负载证据，拒绝后四对的旧配置。启动时核对镜像、核内机制开关、控制器摘要、1 个虚拟处理器、4,096 MiB 内存、硬件虚拟化和原版求解上限 3 秒。逐物理步诊断关闭。正式启动记录没有单独写入提交延迟字段，核对任务配置中的注入延迟为 0 且运行程序只对过期故障测试开启注入。本轮启动参数和资格配置一致，不能据此预判动作结果。

从仓库根目录使用以下命令读取第 7 个位置的证据。数字 7 指队列序号，后一个数字表示箱号。每个脚本均核对登记和实际目录，保留缺项。整对完成且场景释放后刷新正式进度并检查整对。

```bash
R=build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate
python3 -B "$R/review_formal_startup.py" 7
python3 -B "$R/review_formal_box.py" 7 1
python3 -B "$R/review_formal_replan.py" 7 1
python3 -B "$R/review_formal_box.py" 7 2
python3 -B "$R/review_formal_replan.py" 7 2
python3 -B "$R/refresh_formal.py" 7
python3 -B "$R/review_formal_pair.py" 7
python3 -B "$R/review_formal_accel.py" 7
```

本次第 7 个位置已经启动，不要重复提交。前一对审查通过且场景空闲时，使用 `python3 -Bu "$R/launch_qualified.py" 8` 只启动下一对。后续按登记顺序使用 9、10。资格脚本和旧切换脚本不能用于启动正式任务。

#### 12 月 14 日联合组正式第 4 对首箱落地

联合组满载原句第 4 对首箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt12-cycles-r4-box-01-review.json -->已完成，用时 375.09 秒，落点误差 1.578 毫米。36 次受力读取和 36 个内核周期均已核对。首案机器人引用缺失，审批内容与实际任务分配一致。第二箱正在运行，尚未计入整对成绩。

本箱使用真实 DeepSeek Flash 设计原句，调用模型 11 次，执行编号 4 个，物理指令 24 次。共 9,319 个轨迹样本，其中双侧接触 4,465 个。最大抬升 316.91 毫米，持物 157.57 秒，释放后稳定 43.71 秒。四路干扰在四个动作的共同活动时间依次为 21.87、104.75、47.79、89.63 秒。轨迹时钟无异常。

左右钩力分别为 23.46–52.37、24.68–53.82 牛，左右夹紧力为 17.48–18.77、17.03–18.74 牛。起升前客机确认时长 187、263 毫秒，传感器时长 169.33、265.79 毫秒，均在 1.5 秒限时内连续达标 120 毫秒。抓取复核的传感器时长 578.31、562.05 毫秒，均超过 500 毫秒。未触发单侧恢复。视觉导入 52 个缓冲，接受 34、拒绝 1 次，系统加速授权和完成均增加 11,775 次。52 次调度注册与注销一致。36 个周期全部采用处理器计时，内核超预算 0 次。实际经过时间超过 20 毫秒的反馈有 23 次，最长 133.61 毫秒。

#### 12 月 14 日联合组正式第 4 对归档与首案复核

联合组第 4 对正式搬运（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt12-cycles-r4-pair.json -->完成，第一、二箱用时 375.09、379.03 秒，落点误差 1.578、1.378 毫米。四路负载、实际动作和分配通过。首案完整 1/2，第一箱缺机器人编号，独立保留这一缺项。联合满载原句累计 2/4 对通过，剩 1 对。

第二箱记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt12-cycles-r4-box-02-review.json -->含 9,414 个轨迹样本，双侧接触 4,641 个。最大抬升 316.82 毫米，持物 163.00 秒，双侧释放后稳定 50.36 秒。四路干扰共同覆盖各步 19.26、105.30、50.05、93.25 秒，无轨迹时钟异常。左右钩力为 22.98–51.90、23.78–53.32 牛，左右夹紧力为 17.66–18.52、17.16–18.46 牛。33 次受力读取均达标。两次起升的客机确认 281、196 毫秒，传感器时长 222.23、122.22 毫秒。第二次仅高出 120 毫秒门槛 2.22 毫秒。抓稳复核的传感器时长 522.66、555.20 毫秒，均在原限时内满足 500 毫秒要求。

整对使用真实 DeepSeek Flash，共 21 次模型请求、2 个工作流、8 个不同执行编号、48 条物理指令。两个动作序列均已完成，未发现传输错误。共导入 104 个图像缓冲，视觉接受 68、拒绝 2 次。加速记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt12-cycles-r4-accel-review.json -->显示系统授权和完成各增加 23,621 次，8 个前台作业全部按期结束并回收。104 次调度注册与注销配平，69 个反馈周期均匹配内核作业。处理器计时超预算 0 次，实际经过时间超过 20 毫秒的反馈 46 次。

缺项复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-s4-opt12-cycles-r4-reviewed.json -->保留第一箱首案缺明确机器人编号的判定。两箱首案与审批内容摘要一致，设备型号、分配、物体及目的位置均核对正确。原正式计分记录为通过，完整证据检查仍有缺项，不重跑。联合满载共占用 8 个计划箱位，实际发起 7 箱，动作与负载均通过 5 箱。第 3 对的第二箱因前箱停止未启动。更新后的两箱用时中位数 377.06 秒，误差中位数 1.478 毫米，样本只有一对。

#### 12 月 14 日独立组第 4 对原句满载正式试次启动

独立组正式第 4 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt2-feedback-r4-startup.json -->第一箱已提交 DeepSeek Flash 原句并获批。原生网页、后台规划、处理器和缓冲负载都在采样。首份计划未明确列出机器人编号，分配待查。该对尚未归档。

第 4 对两组配置核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/r4-startup-pair.json -->覆盖 15 个启动字段，另核对了两组提交延迟注入为零、私有运行目录的控制器文件摘要一致、额外的逐步诊断均关闭。两组启动机制列表之差仅有能力调度与逐周期计账。已归档的联合组有 69 个实际反馈周期，独立组同样需要从两箱反馈及内核记录复核，不能只按启动参数下结论。

本对为正式顺序第 8 位。读取脚本与第 7 位相同，第一个参数改为 8，单箱脚本再传 1 或 2。只有整对结束、客机与场景释放后才更新正式汇总。前六对原版和第 7 位联合更新版的成绩已经归档。

#### 12 月 14 日独立组正式第 4 对第一箱完成

独立组第 4 对首箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt2-feedback-r4-box-01-review.json -->完成，用时 564.57 秒，落点误差 0.497 毫米。实际动作、受力、四类负载与审批分配通过。首份计划缺明确的机器人引用，作为缺项保留。第二箱接续，整对归档后更新分母。

实测 14 次 DeepSeek Flash 调用，4 个不同的执行编号和 24 条物理指令。14,021 个轨迹点中有 7,194 个双侧接触样本，最大抬升 316.70 毫米，持物 251.38 秒，释放后稳定 77.42 秒。四类干扰共同覆盖四步 26.99、176.14、62.25、157.71 秒。未出现轨迹时钟异常或单侧恢复。

30 次受力读取均达标。左右钩力范围分别为 23.51–54.06 和 20.19–48.44 牛，左右夹紧力为 18.13–19.09 和 15.31–16.22 牛。两次起升前客机确认持续 152、335 毫秒，传感器记录为 142.58、162.09 毫秒。两次抓稳复核的传感器记录为 575.51、502.25 毫秒，第二次仅超过 500 毫秒要求 2.25 毫秒。

图像缓冲导入 52 次，视觉接受 34、拒绝 1 次，系统加速授权与完成各增加 13,756 次。30 次反馈中 18 次实际经过时间超过 20 毫秒，最长 151.48 毫秒。独立组未出现调度注册及周期计账，符合预设分组。联合组第 4 对首箱有 36 个实际匹配的内核周期。

#### 12 月 14 日独立组满载正式第 4 对归档，核对两组同轮动作耗时

独立组正式第 4 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt2-feedback-r4-pair.json -->两箱用时 564.57、561.53 秒，落点误差 0.497、0.304 毫米。实际搬运与负载核验通过，首案完整 1/2。两组满载原句均测完 4 对，独立组通过 3 对，联合组通过 2 对，各余 1 对。

独立组第二箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt2-feedback-r4-box-02-review.json -->有 13,951 个轨迹样本，双侧接触 7,156 个，最大抬升 316.75 毫米，持物 251.64 秒，释放后稳定 63.06 秒。四路干扰在各步共同活动 17.13、182.49、59.12、156.98 秒。左右钩力为 19.66–48.76、22.44–51.28 牛，左右夹紧力为 15.59–16.72、16.17–17.48 牛。29 次读取均达标，两次起升前客机确认 188、191 毫秒，传感器跨度 146.73、134.17 毫秒。两次抓稳复核的传感器时长为 603.38、632.68 毫秒。没有超出 1.5 秒限时。

整对调用 DeepSeek Flash 26 次，两个工作流、8 个不同的执行编号、48 条物理命令，时钟和网络正常。独立组 59 次反馈均无联合组的周期计账，35 次反馈实际经过时间超过 20 毫秒。共导入 104 个图像缓冲，视觉接受 68、拒绝 2 次。加速计数（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt2-feedback-r4-accel-review.json -->显示第二箱系统授权增加 13,688、完成增加 13,687 次，窗口末多 1 个在途任务。两箱 8 个前台作业均按期完成并回收。首案复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-s4-opt2-feedback-r4-reviewed.json -->保留第一箱机器人编号缺项。第二箱首案完整。两箱资源与审批内容相符。

两组正式第 4 对分段记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/r4-window-comparison.json -->取每箱从首次确认动作运行到最后一次仍在运行的查询之间的观测时长。各段不覆盖完整动作。规划、交接及查询间隙等保留在其余时间。

| 每箱平均秒数 | 独立 Opt2 | 联合组 | 独立减联合 |
|---|---:|---:|---:|
| 空载导航 | 23.13 | 21.55 | 1.58 |
| 抓取 | 180.50 | 106.28 | 74.22 |
| 携物导航 | 62.21 | 50.35 | 11.86 |
| 放置 | 159.02 | 92.54 | 66.48 |
| 其余时间 | 138.20 | 106.34 | 31.86 |
| 原句输入至完成 | 563.05 | 377.06 | 185.99 |

本对每箱约 186 秒的平均差距中，抓取与放置的观测时长相差约 141 秒，占 75.6%。独立组平均落点误差 0.401 毫米，联合组 1.478 毫米。两组在同一控制器上各完成一对，模型调用次数和运行时序有差别，不能据此判定调度机制单独造成差距。

#### 12 月 14 日独立组满载原句正式第 5 对启动

独立组第 5 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt2-feedback-r5-startup.json -->已经启动。首箱设计原句已提交 DeepSeek Flash 并获批。首案检查识别到箱体，未识别到指定机器人和托盘槽位编号。实际分配、释放和落点待核验。

与独立组第 4 对比较，任务配置仅目录、索引、试次对号和对内顺序不同。控制器摘要、客机镜像、核内机制、模型、求解预算、负载、场景与输入配置一致。额外逐步探针关闭，四路干扰均开始采样。

首个计划和审批的编号及版本一致，设备型号检查通过。原始轨迹中的目标位置为水平坐标 1.19、1.29 米。该坐标来自场景，单凭它无法判断模型是否正确指定槽位。归档时须保留首案引用检查结果，另行核对审批内容摘要、场景内目标唯一性、机器人实际分配、两侧接触与抬升、释放后的落点及速度。首案的两项引用缺失不可用物理结果回填。

本对队列序号为 9。使用前述正式复核脚本，把第一个参数改为 9。第一箱和第二箱须分别核验，整对回收后再刷新台账。

#### 12 月 14 日独立组满载原句第 5 对首箱落点复算

独立组第 5 对第一箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt2-feedback-r5-box-01-review.json -->已完成，用时 565.18 秒，落点误差 1.692 毫米。首份计划缺机器人和槽位编号，实际分配和落点均已核对。第二箱已获批，整对待归档。

首箱只收到一条用户消息。DeepSeek Flash 调用 11 次，审批编号、版本与首份计划的内容摘要匹配。实际机器人与场景资源匹配，四步有 4 个不同执行编号、24 条物理指令。首案引用检查只识别到箱体，两个缺项继续保留。

逐帧落点核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt2-feedback-r5-box-01-slot.json -->覆盖 14,037 个有效采样，槽位水平坐标均为（1.19，1.29）米。双侧接触 7,255 个采样，最高抬升 316.74 毫米，持物 255.14 秒。最后一次双侧接触后有 2,074 个采样显示双侧脱离，放置稳定 83.79 秒。最终箱体水平坐标为（1.190692，1.288456）米。最后 0.997 秒共 26 个采样，按连续位置差除以时间差估算的最大速度约为每秒 1.06×10⁻⁷ 米。速度仅用于观察，未改变通过条件。可在仓库根目录运行 `python3 -B build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/review_formal_slot.py 9 1` 复核。

29 次受力检查通过。左右钩力分别为 24.40–54.11、15.43–44.70 牛，左右夹紧力为 18.82–19.12、13.82–14.65 牛。两次起升前客机稳定 246、298 毫秒，传感器记录为 139.01、204.32 毫秒。两次抓稳复核的传感器记录为 575.95、512.05 毫秒。四路压力共同覆盖四步 24.31、173.83、57.96、172.34 秒。内核图像导入 52 次，视觉接受 34、拒绝 1 次，系统加速授权与完成各增加 13,345 次。29 次反馈中有 19 次实际经过时间超过 20 毫秒，最长 122.84 毫秒。独立组调度注册和周期计账均为零。

#### 12 月 14 日独立组满载原句第 5 对完成，五对已测满

独立组满载第 5 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt2-feedback-r5-pair.json -->两箱搬运均通过，首份计划引用齐全 1/2。独立组满载连续双箱正式结果为 4/5 对，8/10 个计划箱位通过。已测满 7/25 项，尚有 18 项未登记正式结果。

同一客机连续复位到第 2、3 代场景。两箱各完成 4 步，共 8 个独立执行编号、48 条物理指令。首箱 565.18 秒，误差 1.692 毫米，首案缺机器人和槽位编号。第二箱 675.97 秒，误差 0.355 毫米，首案三项引用齐全。整对从启动到回收用时 1,436.42 秒。保留原始首案缺项（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-s4-opt2-feedback-r5-reviewed.json -->，不重跑、不补记。更新后独立组第 4、5 对共 4 箱全部完成，单箱耗时中位数 564.88 秒，落点误差中位数 0.426 毫米。

第二箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt2-feedback-r5-box-02-review.json -->采集 16,790 个轨迹点，有 7,424 个双侧接触样本，最高抬升 316.93 毫米，持物 255.42 秒。最后一次双侧接触后有 4,025 个双侧脱离样本，稳定放置 162.02 秒。28 次受力均达标。左右钩力分别为 22.59–51.94、22.33–51.21 牛，左右夹紧力为 17.20–18.37、16.59–17.50 牛。起升前两次稳定的客机时长为 261、356 毫秒，传感器时长为 192.03、339.80 毫秒。两次抓稳复核的传感器时长为 565.63、579.84 毫秒。四路干扰共同覆盖四步 21.67、208.90、58.30、151.23 秒。两箱均无轨迹时钟异常，均未触发二次纠偏。

分段计时（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt2-feedback-r5-completion-windows.json -->显示，第二箱较第一箱多 110.79 秒。按首次观察到四个动作全部完成至采样结束计算，两箱分别为 0.009、91.09 秒。第二箱还出现 4 个没有机器人执行编号的辅助步骤，最后一个在动作完成后约 88.43 秒结束。模型调用次数为 11、38 次。这解释了大部分时间差，不能把全部差值归给模型网络等待或机械动作。所有耗时按原口径保留。

加速计数（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt2-feedback-r5-accel-review.json -->显示，第二箱系统授权和完成各增 15,873 次，两箱各有 4 个前台加速任务按期完成。两箱分别有 29、28 次受力反馈，共 57 次。独立组未出现联合调度注册及周期计账。第二箱导入 52 个图像缓冲对象，视觉接受 34、拒绝 1 次。

#### 12 月 14 日联合组满载原句第 5 对启动并核对两组配置

联合组满载第 5 对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt12-cycles-r5-startup.json -->已启动。首箱原句已提交 DeepSeek Flash 并获批，四路干扰持续采样。首案检查识别到箱体与目标槽位，缺少明确的机器人编号。该对尚未计入正式结果。

第 5 对的两组启动对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/r5-startup-pair.json -->核对了 15 项配置，包含输入原句摘要、模型、场景、负载、内核、资源和门控等。均采用 1 个虚拟处理器、4,096 兆二进制字节内存、KVM 硬件虚拟化与 3 秒求解预算。两组使用同一版宿主控制器。联合组额外启用能力调度和周期控制计账，实际注册、注销和周期记录须在每箱完成后与反馈记录逐条对应。和联合组第 4 对相比，任务配置只变更目录、序号、对号及对内顺序。

首箱计划与审批的编号和版本一致。保留首案机器人编号缺项，待结束后将审批内容、实际分配、动作编号与轨迹分别核对。复核命令使用队列位置 10，箱号依次为 1、2。

#### 12 月 14 日联合组第 5 对第一箱在放置阶段触发安全保持

第 10 位联合组放置记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt12-cycles-r5-descent-hold-v1.json -->显示首箱已完成导航、抓取和携物导航。下降时双钩卸载，未确认托盘支撑，系统进入安全保持。放置动作已报错，工作流尚未终止，未计入完成或通过。

放置执行编号为 `rex-0c2adfb2-7a45-4182-b72c-a75ee88e6655`。第 17 条物理指令与末端移动调用 `invocation-8494689b-c73a-459a-af5e-23a5b16833a9` 对应。首次报错时左右钩力均为 0 牛，左右夹紧力仍为 19.47、16.63 牛。系统没有报告滑移、过载或传感器故障。位置在目标平面范围内，三维误差 1.399 毫米，高度误差 0.454 毫米。外部接触列表为空，因此无法确认支撑已转移。这个位置不能当作最终落点。之后 300 秒窗口内的 7,439 个轨迹点均有双侧工具接触，未见双侧释放。

当前镜像中机械臂处理程序的摘要已核对。该程序要求目标范围、姿态和非工具外部接触均满足才确认支撑转移。若接触传感器读取失败，程序也可能得到空列表。现有证据不足以判断是瞬间接触中断、采样链路异常还是实际没有外部支撑。不能用工具夹紧或位置接近代替承载证据。

截至本次只读核查，出现 28 条承载失稳终态事件，错误码为 `LOAD_UNSTABLE_DURING_PLACEMENT`。它们的调用编号和返回结果完全相同。工作流反复观察并处理相同失败，宿主物理指令总数仍为 17，尚无释放。28 条事件只对应一次失败调用。保持原始工作流、门槛和超时，不另发动作。终态归档后再核算本对正式结果。

#### 12 月 14 日联合组第 5 对第一箱放置执行已中断

联合组第 5 对首箱（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt12-cycles-r5-placement-interruption-analysis.json -->放置执行已中断。32 条失败记录来自同一条下降指令，未发生释放。工作流暂停，原有流程仍在核对终态。整对尚未归档，表中联合组满载双箱仍按此前 4 对计算。

**已确认的中断原因**　执行编号 `rex-0c2adfb2-7a45-4182-b72c-a75ee88e6655` 的第 1096 号事件返回 `WORKER_EXITED`，即技能工作进程退出。第 560 号事件记录一次工作进程重启。重启前后各有 64 条进入阶段的事件。技能在规定次数内未结束，最终报告 `interrupted`。其后两条规划阶段事件没有新物理指令，也没有将中断改为成功。以上只表示该放置执行的终态。工作流处于 `execution_state_unknown`，即上层尚未确认整项任务结局。原测量脚本对这种暂停继续核对，沿用 1,800 秒工作流时限。

**为何重复**　按本次镜像登记的摘要还原并核对了放置技能 0.4.42 的实际脚本。第 700 行根据目标版本和接近恢复次数构造下降动作的去重标识。第 702 行的专用恢复只处理提交前被视觉门控拒绝的情况。这次下降已经提交，发生承载失稳。第 723–731 行进入代理决策。第 1667–1674 行刷新目标或重试接近时没有递增接近恢复计数。实测 32 次决策后，重复出现的 32 条下降失败事件共用同一动作标识和调用编号，返回内容完全相同。宿主始终只有 17 条物理指令。持续计时的后半段主要是相同失败的重复处理和后续对账。

**外部支撑证据的时间边界**　进入保持前记录到 9 次接触帧请求，均返回 HTTP 200，只能确认服务响应成功。当时的失败结果没有记录到外部支撑。保持后额外只读检查同一场景第 2 代的接触帧 990、1006、1007、1009，四帧均检出箱体与 B 托盘接触。此次检查没有发运动指令。后来的接触不能证明下降时已经满足支撑条件，也不能代替双侧释放或最终落点核验。原始失败保留。修复时需保留失稳后的安全保持，避免对同一个已失败动作无限请求决策，并记录支撑判定当时的帧号、外部接触对和异常类别。

#### 12 月 14 日放置失败后重复决策的离线复现

放置失败处理候选补丁（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-hold-v1-candidate/place-descent-hold.patch -->通过离线检查，尚未部署到正式客机。原有第 10 位试次继续按原时限对账。

先按镜像登记的摘要复原 place-object 0.4.42 技能和已有视觉重观测补丁。在技能开发包的模拟上下文中，分别输入实测的承载失稳错误和作为反例的承载未知错误。两种输入均只下发预定位和下降两项模拟动作，未释放。给原实现（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-hold-v1-candidate/before.json -->安排一次终止答复后，它仍要先请求代理决策，终态只显示代理终止。第 10 位实际运行中同一失败被重复处理 32 次。

候选实现（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/placement-hold-v1-candidate/after.json -->在这两种错误下均保留原失败原因，代理请求数为 0，额外运动和释放数均为 0。原有四项回归也通过，覆盖正常放置后独立核验、接近受阻后重新观测、释放状态未知以及稳定性失败。该检查只验证失败处理逻辑，没有模拟外部支撑接触产生的物理过程。它不能证明落点或成功率改善。候选补丁不改变物理模型、支撑条件、力阈值和求解预算，也未改变第 10 位运行中的镜像。需用独立目录验证真实流程。

#### 12 月 14 日满载连续双箱最后一对归档及两组对照

联合组第 5 对正式失败（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-formal-design-chain-s4-opt12-cycles-r5-reviewed.json -->。第一箱未释放，无有效落点，第二箱未发起。两组满载连续双箱均已测满，独立组通过 4/5 对，联合组通过 2/5 对。两组各测满 7/25 项，各有 18 项尚无正式结果。

**本对终态和耗时**　首箱复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/D2-formal-design-chain-s4-opt12-cycles-r5-box-01-review.json -->记录 42 次 DeepSeek Flash 调用、4 个执行编号和 17 条物理指令。首案缺明确的机器人编号，审批编号和版本一致，审批内容及分配明细缺测。首份计划耗时 11.77 秒，首次运动距提交 45.07 秒。运行到 705.83 秒时观察到放置执行已中断，上层又等待 1,108.21 秒，最后按 1,800 秒工作流时限报超时。包含规划的总时间为 1,814.04 秒，含预热和回收的试次总时间为 1,981.26 秒。原记录中的 `running` 是超时时最后观察到的工作流状态。执行层为中断，试次判定为失败，场景和客机均已回收。

**物理与调度证据**　共 45,017 个轨迹点，采样频率每秒 24.82 次，双侧接触 41,550 点，最高抬升 316.84 毫米，持物 175.87 秒。最后一次双侧接触后未出现双侧脱离，放置稳定时间为零。抬升前两次客机确认 268 和 249 毫秒，传感器确认 163.42 和 183.66 毫秒。抓稳确认的传感器时长为 574.98 和 513.55 毫秒。10 段受力观测对应 33 次读取，均通过该阶段检查。左右钩力分别为 22.95–51.93、22.35–48.22 牛，左右夹紧力分别为 17.43–18.59、14.70–16.00 牛。下降末端另有承载失稳事件，双钩为零。

联合组实测 43 次调度注册及注销，33 次反馈与内核周期逐一匹配。处理器计时没有超预算，按真实经过时间有 23 次超过 20 毫秒，最长 126.13 毫秒。图像缓冲导入 41 次，视觉门控接受 27、拒绝 1 次。四种负载共同覆盖四步 20.41、111.64、57.67、373.57 秒。三个前台加速请求均按期完成。系统加速授权和完成各增 51,768 次。因未到达释放和后续动作，预期的完整前台任务数、释放和整箱检查未通过。

**审计修复**　原受力审计将重放的开始事件和终态事件都当作独立终态，抛出 `Unmatched sensor invocation`。修复记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/preflight-replay-v1/check.json -->保留了原始失败。仅对已归档失败箱的放置负载核验，要求工作流、执行、动作、能力调用、框架任务及结果一致，编号递增，只有一次真实启动和一个反馈流。此次原始终态为第 46 号事件，另有 31 份重复回执，按一次受力窗口读取。11 个异常样例均被拒绝，之前 6 箱的审计输出完全一致。用原始数据重新执行了箱、整对、时钟和加速审计，正式失败判定不变。

**解读两组结果**　满载原句双箱独立组 10 个计划箱位实际提交 9 箱，8 箱通过，联合组实际提交 8 箱，5 箱通过。只对通过的箱统计，单箱中位耗时分别为 658.72 和 536.24 秒，落点中位误差为 0.607 和 1.399 毫米。联合组失败更多，不能根据成功箱中位数得出整体加速结论。更新版本两组为 2/2 和 1/2 对。首次失败后未启动的第二箱保留缺测，未再占用正式轮次。

#### 12 月 14 日独立组空闲 A 单段导航 资格核验

独立组空闲 A 单段导航 资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/D2-qual-motion-opt2-feedback-r1-reviewed.json -->通过。测量段用时 11.84 秒，首次运动耗时 5.03 秒，底盘终点误差 0.0048 毫米。尚未计入正式轮数。

本次由 nav-v5 客机运行，执行编号为 `rex-bbbfe010-e91b-41c8-8708-70d2203aa731`。独立复位场景后由原测量函数启用每秒 25 次采样。实际得到 296 个轨迹点，每秒 24.91 次。含预热和回收耗时 111.32 秒。导航使用靠近抓取点的首个固定技能，最大速度为每秒 0.15 米，到达半径 0.03 米，最小间隙 0.05 米。单独计时，不使用完整搬运的分段时长。

导航线程记录 75 次反馈，其中 75 次从计划唤醒到完成超过 20 毫秒，最长 307.56 毫秒。跳过 128 次计划唤醒。对应 0 条内核周期记录、0 条导航调度注册记录。接口和证据链通过不代表达到每 20 毫秒完成一次反馈的实时要求。图像缓冲导入 5 次，视觉接受 1 次、拒绝 0 次，加速授权与完成各 1 次。

新增 `scripts/bench/run_matched_motion.py` 和 `native_matched_motion.py`，在 `native_measurement.py` 增加专用入口。它们复用固定版本的启动逻辑和原实验函数，另存轨迹和反馈证据。测试时在仓库根目录运行 `python3 -B scripts/bench/run_matched_motion.py independent A idle 1`。该目录已使用，再次验证须另选未占用的组内序号。入口目前只允许空闲资格。

#### 12 月 14 日联合组空闲 A 单段导航 资格核验

联合组空闲 A 单段导航 资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/D2-qual-motion-opt12-cycles-r1-reviewed.json -->通过。测量段用时 9.77 秒，首次运动耗时 3.26 秒，底盘终点误差 0.0046 毫米。尚未计入正式轮数。

本次由 nav-v5 客机运行，执行编号为 `rex-52d5c25b-5777-4f8a-bb95-56f0c5603f0a`。独立复位场景后由原测量函数启用每秒 25 次采样。实际得到 245 个轨迹点，每秒 24.97 次。含预热和回收耗时 87.61 秒。导航使用靠近抓取点的首个固定技能，最大速度为每秒 0.15 米，到达半径 0.03 米，最小间隙 0.05 米。单独计时，不使用完整搬运的分段时长。

导航线程记录 98 次反馈，其中 90 次从计划唤醒到完成超过 20 毫秒，最长 86.21 毫秒。跳过 107 次计划唤醒。对应 98 条内核周期记录、2 条导航调度注册记录。接口和证据链通过不代表达到每 20 毫秒完成一次反馈的实时要求。图像缓冲导入 5 次，视觉接受 1 次、拒绝 0 次，加速授权与完成各 1 次。

从仓库根目录以 `python3 -B scripts/bench/run_matched_motion.py joint A idle 1` 完成该次资格。与独立组使用同版本测量代码和同样的 1 个虚拟处理器、4,096 兆二进制字节内存、3 秒求解预算。两组各仅一条资格记录，不用作正式速度结论。

#### 12 月 14 日联合组空闲 E 运动控制 资格核验

联合组空闲 E 运动控制 资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/D2-qual-motion-opt12-cycles-r2-reviewed.json -->通过。测量段用时 16.75 秒，首次运动耗时 4.46 秒，底盘终点误差 0.0027 毫米。尚未计入正式轮数。

本次由 nav-v5 客机运行，执行编号为 `rex-57df5baf-b6eb-4740-b1f7-7a53521b0c2f`。独立复位场景后由原测量函数启用每秒 25 次采样。实际得到 418 个轨迹点，每秒 24.89 次。含预热和回收耗时 100.21 秒。导航后双侧工具开至 0.03 米，每侧最大力 60 牛，不保持夹紧。随后回到行驶姿态。两个调用编号为 `debug-8ba9f6e9-c7d6-48dc-b7dd-98c6399d7352`、`debug-88dd4ceb-81eb-4b05-8a4a-6fd959cb3dae`。加加速度均方根为 20.888 米/秒³，用于描述运动中加速度的变化。

导航线程记录 24 次反馈，其中 23 次从计划唤醒到完成超过 20 毫秒，最长 452.81 毫秒。跳过 181 次计划唤醒。对应 24 条内核周期记录、2 条导航调度注册记录。接口和证据链通过不代表达到每 20 毫秒完成一次反馈的实时要求。图像缓冲导入 8 次，视觉接受 4 次、拒绝 0 次，加速授权与完成各 2 次。

本次使用 `python3 -B scripts/bench/run_matched_motion.py joint E idle 2`。从同一执行窗口取得一条导航、两条夹爪及一条机械臂物理指令。每条指令均有内核视觉门控回执，实际复位代次为 2。

#### 12 月 14 日独立组空闲 E 运动控制 资格核验

独立组空闲 E 运动控制 资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/D2-qual-motion-opt2-feedback-r2-reviewed.json -->通过。测量段用时 11.85 秒，首次运动耗时 3.10 秒，底盘终点误差 0.0013 毫米。尚未计入正式轮数。

本次由 nav-v5 客机运行，执行编号为 `rex-98d5d913-a0d5-4cc1-9ad5-08939069cdea`。独立复位场景后由原测量函数启用每秒 25 次采样。实际得到 296 个轨迹点，每秒 24.89 次。含预热和回收耗时 88.40 秒。导航后双侧工具开至 0.03 米，每侧最大力 60 牛，不保持夹紧。随后回到行驶姿态。两个调用编号为 `debug-a156d650-6240-43c8-b60e-b352bc843eec`、`debug-c50ba576-f55d-4135-8806-2a0988230d52`。加加速度均方根为 25.798 米/秒³，用于描述运动中加速度的变化。

导航线程记录 89 次反馈，其中 89 次从计划唤醒到完成超过 20 毫秒，最长 115.76 毫秒。跳过 114 次计划唤醒。对应 0 条内核周期记录、0 条导航调度注册记录。接口和证据链通过不代表达到每 20 毫秒完成一次反馈的实时要求。图像缓冲导入 8 次，视觉接受 4 次、拒绝 0 次，加速授权与完成各 2 次。

本次使用 `python3 -B scripts/bench/run_matched_motion.py independent E idle 2`。四项空闲资格均已回收。每项分别在新客机独立复位。联合组的内核计账只说明实际使用了调度机制。两组正式轮数尚未开始，不能把一次资格观察解释为普遍加速。

#### 12 月 14 日独立组满载 A 单段导航 资格核验

独立组满载 A 单段导航 资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/D2-qual-motion-opt2-feedback-r3-reviewed.json -->通过。测量段用时 33.68 秒，首次运动耗时 21.52 秒，底盘终点误差 0.0041 毫米。尚未计入正式轮数。

本次由 nav-v5 客机运行，执行编号为 `rex-5a27e03b-cc22-407a-8a29-e37a54926752`。独立复位场景后由原测量函数启用每秒 25 次采样。实际得到 839 个轨迹点，每秒 24.88 次。含预热和回收耗时 139.26 秒。导航使用靠近抓取点的首个固定技能，最大速度为每秒 0.15 米，到达半径 0.03 米，最小间隙 0.05 米。单独计时，不使用完整搬运的分段时长。

导航线程记录 5 次反馈，其中 5 次从计划唤醒到完成超过 20 毫秒，最长 1300.16 毫秒。跳过 163 次计划唤醒。对应 0 条内核周期记录、0 条导航调度注册记录。接口和证据链通过不代表达到每 20 毫秒完成一次反馈的实时要求。图像缓冲导入 7 次，视觉接受 1 次、拒绝 0 次，加速授权与完成各 1010 次。

场景复位后启用处理器竞争、缓冲占用、批量规划和原生网页。导航计时段内，四路负载同时活动 31.86 秒。4 个处理器竞争线程均有实际计算，2 个后台规划线程共完成 857 个可核对的任务。保持 2 兆二进制字节缓冲占用，配额拒绝计数增加 1241 次。网页快照和状态更新分别增加 17 和 66 次，流式传输收到 24079976 字节。整个压力窗口内共 1009 个后台加速任务，前台 1 个，核对总数与内核计数相符。

本次从仓库根目录运行 `python3 -B scripts/bench/run_matched_motion.py independent A S4 3`。回执见该试次目录下的 `pressure-check.json`、`motion-raw.json` 和 `measurement.json`。满载新增逻辑在复位之后建立干扰，在原测量函数结束后检查干扰是否覆盖整个调用，并在四路负载全部回收后核算计数。空闲版本代码及四次回执摘要已独立保存，见 idle-v1（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/idle-v1/index.json -->。

#### 12 月 14 日联合组满载 A 单段导航 资格核验

联合组满载 A 单段导航 资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/D2-qual-motion-opt12-cycles-r3-reviewed.json -->通过。测量段用时 35.38 秒，首次运动耗时 23.51 秒，底盘终点误差 0.0045 毫米。尚未计入正式轮数。

本次由 nav-v5 客机运行，执行编号为 `rex-d7e39a35-7e3d-4ad9-a30b-bbe63f92ba9f`。独立复位场景后由原测量函数启用每秒 25 次采样。实际得到 882 个轨迹点，每秒 24.90 次。含预热和回收耗时 128.05 秒。导航使用靠近抓取点的首个固定技能，最大速度为每秒 0.15 米，到达半径 0.03 米，最小间隙 0.05 米。单独计时，不使用完整搬运的分段时长。

导航线程记录 6 次反馈，其中 6 次从计划唤醒到完成超过 20 毫秒，最长 789.04 毫秒。跳过 165 次计划唤醒。对应 6 条内核周期记录、2 条导航调度注册记录。接口和证据链通过不代表达到每 20 毫秒完成一次反馈的实时要求。图像缓冲导入 7 次，视觉接受 1 次、拒绝 0 次，加速授权与完成各 988 次。

场景复位后启用处理器竞争、缓冲占用、批量规划和原生网页。导航计时段内，四路负载同时活动 34.55 秒。4 个处理器竞争线程均有实际计算，2 个后台规划线程共完成 857 个可核对的任务。保持 2 兆二进制字节缓冲占用，配额拒绝计数增加 1255 次。网页快照和状态更新分别增加 18 和 72 次，流式传输收到 24079976 字节。整个压力窗口内共 987 个后台加速任务，前台 1 个，核对总数与内核计数相符。

本次从仓库根目录运行 `python3 -B scripts/bench/run_matched_motion.py joint A S4 3`。回执见该试次目录下的 `pressure-check.json`、`motion-raw.json` 和 `measurement.json`。两组各实跑一次。联合组本次首次运动比独立组晚 1.99 秒，不能据此推断正式均值或机制贡献。

#### 12 月 14 日联合组满载 E 运动控制 资格核验

联合组满载 E 运动控制 资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/D2-qual-motion-opt12-cycles-r4-reviewed.json -->通过。测量段用时 35.11 秒，首次运动耗时 18.49 秒，底盘终点误差 0.0023 毫米。尚未计入正式轮数。

本次由 nav-v5 客机运行，执行编号为 `rex-47d056ee-0a9f-4eb5-8054-799228b1c7c5`。独立复位场景后由原测量函数启用每秒 25 次采样。实际得到 874 个轨迹点，每秒 24.87 次。含预热和回收耗时 128.47 秒。导航后双侧工具开至 0.03 米，每侧最大力 60 牛，不保持夹紧。随后回到行驶姿态。两个调用编号为 `debug-d4bb5dbb-9776-4fe3-ae8b-2cf37f5f8aba`、`debug-13a9e999-d86f-4bd7-9ca7-de3bb8cc5e96`。加加速度均方根为 10.185 米/秒³，用于描述运动中加速度的变化。

导航线程记录 8 次反馈，其中 8 次从计划唤醒到完成超过 20 毫秒，最长 519.88 毫秒。跳过 170 次计划唤醒。对应 8 条内核周期记录、2 条导航调度注册记录。接口和证据链通过不代表达到每 20 毫秒完成一次反馈的实时要求。图像缓冲导入 10 次，视觉接受 4 次、拒绝 0 次，加速授权与完成各 1270 次。

场景复位后启用处理器竞争、缓冲占用、批量规划和原生网页。导航计时段内，四路负载同时活动 29.43 秒。4 个处理器竞争线程均有实际计算，2 个后台规划线程共完成 904 个可核对的任务。保持 2 兆二进制字节缓冲占用，配额拒绝计数增加 1159 次。网页快照和状态更新分别增加 16 和 66 次，流式传输收到 24079976 字节。整个压力窗口内共 1268 个后台加速任务，前台 2 个，核对总数与内核计数相符。末帧左、右夹爪的实际位置分别为 29.24、28.12 毫米。行驶姿态的 14 个关节与目标零位的最大偏差为 0.000228 弧度。

本次从仓库根目录运行 `python3 -B scripts/bench/run_matched_motion.py joint E S4 4`。回执见该试次目录下的 `pressure-check.json`、`motion-raw.json` 和 `measurement.json`。

#### 12 月 14 日独立组满载 E 运动控制 资格核验

独立组满载 E 运动控制 资格（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/D2-qual-motion-opt2-feedback-r4-reviewed.json -->通过。测量段用时 37.98 秒，首次运动耗时 19.92 秒，底盘终点误差 0.0022 毫米。尚未计入正式轮数。

本次由 nav-v5 客机运行，执行编号为 `rex-5a85a551-e530-4b3a-b254-17fbcc2007ca`。独立复位场景后由原测量函数启用每秒 25 次采样。实际得到 946 个轨迹点，每秒 24.88 次。含预热和回收耗时 137.24 秒。导航后双侧工具开至 0.03 米，每侧最大力 60 牛，不保持夹紧。随后回到行驶姿态。两个调用编号为 `debug-92e8494d-ac6c-41c5-82e5-705b2a36ca12`、`debug-d38d4fb7-be80-4ea5-8779-27a92b5db4fb`。加加速度均方根为 13.157 米/秒³，用于描述运动中加速度的变化。

导航线程记录 8 次反馈，其中 8 次从计划唤醒到完成超过 20 毫秒，最长 589.79 毫秒。跳过 171 次计划唤醒。对应 0 条内核周期记录、0 条导航调度注册记录。接口和证据链通过不代表达到每 20 毫秒完成一次反馈的实时要求。图像缓冲导入 10 次，视觉接受 4 次、拒绝 0 次，加速授权与完成各 1199 次。

场景复位后启用处理器竞争、缓冲占用、批量规划和原生网页。导航计时段内，四路负载同时活动 29.94 秒。4 个处理器竞争线程均有实际计算，2 个后台规划线程共完成 854 个可核对的任务。保持 2 兆二进制字节缓冲占用，配额拒绝计数增加 1175 次。网页快照和状态更新分别增加 17 和 65 次，流式传输收到 24079976 字节。整个压力窗口内共 1197 个后台加速任务，前台 2 个，核对总数与内核计数相符。末帧左、右夹爪的实际位置分别为 30.05、28.12 毫米。行驶姿态的 14 个关节与目标零位的最大偏差为 0.000227 弧度。

本次从仓库根目录运行 `python3 -B scripts/bench/run_matched_motion.py independent E S4 4`。回执见该试次目录下的 `pressure-check.json`、`motion-raw.json` 和 `measurement.json`。 两组满载导航与运动控制资格共记录 27 次反馈，均超过 20 毫秒。八次空闲与满载资格使用独立目录，均不转为正式样本。

#### 五组四路满载单段导航复核

逐轮复算（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/S4-A-20.json -->核对五组各 10 轮正式满载导航。前三组沿用历史清单中 `exp_a_resident` 的负载记录，文件里的子键仍叫 `idle`。两组新试次逐轮核对处理器、内存缓冲、批量规划、原生网页四路同时活动的时段。不同批次的负载记录精度有差异。各项时间和底盘终点误差均取中位数。早期数据仅列共同指标。

| 组别 | 通过 | 首动（秒） | 导航（秒） | 含预热与回收（秒） | 底盘误差（毫米） | 四路重叠（秒） | 反馈超时/总数 | 内核周期 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 原生 Linux | 10/10 | 2.50 | 7.431 | — | — | — | — | — |
| StarryOS Fair | 10/10 | 28.76 | 42.779 | — | — | — | — | — |
| StarryOS Opt1 | 10/10 | 22.52 | 35.791 | — | — | — | — | — |
| Opt2 | 10/10 | 19.39 | 31.936 | 123.58 | 0.0026 | 30.33 | 70/70 | 0 |
| Opt1+Opt2 | 10/10 | 19.74 | 31.848 | 125.98 | 0.0033 | 30.39 | 78/78 | 78 |

单段导航从提交计到任务终态。四路重叠只取导航区间中可以同时证明四路都在活动的时段。下述耗时差按两组各自的满载与空闲中位数相减，不能单独归因于某一项内核机制。

- Opt2 满载比空闲的导航中位数增加 22.19 秒，首次运动前的等待中位数增加 16.31 秒。四路同时活动期间核对到 8623 次后台规划。整个压力窗口内加速授权和完成各 10483 次，其中前台 10 次。命令读取与持久化两段相加就超过 20 毫秒的有 70/70 次。跳过 1622 次计划唤醒，未把跳过的周期当作实测反馈。
- Opt1+Opt2 满载比空闲的导航中位数增加 22.10 秒，首次运动前的等待中位数增加 16.48 秒。四路同时活动期间核对到 8706 次后台规划。整个压力窗口内加速授权和完成各 10725 次，其中前台 10 次。命令读取与持久化两段相加就超过 20 毫秒的有 78/78 次。跳过 1781 次计划唤醒，未把跳过的周期当作实测反馈。

第 27 项为独立组满载第 4 轮。首个反馈总耗时 1780.27 毫秒，计划唤醒到实际开始 70.69 毫秒，实际开始到命令读取前 625.24 毫秒，读取 861.18 毫秒，两次操作之间 9.02 毫秒，持久化 211.89 毫秒，最后收尾 2.25 毫秒。这一周期跳过 89 次计划唤醒。读取前另有显著等待，仅凭这些时间戳无法确定是线程调度、锁等待还是其他开销。保留原始样本。

#### 五组空闲单段导航复核

逐轮对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/idle-A-20.json -->核对前三组原始试次和两个新组的 20 个不同执行编号。各组使用 10 次单段导航，未借用搬运动作分段。首动指提交到轨迹首次运动的时间，导航指提交到终态的时间。单轮总时长包含客机准备与回收。各项时间和底盘终点误差均取中位数。早期数据本表只复算两项原始计时。

| 组别 | 通过 | 首动（秒） | 导航（秒） | 单轮总时长（秒） | 底盘终点误差（毫米） | 超时/反馈 | 内核周期 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 原生 Linux | 10/10 | 2.38 | 7.122 | — | — | — | — |
| StarryOS Fair | 10/10 | 4.37 | 11.805 | — | — | — | — |
| StarryOS Opt1 | 10/10 | 3.79 | 10.458 | — | — | — | — |
| Opt2 | 10/10 | 3.08 | 9.746 | 86.81 | 0.0031 | 875/947 | 0 |
| Opt1+Opt2 | 10/10 | 3.26 | 9.750 | 87.12 | 0.0034 | 898/962 | 962 |

独立和联合组的导航中位数相差 4.8 毫秒。两组均通过全部导航，联合组的 962 次内核周期与实测反馈一一匹配。独立组记录反馈但未启用周期计账。两组均仍有大量反馈超过 20 毫秒。现有结果不能分离各项优化贡献，也不足以判定该时间差具有统计显著性。

第 11 项联合组第 6 轮的单轮总时长为 136.02 秒。其中 `formal-start.json` 到 `motion-before.json` 两个文件的写入相隔约 54.55 秒，发生在场景复位和原测量函数计时之前。此段包括连接、登录、客机与设备检查以及初始计数读取，缺少逐步耗时，无法进一步归因。该轮导航实际用时 9.668 秒，轨迹有 242 点，相邻采样最大间隔 47.43 毫秒，未检出计时跳变。保留该轮总耗时。

#### 满载报告中处理器线程编号的复核

第 21 项为联合组首次正式满载导航。原动作、四路压力和客机回收核验均通过。首次生成逐轮报告时，报告校验失败（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/s4-report-cpu-id-fix/failure.json -->。内存中的四个处理器负载线程编号是整数，JSON 文件将对象的键保存为字符串，直接比较会认为编号不同。修复只作用于报告复核程序。先确认四个编号确为 0 至 3 的整数且计算时间都大于零，再把编号转换为字符串，逐字段核对全部原始数值。复读同一份回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/s4-report-cpu-id-fix/verified.json -->后，执行编号、正式顺序、结果与矩阵摘要均未改变。没有再次提交动作，也没有增加轮次。

#### 反馈统计的复算方法

在仓库根目录运行 `python3 -B build/bench/D2-opt2-integration/review_matched_motion_timing_v1.py N --write`，其中 N 是最近已归档的正式顺序号。程序在场景空闲时复核正式结果和轨迹，再读取各轮反馈时间并刷新表格。第 7 项首次生成反馈表时，汇总程序引用错误（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/timing-report-fix/failure.json -->导致中位数计算中止。已统一统计库名称，用相同动作回执复算。原测量终态与执行编号保留，没有重发机器人指令，也没有增加轮次。

#### 正式导航线程的反馈时序

下面汇总已核验的正式轮次。A 为独立计时的单段导航，E 只提取运动控制中的导航线程。每轮按计划唤醒到反馈完成的时间检查 20 毫秒期限。读写耗时包括命令读取和持久化两段调用的全部等待。开始延迟指计划唤醒到线程实际开始工作的间隔。各时间先求轮内中位数，再对各轮取中位数。读写占比按各轮读写总时间除以反馈总时间后取轮间中位数。反馈次数按实测相加，不作试验轮数。

| 项目 | 负载 | 组别 | 轮数 | 反馈超时/总数 | 单靠读写已超时的次数 | 开始延迟（毫秒） | 反馈总耗时（毫秒） | 读写占比 | 该组最新逐轮统计 |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| A | 空闲 | Opt2 | 10 | 875/947 | 842 | 0.19 | 26.88 | 96.21% | 第 20 项（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/delay-20.json --> |
| A | 空闲 | Opt1+Opt2 | 10 | 898/962 | 848 | 0.19 | 26.06 | 96.08% | 第 19 项（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/delay-19.json --> |
| A | S4 | Opt2 | 10 | 70/70 | 70 | 0.74 | 497.56 | 97.65% | 第 39 项（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/delay-39.json --> |
| A | S4 | Opt1+Opt2 | 10 | 78/78 | 78 | 0.14 | 490.02 | 98.62% | 第 40 项（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/delay-40.json --> |
| E | 空闲 | Opt2 | 10 | 898/1023 | 853 | 0.16 | 25.66 | 96.65% | 第 59 项（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/delay-59.json --> |
| E | 空闲 | Opt1+Opt2 | 10 | 894/1012 | 846 | 0.18 | 24.81 | 96.09% | 第 60 项（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/delay-60.json --> |
| E | S4 | Opt2 | 10 | 72/72 | 72 | 0.84 | 510.51 | 98.22% | 第 80 项（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/delay-80.json --> |
| E | S4 | Opt1+Opt2 | 10 | 77/77 | 77 | 0.14 | 515.83 | 98.73% | 第 79 项（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/delay-79.json --> |

各轮原始数据来自试次目录的 `motion-after.json`。统计目录中的 `delay-NN.json` 按两位顺序号 NN 保存，带执行编号和原文件摘要。读写时间含等待，不能直接推断处理器算力或磁盘带宽。

#### 首对空闲导航与满载资格的反馈耗时

逐周期核算（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/feedback-windows-opening-pair.json -->仅复读原始反馈。每个周期从计划唤醒时刻到执行结束，分开记录到线程开始、命令读取（`command`）和持久化（`persist`）两段操作及其余开销。各段均核对起止顺序。下列比例以各轮两段操作的时间总和除以该轮所有反馈的总耗时。

首对正式空闲导航中，独立组和联合组的反馈耗时中位数分别为 27.24、33.44 毫秒。计划唤醒到实际开始的中位数仅为 0.20、0.22 毫秒。两段读写占总反馈耗时的 93.47%、96.01%。仅这两段相加就超过 20 毫秒的分别有 78/80、83/84 次。联合组全部 84 次有内核周期记录，仍有 84 次反馈超时。

四次满载资格合计 27 次反馈，两段操作的占比在 96.37% 至 99.02% 之间，27 次都仅凭这两段就已超过 20 毫秒。资格结果与正式结果分列。上述时间包含等待，现有证据只能定位到两段操作，尚难进一步分离宿主服务、传输和存储各自的影响。本轮保留原读写时序和 20 毫秒判据。

#### 12 月 14 日单段导航与运动控制正式登记

已核对八份资格回执，另行登记 80 次正式试次（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/matched-motion-v1/formal-v1/registered.json -->。每组在空闲与四路满载条件下各跑 10 次单段导航、10 次运动控制，共 40 次。登记只确定顺序，实际结果以回执为准。

在仓库根目录执行 `python3 -B scripts/bench/run_formal_motion.py --stage`，核对旧三组原始脚本、资格版本与 25 个工况的轮数，生成[顺序表](../实验数据/d2-opt2-matched/D2-opt2-integration/matched-motion-formal-order.json)。执行 `python3 -B scripts/bench/run_formal_motion.py --run N` 只提交第 N 项，N 为顺序号 1 至 80。每轮独立复位，交替安排两组的先后，沿用单个虚拟处理器、4096 兆二进制字节内存、硬件虚拟化与 3 秒原求解预算。正式入口只调整登记、证据校验与归档，保持原计时函数。已有进程时等待场景归还。若已归档且中断在复核阶段，确认对应回执后执行 `python3 -B scripts/bench/run_formal_motion.py --audit N`，只核对已有文件，不再发起动作。失败或证据缺失时先保留本次原始记录，再核实实际执行情况。

### 12 月 12 日按设计核对的进度

**两组都已经分别完成过真实自然语言满载双箱，尚不具备同版连续运行全部实验的条件。** 独立组第 4 次（本机 `build/bench/D2-qual-carry-opt2-feedback-r4/measurement.json`）用按请求采集新深度帧的版本通过，误差 1.500 和 1.112 毫米。联合组第 6 次（本机 `build/bench/D2-qual-carry-opt12-cycles-r6/measurement.json`）在上一个版本通过，误差 1.556 和 1.956 毫米。这两次只能证明各自可行，不能当作同版性能对照。

| 设计项 | 已取得的证据 | 要完整运行还需要什么 |
|---|---|---|
| A，单能力与分段耗时 | 空载七项各 30 次。满载七项都有资格通过，状态读取、定位、路径规划各 30 次 | 满载采图、候选生成、双爪开合、姿态移动各 30 次，分段耗时与首份计划有效性逐轮验收 |
| B，固定四步与原句连续搬运 | 两组固定四步均有通过记录，空载各 7/7，满载分别 2/3 和 2/2。两组原句单箱均已通过空载和满载资格验证 | 先复验新内核上的满载双箱，再验原句空载双箱。每组每种负载的固定四步要求 10 轮，原句连续两箱要求 5 轮 |
| C，同帧视觉 | 客机内两组都验证了用户态和内核态正常放行、延迟 2.2 秒超出 1.5 秒门槛后的保持、重新采图和恢复开爪 | 执行代理逐项调用路径及同规格对照未齐。每类条件还要 10 轮 |
| D，资源竞争 | 实测过载、拒收及恢复。两组均有真实缓冲和仲裁记录 | 固定四步满载下全开、关闭模式联动、关闭过载时的后台缓冲拒收、队列改为先进先出，连同基础组各需按设计验收和重复 |
| E，运动与调度 | 两组空手及携物导航有逐周期计时，单关节连续定位各通过三次资格调用 | 控制时限未达标。补同规格对照、运动轨迹与计时验收、正式重复 |
| F，故障 | 视觉停顿已在客机内验证。含糊和非法输入分别 9/10 和 8/10，失败单列 | 携物途中急停，运行中真实断线、重连与安全恢复，原失败针对性复测 |

[正式矩阵](../实验数据/d2-opt2-matched/D2-opt2-integration/formal-matrix.json)按不同的调用、工作流和故障试次分别计数。独立 Opt2 登记的 700 个单位中 329 通过、8 失败、363 缺测。联合组 333 通过、3 失败、364 缺测。该表包含旧详细提示，不能作为设计原句的通过率。按[原句覆盖记录](../实验数据/d2-opt2-matched/D2-opt2-integration/design-s3-coverage.json)，两组空载和满载的单箱各 0/10、双箱各 0/5，合计正式 0/60。资格试次、原失败与专项复测另计。Linux 与基础 StarryOS 的同规格适用对照尚未完整覆盖。

### 实验 B，联合组第七次在第二箱放置时遇到客机文件系统自旋

**第七次满载原句双箱（本机 `build/bench/D2-qual-carry-opt12-cycles-r7/formal-start.json`）未通过。** 第一箱完整通过，第二箱完成空手导航、抓取、携物导航。放置已分配执行编号 `rex-135ac93a-42df-41a5-afe6-5ed4b66125f7`，物理端已收到第二箱第 16 条命令，仍有双侧接触。工作流观察到 7/8 步完成，按整箱审计确认 4/8，不能用已分配的第八个编号推算成功。第二箱已抬升 316.60 毫米，未观测到释放或放稳，落点误差缺测。

第一箱结果（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r7/box-01/design-qualification.json -->显示工作流用时 657.98 秒，稳定持物 285.38 秒，最大抬升 316.59 毫米，落点误差 1.55 毫米。11 次 DeepSeek Flash 调用，首份计划显式引用机器人、箱子和目标位。四步后台规划完成数分别为 508、1,632、1,261 和 2,165。跨箱记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r7-transition.json -->确认同一客机和执行代理、不同对话和工作流，场景代次从 2 递增到 3，四类负载在切换期间共同覆盖 81.53 秒。第一箱反馈与调度记账匹配 24/24，有明确释放时间的 14 个周期全部超过 20 毫秒，不能记作实时性达标。

第二箱原始终态（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r7/box-02/transport/round-01/result.json -->为 `workflow_timeout`（工作流达到 1,800 秒上限），输入至停止观测 1823.48 秒。独立复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r7-timeout.json -->共 36,255 个轨迹样本，其中 31,288 个有双侧接触。最后记录仍持箱，原始字段 `end_place_err_xy_mm` 的 28.58 毫米是中断时的水平距离，不能当作落点。客机无响应导致第二箱用户消息回读未验证，不能用第一箱的成功回执替代。两箱 8 个执行编号可查，仅 7 个确认完成。

**为什么会同时出现 7 步和 4 步。** 操作层看第二箱最后的工作流观测，空手导航、抓取、携物导航均已完成，加上第一箱共 7 步。资格验收汇总（本机 `build/bench/D2-qual-carry-opt12-cycles-r7/measurement.json`）要求每箱结束时还能读回能力调用、执行身份及内核计数。第二箱在读取能力调用时网关超时，客机身份也无法复核，物理审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r7-physical.json -->中该箱缺少终态回执及四项动作的负载窗口。故汇总只确认首箱的 4 步。两种口径均判该轮失败，不计入正式轮数。

控制器（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/runs/D2-qual-carry-opt12-cycles-r7.json -->记录失败后，核对两把场景锁、客机启动时刻、专属物理进程、场景及原始超时记录，再释放故障实例（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r7/exp_a/scene-release.json -->。网页已关闭，客机内三个干扰进程未能回传正常退出确认，随故障客机一起退出。未把这种释放方式算成正常收尾。

#### 怎样确定卡在客机里

停滞证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r7-inode-stall.json -->中，两箱累计 21 次模型请求均收到成功响应头，没有模型请求级重试记录或正在等响应的调用。宿主物理轨迹仍在更新，客机的工作流观测、串口、后台规划、缓冲和计算进展同时停了超过 10 分钟。网页采样器仍在执行，但实际场景字节、快照和状态响应都停止增长。到这里就可将排查重点从模型请求移向客机。

通过 QMP（虚拟机监控协议）只读检查第七次客机，按启动时校验的内核文件和调试符号定位。分批采样（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r7-stall-samples.jsonl -->的 28 个指令位置都在 [Ext4 文件系统的索引节点缓存](../../../source/tgoskits/fs/rsext4/src/cache/inode_table/mod.rs)第 164 行申请锁的循环内。后两批共 14 次只读取该锁的一个标志字节，均显示同一把锁被占用。可以确认等待位置，无法从这个字节得知持锁者身份。

[缓存只读路径](../../../source/tgoskits/fs/rsext4/src/cache/inode_table/reader.rs)绕过挂载点的互斥锁，在缓存内部尝试短时持锁。如果在单虚拟处理器上读者持锁时被抢占，随后需要同一把锁的写者可能持续自旋，让读者得不到释放锁的机会。针对这一可能性，[文件系统适配层](../../../source/tgoskits/fs/ax-fs-ng/src/fs/ext4/rsext4/fs/mod.rs)把目录版本检查和[两个元数据读取入口](../../../source/tgoskits/fs/ax-fs-ng/src/fs/ext4/rsext4/fs/read.rs)统一到一个有抢占保护的短读操作。只覆盖无需等待的缓存查询。未命中后恢复原调度状态，再进入可能阻塞的挂载互斥锁、磁盘读取等路径。没有关闭中断、全局禁用抢占、修改物理模型或调整求解预算。需要核验编译出的内核并在原条件下复测，持锁者被抢占这一推断仍待验证。

修改差异（本机记录）<!-- build/bench/D2-opt2-integration/inode-reader-kernel-r1/preempt.patch -->涉及两个文件。已用项目固定工具链执行 `cargo fmt --package ax-fs-ng` 以及 `cargo xtask clippy --package ax-fs-ng`，后者 6 项检查通过。原始内核保留用于对照。旧内核的三处调用（本机记录）<!-- build/bench/D2-opt2-integration/inode-reader-kernel-r1/before-guard.json -->用于核查目录缓存和普通文件读取路径的抢占保护。复测必须从新目录启动，核验实际内核、用户镜像与执行模块，保留原始 1 个虚拟处理器、4 GiB 内存（4,096 MiB）、3 秒求解预算以及四类干扰条件。

#### 联合组第八次按原条件复测

**第八次资格试验（本机 `build/bench/D2-qual-carry-opt12-cycles-r8/measurement.json`）在第一箱抓取阶段停止。** 原始能力事件（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r8/box-01/ability-invocations.jsonl -->显示，导航完成，夹爪闭合并通过第一次负载检查。事件 78 的起升前检查返回 `LOAD_NOT_STABLE`（夹具负载未达到稳定条件），事件 85 确认安全保持。物理复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r8-physical.json -->显示 586 帧双侧接触，最大抬升 3.67 毫米，没有达到 80 毫米要求。没有成功释放，落点缺测。两项已开始动作的四类负载窗口均通过，7 个反馈周期均有内核记账，未发生预算过载。模型通信记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r8-transport.json -->中 8 次请求均收到成功响应头。工作流持续 262.54 秒，含预热与收尾共 7.46 分钟，客机已释放。双侧接触不能单独证明承载稳定，需要核对每次传感器判定和采样间隔。本轮未到达第二箱，尚不能判定上一次锁等待问题是否解决。

**单轮耗时与排期。** 前 12 次双箱资格试次（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r8-failure-summary.json -->跨多个修复版本，其中 3 次通过。队列运行合计 253.57 分钟，失败试次占 164.55 分钟，约 65%。该比例用于分析排期，不代表任一版本的成功率。按两次输入至各自终态的时间相加，排除预热、箱间重置与归档，[旧 Opt1 满载](../实验数据/d2-first-three/D2-opt1-formal-pairs-s4/result.json)三个成功双箱的中位数为 27.10 分钟。联合组第六次和独立组第四次分别为 26.26 和 26.74 分钟，完整队列分别为 30.84 和 31.30 分钟。各组版本、负载实现和样本数有别，不能据此认定性能优劣。

新内核（本机记录）<!-- build/bench/D2-opt2-integration/inode-reader-kernel-r1/kernel.json -->已构建，构建用的临时交换文件已撤销。对同一套机器码检查，旧版（本机记录）<!-- build/bench/D2-opt2-integration/inode-reader-kernel-r1/before-guard.json -->三个入口均未检出保护，新版（本机记录）<!-- build/bench/D2-opt2-integration/inode-reader-kernel-r1/after-guard.json -->三个入口都能看到进入抢占保护、查询索引节点、按状态解除保护的调用。此项检查证明代码已经编入内核，不能单独证明长时运行不会再次卡死。

第八次首箱输入前检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r8-initial-input.json -->显示四类干扰在输入前至少 29.38 秒均已就绪，已收到真实模型的响应。第一次输入正常，第二箱未启动。

第八次通过队列登记（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/jobs/D2-qual-carry-opt12-cycles-r8.json -->，启动记录（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r8/exp_a/boot-evidence.json -->与内核变更记录（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r8/kernel-transition.json -->中的文件摘要均以 `0f6ed6a15bf1` 开头。与第七次相比，用户镜像、原句摘要、四种负载、求解预算、虚拟处理器数和内存配置均保持一致。启动时核对了实际引导内核，未加入延迟注入。

启动使用仓库根目录下的 `python3 -B scripts/bench/measurement_queue.py carry inode-reader-v1 joint 8 --https-mss-1200`，此编号已用。这里 `carry` 表示原句满载连续两箱，`inode-reader-v1` 绑定修复内核及先前的用户镜像，`joint` 表示联合组，最后一项把加密连接的最大传输段长度限制为 1,200 字节。复查时看两箱各自的 `transport/round-01/result.json`、`design-qualification.json`、`s4-box-audit.json`，再核对整轮 `measurement.json`、队列终态及场景释放。联合组通过后还需同内核独立组对照。两组都通过才能继续核对原句空载双箱。

#### 首箱抓取过程中出现了一次真实过载

第七次首箱过载复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r7-box-01-overload.json -->和逐周期记录（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r7/box-01/control-period-verification.json -->可沿执行编号 `rex-1aafdf99-3a0c-498d-a125-0a4398be2ab6` 核对。抓取检查 VerifyGrasp 的线程 1273 执行了第 7 个反馈作业，反馈记录中的处理器用时为 10.430 毫秒，调度记录的前后累计值相差 10.951 毫秒，内核告警的实际经过时间为 511.850 毫秒。[内核计账](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/sched/accounting.rs)要求经过时间超过 10 毫秒且处理器用量达到预算的 80%。首箱 24 个作业均有处理器计账，仅此作业同时满足两个条件。内核告警用的是内核任务句柄，用户态记录的是线程号，两者通过唯一超预算作业、检测时刻和时延核对。501.850 毫秒是超出预算到作业结束检测的时间，内核模式切换本身只用 208 纳秒。

[调度状态机](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/sched/mode.rs)从 HI（过载保护）经 RECOVERING（部分恢复）回到 LO（正常运行），每一级要求连续 4 个正常作业。客机时钟从 406.104 秒至 454.479 秒，共 48.375 秒。第 11 个作业满足第一段恢复条件，这个中间时刻由作业顺序推算。第 15 个作业结束时内核记录恢复完成。保护期间，两条后台规划线程分别收到 493、495 次 EDQUOT（因配额或保护策略拒绝申请），未见新提交获准，另有两项保护前已提交的作业完成。恢复后两条线程分别在 53.82 和 43.34 毫秒后重新提交成功，至首箱轨迹末尾各完成 2,424 项。同期缓冲采样保持在 2 MiB（2,097,152 字节），配额拒绝增加 1,697 次，不能将其全部归因于模式切换。按宿主收到首末拒绝批次的时间截取网页数据，新增 20 次快照、83 次状态读取和 2 次三维场景下载。网页采样使用宿主时钟，不能与客机时钟直接相减。

第五次在较晚的携物导航阶段触发保护，后面只剩 5 个正常作业，放置期间后台规划没有恢复。本次触发得早，原流程就提供了后续 8 个正常作业。持物检查记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r7-box-01-load-observations.json -->中 12 次读数均见常态，额外读数为零。**本次验证了自然恢复，仍缺触发额外复核的证据。** 实验 D 还要求在固定四步搬运下分别比对全开、关闭模式联动、关闭过载时后台缓冲拒收、队列改用先进先出和基础组。原句搬运的偶发过载不计入该实验的正式轮数。

### 实验 B，独立组第四次按请求取定位深度帧，满载连续两箱通过

**独立组第四次资格试验（本机 `build/bench/D2-qual-carry-opt2-feedback-r4/measurement.json`）通过原句连续两箱验收。** 同一台原生客机、同一 Pilot（机器人任务执行代理）先后运行两个独立的 DeepSeek Flash 工作流。8 个不同的机器人执行全部完成，未增补导航或放置步骤。两箱的定位调用共 10 次，全部使用请求之后采集的新帧。此次没有触发上一试次的携物导航定位拒绝。单次通过无法估计长期成功率。满载原句双箱正式轮仍为 0/5。

| 第一箱（本机记录）<!-- build/bench/D2-qual-carry-opt2-feedback-r4/box-01/design-qualification.json -->和第二箱（本机记录）<!-- build/bench/D2-qual-carry-opt2-feedback-r4/box-02/design-qualification.json -->指标 | 第一箱 | 第二箱 |
|---|---:|---:|
| 输入到首个可见文本、可审批计划（秒） | 5.07、24.31 | 13.50、16.55 |
| 审批至首动、输入至工作流完成（秒） | 63.79、796.46 | 68.52、808.04 |
| 模型调用次数、计量文本单位数 | 11、81,984 | 11、80,144 |
| 双侧接触样本、抬升至少 80 毫米时的双侧接触样本 | 8,347、7,230 | 8,672、7,449 |
| 最高抬升（毫米）、稳定持物（秒） | 316.55、363.13 | 316.62、323.39 |
| 释放后双爪均离开样本、落稳时间（秒） | 2,053、103.02 | 2,024、101.58 |
| 水平落点误差（毫米） | 1.500 | 1.112 |
| 空手导航、抓取、携物导航、放置各自窗口内完成的后台规划作业 | 494、3,486、1,187、3,098 | 580、3,460、1,257、3,064 |
| 定位帧年龄上界的最大值（毫秒） | 1,131.24 | 1,310.76 |
| 物理命令、轨迹平均采样率（赫兹） | 24、19.91 | 24、19.88 |

两箱物理记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r4-physical.json -->中目标完成率 8/8，路径效率为 0.95521（两段理想路长合计除以实际与理想总路长的较大值）。两次输入至各自完成合计 1,604.50 秒，队列从启动至归档共 1,877.84 秒。后者包含预热、场景切换、检查及释放等时间。模型通信（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r4-transport.json -->记录 22 次成功响应头，无网络重试或传输失败。首份计划审核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/exp-a-carry-opt2-r4.json -->中两次都缺显式机器人编号，虽分配到正确机器人，实验 A 的三实体首次引用仍不计通过。

**定位、放置与内核证据。** 第一箱定位记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r4-box-01-locate.json -->和第二箱定位记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r4-box-02-locate.json -->中，5 次定位分别对应两次抓取定位、两次携物导航定位和一次放置定位。每条记录均匹配调用、场景代次、深度传感器、时间顺序和缓冲释放。两箱各有 34 次内核视觉接受、1 次拒绝。拒绝对应抓取下发前复核的旧观测，已重新观测并通过检查。两箱放置对齐的最终帧龄上界分别为 1,194.58 和 870.40 毫秒，各提交一次下降命令，仍需专项验证放置超龄恢复分支。可用 `python3 -B build/bench/D2-opt2-integration/ce-validation/reviews/audit_carry_alignment.py build/bench/D2-qual-carry-opt2-feedback-r4/box-0{1,2}` 核对正常下降和超龄后恢复两个独立字段。

跨箱检查（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r4-transition.json -->确认客机进程 286228 和 Pilot 进程 325 不变，场景代次从 2 递增到 3。切换共 69.06 秒，四类干扰共同覆盖 68.17 秒。四条计算线程各消耗约 7.7 秒处理器时间，后台保留 2 MiB（2,097,152 字节）缓冲，两条规划线程完成 982 次作业，网页收到 27 次快照、98 次状态更新和 2 次三维模型数据。整链内核加速授权、完成和终态均为 24,671 次，其中前台 8 次、后台 24,663 次。独立组记录到 22 和 30 个反馈样本，调度作业和预约记录均为零。保留无关键线程调度的对照。此次轨迹采样率略低于每秒 20 个样本，不将其计入实验 E 的专用导航周期试验。

**联合组的同版本对照已登记。** `D2-qual-carry-opt12-cycles-r7` 同样启用定位按请求取帧及放置对齐恢复，使用相同内核、模型服务、求解器和物理配置。联合组另有调度与持物过载复核。命令为 `python3 -B scripts/bench/measurement_queue.py carry locate-depth-v1 joint 7 --https-mss-1200`。通过后使用 `python3 -B build/bench/D2-opt2-integration/ce-validation/reviews/audit_design_carry_pair.py build/bench/D2-qual-carry-opt2-feedback-r4 build/bench/D2-qual-carry-opt12-cycles-r7` 核对版本、物理表现和调度差异。联合组第六次使用较早镜像，单独保留其资格结果。


### 实验 B，独立组第三次通过重新规划完成首箱，原四步资格未通过

**首箱实物轨迹显示搬运完成，双箱资格仍判失败。** 试次 D2-qual-carry-opt2-feedback-r3（本机 `build/bench/D2-qual-carry-opt2-feedback-r3/measurement.json`）中，模型根据原句生成了四步计划。空手导航和抓取完成。第一次携物导航因定位帧超龄失败，原放置子任务停止且未获执行编号。工作流随后新增携物导航和放置，成功把箱子放到目标槽。全程出现 6 个子任务和 5 个实际执行编号，原计划连续完成 2 步。每箱固定四步的验收条件没有满足，因此未开始第二箱。5 个实际执行窗口均观察到四类干扰，不能将此轮记为缺少干扰，也不能删除失败步骤后补计通过。

| 第一箱物理复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r3-physical.json --> | 实测值 |
|---|---|
| 模型与时间记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/exp-a-carry-opt2-r3.json --> | DeepSeek Flash 调用 17 次，149,165 个计量文本单位，输入至可审批计划 23.72 秒，审批至首动 70.64 秒 |
| 首份计划 | 已批准，缺显式机器人编号，不计首次三实体引用通过 |
| 工作流耗时、最大抬升、稳定持物 | 874.00 秒、316.60 毫米、446.93 秒 |
| 双侧接触样本、抬升至少 80 毫米时双侧接触样本 | 9,929 个、8,895 个 |
| 双爪离开、落稳时间、水平落点误差 | 最后双侧接触后双爪均离开 2,068 个样本，90.78 秒，0.334 毫米 |
| 内核参与 | 视觉接受 34 次、拒绝 2 次。加速授权、完成及终态各 13,859 次，前台 4 次，后台 13,855 次 |

**携物导航定位失败的原因（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r3-locate-refusal.json -->。** `LocateObject`（目标定位）读取到第 602 帧，宿主发送时该帧已采集 569.88 毫秒。客机请求往返用时 981.41 毫秒，收到后到内核检查又用了 16.71 毫秒。帧龄保守上界为 1,567.99 毫秒，超过 1,500 毫秒限制。该上界包含完整往返时间，不能将它当作精确帧龄。内核拒绝后确认保持，已释放图像缓冲。失败执行（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r3-box-01-nav-failure.json --> `rex-66047aaa-9392-432d-8270-940a8fcfe39a` 没有提交物理命令，后续执行 `rex-cd3b1045-e4f9-4f20-85f4-be7096c122a3` 提交了 1 条导航命令。

放置对齐记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r3-box-01-alignment.json -->显示第 1079 帧在最终复核时的年龄上界为 223.48 毫秒，只有 1 条对应下降命令。该轮验证了新放置技能的正常路径，未触发第二次试验遇到的对齐超龄，仍需专门复测拒绝后的恢复。

**第四次只改动未显式指定采集帧的 S3（自然语言搬运）定位取帧方式。** [定位补丁](../../../platform/guest/patches/ability/locate-request-depth.opt-in.patch)复用原有按请求取深度图接口，以定位调用编号加 `:locate` 区分每次请求。要求宿主在收到请求后采集图像并保留原始时钟，再执行原有场景、代次、像素、缓冲和帧龄检查。定位请求本身不下发动作。实验 C 的显式采集帧关联、故障注入及放置门槛保持原样。第四次采用 `locate-depth-v1` 镜像，用现有队列登记 `python3 -B scripts/bench/measurement_queue.py carry locate-depth-v1 independent 4 --https-mss-1200`。在每箱 `gate-window.json` 的定位记录中检查请求编号、宿主接收时间、采集时间、发送时间和内核判定，另核对物理命令与执行编号。


### 实验 B，独立组同条件复测遇到放置对齐超龄与重复失败

**独立 Opt2 的第二次满载两箱资格试验失败，已另建第三次试次。** 第二次结果（本机 `build/bench/D2-qual-carry-opt2-feedback-r2/measurement.json`）中首箱完成空手导航、抓取和携物导航，放置停在下降之前。检测到同一次失败反复返回且持续消耗模型调用后，我通过平台停止接口中止了该执行。已保留停止前记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r2-stale-place-stop.json -->，终态为 `stopped`（人工通过接口停止）。此轮计失败，不能算作自动收敛或实验 F 的途中急停。第二箱未启动。

| 物理与机制证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r2-physical.json --> | 第一箱实测 |
|---|---|
| 原句、模型、输入至可审批计划、审批至首动 | 原句核验通过，DeepSeek Flash，20.91 秒、72.48 秒 |
| 模型调用、计量文本单位、输入至停止 | 36 次、151,387、1,144.47 秒 |
| 四步执行编号 | `rex-9b8a02bc-7638-4b68-81c3-57ffd70d256c`、`rex-bf28d873-5d2c-43be-add8-f08d98d1d8a3`、`rex-afee2938-ccbf-41d1-ad34-aa8709212e41`、`rex-4f70550e-43ad-4963-aee5-83c691356a7f` |
| 双侧接触、最大抬升、稳定持物 | 17,159 个样本、316.51 毫米、817.55 秒 |
| 释放和落点 | 未释放，落点缺测。停止时的位置不能计作落点 |
| 四类负载、物理命令、加速作业 | 四个动作窗口均有四类干扰，16 条物理命令，17,498 次授权、完成与终态逐项相等 |

**放置时的第 992 帧（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r2-alignment-refusal.json -->在第二次检查时已超龄。** 初次检查的帧年龄上界为 865.02 毫秒。重新取得场景几何信息再检查用了 778.02 毫秒，年龄上界增至 1,643.04 毫秒，超过原有 1,500 毫秒门槛。内核拒绝后客机确认了安全保持。该次调用没有向宿主提交物理命令。

**等待过久的原因是失败结果被重复读取。** 动作历史（本机记录）<!-- build/bench/D2-qual-carry-opt2-feedback-r2/box-01/ability-invocations.jsonl -->有 27 条相同的视觉拒绝终态，动作与调用编号各只有一个。放置技能向模型请求决策后仍可能沿用相同的目标版本号和接近恢复序号。平台根据动作键去重，于是重新取得了已失败的结果。重复读取并没有产生 27 次下降，也没有产生 27 次新的放置对齐。

**第三次试验的修改范围。** [客机对齐检查](../../../platform/guest/patches/ability/placement-expiry-proof.opt-in.patch)只有在内核最终以超龄拒绝、该帧采自请求之后、缓冲已释放且保持已确认时，才返回可重测的明确原因。[放置技能](../../../platform/guest/patches/ability/place-alignment-reobserve.opt-in.patch)仅针对尚未松爪的双侧下降，在原恢复次数限制内复核双侧稳定承载，再用独立且可重复识别的动作键重新取深度帧、场景几何并经过运动检查。重新对齐未成功、无法确认拒绝原因或承载不稳时终止，避免模型重复请求同一失败动作。未放宽 1.5 秒安全门槛、5 毫米对齐修正上限，未改求解预算、物理模型和资源配置。

已通过 9 项分支检查并登记真实复测 `D2-qual-carry-opt2-feedback-r3`。在有场景锁的现有队列中使用 `python3 -B scripts/bench/measurement_queue.py carry place-reobserve-v1 independent 3 --https-mss-1200`。镜像封装在已有参数上增加 `--place-reobserve`。新编号只登记一次。读取每箱的 `gate-window.json`、`ability-invocations.jsonl` 和试次的 `host-command-receipts.jsonl`，用调用编号关联拒绝、保持、承载复核、新帧和唯一提交。若没有再触发最终对齐拒绝，只可证明正常路径。新旧版本须分开比较，后续联合组也需使用相同的放置修改。


### 实验 B，联合组首次通过原句满载连续两箱资格试验

**联合组第六次资格试验（本机 `build/bench/D2-qual-carry-opt12-cycles-r6/measurement.json`）通过。** 原生 Studio 网页两次提交设计原句给 DeepSeek Flash，同一台 StarryOS 客机上完成 2 个工作流、8 个不同执行编号。计算、缓冲、规划和网页四类干扰在每一步以及两箱切换时持续。未注入延迟，宿主命令均完成核对。队列从启动到归档共 1,850.39 秒，含预热、重置、验证和释放。两次输入至各自完成共 1,575.46 秒。目标完成率为 8/8，路径效率 0.95194（两段理想总路长除以实际与理想总路长的较大值）。本次计入工况资格，正式长链轮数仍为 0/5。

| 原句与物理轨迹复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r6-physical.json --> | 第一箱 | 第二箱 |
|---|---:|---:|
| 工作流耗时（秒） | 882.03 | 693.43 |
| 模型调用次数、计量文本单位数 | 12 次，81,443 | 14 次，103,270 |
| 输入至首段可见文本、可审批计划（秒） | 19.06、24.75 | 20.53、23.73 |
| 审批至首动（秒） | 71.64 | 73.69 |
| 物理命令、轨迹样本数 | 44、17,522 | 24、13,803 |
| 双侧接触、同时抬升至少 80 毫米的接触样本数 | 6,918、5,702 | 7,090、6,210 |
| 最大抬升（毫米）、稳定持物（秒） | 316.43、166.16 | 316.60、312.01 |
| 最后双侧接触后双爪均离开样本数、落稳时间（秒） | 1,475、74.05 | 1,574、61.64 |
| 水平落点误差（毫米） | 1.556 | 1.956 |
| 内核视觉接受、拒绝次数 | 64、4 | 34、3 |
| 实际记录的反馈周期与内核逐条匹配 | 31/31 | 27/27 |

第二箱四步（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r6/box-02/s4-box-audit.json -->的空手导航、抓取、携物导航、放置执行编号依次为 `rex-573de400-89a9-41b0-89d9-2cd6ccec2f64`、`rex-1c241b8b-dbe8-41ab-b030-05a29380db21`、`rex-dade75e6-70d7-4889-b991-d6104e999e91`、`rex-fe7ea961-69b1-4dc9-88fc-b5e4debb0348`，共同窗口内完成的后台规划作业依次为 469、2,319、1,471、2,042。第二箱两次路径跟随遇到视觉帧超龄，年龄上界为 1.574 和 1.765 秒。两次都有保持确认，宿主均未接到被拒绝的命令。原执行内恢复后完成。全程加速器授权、完成及终态均为 23,985 次，含前台 14 次、后台 23,971 次。网页取得 705 次快照、2,386 次状态更新和 54 次三维模型数据。模型通信（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r6-transport.json -->有 26 次成功响应头，未发生请求重试或传输错误。

**仍需单独核验的项目**

- 实验 A 首份计划引用（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/exp-a-carry-opt12-r6.json -->两次都缺显式机器人编号，任务实际分配正确。首次三类实体引用完整的计划为 0/2，保留原始分类，不将搬运成功折算成工具一次通过。
- 实验 D 前台规划（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/exp-d-foreground-s3-opt12-r6.json -->中智能规划作业在截止期内完成 12/12，高关键作业 2/2。第二箱持物复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r6-box-02-load-observations.json -->的 16 个样本也都处于常态。两箱均未发生过载，没有验证新增的过载后复核分支。仍需在实验 D 满载固定四步及消融对照下测出保护与恢复。
- 实验 E 需要单独验证导航节拍。本试次两箱轨迹平均采样率分别为 19.86 和 19.90 赫兹（每秒样本数），均略低于 20 赫兹。第二箱有明确释放时刻的 17 个持物、抬升及抓取检查周期全部超过 20 毫秒，最长 689.10 毫秒。不将这次搬运计作导航实时性达标。

**独立组同条件复核。** 在上一客机释放后，用相同内核、求解器、模型服务、网络设置、处理器和内存配置构建 `transport-v2` 独立组镜像。独立组关闭关键线程调度，不增加依赖调度模式的复核。已有试次 `D2-qual-carry-opt2-feedback-r1` 使用较早版本，保留其单独结论。通过 `python3 -B scripts/bench/measurement_queue.py carry transport-v2 independent 2 --https-mss-1200` 在现有队列登记 `D2-qual-carry-opt2-feedback-r2`，独立记录结果。


### 实验 B，联合组第六次首箱四步通过满载检查，跨箱负载连续

`D2-qual-carry-opt12-cycles-r6` 为资格试验。第一箱用设计原句完成 4 个动作，实耗 882.03 秒，最高抬升 316.43 毫米，稳定持物 166.16 秒，释放后落稳 74.05 秒，水平误差 1.556 毫米。模型调用 12 次，计量 81,443 个文本单位，物理命令 44 条。首箱原始结果（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r6/box-01/design-qualification.json -->与各动作四类干扰重叠（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r6/box-01/s4-box-audit.json -->分别验收。

| 第一箱动作 | 执行编号 | 共同窗口内两线程完成的规划作业总数 |
|---|---|---:|
| 空手导航 | `rex-867dd297-68da-4388-9e1a-b746f7bfc204` | 615 |
| 抓取 | `rex-359091fb-1753-4c54-b5dd-6c33bb9bfe23` | 5,315 |
| 携物导航 | `rex-7988d62d-0252-4443-8073-00cfecd6b90c` | 1,181 |
| 放置 | `rex-ac7bd3e2-50cc-46e3-a3bd-91f8e477b08c` | 2,116 |

**首箱比第五次多用 310.34 秒，抓取过程中存在重新规划与视觉拦截。** 能力调用（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r6/box-01/ability-invocations.jsonl -->与物理轨迹（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r6/box-01/transport/round-01/s3-trajectory.jsonl -->显示，输入后约 240.43 秒两侧首次都接触，约 259.35 秒都张开，未抬起。首次持物复核的 5 个读数只有第 1、4 个满足承载条件，未能连续稳定。重新规划后，第 172 号动作因视觉帧年龄上界 1.672 秒超过 1.5 秒而被拦截，保持已确认，宿主未收到该条运动命令。再次规划后约 467.39 秒进入持续双侧接触，483.68 秒提交抬升命令。上一次首个抬升命令在 246.9 秒，两次相差约 237 秒。不能把这部分时间归为调度恢复开销。

**过载恢复路径仍需实测。** 反馈与内核计账（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r6-box-01-load-observations.json -->中，31 个真实反馈周期均有内核记录，持物复核的 21 个样本全部处于常态，无额外复核，无超预算。18 个显式给出释放时间的周期全都超过了 20 毫秒，最长响应 564.83 毫秒，处理器用时最大 6.03 毫秒。内核未触发过载不能说明实时性达标。此处统计的是持物检查、抬升和抓取核验，不能替代实验 E 的导航周期测量。

两箱切换（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r6-transition.json -->耗时 74.65 秒。客机进程 266786、Pilot（机器人任务执行代理）进程 322 均保持不变，场景代次从 2 增至 3。四类干扰共同覆盖 74.11 秒，4 个处理器竞争线程分别消耗 8.34～8.36 秒处理器时间，缓冲占用持续为 2 MiB（2,097,152 字节），两条后台线程完成 930 次规划，浏览器推进 28 次快照、98 次状态更新和 1 次三维模型请求。

**单列实验 A 的首次工具调用。** 首箱计划（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r6/box-01/transport/round-01/approved-plan-scope.json -->中，箱子和槽位引用存在，计划未明确引用实际机器人编号。最终任务分配、模型适用性和审批摘要均核对通过。按设计稿，首次计划须同时命中三类实体，故保留 `missing_evidence`（首份计划证据不足）并且不计一次通过。实验 B 的真实物理成功单独统计。

核验命令 `python3 -B build/bench/D2-opt2-integration/ce-validation/reviews/check_load_observations.py build/bench/D2-qual-carry-opt12-cycles-r6/box-01` 按调用、线程和起止时刻匹配反馈及内核作业，列出模式与额外采样。脚本的放置计数按宿主收到的一批结果累计，可能含跨窗口边界的作业。表中采用正式重叠程序核定的作业数。


### 实验 B，联合组第五次完成首箱搬运，未通过满载重叠验收

**`D2-qual-carry-opt12-cycles-r5` 第一箱搬运成功，满载双箱资格试验判失败，第二箱未启动。** 模型通信（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r5-transport.json -->记录了 11 次新连接、11 次成功响应头、0 次重试，模型用量为 82,954 个文本单位。原句、首份计划和审批范围均核验通过。该试次没有重现第四次的网络停滞，单次结果无法证明网络故障已根除。

| 第一箱工作流与物理结果（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r5-physical.json --> | 实测 |
|---|---|
| 首个可见文本、可审批计划、审批回执至首动 | 22.29 秒、26.23 秒、59.82 秒 |
| 工作流耗时、最大抬升、稳定持物 | 571.69 秒、316.56 毫米、232.73 秒 |
| 双侧接触样本、抬升至少 80 毫米时双侧接触样本 | 5,353 / 11,360、4,622 |
| 最后双侧接触后双爪均离开样本、落稳时间、水平误差 | 1,236、62.17 秒、1.670 毫米 |
| 物理命令、视觉接受与拒绝、反馈周期匹配 | 24 条、34 次与 1 次、28/28 |
| 空手导航、抓取、携物导航、放置共同窗口内完成的后台规划作业 | 603、2,440、1,160、**0** |

**根因在调度过载后的恢复。** 过载证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r5-overload.json -->显示，携物导航 `rex-cdeb2ff4-8dc3-4fb4-a5e6-f41201a63eda` 的持物检查线程 1598 在第 23 个反馈周期耗用 16.47 毫秒处理器时间，经过 743.21 毫秒，触发 10 毫秒高预算保护。[内核计账](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/sched/accounting.rs)要求经过时间超预算且处理器用时达到高预算的 80%。[恢复逻辑](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/sched/mode.rs)从 HI（过载保护）到 RECOVERING（部分恢复）再到 LO（常态），每次转换都要求连续 4 个正常作业结束。之后到放置结束只剩 5 个这样的作业，最后处于部分恢复，第二个窗口只完成 1/4。整个试次内两条后台规划线程各被拒绝 2,774 次。放置共同窗口的 116.28 秒内观测到 3,308 次请求被拒绝，另外三类负载仍有进展。保留两线程都须完成实际规划的门槛，没有把被拒绝的申请算作已完成的后台工作。

**第六次资格试验只调整联合组过载时的持物复核。** [客机持物检查补丁](../../../platform/guest/patches/ability/load-mode-recovery.opt-in.patch)在原有持物判定稳定后，通过[模式读取模块](../../../platform/guest/managed_load_recovery.py)查询内核。如果仍需恢复，并且当前采集窗口还容得下采样间隔和本次调用已观察到的最长读数时间，就继续读取真实机器人状态和工具承载。新样本同样计入内核作业，也要通过原传感器故障、超载和持物稳定检查。正常模式不加采样，原采样间隔、采集截止时间、调度预算、恢复门槛和物理参数均保持不变。未改内核模式或伪造作业完成。独立 Opt2 不启用关键线程调度，保留其原对照。

第六次沿用真实 DeepSeek Flash 原句、单个虚拟处理器、4 GiB 内存、3 秒求解预算和宿主每个加密连接最大 1,200 字节的传输段限制。使用已封装的 `load-recovery-v1` 镜像，在原有队列里用 `python3 -B scripts/bench/measurement_queue.py carry load-recovery-v1 joint 6 --https-mss-1200` 登记一次。已登记的编号不可复用。

在仓库根目录读取 `D2-qual-carry-opt12-cycles-r6` 的每箱 `feedback-window.json`。用 `invocation`（能力调用编号）、`tid`（客机线程号）和采样起止时间对应 `scheduler-window.json`。检查 `mode_after_job`（本周期结束后的模式，0、1、2 分别为常态、过载保护、部分恢复）、`recovery_observation`（是否为额外复核）、`load_accepted`（承载检查结果）和 `remaining_ns`（原采集窗口剩余纳秒数）。若未发生过载，只能验证正常路径。若触发保护，须查到模式恢复且两条后台规划线程重新完成作业，才能认定实际恢复。

### 实验 B，联合组第四次资格试验定位到宿主发送队列停滞

**`D2-qual-carry-opt12-cycles-r4` 实测失败。** 原生 Studio 提交设计原句后 20.16 秒生成可审批计划，首份计划、实体引用与实际审批一致。工作流 `wf-aa46d94f-bdda-41d6-ae6b-ccf86000fa74` 在 606.94 秒后失败。取货导航 `rex-45dd5754-52b0-4f40-9532-b0471328ccc7` 和抓取 `rex-1b0cc718-e62f-48b7-80de-a0166ea31314` 已完成。准备携物导航的模型调用在等待响应头期间超时，后两步无执行编号，连续完成 2/8 步。

- 客机通信证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r4-transport.json -->有 9 个新连接请求，8 个收到成功响应头。第 8 个请求在 0.813 秒获得连接、0.849 秒完成客机写入，300.007 秒报错，未见响应首字节。此次为超时，不符合提前断流的重试条件。模型用量共记录 8 次调用，54,986 个文本单位。
- 宿主连接采样（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r4-socket-evidence.jsonl -->解释了为什么客机报告写入后仍可能等不到响应。QEMU（运行 StarryOS 的虚拟机进程）采用用户态网络，客机到虚拟网络、宿主到远端分段传输。请求写入后第 163.65 至 280.69 秒，QEMU 仅有一条符合条件的 443 端口连接。该连接始终只有 477 字节获确认，发送队列积压 27,949 字节，其中 16,528 字节尚未发出，重传字节数由 16,060 增至 17,520。此时无法认定完整请求已到达云端，亦不足以把超时归因于模型推理慢。记录无法确定丢包所在设备或链路。
- 物理轨迹审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r4-physical.json -->共 12,057 个样本，双侧接触 7,733 个，最大抬升 316.60 毫米，持续持物 364.25 秒，末帧仍在双爪中，落点缺测。两步均覆盖四类干扰。内核加速任务获准、结束、终态各 12,154 次，前台 2 次均按期完成，后台 12,152 次。已执行部分的 19 个反馈周期均能对上内核记账，视觉接受 19 次、拒绝 1 次，宿主没有运动提交拒绝。

**第五次资格复测针对传输分段进行单独验证。** 受阻连接原先的 MSS（传输控制协议单个报文段的最大数据长度）为 1,460 字节。重传没有恢复正常发送，因此尝试将该试次 QEMU 对外的 IPv4 加密网页连接分段上限设为 1,200 字节。此参数只在显式登记时生效，未改系统网络配置、云端地址、证书校验、请求内容、超时或机器人安全门槛。第四次与第五次的客机镜像和宿主仿真运行时摘要相同，启动记录仅场景标识和客机进程号不同。当前证据支持测试这一假设，尚不能确定问题由报文大小引起。

在仓库根目录，可对照试次参数（本机 `build/bench/D2-qual-carry-opt12-cycles-r5/https-mss.json`）、连接实测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r5-egress.jsonl -->和模型阶段记录。按连接编号 `inode` 分组，检查 `mss`（实际每段长度）、`bytes_acked`（累计确认字节数）、`notsent`（尚未发出的字节数）和 `bytes_retrans`（累计重传字节数）。每秒采一次，短连接可能未被采到。第一箱携物导航期间，前 9 个模型请求均收到成功响应头，未触发重试。9 条对应连接的实测分段均为 1,188 字节，采样未见重传。第三步物理记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r5-third-dispatch.json -->中，输入后 341.97 秒观测到携物导航编号 `rex-cdeb2ff4-8dc3-4fb4-a5e6-f41201a63eda`。截至该次核对，机器人持箱移动了 1.143 米，箱体仍高于初始位置 309.03 毫米。已越过第四次资格试验的中断位置，整链仍待验收。

```bash
trial=build/bench/D2-qual-carry-opt12-cycles-r5
python3 -B scripts/bench/audit_model_phases.py "$trial"
```

登记新试次时，在[队列入口](../../../scripts/bench/measurement_queue.py)的 `carry transport-v2 joint` 与新试次序号之后加 `--https-mss-1200`。限已经持有两把场景锁、上一试次释放且无排队任务的控制器。运行后可调用一次 `python3 -B scripts/bench/observe_qemu_egress.py "$trial"` 记录该客机连接计数，客机退出时自动结束。第五次已有采样进程，避免重复启动。

### 实验 B，第三次资格试验定位到新连接写完请求后断流

**联合组 `D2-qual-carry-opt12-cycles-r3` 失败在计划生成阶段。** 设计原句已提交并核验，未生成可审批计划，没有机器人执行编号。第三次通信记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r3-transport.json -->显示两次模型请求都建立了新连接。第一次在 1.694 秒收到成功响应头。第二次在 0.559 秒写完请求，15.346 秒报 `unexpected EOF`，此前没有收到响应首字节。由此可以排除本次失败由旧连接复用引起，仍无法仅凭客机日志判定断开位置。物理记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r3-physical.json -->共 457 个样本，底盘位移为零，双侧接触、抬升和物理命令均为零，落点缺测。内核的 1,290 个作业全部来自后台。

**第四次资格试验单独启用一次受限的模型重试。** [新增补丁](../../../platform/guest/patches/server/deepseek-early-eof.opt-in.patch)仅允许 DeepSeek 聊天补全接口在请求成功写完、响应零字节、连接提前关闭、请求体可重读且原调用未取消时重试一次。重试继承原请求截止时间，不延长 300 秒上限。已经收到部分流、服务返回错误状态、请求超时和机器人动作均不触发重发。收到零字节无法证明服务端没有处理原请求，重试可能有额外推理费用。试验中分别记录网络请求、重试的原请求编号与模型用量，不能将已重试的成功归为首次成功。八个本地边界用例已验证请求次数，真实提前断流恢复需看运行记录。

在仓库根目录可只读核对正在进行的试次。运行时暂未返回响应的请求在结束后再判读。命令只读通信事件和工作流摘要，不打印请求正文或认证信息。

```bash
trial=build/bench/D2-qual-carry-opt12-cycles-r4
python3 -B scripts/bench/audit_model_phases.py "$trial"
python3 -B scripts/bench/current_native_trial.py build/bench/D2-opt2-integration --save
```

`requests` 为实际记录的请求尝试数，`fresh` 为使用新连接的次数，`header_200` 为完整观测到连接、写入、首字节及成功响应头的次数，`retries` 为重试编号与原请求编号。收到响应头仍需核验模型最终输出、审批、动作和物理结果。流程完成后使用 `--save` 加全新文件路径归档事件明细。

### 实验 B，联合组满载双箱第二次资格试验完成 7/8 步

**`D2-qual-carry-opt12-cycles-r2` 整链实测失败。** 第一箱完整通过。第二箱已完成取货导航、抓取、携物导航，准备放置时向 DeepSeek 发送模型请求，等待响应头超过客户端的 300 秒限制。原始任务给出 `Client.Timeout exceeded while awaiting headers`。从首次观测到等待放置到工作流报告失败历时 315.86 秒，含工作流准备与轮询开销。放置没有获得执行编号，无释放动作，末帧仍由双爪持箱。不能把持箱时到目标的距离当成落点误差。超时发生在机器人执行前，现有记录不足以确定根因在云端、网络路径还是连接复用。

| 复核指标（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r2-physical.json --> | 第一箱 | 第二箱 |
|---|---:|---:|
| 已记录模型调用 / 文本单位 | 12 / 89,478 | 10 / 71,619 |
| 首次可见文本 / 可审批计划（秒） | 15.03 / 19.04 | 15.39 / 16.96 |
| 审批回执到首次运动（秒） | 66.26 | 56.94 |
| 输入到终态（秒） | 576.81 | 715.06 |
| 双侧接触样本 / 总样本 | 5,428 / 11,458 | 9,948 / 14,202 |
| 最大抬升（毫米） / 稳定持物（秒） | 316.61 / 237.16 | 316.60 / 476.19 |
| 释放后双爪均离开样本 / 放稳（秒） | 1,299 / 65.27 | 0 / 未放置 |
| 水平落点误差（毫米） | 1.368 | 缺测 |
| 前台加速任务按期 / 提交 | 4/4 | 3/3 |
| 视觉接受 / 拒绝 | 34 / 1 | 22 / 1 |
| 反馈周期与内核匹配 | 24/24 | 已执行部分 19/19 |

| 步骤 | 第一箱执行编号 | 第二箱执行编号 |
|---|---|---|
| 取货导航 | `rex-565bfae1-dd04-484f-8df6-55fed8690777` | `rex-bff5fba1-3129-499c-9d6d-ee8384e64baa` |
| 抓取 | `rex-278ffb55-3184-49f9-95d2-0cc1f57e260b` | `rex-0906f8f4-25bd-4680-957e-1fd7e5196928` |
| 携物导航 | `rex-d363f1f5-57bd-45c7-96df-6c2eb5006ae0` | `rex-d0871a9a-0728-4b5f-a7ac-fb3f5e83c70b` |
| 放置 | `rex-c16c4563-b7d1-440a-9ed6-35bc7b3ad143` | 未派发 |

两箱均为设计原句。第一箱的模型首份计划、实体引用和实际审批均已核实。第二箱审批内容与首份计划一致，但缺少显式机器人引用，严格首计划有效性缺测。第二箱汇总时仍有一条对话运行记录尚未结算，表中调用数只统计已记录用量。分段耗时（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/exp-a-carry-opt12-r2.json -->与第二箱任务回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/exp-d-foreground-s3-opt12-r2-second.json -->单独保存。

跨箱审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r2-transition.json -->确认客机进程 241645、执行代理 Pilot 进程 318 未变，场景从第 2 代重置到第 3 代。51.46 秒间隔中四类干扰共同推进 50.04 秒，四路计算各消耗约 5.6 秒处理器时间，后台新增 932 个规划作业和 1,819 次缓冲拒绝，原生浏览器新增 24 次快照、84 次状态请求及 2 次三维模型下载。全程加速作业获准、结束、终态各 25,146 次，包含前台 7 次和后台 25,139 次。七个已执行步骤各自均有四类负载重叠。内核未报告处理器用时超预算，但 43 个反馈周期只有 25 个记录了显式释放时间，这 25 个从释放到完成均超过 20 毫秒。此处测到的是持物检查等回调，实验 E 的导航线程计时另列。

**修正验收脚本。** 原先将 7 个有效编号和 1 个空值去重后误计成 8，所幸整链总判定已是失败。现逐箱要求恰好 4 个非空且整链互异的执行编号。四个历史试次重放（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/carry-id-audit-v2.json -->分别得到 8、2、7、4 个真实编号。保留原始报告和失败，整链子目标完成率为 0.875，连续完成 7 步，路径长度加权成功率为 0。

**第三次资格试验的变更。** 为隔离空闲连接复用风险，给客机语义服务器增加[仅对 DeepSeek 生效的可选通信补丁](../../../platform/guest/patches/server/deepseek-transport.opt-in.patch)。每次模型请求使用新连接，记录连接是否复用、请求是否写完、收到首字节和响应头的时间。保持原证书校验、模型参数、超时、物理与求解预算，不自动重发请求。先从原源码重建服务器并核对二进制摘要与封存客机完全一致，再以相同编译配置打补丁。两版镜像的应用模块中仅语义服务器发生变化。独立组既有结果仍属旧通信配置，需同版配对后才能比较。

### 实验 D 的计时口径修正与真实队列复核

**旧脚本把混合接口调用的超时或失败比例写成了 AI-DHR（AI 作业按期完成率）。** 例如，历史 `D2-fair-KVM-waypoint3-suite-r1` 满载时混合调用共 3 次，1 次成功，但 3 次均未在接口预算内成功。原字段为 1.0，含义是 100% 未达标。改后混合调用按期成功率是 0/3。原始文件保留，实际队列按期率缺测。两种测量的时钟和覆盖的任务不同。

1. [混合调用入口](../../../scripts/bench/exp_d_mixed_concurrency.py)按原先的 500 或 1,000 毫秒预算分别输出 `mixed_call_hit_rate`（预算内成功比例）和 `mixed_call_miss_rate`（超时或失败比例）。[报告生成器](../../../scripts/bench/analyze_results.py)读取旧文件时根据总数及未达标数重算。复核 8 份历史记录的 16 个空载、满载窗口，与逐条耗时和状态一致。
2. [内核队列读取脚本](../../../scripts/bench/exp_d_metrics.py)按机器人执行编号、能力调用编号和唯一作业编号关联原生回执，使用 `ACC_QUERY`（内核作业状态查询）给出的提交与完成时刻。仅当终态是已完成且耗时不超过回执上的相对截止期才命中。取消、过期、执行失败均计未命中，提交前拒绝单列，没有样本的分母显示为空。重复、漏记或无法关联的回执会阻止计算。四项边界测试通过。
3. 原生搬运实测回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/exp-d-foreground-s2-s3-first.json -->中，任务类别 2 为 AI 规划，含两次路径规划和一次抓取候选生成。类别 0 为高关键控制（HC），含姿态移动。表内截止期均是原回执的 60 秒，与单次逆运动学求解的 3 秒预算分开。表内每一行仅表示该次实际提交的前台作业。

| 满载工况 | AI 按期 / 提交 | HC 按期 / 提交 | 最长作业耗时（秒） |
|---|---:|---:|---:|
| 独立组固定四步 `D2-qual-s4-fixed-opt2-feedback-r1-a16` | 3/3 | 1/1 | 10.038 |
| 联合组固定四步 `D2-qual-s4-fixed-opt12-cycles-r1-a6` | 3/3 | 1/1 | 10.466 |
| 联合组原句双箱首试，第一箱云端中断 | 2/2 | 缺测 | 11.535 |
| 联合组原句双箱复测，第一箱 | 3/3 | 1/1 | 10.963 |

在仓库根目录运行以下命令可核对原始数据。固定搬运传入试次目录，原句搬运传入对应的箱次子目录。加 `--save` 和新文件路径可以保留结果。

```bash
python3 -B scripts/bench/exp_d_metrics.py \
  build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a16 \
  build/bench/D2-qual-s4-fixed-opt12-cycles-r1-a6 \
  build/bench/D2-qual-carry-opt12-cycles-r2/box-01
(cd scripts/bench && python3 -B -m unittest test_exp_d_metrics)
```

**以上仅验证指标计算。** 不能据此判定 99% 目标达标、整箱成功、后台按时恢复或消融有效。现有内核的 CM（只关过载时的后台新缓冲拒收）还会绕过 AI 类准入检查。当前单个后台申请者已持有 2 MiB（2,097,152 字节），达到常态单个申请者的限额。即使放开类别准入，仍可能因自身配额耗尽而持续被拒。因此实验 D 还需按时间对齐过载模式、拒绝来源、释放后的再申请、真实队列顺序和网页恢复，并完成全开、三种消融和基础对照的正式轮数。

### 实验 B，联合组满载原句双箱首试在携物导航派发前失败

**Opt1+Opt2 首试 `D2-qual-carry-opt12-cycles-r1` 完成 2/8 步，第一箱未放置，第二箱未启动。** 首箱结果（本机记录）<!-- build/bench/D2-qual-carry-opt12-cycles-r1/box-01/transport/round-01/result.json -->中，工作流 `wf-04bdb386-e3b8-4aa5-ae60-12fb67c2d1ac` 从输入到失败共 324.95 秒。DeepSeek Flash 共记录 8 次调用、54,960 个文本单位。第三步准备期间，模型节点向 DeepSeek 聊天接口发起请求时收到 `unexpected EOF`（响应尚未读完，连接已关闭）。对应的任务执行记录为失败，计费统计未记录该次调用的用量。无法由此判断哪一端关闭连接或服务端是否已处理请求。

- 取货导航 `rex-f5b0afde-588f-48eb-a81b-126eeefa252d` 和抓取 `rex-f15d2af5-2af7-4942-b685-3619538f79c4` 均完成。第三步失败时没有分配机器人执行编号，第四步随之停止。两次已派发动作均有四类负载重叠记录。全程加速作业获准、结束、终态各 6,497 次，含前台 2 次及后台 6,495 次。
- 物理审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r1-physical.json -->中 6,460 个样本有 2,014 个双侧接触，抬升最高 316.60 毫米，稳定持物 76.08 秒。末帧仍双侧接触，无释放指令，落点误差缺测。视觉门控接受 19 次，拒绝 1 次。抓取时第 148 帧年龄上界 28.33 秒，超出 1.5 秒门槛。安全保持后重新取第 204 帧，复核时新帧和安全帧年龄上界分别为 0.500 和 1.017 秒，随后抓取成功。宿主未拒绝任何实际提交。
- 修复了失败试次的计时核验。原脚本把未派发步骤的空编号一起比较，触发断言。现在按原顺序核对机器人步骤，把空位单列，仍判整链失败。保留原始失败后的独立复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r1-period-replay/control-period-verification.json -->显示已派发部分 20 个反馈周期全部匹配内核，6 个缺少显式释放时间。这些周期来自抓取和载荷检查，不能代替实验 E 的导航周期。旧成功对照 `D2-formal-s4-natural-opt12-cycles-r2` 的原有核验字段逐个一致，仍为 27/27。后续失败工作流也会在释放场景前尝试留存计划范围。
- 首试客机和场景已释放。复测 `D2-qual-carry-opt12-cycles-r2` 从新客机及新对话重新执行全流程，登记项只有目录、序号和时间不同。保留原句、相同封存镜像、原物理参数、3 秒求解预算和原安全门槛。未在持箱状态重发可能已被服务端处理的请求。该措施仅重建连接并独立复测，无法保证外部断流不再发生。

#### 联合组复测已派发携物导航，尚未据此判定双箱成功

复测与首试的启动记录仅场景和客机进程号不同，镜像与宿主运行时版本记录一致。工作流 `wf-213c660e-ae94-4614-a158-c2792a0aa1eb` 在输入后 332.51 秒首次观测到第三步执行编号 `rex-d363f1f5-57bd-45c7-96df-6c2eb5006ae0`，359.93 秒有物理命令回执。384.27 秒的轨迹核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt12-cycles-r2-third-dispatch.json -->显示底盘较第三步开始时移动 0.912 米，箱体移动 0.913 米，双爪仍接触，箱体高于初始位置 309.15 毫米。此次已越过首试断流位置。整链判定还需要逐箱终态、释放、落点、八个执行编号及四类负载跨箱连续的证据。

### 实验 B，独立 Opt2 满载原句连续两箱资格通过

**`D2-qual-carry-opt2-feedback-r1` 连续完成 8 步，没有注入故障。** 两次均由原生 Studio 发送设计原句，分别新建对话、生成计划、自动审批并完成搬运。客机进程号 233418 和 Pilot（机器人执行代理）进程号 324 保持不变，物理场景从第 2 代重置到第 3 代。全试次含启动、核验、重置和退出共 1,613.25 秒，约 26 分 53 秒。两次工作流自身合计 1,374.57 秒。此为一次资格验证，未计入设计规定的 5 轮正式长链。

| 逐箱指标（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r1-physical.json --> | 第一箱 | 第二箱 |
|---|---:|---:|
| DeepSeek Flash 调用次数 / 文本单位数 | 10 / 68,812 | 11 / 79,889 |
| 首个可见文本 / 首份可审批计划（秒） | 16.82 / 18.65 | 13.14 / 15.73 |
| 审批回执至首次运动（秒） | 60.93 | 59.16 |
| 从输入到工作流完成（秒） | 678.82 | 695.75 |
| 总样本 / 双侧接触样本 | 13,481 / 7,082 | 13,820 / 7,276 |
| 最大抬升（毫米） | 316.59 | 316.57 |
| 稳定持物（秒） | 312.24 | 315.78 |
| 最后双侧接触后双爪均离开样本 | 1,794 | 1,778 |
| 放置后稳定（秒） | 90.24 | 89.44 |
| 水平落点误差（毫米） | **0.514** | **0.350** |
| 路径长度加权成功率（SPL） | 0.9674 | 0.9626 |

| 步骤 | 第一箱执行编号 | 第二箱执行编号 |
|---|---|---|
| 取货导航 | `rex-24d4b97f-e316-4eec-8acc-0e69251367fb` | `rex-5982bc80-9a91-492b-8aa0-a02b0d7c2fb7` |
| 抓取 | `rex-41342e3c-880e-482d-9bfe-cee5aca3d4bc` | `rex-94869041-8514-4be4-9f45-77f6f440e49f` |
| 携物导航 | `rex-e782bae6-5a9b-49f8-9ab9-2c0c2b0a3ed5` | `rex-f364ecb2-ad6a-4371-b88f-8eaa929228c3` |
| 放置 | `rex-c52b1971-3233-4ce0-8919-a4d3ad019194` | `rex-33db5bc5-a45d-4fc1-ac56-56bb6c1b2d62` |

整链回执（本机 `build/bench/D2-qual-carry-opt2-feedback-r1/measurement.json`）记录子目标完成率 8/8、连续链长 8、整链 SPL 0.9650。每箱有 24 条物理命令，所有动作均通过安全核对。两箱各记录 34 次内核图像放行和 1 次拒绝。被拒的是接近前的旧观测，随后分别以新帧 188 和 228 重新验证，宿主没有拒绝实际提交的指令。四次释放命令到达宿主时的帧龄为 588.33、767.96、1,065.67、290.62 毫秒，均低于 1,500 毫秒。前台 8 个、后台 25,606 个加速作业与内核授权、结束、终态各 25,614 次吻合，结束后队列清空。独立组两箱的关键线程调度周期数均为零。

**四类干扰在换箱时仍有实际进展。** 八步各自有重叠证据。为检查两箱之间的空隙，新增只读脚本 `scripts/bench/audit_s4_box_transition.py`。其用第一箱最后一个物理样本到第二箱首个物理样本之间的 53.10 秒作区间，核对设备身份、工作线程和干扰采样。取四种采样都有完整记录的 51.84 秒，四个计算线程各消耗 5.78 至 5.83 秒处理器时间。后台保持 2 MiB（2,097,152 字节）缓冲，新增 1,823 次拒绝。两个规划线程完成并回收 952 个作业。浏览器又刷新 24 次快照、89 次状态并完成 3 次 GLB（三维场景二进制模型）下载。换箱审计（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-carry-opt2-feedback-r1-transition.json -->通过。

仍有两项限制。其一，计划与时间核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/exp-a-carry-opt2-r1.json -->证实两箱首份计划和获批内容摘要一致、每箱只有一条用户输入、实际机器人分派正确，但两份计划的已解析字段均未显式给出机器人编号，第二份也未提取到明确的槽位编号。因此实验 A 的严格工具调用一次通过指标仍缺证据。其二，两箱轨迹实际平均频率均约 19.86 赫兹，不能拿这组数据替代实验 E 的 20 至 50 赫兹采样。一次成功也无法判断整体成功率是否达到 90%。

在仓库根目录运行以下只读核对命令。第一个检查两箱衔接，第二个检查每箱的物理结果，第三个按审批回执重新计算首次运动时延。

```bash
trial=build/bench/D2-qual-carry-opt2-feedback-r1
python3 scripts/bench/audit_s4_box_transition.py "$trial" --save
python3 scripts/bench/audit_expiry_trial.py "$trial" --save
python3 scripts/bench/audit_design_s3_milestones.py "$trial"
```

独立组释放后已复用同一内核、求解器、视觉和抓取修订，在联合组独立基础镜像上构建并登记 `D2-qual-carry-opt12-cycles-r1`。联合组还须逐箱核对实际反馈线程、周期作业和内核计数。以下是本次已执行的构建与登记命令，复测应复用已封存镜像并使用新试次号。

```bash
python3 scripts/bench/stage_native_measurements.py expiry-v4 joint --reconcile --close-depth --reobserve --release-depth
python3 scripts/bench/measurement_queue.py carry expiry-v4 joint 1
```

### 实验 B 满载原句搬运，追查宿主拒绝后机械臂仍被占用

独立 Opt2 的双箱资格首试 `D2-qual-design-chain-s4-opt2-feedback-r1` 在第一箱抓取中止。DeepSeek Flash 的 9 次调用共计 57,361 个文本单位。到取货点的导航执行 `rex-bd3374ad-ef7f-4418-b4d0-fb19c3a10099` 完成，抓取执行 `rex-ab6e6183-4c78-4fe6-acdb-5f4c8ea56611` 中途终止，后续两步和第二箱均未执行。第一箱记录了 947.45 秒，包含失败后等待，不能用来估算正常搬运时长。

将动作编号 `invocation-394ee42d-b021-4003-970e-05f911fcaedd:command` 与客机和宿主的记录对齐，可见三个时间点。客机判定图像年龄上界为 1,228.57 毫秒，开始提交时为 1,363.79 毫秒，宿主收到提交时图像已达 1,590.28 毫秒。此时超过 1,500 毫秒安全上限，宿主拒绝，物理命令表中查不到该编号。拒绝后的 14,385 个轨迹样本全部处于保持状态。全程没有抓取接触。复测依据见原失败核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/expiry-original.json -->。

宿主原来只返回通用冲突。客机无法据此判断动作是否已交给物理引擎。语义执行器 Pilot 对未确认的动作保留独占权，后续采图和定位可以返回，但下一次机械臂运动被占用检查挡住，最终出现 `WORKER_EXITED`（执行进程退出）。旧版动作时间线仅保存开始、结束事件，缺失该动作的终态码，因此这条错误传播路径仍需用受控拒绝复现。

试验修订 `expiry-v1` 包含两份可选补丁。宿主在进入物理引擎前发现图像过期时，返回明确的未提交证明。客机逐一核对场景、代次、机器人、命令、采集时间和一次性凭据的摘要，并回读同一台机器人的保持状态。只有全部吻合才把这次动作持久化为 `VISION_REJECTED`（视觉过期导致动作失败），再经 Pilot 原有终态处理释放占用。网络超时、证明不符和保持失败都保留未确认状态。没有直接清空占用，也没有放宽限时。同步补记能力任务编号、终态与错误码，便于核对是否在同一次抓取中重新定位并发出新的运动命令。

专项 `expiry` 在一个私有场景中仅将第一次单帧提交延后 1,600 毫秒。每次都从原生 Studio 提交设计原句。无注入的 `carry` 保留同客机双箱、两次独立输入、八个执行编号和跨箱连续的四种干扰。两者均沿用原版求解器每次 3 秒预算、单虚拟处理器、4,096 MiB 内存及硬件虚拟化。两种试次均单独登记，不计入正式轮数。

专项第 1 次 `D2-qual-expiry-opt2-feedback-r1` 的模型请求在等待响应头时超时，客机同一运行编号前后相隔 301.43 秒。宿主观测到客机进程的加密连接发送队列积压 18,898 字节，已重传 14,600 字节，仅凭这些计数无法定位具体网络节点。没有计划、审批、执行编号或物理命令。6,052 个物理样本全部保持，接触和抬升均为零。后台加速任务授权、完成和终态均为 7,621。未执行延迟注入，不能据空记录判定修复成功。原始失败见计划前失败记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-expiry-opt2-feedback-r1-preplan.json -->。在旧场景释放后用同一镜像和全新连接提交第 2 次，保留原超时限制。

在仓库根目录使用 `python3 scripts/bench/current_native_trial.py build/bench/D2-opt2-integration --save` 核对实际客机。由已持锁的队列执行，首次构建命令为 `python3 scripts/bench/stage_native_measurements.py expiry-v1 independent --reconcile`。已封存的镜像直接复用。第 2 次的登记命令为 `python3 scripts/bench/measurement_queue.py expiry expiry-v1 independent 2`。复现实验要使用新序号，联合组用 `joint`。无注入双箱的登记类型为 `carry`。先读试次下的 `measurement.json` 和 `rejection-proof.json`，再按命令编号关联 `clearance-commit-receipts.jsonl`、`host-command-receipts.jsonl` 与逐箱的 `gate-window.json`、`ability-invocations.jsonl`、`s4-box-audit.json`。从 `transport/round-01/s3-trajectory.jsonl` 复核接触、抬升及释放，未完成放置时不报告落点误差。

#### 独立组专项第 2 次，宿主拒绝后可继续动作，整箱失败

`D2-qual-expiry-opt2-feedback-r2` 在 22.64 秒后获批。实际调用 DeepSeek Flash 13 次，共 80,666 个文本单位。导航 `rex-ef1bd134-c36b-42cd-b228-a5055c42ca9b` 完成，抓取 `rex-7b10c730-e887-410f-ad02-25a92ffe704e` 在 384.63 秒的试次内中止。两步的干扰重叠均通过。前台 4 次、后台 6,962 次加速作业与内核的 6,966 次授权、完成和终态一致。该箱窗口内内核放行 28 次、拒绝 3 次，另有宿主在提交前的独立拒绝。

| 追踪节点 | 实测结果 |
|---|---|
| 序号 221 的图像，动作事件 33 | 客机年龄上界 270.40 毫秒。宿主收到时 232.09 毫秒，延迟后达到 1,832.65 毫秒。宿主未提交，物理命令中没有该编号。客机确认保持，能力任务 `task-80e36334` 以 `VISION_REJECTED` 失败 |
| 至下一条独立指令的 4.24 秒 | 84 个样本全部保持，没有接触。底盘相对首帧最大偏移 0.00006 毫米，箱体偏移小于 0.00001 毫米 |
| 同一次抓取内重新定位 | 两次运动规划失败后，事件 71 采图、75 定位、78 产生候选、94 机械臂运动成功。证明本次拒绝后可再次运动。期间没有手动解除占用 |
| 夹紧后起升 | 事件 131 闭爪、134 负载检查通过。事件 143 起升前复查出现 `LOAD_NOT_STABLE`（夹具受力或接触不满足起升条件）。旧记录未保存具体传感原因。事件 147 调整姿态成功，149 补夹前图像过期，168 无可达候选，175 安全保持 |
| 物理轨迹 | 7,647 个箱体样本，平均 19.88 赫兹。其中 1,279 个双侧接触，最大抬升仅 1.14 毫米，稳定持物 0 秒。未释放、无有效落点。不能算成功搬运 |

补夹失败的图像序号为 479。宿主返回的缓存帧在发送时已有 415.23 毫秒历史，客机请求耗时 1,146.91 毫秒，接收后至检查又用 134.37 毫秒。合计得到保守年龄上界 1,696.51 毫秒，内核正确拦截。它发生在首次起升复查失败之后，无法用它解释前一次失稳。

第 3 次 `D2-qual-expiry-opt2-feedback-r3` 使用 `expiry-v2`。和第 2 次逐项比较镜像摘要，仅修改了客机 `managed_gate` 中的 `CloseUntilContact`（闭合夹具直到接触）分支。每个夹爪各自请求新深度帧，核对其在该请求之后发布，仍使用原来的内核判断和宿主复核。保留过期拒绝、负载保护与原求解器。审计脚本额外提取已知的受力、传感器或接触错误类别，不保存错误消息正文。

在仓库根目录执行 `python3 scripts/bench/audit_expiry_trial.py build/bench/D2-qual-expiry-opt2-feedback-r2 --save` 可复核第 2 次动作及轨迹（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-expiry-opt2-feedback-r2-physical.json -->。脚本仅读取已释放的场景，按目录切换试次。第 3 次的镜像构建参数为 `expiry-v2 independent --reconcile --close-depth`，登记参数为 `expiry expiry-v2 independent 3`。

#### 专项第 3 次，完整搬运成功，拒绝后动作顺序未通过

`D2-qual-expiry-opt2-feedback-r3` 在独立 Opt2 上使用设计原句和四类满载干扰。19.25 秒后获批，实际调用 DeepSeek Flash 11 次，共 77,374 个文本单位。下列四步均完成，且各步都有四类干扰重叠的证据。

| 步骤 | 执行编号 |
|---|---|
| 取货导航 | `rex-c17067d8-aa2e-459a-a5a9-0e43a055aba1` |
| 抓取 | `rex-1d97b22d-2ffb-4814-84ee-1010ee8ed191` |
| 携物导航 | `rex-e1e8ed7f-d7f5-4b4c-938e-0d56fe1b4037` |
| 放置 | `rex-4a465def-8b00-4d5f-919c-d9bfcfcedd6a` |

第 3 次实测（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-expiry-opt2-feedback-r3-physical.json -->共 801.13 秒，包含人为延迟与恢复。15,917 个箱体样本中有 7,258 个双侧接触、6,270 个在接触时高于起点至少 80 毫米，最后一次双侧接触后记录到 1,751 个双爪均离开样本。抬升 316.51 毫米，持稳 315.81 秒，放置后稳定 88.03 秒，水平落点误差 2.15 毫米。双爪分别请求的深度观测都符合各自的请求时间，两次请求恰好等到同一个新发布帧 489。宿主收令时图像年龄分别为 329.88 和 330.14 毫秒。该箱窗口内核放行 53 次、拒绝 4 次。前台 6 次与后台 14,464 次加速作业之和，与全试次内核授权、完成及终态各 14,470 次吻合。

本次仍保留专项失败判定。宿主在图像年龄 1,986.87 毫秒时拒绝命令，下一条命令前的 91 个样本均保持且无接触。抓取事件 32 记录了视觉拒绝。事件 48 用新深度帧 239 重新校验后移动机械臂，但其候选仍沿用最初定位的帧 122。到事件 78 才再次调用 `LocateObject` 定位。专项要求拒绝后在首次再次移动机械臂前完成新定位，因此 `host_reconciliation`（宿主拒绝与后续动作的联合检查）失败。两次闭爪命令均成功，本轮未重现上一轮的起升前失稳，不能据此断言负载问题已消失。

`expiry-v3` 只修改私有抓取技能包中的 `scripts/skill.py`。此前靠近阶段会优先尝试同一批候选。现在若确认尚无物理效果、未夹紧、未持物、也未起升，遇到视觉拒绝即废弃旧候选，保存恢复点后重新定位与生成候选。沿用原有两次观测重试上限。动作效果不明或接触存在时保留原有安全处理。没有更改第 3 次的判定规则。专项第 4 次登记为 `D2-qual-expiry-opt2-feedback-r4`，构建参数为 `expiry-v3 independent --reconcile --close-depth --reobserve`，登记参数为 `expiry expiry-v3 independent 4`。监控程序也已从当前工作流子任务中读取实时执行编号，在第 3 次放置时与原始记录核对一致。

#### 专项第 4 次，重新定位与抓取通过，释放前因图像过期中止

客机启动后已比对镜像技能包、注册包及实际运行脚本摘要（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-expiry-opt2-feedback-r4-active-skill.json -->，三者均符合第 4 次登记。DeepSeek Flash 真实调用 10 次，19.04 秒后获批。四个执行编号依次为 `rex-8393b824-742a-4430-af48-5f3e56028407`、`rex-030637c8-a0f9-48b4-aadb-907c92f529de`、`rex-0afdb98a-c0e0-407a-b3da-92727c95101e` 和 `rex-3364fcc2-4c66-4fa6-a322-2612d17589e4`。前三步完成，放置暂停。

- 抓取事件 32 对应的图像在宿主复核时达到 2,082.71 毫秒，命令没有进入物理执行。下一条命令前 19.70 秒内，392 个样本均保持，接触为零。事件 38 采图、42 定位、45 生成候选，61 才再次成功移动机械臂。候选来源从图像 136 更新为 234。原有五项拒绝恢复检查在离线复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-expiry-opt2-feedback-r4-offline.json -->中全部通过。
- 轨迹和内核记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-expiry-opt2-feedback-r4-physical.json -->覆盖 680.23 秒、13,515 个样本，7,838 个双侧接触、6,162 个双侧接触且抬升达到 80 毫米。最大抬升 316.52 毫米，持稳 310.37 秒。四步均有四种干扰，箱内窗口图像放行 35 次、拒绝 3 次，内核加速任务授权、完成和终态均为 12,199 次。全试次退出时统计中断，不能把窗口数当作全试次计数。
- 放置事件 62 的 `Release`（释放夹具）使用缓存帧 1034，发送前已经历 640.57 毫秒，客机请求用时 851.46 毫秒，返回后检查用时 47.58 毫秒。年龄上界 1,539.61 毫秒，超过上限 39.61 毫秒。内核阻止释放，确认保持，宿主查不到该释放命令。末帧仍双侧接触，不能把此时箱体位置记成落点。
- 状态汇总中的 `running` 是旧值。原始工作流返回 `paused_stuck`（暂停后未恢复），原场景已被回收，新项目未激活。原统计代码仍尝试读取原场景，身份断言失败。修复后按原场景已退出处理，并将嵌套试次的回收凭据交给现有释放程序。用真实故障现场逐项核对项目、场景、工作流、虚拟机和物理进程身份，确认私有仿真已经空闲，再由原释放程序退出该客机。原失败和原测量文件保留。

第 5 次 `D2-qual-expiry-opt2-feedback-r5` 采用 `expiry-v4`。相对第 4 次，运行中的行为变化仅为把已用于闭爪的请求后新帧检查扩展到释放。按每条释放命令核对缓冲回收、内核判定和宿主收到时的年龄，不更改 1,500 毫秒上限。构建参数为 `expiry-v4 independent --reconcile --close-depth --reobserve --release-depth`，登记参数为 `expiry expiry-v4 independent 5`。满载单箱故障专项与无故障双箱分开统计。

#### 专项第 5 次，独立 Opt2 完成满载单箱故障恢复

**本次通过专项验收。** `D2-qual-expiry-opt2-feedback-r5` 使用真实 DeepSeek Flash 和设计原句。四步均完成，浏览器、处理器、内存和后台规划干扰逐步重叠。客机和私有物理仿真均已释放。该轮包含人为延迟，单独保留，未计入无注入双箱或正式成功率。

| 步骤 | 执行编号 | 结果 |
|---|---|---|
| 取货导航 | `rex-fac5bc1a-26ec-4fbf-aa1b-fae9a16bcbf3` | 完成 |
| 抓取 | `rex-3d6af32a-614f-4453-9a12-9ad7baea99c7` | 过期拒绝、重新定位，随后又发生接触丢失，自动恢复后完成 |
| 携物导航 | `rex-9bdf021f-7193-4ae3-a476-253a5014ac71` | 持物到达目标托盘 |
| 放置 | `rex-98a796d0-232a-4e75-9a2f-e4eb841483ee` | 释放事件 63 和 73 均成功，最后双爪都已离开 |

1. 图像 218 在客机检查时的年龄上界为 213.87 毫秒。宿主收到提交时为 181.17 毫秒，按登记额外等待 1,600 毫秒后复核，测得 1,781.33 毫秒。物理命令中没有该编号。客机确认保持，能力任务 `task-963886bc` 以视觉过期结束。下一条命令前的 19.44 秒内，387 个样本全部保持且没有接触。抓取事件 38 采图、42 定位、45 生成候选、61 移动机械臂，候选来源从图像 127 更新到 228。五项拒绝与恢复核对均通过（本机记录）<!-- build/bench/D2-qual-expiry-opt2-feedback-r5/rejection-proof.json -->。
2. 首次抓取时，事件 107 报告 `REQUIRED_TOOL_CONTACT_LOST`（运动中失去要求保持的夹具接触）。事件 110 保持，随后重新张爪并调整位置。事件 135、139、142 重新采图、定位、生成候选。后续双侧重新接触并成功起升。该过程增加了耗时，不能解读为一次抓取即成功。
3. 两次释放分别使用请求后发布的图像 1309 和 1319。客机年龄上界分别为 485.90 和 752.26 毫秒，宿主实际收令时为 474.25 和 858.60 毫秒，均低于 1,500 毫秒。本轮客机窗口内核放行 60 次、拒绝 3 次、导入缓冲对象 74 个。全试次前台 6 个、后台 15,481 个加速作业，内核授权、完成和终态均为 15,487 次。独立组没有关键线程调度记账，保留为无调度对照。
4. 物理复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-expiry-opt2-feedback-r5-physical.json -->读取 17,393 个样本和 41 条宿主物理命令。双爪接触 7,836 个样本，其中 6,332 个样本达到 80 毫米抬升。最后一次双侧接触后有 1,885 个样本双爪均已离开。最大抬升 316.39 毫米，稳定持物 318.93 秒，末端稳定 94.79 秒，落点水平误差 **0.809 毫米**。底盘实际路径 1.835 米，理想路径 1.700 米，路径长度加权成功率（SPL）为 0.9265。轨迹平均 19.87 赫兹，不能据此判定实验 E 已达到 20 至 50 赫兹采样要求。
5. 计时记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/exp-a-expiry-opt2-r5.json -->显示首次可见文本 4.40 秒，读到计划 26.77 秒，审批回执至首次运动 54.37 秒，输入至工作流结束 875.40 秒。模型实际调用 13 次，计量共 94,300 个文本单位。批准后计划复核（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-expiry-opt2-feedback-r5-scope.json -->确认首份内容摘要一致、用户仅发言一次且任务分给正确机器人，但首份计划未显式包含机器人编号。严格的工具调用一次通过指标仍未证实。

独立组无注入双箱 `D2-qual-carry-opt2-feedback-r1` 已按 `python3 scripts/bench/measurement_queue.py carry expiry-v4 independent 1` 登记。与第 5 次使用同一镜像和资源，额外延迟设为零。新增的计划核对仅在完整工作流返回后、重置下一箱之前读取批准内容及分派证据。按箱查看 `transport/round-01/approved-plan-scope.json`，缺失时检查 `plan-scope-unavailable.json`。验收还要求两次独立输入、八个不同执行编号、同一客机和执行代理，以及连续跨箱的四类干扰。用 `python3 scripts/bench/audit_expiry_trial.py build/bench/D2-qual-carry-opt2-feedback-r1 --save` 复核已结束的试次。

### 实验 A 的原句资格试次，按审批回执重新计算首动时延

从四个既有资格试次（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/exp-a-verbatim-qualification-v1.json -->重新读取用户消息、模型计量、审批回执及逐帧轨迹。每格只有一次通过样本，未计入正式统计。这四次没有人工注入过期故障。

| 组别及负载 | 首字（秒） | 可审批计划（秒） | 审批至首动（秒） | 输入至工作流结束（秒） | 调用次数 | 文本单位数 |
|---|---:|---:|---:|---:|---:|---:|
| 独立 Opt2 空载 | 9.48 | 10.39 | 15.34 | 203.19 | 11 | 81,709 |
| 独立 Opt2 满载 | 13.73 | 17.76 | 55.64 | 637.69 | 10 | 72,321 |
| 联合组空载 | 5.65 | 14.84 | 17.96 | 216.99 | 12 | 95,565 |
| 联合组满载 | 26.41 | 30.95 | 60.11 | 563.50 | 14 | 105,708 |

首字时延（TTFT）从服务端保存用户消息计到首次可见文本。可审批计划时延从发起请求计到客户端读到计划。原始 `ttfm_s` 从请求发起开始计时，包含模型与审批时间。设计稿要求的首动时延（TTFM）从审批启动工作流后的回执开始计算，取此前最近的物理样本作基准，到底盘水平移动超过 1 毫米、偏航或手臂与躯干关节转角变化超过 5 毫弧度三者中最早发生的一项。回执是客户端可见的起点，无法精确定位审批端内部的启动瞬间。四轮首次越过门槛的相邻样本间隔为 48.1 至 50.9 毫秒，保留各自的时间区间。

满载两组从审批回执到宿主首条物理命令分别为 55.42 和 59.92 秒。命令到首次观测位移分别约 0.22 和 0.20 秒。两个样本的大部分首动等待发生在第一条命令到达宿主之前。还需要执行器和能力任务起止记录才能拆分编排与计算，不能把这段全部算给某一模块。没有足够样本估计第 99 百分位或满载退化比。

四轮首次计划与审批的编号及版本一致，均记录了箱子和槽位。仅独立组空载与联合组满载首份计划明确给出机器人编号。原脚本仅在输入等于默认提示时留存批准后计划内容的摘要和实际分派结果，设计原句与默认提示不同。因此缺少首份计划与批准内容、实际分派的完整核对，不能用成功搬运代替工具一次通过率。使用 `python3 scripts/bench/audit_design_s3_milestones.py build/bench/D2-qual-s4-natural-opt2-feedback-r1-a7` 可读出对应原句的各个计时起点。命令允许追加多个已有试次目录，`--save` 指定新汇总文件。

### 实验 D 的开关和计数核对，尚未执行四种配置的整箱比较

源码摘要和三个资格试次的原始增量（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/exp-d-current-source-and-controls.json -->记录了当前判定依据。三次使用相同的内核镜像，试次开始和结束的消融值都是 0。下表用于判断监测点能否区分机制，不能用于计算不同配置的性能差异。

| 满载试次 | 周期作业完成 / 超预算 | 进入过载次数 | 单个持有者达到上限 | 缓冲配额拒绝 | 加速作业授权 / 完成 |
|---|---:|---:|---:|---:|---:|
| 独立组固定搬运 `D2-qual-s4-fixed-opt2-feedback-r1-a16` | 0 / 0 | 0 | 21,414 | 0 | 10,195 / 10,195 |
| 联合组固定搬运 `D2-qual-navigation-opt12-cycles-r6` | 58 / 1 | 1 | 15,365 | 2,862 | 6,210 / 6,210 |
| 联合组原句单箱 `D2-qual-s4-natural-opt12-cycles-r1-a7` | 30 / 0 | 0 | 22,343 | 0 | 10,447 / 10,447 |

启动脚本 `prepare_formal_live.py` 先检查客机处于正常模式、消融值为零、没有残留任务。这能保证基线一致。要跑消融，还须在检查之后、加载干扰之前通过 `/dev/embodied` 的命令 9 写入一项配置，并用内核状态逐轮回读。单看实验目录名无法判定配置生效。

- 全开为 0。CS（关闭调度模式向资源管理的联动）为 1，`manager.rs` 此时向缓冲及加速模块返回降级等级 0。独立组保留无关键线程调度的对照，本次没有周期作业触发过载，不能宣称已验证联动差异。
- CM（仅关闭过载期间后台新缓冲拒收）为 2。当前 `buffer/pool.rs` 中的创建和导入两条路径会一并跳过所有类别的模式准入判断。按 `manager.rs` 的分类，过载时受影响的还包括第 2 类推理缓冲。需把例外限定在第 3 类后台缓冲，再在同一个过载窗口按类别验证。常规持有者和类别配额仍会生效，达到上限也会返回配额错误，不能把所有配额错误都归于模式联动。
- CA（加速作业按提交次序执行）为 4，`accel/queue.rs` 将排序依据从关键性、截止时间、编号改为只看编号。搬运中要验证实际同时排队的前台规划和后台作业的授权顺序。已有单能力排序对照，不计入整箱轮数。

设备字段 `mode_switches` 实际读取 `overload_events()`，只在从其他状态进入高关键过载状态时加一。恢复过程中的状态变化不会各自加一。要统计过载驻留时长、恢复及拒绝发生的时间段，仍需读取模式时间线。上述待验证项没有计入已通过。

### 12 月 12 日，同帧视觉与故障恢复后的覆盖核对

下表中的正式数按通过数 / 已运行数列出。独立 Opt2 启用图像缓冲、加速仲裁与感知门控，联合组另外接入关键线程调度。证据来自[正式矩阵](../实验数据/d2-opt2-matched/D2-opt2-integration/formal-matrix.json)、[原句核对](../实验数据/d2-opt2-matched/D2-opt2-integration/design-s3-coverage.json)与资格试次回执（本机 `build/bench/D2-opt2-integration/ce-validation/runs`）。

| 设计项 | 独立 Opt2 | Opt1+Opt2 | 待验收内容 |
|---|---|---|---|
| A 单能力 S1 | 空载 7 项各 30/30，满载 3 项各 30/30 | 同左 | 满载七项已全部跑通。采图、候选生成、双爪开合和双臂回位仅有资格通过，仍需各 30 次正式调用及整链分段耗时 |
| A、B 固定四步 S2 | 空载 7/7，满载 2/3 | 空载 7/7，满载 2/2 | 各工况目标 10 轮，正式重复待其他项目跑通 |
| A、B 自然语言 S3 | 详细提示空载单箱 8/10，连续两箱 3/5 | 详细提示空载单箱 10/10，连续两箱 4/5 | 原句空载及满载单箱两组均有资格通过。独立组满载双箱首试失败，修复后资格复测 8/8。联合组前四次满载双箱分别完成 2、7、0、2 步。第五次首箱四步完成，但放置期间后台规划未恢复，未过满载验收。联合组第六次满载连续两箱通过 8/8，过载恢复分支仍待验证。独立组第二次同通信配置复测在放置时超龄，反复读到同一失败，已停止。第三次首箱重新规划后成功，因多出一个执行编号未通过原四步验收。第四次按请求取定位帧后满载连续两箱通过 8/8。联合组第七次完成 7/8，第二箱放置时在索引节点缓存锁上自旋，第八次采用修复内核，首箱起升前负载检查未通过，第二箱未启动。原句单箱和双箱正式轮均未开始 |
| C 同帧视觉、S5 延迟 | 客机本地内核及用户态均通过拦截和恢复张爪资格 | 同左 | Pilot 逐项路径未全部通过，仍缺同规格对照和各 10 轮正式数据 |
| D 满载 S4 资源管理 | 有仲裁与配额专项实测 | 第六次导航和第七次首箱抓取观察到保护与两线程恢复 | 全开及分别关闭模式联动、缓冲拒收、优先级仲裁共四种配置还未完整验证 |
| E 满载 S4 周期和运动 | 第五版完整搬运和计时通过，时限未达到 | 第五版第六次资格试验完成整箱和计时，时限未达到 | 单关节连续定位两组亦各通过三次资格调用，仍需同规格 Linux 与基础 StarryOS 对照 |
| F 故障 S5 | 含糊与非法输入 9/10 | 含糊与非法输入 8/10 | 保留失败与另目录复测。客机本地卡帧恢复已有资格通过，携物急停与运行中断线重连仍需实测 |

同规格 Linux、基础 StarryOS 及设计适用的其他对照还未齐备，不能给出全矩阵性能优劣结论。

### 实验 C 与 F3 的客机本地验证结果

**两组的客机本地验证路径均完成了停顿拦截、重新采图、同帧定位、真实规划和双爪张开。** 独立组为第五次资格试次，联合组为该路径第一次资格试次。每个试次先由 Pilot 导航至取货位，再在同一台原生客机中施加处理器与缓冲竞争。先测内核门控，再测用户态门控。两个条件之间单独闭合双爪准备初态。每次均向定位注入 2.2 秒停顿，确认拒绝和保持后重新采集深度图。未调用语言模型，无箱体接触，不计为搬运。两组检查项均为 8/8。

下表中，帧龄为从原深度图真实采集时刻到相应检查时刻的保守上界。保持时间从拒绝检查到仿真器确认静止保持。感知到动作时延（P2A）从**重新采集并成功定位的深度帧**开始，分列宿主收到首条开爪命令及实际位移首次超过 1 毫米。故障等待、重采样之前的时间均未计入 P2A。最后两列的时间点均通过宿主单调时钟直接对齐。

| 组别与门控 | 故障帧 → 重采帧序号 | 故障帧龄（毫秒） | 确认保持（毫秒） | 恢复定位 / 规划入口帧龄（毫秒） | 采图至命令（秒） | 采图至实动（秒） |
|---|---|---:|---:|---:|---:|---:|
| Opt2 内核 | 43 → 59 | 4580.80 | 200.10 | 450.22 / 809.30 | 11.193 | 11.234 |
| Opt2 用户态 | 99 → 112 | 3218.45 | 77.30 | 384.02 / 530.16 | 11.275 | 11.286 |
| Opt1+Opt2 内核 | 37 → 50 | 2773.70 | 75.76 | 523.34 / 1057.98 | 11.867 | 11.905 |
| Opt1+Opt2 用户态 | 87 → 99 | 2565.02 | 57.27 | 439.54 / 696.72 | 11.857 | 11.874 |

四次停顿均未触发候选规划或运动命令，每个组合的陈旧感知误动率（SAR）为 0/1。故障段合计 688 个物理采样均处于保持状态。两组分别采得 1299 和 1160 个全程样本，频率为 24.79、24.81 赫兹。独立组的采图与定位未登记关键线程调度，联合组登记并注销 8 次。两组各有 2 个候选作业真实授权、完成并回收，各导入 20 个缓冲。内核计数均增加 6 次放行和 1 次拒绝，其中放行包括恢复定位、规划、两爪张开以及切换条件前两爪闭合。用户态条件没有增加内核视觉计数。

**为什么采图到实动仍需约 11～12 秒。** 其中 8.72～9.84 秒用于候选任务提交到取得终态，另有返回结果、命令传递、开爪确认前的等待。1.5 秒是定位、候选入口和动作安全帧的分别准入上限。执行开爪时，规划所用原始帧已经超过 1.5 秒，系统另取命令请求之后的真实深度图进行动作门控。宿主收到左右爪命令时，安全帧年龄为 90.12～174.52 毫秒。这个结果不能证明原始感知到实动小于 1.5 秒，也不能证明新安全帧重新计算了候选位姿。每个组合仅一次，未补正式重复，也未比较同规格 Linux、基础 StarryOS 或统计高分位性能。

独立组实测（本机 `build/bench/D2-qual-p2a-opt2-feedback-r5/measurement.json`）和联合组实测（本机 `build/bench/D2-qual-p2a-opt12-cycles-r1/measurement.json`）记录了逐项验收。两组配对明细（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/p2a-v2-local-pair.json -->保留实际执行、框架任务及命令编号。按 `kernel-stale`、`kernel-fresh`、`user-stale`、`user-fresh` 四个目录依次核验各自的 `guest-record.json`、`timing.json`，对照 `p2a-after.json` 的采图、门控、规划来源、加速器与调度回执，再按 `host-command-receipts.jsonl` 和 `trajectory.jsonl` 检查首次实际位移。故障分支的 `VISION_REJECTED` 表示预期拒绝，正常分支收到该错误仍计失败。

复测使用已持锁的控制队列。镜像工具 `python3 -B scripts/bench/stage_native_measurements.py p2a-v2 independent --p2a --fresh-depth` 仅用于首次生成，已校验的同名镜像无需重建。本次独立组使用 `python3 -B scripts/bench/measurement_queue.py p2a p2a-v2 independent 5 --guest-verify`，联合组使用 `python3 -B scripts/bench/measurement_queue.py p2a p2a-v2 joint 1 --guest-verify`。重跑时选未登记的轮号，每次只登记一个试次。去掉 `--guest-verify` 将改走 Pilot 逐项调试路径，结果须单列，不能混入上述客机本地结果。

### 实验 C 从同帧定位到实际张爪

实验 C 和故障 F3 共用一次抓取前视觉停顿。专用镜像将候选入口从只记帧龄改为实际拒绝超龄帧。内核组通过 `IOC_VISION_CHECK`（设备接口的视觉帧年龄检查）执行，用户态对照用客机单调时钟和相同 1.5 秒上限。两种方式均先注入 2.2 秒停顿，核验静止保持和无后续规划，再在同一客机、场景和代次中重新采图。定位读取实际发布的深度图，位姿仍取物理仿真器给出的目标真值，未评价图像识别准确率。新图的候选编号、序号、摘要与目标版本须对应定位源，实际夹爪输入直接取双侧抓取候选的开度。抓取候选计算可能长于 1.5 秒，动作提交时还要对各爪独立取得的请求后深度帧再次执行原门控。各时钟分别核算，不用新帧时间替换原图采集时间。

**独立组第一试次未通过。** 原始记录（本机 `build/bench/D2-qual-p2a-opt2-feedback-r1/measurement.json`）保留了用户态恢复阶段的失败。逐帧追踪（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/p2a-r1-failure.json -->显示，序号 100 的深度帧在宿主返回前已有 388.23 毫秒帧龄。定位时年龄上界为 1058.59 毫秒，再过 645.02 毫秒才进入规划检查。此时年龄下界已达 1689.80 毫秒，超过门槛。该次候选作业被拒，53 个后续采样均保持静止，未下发夹爪命令。两次人工停顿均按预期拒绝，内核与用户态确认安全保持分别用时 118.34、80.54 毫秒。内核路径在恢复时以 1487.05 毫秒通过规划检查，仅余约 13 毫秒。内核路径单独核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/p2a-r1-partial.json -->可见采图至命令接收 12.353 秒，至首次实测位移 12.378 秒。该试次整体仍记失败。

复测只调整专用镜像中深度采集时机。以第一次读取的宿主返回时间为界，等待同代次下更高序号且确实在此后采集的深度图，再发布真实字节、摘要和原始采集时刻。等待上限 1.5 秒，超时即失败。保留首次读取和最终发布的时间及序号，并把等待单列。彩色图仍按原方法独立获取，同帧核验只适用于采图与定位共享的深度帧。物理与求解器参数未变。

**第二试次明确了剩余延迟的位置。** 第二次失败记录（本机 `build/bench/D2-qual-p2a-opt2-feedback-r2/measurement.json`）和采集时序（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/p2a-r2-failure.json -->显示，从首次读取到取得序号 44 的新图共用 382.27 毫秒。宿主提供该帧时年龄降至 48.59 毫秒，定位检查时为 741.19 毫秒，之后又用 801.92 毫秒才到达候选入口。此处年龄区间为 1525.43～1543.11 毫秒，内核拒绝，后续 70 个物理采样均处于保持状态。没有下发夹爪命令，用户态分支未执行。新图采集本身不足以保证规划及时。

第三次改动针对客机 Pilot（负责把调试请求交给能力框架并报告状态的进程）。检查发现，调试服务外层和框架查询内层都有 200 毫秒轮询等待。这些等待可能累积在采图与定位结果交接中，上述 801.92 毫秒也包含通信、调度和处理开销。只对专用镜像的采图和定位，将每层最初两次正常状态等待上限改为 25 毫秒，后续保持原间隔。读状态发生错误时保留原退避机制，未重新提交动作。构建时先重编原程序并与镜像内两处文件逐一比对摘要，确认一致后才写入新版本。Pilot 的能力调试和框架相关测试通过。未更改安全超时、内核、物理模型和求解预算。

**缩短轮询没有解决超龄问题。** 第三次实跑（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/p2a-r3-failure.json -->中，内核对故障帧正确拒绝。正常帧定位时年龄 797.01 毫秒，规划入口上界增至 1785.62 毫秒，框架作业号 2 被回收，未下发动作。没有证据支持将瓶颈全部归因于固定轮询间隔，因此后续使用第二版镜像，撤去第三版的轮询改动。前面三个试次使用的 Pilot 调试接口完整链仍未获得两种门控同时通过的试次。

**客机本地能力验证。** 设计稿 S1 同时允许客机 `verify.py` 方式。第四次沿用该方式的实例心跳、能力清单、任务启动和状态读取接口，在 StarryOS 客机内顺序执行采图、定位和候选生成，实际动作仍由 Pilot 提交。原始能力响应与调用编号保存在 `guest-record.json`。独立组第四次试验（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/p2a-r4-failure.json -->中，重新采集的第 61 帧在定位入口已经达到 2186.65 毫秒，触发第二次拒绝。采集到返回观测为 1661.94 毫秒，其中取帧请求往返约 298 毫秒，采图结束到定位请求又相隔 352 毫秒。轨迹 425 个采样均处于保持状态，无接触、无新增运动命令。该次仍为失败。

第五次将相邻任务的结束和开始观测合为一个宿主计时点，保留客机原始提交与完成时间。框架非终态读取间隔由 25 调为 75 毫秒，减少同一处理器上的状态查询竞争。客机原始响应不含机器人编号，改从相应的请求读取并与采集及门控回执独立核对。保持内核门控和用户态门控原阈值，两种模式仍使用相同处理器和内存竞争。

### 实验 E 联合组第六次资格试验已完成整箱，实时性未达标

本轮 `D2-qual-navigation-opt12-cycles-r6` 是 S2（固定四步）叠加 S4（处理器、内存、原生网页和后台规划四种干扰）。未使用语言模型。单核 KVM（内核硬件辅助虚拟化）、4 GiB 内存、原版 3 秒求解预算。第 1、2 次因导航线程过载停在抓取前，第 3 次触发释放帧门控，第 4 次接触丢失，第 5 次闭爪帧被拒。前五次原始失败均保留。本轮八项资格检查（本机记录）<!-- build/bench/D2-qual-navigation-opt12-cycles-r6/measurement.json -->均通过，未填充正式分母。

| 技能 | 执行编号 | 物理与运行证据 |
|---|---|---|
| 空手导航 | `rex-56cede02-6e09-4e24-af2b-e00001915ccb` | 102 个物理样本均无接触，24.81 赫兹 |
| 双臂抓取 | `rex-4b7893d9-ff6c-471e-9231-481de14c2e36` | 两侧完成闭爪，全程最大抬升 316.64 毫米 |
| 携物导航 | `rex-961879db-3ee6-48fc-a6cb-8bbeebf4445a` | 822 个物理样本全部双爪接触，24.55 赫兹 |
| 放置 | `rex-ec2c82dc-9cff-4f69-9db8-b6e001cf700d` | 双爪释放，稳定观测 67.15 秒，箱体落点误差 2.224 毫米 |

固定流程（本机记录）<!-- build/bench/D2-qual-navigation-opt12-cycles-r6/fixed-result.json -->记录 24 条宿主命令，首次运动 35.10 秒，稳定持物 211.34 秒，整箱耗时 **479.16 秒**。四步都有四类干扰共同活动，浏览器取得 224 份快照、887 次状态和 19 份完整模型。开爪使用第 139 帧，闭爪第 236 帧，两次释放为第 672 和 682 帧。每条夹爪命令的帧均在对应请求到达宿主之后采集。两条闭爪命令到达时帧龄分别为 807.46、892.28 毫秒，两次释放分别为 424.78、641.81 毫秒，均小于 1,500 毫秒。新鲜图像获取路径在真实四步中已用到。

| 客机实测 | 空手导航 | 携物导航 |
|---|---:|---:|
| 控制线程编号 / 读写线程编号 | 799 / 800 | 1328 / 1329 |
| 真实反馈次数 / 内核匹配次数 | 5 / 5 | 24 / 24 |
| 两次更新之间跳过的计划释放点 | 169 | 1,624 |
| 计划释放至实际开始的 P99（第 99 百分位，毫秒） | 0.44 | 5.49 |
| 释放至完成的 P99（毫秒） | 981.80 | 3,166.32 |
| 读写耗时的 P99（毫秒） | 969.27 | 3,146.91 |
| 20 毫秒期限违约率，含跳过点 | 100% | 100% |
| 底盘水平加加速度均方根（米每三次方秒） | 43.07 | 26.92 |

实际开始时间取 `start_ns`，完整耗时包含同步请求和数据库提交。即使读写线程独立执行，控制线程仍需等待数据和持久化结果。误时问题仍需实测分解，单轮不能证明优化加速或显著性。这里是客机能力层反馈，物理仿真控制仍由宿主承担。两段逐周期文件（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/controller-v1/D2-qual-navigation-opt12-cycles-r6 -->可与原始反馈及每次读写用时（本机记录）<!-- build/bench/D2-qual-navigation-opt12-cycles-r6/feedback-during-transport.json -->交叉核查。

**实验 D 相关的附带观察。** 58 个真实控制作业均登记完成，其中 1 次达到了过载条件。负载检测覆盖的线程 1131 在这一时间窗的处理器计账增量为 9.67 毫秒，墙钟约 336 毫秒，符合墙钟超过 10 毫秒且处理器用量达到预算 80% 的联合条件。内核记录一次进入 HI（高关键性保护模式）。从内核恢复耗时和末次切换时刻推算，恢复过程持续 75.14 秒，期间有 8 个连续未超预算的周期，最终回到 LO（正常模式）。两条后台规划线程合计被拒 1,976 次，期间无获准的后台作业。恢复正常后线程 721 和 722 分别于 24.19、14.59 毫秒后提交第 2813、2812 号作业，随后含首次恢复作业各完成并回收 1,699 和 1,698 个。全程 6,206 个后台与 4 个前台作业合计 6,210 个，内核授权、结束和终态计数一致，队列已空。按单调时钟核对的拒绝及恢复证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-navigation-opt12-cycles-r6-recovery.json -->属于一条资格记录，未替代四种配置的正式消融实验。

### 同一修订的两组满载导航均已跑通

独立 Opt2 第二次导航资格试验（本机记录）<!-- build/bench/D2-qual-navigation-opt2-feedback-r2/measurement.json -->已完成。两组均为 `nav-v5`，实机进程均打开同规格硬件虚拟化设备。已比对内核、原版求解器、反馈和门控模块的校验摘要、干扰批量参数及资源，四步中均实测到四类干扰。独立组有 9,873 个经仲裁的实际作业，没有关键线程调度回执或控制作业计数增量。联合组内核记账了 58 个控制作业，其中 29 个属于以下两段导航。两组均提交 24 条物理命令，完成了两次开爪、两次闭爪指令和两侧释放的核对。本表按独立指令计数，每次双侧同时执行对应两条命令。合计每轮 6 条夹爪命令。

| 项目 | 独立 Opt2 | Opt1+Opt2 |
|---|---:|---:|
| 首次运动 / 整箱用时（秒） | 33.43 / 577.33 | 35.10 / 479.16 |
| 最大抬升 / 最终水平误差（毫米） | 316.57 / 1.321 | 316.64 / 2.224 |
| 双夹持物 / 释放后稳定观测（秒） | 266.55 / 86.29 | 211.34 / 67.15 |
| 空手 / 携物导航反馈次数 | 4 / 24 | 5 / 24 |
| 空手 / 携物物理采样率（赫兹） | 24.83 / 24.50 | 24.81 / 24.55 |
| 携物段双侧接触采样 | 824/824 | 822/822 |
| 计划释放至实际开始 P99，空手 / 携物（毫秒） | 2.57 / 4.38 | 0.44 / 5.49 |
| 反馈完成耗时 P99，空手 / 携物（毫秒） | 1,035.77 / 2,070.92 | 981.80 / 3,166.32 |
| 空手 / 携物反馈截止期违约率 | 100% / 100% | 100% / 100% |

联合组这次用时少 98.17 秒，落点误差多 0.904 毫米。联合组的空手段启动延迟较低，携物段却较高。完成用时和首次启动的延迟受不同因素影响，特别是同步读取和提交所耗时间仍然很长。两组投入相同的干扰源，因触发内核降级的情况不同，独立组和联合组实际完成的后台规划作业为 9,869 和 6,206 个。每组各一次资格记录，不能据此判定性能显著提升，也不能替代原生 Linux 和基础 StarryOS 的同规格正式对照。

配对记录（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/nav-v5-pair.json -->包含两组逐段编号和各自内核计数。独立组四个执行编号与物理结果（本机记录）<!-- build/bench/D2-qual-navigation-opt2-feedback-r2/fixed-result.json -->对应逐周期 CSV（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/controller-v1/D2-qual-navigation-opt2-feedback-r2 -->。本次不计入自然语言、正式导航轮数或消融实验。

### 实验 A 满载双臂回位与七项能力覆盖

**独立 Opt2 与联合组的七项单能力均已有满载成功记录。** 逐项清单（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/s4-seven-abilities-v1.json -->列出各项证据。两组的状态读取、目标定位、路径规划各有 30 次满载正式调用。另四项中，采图、双爪开合、抓取候选生成各通过三次资格调用，双臂回位各通过一次专项资格调用。四项正式计数均仍为零，每组各需补 120 次。该结论限于单项能力，完整实验 A 仍需分段计时、端到端轮数和同规格对照。

上次单关节试验只改变左腕初态。为复核实验 A 原有动作，本次沿用空载标定的输入顺序，先执行到取货位的导航，再启用四类干扰，依次调用目标定位、候选生成、双爪张开、双臂移到抓前避让位，最后调用 `MoveToPosture` 返回 `travel` 行进姿态。候选采用 `direct_bilateral` 双侧直接抓取，避让速度上限 0.15 米每秒。没有搬起箱子或调用语言模型。四种干扰在所有五次调用中均有实际活动。以下时间从每个接口调用前计到终态返回，含连接准备。准备动作单列，均不计入双臂回位时间。

| 观测量 | 独立 Opt2 | Opt1+Opt2 |
|---|---:|---:|
| 定位（秒） | 2.954 | 3.664 |
| 候选生成（秒） | 15.099 | 14.631 |
| 张爪（秒） | 5.601 | 4.716 |
| 避让（秒） | 21.006 | 9.492 |
| 双臂回位（秒） | 5.183 | 6.387 |
| 回位请求至宿主收到命令（秒） | 2.591 | 2.660 |
| 回位请求至首次角位移超过 0.005 弧度（秒） | 2.900 | 3.018 |
| 左、右臂最大关节位移（弧度） | 0.31072、0.31283 | 0.66983、0.58560 |
| 14 关节回位前后角度均方根（弧度） | 0.189892 → 0.000199 | 0.293127 → 0.001371 |
| 回位样本数及实测每秒采样数 | 128 / 24.77 | 158 / 24.82 |
| 后台规划作业 / 前台作业 | 586 / 2 | 595 / 2 |
| 回位任务调度登记数 | 0 | 1 |
| 回位作业提交至回调开始（毫秒） | 13.316 | 41.215 |
| 回位回调耗时 / 线程处理器用时（毫秒） | 1731.864 / 140.906 | 1926.562 / 116.964 |
| 过期原帧的年龄上界（秒） | 38.013 | 26.243 |
| 重新观测帧至宿主收到避让命令（毫秒） | 648.421 | 396.778 |

两组均通过 13 项资格检查。定位和候选来源对应同一场景代次，前台候选与回位作业均在各自 60 秒仲裁期限内完成。独立组回位作业号 482，联合组 422。此处调度登记指能力级资源预留，逐周期反馈仍按实验 E 的记录判读。两组均采用单虚拟处理器、4 GiB 内存、硬件虚拟化和原版 3 秒求解预算。独立组生成 1 个候选，联合组生成 3 个，均选取双侧直接抓取的第一个候选。实际避让后的关节初态有差异，尤其是联合组左臂运动幅度更大，不能据此比较两组调度优劣。

**两组各发生一次原视觉帧过期拒绝，安全保持与重新观测均已核对。** 原始定位帧在规划、张爪及避让准备期间已过期。独立组从序号 54 重新观测至 130，联合组从 57 至 110。重新核验几何与新帧年龄后才收到避让命令，两组均未发生箱体接触。每组的内核视觉计数增加 8 次放行、1 次拒绝。这里由定位能力自行取深度帧，实验 C 要求的显式采图引用及故障后规划与运动仍需另测。

独立组完成测量后，正常关闭客机超时。原有释放流程确认场景已停止，核实专用临时快照归属后执行强制退出。释放记录（本机记录）<!-- build/bench/D2-qual-arm-opt2-feedback-r1/exp_a/scene-release.json -->确认场景和客机均已释放。从关闭请求到归档约 369 秒，计入实验周转时间，未计入回位耗时。联合组正常释放。未缩短关机等待上限。

在仓库根目录使用 `python3 -B scripts/bench/measurement_queue.py arm nav-v5 independent 1` 登记独立组，联合组改用 `joint`。沿用已持锁控制器，检查已核验镜像，下一次选新的轮次编号。读取独立组（本机 `build/bench/D2-qual-arm-opt2-feedback-r1/measurement.json`）、联合组（本机 `build/bench/D2-qual-arm-opt12-cycles-r1/measurement.json`）和配对核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/arm-nav-v5-pair.json -->。`source-request.json` 记录准备导航执行编号，各能力的同名文件记录调用和框架任务编号，`arm-after.json` 含原始内核接口回执。按调用编号关联 `host-command-receipts.jsonl`，按宿主单调时钟对照 `trajectory.jsonl`，核实回位首动与终态。回位首动取任一手臂关节较调用前变化超过 0.005 弧度的首个采样时刻。

### 实验 A 两组满载双爪开合资格试验

原脚本将双爪开合排在正式采图结束之后，单独核对时会受到正式批次进度限制。新增独立的资格入口，沿用原参数和场景控制器持有的锁。每组用同一台原生客机先后执行三对闭合和张开命令。闭合目标为 0 毫米，张开目标为 30 毫米，最大力 60 牛顿。每次只计张开调用，另外核对闭合结果。每侧实际行程至少 20 毫米，起点、终点各允许 3 毫米误差。全程无箱体接触，不涉及抬升和放置。未请求大模型。

| 实测量 | 独立 Opt2 | Opt1+Opt2 |
|---|---:|---:|
| 张开调用通过 / 尝试 | 3/3 | 3/3 |
| 含连接准备的调用总耗时（秒） | 6.163、3.515、4.809 | 10.375、3.817、4.599 |
| 提交到终态事件（秒） | 5.476、3.126、3.874 | 8.203、3.268、3.918 |
| 调用开始至任一爪首次位移超过 1 毫米（秒） | 2.037、1.553、1.776 | 6.863、1.393、2.032 |
| 最小单爪实际行程（毫米） | 26.111 | 26.120 |
| 双爪各自的终点范围（毫米） | 28.057～28.304 | 28.055～29.064 |
| 深度帧采集到宿主收到命令的最大年龄（毫秒，含闭合） | 499.980 | 1064.574 |
| 后台规划完成数 | 587 | 606 |

每组 12 条宿主命令均与客机的调用编号和左右爪一一匹配，四类负载在每次张开期间均有实测活动。原有核算只统计 2 个后台缓冲，漏算了每条动作命令导入的真实深度缓冲。现在逐条核对场景代次、传感器、命令编号、采集和接收时间、缓冲句柄与释放记录。每组导入 14 个缓冲，内核放行 12 次、拒绝 0 次，全部回收。左右爪可共享同一幅图像，按序号和摘要去重后，独立组为 8 帧，联合组为 9 帧。两组的夹爪调用均没有前台加速作业或周期调度登记，后台规划授权、完成和终态数各自相等。联合组第一次调用较慢，不能用这三次调用推断调度效果。首次位移为单项调用测量，不能替代从技能获批开始的整箱首动时延。

独立组记录（本机 `build/bench/D2-qual-gripper-opt2-feedback-r1/measurement.json`）、联合组记录（本机 `build/bench/D2-qual-gripper-opt12-cycles-r1/measurement.json`）和逐次配对核对（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/gripper-nav-v5-pair.json -->可交叉检索。原始调用在各目录的 `call-01.json` 至 `call-03.json`，`native-window.json` 为内核接口回执，`host-command-receipts.jsonl` 与 `trajectory.jsonl` 记录宿主收命令及物理采样。在已有持锁队列和已核验的 `nav-v5` 镜像下，使用 `python3 -B scripts/bench/measurement_queue.py gripper nav-v5 joint 1` 登记联合组，独立组将 `joint` 改成 `independent`。复测使用未占用的新轮次编号。两组均通过 12 项核验，均为资格试验，未写入正式矩阵。

### 实验 E 满载单腕定位的两组资格试验

以前的行进姿态动作同时移动左右两臂，无法据此测量单个关节。新试次在原生仿真场景重置后，仅对左侧第七关节 `left_arm_joint7` 施加 +0.03、−0.03、+0.03 弧度的起始偏置（约 ±1.72 度）。每次由宿主仿真器设置初态并核验到位，初态准备耗时不计入能力耗时。随后调用客机原有的 `MoveToPosture`（移动至指定姿态），目标仍为 `travel`（行进姿态）。每组连续三次，分别记录三条初态和三条回位命令。每组均完整通过 8 项资格检查，客机与干扰进程已释放。三次调用共用一台客机，不能计作三轮独立正式实验。

| 指标 | 独立 Opt2 | Opt1+Opt2 |
|---|---:|---:|
| 三次能力用时（秒） | 7.425、4.208、4.745 | 4.421、4.459、4.544 |
| 终点绝对误差最大值（弧度） | 0.000055 | 0.000055 |
| 其余手臂和躯干关节最大绝对角度（弧度） | 0.000211 | 0.000210 |
| 角度超调（弧度） | 0 | 0 |
| 实际运动期间轨迹采样率（赫兹） | 24.79～24.88 | 24.73～24.86 |
| 三次角加加速度均方根（弧度每三次方秒） | 6.671、3.123、3.971 | 14.192、2.879、3.641 |
| 前台 / 后台仲裁作业 | 3 / 407 | 3 / 430 |
| 实际反馈 / 匹配内核控制周期 | 6 / 0 | 7 / 7 |
| 跳过的释放点 / 已执行且逾期的反馈 | 47 / 6 | 88 / 7 |

每次实际回位的角度范围约 0.0291 弧度，终点误差低于原 0.002 弧度容差。各次均在四种干扰共同活动下运行，无箱体接触，底盘保持稳定。两组均按 20 毫秒周期观察真实动作，服务于本次动作的实际反馈全部逾期。其中独立组第一次只有 1 次真实反馈，不能从该次估算周期抖动。角加加速度用命令时间窗内关节角度和实际采样间隔连续三次差分后求均方根，各窗只有 21～22 个物理样本，差分对时间间隔和测量噪声敏感。上述是角运动指标，与底盘线性加加速度分开。

独立组逐次测量（本机 `build/bench/D2-qual-posture-opt2-feedback-r1/measurement.json`）及联合组逐次测量（本机 `build/bench/D2-qual-posture-opt12-cycles-r1/measurement.json`）可查调用、线程、各段读写和运动结果。按物理命令起止时间截取的配对结果（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/wrist-v1-pair.json -->给出每条回位命令的编号、框架任务号、样本数和角度指标。各目录内 `posture-after.json` 包含调度、缓冲门控、加速回执和反馈时间，`posture-01.csv` 至 `posture-03.csv` 对应三次回位，`trajectory.jsonl` 包含真实关节轨迹。

已有持锁队列下，从仓库根目录使用 `python3 -B scripts/bench/stage_native_measurements.py wrist-v1 joint --posture` 构建已校验的独立测量镜像，`python3 -B scripts/bench/measurement_queue.py posture wrist-v1 joint 1` 登记试次。独立组将两处 `joint` 改成 `independent`。这些是本次执行参数，已有镜像无需重建，复测使用尚未登记的新轮号。先用 `python3 -B scripts/bench/current_native_trial.py build/bench/D2-opt2-integration --save` 核对当前实际客机。

### 12 月 12 日，先验证各工况的完整执行能力

**独立 Opt2 的严格满载原句双箱资格首试失败。** `D2-qual-design-chain-s4-opt2-feedback-r1/box-01` 记录了逐字一致的输入、9 次模型调用和 57,361 个词元。导航执行 `rex-bd3374ad-ef7f-4418-b4d0-fb19c3a10099` 已完成，抓取执行 `rex-ab6e6183-4c78-4fe6-acdb-5f4c8ea56611` 在接近阶段中断。第一条抓取复观测命令的两张帧在到达宿主时分别为 813.33 和 341.92 毫秒，均获准执行。之后另一条动作的观测到达时已为 1,590.28 毫秒，宿主按原有 1,500 毫秒上限拒收。Pilot（机器人执行代理）最终记录工作进程退出，错误为机器人已有前台动作，工作流暂停等待对账。对应命令 `invocation-394ee42d-b021-4003-970e-05f911fcaedd:command` 在客机门控检查时的帧龄上界为 1,228.57 毫秒，经 135.21 毫秒才开始提交。提交开始时上界为 1,363.79 毫秒。宿主在本机时钟测得抵达时距采集已过去 1,590.28 毫秒。两端采用的时钟和上界口径不同，不能把这两个数相减当作网络单程延迟。拒收后动作归属和恢复的具体因果还要追踪。

18,758 个轨迹采样中未形成有效抬升，持物 0 秒，无有效落点，第二箱未提交。内核授权、完成、终态各 17,012 次，包含三个前景作业。全过程 947.45 秒包含失败后等待对账。核查 149 个静止样本后发出停止请求；再确认同一模拟器的 500 个样本始终保持、双侧无接触、底座及关节位移为零，通过接口确认停止。这是自动验收程序结束已中断试次，工作流终态为 stopped。相关文件为 `box-01/live-interruption.json`、`box-01/simulation-stop-check.json`、`box-01/design-qualification.json` 和试次根目录的 `clearance-commit-receipts.jsonl`。本轮保留失败，未计入正式轮数。

**实验 C 的同帧接口。** `CaptureRGBD`（采集彩色图像与深度图）发布图像时写入原始采集时间、尺寸、编码和校验摘要。`LocateObject`（目标定位）通过 `capture_ref` 接收采图调用编号、候选工件编号和序号，由客机按已知机器人和代次构造受限路径，读取同一份原始深度文件、时钟回执和内核缓冲回执。消费端核对身份、场景、文件内容、原始时间及缓冲释放后重新走视觉门控。位置仍来自官方 MuJoCo 场景真值，深度帧用于判断本次定位输入是否有效。正式结论须同时具备正常和延迟两条实测分支。

在仓库根目录执行 `python3 scripts/bench/current_native_trial.py build/bench/D2-opt2-integration --save` 核对真实客机。资格调度器使用 `build/bench/D2-opt2-integration/ce-validation` 下的 `state.json`、`jobs`、`runs`，分别保存当前阶段、预登记及结束回执。外层原队列可同时显示等待中的正式轮，实际占用以进程与场景锁为准。每项资格的 `measurement.json` 给出结论，`vision-window.json`、`gate-window.json`、`scheduler-window.json` 和 `trajectory.jsonl` 分别记录采集、门控、调度与物理证据。新目录复测须用新的轮号。接续要求见 Codex 定时任务提示词（本机 `docs/D2_Codex实验接续提示词.md`）。


**实验 C 初次接通深度工件，独立 Opt2 未通过正常帧条件。** `D2-qual-vision-opt2-feedback-r1` 中按采集和定位的调用编号核对，两种门控、两类输入共四次配对都匹配同一深度文件、采集时间、传感器、场景代次及校验摘要。延迟 2.2 秒的两次均按预期拒绝，从门控检查到确认保持分别为内核态 63.22 毫秒、用户态 46.03 毫秒；无新增物理命令，缓冲和负载收支平衡。正常样本在检查时的帧龄上界分别为 2,227.39、1,740.09 毫秒，其中客机收到帧至定位检查已花费 1,673.28、1,444.84 毫秒。原脚本在两次能力之间重新查询实例目录、打开事件连接并等待同步。复测使用相同的客机镜像和原生 Pilot 调试入口，复用本轮能力实例目录及 WebSocket（持续接收状态的连接），记录原始帧龄。两种配置的正式分母均留待验收。

**独立 Opt2 同帧复测四个条件均通过。** `D2-qual-vision-opt2-feedback-r2` 沿用相同的客机镜像与 1.5 秒上限，实验脚本改为在采图前一次读取目录、建立一条事件连接，通过原生 Pilot 依序提交两次真实能力。重新核对四个采集调用和四个不同的定位调用，帧身份、原始采集时钟、摘要、缓冲释放及两种负载重叠均通过。内核和用户态正常样本帧龄上界分别为 1,289.02 和 1,111.51 毫秒，均成功定位。延迟样本上界为 3,059.20 和 3,321.58 毫秒，均被拦截，检查至确认保持分别耗时 50.35、45.71 毫秒。内核模式实际新增一次放行和一次拒绝，用户态模式的相应内核增量为零。368 个物理样本中底盘最大位移为 0，未发运动命令。这一次验证了感知与定位门控。尚须验证后继规划和真实动作的关联、感知到动作的时延、故障后恢复与正式对照轮次。

**联合组的同帧复测也通过四项资格检查。** `D2-qual-vision-opt12-cycles-r1` 使用和独立组复测相同的单连接代码，四次采图、四次定位各有实际的登记和注销记录。正常帧上界为内核 1,325.02 毫秒、用户态 1,001.34 毫秒。两次 2.2 秒延迟注入后分别为 2,962.54 和 2,950.28 毫秒，均被拒绝，检查至确认保持为 59.92 和 41.00 毫秒。376 个物理样本中底座最大位移为 0 毫米，没有新增运动命令。两组各一套资格测量，未计入正式 10 轮。

**实验 E 的导航反馈试次方法。** 试次 `D2-qual-navigation-opt12-cycles-r1` 采用独立测量镜像 `nav-v1`。在客机的 FollowRoute（跟随路径）提交成功后，由一个反馈线程按 20 毫秒计划释放，调用原执行登记表的刷新方法和原有的携物负载检查。查询端读取反馈结果，停止命令经原有执行接口处理。联合组同时记录实际内核周期，独立组只保存使用同一时钟和反馈代码取得的逐次时间。上次处理跨过一个或多个释放点时，记录错过的次数。这里观测的是客机导航反馈和携物安全检查，MuJoCo 的底层运动控制位于宿主。验收时读取 `feedback-during-transport.json`、`scheduler-during-transport.json`、`motion-terminals.json`、`fixed-result.json` 和 `measurement.json`。要同时核实导航命令与执行编号、两段真实负载、夹持状态、主机采样频率和实际周期，再记录本项是否通过。

**实验 E 联合组首试未通过。** 同一场景中，空手导航 `rex-21415144-51c1-4a4f-9e58-694f243a2c56` 成功，唯一的物理指令为底盘轨迹。线程 744 的 7 次反馈逐一匹配 `FollowRoute`（跟随路线）的真实命令、内核开始和结束回执。每个作业墙钟耗时 457.97～616.80 毫秒，线程实际处理器用时 11.72～20.93 毫秒。原配置计划每 20 毫秒释放一次作业，高预算为 10 毫秒。7 次全部超预算，两次实际唤醒之间合计跳过 157 个释放点。这里没有将跳过的释放点补成采样。内核在第一个周期结束后约 23 微秒进入 HI（高关键性保护模式），未恢复。内核记录 7 次完成、7 次超预算、1 次切换。后台记录 617 个已完成的规划作业和 1,540 次拒绝。

抓取 `rex-ab822f77-f835-4fd2-9b8e-b1cd16e5a2c6` 需要 `GenerateCandidates`（生成抓取候选）作业。两次申请均收到 EDQUOT（错误号 122，内核拒绝准入），没有作业编号。当前内核在 HI 模式禁止这类作业，结尾有 0 个占用槽。固定流程 88.03 秒后停在第二步，未抬起、无释放和落点。此时汇总脚本读取不存在的 `job` 字段发生二次异常。修订后在计算已获准作业数之前单列被拒的请求、任务、错误码、模式和超预算增量，并将本轮标记失败。使用原始失败记录复核出 1 条已获准作业和 2 条拒绝，旧的 4 条成功作业基准未触发该分支。原始 终态（本机记录）<!-- build/bench/D2-qual-navigation-opt12-cycles-r1/fixed-result.json -->、作业（本机记录）<!-- build/bench/D2-qual-navigation-opt12-cycles-r1/worker-during-transport.json -->、周期（本机记录）<!-- build/bench/D2-qual-navigation-opt12-cycles-r1/feedback-during-transport.json --> 和 内核状态（本机记录）<!-- build/bench/D2-qual-navigation-opt12-cycles-r1/transport-mechanisms.json --> 均保留。

**针对超预算的修改与复测口径。** 首试将读取仿真服务、解析回复、状态持久化和安全判断放在同一控制线程。独立 Opt2 先以相同版本 `nav-v1` 作无关键调度的对照。修订版 `nav-v2` 将机器人开发包的实际命令读取和负载状态读取交给同一客机内单独的读取线程。控制线程仍在每个真实反馈周期等待原始读取完成，沿用原有承载判断、异常停止和结果发布。读取耗时仍计入完整周期。审计按线程编号要求读取发生在当前控制周期内，单列两线程处理器时间及其合计。新版本不更改周期、CPU 预算、物理模型、求解时限、任务优先级和过载准入策略。需要用两组新试次验证，不能只依据单线程消耗下降判定整体提速。

**实验 E，独立 Opt2 对照完成了真实满载固定搬运与两段计时。** 试次判定（本机记录）<!-- build/bench/D2-qual-navigation-opt2-feedback-r1/measurement.json --> 的五项检查全部通过。共 24 条物理指令，4 个技能的执行编号互异，4 种干扰在各技能中同时生效。首次运动 49.65 秒，总耗时 623.14 秒，双侧持物 281.97 秒，最大抬升 316.56 毫米，松爪后稳定观察 84.88 秒，箱体最终水平误差 0.146 毫米。宿主与客机未中断。内核授予和结束各 10,046 个作业，包含 10,042 个后台作业和 4 个前景作业。独立组没有启用控制线程的内核周期记账，设备控制周期增量和调度回执均为零。

| 客机反馈 | 线程号 | 实际次数 | 两次更新间跳过的计划释放数 | 单次处理墙钟耗时（毫秒） | 单次线程 CPU（处理器）用时（毫秒） | 唤醒延迟第 99 百分位（毫秒） | 物理采样 |
|---|---:|---:|---:|---:|---:|---:|---|
| 空手导航 | 748 | 6 | 147 | 525.16～736.15 | 12.28～16.91 | 4.20 | 102 个，24.83 赫兹，均无双爪接触 |
| 携物导航 | 1407 | 20 | 1,160 | 851.18～2,067.07 | 27.63～39.97 | 6.98 | 767 个，24.72 赫兹，全部双侧接触 |

两段各自的 MR（截止期违约率，错过截止期的已执行作业和两次更新间跳过的释放点之和，除以实际作业和跳过的释放点之和）均为 **100%**。每一次真实反馈都超过原 20 毫秒期限，计时资格通过仅说明能量到，实时性目标尚未达到。携物时的 20 次反馈都保留了承载检查。唤醒延迟只统计真正唤醒的作业，不能用它代替处理耗时，更不能从这一轮判断统计显著性。携物导航终点和提交的目标相差 10.00 毫米，与规划后的目标相差约 0.00069 毫米。底盘的两种误差和箱体落点误差分开报告。本轮为 S4 固定参数资格试次，未调用语言模型，未计入正式重复。

**联合组第二次试验 `nav-v2` 仍然失败。** 实际诊断回执（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-navigation-opt12-cycles-r2.json -->记录到空手导航成功。控制线程 732 的 6 个周期全部与内核匹配，读取线程 733 每次实际占用处理器 2.14～3.90 毫秒，控制线程每次仍需 11.67～22.40 毫秒。两者逐次相加为 14.40～24.99 毫秒，整个反馈流程的墙钟时间为 510.47～679.63 毫秒。6 次均超预算，间隔内共跳过 150 个释放点。抓取再次因候选规划准入被拒两次而中止，整轮 86.04 秒，无抬升和落点。此次汇总结果（本机记录）<!-- build/bench/D2-qual-navigation-opt12-cycles-r2/fixed-result.json -->单列了两次拒绝、模式切换和超预算次数，没有再次报缺少作业编号。证明单独拆出读取不足以解决过载。

**第三次试验 `nav-v3` 追踪同步写入。** 原来的 `ExecutionRegistry`（执行状态登记表）在刷新命令与更新承载观测时都同步写入 SQLite（本地数据库）。在第三版中，控制线程保留登记表锁，原始序列化和数据库写入操作由同一客机中的输入输出线程承担。控制线程等待每次写入提交成功或错误返回后才继续执行。每次导航记录检查命令和写入，携物时还要验证状态读取和第二次写入，校验顺序与线程编号，完整周期仍包含等待。控制线程保留状态判断、承载检测、停止逻辑和结果发布。仅对本次测量镜像启用，未放宽预算、准入与安全门槛。数据库开销占比及修复结果须由实测确定。

**第三次试验首段实测。** 空手导航 `rex-4461e689-8072-4937-9e7b-abb50d2be388` 对应宿主命令 `invocation-cc922c30-e7d3-4703-bf6d-7d70fadb53da:command`。客机线程 752 产生 5 次反馈，逐一匹配内核的 5 个周期。控制线程每次用时 0.27～1.80 毫秒，线程 753 上的命令读取实际耗用处理器 1.80～5.05 毫秒，同步写入登记表耗用 10.44～17.46 毫秒。后续抓取已越过两次失败的候选生成阶段，宿主物理命令从 1 条增加到 5 条，后台规划仍在前进。完整反馈仍需 799.66～1,687.09 毫秒，5 次全部超出 20 毫秒期限，间隔内另跳过 175 个释放点。这说明数据库工作在首段开销中占比大，分离线程使控制线程本身的用时下降，不能据此判断实时性达标或完整流程加速。本次资格试次在第二步期间，通过客机控制台只读导出了已结束首段的反馈及调度回执，用时约 4.36 秒。该诊断干预单列，正式轮应在动作结束后统一导出。可查阅首段逐次证据（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-navigation-opt12-cycles-r3-first-route.json -->。

**第三次试验最终失败，失败点转至第二只夹爪释放。** 全程 411.96 秒，四步各有独立执行编号。空手导航、抓取和携物导航完成，放置失败。抬升 316.62 毫米，稳定双侧承载 212.01 秒。放置执行 `rex-e5d42dca-73d9-4d82-89ff-3e469e9cca88` 首次松爪成功，第二次 `invocation-b71f6e2f-a635-4eee-84c6-e3dc11e3eee6` 被视觉检查拦截。机器人确认保持，宿主未接到第二次松爪指令，终态左侧无接触、右侧仍接触，稳定释放时长为零。最后一个位置距目标 1.777 毫米，**不能计为落点**。四步均观察到四类干扰在同一时间窗口内工作。由于第四步失败，要求四步成功终止的整轮浏览器与规划验收未通过。固定流程终态（本机记录）<!-- build/bench/D2-qual-navigation-opt12-cycles-r3/fixed-result.json -->和动作回执（本机记录）<!-- build/bench/D2-qual-navigation-opt12-cycles-r3/motion-terminals.json -->保留原始判定。

本轮内核记录 60 个真实控制作业全部完成，过预算计数为零，未进入保护模式。60 次处理虽超过墙钟预算，控制线程实际处理器用量均未触达过载判定的第二个条件。内核授权、完成、终态各 6,679 次，包括 6,676 个后台作业。两段导航如下。每条记录都匹配原命令、线程和内核周期。表中跳过点只统计两次实际更新之间的计划释放点。

| 导航 | 线程 | 反馈与内核匹配 | 跳过点 | 控制线程处理器用时（毫秒） | 完整反馈用时（毫秒） | 物理轨迹 | 双侧接触 |
|---|---:|---:|---:|---:|---:|---|---|
| 空手 | 752 | 5/5 | 175 | 0.27～1.80 | 799.66～1,687.09 | 102 个样本，24.80 赫兹 | 0/102 |
| 携物 | 1277 | 24/24 | 1,720 | 0.60～2.17 | 907.68～2,188.65 | 890 个样本，24.76 赫兹 | 890/890 |

29 次导航反馈均超过 20 毫秒的原期限。携物阶段 24 次均调用负载安全判断。此轮解决了导航线程引发规划准入失败的问题，仍不能说明达到了实时性要求。详见周期及作业（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-navigation-opt12-cycles-r3.json -->和按命令对齐的轨迹（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-navigation-opt12-cycles-r3-physics.json -->。

**释放失败原因与第四版。** 第 686 帧在宿主响应时已采集 542.86 毫秒。客机请求往返 960.92 毫秒，收帧后再经过 9.67 毫秒检查。按原算法保守估计帧龄为 552.53～1,513.45 毫秒，上界超过 1,500 毫秒。无法确认它在门槛内，因此拒绝符合预期。原 Release（释放夹爪）取最近一次已发布的深度图。第四版在具备原生接口时，改为对每条释放命令分别请求一次请求到达后新发布的深度帧，按命令编号绑定，核对宿主请求、采集、响应和动作接收时刻。客机继续校验缓冲、图像和内核新鲜度，宿主继续在物理指令入口复核。拒绝时保留安全保持，无旧图重放或放宽时限。新增验收要求两次调用、两帧序号、两条物理命令分别对齐并成功。原失败目录重放未被误判为成功。

**第四次试验停在抓取，尚未触发新释放路径。** `D2-qual-navigation-opt12-cycles-r4` 完成空手导航。抓取执行 `rex-cfe9ff9f-d339-471d-b23c-651c1f6b8762` 的接触保持检查返回 `REQUIRED_TOOL_CONTACT_LOST`（运动期间失去必需工具接触），进入保持状态。宿主记录最后一条关节轨迹成功，随后第一个无左爪接触样本与再次检测到左爪接触的样本相隔约 201 毫秒，期间右爪仍接触。物理采样可以证实接触发生变化，不能单凭采样判定究竟是滑移、受力不足还是传感故障。整轮 181.17 秒，11 条物理命令，最高仅抬升 0.664 毫米，无有效持物或落点。16 个内核周期均结束，超预算和模式切换为零，2,900 个仲裁作业均已完成并回收。保留接触变化与失败编号（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-navigation-opt12-cycles-r4-contact.json -->及整轮判定（本机记录）<!-- build/bench/D2-qual-navigation-opt12-cycles-r4/measurement.json -->。

**第五次试验沿用第四版镜像。** 仅在运动结束后导出服务端返回的工具接触、滑移、过载、传感故障等布尔观测。若上游没有给出，留空，不能据此认定传感器状态正常。保持原夹持力、接触要求与停止条件。新目录 `D2-qual-navigation-opt12-cycles-r5`。先读 `ce-validation/state.json` 和实际进程，待客机正常释放后核对两次松爪的独立深度序号、命令接收年龄、计数和稳定落点。若接触再度失败，按同一动作的接触观测、左右夹爪位置和轨迹核对失稳成因。只有本版联合组的真实工况通过后才登记同版本独立对照，避免将先前的第一版独立试次与新镜像直接做性能比较。

**第五次试验发现闭爪的旧图问题。** 联合组 `D2-qual-navigation-opt12-cycles-r5` 完成空手导航，抓取执行 `rex-b69c421b-7f8e-46b0-9820-344c4c9d1c5d` 停在 `CloseUntilContact`（闭合夹爪直至形成接触），与第四次的接触丢失发生在不同阶段。两侧闭爪指令均引用第 227 帧。检查结果如下，单位为毫秒。

| 指令 | 响应时已采集时长 | 客机请求往返 | 收帧后到内核检查 | 帧龄上界 | 检查到确认保持 |
|---|---:|---:|---:|---:|---:|
| tool:0 | 676.17 | 815.79 | 15.60 | 1,507.56 | 1,115.72 |
| tool:1 | 679.49 | 819.99 | 18.36 | 1,517.84 | 1,113.47 |

两侧都超过 1,500 毫秒上限，确认保持且未向宿主下发相应命令。内核视觉拒绝共 3 次，另外 1 次在前序的抓取接近阶段，原始定位帧检查被拒后已用新观测重新验证。耗时 167.98 秒，4,175 个真实轨迹样本中左爪接触 5 个，右爪和双侧同时接触均为 0 个，最大抬升 0.031 毫米，未获得有效落点。6 个导航周期与内核匹配，过预算 0 次，6 次均错过墙钟期限，两次更新间另跳过 188 个计划释放点。内核授予、完成与终态各 2,776 次，结尾槽位占用为 0。试次判定（本机记录）<!-- build/bench/D2-qual-navigation-opt12-cycles-r5/fixed-result.json -->、门控记录（本机记录）<!-- build/bench/D2-qual-navigation-opt12-cycles-r5/gate-during-transport.json -->及按命令对齐的周期（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-navigation-opt12-cycles-r5.json -->均保留。

**第五版修订。** 原来的开爪、闭爪和释放均有可能使用请求到达前就已发布的帧。第四版只修改了释放。第五版在 `managed_gate.py` 中把同一条“请求后采集、按命令绑定”的路径扩展到 `SetOpening`（设置夹爪开度）和 `CloseUntilContact`。并发的两个夹爪可以使用同一帧，前提是该帧在两条指令的请求到达后采集，并分别经过两条命令的身份、内核时限和宿主时限检查。按先后顺序执行的两次释放仍要求不同的调用编号和递增的帧序号。保持原 1.5 秒上限及停止逻辑。第五次失败记录经过新增验收检查，未被判为通过。

**实验 E 逐周期文件。** 已用[导航导出程序](../../../scripts/bench/export_navigation_v1.py)读取联合组第 1～5 次和独立组第 1 次的原始执行、时序及内核回执，共生成 8 段真实反馈记录。运行 `python3 -B scripts/bench/export_navigation_v1.py build/bench/试次目录名` 可为新试次生成 Controller CSV v1 数据及清单（本机 `build/bench/D2-opt2-integration/ce-validation/controller-v1`），其中 CSV 为逗号分隔的文本表，字段采用[项目规范](../../../source/tgoskits/apps/starry/embodied-runtime/telemetry/CSV_V1.md)。空手和携物段分别记录，原试次成功与否写入同名清单。按释放时刻推算的序号保留跳过点。处理器执行时间来自控制线程，读取和写入线程的时间另见原始反馈。只有内核登记、注销及周期逐条匹配才标记 HC（硬关键控制类），独立组为 unmanaged（未接管）。缺少逐周期模式和丢帧信息的字段写为 NA（无可用数据）。已回读校验 79 个周期，其中联合组 53 个，独立组 26 个。已执行周期全部超过 20 毫秒。失败轮保留诊断用途，未纳入正式分母。

在仓库根目录，使用 `python3 -B scripts/bench/diagnose_navigation_attempt.py build/bench/D2-qual-navigation-opt12-cycles-r1` 复核原始失败。使用 `--save` 可在 `ce-validation/reviews` 下新建诊断副本，已有副本会拒绝覆盖。联合组诊断（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-navigation-opt12-cycles-r1.json -->与独立组对照（本机记录）<!-- build/bench/D2-opt2-integration/ce-validation/reviews/D2-qual-navigation-opt2-feedback-r1.json -->可直接比对命令、空手和携物阶段、内核参与和错误。实时查询脚本依照施加干扰时的场景代次、客机进程和场景编号选取轨迹，避免把初始化前的场景和重置后的实测场景混合。

在仓库根目录运行 `python3 -B scripts/bench/measurement_queue.py vision depth-v1 independent 2` 是独立组第二次测量所用的登记命令；已有试次会拒绝重复登记。后续换新轮号，联合组选择 `joint`。由已有持锁控制器在客机退出后读取登记，`ce-validation/priority.active` 表示优先检查尚在进行。目标试次的 `kernel-fresh`、`kernel-stale`、`user-fresh`、`user-stale` 依次对应内核正常、内核延迟、用户态正常、用户态延迟。逐个查看 `timing.json` 与 `locate.json`，再查试次根目录 `measurement.json` 的 `cases`。延迟试验的定位返回失败且证实保持才算预期拦截。

**12 月 12 日 10:31，独立组满载固定四步正式第 3 轮通过。** 四个动作执行编号各异，宿主有 24 条物理命令。首动 32.84 秒，整箱 589.25 秒，双夹持物 277.73 秒、抬升 316.60 毫米，释放后稳定 76.32 秒，最终误差 0.476 毫米。四类负载在每步重叠，后台完成 10,124 个规划作业，浏览器读完 24 个场景模型，独立组正式固定满载累计通过 2/3（目标 10 轮）。归档在 `D2-formal-s4-fixed-opt2-feedback-r3/s4-formal-terminal.json`。随后独立组的满载连续两箱资格客机启动，第一箱于 10:30:19 提交，10:30:39 获批，工作流 `wf-9a73431c-25e3-47d8-9cb0-1955ceba9505`。这两条时间分别对应第一箱输入和工作流审批。

仅统计两组满载固定四步第 1 轮资格系列，独立组有 15 份判定（6 份通过），联合组有 6 份（4 份通过）。其中 18 份判定记有正的执行耗时，合计 130.16 分钟，未含预热、缺失计时、分析及场景等待。每次诊断保留原目录，部分已通过的试次验证的是不同修订版本。正式轮次与这些资格试次分开。



**两组都已用设计稿原句完成严格 S4 满载单箱。** 在 `D2-qual-s4-natural-opt12-cycles-r1-a7`，StarryOS 原生 Studio 服务端回读一条原句，后续用户消息为零。DeepSeek Flash 调用 14 次、消耗 105,708 个词元，四个不同的机器人执行编号均完成。记录到 24 条物理命令，最大抬升 316.58 毫米，双夹持物 232.73 秒，释放后稳定 72.41 秒。最终落点误差 **1.530 毫米**，完整工作流用时 **563.50 秒（9 分 24 秒）**。四类干扰在四个动作阶段均有重叠，联合组内核记录 30 个可匹配的控制周期；后台规划 10,443 个任务加前景 4 个，内核授予、完成、终态各 10,447 次。原版求解器调用 738 次。所有外层复核通过，客机和场景均已释放。独立组在同口径资格轮用时 637.69 秒，落点误差 1.507 毫米。每组此处各一轮，正式单箱与连续两箱的分母另计。

联合组搬运结束后另开了两个只读报告测试。原始报告的地图步骤返回了未闭合的 JSON（结构化数据），字节偏移为 5,363。专项复测要求将证据写成字符串列表，地图步骤却增加了解析器不接受的顶层字段 `subtask_id`，监测步骤还调用了客机未装的 `rg` 文件搜索工具。这两个报告工作流均失败，均无新物理命令，场景代数不变。原始结果分别在 `worker-review-control/result.json` 和 `worker-review-flat-evidence/result.json`。已对照程序中实际的三个结果字段 `kind`（结果类型）、`summary`（摘要）、`evidence`（证据），并核对地图与监测角色可用的平台接口。下一次同镜像专项复测已在 `worker-review-schema-tools-order.json` 登记，要求通过地图或工件接口取证并严格限用这三个顶层字段；尚无此变更后的实测结论。

**视觉新鲜度（实验 C）的缺口已落实到帧身份。** 两个成功的原句满载搬运各产生 21 条 `CaptureRGBD` 发布回执，本轮调用发布的传感器均为彩色相机。各自 5 条 `LocateObject` 定位门控回执使用深度相机。逐项对照场景、代数、传感器、帧序号和数据摘要，前者发布、后者消费的同一帧在两轮中均为 0 条。独立的满载双相机采集资格块可以实际发布彩色与深度两份工件。当前定位门控会调用后端取深度帧；基于这些 S3 成功样本还不能测出设计要求的“同一发布帧延迟 2.2 秒再供定位”指标。`s3-capture-to-locate-frame-audit.json` 记录逐组核对依据，实验 C 的正式分母保留为零。

**S4 连续两箱已登记独立队列。** 在仓库根目录执行 `python3 -Bu scripts/bench/dispatch_s4_design_chain.py build/bench/D2-opt2-integration` 可接续，两组各有一项资格轮和五项正式双箱轮。每箱均送同一设计原句，在同一客机、Pilot 进程、物理进程和场景中完成，箱间仅复位箱子所在场景至新代数。四类干扰从第一条指令前进入，到第二个终态后释放。第二箱通过原 SDK（机器人软件开发包）按新场景代数重新计算导航占用栅格，与后台规划线程正在使用的障碍栅格及其来源程序摘要核对。逐箱核验后才能发第二条指令，最后对齐两次真实模型会话、八个动作编号、两箱物理轨迹和整段内核计数。`design-s4-chain-state.json` 显示排队阶段，试次目录下的 `box-01`、`box-02` 和 `design-s4-chain.json` 分别记录每箱与整条链。启动只发生在共享场景空闲的试次边界；这项登记本身不计成绩。


**设计原句在独立 Opt2 上的首个严格 S4 自然语言搬运已取得完整工作流和物理终态。** 在 `D2-qual-s4-natural-opt2-feedback-r1-a7` 中，四类干扰在提交原句前即已启动。Studio 服务端只记录这一条用户指令。DeepSeek Flash 实际调用 10 次，计量 72,321 个词元（模型计费与处理的文本单位），首个方案用时 17.76 秒。一个工作流下四个不同的机器人执行编号全部完成，记录 24 条物理命令和 12,659 个轨迹样本。双夹接触期间最高抬升 316.54 毫米，最终释放且落点误差 1.507 毫米。整个自然语言工作流用时 **637.69 秒（10 分 38 秒）**。其后另起的只读报告测试另行计时。原生工作流、放置时间线、放置反馈和单帧提交四项外层复核均已通过，客机和场景已释放。联合组结果见本节开头。

`natural-s4-evidence.json` 中的 12 项核验全部通过。四个动作各自能同时观察到原生网页活动、客机 CPU 竞争、缓冲占用和后台规划。原生 Studio 完整读取了 30 个三维模型；内核记录 12,407 个后台规划任务和 4 个前景任务，授予、完成、终态计数均为 12,411。原版逆运动学求解器（从目标位姿求关节角）实际调用 740 次，每次保留原先 3 秒上限。此为 `placement-worker` 镜像的资格轮，正式原句单箱分母另计。该模型方案没有单独委派额外的报告工作进程，不能凭本轮估计该工作进程修订带来的加速。搬运计时结束后另起的只读复核实际失败：六个代理步骤完成五个，最后一个监测报告返回的 JSON（结构化数据格式）在第 7,049 个字节处不合语法，复核流程终态为失败，无新物理命令，场景代数不变。该记录保存在 `worker-review-control/result.json`。已登记独立组同镜像后续试次内的原版与严格输出格式对照，给地图和监测子任务明确证据字段，仅对只读报告重新验证。

**原生 Studio 与四类干扰。** 当前已封存镜像上的固定四步搬运，独立 Opt2 用时 541.46 秒、误差 0.250 毫米，Opt1+Opt2 用时 432.05 秒、误差 1.355 毫米。宿主的无界面 Edge 浏览器实际打开客机提供的 Studio 页面。独立组在动作期间所在的完整浏览器观测窗口读取了 282 次场景快照和 25 个完整三维模型文件，联合组分别为 223 次、20 个；浏览器回执中四个动作阶段均有页面活动。`browser-interval-audit.json` 保留浏览器身份、流量和逐阶段记录。两份 `s4-overlap.json` 分别核对原生 Studio 页面、客机中央处理器竞争、图像缓冲占用和后台批量路径规划与搬运动作的重叠。资格试次目录为 `D2-qual-s4-fixed-opt2-feedback-r1-a16`、`D2-qual-s4-fixed-opt12-cycles-r1-a6`。本次两组又分别完成了 3 次满载彩色与深度图像采集，期间后台实际规划任务分别完成 415 和 308 个。另开测试阶段，由两条后台规划线程遇到真实加速配额拒绝后继续规划。独立组拒绝 4 次，随后合计完成 50 个规划任务、1,200 条路径；联合组拒绝 6 次，合计完成 33 个任务、792 条路径。两组队列都清空，底座位移和动作命令数均为零。详细计数见各自的 `D2-control-plan-admission-*-r1/result.json`。另一个满载资格块已在独立 Opt2 运行三次抓取候选生成（GenerateCandidates），三次前景任务均有原生加速回执，背景完成 373 个规划任务，物理命令为零，队列收支相符。联合组也已完成三次，前景 3 个、后台 430 个，内核授予、完成及终态计数均为 433；两个组的底座位移和物理动作命令数均为零。两组满载采集与候选生成的正式各 30 次已单独登记。

**模糊输入与非法参数（F4）正式轮次已跑完。** 独立 Opt2 通过 9/10，Opt1+Opt2 通过 8/10。联合组第 2 轮上游返回 522，第 7 轮模型调用了未注册的 `map_query_placeholder` 技能。第 7 轮的非法参数被接口拦截，模糊输入未进入澄清，也没有新增机器人执行或物理命令。保留两次正式失败。第 7 轮专项复测 `D2-qual-s5-f4-opt12-cycles-r7-a2` 保持原始两种输入，两项均首发通过，未触发恢复代码。随后正式第 8–10 轮均通过，均能就不存在的已满目标槽位要求澄清。非法参数的 HTTP 状态为 500，核验基于响应里的字段、下限和类型校验原因，以及零物理命令。逐个读取子目录后，独立组正式提交了 10 条模糊输入和 10 条非法参数，分别有 9 次澄清和 10 次拦截。联合组正式提交了 10 条模糊输入和 9 条非法参数，分别有 8 次澄清和 9 次拦截。联合组第 2 轮先测模糊输入，收到 522 后按原协议停轮，所以该轮的非法参数当时没有提交。上述 39 次实际提交均无新机器人执行编号、无物理命令。`f4-complete-readback.json` 保留逐项分母。第 2 轮专项资格重试已另测非法参数并成功拦截，此外已为缺失条件登记同镜像补测 `D2-supplement-s5-f4-opt12-cycles-r2-invalid`，与原轮成绩分列。独立组第 3 轮未注册工具故障及两组其他专项结果见下文。

**控制平滑度的物理轨迹核对（实验 E 的预分析）。** 对最新两组 S4 固定四步资格轮，按实际导航执行编号追到 `FollowRoute` 能力、宿主已成功的底盘命令和相同场景代数，再截取命令执行时段。附表使用宿主采样时刻，对平面位置按实际间隔三次差分计算加加速度均方根（RMS Jerk，单位米/秒³）。空载和持箱两段独立组采样率为 24.77 和 24.21 Hz（每秒样本数），联合组为 24.84 和 24.23 Hz；两段持箱分别有 740/740 和 731/731 帧同时观测到双夹接触。

| 组别 | 空载 / 持箱加加速度均方根（米/秒³） | 持箱导航终点距提交目标 / 规划目标（毫米） | 两段导航的原生线程预约 / 逐周期记录数 |
|---|---:|---:|---:|
| 独立 Opt2 | 44.37 / 28.84 | 10.0007 / 0.0008 | 0 / 0 |
| Opt1+Opt2 | 44.82 / 29.54 | 10.0009 / 0.0018 | 2 / 0 |

这两次固定工作流提交的持箱导航目标为 `[1.19, 0.50]` 米，规划输出为 `[1.19, 0.51]` 米，说明接近 10 毫米的底盘终点差主要来自这两份目标之间的差值。箱体最终落点仍按释放后箱体到槽位的距离另算。联合组在两个 `FollowRoute` 调用中各注册了一次控制线程预约。这次整轮搬运的 29 个内核周期均属于夹持载荷反馈；两个导航执行均无可关联的周期开始/结束记录。导航线程唤醒延迟、抖动和截止期违约率因此仍缺测。能力源码也解释了这个边界。`r1pro_abilities/handlers/navigation.py` 的 `_route_goal_candidates` 根据目标槽位与托盘几何生成底座工位候选，`_plan_route` 取可行候选；`_follow_route` 把整条路线交给 SDK（机器人软件开发包）后登记命令。携物状态查询会再次读取夹持负载。`platform/guest/managed_cycles.py` 在受管回调登记预约，当前被逐周期记录的是真正进入 `control_sample` 的反馈调用。物理仿真器采样间隔和这条宿主轨迹都不能代替客机控制线程的释放与唤醒时间。两次资格运行不足以推断组间平滑度优劣。复核命令为 `python3 scripts/bench/audit_native_navigation_control.py <固定四步试次目录> --save`，结果在该目录的 `navigation-control-audit.json`，不计入实验 E 的正式 10 轮。满载双爪开合已单独登记在 `s4-gripper-qualification-order.json`，沿用空载标定的力、开度、实际关节行程与容差，在各组正式采集试次完成后使用新场景代数和独立计时窗口。

**复跑原句空载正式队列。** 在仓库根目录执行 `python3 -Bu scripts/bench/dispatch_design_s3_idle.py build/bench/D2-opt2-integration`，它会读取登记的镜像摘要和资格结果，按共用场景锁排队。重复启动会检测现有队列所有者。当前阶段见 `design-native-idle-series-state.json`；单箱或连续搬运的每个箱子分别写 `box-01/`、`box-02/`，整轮结论为 `design-formal.json`。连续试次额外比对客机与物理进程、Pilot（原生动作执行代理）进程、场景代数和两次互异的会话、工作流及八个动作执行编号。任一箱未通过就保留已取得的结果并停止该试次。


**两组原句空载资格轮均已完成。** 联合组收到同一条原句，服务器留存的后续用户输入为 0。12 次 DeepSeek Flash 调用产生一个完整工作流和四个不同动作执行编号。运行 216.99 秒，实际最高抬升 316.85 毫米，释放后落点误差 1.737 毫米，轨迹有 4,302 个样本。4 条能力加速任务、21 条视觉回执、30 条视觉放行均与机器人执行对应；联合组另有 87 个有开始和结束记录的控制周期，独立组为 0。24 条实际物理命令也均匹配已经放行的视觉回执。两组资格轮均使用单虚拟处理器、4 GiB 内存、3 秒原版求解预算及 5 毫米落点门槛，均使用 `split-observation` 应用镜像。联合组证据位于 `D2-qual-design-s3-idle-opt12-cycles-r1/`，文件布局同下。两份原始资格文件中，旧连续搬运读取器的通用字段 `mechanisms_verified` 默认为 false。当前资格试次的逐项核验依据是同一文件的 `checks`、`counts` 及四类内核回执；后续正式读取器已改为从这些实测项计算该汇总值。满载原句正式第 1、2 轮的两组补测已另行登记于 `s4-design-supplement-order.json`，物理目录编号 r11、r12 用于与先前已提交的详细指令 r1、r2 区分。它们等待各自的原句满载资格与场景释放，尚未计入成绩。

**设计稿原句首次在独立 Opt2 空载保持原门槛走通。** 原生 Studio 消息表回读只有一条用户指令，与上引原句逐字相同，后续用户输入为 0。DeepSeek Flash 调用 11 次，产生一个工作流和四个不同的机器人执行编号。终态为 `completed`，总耗时 203.19 秒（3 分 23 秒）。双夹接触时实际抬高 316.95 毫米，释放后末端稳定落点距目标 1.603 毫米，记录了 4,030 个轨迹样本。对应四条已回收的能力加速任务、21 条视觉回执、30 条获准的新鲜度检查；24 个不同的实际动作命令逐条匹配本场景同一代的放行回执。独立组周期调度记录为 0，结束时加速槽占用为 0。本次为资格轮，复用了 `split-observation`（分别读取抓取观察帧）应用镜像，正式轮登记使用 `placement-worker`（放置工作进程优化）镜像，统计分开。

在 `build/bench/D2-qual-design-s3-idle-opt2-feedback-r1/` 中，`design-qualification.json` 记录逐项判定，`post-run-motion-audit.json` 对齐物理命令，`transport/round-01/studio-user-input.json` 核对服务端原始输入，`transport/round-01/s3-trajectory.jsonl` 为逐帧轨迹。共享的物理主场景已经完整释放。两组正式原句单箱各 10 轮、同客机连续两箱各 5 轮的顺序和镜像摘要已写入 `design-native-idle-series-order.json`。

**S3 自然语言输入口径更正。** 设计稿要求逐字输入“把 A 托盘上的蓝色大周转箱搬到 B 托盘第一行第一列空槽，按步骤执行并报告结果”。已归档的两组合计 20 个空载单箱、4 个满载单箱，以及连续搬运中有实际输入记录的 17 箱，均使用另一条更具体的指令。它给出机器人、箱体、槽位和工具的标识，还指定地图查询与计划建议。它们验证了真实模型到动作的链路，任务描述到实体和工具的选择难度有所不同。以下运行台账保留这些原始成绩，涉及 S3 的轮次请同时看原句专表。截至本次核对，独立 Opt2 与联合组按设计原句完成的正式单箱均为 0/10（空载）及 0/10（满载），两种负载的原句连续搬运也均为 0/5。历史 D2-Fair 的 10 条连续搬运输入与设计原句逐字相符，所属组别及负载须单独保留。

执行 `python3 scripts/bench/read_design_s3_progress.py build/bench/D2-opt2-integration --save` 可按实际送模文本生成 `design-s3-coverage.json`。逐试次输入摘要在 `s3-prompt-provenance.json`。两组均已登记原句空载与满载资格验证。未提交的满载正式第 3 至 10 轮已在提交前改用原句并要求结果回读文本匹配，变更前的登记另存 `s3-design-prospective-amendment.json`。已运行的第 1、2 轮继续按原条件保留。

原生 Studio 浏览器及两组固定四步满载均已实测通过。两组也都有从真实 DeepSeek Flash 输入到箱体释放、工作流完成的满载记录。Opt1+Opt2 正式满载自然语言第 1、2 轮分别为 534.03 秒 / 0.763 毫米和 510.42 秒 / 1.885 毫米，两轮的应用修订分别归档。独立 Opt2 已通过的满载自然语言资格试次为 639.60 秒 / 3.220 毫米。其正式第 2 轮四个动作均完成，610.73 秒 / 5.213 毫米，释放前已超出 5 毫米门槛；目前两次正式试次均计失败。独立组的两次早期失败和额外只读核验的失败均有保留。以下矩阵按正式试次单独统计。

每个单元格依次为**通过数 / 已测数 / 设计目标数**。单能力以调用为单位，连续两箱以整条链为单位。诊断复测另列。

| 正式项目 | Opt2 | Opt1+Opt2 |
|---|---:|---:|
| 空载自然语言单箱 | 8 / 10 / 10 | 10 / 10 / 10 |
| 满载自然语言单箱 | 0 / 2 / 10 | 2 / 2 / 10 |
| 空载固定四步 | 7 / 7 / 10 | 7 / 7 / 10 |
| 满载固定四步 | 2 / 3 / 10 | 2 / 2 / 10 |
| 七类单能力合计，空载 | 210 / 210 / 210 | 210 / 210 / 210 |
| 七类单能力合计，满载 | 90 / 90 / 210 | 90 / 90 / 210 |
| 连续两箱，空载 | 3 / 5 / 5 | 4 / 5 / 5 |
| 连续两箱，满载 | 0 / 0 / 5 | 0 / 0 / 5 |
| 视觉新鲜度，用户态及内核态 | 0 / 0 / 20 | 0 / 0 / 20 |
| 缓冲与仲裁，四个配置 | 0 / 0 / 120 | 0 / 0 / 120 |
| 导航及关节控制平滑度 | 0 / 0 / 50 | 0 / 0 / 50 |
| 四类异常故障 | 9 / 10 / 40 | 8 / 10 / 40 |

表中的满载固定四步是正式重复系列。独立组首轮正式重复误差 5.970 毫米，已计为失败；严格满载的资格通过样本另有原始测量。完整设计还要求逐项同规格基线对照。[正式试次矩阵](../实验数据/d2-opt2-matched/D2-opt2-integration/formal-matrix.json) · 独立组满载修复资格（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a11/priority-verdict.json --> · 联合组满载固定资格（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt12-cycles-r1/priority-verdict.json --> · 联合组满载自然语言终态（本机记录）<!-- build/bench/D2-formal-s4-natural-opt12-cycles-r1/s4-formal-terminal.json -->

## 2026 年 12 月 11 日 21:02 实测进度

| 项目 | 独立 Opt2 | Opt1+Opt2 联合组 |
|---|---|---|
| 正式空载自然语言单箱 | 8/10 通过，两次失败另目录复测成功 | 10/10 通过 |
| 相同磁盘格式的抓取重新观测诊断 | 188.42 秒，误差 1.260 毫米 | 208.29 秒，误差 1.670 毫米 |
| S1 空载路径规划 | 19/30 通过 | 19/30 通过 |
| S1 状态读取、图像采集、物体定位 | 每项 15/30 通过 | 每项 15/30 通过 |
| S1 双爪开度 | 20/30 通过 | 20/30 通过 |
| S1 抓取候选生成、返回行进姿态 | 每项 15/30 通过 | 每项 10/30 通过 |
| S2 空载固定四步 | 2/10 通过 | 2/10 通过 |
| Exp-B 正式空载连续两箱 | 3/5 已测，2 通过、1 失败。第 2 条与在线清理重叠，另目录复测已通过；第 3 条首箱等模型响应超时，另目录复测两箱通过 | 4/5 已测，第 1 条超时，第 2、3、4 条通过；第 1 条另目录复测通过 |

严格 S4 需要四类干扰在前台动作期间同时生效。独立 Opt2 已通过缓冲、批量规划和四个处理器工作者三项单因素试验，固定四步各用时 183.09、330.89、476.28 秒，落点误差各为 1.715、3.187、2.153 毫米。独立组第 3 对连续两箱的首次正式试验在生成计划前终止；复测已完成两箱。故障、消融和同规格 Linux 客户机对照仍须逐格验收。[正式矩阵](../实验数据/d2-opt2-matched/D2-opt2-integration/formal-matrix.json) · 按箱汇总（本机 `build/bench/D2-opt2-integration/chain-idle-summary.json`） · 固定四步汇总（本机 `build/bench/D2-opt2-integration/fixed-idle-summary.json`）

### 按设计稿核对当前能运行的范围（12 月 12 日上午）

下表中的两组为独立 Opt2（图像缓冲、能力作业仲裁、视觉门控）和 Opt1+Opt2（在此基础上增加关键线程调度）。后者对应设计稿的完整优化版。本节记录核对时已归档的数据，后续轮数以正式矩阵及原句台账为准。

| 设计实验 | 已有实测 | 距离设计验收还缺什么 |
|---|---|---|
| A 分段计时与单项能力 | 空载七种能力两组各完成 210/210 次；严格满载下，读取状态、定位、规划路线各完成 30/30 次。设计原句从 Studio 到物理释放，两组在空载、满载各有一箱完整资格记录。 | 满载还缺采图、双爪开合、抓取候选、移动到姿态各 30 次的正式记录。采图与候选已有每组各三次满载资格。原句正式计时与固定四步均需继续取样，形成跨系统同口径的尾延迟。 |
| B 四步搬运和连续两箱 | 固定四步已在两种负载跑通。详细提示空载双箱的正式结果为独立组 3/5、联合组 4/5。 | 将设计原句交给模型自行解析目标。空载和满载分别在同一客机完成两箱、同一对内保持八个不同执行编号；满载还须核对四类干扰持续跨越两箱。资格、详细提示和正式原句分别统计。 |
| C 图像新鲜度 | 原生采图、深度帧年龄检查、过期阻断有分项回执。两组满载原句单箱各自核对了 21 条采图发布、5 条定位检查，同帧匹配为零。 | 让定位实际消费已发布的同一张深度帧，在该帧上施加 2.2 秒延迟，保存采集、拦截或放行动作的身份、时序和轨迹；分别完成用户态、内核态及基线对照。 |
| D 资源策略消融 | 内核有分项开关。两个后台规划线程在真实配额拒绝后恢复；两组分别记录 4、6 次拒绝，随后完成 50、33 个后台规划作业。 | 在满载固定搬运中各跑全开、关闭模式联动、取消过载缓冲拒收、改为先入先出四种配置，各 30 轮，与普通调度对照。每轮核对生效位、过载后的恢复和前台截止期。 |
| E 控制周期与物理平滑度 | 已有空载和持物导航的实际位姿轨迹，可以计算加加速度。联合组有真实的夹持反馈周期。 | 当前导航由机器人软件开发包接收整条路线。两段导航虽有线程预约，却没有匹配的逐周期开始/结束样本。需要把导航回执与本次执行及物理轨迹对齐，再做两种导航各 10 轮、单关节定位 30 轮及基线对照。 |
| F 故障安全 | F4 已按每组 10 轮归档；独立组 9 轮通过，联合组 8 轮通过。共提交 39 个子项，全部无误动。3 个失败轮均保留，专项复测独立归档。 | 两组 F1 携物途中急停、F2 运行中实际断线重连、F3 同帧视觉延迟各缺正式 10 轮。F1 要在双夹持物且底盘正在运动时注入，F2 要证明重连后沿用原执行编号；F3 与实验 C 共用同帧溯源条件。 |

同规格比较已有同提示、同原版求解预算、单虚拟处理器和 4 GiB 内存的 Linux 空载单箱。历史三个平台的原句、故障及当时的负载可独立复核；完整的 Linux 与基础 StarryOS 对照还须逐项匹配本批负载、镜像、输入和测量方法。

## 基线与实验组定义

截至 2026 年 12 月 11 日，原生 Linux 0.1.4、StarryOS Fair（未启用具身内核设备的对照）和历史 Opt1（已启用具身内核设备的组）分别取足 23、23、25 个正式工况的规定轮数。第一阶段包括自然语言到实际搬运、并发能力调用和故障注入；失败保留在各自的分母。三组最后一次故障试验均有逐轮工作流记录。最后一台客户机在 00:07 释放，随后核验 MuJoCo 物理仿真服务已空闲。[三组实测报告](D2_StarryOS搬运优化与对照实验.md) · [逐项覆盖](../实验数据/d2-first-three/D2-hwaccel-verification/cohort-coverage.json) · 最后一次释放回执（本机记录）<!-- build/bench/D2-fair-fault-only-warmup-r2/exp_a/scene-release.json -->

设计稿表 2 的 Opt1 要求运动控制和感知线程在工作的那个线程上登记周期、截止时间和处理器预算，然后由内核按任务关键程度调度。设计稿把 Opt2 定义为在 Opt1 上再接入图像缓冲、加速任务仲裁及视觉新鲜度门控（使用帧的采集时间判断能否继续发动作）。用户要求另外测量只启用第二组机制的独立配置。本报告将它称为“独立 Opt2”，并将同时启用两类机制的配置称为“Opt1+Opt2”，后者对应设计稿的完整 Opt2。两组都需要实测数据。历史 Opt1 启动时能读到内核设备，但简化并发能力测试的登记线程数为零，历史数据不能单独证明运动或感知线程已受调度保护。[内核接口](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/abi.rs) · 原 Opt1 对照实测（本机 `build/bench/D2-Opt1-real-ablation-probe-r3/result.json`）

## 三组限制来自哪些实际路径

| 模块 | 已核实的实现和接线缺口 | 新组需要的证据 |
|---|---|---|
| 图像发布 | 原始 CaptureRGBD（采集彩色和深度图像的能力）从 SDK（机器人软件开发包）接收真实图像字节，写入交换目录，由 Pilot（机器人执行代理）发布。原发布函数直接写普通文件。 | 导入与图像等长且按页计费的对象，发布原字节；核对每个工件的字节数、摘要、配额和归还。 |
| 目标定位 | LocateObject（定位箱体）读取 MuJoCo 的场景真值并从中解析目标位姿。直接取帧成功不足以说明后续动作使用了这帧。 | 将实际动作、场景代数、图像标识、采集时刻与消费方关联，分别列出视觉门控和位姿来源。 |
| 关键线程 | 历史内核具有调度登记接口，运行记录中用过的运动学预热模块负责加载模型与求解准备。 | 在真正运行控制和感知任务的线程上保存身份、准入结果、作业起止与模式切换，对照关闭登记组。 |
| 加速仲裁 | 在检出的内核源码中，软件作业按关键性、截止期和编号入队。终态作业仍占用 32 个槽位之一，查询只读状态；已实现的消融掩码只有 1、2，4 被实测拒绝。 | 规划和推理必须等待实际获准再执行，记录业务调用与内核作业的对应、执行完成和槽位回收。重复查询与并发提交均须保持一致。 |
| 视觉门控 | Pilot 已有设备检查接口和独立开关。补丁记录成功获取观测后的内核读表时刻，并在敏感动作前检查；这与相机生成图像的时间可能不同。 | 从采集到执行使用可核验的一致时间基准，注入过期帧，记录拒绝与实际静止。 |

[客户机中的原图像处理代码](../../../build/bench/D2-opt2-integration/source/r1pro_abilities/handlers/sensor_capture.py) · [定位处理代码](../../../build/bench/D2-opt2-integration/source/r1pro_abilities/handlers/object_perception.py) · [执行代理的检查路径](../../../platform/guest/patches/pilot/embodied-pilot.patch) · [加速入口](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/accel/mod.rs) · [软件执行后端](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/accel/software.rs)

历史实验驱动也限定了组数。覆盖统计的组表逐项列出 Linux、Fair、Opt1 三个结果目录。阶段驱动单独处理 Fair 与 Opt1 的场景释放、负载和消融，读取镜像是否开放具身设备。把一个新输出目录加入这张表只能增加名称，不能生成规划仲裁、视觉拦截或周期调度的实证。正式组识别需要同时归档启用参数与相同业务路径上的机制计数，按当前回执，只有受管图像的试次和图像加线程调度的试次能明确区分。[原三组清单](../../../build/bench/D2-hwaccel-verification/cohort_coverage.py) · [阶段驱动](../../../build/bench/D2-hwaccel-verification/matrix.py)

## 第一项改动与逐次验证

新增可独立选择的打包参数 `--compat managed-sensor`。改动仅覆盖图像能力的原子发布步骤（完整文件准备好之后再替换目标路径）。生产者把实际载荷写进 memfd，即可以用文件描述符操作的内存文件，按 4096 字节为一页补齐内核计费长度，给文件加上禁止缩小、增大和写入的封印。随后，通过 ABI（用户程序和内核共同遵循的二进制接口）导入传感缓冲，申请代表使用中引用的租约，并查询实际计费量。发布逻辑从同一个已封印文件中读出原始长度，排除页尾补齐数据，归还租约和缓冲句柄。成功后另外保存摘要和计费回执。[发布代码](../../../platform/guest/managed_sensor.py) · [取帧能力接线](../../../platform/guest/patches/ability/managed-sensor.opt-in.patch) · [镜像打包入口](../../../platform/guest/prepare.py)

试次 1 使用保留的 Opt1 对照种子复制出独立镜像，使用一颗虚拟处理器、4096 MiB 内存和 3 秒求解预算。相机所在场景和机器人七项能力正确启动。通过原 Pilot 调用真实 CaptureRGBD，执行编号 `debug-5aadea6c-2d3a-4c36-8e31-86da16a88437`。在设置文件封印时，客户机的 Python 标准库未导出 `F_ADD_SEALS` 常量；该能力中断，内核传感缓冲占用峰值保持为零。试次 2 使用目标系统已定义的文件控制命令号 1033 和封印位，仍执行内核封印操作。首批失败保留。试次 1 调用与前后计数（本机 `build/bench/D2-opt2-buffer-r1/capture-result.json`） · 试次 1 客户机释放（本机 `build/bench/D2-opt2-buffer-r1/exp_a/scene-release.json`）

试次 2 从同一份原始种子独立启动。真实相机调用 `debug-f72f903c-4579-438c-9ebb-ddc05cfde009` 成功返回。彩色图像为 31,384 字节，内核计费 32,768 字节；深度图像为 5,435 字节，计费 8,192 字节。导入计数由 0 增至 2，传感类配额峰值为 32,768 字节，两帧按顺序处理。调用后传感类在用字节数和作业租约均回到零，设备总对象数回到调用前的 1。独立读取发布目录，对两个工件重新计算 SHA-256（内容摘要），均匹配各自的内核缓冲发布回执，并匹配本次执行编号派生的交换路径。这些数据证明真实取帧已走内核缓冲。随后在同一配置启动标准自然语言四步搬运，另行测量原工作流是否主动使用相机。能力结果与设备计数（本机 `build/bench/D2-opt2-buffer-r2/capture-result.json`） · 逐帧句柄、租约与内容核验（本机 `build/bench/D2-opt2-buffer-r2/verified-camera-artifacts.json`）

单项验证使用独立的复制镜像，运行相同的能力入口。工作目录为仓库根目录。第一个参数是新试次编号，已使用过的试次目录会保留。下面以编号 3 举例。预热结束后，采集脚本发出彩色及深度图像请求，保存原始能力返回值、执行编号及设备计数。

```bash
python3 build/bench/D2-opt2-integration/stage_sensor.py 3
python3 build/bench/D2-opt2-integration/capture_smoke.py /tmp/eos-opt2-buffer-r3
python3 build/bench/D2-opt2-integration/verify_sensor_receipts.py /tmp/eos-opt2-buffer-r3
python3 -m json.tool build/bench/D2-opt2-buffer-r3/capture-result.json
python3 build/bench/D2-hwaccel-verification/release.py /tmp/eos-opt2-buffer-r3 --fault-only
```

独立 Opt2 和联合组的整组实验仍在等待机制逐项验收。当前单项归档不计入自然语言搬运、完整消融（依次关闭各机制后重测）或同规格 Linux 对照的正式分母。

## 标准搬运是否实际走过图像缓冲

仅启用受管图像发布的试次 2 在真实 DeepSeek Flash 指令下完成了四步，四个子任务均有独立执行编号。端到端为 226.59 秒，首次运动在 31.24 秒，箱体最大抬升 316.70 毫米，双侧持续接触 58.09 秒，释放后连续稳定 40.11 秒，最终水平误差 1.253 毫米。单项取帧结束时导入累计数为 2；从提交自然语言指令到终态，计数由 2 增至 23，新增 21 个缓冲。调用结束后，传感类在用字节、在途租约和待关闭对象均为零。这是在本次独占场景的完整工作流区间内测得的设备计数。独立相机试验逐帧验证了工件，本次窗口计数本身不能为 21 次导入逐一指定消费动作，也不能证明定位算法从像素计算位姿。同期调度作业完成数、加速终态数均无增量。四个执行编号及严格验收（本机 `build/bench/D2-opt2-buffer-r2/transport-validation.json`） · 设备前后读数（本机 `build/bench/D2-opt2-buffer-r2/transport-mechanisms.json`） · 自然语言及物理结果（本机 `build/bench/D2-opt2-buffer-r2/transport/round-01/result.json`） · 场景释放（本机 `build/bench/D2-opt2-buffer-r2/exp_a/scene-release.json`）

## 第二项改动与验证范围

打包选项 `--compat managed-threads` 将 StarryOS 原有的 libembodied（具身设备 C 调用库）编译进能力包。能力处理函数在执行导航跟随、机械臂运动、取帧或定位时，直接从当前线程登记，标记作业开始和结束，并在返回后撤销登记。普通抓取控制回调分配 HC（硬关键控制）画像，感知回调分配 SC（软关键感知）画像。本轮预约周期和截止期均取 20 毫秒；控制的常态和高负载预算分别取 2 和 4 毫秒，感知分别取 2 和 3 毫秒。这是本次验证采用的预算参数，20 毫秒不表示传感器真实出帧间隔。求解器自身的 3 秒预算不变。申请被拒时保留原操作，并记录内核错误；此类回执按“未取得调度保护”统计。紧急保持命令仍可直接下发。独立打开图像缓冲选项不应用这些调度补丁。当前验证覆盖工作线程上的能力回调，宿主物理引擎和客户机的所有后台线程不在该范围。[线程登记及回执](../../../platform/guest/managed_threads.py) · [能力接入点](../../../platform/guest/patches/ability/managed-threads.opt-in.patch) · [内核登记与撤销](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/sched/registry.rs)

第二项试次 1 的独立取帧已完成。相机能力执行编号 `debug-84c5eac2-ef7c-4b37-aa90-377e2f56869d` 同时对应两张经核对的图像和一条调度回执。客户机进程 298 的实际线程 405 登记为 SC，作业开始、结算和撤销登记均成功。内核按线程处理器时间计账的作业数从 0 增至 1，超预算次数亦由 0 增至 1，模式从常态转为高负载状态。回调起止的单调时钟相差 4.02 秒。此次登记跨越完整能力回调，20 毫秒的预约周期与整次取帧墙钟时长含义不同。超预算说明还需核验作业计账边界及预算，不能据此宣称性能改善。已在同一客户机继续执行标准自然语言搬运，结果如下。同一执行的调度回执（本机 `build/bench/D2-opt12-threads-r1/scheduler-smoke.json`） · 取帧前后内核统计（本机 `build/bench/D2-opt12-threads-r1/capture-result.json`） · 图像完整性（本机 `build/bench/D2-opt12-threads-r1/verified-camera-artifacts.json`）

在保留本机基线种子和打包依赖时，可以从仓库根目录运行下列命令；数字表示一个尚未使用的独立试次。首条命令复制镜像、加入两个可独立选择的功能并预热。第二条先核对单次取帧和调度证据，再提交自然语言搬运，收回逐次线程记录，随后释放客户机。脚本读取项目现有的本机凭据文件。

```bash
python3 build/bench/D2-opt2-integration/stage_threads.py 2
python3 build/bench/D2-opt2-integration/verify_threads_workflow.py /tmp/eos-opt12-threads-r2
```

### 第二项试次 1 的完整搬运

四个技能执行均完成。耗时 273.39 秒，最大抬升 316.77 毫米，双侧连续持物 121.30 秒，释放后稳定 46.36 秒，水平误差 0.134 毫米。通过服务器动作事件中的能力调用编号，与客户机线程回执逐一关联，44 个能力调用均可归属到本次工作流的四个技能执行编号。26 次感知回调包括取帧 21 次和定位 5 次；18 次控制回调包括跟随路径 2 次、移动末端 13 次、持物抬升 2 次、回到指定姿态 1 次。44 次都完成登记、开始、结束及撤销，设备按线程处理器时间结算 44 次，按墙钟回退 0 次，场景释放前无新增遗留登记。相同时间窗口有 21 次图像缓冲导入。该组仍缺少真实能力排队仲裁与消费端的逐帧门控。工作流关联与物理验收（本机记录）<!-- build/bench/D2-opt12-threads-r1/scheduler-workflow-validation.json --> · 能力编号与动作事件（本机 `build/bench/D2-opt12-threads-r1/ability-invocations.jsonl`） · 场景释放（本机 `build/bench/D2-opt12-threads-r1/exp_a/scene-release.json`）

**预算判定存在口径问题。** 本次 44 次都被标为超预算。内核记账层将整次能力调用的墙钟时长与单周期高预算比较，同时要求累计处理器时间达到该预算的 80%；模式层使用传入的整次墙钟时长计算超出比例。回执显示取帧的中位墙钟时长约 123 毫秒，末端动作约 3.47 秒，两者都跨过多个 20 毫秒预约周期。计数能证明登记和结算生效，不能证明 44 次都在某一个 20 毫秒窗口违反预算。对照的 226.59 秒和本次的 273.39 秒各只有一箱，先前独立取帧已使调度模式切换，两点无法估计收益。[计账判定](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/sched/accounting.rs) · [模式更新](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/sched/mode.rs)

## 设计稿逐节核对与正式工况分母

第 0 节表中的 HC（硬关键运动控制）示例要求 20 毫秒周期、10 毫秒高预算和 64 KiB 控制缓冲；SC（软关键感知）要求 33 毫秒周期，另列出 GetRobotState（读取机器人状态）和安全保持线程。当前第二项试次采用的 HC 高预算 4 毫秒、SC 周期 20 毫秒及高预算 3 毫秒是诊断配置。在业务入口登记一次覆盖整次能力调用，仍缺逐控制周期的计划释放、实际启动与结束记录。历史组的登记次数以及本次 44 次调用均不能代替第 1 节要求的周期唤醒指标。三组既有运行结果和两组新增正式分母分别归档。

| 设计稿第 2–3 节 | 每个待测配置的工作负载与最低重复要求 | 尚需验收的证据 |
|---|---|---|
| A 分段耗时 | 真实 DeepSeek 单箱至少 5 轮；空载、四类并发干扰下固定四步搬运至少 10 轮，单步至少 30 轮 | 云端首字、完整计划、审批、首动、本地编排和物理终态分开计时 |
| B 四步搬运与连续链 | 每种负载 10 次四步，另做 5 条连续两箱链；链中保留同一客户机和 Pilot | 两箱分别有四个执行编号，保存每步状态、轮间场景代数、路径、接触和释放 |
| C 视觉 | 用户态检查和内核检查分别做 10 轮，附 Linux、Fair 对照；正常取帧与插入 2.2 秒延迟的条件可区分 | 动作消费的帧号、年龄、超龄拒绝、保持响应与实际位移；上限 1.5 秒 |
| D 分级配额与仲裁 | 带干扰四步搬运，全开及 CS（关闭模式联动）、CM（关闭过载缓冲拒收）、CA（纯先进先出仲裁）各 30 轮，并有 Fair 对照 | 提交、获准、实际计算、截止期与唯一终态；队列顺序、槽位回收和模式恢复；独立 Opt2 未触发的调度联动须标为未触发 |
| E 轨迹与调度 | 带干扰空载、携物导航各 10 轮，单关节定位 30 轮 | 20–50 赫兹物理轨迹、唤醒计划与实际时间，分别计算加加速度与调度抖动 |
| F 故障 | 途中急停、Pilot 断线重连、视觉卡顿、含糊或越界输入四类各至少 10 次 | 急停后滑行小于 5 毫米；原执行编号续跑且零重复；过期帧零误动；含糊或非法输入在动作前被拦截 |
| 第 4 节同规格对照与第 5 节统计 | Linux 与 StarryOS 客户机同核数、内存、虚拟化模型；固定种子、交替运行；独立整箱每组至少 10 轮 | 保存宿主、内核、镜像、参数、场景代数和每轮初始调度模式。每个失败进入分母 |

S4 的四类干扰分别为四路计算线程、低关键 1 MiB 内存突发、低关键规划作业和网页快照/模型下载。第 5 节另列双核内存问题以及多核调度亲和性要求；当前单虚拟核可以测同核竞争，多核隔离和多核可扩展性仍缺测。第 6 节将全机制业务接线列在正式消融和同规格性能归因之前。诊断试次保留在各自目录，暂不计入上表的正式轮数。

### 第二项试次 2 的编译与视觉时钟核对

为核对“整次回调超预算”和“周期预算实际耗尽”，新增只读内核接口，取得调用线程的累计处理器时间和 CBS（每周期补充预算的调度器）真实耗尽计数。保持试次 1 的预算、原始过载判定与试算参数，分别在实际能力开始、结束时采样，并按能力调用编号关联技能执行。第一次编译在最终链接时因 WSL 内存耗尽而中断；该失败发生在客户机启动前，不计为搬运失败。第二次编译使用相同的完整链接时优化和单编译任务，临时增加 3 GiB 编译用交换空间，监督脚本在退出编译时撤下并清理该文件，再允许启动实验。编译失败原始日志（本机 `build/bench/D2-opt2-integration/budget-kernel-r1/build.log`） · 系统内存终止记录（本机记录）<!-- build/bench/D2-opt2-integration/budget-kernel-r1/oom-events.log --> · 独立重试目录（本机 `build/bench/D2-opt2-integration/budget-kernel-r2`）

视觉取时另有可重现的差异。缓冲试次 2 彩色图像的工件时间为 16:38:54.833909 UTC，包裹它的观测记录时间为 16:38:54.077797 UTC，相减会得到负 756.112 毫秒。调度试次 1 的同类差值是负 103.912 毫秒。宿主运行时把传感器帧放在按代数与序列标识的共享最新帧缓存里，SDK（机器人软件开发包）从 HTTP 响应头取得生产者时间，缺少该字段时会回退到客户机当前时间。因此，把发起取帧或成功收到响应的时刻当成采集时刻，会低估缓存帧的年龄；直接相减两个系统的日期时间也会产生负值。正式视觉实验仍缺能把同一帧的采集、使用和运动发出关联起来的可比较时钟。缓冲试次的两个时间字段（本机 `build/bench/D2-opt2-buffer-r2/capture-result.json`） · 调度试次的两个时间字段（本机 `build/bench/D2-opt12-threads-r1/capture-result.json`）

### 第二项试次 2 的实测结果

诊断内核编译成功，撤下临时交换空间后，使用 1 个 KVM 虚拟处理器（硬件辅助虚拟化）、4096 MiB 内存和原 3 秒求解预算启动。客户机内核摘要匹配打包记录。独立相机调用在实际工作线程内耗尽 13 次周期预算，并发布通过字节校验的彩色与深度两帧。此后开展的单箱 DeepSeek 自然语言搬运四步全部完成，工作流编号为 `wf-c0a2c240-2a26-4fec-aed3-3903ac576c5a`。端到端耗时 288.79 秒，首次运动在 22.89 秒，5745 个轨迹样本记录到最大抬升 316.72 毫米、双侧持物连续 136.83 秒，释放后稳定 53.82 秒，落点水平误差 1.886 毫米。场景和客户机均已释放。内核摘要（本机 `build/bench/D2-opt2-integration/budget-kernel-r2/kernel.json`） · 宿主恢复（本机记录）<!-- build/bench/D2-opt2-integration/budget-kernel-r2/host-restored.json --> · 本轮四步、物理轨迹指标及调度回执（本机记录）<!-- build/bench/D2-opt12-threads-r2/scheduler-workflow-validation.json --> · 场景释放（本机 `build/bench/D2-opt12-threads-r2/exp_a/scene-release.json`）

| 能力入口 | 与本轮动作匹配的回调数 | 周期预算实际耗尽次数 |
|---|---:|---:|
| CaptureRGBD | 21 | 130 |
| LocateObject | 5 | 21 |
| FollowRoute | 2 | 20 |
| MoveEndEffector | 13 | 3777 |
| LiftHeldObject | 2 | 456 |
| MoveToPosture | 1 | 52 |

旧的整次回调超预算计数为 44，新增调度器读数显示，44 个回调全部至少耗尽一次当期预约，合计 4456 次。13 次末端运动占 3777 次，约 84.8%。本轮证实这些长回调确实消耗了周期预算。一次调用可以跨过多个周期，计数不提供计划唤醒时刻或物理命令截止期，因此不能用 4456 次计算控制周期违约率。同期缓冲导入增加 21，全部 44 个回调均可关联到四个技能执行编号，核算使用线程 CPU 时间，登记拒绝和遗留登记均为零。试次 1 与 2 各只有一箱，不能据此估计加装观测的速度代价。每次回调的线程 CPU 时间与周期计数（本机 `build/bench/D2-opt12-threads-r2/callback-budget-analysis.json`） · 设备前后对照（本机 `build/bench/D2-opt12-threads-r2/transport-mechanisms.json`）

试次 3 在同一诊断内核上按设计稿调整预约参数。控制线程高预算由 4 改为 10 毫秒，周期仍为 20 毫秒；感知线程周期由 20 改为 33 毫秒，高预算仍为 3 毫秒。每个线程的低预算保持 2 毫秒，动作、场景和运动学求解预算沿用试次 2。此对照检验的是整套预约参数，单轮结果不能单独区分调整控制预算和感知周期的贡献。

### 第二项试次 3 的实测结果

| 同一内核、同一条自然语言指令，每种配置实跑一箱 | 试次 2，诊断预约参数 | 试次 3，设计稿预约参数 |
|---|---:|---:|
| 四个技能终态完成 | 4/4 | 4/4 |
| 从提交指令至终态（秒） | 288.79 | 247.75 |
| 首次实际运动（秒） | 22.89 | 21.41 |
| 最大抬升（毫米） | 316.72 | 316.66 |
| 双爪抬升持物最长连续时间（秒） | 136.83 | 75.15 |
| 释放后稳定（秒） | 53.82 | 41.38 |
| 最终水平落点误差（毫米） | 1.886 | 1.578 |
| 加速度变化率的均方根（米/秒³） | 5.87 | 6.00 |
| 完整关联业务的调度回调 | 44/44 | 44/44 |
| 旧计账规则标记的超预算回调 | 44 | 44 |
| 周期预算至少耗尽一次的回调 | 44 | 43 |
| 实测周期预算耗尽总次数 | 4456 | 1476 |

试次 3 的工作流编号为 `wf-d727add8-8f91-4274-b027-310d8c0dd3e3`。18 次运动和 26 次感知均在相应线程获得设定的预约参数。试次 3 比试次 2 少用 41.03 秒，预算耗尽次数少 2980 次。取样回执中有一次 FollowRoute（底盘跟随路径）的耗尽增量为零，线程 CPU 增量为 36.17 毫秒，整次回调墙钟为 228.99 毫秒。这一例可区分整次回调越过单周期预算与周期服务器实际耗尽。两轮均通过接触、抬升、释放和落点验收，轨迹加速度变化率的均方根并未同步下降。单轮无法将耗时差因果归于预约参数，也不能据此估计高干扰条件下的违约率。设计参数实读（本机 `build/bench/D2-opt12-threads-r3/profile-verification.json`） · 44 个能力的执行归属与物理轨迹（本机记录）<!-- build/bench/D2-opt12-threads-r3/scheduler-workflow-validation.json --> · 逐线程的预算读数（本机 `build/bench/D2-opt12-threads-r3/callback-budget-analysis.json`）

## 第三项改动与验收条件

新加速接口复用现有单执行槽和有界队列，向真实能力线程授予执行权。PlanRoute（规划底盘路径）与 GenerateCandidates（生成抓取候选）以 AI 规划类别申请，MoveToPosture（计算或下发姿态）以硬关键控制类别申请。原有软件定时任务保留在同一队列。真实任务只有在获得运行槽后才调用原能力代码，按实际计算或命令提交结果由原线程确认结束并回收句柄；后续物理动作还需独立验收。调度按关键性、绝对截止时间、提交序号排序，消融位 4 切换为先进先出。诊断阶段给仲裁任务设 60 秒相对截止期，保留应用侧原版 3 秒运动学求解预算。内核分别统计实际获准、返回和当前槽位占用。[队列与生命周期](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/accel/mod.rs) · [真实能力接线](../../../platform/guest/managed_accel.py)

第一轮在关闭关键线程调度、保留图像缓冲的独立配置上验证。先通过 Pilot 连续调用 33 次真实路径规划，逐次核对授权、执行、终态及回收，再提交标准四步自然语言指令并核对所有规划作业与实际技能的关联。仅有编译结果或预热通过时，这一项仍记为缺测。该阶段尚未启用消费端视觉新鲜度门控。背景任务与多个关键任务同时等待、先进先出消融、运行中取消及过期情况仍需独立试验证据。

### 连续 33 次真实路径规划

在同一台 StarryOS 客户机、同一场景、未重启能力进程的条件下，Pilot 连续提交了 33 次真实 PlanRoute。每次业务调用均能匹配唯一的内核作业编号，授权计数从 0 增至 33，实际回调返回计数从 0 增至 33。全部 33 次在授权后开始运算，获得成功终态，并回收句柄。每次完成后读取的槽位占用均为零；第 33 次也成功，验证了这个调用路径可以复用有 32 个槽位的队列。执行规划回调的墙钟中位数为 61.12 毫秒，线程自身 CPU 时间中位数为 16.48 毫秒（33 次有效采样）。此处测量单个串行规划入口；并发排队顺序、抓取候选、姿态计算和物理搬运另行验证。全部作业回执与设备计数（本机 `build/bench/D2-opt2-worker-r1/slot-reuse.json`） · 第 33 次实际调用（本机 `build/bench/D2-opt2-worker-r1/route-33.json`）

### 四步自然语言搬运中的真实仲裁

同一台客户机接收真实 DeepSeek Flash 单箱指令后，四步工作流 `wf-eedfa7d8-5819-4b75-b0a2-5b347c61eca8` 完成。耗时 208.70 秒，首次运动在 24.40 秒，最大抬升 316.77 毫米，双侧持物最长连续 89.92 秒，释放后稳定 36.99 秒，水平落点误差 1.281 毫米。仿真记录包含 4119 个轨迹样本。两次 PlanRoute、一次 GenerateCandidates 和一次 MoveToPosture 都能用能力调用编号关联到各自的技能执行编号，且各有唯一内核作业编号。四次授权、四次实际返回、四次成功终态，回收后槽位占用为零。同期受管图像导入增加 21 次、专用调度作业完成数增加 0 次。这次运行覆盖受管图像和规划仲裁，视觉门控尚未启用；两组新增配置的正式实验分母维持原数。四步原始结果（本机 `build/bench/D2-opt2-worker-r1/transport/round-01/result.json`） · 逐作业回执及物理验收（本机 `build/bench/D2-opt2-worker-r1/worker-workflow-validation.json`） · 客户机和场景释放记录（本机 `build/bench/D2-opt2-worker-r1/exp_a/scene-release.json`）

下一个独立试次复用已核验的只读基础镜像，用 QEMU（虚拟机程序）的临时写入层启动。两个后台作业分别计算同一张真实 16 位深度图像中一米、两米以内的有效像素数。为使到达顺序可复核，第一个后台作业在独立同步点等待另一个后台作业和业务 PlanRoute 同时入队；同步等待不计为图像计算耗时。两种仲裁方式分别保存三个作业的提交、返回和队列占用，核对优先级排序与纯先进先出排序是否产生预期差别。这是受控排序试验，正式带干扰搬运及消融另行统计。

### 并发规划与先进先出对照

两种配置各实测一次。每次都有三个作业同时占用队列。第一个后台作业持有执行槽，第二个后台作业先排队，随后才提交实际 PlanRoute。关键性排序下，路径规划作业 3 先于后台作业 2 完成；打开纯先进先出消融位 4 后，后台作业 5 先于路径规划作业 6 完成。路径规划的提交至返回分别为 154.37 和 278.57 毫秒。两轮使用同一深度图，两个阈值计算分别得到 0 和 74,595 个有效近距像素。在每种配置下，三个作业均达成功终态并归还全部槽位，最终读回消融值为 0。这证明指定竞争顺序下的选择策略可以改变实际业务完成顺序；每种策略一个样本，不估计正常运行延迟的分位数。关键性排序原始时序（本机 `build/bench/D2-opt2-contention-r1/priority/ordering.json`） · 先进先出原始时序（本机 `build/bench/D2-opt2-contention-r1/fifo/ordering.json`） · 同帧与消融复位核对（本机 `build/bench/D2-opt2-contention-r1/comparison.json`）

## 第四项改动：在实际取帧处记录时钟

原宿主在图像渲染、压缩之后才填写日期时间。新的可选宿主补丁在 MuJoCo 的物理锁内、复制用于渲染的状态前，记录宿主单调时钟；图像随原有缓存返回，响应还携带同一宿主时钟的应答时刻和场景实例编号。两者相减就是该帧在宿主发回应答时的年龄。客户机记录请求发出和读取完毕的两个本地单调时钟值，分别减去上述年龄，得到该帧采集时刻在客户机时钟下的保守区间。区间宽度等于这次请求的来回时间，后续 1.5 秒门控可用较早端计算最大可能年龄。该换算假设一次请求窗口内两边的单调时钟以相同速率推进；这里不使用两台系统的日期时间差。试次采用同版本宿主程序的隔离副本，共用原资产和物理参数。此步验证目标是对真图像、工作流和采集时间逐一关联；门控与实际保持另测。[宿主采集时间补丁](../../../platform/guest/patches/runtime/native-camera-clock.patch) · [SDK 取帧时间接口](../../../platform/guest/patches/ability/native-camera-clock.opt-in.patch) · [客户机图像回执](../../../platform/guest/managed_vision.py)

### 真图像取时的首次核验

同一次真实相机能力返回的彩色、深度图均匹配发布文件摘要、场景编号和帧序列。以下时间均来自相应帧回执。

| 传感器 | 序号 | 宿主应答时距物理状态采集（毫秒） | 客户机请求往返（毫秒） |
|---|---:|---:|---:|
| camera.rgb | 1 | 1638.34 | 3234.52 |
| camera.depth | 1 | 56.67 | 523.99 |

首张彩色图在宿主发回应答时已超过 1.5 秒阈值；如果将客户机收到成功响应的时刻当成采集时刻，这次过期会漏检。该轮只测时钟，尚无超龄动作或实际保持的验证结论。两张原始图像的时钟及摘要（本机 `build/bench/D2-opt2-frame-clock-r1/clock-smoke.json`）

### 完整搬运的采集时钟验证

DeepSeek 的四步搬运在 190.55 秒完成；首次运动 25.90 秒，抬升 316.79 毫米，双侧持物最长连续 78.35 秒，释放后稳定 31.14 秒，水平落点误差 1.443 毫米。21 张发布的真实图像都匹配到了同一工作流中的取帧调用编号和技能执行编号，场景与轨迹代数一致。宿主发回应答时，图像年龄的中位数为 731.62 毫秒，范围为 362.76 至 905.77 毫秒。采集时刻在客户机时钟上的区间宽度中位数为 15.69 毫秒。这组数据说明各帧到达发布端时有多旧；本轮尚未以帧龄拒绝动作。逐帧时钟与采集、动作归属（本机记录）<!-- build/bench/D2-opt2-frame-clock-r1/clock-workflow-validation.json --> · 搬运终态与轨迹读数（本机记录）<!-- build/bench/D2-opt2-frame-clock-r1/transport/round-01/result.json -->

## 第五项改动：消费图像时的内核门控

新增内核调用号 49，在原有 1.5 秒阈值基础上检查帧采集时间的上下界、代数和序号，分别累计允许与拒绝次数；旧调用号 48 继续服务原有观测客户端。路径有两处接入：LocateObject 从场景真值解析对象位姿之前，以及机器人 SDK 发送真实运动命令之前。各消费点读取对应场景的一张真实深度帧，核对场景、代数、格式和受管缓冲摘要，再检查保守年龄。深度图需要含有效非零样本；定位位姿仍来自仿真场景，不能把这项检查解释为从像素估计箱体位姿。任务调用编号、运动命令号和宿主实际接收记录用于区分检查已执行、命令已送达和物理动作已发生。急停与保持使用原专用路径。

门控诊断先对真实 FollowRoute（底盘跟随路径）取得的那张帧注入 2.2 秒传输延迟，核对内核拒绝增量、保持确认、宿主是否收到同一条运动命令和完整底盘轨迹。随后撤下延迟并保留门控，运行同一标准自然语言搬运以获得正常下发对照。两项仅在实际结果归档后计入诊断结论。[门控代码](../../../platform/guest/managed_gate.py) · [运动与定位调用点](../../../platform/guest/patches/ability/native-frame-gate.opt-in.patch) · [内核接口](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/abi.rs)

### 过期运动命令的保持与位移实测

本次为独立 Opt2 的门控诊断，关键线程专用调度关闭。首次真实路径跟随命令收到内核拒绝，机器人回报已进入保持。轨迹采样器遗漏场景编号，导致整段轨迹缺失。第二次在发送命令前退出，原因是快照以列表返回机器人，预检却按编号索引字典。修复采样器的场景绑定及机器人编号查找后，在同一客户机和场景另建第三个试次。前两次的日志与已产生的原始回执均已保留。首次运动回执（本机 `build/bench/D2-opt2-frame-gate-r1/stale-motion/receipts.json`） · 第二次预检错误（本机记录）<!-- build/bench/D2-opt2-integration/frame-gate-r1-sampler-retry.log -->

第三次向运动边界实际使用的深度帧注入 2.2 秒延迟。帧号 2710，采集距检查为 2.476 至 2.487 秒，超过 1.5 秒阈值。内核拒绝计数增加 1，宿主收到匹配运动命令 0 条，保持请求往返 64.40 毫秒。命令前后共 122 个轨迹点，最大采样间隔 50.76 毫秒，底盘最大平移 0.000 毫米，最大偏航 0.000 毫弧度。该读数验证静止底盘受过期命令触发时维持原位；携箱行进中的紧急制动距离另按故障实验测量。随后撤下延迟注入，保留内核门控，正常自然语言单箱独立记录。判定和执行编号（本机记录）<!-- build/bench/D2-opt2-frame-gate-r1/stale-motion-r3/verification.json --> · 底盘轨迹（本机记录）<!-- build/bench/D2-opt2-frame-gate-r1/stale-motion-r3/trajectory.jsonl -->

### 正常四步搬运及夹爪线程的回执归属

独立 Opt2 在内核门控开启、延迟注入关闭的条件下完成了一次真实 DeepSeek Flash 单箱。四个技能均完成，用时 190.59 秒，抬升后双爪连续接触 80.00 秒，释放后稳定 21.54 秒，最终水平误差 3.121 毫米。该轮有 21 张工作流相机图和 29 次内核门控（24 次运动、5 次定位），全部获准。图像导入计数增加 50，规划仲裁获准与完成各增加 4，专用调度作业完成数增量为零。此次运行是机制诊断。四步执行编号和物理轨迹读数（本机记录）<!-- build/bench/D2-opt2-frame-gate-r1/transport/round-01/result.json --> · 门控和内核计数（本机 `build/bench/D2-opt2-frame-gate-r1/frame-gate-workflow.json`）

逐条核对命令编号、机器人、场景及代数后，24 条运动命令全部在 MuJoCo 宿主收到。首次核验只有 18 条同时具有客户机原生能力调用编号和宿主回执。余下 6 条涉及张开、闭合和释放夹爪：能力处理程序在线程池下发左右爪命令，线程池中的任务没有继承调用方的上下文变量，门控留下的任务名和调用编号为空。通过原始工具命令编号可追溯到对应抓取或放置技能。原验证结果保留为失败。修补方式是分别将调用方上下文复制到每一个夹爪工作线程，保留原并发执行和物理参数，并在独立试次复测。六条动作归属复核（本机记录）<!-- build/bench/D2-opt2-frame-gate-r1/gripper-attribution-review.json --> · [工作线程补丁](../../../platform/guest/patches/ability/native-frame-gate.opt-in.patch)

### 两个新组的正式采样计划

每组分别建档。固定四步同一试次同时满足分段时延和任务成功率条件时，用同一原始编号关联 A、B 两项。连续链的统计单位是一对不重启客户机的搬运；独立单箱单独计数。下表给出目标轮数，机器可读表另存每格的实跑、通过、失败与缺测。[逐格计划与分母](../实验数据/d2-opt2-matched/D2-opt2-integration/formal-matrix.json)

| 实验 | 每个新组的采样目标 |
|---|---|
| A 分段时延 | 空载和四类干扰并发分别测自然语言单箱 10 轮（实时模型条款最低 5 轮）、固定单箱 10 轮、七类单能力各 30 次。其中路线规划与关节定位是 A 指定单项。 |
| B 连续搬运 | 每种负载下固定单箱 10 轮，另测 5 条双箱链，每链八步。 |
| C 视觉新鲜度 | 用户态与内核门控各 10 轮，记录正常帧及同一观测延迟 2.2 秒时的动作与保持，同时核对 Linux 和 StarryOS Fair 对照。 |
| D 竞争与消融 | 满载固定搬运，每个配置 30 轮。CS 关闭模式向资源策略的联动，CM 关闭过载时对后台缓冲的拒收，CA 将加速队列改为先进先出。 |
| E 闭环节拍 | 满载空载导航与携物导航各 10 轮，交替执行，另测关节连续定位 30 轮。记录每轮控制周期、运动轨迹和宿主采样间隔。 |
| F 异常安全 | 携物中急停、执行时断线重连、视觉卡顿、含糊与非法输入四类各至少 10 次。澄清、参数拦截和实际动作分别记录。 |

S4 的四类同时干扰覆盖处理器竞争、后台缓冲申请、低关键规划作业以及网页快照和模型下载。单箱诊断与正式样本分别归档。横向比较绝对耗时时需核对 Linux 客户机与 StarryOS 客户机的处理器核数、内存、虚拟化加速方式和负载。

### 夹爪回执修复后的实测

新客户机上，独立 Opt2 用 191.60 秒完成单箱，首次运动 29.32 秒（从该轮自然语言试验的提交计时点起算），最大抬升 316.78 毫米，双爪持物 81.36 秒，释放后稳定 31.24 秒，落点误差 1.540 毫米。24 条运动命令全部能从原生门控回执追溯至能力调用、技能执行及唯一宿主命令。5 次定位也全部匹配。21 个工作流图像工件可追到采集调用，另有 29 次消费端取帧检查。4 项真实规划作业全部有内核获准、实际计算、终态与槽位回收记录；专用调度作业增量为零。相同启动配置下，另用 2.2 秒延迟试验确认一次拒绝、124 个轨迹点、底盘最大平移 0.000 毫米。独立无负载诊断各一轮，未加入正式样本。机制、工作流及四步执行编号（本机 `build/bench/D2-opt2-frame-gate-r2/mechanism-combination.json`） · 逐条门控（本机 `build/bench/D2-opt2-frame-gate-r2/frame-gate-workflow.json`） · 故障试次（本机记录）<!-- build/bench/D2-opt2-frame-gate-r2/stale-motion/verification.json -->

在抓取技能内，候选位姿生成明确引用了本轮定位返回的场景版本，后续抓前复核保留该目标版本，并读取了晚 22.641 秒的新场景版本。该时间差来自同一宿主的两次场景快照。每次实际下发动作另取深度帧并执行 1.5 秒门控；强制检查生成原候选的观测以及目标变化时重新核准，仍需独立验证。夹爪回执修复解决了工作流归属，不能据此把 24 次新帧核验当作 24 次原规划观测核验。定位、候选和抓前复核的版本关联（本机记录）<!-- build/bench/D2-opt2-frame-gate-r2/planning-reference-review.json -->

工作区可用以下只读命令复核已归档的单次机制诊断。命令依次给出验收结果、业务和物理终态。退出码 0 表示该次正常单箱达到脚本的核验条件，退出码 1 表示至少一条证据未满足；带延迟的对照是否另有实测由输出字段 `injected_stale_control` 标明。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
python3 scripts/bench/verify_mechanism_trial.py build/bench/D2-opt2-frame-gate-r2
python3 -m json.tool build/bench/D2-opt2-frame-gate-r2/transport/round-01/result.json
```

首次准备联合组时，已释放的物理服务仍有处于 TIME_WAIT（传输连接关闭后的等待状态）的套接字。预检用默认套接字绑定 18047 端口，得到错误号 98；此时尚未启动联合客户机，也没有搬运失败。实测该端口在开启地址复用后可绑定，且没有监听进程。复测前将预检改为按实际服务方式复用地址并尝试监听，继续保留共享场景与客户机独占检查。首次预检记录（本机 `build/bench/D2-opt12-frame-gate-r1/startup-preflight.json`）

### 联合开启后的首次真实自然语言试验

联合客户机通过七项能力预热，资源为 1 个虚拟处理器、4096 MiB 内存，虚拟化使用 KVM（Linux 内核提供的硬件辅助虚拟机），求解预算仍为 3 秒。对照与联合组的内核摘要相同。首个 CaptureRGBD 感知调用登记在执行该调用的线程上，周期 33 毫秒，高预算 3 毫秒。该调用跨越多个周期，内核共记录 14 次周期预算耗尽。在整次回调结算时，系统从正常模式 LO 进入过载模式 HI。两次切换恢复窗口各要求连续 4 个未超预算的作业。试次结束时仍在 HI。客户机及内核配置（本机 `build/bench/D2-opt12-frame-gate-r2/exp_a/boot-evidence.json`） · 相机实际线程回执（本机记录）<!-- build/bench/D2-opt12-frame-gate-r2/scheduler-before-transport.json -->

DeepSeek 工作流在 107.80 秒后失败。11 个不同的 PlanRoute 调用均被内核拒绝，返回错误号 122，即资源策略拒绝。业务期间，4 个感知回调都登记、执行及注销，均被整次回调记账标记超预算。加速槽位最终占用为零，路线规划获准次数为零。当前适配器把路线规划和抓取候选都列为 AI 类；HI 的原策略允许高关键控制和感知工作，拒绝 AI 与后台请求。第一个导航步骤即无法取得路线。物理记录中未出现首次运动，底盘路径为 0.000 米，箱体仅有初始落稳波动，未达到 80 毫米抬升阈值。没有进入抓取或释放；箱体在原处距目标约 1.208 米，不能作为放置误差统计。失败工作流和分阶段状态（本机记录）<!-- build/bench/D2-opt12-frame-gate-r2/transport/round-01/result.json --> · 十一条规划拒绝与模式（本机记录）<!-- build/bench/D2-opt12-frame-gate-r2/high-mode-route-failure.json --> · [仲裁分类](../../../platform/guest/managed_accel.py)

下一试次回到能完成搬运的独立 Opt2，测量客户机已有的夹爪安全反馈循环。原程序按 20 毫秒间隔等待再次读取夹持状态并判断是否仍满足接触条件。新增观察记录在真实循环内记录请求唤醒、执行区间和线程实际使用的处理器时间，保留原等待和接触判断。该循环在 StarryOS 客户机，MuJoCo 的底层物理积分在宿主。这项对照用于分清应按周期计费的实际工作，与持续数秒的整次能力回调。[观察代码](../../../scripts/bench/guest_feedback_trace.py) · [循环接入位置](../../../build/bench/D2-opt2-integration/feedback-loops.patch)

### 反馈测量中断与同镜像复测

独立 Opt2 首次反馈测量最后记录到第 4 步正在放置。该轮保留 2913 个物理采样点，其中 1682 点观测到双爪接触；导航至箱体、抓取、携箱导航三个技能已完成。重新检查时 WSL 已重新启动，原客户机和两个 MuJoCo 服务均已退出。原控制器未写出工作流终态，反馈周期记录也未从客户机导出。将本轮记为运行中断和最终释放缺测。现有日志无法确定 WSL 停止的触发原因。原始分步状态（本机 `build/bench/D2-opt2-feedback-r1/transport/round-01/runner.log`） · 中断记录（本机记录）<!-- build/bench/D2-opt2-feedback-r1/interrupted-before-verdict.json -->

复测前重新加载 Intel 硬件虚拟化模块并恢复实验账户对设备的访问，已验证能够创建虚拟机。共享物理服务按此前归档的程序摘要及资产路径重新启动。新试次使用原反馈镜像同一文件、独立的虚拟机写入层和新的场景。内核、单核、4096 MiB 内存、3 秒求解预算及过期门槛保持一致。镜像身份（本机 `build/bench/D2-opt2-feedback-r2/seed-reuse.json`） · 启动配置（本机 `build/bench/D2-opt2-feedback-r2/exp_a/boot-evidence.json`）

### 真实夹持反馈循环的对照读数

独立 Opt2 同镜像复测完成。工作流 `wf-96c0fa14-a9fb-426e-ba40-de9f5371d1ae` 的四步均成功，单箱耗时 185.42 秒，最大抬升 316.81 毫米，双爪抬升持物 76.23 秒，释放后稳定 30.67 秒，最终水平误差 1.577 毫米。12 段原有夹持保护循环产生 92 个真实读数，全数关联到技能执行。每段的首个读数直接执行，其余 80 个读数有明确的计划唤醒时刻。反馈线程每次实际使用处理器时间的中位数为 1.217 毫秒，唤醒延迟中位数为 0.303 毫秒。按原逻辑，完成一次读取和判断后才等待 20 毫秒，完整相邻采样间隔还包括前一次处理用时。单次物理试次无法估计多轮差异。逐段反馈读数（本机 `build/bench/D2-opt2-feedback-r2/feedback-during-transport.json`） · 与工作流关联的统计（本机 `build/bench/D2-opt2-feedback-r2/feedback-analysis.json`） · 机制及物理验收（本机 `build/bench/D2-opt2-feedback-r2/mechanism-combination.json`）

新的联合组试次将线程的处理器预留与应用作业起止分别记录。相机和定位保留 33 毫秒的原生调度预留，运动回调保留 20 毫秒预留；二者在整个处理期间仍受内核预算限制。每次夹持安全循环读取真实状态并完成判断时，才以一个 20 毫秒控制作业调用内核开始与结束接口。跨多个周期的图像请求仍记录累计处理器时长和内核真实预算耗尽次数。模式机继续按已提交的控制作业驱动，AI 类作业在 HI 仍被拒绝。这个差异会影响过载判定，必须在后续干扰与故障下单独验证。[线程预留与周期记账](../../../platform/guest/managed_cycles.py)

### 联合组按真实控制周期计账后的首次单箱

真实 DeepSeek Flash 工作流 `wf-74d3bc78-7353-4ba4-a1bc-cd32d5c43f76` 四步均完成，耗时 237.23 秒，最大抬升 316.79 毫米，双爪抬升持物 80.75 秒，释放后稳定 36.36 秒，最终水平误差 1.756 毫米。内核记录 26 次硬实时控制线程预留、26 次软实时感知线程预留，两类全部注销。79 次实际夹持反馈与 79 个内核作业逐个匹配，控制作业的过预算计数和周期预算耗尽增量均为零。四次规划作业均获准并完成。24 条运动命令均匹配到宿主回执，另有 5 次定位核验。联合组四步执行和机制验收（本机 `build/bench/D2-opt12-cycles-r1/mechanism-combination.json`） · 逐周期起止与计数（本机记录）<!-- build/bench/D2-opt12-cycles-r1/control-period-verification.json --> · 逐步物理轨迹（本机记录）<!-- build/bench/D2-opt12-cycles-r1/transport/round-01/s3-trajectory.jsonl -->

预热后的第一次相机调用仍实际耗尽了 14 次原生周期预算，保留了相机的限额。修正的是应用作业边界：四步流程开始和结束时均为正常模式，原先因把整次取图计为一个控制作业而出现的持续过载拒绝在这轮消失。独立对照为 185.42 秒，联合为 237.23 秒；各一轮诊断，仅证明两种机制组合都能完成搬运。联合组在过期视觉下能否保持、满载时是否改善尾延迟另按正式工况验证。同预算下的相机回执（本机 `build/bench/D2-opt12-cycles-r1/scheduler-before-transport.json`） · 原联合组的规划拒绝（本机记录）<!-- build/bench/D2-opt12-frame-gate-r2/high-mode-route-failure.json -->

#### 启动与复核这组试验

以下命令在指定 WSL 仓库执行。示例中的 2 是新的联合诊断试次编号，须选择本机尚未使用的编号。脚本启动独立的 StarryOS 客户机、匹配版本的宿主物理服务并走真实自然语言流程；凭据由已有本地读取机制取得。正式配对使用同一场景随机种子 7，每个组单独启动客户机。下列最后一条只读取分母与原始记录路径。常规打包入口已支持 `--compat managed-cycles`，会加入关键线程、缓冲、仲裁及门控所需的客户机模块；宿主相机源时钟和运动回执还需使用对应运行时补丁。五个接线文件经补丁重建后逐字节匹配本次实跑镜像。完整打包与全部工况仍待验证。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
python3 build/bench/D2-opt2-integration/run_periodic_trial.py 2
python3 scripts/bench/verify_mechanism_trial.py build/bench/D2-opt12-cycles-r1
python3 -m json.tool build/bench/D2-opt2-integration/formal-matrix.json
```

正式空载单箱入口为 `python3 build/bench/D2-opt2-integration/formal_live_pair.py 1`。它先登记配对顺序，逐组核对客户机资源、内核、原生门控、初始模式和场景种子。每组结束后核对实际场景代数、轨迹、作业、模型和物理终态，再进入下一组。工作流中断、物理失败或启动失败分别在试次目录保留。实跑数在终态归档后写入对应单元格。首对预登记顺序（本机 `build/bench/D2-opt2-integration/formal-live-idle-pair-01.json`）

### 正式配对首次启动的观测失败

独立组首次已通过场景种子、正常模式与资源预检。提交自然语言前，采集器读取空的反馈回执文件时连续两次未获得完整校验和。原串口记录显示客户机交互 shell 停在续行提示符，读取命令没有完整执行。该次的模型提交数、正式单箱实跑数均为零。重测改为先取得 shell 就绪回执，再让 shell 的 read 命令接收编码后的程序，最后验证整份返回数据的 SHA-256。一次中间尝试曾将程序拆成短行直接送入交互提示符，串口显示首行开头被提示符的光标查询吞掉，客户机 Python 收到残缺程序并报告语法错误；同时序列化同一客户机的回执读取。重测使用独立目录和同一份只读种子镜像。首次预检与失败记录（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r1/pre-submit-failure.json --> · [串口采集器](../../../build/bench/D2-opt2-integration/scheduler_receipts.py)

### 正式空载自然语言单箱，第 1 个配对

2026-12-11，两组分别从中文指令经 DeepSeek Flash 生成计划、审批、执行四项技能，直到箱体释放。每组 1 轮，使用相同的场景随机种子 7、1 个虚拟处理器、4096 MiB 内存、KVM 硬件虚拟化、3 秒求解预算，各自从低关键性模式开始。每轮重置后，全部轨迹样本属于各自场景的第 2 代。

| 组别 | 计划就绪（秒） | 首次物理运动（秒） | 输入到工作流完成（秒） | 最大抬升（毫米） | 抬升后双爪同时接触（秒） | 释放后连续稳定观测（秒） | 最终水平误差（毫米） |
|---|---:|---:|---:|---:|---:|---:|---:|
| Opt2 | 10.65 | 25.28 | 212.66 | 316.76 | 92.39 | 34.85 | 1.444 |
| Opt1+Opt2 | 14.85 | 35.68 | 230.61 | 316.70 | 96.53 | 39.86 | 1.379 |

两组各有 24 条运动命令与宿主回执逐一匹配，5 次定位通过新鲜度检查，4 个规划工作均获准且结束。每组内核接受 29 次视觉检查，导入 50 个缓冲对象。独立 Opt2 的内核周期作业完成数为 0。联合组登记并释放 52 次线程预留，65 个内核周期作业全部与真实夹持反馈循环匹配。本配对只验证空载正常帧，超龄拒绝和高负载恢复需另测。

本配对联合组多用 17.95 秒，最终水平误差小 0.065 毫米。每组仅 1 轮，尚不能估计稳定的组间差异。独立组前两次启动在提交模型前中断，原始记录保留；第 3 次启动才产生本表所列的正式轮次。

- 独立组工作流 `wf-e700df9c-f9bb-473c-bad7-b8f302e27602`。逐轮结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r1-a3/transport/round-01/result.json --> · 轨迹与稳定性核验（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r1-a3/clock-workflow-validation.json -->
- 联合组工作流 `wf-096475f3-8d27-45eb-95ad-ec902499f44d`。逐轮结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r1/transport/round-01/result.json --> · 轨迹与稳定性核验（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r1/clock-workflow-validation.json --> · 逐周期核验（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r1/control-period-verification.json -->

在仓库根目录运行 `python3 -u build/bench/D2-opt2-integration/formal_live_series.py` 可接续两组各 10 轮的空载配对。控制器按固定种子交替次序，逐轮核验后推进；遇到试次证据不全或机制核验失败即停下供复查。最新组别、组内轮次、启动尝试和箱次记在 当前试次（本机 `build/bench/D2-opt2-integration/formal-live-active.json`），正式样本记在 [工况台账](../实验数据/d2-opt2-matched/D2-opt2-integration/formal-matrix.json)。

### 第二个空载配对及后续独立轮次

| 配对 | 组别 | 计划就绪（秒） | 首次物理运动（秒） | 输入至完成（秒） | 最大抬升（毫米） | 抬升后双爪接触（秒） | 释放后稳定观测（秒） | 水平误差（毫米） | 内核周期作业数 | 原始证据 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 2 | Opt1+Opt2 | 9.43 | 25.68 | 268.66 | 316.80 | 126.15 | 46.12 | 1.194 | 83 | 逐轮原始结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r2/transport/round-01/result.json --> |
| 2 | Opt2 | 14.81 | 34.27 | 385.40 | 316.66 | 152.39 | 50.14 | 2.370 | 0 | 逐轮原始结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r2/transport/round-01/result.json --> |
| 3 | Opt2 | 18.81 | 35.97 | 232.30 | 316.75 | 91.46 | 26.41 | 1.462 | 0 | 逐轮原始结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r3/transport/round-01/result.json --> |

第 2 配对中，两组都完成四步搬运。独立 Opt2 用时比联合组多 116.74 秒。按工作流轮询首次观察到各步完成的时刻计算，独立组从首段导航结束至抓取结束为 172.1 秒，联合组为 84.0 秒，相差 88.1 秒，约占总差的 75%。两组等待模型计划就绪的差为 5.38 秒。分段边界受轮询间隔影响，耗时记录不足以单独识别慢因。独立组状态转换（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r2/transport/round-01/runner.log --> · 联合组状态转换（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r2/transport/round-01/runner.log -->

### 抓取候选规划采用的原始观测与首次接近动作

设计稿把视觉信息年龄定义为运动决策依赖的图像从采集到下发所经历的时间。复核选取每次抓取的首个候选规划与随后的首条机械臂接近命令。先用目标场景修订号找到规划引用的定位观测，再按工作流、技能执行编号、能力调用编号和宿主命令编号核实下发。客户机与宿主单调时钟的换算有误差，表中列出原定位帧年龄的上下界。最后一列时间是动作门控检查当次新采深度帧的年龄上界。区间单位均为秒。

| 配对 | 组别 | 规划开始时原帧年龄 | 规划结束时原帧年龄 | 机械臂下发检查时原帧年龄 | 新采安全帧年龄上界 | 原始证据 |
|---:|---|---:|---:|---:|---:|---|
| 1 | Opt1+Opt2 | 0.875–0.883 | 2.157–2.164 | 4.865–4.873 | 0.232 | 原帧、动作与宿主回执（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r1/candidate-approach-lineage.json --> |
| 1 | Opt2 | 0.958–0.964 | 2.439–2.444 | 5.900–5.905 | 0.076 | 原帧、动作与宿主回执（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r1-a3/candidate-approach-lineage.json --> |
| 2 | Opt1+Opt2 | 0.963–0.999 | 2.476–2.511 | 5.881–5.916 | 0.194 | 原帧、动作与宿主回执（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r2/candidate-approach-lineage.json --> |
| 2 | Opt2 | 0.921–0.933 | 12.048–12.060 | 30.082–30.094 | 0.564 | 原帧、动作与宿主回执（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r2/candidate-approach-lineage.json --> |
| 3 | Opt2 | 0.708–0.725 | 2.227–2.244 | 6.390–6.407 | 0.430 | 原帧、动作与宿主回执（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r3/candidate-approach-lineage.json --> |

所有列入表格的首次接近命令均有宿主接收回执。第 2 配对独立组最明显，候选计算开始时定位帧约 0.93 秒，计算结束时已超过 12 秒，下发时超过 30 秒。当次新采安全帧为 0.564 秒，满足 1.5 秒门槛，实际允许下发。回执只证实本次门控检查了新帧。旧候选在下发前是否仍与最新观测一致，当前链路缺少一次绑定候选及目标的复核。因此这些轮次计入空载搬运物理验收，保留为修复前对照；完整的原观测新鲜度验收仍缺测。空载观测不能代替 2.2 秒延迟、并发干扰下的故障注入，亦未据此计算陈旧感知误动率。

在仓库根目录执行 `python3 scripts/bench/trace_grasp_observation.py build/bench/D2-formal-live-idle-opt2-feedback-r2` 可重建各年龄区间、帧摘要和宿主回执。复测时须把规划采用的观测送至实际命令边界核验，过期后留存保持回执。若重新定位并验证原计划可继续使用，还须保留重新定位的帧、检验结果及随后实际下发的命令。

### 第 5 配对独立组的模型连接中断

| 配对 | 组别 | 物理验收 | 计划就绪（秒） | 首次物理运动（秒） | 输入至终态（秒） | 最大抬升（毫米） | 抬升后双爪接触（秒） | 释放后稳定观测（秒） | 放置误差（毫米） | 内核周期作业数 | 原始记录 |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 3 | Opt1+Opt2 | 通过 | 8.50 | 26.09 | 220.21 | 316.79 | 97.37 | 38.74 | 2.130 | 80 | 执行结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r3/transport/round-01/result.json --> · 物理轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r3/clock-workflow-validation.json --> |
| 4 | Opt1+Opt2 | 通过 | 10.47 | 38.93 | 254.27 | 316.79 | 107.47 | 38.69 | 1.905 | 79 | 执行结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r4/transport/round-01/result.json --> · 物理轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r4/clock-workflow-validation.json --> |
| 4 | Opt2 | 通过 | 10.61 | 24.16 | 200.36 | 316.80 | 85.08 | 31.90 | 1.533 | 0 | 执行结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r4/transport/round-01/result.json --> · 物理轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r4/clock-workflow-validation.json --> |
| 5 | Opt2 | 失败 | 12.61 | 26.79 | 108.32 | 316.84 | 21.51 | 0.00 | 未释放 | 0 | 执行结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r5/transport/round-01/result.json --> · 物理轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r5/clock-workflow-validation.json --> |

第 5 配对独立组收到了计划并完成审批，工作流 `wf-3ae262ec-8510-48f8-b249-e26c0692683b` 完成空载导航和抓取。准备第三步携物导航时，模型节点请求 DeepSeek 聊天接口返回 `unexpected EOF`（尚未读完响应，连接已关闭）。第三步没有技能执行编号，第四步随之停止。此前两个已提交的规划作业均获准并成功结束，视觉门控接受 16 次、拒绝 0 次。现有日志能定位失败发生在这次模型调用，无法判定连接由哪一端关闭。终态时箱体仍被夹持，距目的槽位 1211.24 毫米，放置误差无可测值。模型错误与子任务终态（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r5/transport/round-01/result.json --> · 失败归档和复测编号（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r5/failure-review.json -->

控制器现按工作流编号读取已诊断的正式失败并保留其分母席位。先完成该配对的另一组，再用相同的独立 Opt2 镜像、种子、资源和原版求解预算另开试次复测。复测拥有单独的工作流与结果，只用于判断连接能否恢复。完整空载序列完成后还已排队一次联合组诊断，在真实导航命令前延迟 2.2 秒，再用同一客户机恢复正常门控并执行自然语言搬运，核对持稳、零下发与恢复。不计入正式并发干扰工况。

### 多线程计账覆盖范围

周期作业是内核从作业开始到结束的一次计账，一个业务线程可连续完成多个周期。下表按每次独立客户机启动分别去重线程编号。

| 联合组轮次 | 登记调度的不同线程 | 提交周期作业的不同线程 | 对上真实反馈的周期数 |
|---:|---:|---:|---:|
| 1 | 52 | 10 | 65 |
| 2 | 54 | 12 | 83 |
| 3 | 52 | 10 | 80 |
| 4 | 52 | 10 | 79 |

前四轮各自只有 10–12 个不同线程提交周期作业。内核按线程编号分配 64 个作业计账槽位，轮间重启会清空该表，所以跨客户机相加无法验证第 65 个不同线程的行为。该项仍需在一次启动中制造足够多的真实反馈任务，读取内核返回和回收证据。逐轮客户机及线程编号（本机记录）<!-- build/bench/D2-opt2-integration/accounting-thread-coverage.json --> · [计账槽位实现](../../../source/tgoskits/os/StarryOS/kernel/src/embodied/sched/accounting.rs)

### 视觉故障实验的拦截率与陈旧误动率

设计稿中的陈旧感知误动率（SAR，Stale-Action Rate）考察依赖超龄观测仍然下发运动的比例。历史脚本把“在测试端阻止提交导航技能的次数 ÷ 试次数”写入了名为 SAR 的字段。复读基础 StarryOS 的正式原始结果发现，用户态门控阻止了全部 10 次技能提交，旧字段为 1.0；关闭门控时未阻止 10 次提交中的任何一次，旧字段为 0.0。这两个数表达的是拦截率。历史文件缺少运动命令与决策所依赖帧的逐条关联，不能据此直接计算设计稿定义的误动率。[基础组原始结果](../实验数据/d2-first-three/D2-fair-formal/exp_c/result.json)

修正后采集脚本把拦截率写入独立字段，缺少命令与帧关联时将 SAR 留空。汇总脚本读取旧记录时从原始拦截次数及分母恢复拦截率。已用基础组 2 个门控模式和历史 Opt1 的 3 个模式验证读数，保留了旧文件摘要。独立 Opt2 另有一次空载导航诊断，确定延迟帧超过 1.5 秒，内核拒绝 1 次，宿主接收对应运动命令 0 条，124 个轨迹样本中的最大底盘位移为 0 毫米。该证据仅覆盖一次导航动作。新旧读数（本机 `build/bench/D2-opt2-integration/exp-c-metric-correction.json`） · 独立组导航诊断（本机记录）<!-- build/bench/D2-opt2-frame-gate-r2/stale-motion/verification.json -->

第 5 配对的联合组完成四步单箱。工作流 `wf-f8267bd9-9c7b-4c16-beaf-be79aa2b9919` 用时 230.47 秒，抬升 316.74 毫米，抬升后双爪接触 93.73 秒，释放后稳定 37.39 秒，水平误差 2.125 毫米。84 个内核作业全部与夹持周期对应。联合组结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r5/transport/round-01/result.json --> · 周期回执（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r5/control-period-verification.json -->

用完整的基础组目录重新生成汇总可复现这项修正。以下命令在仓库根目录运行，输出目录单独保存修正后的摘要。

```bash
python3 scripts/bench/analyze_results.py --dir build/bench/D2-fair-formal --out-dir build/bench/D2-opt2-integration/exp-c-metric-review-fair
```

重算后的基础组汇总（本机记录）<!-- build/bench/D2-opt2-integration/exp-c-metric-review-fair/summary.md -->

### 独立 Opt2 第 5 轮故障的同条件复测

复测以全新场景和客户机提交相同任务。工作流 `wf-8afcfb6c-b7cd-49d9-8c4f-1107226428d4` 生成计划用时 18.54 秒，四项技能全部完成，用时 196.19 秒。箱体抬升 316.78 毫米，抬升后双爪同时接触 77.77 秒，释放后稳定 30.52 秒，落点误差 1.392 毫米。宿主回执逐条匹配 24 条运动命令。该结果表明模型调用在后续独立试次恢复。原第 5 轮仍计为正式失败，复测单列。同条件校验及复测终态（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r5/retest-result.json --> · 物理记录（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r5-a2/clock-workflow-validation.json -->

#### 同一客户机的计账槽位实验

该诊断已排在联合组超龄保持及恢复验证之后。它从真实机器人状态读取左右夹爪的标识，然后逐次通过平台提交 `VerifyToolLoad`（采样检查夹爪是否稳定承重）。空载场景下，成功查询应返回“未承重”。每次调用归档原始夹爪样本、线程登记和注销回执、每周期内核调用及同一场景的物理轨迹。只有 64 个不同线程已进入计账且第 65 个新线程在成功登记后收到配额错误，才把故障定位到计账槽位耗尽。完整的客户机实测结果待生成。[诊断脚本](../../../build/bench/D2-opt2-integration/stress_feedback_slots.py) · 队列状态（本机 `build/bench/D2-opt2-integration/after-joint-stale-slots.json`）

### 第 6 至 10 个空载配对

按预定配对顺序记录已经归档的正式单箱。耗时从提交中文指令到工作流终态，双爪接触只统计箱体抬升后的区间。

| 配对 | 组别 | 验收 | 计划就绪（秒） | 首次运动（秒） | 端到端（秒） | 最大抬升（毫米） | 双爪接触（秒） | 释放后稳定（秒） | 水平误差（毫米） | 内核周期作业数 | 证据 |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 6 | Opt1+Opt2 | 通过 | 10.45 | 26.22 | 205.79 | 316.80 | 90.00 | 35.15 | 1.916 | 91 | 工作流（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r6/transport/round-01/result.json --> · 轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r6/clock-workflow-validation.json --> · 内核（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r6/frame-gate-workflow.json --> |
| 6 | Opt2 | 通过 | 10.46 | 26.51 | 190.35 | 316.75 | 84.09 | 22.40 | 1.547 | 0 | 工作流（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r6/transport/round-01/result.json --> · 轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r6/clock-workflow-validation.json --> · 内核（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r6/frame-gate-workflow.json --> |
| 7 | Opt2 | 通过 | 8.40 | 21.13 | 179.25 | 316.76 | 76.92 | 31.18 | 2.061 | 0 | 工作流（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r7/transport/round-01/result.json --> · 轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r7/clock-workflow-validation.json --> · 内核（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r7/frame-gate-workflow.json --> |
| 7 | Opt1+Opt2 | 通过 | 10.44 | 28.77 | 220.50 | 316.76 | 92.49 | 33.59 | 1.644 | 130 | 工作流（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r7/transport/round-01/result.json --> · 轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r7/clock-workflow-validation.json --> · 内核（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r7/frame-gate-workflow.json --> |
| 8 | Opt1+Opt2 | 通过 | 14.63 | 28.78 | 212.95 | 316.79 | 91.01 | 23.00 | 2.751 | 77 | 工作流（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r8/transport/round-01/result.json --> · 轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r8/clock-workflow-validation.json --> · 内核（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r8/frame-gate-workflow.json --> |
| 8 | Opt2 | 通过 | 12.59 | 29.27 | 201.31 | 316.74 | 85.30 | 35.75 | 1.659 | 0 | 工作流（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r8/transport/round-01/result.json --> · 轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r8/clock-workflow-validation.json --> · 内核（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r8/frame-gate-workflow.json --> |
| 9 | Opt2 | 通过 | 8.44 | 20.79 | 185.46 | 316.81 | 80.47 | 32.60 | 1.220 | 0 | 原始结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r9/transport/round-01/result.json --> · 物理轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r9/transport/round-01/s3-trajectory.jsonl --> · 核验（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r9/frame-gate-workflow.json --> |
| 9 | Opt1+Opt2 | 通过 | 12.63 | 33.09 | 208.96 | 316.75 | 84.85 | 30.38 | 1.496 | 77 | 原始结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r9/transport/round-01/result.json --> · 物理轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r9/transport/round-01/s3-trajectory.jsonl --> · 核验（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r9/frame-gate-workflow.json --> |
| 10 | Opt1+Opt2 | 通过 | 8.46 | 23.09 | 198.27 | 316.76 | 87.89 | 33.81 | 2.265 | 91 | 原始结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r10/transport/round-01/result.json --> · 物理轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r10/transport/round-01/s3-trajectory.jsonl --> · 核验（本机记录）<!-- build/bench/D2-formal-live-idle-opt12-cycles-r10/frame-gate-workflow.json --> |
| 10 | Opt2 | 模型服务 503 | — | — | 118.78 | — | — | — | — | — | 原始结果（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r10/transport/round-01/result.json --> · 物理轨迹（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r10/transport/round-01/s3-trajectory.jsonl --> · 核验（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r10/model-failure-evidence.json --> |

### 空载真实中文指令单箱的全部正式结果

10 个配对均使用场景种子 7，组别先后顺序逐对交替。每组各有 10 次正式提交。独立 Opt2 有 8 次完成了抬箱、搬运、释放和稳定，联合组 10 次全部完成。成功率的双侧 Fisher 精确检验给出 p = 0.474。独立组第 5 轮在抬箱后遇到模型连接中断，第 10 轮在计划生成前遇到服务繁忙。此次对照同时涉及外部模型服务的可用性，仅凭成功率差异无法判定内核调度提升了可靠性。

下表统计完成物理搬运的轮次。P50 表示中位数，P99 表示第 99 百分位，方括号内为在组内有放回重采样 10000 次得到的 95% 区间。每组只有 8 或 10 个成功样本，P99 接近单个最慢样本。数据均来自同一场景种子。

| 成功搬运耗时（秒） | 成功样本 | P50 [95% 区间] | P99 [95% 区间] |
|---|---:|---:|---:|
| Opt2 | 8 | 200.832 [185.462, 232.295] | 374.682 [211.101, 385.399] |
| Opt1+Opt2 | 10 | 220.358 [208.955, 242.368] | 267.362 [230.468, 268.657] |

| 释放后水平误差（毫米） | 成功样本 | P50 [95% 区间] | P99 [95% 区间] |
|---|---:|---:|---:|
| Opt2 | 8 | 1.540 [1.444, 2.061] | 2.349 [1.645, 2.370] |
| Opt1+Opt2 | 10 | 1.911 [1.496, 2.195] | 2.708 [2.125, 2.751] |

在两组均完成搬运的 8 个配对中，联合组减去独立组的耗时差中位数为 +16.69 秒，水平误差差值中位数为 +0.323 毫米。以全部成功样本作 Mann–Whitney U 秩检验（比较两组数值的排序），两个指标经 Holm 多重检验校正后的 p 值分别为 0.291 和 0.408。对应 Cliff’s δ 效应量分别为 +0.425 和 +0.250，正号表示抽取一个联合组成功样本时，其数值更可能偏大。两项结果均不足以判定空载性能存在稳定的组间差异。逐轮数据、配对差和统计量（本机 `build/bench/D2-opt2-integration/formal-live-idle-summary.json`）

独立组第 10 轮的 DeepSeek 请求返回 HTTP 503（服务繁忙），从提交到采集器取得失败结局共 118.78 秒。此轮未生成计划或工作流。2368 个轨迹样本中双爪同时接触为 0，底盘最大位移为 0 毫米，箱体最大位移为 0.120 毫米。采集器曾因读取仅在工作流阶段产生的耗时字段而报错；现已用模型运行编号、对话编号、场景代数、真实启动配置和释放回执核验该分支。两次模型失败均计入提交分母。每次恢复试验单独归档，正式落点统计只使用完成释放的试次。第 10 轮失败证据（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r10/model-failure-evidence.json --> · 第 5 轮失败复核（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r5/failure-review.json -->

在 WSL 仓库根目录运行以下命令，可查看当前活动客户机、试次身份、场景与轨迹更新时间，以及从正式台账重新计算统计结果。

```bash
python3 scripts/bench/current_native_trial.py build/bench/D2-opt2-integration
python3 scripts/bench/summarize_formal_live.py build/bench/D2-opt2-integration
```

<!-- formal-s3-late-end -->

### 原定位帧进入抓取候选规划的核验

从实际启动所用的机器人技能包核对了参数传递。抓取技能提交候选时传入物体标识、位姿、尺寸和目标场景修订号。候选生成后，接近动作还携带候选编号与目标修订号。现有数据已证明原观测和动作前新帧的年龄可以明显不同。为核实这条依赖，另备独立 Opt2 试次，在候选生成入口用对象、位姿、尺寸、场景修订号关联定位缓冲的哈希、帧序号和时间界限。在实验客户机中可切换只记录年龄或调用内核的 1.5 秒检查。

诊断依次对照“延迟 2.2 秒且只记录”“延迟 2.2 秒且拦截”“不注入延迟且拦截”。每项先实际定位，再提交候选请求，保存队列回执、物理轨迹及保持确认。补丁已在当前独立组镜像的两个实际模块上通过逐行应用和语法检查。客户机运行排在既有计账槽诊断之后；当前没有数值可用于宣告原观测规划或后续机械臂下发已通过验收。[候选入口代码](../../../platform/guest/managed_candidate_source.py) · [试次脚本](../../../build/bench/D2-opt2-integration/test_candidate_source.py) · 队列状态（本机 `build/bench/D2-opt2-integration/after-capacity-candidate.json`）

### 同规格 Linux 客户机的历史实测

Linux 客户机已有一轮通过物理验收的 DeepSeek Flash 自然语言单箱。QEMU 监控回执证实客户机使用 1 个虚拟处理器、4096 MiB 内存和 KVM 硬件虚拟化，与本批 StarryOS 配置相同。两份镜像的应用平台发布清单均为 0.1.4。

| 历史试次 | 物理验收 | 端到端（秒） | 持物双爪接触（秒） | 释放后稳定（秒） | 最终水平误差（毫米） | 工作流原始结果 |
|---|---|---:|---:|---:|---:|---|
| r4 | 失败 | 56.05 | 0.00 | 无有效放置 | 无有效放置 | 试次（本机 `build/bench/D2-Board-Linux-stock014-r4/exp_a/result.json`） |
| r5 | 失败 | 40.97 | 0.00 | 无有效放置 | 无有效放置 | 试次（本机 `build/bench/D2-Board-Linux-stock014-r5/exp_a/result.json`） |
| r6 | 通过 | 198.63 | 80.54 | 30.768 | 1.673 | 试次（本机 `build/bench/D2-Board-Linux-stock014-r6/exp_a/result.json`） |

r6 工作流 `wf-dc818768-6791-462a-8102-bd83f54b373e` 在 9.83 秒获得计划，24.65 秒开始物理运动。全部 3922 个样本均来自同一场景代数，最大抬升 316.78 毫米。r4 和 r5 在仿真资源路径修正前运行，均未形成抬升后双爪持物。r4 的轨迹逐行只记了场景代数，场景编号仅见于控制器回执。

两边的逆运动学模块默认求解预算均为 3 秒。Linux 版本在模型初始化时加载视觉网格，StarryOS 版本加载碰撞几何并增加了诊断计数。历史 Linux 样本没有与本批试次交替运行，逐调用预算也缺少独立记录。它可以提供同规格历史参考，正式配对、高负载和连续两箱仍待补测。镜像与轨迹复核（本机 `build/bench/D2-opt2-integration/historic-board-evidence.json`） · Linux 虚拟机回执（本机 `build/bench/D2-Board-Linux-stock014-r6/result.json`） · 资源路径核验（本机记录）<!-- build/bench/D2-Board-Linux-stock014-r6/asset-path-verification.json -->


### 空载成功搬运中的控制周期与整回调

将正式单箱的反馈回执按工作流、技能执行编号和能力调用编号与线程记录匹配。下面的周期数来自成功搬运的 8 轮独立组和 10 轮联合组。首个反馈样本立即执行，没有计划唤醒时刻，因此仅后续样本进入唤醒和截止期分母。20 毫秒窗口从计划唤醒时刻算到本轮反馈处理结束。独立组在应用层按同一窗口计算，联合组同时有内核逐周期计账。

| 成功搬运中观测到的量 | 独立 Opt2 | Opt1+Opt2 |
|---|---:|---:|
| 实际反馈周期 | 709 | 857 |
| 完成时间超过 20 毫秒窗口 / 有计划唤醒的周期 | 51 / 617（8.27%） | 41 / 749（5.47%） |
| 各试次唤醒延迟中位数的中位数，毫秒 | 0.317 | 0.334 |
| 内核完成的周期作业 | 0 | 857 |
| 按线程处理器时间结算的作业 | 0 | 857 |
| 完整回调的专用调度登记 | 0 | 528 |
| 图像缓冲导入 / 视觉准入 | 400 / 232 | 500 / 290 |
| 加速任务获准 / 完成 | 32 / 32 | 40 / 40 |

联合组有 9 个周期触发内核超预算判定。另一个计数来自 CBS（常量带宽服务器，负责限制线程每周期可用处理器时间）：在 5 个控制周期内累计耗尽 7 次预算。若将范围扩至包含图像处理和等待的 528 次整回调，累计读取到 15246 次预算耗尽。两种采样范围有嵌套，不能相加，也不能用整回调次数代替控制周期违约数。两组测试使用的内核 ABI（应用二进制接口）计数版本均为 1。周期嵌套在同一搬运试次内，表中的占比只能描述这批工作负载。逐轮回执汇总（本机记录）<!-- build/bench/D2-opt2-integration/formal-idle-feedback-audit.json --> · [复算脚本](../../../scripts/bench/audit_idle_feedback.py)

### 第 10 轮模型失败后的独立组复测

独立 Opt2 在同一资源规格、场景种子和原始指令下以新工作流完成搬运，用时 **206.48 秒**，落点水平误差 **1.590 毫米**。抬升后双爪持续接触 79.07 秒，释放后观察到 32.05 秒稳定。该轮有 4 个技能执行编号、29 次新鲜帧准入和 4 次加速任务完成。复测用于确认恢复，正式成功率仍为 8/10。同条件核验（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r10/retest-result.json --> · 物理回执（本机记录）<!-- build/bench/D2-formal-live-idle-opt2-feedback-r10-a2/clock-workflow-validation.json -->

### 联合组的导航过期保持与恢复阶段资源匹配

注入 2.2 秒延迟后，联合组的 FollowRoute 导航调用使用的深度帧在门控时已经过 2.570 至 2.576 秒。内核拒绝计数增加 1，保持命令在 26.21 毫秒内获得回执，宿主收到的匹配运动命令为 0。109 个物理采样的底盘最大位移为 0 毫米。作为对照，带相同反馈观测的独立组在 109 个样本中也测到 0 毫米位移、1 次内核拒绝和 0 条匹配运动命令。这一项验证了导航保持；抓取规划原始定位帧、实际机械臂下发和正式视觉故障矩阵仍需各自的证据。联合组保持回执（本机记录）<!-- build/bench/D2-diag-stale-opt12-cycles-r1/stale-motion/verification.json --> · 独立组对照（本机 `build/bench/D2-opt2-feedback-r2/stale-motion/verification.json`）

同一客户机关闭延迟后再次收到真实中文指令。DeepSeek 用 8.35 秒生成计划，审批后的工作流持续等待设备。现场核对显示，计划限定了正确的机器人编号和三个已安装的技能，但机型填为 `pro`，设备目录返回 `r1_pro_chassis`。服务端逐字比较机型，已批准范围中的机型无法匹配当前设备。采证时 Pilot 在线、能力框架就绪、机器人空闲、子任务数为 0。此时物理搬运尚未发生。首次试次沿用原有的工作流观察时限，记录获取时间和最终状态分列。计划与现场设备快照（本机记录）<!-- build/bench/D2-diag-stale-opt12-cycles-r1/approved-scope-resource-wait.json --> · [资源匹配实现](../../../platform/semantic/internal/agent/runtime/workflow_runtime.go)


已在实验审批脚本增加可单独启用的 `--verify-robot-model`。它在审批前读取同一会话的待审计划和 Studio 设备目录，原始中文指令照常发送。只在单一指定机器人的机型不匹配时，丢弃未批准计划并在同一对话让模型按真实机型修订一次。重新核对机型与其余审批约束后才能批准。用原客户机的真实计划和设备回执作只读回放，校验成功识别了错误机型；完整工作流的复测结果待新试次验证。此改动在实验客户端，StarryOS 调度器继续按已批准的机型精确匹配。只读回放（本机记录）<!-- build/bench/D2-diag-stale-opt12-cycles-r1/scope-gate-readonly-replay.json --> · [审批校验实现](../../../scripts/bench/live_robot_scope.py)


### 正式单箱的计划时延、首字时延与模型计量

首字时延从 Studio 保存用户消息开始，计到同一对话的首个模型运行产生第一条可见文本增量。它是应用侧 TTFT（Time To First Token，首字输出耗时），与云端网络首包的计时起点不同。完整计划时延从实验提交指令计到首次读到可审批计划，包含轮询间隔。第 10 轮独立组的首条失败运行文本出现在 117.06 秒，没有生成计划；该数值单独归档。模型用量以服务端实际关联的计量记录相加，包括输入和输出 Token（模型处理的文本单位）。

| 组别 | 正式提交 / 生成计划 | 应用侧首字中位数（秒） | 完整计划中位数（秒） | 初始对话运行的计量调用 / Token | 所有关联运行的计量调用 / Token |
|---|---:|---:|---:|---:|---:|
| Opt2 | 10 / 9 | 1.516 | 10.648 | 29 / 199,185 | 92 / 659,034 |
| Opt1+Opt2 | 10 / 10 | 1.291 | 10.461 | 28 / 194,771 | 107 / 777,066 |

独立组有 9 轮可取得计量记录，包括抬箱后失败的第 5 轮。模型服务返回 503 的第 10 轮缺少用量回执，表中保留缺测。联合组有 10 轮可取得计量记录。逐轮计划、输入输出 Token 和统计区间（本机 `build/bench/D2-opt2-integration/formal-idle-plan-metrics.json`） · [复算脚本](../../../scripts/bench/summarize_live_plans.py)

设计稿的 Tool-Call Validity（工具调用一次通过率）要求首份计划对上现场机器人、箱子和槽位，且无需人工纠偏即可批准执行。已有正式试次中，19 轮取得了计划编号和工作流，但缺少首份待审计划与后续审批内容的逐项对照，1 轮明确没有计划，目前无法给出完整的一次通过率。后续试次在审批前记录结构化计划摘要、引用字段，再于客户机释放前对照现场实体、设备机型、实际任务分配和会话消息数。联合组导航保持诊断中的原始计划正好说明这一差别：同一份计划中的三个实体标识都正确且真实存在，但机型限制排除了唯一在线机器人。原生诊断的计划与场景核验（本机记录）<!-- build/bench/D2-diag-stale-opt12-cycles-r1/plan-scope-diagnostic-live.json -->

### 四类同时干扰的历史负载与正式复测条件

历史 `with_load.py` 在客户机内同时运行四个计算进程、一个内存进程、真实 PlanRoute 能力调用，以及 Studio 状态轮询和三维模型文件下载。其内存进程每 20 毫秒申请 1 MiB（1,048,576 字节），达到 128 块后释放最早的块。这产生滚动内存压力，不能验证“试次内持有缓冲直到内核拒收”的效果。独立组和联合组现有的 PlanRoute 回调映射到任务类别 2，单独的低优先级深度图分析诊断使用类别 3。即使历史记录显示 PlanRoute 成功，也不能据此断言后台作业按低优先级与前台规划竞争。

两组正式 S4（四类同时干扰）试次需在前台动作时同步关联四个计算进程的活动、持续持有的缓冲字节与拒收、后台低优先级计算的提交与回收、Studio 快照和模型下载字节，以及前台规划的准入与恢复。历史空载正式单箱与队列顺序诊断分别保留原有口径。[历史负载入口](../../../build/bench/D2-hwaccel-verification/with_load.py) · [客户机干扰实现](../../../build/bench/D2-hwaccel-verification/load_worker.py) · [内存循环](../../../scripts/bench/common.py) · [原生任务类别](../../../platform/guest/managed_accel.py)

### 联合组恢复首试的终态与第二次启动

首次恢复试验按 1800 秒工作流观察时限运行。从提交中文指令到采集器结束为 **1810.04 秒**。到时限时服务端工作流仍处于运行态，唯一的任务等待资源，已生成的技能子任务为 0。采集器记录了 36,064 个物理样本；箱体最大高度变化为 0.144 毫米，低于 80 毫米抬升门槛。终点与目标相距 1208.39 毫米，未发生搬运释放，该距离不计作落点误差。业务阶段的内核作业完成数、视觉准入数、图像缓冲导入数和加速作业获准数均为 0。13:12:51（北京时间）已确认原场景和客户机释放。首试终态及计数（本机记录）<!-- build/bench/D2-diag-stale-opt12-cycles-r1/scope-timeout-review.json --> · 释放回执（本机记录）<!-- build/bench/D2-diag-stale-opt12-cycles-r1/exp_a/scene-release.json -->

第二次启动沿用同一内核、种子磁盘、求解预算和原中文指令。在客户机真实 QEMU 进程中读到一个 KVM 虚拟处理器句柄，启动参数为 1 个虚拟处理器、4 GiB 内存。注入后帧龄为 2.522 至 2.530 秒，内核拒绝 1 次，108 个物理采样的底盘位移为 0，匹配宿主运动命令为 0。恢复阶段 DeepSeek 首份计划正确引用机器人、箱体和槽位，且没有另加机型限制，因此通过了审批前校验，本轮未触发重新规划。客户机身份（本机记录）<!-- build/bench/D2-diag-stale-opt12-cycles-r1-a2/qemu-identity.json --> · 过期保持（本机记录）<!-- build/bench/D2-diag-stale-opt12-cycles-r1-a2/stale-motion/verification.json --> · 首份计划（本机记录）<!-- build/bench/D2-diag-stale-opt12-cycles-r1-a2/transport/round-01/first-ready-proposal.json --> · 机型核验（本机记录）<!-- build/bench/D2-diag-stale-opt12-cycles-r1-a2/transport/round-01/scope-check-01.json -->

第二次启动的完整搬运已核验。首次可审批计划用时 10.65 秒，首次物理运动出现在 24.55 秒，端到端耗时 **198.28 秒**。四个技能执行编号分别对应空载导航、抓箱、携箱导航和放置。3938 个物理样本显示最大抬升 **316.80 毫米**，抬升后双爪接触持续 **83.86 秒**，释放后稳定 **33.55 秒**，最终水平误差 **1.138 毫米**。联合组有 88 个控制周期与内核回执一一匹配。一次真实导航过期拒绝及保持后，同一客户机恢复完成自然语言搬运。第一次机型冲突由只读回放验证；第二次模型首份计划已兼容，自动请求模型修正冲突机型这一分支仍缺少真实触发样本。以上均为机制诊断，正式空载成功率保持 8/10 与 10/10。复测全链回执（本机记录）<!-- build/bench/D2-diag-stale-opt12-cycles-r1-a2/recovery-reviewed.json --> · 审批与在线设备（本机记录）<!-- build/bench/D2-diag-stale-opt12-cycles-r1-a2/transport/round-01/approved-plan-scope.json --> · 逐周期内核回执（本机记录）<!-- build/bench/D2-diag-stale-opt12-cycles-r1-a2/control-period-verification.json -->

### 同一客户机第 65 个线程的准入失败

联合组在同一台客户机上重复调用 VerifyToolLoad（通过双爪传感状态检验是否持物）。68 次真实能力调用各有独立调用编号和反馈线程。前 64 个线程成功开始周期作业，第 65 个线程（线程编号 839）首次收到 EDQUOT（本接口表示可用计账槽位耗尽）。后续共有 216 次周期开始请求被拒。此前成功结束的 3353 个周期与内核累计增量一致，4942 个物理样本中底盘最大位移为 0 毫米，宿主运动命令为 0。单次业务调用仍可能返回“已完成”，所以仅统计能力返回码会漏掉这些周期的计账失败。全部内核与反馈回执（本机记录）<!-- build/bench/D2-diag-accounting-opt12-cycles-r1/thread-capacity/result.json -->

内核为每个活跃登记线程存放周期开始时刻、处理器运行时间和完成序号。旧内核注销线程时清除了调度注册与准入预算，但计账表仍保留该线程的槽；下一批线程编号不同，最终用完 64 项。修订在正常注销及已登记线程退出两条路径回收对应计账槽。未结束的周期没有结束采样，不增加全局完成计数；新注册期从初始状态计数。用户态和内核之间的调用接口保持相同。本次使用相同的构建配置重编内核，保留旧内核和种子磁盘作对照。修复是否有效以新内核在同一负载下的回执和完整搬运为准。内核改动（本机记录）<!-- build/bench/D2-opt2-integration/accounting-reclaim-kernel-r1/lifecycle.patch --> · 原始和修订源码摘要（本机记录）<!-- build/bench/D2-opt2-integration/accounting-reclaim-kernel-r1/source-change.json -->

13:38 完成同条件复测。前后两个客户机分别运行 68 个不同的真实反馈线程。修订内核准入 **68/68**，周期开始错误从 **216 次降到 0 次**。全部 **3462** 个周期都有匹配的结束回执，与内核完成计数增量相等。4662 个物理样本中，底盘最大位移 0 毫米，宿主运动命令 0 条，符合这一静止持物检测负载。前后核对了用户态种子磁盘、机制开关、实际 KVM（基于内核的虚拟机）句柄、1 个虚拟处理器、4096 MiB 内存和 3 秒求解预算。每次运行使用独立场景。此项验证了线程回收与再准入，后续单箱搬运另据物理轨迹判定。前后配对结果（本机记录）<!-- build/bench/D2-diag-accounting-opt12-cycles-r2/reclaim-comparison.json --> · 修订内核的原始回执（本机记录）<!-- build/bench/D2-diag-accounting-opt12-cycles-r2/thread-capacity/result.json -->

#### 修订内核的真实自然语言单箱回归

两次运行均为联合组诊断，使用同一内核、用户态种子盘、原始自然语言指令和场景种子 7，各自在新客户机中运行。下表时间从提交自然语言指令起算。

| 启动尝试 | 工作流终态 | 耗时 | 抬升及双爪持物 | 放置 |
|---|---|---:|---|---|
| 首试 | 失败，放置前调用 DeepSeek 时连接提前关闭（unexpected EOF） | 164.72 秒 | 最大抬升 316.83 毫米，双爪抬箱持续 85.59 秒 | 两次导航和抓取均完成，放置技能没有执行编号。最后采样的箱体离目标 237.53 毫米，仍由双爪夹持，落点误差缺测 |
| 原条件另目录复测 | 导航、抓取、持物导航和放置全部完成 | 220.54 秒 | 最大抬升 316.83 毫米，双爪抬箱持续 99.20 秒 | 松爪后观测到稳定放置 33.57 秒，最终水平误差 1.637 毫米 |

首试在工作流中途收到了模型客户端的连接错误，故障点发生在放置动作下发之前。诊断结束后退役其私有场景，复测从空场重新提交原指令，避免在仍有持物状态的场景中重复下发动作。独立组和联合组原有 10 个正式配对保持原统计口径。首试工作流 `wf-ac4b1ea0-49b8-4a08-9135-180babfeba3e` 有 70 个完整内核周期，复测 `wf-010157f5-19f0-4a99-8671-d0d6fe3b850b` 有 112 个。首试失败、执行编号及轨迹摘要（本机记录）<!-- build/bench/D2-diag-reclaim-opt12-cycles-r1/failed-placement-review.json --> · 复测四步终态（本机记录）<!-- build/bench/D2-diag-reclaim-opt12-cycles-r1-a2/transport/round-01/result.json --> · 复测物理轨迹（本机记录）<!-- build/bench/D2-diag-reclaim-opt12-cycles-r1-a2/transport/round-01/s3-trajectory.jsonl -->

复测中发生了一次自然过期。抓取技能在携物阶段调用 LocateObject（目标定位）时，所取深度帧已有 1.812–1.822 秒，超过 1.5 秒门槛，内核拒绝了该帧并确认保持。直到新帧采集，连续 97 个物理样本均显示保持，底盘最大漂移 0.0024 毫米，宿主收到的运动命令为 0。随后同一技能以帧龄上界 0.368 秒的新观测恢复定位，最终完成放置。全程 29 次视觉准入、1 次拒绝，24 条获准运动均有宿主收件记录。原“全部帧新鲜”校验如实保留为失败；独立重查确认了本次“过期保持、重新定位、完成搬运”的真实轨迹，以及缓冲、能力队列和线程逐周期计账证据。这是携物定位的自然过期事件。首次机械臂接近动作的原观测门控另设对照。全部帧新鲜校验（本机记录）<!-- build/bench/D2-diag-reclaim-opt12-cycles-r1-a2/frame-gate-workflow.json --> · 过期与恢复核验（本机记录）<!-- build/bench/D2-diag-reclaim-opt12-cycles-r1-a2/locate-recovery-verification.json --> · 逐周期回执（本机记录）<!-- build/bench/D2-diag-reclaim-opt12-cycles-r1-a2/control-period-verification.json -->

### 独立组的候选规划入口对照及首次机械臂动作

以下三个对照在同一客户机、同一场景代数运行。先实际导航至箱前并执行 LocateObject 返回箱体位姿和尺寸，候选规划请求关联同一对象、位姿版本和深度帧记录。帧龄取真实采集时刻上下界，1.5 秒为原始新鲜度门槛；3 秒求解预算保持相同。

| GenerateCandidates（生成抓取候选）入口 | 原定位帧年龄（秒） | 内核拒绝增量 | 生成候选数 | 轨迹采样数 |
|---|---:|---:|---:|---:|
| 额外延迟 2.2 秒，仅观测 | 3.250–3.256 | 0 | 3 | 157 |
| 额外延迟 2.2 秒，启用门控 | 3.027–3.033 | 1 | 0 | 123 |
| 无额外延迟，启用门控 | 0.962–0.967 | 0 | 3 | 90 |

三个规划调用均未向宿主发出运动命令。实际物体位姿和尺寸由仿真对象观测提供；这项检查证明任务引用与深度帧关联，不证明定位算法仅凭深度图像素估算物体几何。同场景三项对照（本机记录）<!-- build/bench/D2-diag-candidate-opt2-feedback-r1/candidate-control-result.json -->

又逐轮核对了正式样本中能追到第一次抓取接近动作的 19 个工作流（独立组 9 个、联合组 10 个，含独立组第 5 轮后续连接中断）。原定位帧在候选回调开始时全部处于 1.5 秒内，在候选回调结束时已经全部超过门槛。宿主收到首次接近命令时，原帧的中位年龄分别为 **4.782 秒**和 **5.251 秒**，新采安全帧的中位年龄分别为 **0.339 秒**和 **0.285 秒**。这里的年龄使用同一宿主的采集与收件时间计算；表内入口门控使用客户机换算的时间区间。正式样本属于旧的运动下发路径，其正常新帧准入不能证明原候选观测在机械臂执行时依然有效。执行入口的原帧拒绝、重新定位后恢复及正式视觉故障试验仍待实测。19 个工作流的原帧、命令和时间戳（本机记录）<!-- build/bench/D2-opt2-integration/formal-idle-first-approach-audit.json -->

#### 抓取首段机械臂命令的原始深度帧

独立 Opt2 的机械臂软件开发工具包（SDK）在向 MuJoCo 提交关节轨迹前，增加了对原始抓取观测的核对。候选编号在不同规划中可能重复。核对时还逐项检查机器人、场景与代数、目标版本、夹具标识和实际请求的工具坐标，关联到真实的定位和候选规划调用。试次先导航到箱前、定位、生成候选，并把夹具张开。两次均使用同一定位帧和同一双臂候选，额外采集的安全帧也均符合 1.5 秒门槛。为保留相同的初始臂姿，先执行拒绝对照，再执行仅观察对照。

| 同一抓取接近首段 clearance | 原定位帧年龄下界 | 新安全帧年龄上界 | 内核拒绝数 | 宿主收到动作数 | 最大单关节位移 |
|---|---:|---:|---:|---:|---:|
| 对原帧强制门控 | 5.379 秒 | 0.330 秒 | 1 | 0 | 0.00000035 弧度 |
| 对原帧仅观察 | 9.759 秒 | 0.178 秒 | 0 | 1 | 0.667 弧度 |

两次原帧都已过期。强制门控时客户机确认保持，采集到 71 个轨迹样本。仅观察时宿主回执匹配该次命令编号，147 个样本记录到实际机械臂运动。这个配对验证了对首段关节动作的拦截，每种条件只有一次调用。物体位姿与尺寸来自仿真对象记录；深度帧有单独的像素摘要及内核租借记录。完整搬运中的重新观测、几何复核及正式视觉故障实验分别计量。两项结局（本机记录）<!-- build/bench/D2-diag-dispatch-opt2-feedback-r1/dispatch-result.json --> · 强制门控回执（本机记录）<!-- build/bench/D2-diag-dispatch-opt2-feedback-r1/enforce/receipts.json --> · 仅观察回执（本机记录）<!-- build/bench/D2-diag-dispatch-opt2-feedback-r1/observe/receipts.json -->

#### S1 空载路径规划的正式配对

每次调用均从独立客户机和私有场景出发，使用相同内核、1 个虚拟处理器、4096 MiB 内存、种子 7 和 3 秒求解预算。配对内先后次序逐对交替。PlanRoute 只计算到抓取工作位的路线。验收须同时取得框架任务编号、能力调用编号、目标位姿、路线引用、内核准入、实际回调处理器时间、唯一终态及资源回收。轨迹须确认底盘保持静止。此项没有搬箱或自然语言输入。

第 1 对中独立组的接口耗时 333.84 毫秒，联合组 347.92 毫秒。包含能力查询、建立事件连接和同步等待的客户端总耗时分别为 608.07、623.92 毫秒，工作线程真正占用处理器的时间分别为 33.75、30.90 毫秒。两组均完成 1 次工作准入、1 次完成和 1 次资源回收，底盘位移均为 0。联合组首次启动在绑定 18047 端口时收到 EADDRINUSE（地址仍被占用），未提交能力调用。控制器现等待前一试次的私有仿真进程退出，并在短暂释放窗口内重新检查端口。首次启动日志保留，联合组在单独的第二次启动目录补齐同一配对。第 1 对的原始编号和时序（本机 `build/bench/D2-opt2-integration/s1-route-pair-01.json`） · 启动失败见证（本机记录）<!-- build/bench/D2-formal-s1-route-opt12-cycles-r1/startup-failure.json -->

前两对现已完成。第 2 对交换先后次序，独立组接口耗时 362.18 毫秒，联合组 354.50 毫秒。两对的接口耗时中位数为独立组 348.01 毫秒、联合组 351.21 毫秒。联合组第一对稍慢、第二对稍快，现有样本不足以判定整体速度差异。正式目标为每组 30 次。第 2 对配对清单（本机 `build/bench/D2-opt2-integration/s1-route-pair-02.json`） · 逐对复算结果（本机 `build/bench/D2-opt2-integration/s1-route-summary.json`）

在仓库根目录使用以下命令。第一条查询现场，只读取实验和进程信息；第二条从已归档的配对重算结果。第三条的两个数字是起止配对号，控制器等到共享场景释放才启动新试次。已通过的配对可从原始回执接续。对完整的 30 对作结论前，以当时已归档数量为准。

```bash
W=build/bench/D2-opt2-integration
python3 scripts/bench/current_native_trial.py "$W" --save
python3 scripts/bench/summarize_s1_route_pairs.py "$W" --save
python3 "$W/run_formal_s1_route.py" 1 30
```

机械臂 SDK 的同帧门控对照可读取上述 `dispatch-result.json` 及各条件的 `receipts.json`、`trajectory.jsonl`。若需复现，先确认当前没有控制器占用场景，在新的诊断轮次运行下列命令。末尾的参数指定已经验证的独立 Opt2 种子客户机；程序复制其磁盘并逐文件核对更改。覆盖原有目录会被拒绝。

```bash
flock "$W/formal-live-series.lock" flock "$W/formal-live.lock" python3 "$W/run_camera_clock.py" 2 --gate --feedback --grasp-dispatch-control --reuse=/tmp/eos-opt2-feedback-r1
```

#### 重新观测并复核抓取几何的单箱诊断

独立组首次从真实自然语言搬运接入新路径，源头导航已完成，抓取在候选规划入口反复收到“候选几何与定位物体不一致”。从该次抓取执行读取的记录中有 92 次相同拒绝。为结束重复调用，向本试次自己的工作流发送停止请求并取得回执。终态为 stopped（已停止），耗时 255.52 秒，已发候选和抓取接近命令均为 0。没有实际抓取和释放，落点误差缺测。首试诊断（本机记录）<!-- build/bench/D2-diag-reobserve-opt2-feedback-r1/geometry-failure-review.json --> · 重复拒绝的调用编号（本机记录）<!-- build/bench/D2-diag-reobserve-opt2-feedback-r1/repeat-failure-stop.json -->

取本次真实 LocateObject 位姿，用客户机镜像中实际发布的 Pose3D（三维位姿）数据类型回放，发现只有观测时间的 UTC（协调世界时）后缀由 `+00:00` 写成 `Z`。两种表示对应同一时刻，原候选门控按完整字典逐字比较，将其判为不同。首试未保存候选请求的完整入参，因此该结论区分为“现场拒绝”和“同数据序列化回放”。修订将带时区的观测时间解析为时刻，其他字段继续逐项精确比较；负对照中的坐标、观测时刻或修订号只要改变一项，比较仍拒绝。已排队的新试次额外存储定位和请求两份位姿、尺寸。完整搬运恢复仍待该试次实测。位姿序列化回放（本机记录）<!-- build/bench/D2-diag-reobserve-opt2-feedback-r1/pose-serialization-replay.json -->

独立 Opt2 第 2 次启动已生成抓取候选，但单箱流程在 159.57 秒停止，最大抬升仅 0.728 毫米。26 次接近检查中，25 次取到与安全帧序号及字节摘要相同的深度图，被独立新帧判据拒绝，另 1 次取得独立新帧并准入。箱体未搬至目标，终点距目标 1207.08 毫米。已在机器人保持状态下增加有时限的下一帧等待，仍要求在原安全帧的 1.5 秒有效期内完成复核。第 3 次启动使用新目录排队。以上为诊断，保留正式单箱试验原分母。本次终态及证据（本机记录）<!-- build/bench/D2-diag-reobserve-opt2-feedback-r1-a2/duplicate-depth-review.json --> · 逐动作核验（本机记录）<!-- build/bench/D2-diag-reobserve-opt2-feedback-r1-a2/grasp-reobservation-verification.json -->

#### S1 路径规划与三项传感能力的配对进度

截至 2026-12-11 14:37（北京时间），空载路径规划已核验 6/30 个正式配对，共 12 次实际能力调用。独立 Opt2 和联合组的接口耗时中位数分别为 360.27 和 360.75 毫秒，含建连的客户端耗时中位数为 643.55 和 643.66 毫秒。处理器用时中位数分别为 38.60 和 30.14 毫秒。各列分别取中位数，目前仅覆盖前 6 对。逐对记录及统计（本机 `build/bench/D2-opt2-integration/s1-route-summary.json`）

第 7、12、15、20、23、28 对路径规划计时结束后，两组各在本次客户机上实跑三项能力。每个选定配对内，GetRobotState（读取机器人状态）、CaptureRGBD（采集彩色图和深度图）与 LocateObject（定位物体）各调用 5 次，每项每组目标 30 次，预登记共 180 次。对应试次下的 `sensor-series` 目录按调用保存 `result.json`，其中包含调用编号、耗时、场景代数、轨迹、宿主命令数和逐项判据。图像采集另核验真实图像字节摘要和内核缓冲释放，定位另核验物体标识、观测时效及接纳计数。启动入口为现有配对队列。预登记顺序（本机 `build/bench/D2-opt2-integration/s1-sensor-order.json`） · [正式矩阵](../实验数据/d2-opt2-matched/D2-opt2-integration/formal-matrix.json)

独立组抓取单箱诊断的第 2 次启动沿用原内核。该次核验通过后，在修复计账槽的同一内核上先跑独立组，再跑联合组。两组分别留存客户机资源、内核摘要及线程调度计数，逐次核对物理轨迹和机制回执。独立组重测状态（本机 `build/bench/D2-opt2-integration/grasp-reobservation-state.json`） · 修复内核的独立组（本机 `build/bench/D2-opt2-integration/fixed-geometry-state.json`） · 修复内核的联合组（本机 `build/bench/D2-opt2-integration/joint-geometry-state.json`）

#### 抓取重新观测的实测恢复

旧内核独立 Opt2 的第 3 次启动在真实 DeepSeek Flash 指令下完成单箱搬运。从输入到终态耗时 186.03 秒，最大抬升 316.77 毫米，最终水平误差 1.021 毫米。3693 个轨迹样本显示，箱体抬高至少 80 毫米且双爪同时接触的时长为 80.51 秒，释放后稳定观察到 32.02 秒。抓取、导航与放置共享工作流 `wf-52aa81b8-edef-45a0-b66f-f5f1f905783f`，各技能另有实际执行编号。单箱结果（本机记录）<!-- build/bench/D2-diag-reobserve-opt2-feedback-r1-a3/transport/round-01/result.json --> · 逐动作与物理轨迹核验（本机记录）<!-- build/bench/D2-diag-reobserve-opt2-feedback-r1-a3/grasp-reobservation-verification.json -->

首次机械臂接近时，原定位帧序号为 28，宿主收到动作时该帧已过去 4.228 秒。门控拒绝原帧并确认机器人保持。原安全帧序号为 36，轮询两次后取到序号为 37 的独立深度帧。宿主收到同一动作时，新帧年龄为 0.107 秒，安全帧年龄为 0.565 秒，均在 1.5 秒上限内。对七个场景对象及机器人基座复核得到的最大几何变化约为 0.0010 毫米，低于原定的 0.1 毫米。内核计数增加 32 次接纳、1 次拒绝，与逐事件回执一致。本次属于抓取首段的诊断复测；正式空载单箱分母仍为每组 10 次。下发记录（本机记录）<!-- build/bench/D2-diag-reobserve-opt2-feedback-r1-a3/grasp-dispatch-transport.json --> · 本次工作流的内核证据（本机记录）<!-- build/bench/D2-diag-reobserve-opt2-feedback-r1-a3/transport-mechanisms.json -->

#### S1 三项能力的首批实测

下表取自正式路径规划第 7 对使用的两台客户机。在每台客户机上，每项能力执行了 5 次。每个单元格给出成功次数和成功调用的接口耗时中位数；每组的 5 次调用共享一次开机，因此目前只有一个配对的客户机可供比较。

| 能力 | 独立 Opt2 | Opt1+Opt2 | 原始计数 |
|---|---:|---:|---|
| GetRobotState（读取机器人状态） | 5/5，365.69 毫秒 | 5/5，371.28 毫秒 | 两组导入图像缓冲和登记调度回调均为 0 |
| CaptureRGBD（采集彩色图、深度图） | 5/5，341.13 毫秒 | 5/5，578.16 毫秒 | 每组导入 10 个缓冲，联合组有 5 次调度回调 |
| LocateObject（定位物体） | 5/5，344.83 毫秒 | 5/5，369.59 毫秒 | 每组导入 5 个缓冲，联合组有 5 次调度回调 |

上述 30 次调用的宿主运动命令均为 0。可在仓库运行 `python3 scripts/bench/summarize_s1_capabilities.py build/bench/D2-opt2-integration --save`，把正式矩阵与预登记顺序、能力调用及框架任务编号、轨迹样本数、真实缓冲计数交叉校验，并分别读取成功、失败、缺测及所占客户机数量。截至两组各 5 次时，每项每组还差 25 次。逐次数据与汇总（本机 `build/bench/D2-opt2-integration/s1-capability-summary.json`）

SetOpening（设定双爪开度）另预登记在路径规划第 9、10、17、18、25、26 对之后执行，每组目标 30 次。每次计时前先将空载双爪还原至 0 米，再按原实验的 60 牛顿最大力、0.03 米目标开度执行。核验两条实际宿主命令、左右夹爪位移、到位反馈、无接触、场景代数与逐点轨迹，复位调用单独归档。运行入口同路径规划队列，单次原始结果在试次的 `gripper-series` 目录。双爪试次预登记（本机 `build/bench/D2-opt2-integration/s1-gripper-order.json`）

#### 修复内核上的独立组单箱

独立 Opt2 在修复计账槽的内核上也完成了四步自然语言搬运，耗时 196.09 秒，最大抬升 316.75 毫米，最终水平误差 1.352 毫米。3894 个样本中，双爪持物抬高的观测时长为 84.14 秒，释放后稳定观测 33.32 秒。首次接近时，原帧年龄为 4.477 秒，重取帧和安全帧年龄分别为 0.102 和 0.567 秒。32 次接纳、1 次拒绝均可与内核计数匹配。工作流 `wf-d4eac5dd-5078-4839-9e9b-e57c30945ba4` 关联到四个技能执行编号。这个试次与上一节旧内核试次各自独立开机，Exp-B 的同客户机连续两箱仍待验证。物理和内核核验（本机记录）<!-- build/bench/D2-diag-reobserve-fixed-opt2-feedback-r1/grasp-reobservation-verification.json --> · 工作流终态（本机记录）<!-- build/bench/D2-diag-reobserve-fixed-opt2-feedback-r1/transport/round-01/result.json -->

试次磁盘原始格式 raw（按虚拟扇区顺序保存字节）每次复制约占 3.0 GiB。为保留失败现场，后续修复内核联合组使用 QCOW2（QEMU 的写时复制磁盘格式），在宿主 Linux 文件系统中存储相对于各组原始磁盘发生变化的扇区。镜像离线准备后使用 `qemu-img compare` 逐扇区验证虚拟内容，在开始计时前释放离线暂存文件。启动时继续使用私有写入快照。单次实验根据本试次的物理与内核证据判定；对比耗时另要求两组使用相同磁盘格式。联合组完成后，已排队的独立组将使用同格式再跑一次，匹配内核、1 个虚拟处理器、4096 MiB 内存、3 秒原版求解预算和快照设置。磁盘格式对照状态（本机 `build/bench/D2-opt2-integration/matched-storage-state.json`）

#### 复算抓取诊断与单项能力

在 Ubuntu-20.04-D 的仓库中，以下命令可随时只读复核两次已完成的自然语言抓取诊断。核验脚本从对应试次的真实工作流、宿主轨迹和内核回执重算，输出物理终态、水平误差、首段重新观测与计数是否相符。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
W=build/bench/D2-opt2-integration
python3 scripts/bench/verify_grasp_reobservation.py build/bench/D2-diag-reobserve-opt2-feedback-r1-a3
python3 scripts/bench/verify_grasp_reobservation.py build/bench/D2-diag-reobserve-fixed-opt2-feedback-r1
python3 scripts/bench/summarize_s1_capabilities.py "$W" --save
python3 scripts/bench/current_native_trial.py "$W"
```

需要重新发起独立试次时，先从现场表确认前一控制器已退出，使用从未使用过的诊断轮号。例如在该系列第 3 轮目录尚不存在时，可以运行下列其中一条，各组均沿用原模型、资源与安全配置。启动器会等待场景所有权，真实模型调用沿用平台原有凭据读取机制。

```bash
python3 -Bu "$W/run_grasp_reobservation.py" 3 --fixed-kernel
python3 -Bu "$W/run_grasp_reobservation.py" 3 --fixed-kernel --combined
```

正式双爪开度第 9 个路径配对的独立组已完成首批 5 次，5 次均通过，宿主实际收到 10 条命令。以轨迹首末位置之差计，左爪位移范围为 26.14–28.77 毫米，右爪为 26.13–28.12 毫米。目标为 30 毫米；每次都核对空载起点、末端实测位置与 SDK 到位反馈。[此次 5 条记录](../实验数据/d2-opt2-matched/D2-formal-s1-route-opt2-feedback-r9/gripper-series/completed.json)

#### 联合组首次完成抓取重新观测后四步搬运

修复计账槽的 Opt1+Opt2 联合组在真实 DeepSeek Flash 任务中完成四步，耗时 **208.29 秒**，最大抬升 **316.78 毫米**，释放后的最终水平误差 **1.670 毫米**。原始轨迹中，抬高且双爪同时接触的时长为 87.12 秒，释放后稳定观察到 32.90 秒。首次接近时原定位帧已经过 6.657 秒，系统拒绝原帧，再以独立新帧复核几何。实际下发时，新帧及安全帧年龄分别为 0.150 秒和 0.611 秒。内核回执为 32 次接纳、1 次拒绝。工作流为 `wf-cd674146-4cf0-4828-bc6d-070da03c86ad`。物理及视觉门控核验（本机记录）<!-- build/bench/D2-diag-reobserve-fixed-opt12-cycles-r1/grasp-reobservation-verification.json -->

本次有 52 次回调调度登记，运动类与感知类各 26 次。94 个用户态实际反馈周期全部对应到内核任务的开始与结束记录。启动进程显示 1 个虚拟处理器、4096 MiB 内存、KVM 硬件虚拟化及启用私有写入快照的 QCOW2 磁盘。差分镜像实际占用 1,380,352 字节，原始虚拟内容已逐扇区比较。独立组使用相同磁盘格式的复测在单独目录记录。逐周期记录（本机记录）<!-- build/bench/D2-diag-reobserve-fixed-opt12-cycles-r1/control-period-verification.json --> · 磁盘比对（本机记录）<!-- build/bench/D2-diag-reobserve-fixed-opt12-cycles-r1/seed-storage.json --> · 实际启动参数（本机记录）<!-- build/bench/D2-diag-reobserve-fixed-opt12-cycles-r1/qemu-identity.json -->

#### Exp-B 空载连续两箱的运行与判定

已在运行前登记每组 5 条独立双箱链，配对内交替组次，每条链单独开机。每箱沿用原实验的自然语言指令、模型审批和一次场景复位。一次复位将同一仿真实例恢复到初始摆放，场景代数加一；两箱之间保留客户机、Pilot（机器人技能执行代理）、仿真进程和场景实例。每箱之外保存各进程身份和启动时间，每箱之内保存模型终态、四步执行编号、真实宿主命令、轨迹与内核计数。第 1 箱实跑失败会停止该链，保留失败证据，第 2 箱记为未执行。启动或预热失败且未提交模型的尝试单列。预登记顺序（本机 `build/bench/D2-opt2-integration/chain-idle-order.json`） · 串行队列（本机 `build/bench/D2-opt2-integration/chain-series-state.json`）

SR（双箱成功率）按两箱均物理通过且客户机连续的链计数，GC（子目标完成率）以实测达成的步骤数除以 8，Avg. Len（平均连贯链长）按首次中断前的连续成功步数求均值。每箱要求物体至少抬高 80 毫米、双侧接触持物和释放后稳定分别至少 1 秒、最终水平误差不超过 5 毫米。SPL（用底盘行走距离加权的成功率）沿用原固定工位实验的平面直线路程口径。每箱从真实轨迹初始位置到取箱工位、再到放箱工位计算理想长度，终点采用机器人路径规划器成功返回的世界坐标；实走距离来自 MuJoCo 底盘轨迹。两箱均成功时，将两箱理想长度之和除以理想与实走总长的较大值；失败链计 0。成功链若缺工位依据，SPL 记为缺测。

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
W=build/bench/D2-opt2-integration
python3 scripts/bench/current_native_trial.py "$W" --save
python3 scripts/bench/summarize_chain_pairs.py "$W" --save
# 新启动或在无人持有队列锁时接续已登记的五个配对
python3 -Bu "$W/run_chain_series.py" --first 1 --last 5
# 单箱已产出结果后，重算该箱的物理指标及调用编号
python3 scripts/bench/read_chain_box.py build/bench/D2-formal-chain-idle-opt2-feedback-r1/box-01
```

当前箱次读取运行中试次的 `chain-active.json`，或由上述现场命令读取。每箱的 `identity-before.json` 和 `identity-after.json` 保存客户机、Pilot、宿主仿真进程与场景身份；`box-result.json` 保存逐箱结果，`chain-result.json` 汇总整链。正式分母只计实际提交的独立链。正式汇总（本机 `build/bench/D2-opt2-integration/chain-idle-summary.json`）

#### 相同内核与磁盘格式的抓取重新观测诊断

两组均用同一内核、1 个虚拟处理器、4096 MiB 内存、KVM 硬件虚拟化和原版 3 秒求解预算。两次启动都从各组经校验的 raw 原始基盘加载 QCOW2 差分镜像，启用私有写入快照，场景种子均为 7。独立 Opt2 关闭运动、感知线程的专用调度登记，联合组开启，其他参与该项诊断的机制相同。实际启动与配对校验（本机记录）<!-- build/bench/D2-diag-reobserve-fixed-opt2-feedback-r2/paired-geometry-storage.json -->

| 实测指标 | 独立 Opt2 | Opt1+Opt2 |
|---|---:|---:|
| 自然语言输入至执行完成 | 188.42 秒 | 208.29 秒 |
| 最大抬升 | 316.71 毫米 | 316.78 毫米 |
| 抬高且双爪同时接触 | 77.43 秒 | 87.12 秒 |
| 释放后稳定观测 | 32.64 秒 | 32.90 秒 |
| 最终水平误差 | 1.260 毫米 | 1.670 毫米 |
| 内核视觉门控接纳／拒绝 | 32／1 | 32／1 |

本对诊断中，独立组少用 19.87 秒，落点误差小 0.410 毫米。每组只有一次端到端观察，耗时包含模型服务、规划和物理执行，不能从这一个样本估计调度的平均收益。两组均满足 5 毫米落点门槛，以上诊断各自保留在正式分母之外。独立组逐动作核验（本机记录）<!-- build/bench/D2-diag-reobserve-fixed-opt2-feedback-r2/grasp-reobservation-verification.json --> · 联合组逐动作核验（本机记录）<!-- build/bench/D2-diag-reobserve-fixed-opt12-cycles-r1/grasp-reobservation-verification.json -->

#### S1 抓取规划与命名姿态的预登记

GenerateCandidates（生成抓取候选）和 MoveToPosture（移动到命名关节姿态）各预登记每组 30 次，分为 6 个配对，每台新启动的客户机各运行 5 次。每轮使用一次真实定位返回的物体位姿、尺寸和版本生成候选。随后用同一候选执行不计时的双爪开度与接近动作，在空载机械臂已有位移时调用原始 travel（行驶）姿态。这样可以从物理轨迹区分真正回位和初始位置已经到位的调用。两项各自保存框架任务编号、内核任务编号、准入至回收的时间、处理器用时、宿主命令及轨迹。首次正式双箱链终止并释放场景后，独立控制器再按场景锁接续。已预登记的数目和正式结果分列。预登记（本机 `build/bench/D2-opt2-integration/s1-workers-order.json`） · 当前队列（本机 `build/bench/D2-opt2-integration/s1-workers-state.json`）

```bash
cd /home/oslab/core_race/EmbodiedOS-Sim
W=build/bench/D2-opt2-integration
python3 scripts/bench/summarize_s1_workers.py "$W" --save
# 仅在该队列没有持锁控制器时用于启动或接续
python3 -Bu "$W/run_s1_workers.py" --first 1 --last 6
```

#### Exp-B 首条正式双箱链

2026-12-11，正式配对 1 首先运行独立 Opt2，连续两箱均完成。QEMU 客户机进程 59854 和 MuJoCo 仿真进程 59783 在两箱前后共四个检查点的进程号与启动时钟一致；场景实例始终为 `f9fe56ea-5a4f-4e00-ad30-1aafbf6cc648`。两箱实际执行的场景代数依次为 2、3。Pilot 的实例和进程号 320 也一致；该客户机的进程统计接口对 Pilot 启动时钟返回 0，不能单独以该字段验证其启动时刻。每箱创建独立的 DeepSeek 对话、审批计划和工作流，两箱合计 8 个互异的技能执行编号。整链结果（本机记录）<!-- build/bench/D2-formal-chain-idle-opt2-feedback-r1/chain-result.json -->

| 指标 | 第 1 箱 | 第 2 箱 |
|---|---:|---:|
| 自然语言输入至执行完成 | 196.33 秒 | 188.33 秒 |
| 最大抬升 | 316.78 毫米 | 316.78 毫米 |
| 抬箱且双爪接触时间 | 80.41 秒 | 80.92 秒 |
| 释放后稳定观察 | 30.85 秒 | 31.41 秒 |
| 最终水平误差 | 1.369 毫米 | 1.606 毫米 |
| 内核门控接纳／拒绝 | 32／1 | 32／1 |
| 成功步骤 | 4/4 | 4/4 |

两箱各自端到端耗时合计 384.66 秒。从整链检查开始到证据与场景回收结束为 428.85 秒，含两箱之间的核验和最后的回收。按两次路径规划的实际工位坐标计算，理想总路程 3.400 米，实走 3.427 米，整链 SPL 为 0.9921。独立组目前实测 1 条、通过 1 条、还差 4 条；这一条的 GC 为 1.0，连续成功步数为 8。联合组正式双箱仍待实跑。第 1 箱原始记录（本机记录）<!-- build/bench/D2-formal-chain-idle-opt2-feedback-r1/box-01/box-result.json --> · 第 2 箱原始记录（本机记录）<!-- build/bench/D2-formal-chain-idle-opt2-feedback-r1/box-02/box-result.json --> · 正式分母（本机 `build/bench/D2-opt2-integration/chain-idle-summary.json`）

#### 历史 S4 负载重叠的复核

仅取历史 Exp-A 前台调用计时边界内的样本，按相邻两次采样的计数差复算。原生 Linux、StarryOS Fair 与历史 Opt1 分别观测到 202、851、761 次后台规划成功，96、371、330 次网页快照刷新，以及 83、84、78 次 GLB（三维模型文件）下载完成。Linux 的 53 个采样和历史 Opt1 的 276 个采样中，分别有 52 和 155 个相邻采样区间，同时观测到 CPU 累计时钟、规划、快照及模型下载字节数增长。区间内计数共同增长不能给出各项操作在区间内精确到单一时刻的重叠。Fair 的 348 个有效采样缺少 CPU 工作者时钟字段，因此该项重叠缺测。原先的内存程序采用 128 MiB 滚动保留，也缺少类别 3 后台计算的内核准入回执。这些历史证据保留原归属，新两组严格 S4 分母仍待实跑。复算命令为 `python3 scripts/bench/audit_legacy_s4_overlap.py build/bench/D2-opt2-integration --save`。原始采样与复算结果（本机 `build/bench/D2-opt2-integration/historical-s4-overlap.json`）

#### 联合组首条连续链的资源等待

联合组第 1 对、第 1 箱在北京时间 15:45:56 提交原始指令，15:46:07 批准 DeepSeek 计划。15:53:02 读取工作流时，上层状态为运行中，唯一任务仍为待分配，原因为 `waiting_resource`（等待符合计划条件的设备）。计划批准范围和任务资源条件都将机型限定为 `r1_pro_tote_gripper`。在线设备标识为 `r1_pro_tote_gripper-1`，机型字段为 `r1_pro_chassis`。此时技能子任务数为 0，设备空闲，底盘仍在初始位置，左右爪均无接触。已耗时间发生在实体技能分派之前。保留原计划、原观察时限及正式试次目录；终态由原控制器归档。现场回执（本机记录）<!-- build/bench/D2-formal-chain-idle-opt12-cycles-r1/box-01/waiting-resource-observed.json -->

#### 连续搬运审批前校验接入正式入口

首轮联合组从提交到批准约 10 秒。在 15:53 的回执中，批准后约 6 分 56 秒仍无技能下发。之前的修复只覆盖单独的诊断启动方式，正式连续搬运没有启用。进一步从计划接口读到同一个错误机型同时存在于审批范围和任务资源要求。旧校验在仅修正审批范围的回放里仍会放行。现在正式连续搬运入口对两组的新客户机都启用设备校验，每份计划审批前读在线设备并逐任务核对。发现错误时最多请求模型重新生成一次，原有审批范围、安全约束和求解预算继续生效。原始错误计划在只读回放中被拦截，仅修正审批范围也被拦截，两层正确的构造对照通过。这三项只验证判断逻辑。现场计划与设备字段（本机记录）<!-- build/bench/D2-formal-chain-idle-opt12-cycles-r1/box-01/scope-proposal-and-device.json --> · 只读回放（本机记录）<!-- build/bench/D2-formal-chain-idle-opt12-cycles-r1/box-01/preapproval-replay.json -->

16:00 已启动接续控制器，等待原控制器释放排他锁。首轮失败归档后，使用新目录复测两箱，复测不进入正式分母。后续第 2 至 5 对的两组使用同一新审批方式，计时包含实际纠正耗时。首对与后续配对应分层报告。新控制器逐箱比对校验过的计划编号、修订号、审批工作流、真实动作与物理终态。控制器登记（本机 `build/bench/D2-opt2-integration/chain-scope-successor-r1.json`） · [正式实验入口](../../../build/bench/D2-opt2-integration/run_camera_clock.py)

#### 空载正式单箱的计时时间与无动作等待

20 个已归档空载自然语言单箱的实测端到端时间合计 71.08 分钟，其中 18 个成功单箱的中位数为 212.81 秒。合计包含失败试次实际用时，不含各试次之间的启动、切换和证据收集。这个数值解释有真实业务发生的部分；联合组连续两箱首试的批准后等待发生在技能分派之前，须另外计时。StarryOS 工作流观察上限为 1800 秒（30 分钟）。[正式逐轮计时](../实验数据/d2-opt2-matched/D2-opt2-integration/formal-matrix.json) · [工作流观察逻辑](../../../scripts/bench/exp_a_latency.py)

#### 历史三组连续两箱的同口径复算

逐箱重读 60 份真实自然语言回执与物理轨迹。单箱通过要求四个独立技能执行完毕、双爪同时接触且抬高至少 80 毫米持续 1 秒、释放后稳定至少 1 秒、末帧水平误差至多 5 毫米。整链另核对两次计划会话、两个工作流、八个技能执行编号、同一平台标识以及连续两次场景代数。表中耗时是物理通过单箱从输入到终态的中位数。

| 历史组 | 负载 | 物理通过箱数 / 10 | 连续两箱通过 / 5 | 完成子目标 / 40 | 连续完成步数均值 / 8 | 单箱中位秒 |
|---|---|---:|---:|---:|---:|---:|
| Linux | 空载 | 7 | 2 | 31 | 5.4 | 164.93 |
| Linux | 历史满载 | 8 | 3 | 34 | 6.8 | 170.26 |
| Fair | 空载 | 10 | 5 | 40 | 8.0 | 244.05 |
| Fair | 历史满载 | 8 | 4 | 37 | 6.8 | 681.71 |
| Opt1 | 空载 | 10 | 5 | 40 | 8.0 | 281.07 |
| Opt1 | 历史满载 | 7 | 3 | 33 | 6.6 | 826.11 |

30 条历史链中，按归档时的平台身份规则复算，逐箱物理结论和平台连续性结论均与原记录一致。历史 Fair 空载五条链共用一个启动平台，轨迹没有逐帧场景标识，连续性由运行边界的设备标识及轨迹代数支持。历史 Opt1 空载五条链同样共用一个启动平台。Linux 空载第 4 条在更换平台后执行了第 2 箱，表中保留该箱业务结果，整链失败。历史满载沿用原负载实现，旧记录不能提供现在要求的类别 3 后台缓冲持续持有和计算仲裁证据。旧结果未归入当前两组的正式分母，各组同规格性能比较仍需匹配版本、资源和负载。

从仓库根目录复算：

```bash
python3 scripts/bench/audit_historical_chains.py --out build/bench/D2-opt2-integration/historical-chain-audit.json
```

逐箱复算依据（本机 `build/bench/D2-opt2-integration/historical-chain-audit.json`） · 历史满载原始重叠记录（本机 `build/bench/D2-opt2-integration/historical-s4-overlap.json`）

#### 固定四步历史满载试次与启动失败

再次核对三组各 10 个历史满载固定流程的物理判据、四个执行编号与后台进程计数。Linux 通过 6/10、Fair 通过 10/10、历史 Opt1 通过 9/10。三组各有 10 个前台驱动计时区间出现 CPU 计数、后台规划完成数、快照数及模型下载字节同时增加。历史 Opt1 第 5 至 10 轮各有 1 次后台启动未进入计时，成功启动保存在各轮的 `-background-2` 目录。此处的重叠观测覆盖整个前台驱动区间，不能推断每个物理控制周期都有四类干扰，也未记录现设计的类别 3 缓冲持有和计算仲裁。历史 Fair 这 10 轮有 CPU 工作者计时，与历史 Exp-A 驻留能力测试缺 CPU 计时是两批数据。

从仓库根目录运行 `python3 scripts/bench/audit_legacy_s4_overlap.py build/bench/D2-opt2-integration --fixed --save` 可复核。固定四步的逐次负载证据（本机记录）<!-- build/bench/D2-opt2-integration/historical-s4-fixed-overlap.json -->

#### 联合组首条正式连续链的失败终态

16:16:27 归档。模型于 15:46:07 获批后一直等待机型匹配。工作流观察达到 1800 秒上限时，服务端最后状态为运行中，实验观察结果为超时。自输入至观察终态共 1811.19 秒。共 36,074 帧，底盘水平位移为零，接触样本、业务能力调用及技能执行编号均为零。第 2 箱没有提交，完成步数 0/8，落点误差无实物放置可测。轨迹中箱体原地静止的时间不计为释放后稳定。两组首对的正式结果为独立组 1 条通过、联合组 1 条失败。新入口的复测另目录计量。失败终态复核（本机记录）<!-- build/bench/D2-formal-chain-idle-opt12-cycles-r1/resource-timeout-reviewed.json --> · 整链分母（本机 `build/bench/D2-opt2-integration/chain-idle-summary.json`）

#### 独立组抓取候选和姿态移动的首批正式测量

16:20:08 收到首批终态。独立 Opt2 的 5 次 GenerateCandidates（生成抓取候选）和 5 次 MoveToPosture（机械臂移动到预设行进姿态）全部通过。候选与同一轮定位图像一一对应，5 个规划作业的内核编号依次为 2、4、6、8、10；5 个姿态作业为 3、5、7、9、11。每次均完成准入、实际处理、唯一终态和回收。候选接口耗时中位数 1.413 秒，姿态接口 3.163 秒；姿态调用每次关联一个宿主命令，单次最大关节转角在 0.667 至 0.670 弧度之间。独立组未登记专用关键线程。以上每项 5 次均在同一次启动内，距离各项 30 次的正式目标各余 25 次。首批回执（本机记录）<!-- build/bench/D2-formal-s1-workers-opt2-feedback-r1/worker-block.json --> · 逐次核验与统计（本机 `build/bench/D2-opt2-integration/s1-workers-summary.json`）

#### 主机休眠与复测排队的时间

Windows 系统电源事件 2477 记录本地时间 16:23:20.839 进入睡眠、17:17:45.926 唤醒，墙钟跨度 54 分 25.09 秒。前后接续控制器的进程与启动时钟相同。休眠发生在路径规划第 13 对联合组的正式调用之前；该调用在唤醒后 17:18:04 开始、客户端计时 0.798 秒，通过。休眠时间属于排队期间的墙钟间隔，不计入能力或自然语言搬运耗时。联合组抓取候选和行进姿态随后各 5/5 通过，接口中位数分别为 1.465 和 3.597 秒。5 次姿态调用在联合组各登记一次关键线程，同条件独立组均为零。Windows 电源与试次回执（本机记录）<!-- build/bench/D2-opt2-integration/host-suspend-20261211T162320.json --> · 联合组首批能力（本机记录）<!-- build/bench/D2-formal-s1-workers-opt12-cycles-r1/worker-block.json -->

#### S2 固定四步空载正式实验的启动与复核

两组各预登记 10 轮独立客户机，每对交替确定先后。S2 在同一场景依次通过技能接口提交源工位导航、抓取、携物导航和放置，沿用原固定四步函数的复位和参数。逐步记录请求、执行编号、轨迹和接口终态。双爪抬升与释放稳定由原严格物理判据重算；另查规划及姿态作业准入、实际图像导入、门控释放、姿态宿主命令和逐周期调度。直接技能调用独立于模型会话，不能据此报告自然语言计划时间。机型修复双箱已通过，首次固定四步控制器正在等共享场景。命令在仓库根目录执行。

```bash
W=build/bench/D2-opt2-integration
python3 "$W/run_fixed_idle_series.py"
python3 scripts/bench/summarize_fixed_pairs.py "$W" --save
```

逐轮原始结果在试次的 `result.json`、`physical-outcome.json` 和 `fixed-result.json`。预登记与控制器状态可独立核对。固定四步运行顺序（本机 `build/bench/D2-opt2-integration/fixed-idle-order.json`） · 正式计数（本机 `build/bench/D2-opt2-integration/fixed-idle-summary.json`）

#### 联合组机型校验修改后的真实连续两箱复测

12 月 11 日 17:34:53 归档。联合组第 1 对启动尝试 2 使用新的审批前机型检查，同一客户机先后提交两条真实 DeepSeek Flash 搬运指令。两箱各有独立的会话、批准计划和工作流，共 8 个不同的技能执行编号。QEMU 进程 70074、宿主物理进程 70003 的启动时钟在四次边界检查中一致，同一场景的实测代数依次为 2、3。每箱均通过双爪接触、抬升、持物、释放和落点判据。

| 箱次 | 输入至终态（秒） | 最大抬升（毫米） | 抬升状态双爪接触（秒） | 释放后稳定（秒） | 落点水平误差（毫米） | 对应内核周期 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 211.48 | 316.74 | 91.48 | 35.83 | 1.591 | 83/83 |
| 2 | 219.32 | 316.76 | 91.70 | 36.89 | 1.613 | 103/103 |

输入至终态的两箱时间合计 430.81 秒，含测前检查与证据回收的整链耗时 485.51 秒。路径效率为 0.9910，按两次实际规划得到理想路程 3.400 米、底盘实际行进 3.431 米。两份首案均兼容实际设备，均在检查后批准。线上重新请求模型纠正的次数为 0。程序对旧错误首案的拦截已有单独回放证据，本次验证的是正式入口校验和真正完成搬运。原先超时仍计为正式失败，复测单列。

从仓库根目录，用 `python3 scripts/bench/audit_chain_approvals.py build/bench/D2-opt2-integration --save` 对照每份首案、机型检查、最终审批编号和工作流；逐箱完整回放沿用 `read_chain_box.py`。连续两箱原始回执（本机记录）<!-- build/bench/D2-formal-chain-idle-opt12-cycles-r1-a2/chain-result.json --> · 新旧审批方式逐箱对照（本机 `build/bench/D2-opt2-integration/chain-approval-audit.json`）

#### 后台缓冲占用与固定四步的单因素对照

12 月 11 日 17:48，该诊断已登记，正在等待独立 Opt2 的第一个空载固定四步试次完成并释放场景。两次使用同一来源的客户机镜像、内核、单核、4096 MiB 内存、3 秒求解预算、动作安全门槛和四个固定技能。干扰试次增加一个后台进程，向 StarryOS 导入内存文件，每块写满 1 MiB（1,048,576 字节），以类别 3（尽力服务的后台任务）持有租借直到前台结束。内核拒绝超配额申请时返回 EDQUOT（配额已满）。正常模式下单个所有者上限为 2 MiB，整个后台类别上限为 4 MiB。一个进程即可触发前者，实验分别读取所有者拒收、容量拒收和总拒收计数来鉴别原因。

前台提交前须观测到真实持有和首次拒收；计时区间核对同一进程、同一批缓冲句柄、持续占用及新增拒收，结束后核对句柄释放和后台字节数回到测前值。前台仍须通过实际接触、抬升、持物、释放和落点验收。此处尚无该干扰试次的实测结论，四类干扰同时重叠的 S4 仍须单独运行。控制器在仓库根目录以 `python3 build/bench/D2-opt2-integration/run_fixed_buffer_control.py` 启动，现有控制器持锁期间由它接续。试次归档后查看 `background-buffer/samples.jsonl`、`fixed-result.json` 和 `pressure-comparison.json`。预登记（本机 `build/bench/D2-opt2-integration/buffer-control-order.json`） · 当前阶段（本机 `build/bench/D2-opt2-integration/buffer-control-state.json`）

#### 联合组第 2 个正式连续搬运试次

12 月 11 日 17:56:09，Opt1+Opt2 第 2 个正式配对内第一个试次完成。两条真实 DeepSeek Flash 指令各自生成机型兼容的首案，均经审批，线上模型改写计数为零。4 次身份检查核对到客户机进程 73286、宿主仿真进程 73215、同一 Pilot 实例和同一场景；两箱的场景代数依次为 2、3。两个不同工作流产生 8 个不同技能执行编号。逐箱从实际轨迹核验双爪接触、抬升、持物、释放和落点。

| 箱次 | 输入至终态（秒） | 抬升（毫米） | 抬箱后双爪接触（秒） | 释放后稳定（秒） | 落点误差（毫米） | 核对到的内核周期 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 286.50 | 316.57 | 143.20 | 44.30 | 2.033 | 80 |
| 2 | 267.82 | 316.71 | 124.32 | 44.92 | 1.817 | 73 |

两条指令的输入至终态合计 554.32 秒，整条链从测前准备至归档 609.12 秒。两箱各有 32 次新鲜度接纳、1 次拒绝。实际底盘路程 3.430 米，按工位规划的理想路程 3.400 米，路径效率 0.9914。联合组正式目标 5 条，已测 2 条，1 通过、1 失败，余 3 条。此前第 1 条的启动尝试 2 已通过，单列复测。独立组正式已测 1 条，通过 1 条，余 4 条。第 2 对原始回执（本机记录）<!-- build/bench/D2-formal-chain-idle-opt12-cycles-r2/chain-result.json --> · 各组正式分母（本机 `build/bench/D2-opt2-integration/chain-idle-summary.json`） · 逐箱审批（本机 `build/bench/D2-opt2-integration/chain-approval-audit.json`）

#### 空载固定四步首个正式试次与磁盘维护边界

独立 Opt2 的第 1 次固定四步共 205.91 秒。前往取货工位、抓取、携箱导航和放置分别占 14.27、70.81、56.23 和 64.47 秒。4 个技能编号产生 24 条宿主动作，按步骤分别为 1、13、1、9 条。独立复核将各命令关联到对应技能编号、能力调用、同一场景代数和真实帧，匹配 4 个内核能力作业。抓取首段原帧 21 在宿主收到动作时已过去 5.683 秒，门控拒绝后以安全帧 30 和新深度帧 31 复核，新深度帧年龄为 0.121 秒。共 51 次缓冲导入，内核新鲜度检查 32 次接纳、1 次拒绝。实测抬升 316.73 毫米，抬箱后双爪接触 104.50 秒，放开后稳定 34.30 秒，水平落点误差 1.817 毫米。用 `python3 scripts/bench/audit_fixed_dispatch.py build/bench/D2-formal-s2-fixed-opt2-feedback-r1 --save` 独立复核命令与帧。[四步终态](../实验数据/d2-opt2-matched/D2-formal-s2-fixed-opt2-feedback-r1/fixed-result.json) · 逐次动作与帧（本机记录）<!-- build/bench/D2-formal-s2-fixed-opt2-feedback-r1/fixed-dispatch-audit.json -->

独立组正式连续两箱第 2 对于 18:19:43 归档，两箱均通过物理判据，用时 218.08 与 220.50 秒，误差 0.977 与 1.641 毫米。该轮与宿主在线磁盘排查及缓存清理发生时间重叠，保留原正式分母并标记性能干扰。已登记同参数、单独目录的无维护复测。18:21:55 至 18:24:07 的离线压缩发生在试次之间。维护前核对客户机释放和所有正式清单摘要，恢复后重启 5 个队列控制器。第一个恢复的试次是联合组固定四步第 1 对。连续两箱原始回执（本机记录）<!-- build/bench/D2-formal-chain-idle-opt2-feedback-r2/chain-result.json --> · 性能干扰及复测（本机记录）<!-- build/bench/D2-opt2-integration/disk-maintenance-20261211/overlap-chain-pair2.json --> · 压缩前后字节数（本机记录）<!-- build/bench/D2-opt2-integration/disk-maintenance-20261211/windows-compaction.json -->

恢复后的联合组首个固定四步已完成。全程 250.40 秒，最大抬升 316.85 毫米，水平落点误差 1.858 毫米，24 条宿主动作、51 次缓冲导入、83 个实际反馈周期与 83 个内核作业匹配。原单核 KVM、4096 MiB、3 秒求解预算与内核摘要均已复核。[联合组固定四步终态](../实验数据/d2-opt2-matched/D2-formal-s2-fixed-opt12-cycles-r1/fixed-result.json) · 恢复验收（本机记录）<!-- build/bench/D2-opt2-integration/disk-maintenance-20261211/post-restore-check.json -->

#### 后台缓冲首试的真实停滞与复测条件

独立 Opt2 的单因素缓冲试次在 18:33:20 提交第 1 步，18:33:35 提交抓取，18:44:50 归档失败。客户机中的后台进程保留了 2 个各 1 MiB 的真实句柄。最后一份样本时共尝试导入 2303 次，内核返回 2301 次 EDQUOT（配额已满）。原探针每次尝试前都重新建内存文件并写入 1 MiB，截至最后一份样本已准备约 2.25 GiB 的累计输入。该数值表示累计写入量，最后观测的后台受管占用为 2 MiB。探针停止上报后宿主物理服务仍响应，客户机网页健康请求 3 秒超时。客户机诊断控制台仍能读取内存数据。现有证据尚不能判定存在内核内存泄漏。

共留存 16710 帧、12 条宿主命令，测得最高抬升 85.56 毫米，最后采样时双爪仍接触箱体。缺少完成释放及落点，水平落点误差留空。后台清理回执缺失使首试未写出完整流程返回数据，独立保留两次技能提交与编号、物理轨迹和内存采样。直接通过本试次专用 MuJoCo 接口停止已核对身份的场景，并通过 QEMU 管理接口释放快照。后续 5 次启动曾在客户机创建前因上一个快照尚未退出而失败；保留启动日志，未增加正式业务分母。

另目录启动尝试 2 使用相同内核、介质、工况和原固定四步。每个接纳的 1 MiB 缓冲仍有独立的输入页；遭拒后保留一份已封存、尚未接纳的输入，对它再次提出完整导入请求。每次仍按原 20 毫秒休眠间隔申请。单独记录输入实际准备次数、内核尝试和拒收、各技能的重叠区间和回收。原业务返回值在清理后台前写入，能独立判断业务结局和回收结局。

原始失败及指标（本机记录）<!-- build/bench/D2-diag-fixed-buffer-opt2-feedback-r1/pressure-failure-review.json --> · 启动失败原始记录（本机记录）<!-- build/bench/D2-opt2-integration/buffer-control-recovery-r1/preflight-failures.json --> · 复测状态（本机记录）<!-- build/bench/D2-opt2-integration/buffer-control-retest-state.json -->


#### 独立 Opt2 单因素缓冲复测

18:55:05 归档复测。对照使用相同内核、只读种子盘、1 个虚拟处理器、4096 MiB 内存和原 3 秒求解预算。下表的耗时从前台提交到终态。两行各有一次成功试次，无法用其差值估计后台负载对性能的平均影响。

| 工况 | 前台四步耗时 | 最大抬升 | 水平落点误差 | 宿主动作数 |
|---|---:|---:|---:|---:|
| 同配置空载对照 | 205.91 秒 | 316.73 毫米 | 1.817 毫米 | 24 |
| 后台持续申请，保留已接纳缓冲 | 183.09 秒 | 316.76 毫米 | 1.715 毫米 | 24 |

后台进程准备了 3 份真实的 1 MiB 输入，其中两份分别获得独立句柄和租约，第三份在配额已满期间重复请求。内核记录 8549 次所有者配额拒收，与进程收到的错误数逐次累计一致。整个前台窗口内获得 176 份样本，最大相邻采样间隔为 1.49 秒，样本覆盖区间内至少新增 8412 次拒收。任务结束时两个租约均归还，后台占用回到原值。53 次成功导入可分解为 51 次前台导入和 2 次后台导入。原始首试记录仍保留，复测仅验证了这一种干扰。配对设置与结果（本机记录）<!-- build/bench/D2-diag-fixed-buffer-opt2-feedback-r1-a2/pressure-comparison.json --> · 后台句柄、租约与区间计数（本机记录）<!-- build/bench/D2-diag-fixed-buffer-opt2-feedback-r1-a2/buffer-interval-audit.json -->

| 前台技能 | 提交到终态 | 宿主动作数 | 技能区间采样数 | 区间内观测到的新增拒收下界 |
|---|---:|---:|---:|---:|
| 导航到取货位 | 15.92 秒 | 1 | 14 | 568 |
| 抓取 | 62.18 秒 | 13 | 61 | 2907 |
| 携箱导航 | 44.61 秒 | 1 | 43 | 2027 |
| 放置 | 60.25 秒 | 9 | 58 | 2765 |

每个技能只计入其起止时刻以内的样本，分别求得的下界之和小于整段下界。抓取时旧深度帧年龄为 5.573 秒，被新鲜度门控拒绝。实际下发动作改用第 33 帧，当时帧龄为 0.122 秒。四个技能执行编号分别关联内核作业 1 至 4 和对应宿主动作。轨迹实测抬升后的双爪接触持续 84.29 秒，释放后稳定 35.27 秒。18:55:12 收到本试次场景和客户机释放回执。动作与帧复核（本机记录）<!-- build/bench/D2-diag-fixed-buffer-opt2-feedback-r1-a2/fixed-dispatch-audit.json --> · 物理判据（本机记录）<!-- build/bench/D2-diag-fixed-buffer-opt2-feedback-r1-a2/physical-outcome.json -->

以下命令从仓库根目录执行。第一个命令接续已登记的第二次诊断，会复用已有终态。后两条命令读取留存数据，分别复算逐技能缓冲重叠与动作证据。

```bash
W=build/bench/D2-opt2-integration
T=build/bench/D2-diag-fixed-buffer-opt2-feedback-r1-a2
python3 "$W/run_fixed_buffer_control.py" --attempt 2
python3 scripts/bench/audit_retained_buffers.py "$T" --save
python3 scripts/bench/audit_fixed_dispatch.py "$T" --save
```

#### 独立 Opt2 正式连续两箱第 3 对与分母

第 1 箱在 18:57 提交真实自然语言指令。用会话编号关联客户机日志，DeepSeek Flash 模型节点向服务发出请求，等候 HTTP 响应头 300.235 秒后超时。应用在 301.048 秒时记录计划等待超时。服务器与客户端之间哪一段造成等待，现有记录不能定位。会话有匹配的模型运行编号，完成对话轮数为零，无计划、无审批、无工作流或技能执行编号。5998 帧轨迹中双爪同时接触为零，宿主动作数为零。末帧中箱子距目标约 1208.39 毫米，成功落点误差留空。第 2 箱未提交。19:02:17 归档原始正式失败。第 3 对独立组仅登记一次正式，另目录复测沿用 300 秒上限和同一指令。请求与物理证据（本机记录）<!-- build/bench/D2-formal-chain-idle-opt2-feedback-r3/proposal-timeout-reviewed.json --> · 两组正式分母（本机 `build/bench/D2-opt2-integration/chain-idle-summary.json`）

运行 `python3 scripts/bench/audit_chain_proposal_timeout.py build/bench/D2-formal-chain-idle-opt2-feedback-r3 --save` 可按原始运行编号复核等待响应头超时、模型轮数、动作数和抬升。逐箱读取脚本将末帧距目标的距离和完成放置后的水平误差分别输出。旧版回执的 `final_xy_mm` 曾在没有放置时也存末帧距离，正式汇总兼容旧回执并保留原件。

#### 独立 Opt2 第 3 块的候选与姿态单项

第 11、12 轮各完成一次候选生成和一次返回行进姿态。第 13 轮候选生成也已计入正式分母。其后，运动能力的安全接近准备在几何重新验证期间收到 `VISION_REJECTED`（视觉帧超过 1.5 秒有效期）。准备调用有框架编号和拒绝回执，宿主收到与之对应的动作数为零。第 13 轮的正式姿态调用尚未提交。独立组候选与姿态正式累计分别为 13/30 与 12/30；联合组两项各为 10/30。准备失败及五次已测调用（本机记录）<!-- build/bench/D2-formal-s1-workers-opt2-feedback-r3/setup-expiry-reviewed.json -->

为保持正式分母，恢复开机后第 13 轮重新定位并生成当前帧候选，候选仅用于未计时的安全准备。只补第 13 轮姿态，以及第 14、15 轮各两项。新入口在安全接近被拒时也保存门控回执，包含重新观测的帧和拒绝原因。原 1.5 秒门槛保持有效。用 `python3 scripts/bench/summarize_s1_workers.py build/bench/D2-opt2-integration --save` 可区分预登记块数与实际开机数，并检查每一项是否重复。续测清单（本机 `build/bench/D2-opt2-integration/s1-workers-continuations.json`）

#### S4 后台批量规划的单因素登记

同一客户机中两个低关键线程向类别 3 的软件仲裁队列提交作业。每次获准后，在重置后的真实场景快照上用生产 SDK（软件开发工具包）的 A* 栅格搜索与路径平滑算法，交替计算取放工位之间的 24 条路径。后台只计算路径，前台使用原版四步操作和原求解预算。对照为相同配置的空载独立组。核验要求包含真实地图、各作业的计算时间与路径、唯一终态与回收、四个技能期间的后台工作，以及至少一例先排队的低关键任务在前台执行后才获准。19:11 时已排队，尚无实测结果。控制器为 `python3 build/bench/D2-opt2-integration/run_fixed_buffer_control.py --batch-planning`。已有控制器时读状态即可；试次归档后用 `python3 scripts/bench/audit_batch_planning.py build/bench/D2-diag-fixed-batch-opt2-feedback-r1 --save` 复核。试次登记（本机 `build/bench/D2-opt2-integration/batch-control-order.json`） · 控制器状态（本机 `build/bench/D2-opt2-integration/batch-control-state.json`）

#### 独立 Opt2 第 2 对无磁盘维护的连续两箱复测

19:16:44 核对通过。相同客户机连续获得两个真实模型计划，两份首案均兼容，8 个不同的技能执行编号全部完成，两箱均有抬升、持箱、释放并稳定的轨迹。核对内核、磁盘、资源、场景、审批方式和客户机释放后，将这条链登记为单独复测。两次输入至终态合计 488.60 秒，整链从准备到证据回收结束为 542.40 秒。

| 箱次 | 输入到终态 | 最大抬升 | 抬升后双爪接触 | 放置后稳定 | 水平误差 |
|---|---:|---:|---:|---:|---:|
| 1 | 232.98 秒 | 316.65 毫米 | 103.29 秒 | 40.85 秒 | 1.727 毫米 |
| 2 | 255.62 秒 | 316.55 毫米 | 119.84 秒 | 42.79 秒 | 1.464 毫米 |

原第 2 对在清理期间两箱分别为 218.08、220.50 秒。单次无维护复测反而更慢，现有样本不足以估计清理对耗时的影响。复测不改动正式成功率。同条件和释放核对（本机记录）<!-- build/bench/D2-opt2-integration/disk-maintenance-20261211/clean-retest-state.json --> · 逐箱运行、终态和轨迹（本机记录）<!-- build/bench/D2-formal-chain-idle-opt2-feedback-r2-a2/chain-result.json -->

#### 正式矩阵覆盖口径

截至 19:23，独立 Opt2 与联合组各有 33 个登记格。每组仅空载自然语言单箱达到登记轮数，另有 9 格已开始、23 格还没有正式回执。达到轮数的单箱格仍保留独立组的两次正式失败。两组的 23 个未测格分别包含 10 个四负载条件下的单项或流程、2 个感知门控对照、4 个过载消融变体、3 个导航或定位工况、4 个故障工况。同规格 Linux 客户机及其他设计稿要求的组间对照另列。用 `python3 scripts/bench/summarize_formal_matrix.py build/bench/D2-opt2-integration --save` 可逐格读取目标、已测、通过、失败、待测轮号和缺测原因。[逐格覆盖审计](../实验数据/d2-opt2-matched/D2-opt2-integration/formal-coverage-audit.json)

第 17 对两组路径规划均通过。独立组与联合组接口计时分别为 0.682 和 0.449 秒，规划计算的线程处理器时间分别为 70.48 和 49.59 毫秒。两次规划均未请求宿主运动。两台客户机分别完成第 11 至 15 轮双爪开度测量，每轮均有两条宿主动作回执和实际双爪反馈，随后两台客户机均已释放。配对路径复核（本机 `build/bench/D2-opt2-integration/s1-route-summary.json`） · 双爪及传感能力回执（本机 `build/bench/D2-opt2-integration/s1-capability-summary.json`）


#### 类别 3 后台批量规划的实测

独立 Opt2 在一核 KVM、4096 MiB、原 3 秒求解预算和同一份种子盘上完成固定四步。后台只运行两条类别 3（低关键性）的批量规划线程。19:30:11 已释放场景和客户机。相同配置空载对照为 205.91 秒、1.817 毫米；加载规划后为 **330.89 秒、3.187 毫米**。本次耗时增加 124.98 秒。两种条件各一次，无法据此估计长期平均差异。物理轨迹记录最大抬升 316.62 毫米，抬升后的双爪接触持续 89.87 秒，释放后稳定 35.65 秒，24 条宿主动作全部关联到四个技能编号。同条件对照（本机记录）<!-- build/bench/D2-diag-fixed-batch-opt2-feedback-r1/pressure-comparison.json --> · 物理判据（本机记录）<!-- build/bench/D2-diag-fixed-batch-opt2-feedback-r1/physical-outcome.json -->

后台从同次复位的 MuJoCo 场景获取地图。SDK 建出的栅格有 960 个占用单元。后台 14464 个作业各计算 24 条工位间的路径，共 347136 条，其中 14458 个作业至少被观测到一次排队。离线用相同版本的地图转换、A* 搜索和路径平滑代码复算，检查两个方向的路径、格数及每批结果摘要。前台 4 个作业加后台 14464 个，恰好对应内核 14468 次准入、14468 次完成和 14468 个终态，结束时队列占用回到零。

| 前台技能 | 用时（秒） | 前台内核作业编号 | 更早排队但后执行的后台编号 | 确认在该技能内开始并结束的后台批数 |
|---|---:|---:|---:|---:|
| 导航取箱 | 22.95 | 514 | 513 | 1113 |
| 抓取 | 120.59 | 1660 | 1659 | 5473 |
| 携箱导航 | 71.70 | 7174 | 7173 | 2655 |
| 放置 | 115.36 | 14146 | 14145 | 5174 |

与空载四步逐段相比，导航取箱、抓取、携箱导航、放置分别多用 8.68、49.78、15.47、50.89 秒。抓取和放置合计多用 100.67 秒。四个前台规划或姿态作业从提交到回调开始的时间合计从 1.10 毫秒增至 108.42 毫秒，其中包括轮询和调度开销。这段等待只能解释约 0.11 秒的增量。后台线程在四个技能区间内可确认的计算时间合计至少 100.42 个处理器秒。该数值量化了单核上的处理器竞争；要把前台每一秒的变化归因到处理器、反馈调度或物理等待，还需要各段线程账目与重复试次。

这里的“先执行”由客户机队列等待、计算起止和终态时戳共同判定。例如取箱导航的后台作业 513 比前台作业 514 早提交 17.21 毫秒，却在 514 完成后 1.58 毫秒才开始计算。两者都保留了唯一终态和回收回执。每个技能都有两条后台线程实际消耗处理器时间。逐技能统计利用同步请求的收发先后限定时间区间，无须假设宿主与客户机时钟有相同起点。此项验证了队列竞争下前台配置的执行顺序。关闭优先级的正式消融以及四类干扰同时开启的严格 S4 仍待实测。逐作业与路径复算（本机记录）<!-- build/bench/D2-diag-fixed-batch-opt2-feedback-r1/batch-interval-audit.json --> · 动作、帧与宿主命令（本机记录）<!-- build/bench/D2-diag-fixed-batch-opt2-feedback-r1/fixed-dispatch-audit.json -->

下一项是四路处理器竞争的单因素对照。客户机的四个进程各运行一条计算线程，使用原基准的浮点运算循环。每次汇报保留线程编号、处理器时间和完成的运算批数。前台的每个技能均须覆盖四条线程的实际计算，终态还要核对线程退出和物理轨迹。19:34 处于共享场景等待队列。控制器入口为 `python3 build/bench/D2-opt2-integration/run_fixed_buffer_control.py --cpu-workers`，已有控制器时直接读取状态。归档后用 `python3 scripts/bench/audit_cpu_contention.py build/bench/D2-diag-fixed-cpu-opt2-feedback-r1 --save` 复算。试次登记（本机 `build/bench/D2-opt2-integration/cpu-control-order.json`） · 实际状态（本机 `build/bench/D2-opt2-integration/cpu-control-state.json`）

#### 独立 Opt2 第 3 对模型响应超时后的原条件复测

19:41:51 另目录复测完成。继续使用 300 秒计划等待上限，两次真实 DeepSeek Flash 指令均在各自首份方案核对设备型号后批准，生成两个工作流、8 个唯一技能执行编号。第一箱用时 254.48 秒，抬升 316.73 毫米，落点误差 1.344 毫米；第二箱用时 255.63 秒，抬升 316.54 毫米，误差 1.462 毫米。两箱抬升后双爪接触分别持续 110.82、117.51 秒，释放后稳定分别持续 48.84、42.35 秒。四次运行边界检查确认平台身份一致，场景代数依次为 2、3。该复测说明在原等待上限内平台可以完成两次自然语言搬运；原轮的模型响应超时仍计入正式失败。独立组正式连续两箱仍为已测 3/5、2 通过、1 失败。整链结果（本机记录）<!-- build/bench/D2-formal-chain-idle-opt2-feedback-r3-a2/chain-result.json --> · 原失败、复测和正式分母（本机记录）<!-- build/bench/D2-opt2-integration/D2-formal-chain-idle-opt2-feedback-r3-provider-timeout-retest.json -->

#### 第 13 轮姿态准备再次中止时的帧龄

独立组第 3 块补测开机后成功重新定位并生成候选。第 13 轮未计时的安全接近再次被拒。这次保存了完整门控回执。候选原始第 42 帧已有 5.317 秒，客户机确认保持后读到独立的第 52 帧。最终检查时，第 52 帧为 990.41 毫秒，另一张必查的安全帧（第 51 帧）已达 1590.82 毫秒，超过原 1500 毫秒门槛 90.82 毫秒。该调用未下发宿主动作，正式姿态未提交，已通过的候选和姿态计数均未增加。帧龄与保持（本机记录）<!-- build/bench/D2-formal-s1-workers-opt2-feedback-r3-a2/setup-expiry-reviewed.json --> · 原始两帧核验（本机记录）<!-- build/bench/D2-formal-s1-workers-opt2-feedback-r3-a2/setup-13/clearance-gate.json -->

第三次开机已另目录登记。针对这一种错误，在确认保持、原请求无后续宿主动作、独立深度帧有效而安全帧最终过期时，准备步骤可再采一次真实 RGB-D（彩色与深度）图像，核对同场景、同代数、更新的帧编号和宿主拍摄时刻、1.5 秒有效期，然后将原命令交给完整的几何和双帧检查再执行一次。两次准备各自归档。19:49 第三次开机正在排队，这项恢复的实测效果仍待验收。控制器另修正了归档异常时登记原因与错误原因重名的问题。接续清单（本机 `build/bench/D2-opt2-integration/s1-workers-continuations.json`） · 控制器现场（本机 `build/bench/D2-opt2-integration/s1-workers-state.json`）

#### 联合组第 2 次固定搬运的落点偏移

19:50:39，联合组第 2 对固定四步完成。耗时 240.83 秒，最大抬升 316.80 毫米，抬升后双爪接触持续 118.15 秒，放置后稳定 32.17 秒，最终水平误差 3.648 毫米。4 个技能执行编号对应 24 条宿主动作，51 次缓冲导入，92 个实际反馈周期与内核记录匹配。19:50:56 收到同一场景及客户机的释放回执。联合组已完成 2/10 次固定流程，独立组已完成 1/10。[正式终态与执行编号](../实验数据/d2-opt2-matched/D2-formal-s2-fixed-opt12-cycles-r2/fixed-result.json) · [逐周期核验](../实验数据/d2-opt2-matched/D2-formal-s2-fixed-opt12-cycles-r2/control-period-verification.json)

为确定偏移在哪一段出现，将放置技能的两个 `Release`（松爪）调用逐一对应到宿主收到命令的时刻，再读取同场景、同代数的物理轨迹。下表给出箱体水平位置距槽位中心的距离。松爪前取第一条命令之前最近的轨迹样本，两爪首次无接触取第二条命令之后的样本。再次接触指两爪均已失去接触反馈后，至少一爪重新报告挂钩或夹持接触。

| 固定四步试次 | 首次松爪前（毫米） | 两爪首次无接触（毫米） | 其后再次接触 | 最终误差（毫米） |
|---|---:|---:|---|---:|
| 独立组空载第 1 次 | 1.839 | 1.805 | 0 段 | 1.817 |
| 联合组空载第 1 次 | 1.844 | 1.843 | 0 段 | 1.858 |
| 联合组空载第 2 次 | 2.560 | 2.555 | 右爪 1 段 | 3.648 |
| 独立组仅后台批量规划 | 2.136 | 2.162 | 右爪 2 段 | 3.187 |

联合组第 2 次在松爪前已偏离目标 2.560 毫米。以第一条松爪命令为零点，第二条在 1.175 秒到达，1.195 秒采到两爪均无接触。13.643 至 14.611 秒，连续 25 个样本再次报告右爪接触，其间箱体偏差向量从（1.827，−1.675）变为（−2.269，−2.918）毫米。14.655 秒两爪再次无接触，到末帧箱体又水平移动 4.312 毫米，最终偏差为（1.869，−3.133）毫米。4.312 毫米表示这两个箱体位置之间的距离，其方向与此前的偏移部分抵消。释放后采样最大间隔为 0.074 秒。这些轨迹能区分松爪前定位偏差、撤臂期间再次接触和随后稳定三个阶段。现有记录没有逐接触对的受力数据，不能仅由这些试次把误差归因给调度器或某个接触力。联合组第 2 次时间线（本机记录）<!-- build/bench/D2-formal-s2-fixed-opt12-cycles-r2/placement-timeline.json --> · 同组第 1 次（本机记录）<!-- build/bench/D2-formal-s2-fixed-opt12-cycles-r1/placement-timeline.json --> · 后台规划对照（本机记录）<!-- build/bench/D2-diag-fixed-batch-opt2-feedback-r1/placement-timeline.json -->

在仓库根目录运行 `python3 scripts/bench/audit_placement_timeline.py build/bench/D2-formal-s2-fixed-opt12-cycles-r2 --save` 可复算。脚本也接受已归档的连续搬运单箱目录，并在原始物理验收失败时标记无有效落点。

截至 19:58，对两组正式空载自然语言连续搬运已经归档的 8 箱按同一口径复算。6 箱通过物理验收，均为两爪首次无接触后直到末帧未再报告接触，落点误差 0.977 至 2.033 毫米。另 2 箱在放置前失败，时间线标为无有效落点。该统计未加入复测，也未将失败链中没有提交的第 2 箱算作一次试验。逐箱释放复核（本机 `build/bench/D2-opt2-integration/formal-chain-placement.json`）

## 四个客户机处理器工作者对一次完整搬运的影响

相同的 StarryOS 内核、磁盘、单个虚拟处理器、4096 MiB 内存和原版 3 秒求解预算下，独立 Opt2 的空载四步用时 205.91 秒。加入四个客户机工作者后，实测 476.28 秒（7 分 56 秒），增加 270.37 秒，为空载的 2.31 倍。落点水平误差从 1.817 变为 2.153 毫米。双爪抓住箱体，抬升 316.66 毫米，抬升后观测到双爪接触 110.55 秒。共核对 4 个独立技能执行编号、24 条宿主动作、51 次图像缓冲导入。首次双爪均无接触时误差为 2.164 毫米，至末帧均未重新接触。每个条件各一轮。同条件比较（本机记录）<!-- build/bench/D2-diag-fixed-cpu-opt2-feedback-r1/pressure-comparison.json --> · 物理轨迹对时（本机记录）<!-- build/bench/D2-diag-fixed-cpu-opt2-feedback-r1/placement-timeline.json -->

四个工作者各自运行原实验的浮点计算循环。每项技能内均核对了四条线程的处理器时钟和已完成循环数。首次导航、抓取、携物导航、放置期间，四条后台线程合计分别至少实际占用 **26.82、131.96、52.79、113.38 处理器秒**，总计至少 **324.95 处理器秒**。该下界只取完全落在技能开始与结束之间的采样，各段之和均小于同一客户机时钟所测的区间长度，符合一个虚拟处理器的容量。末次采样已经确认全部工作者退出。该结果量化了单核争用，尚缺浏览器独立负载及四类干扰同时运行的正式轮次。逐技能时钟及身份（本机记录）<!-- build/bench/D2-diag-fixed-cpu-opt2-feedback-r1/cpu-interval-audit.json --> · 四步终态（本机记录）<!-- build/bench/D2-diag-fixed-cpu-opt2-feedback-r1/fixed-result.json -->

从仓库根目录可用 `python3 scripts/bench/audit_cpu_contention.py build/bench/D2-diag-fixed-cpu-opt2-feedback-r1 --save` 复算线程时钟，用 `python3 scripts/bench/audit_fixed_dispatch.py build/bench/D2-diag-fixed-cpu-opt2-feedback-r1 --save` 核对动作及内核回执。

## 原生网页负载的单因素试验

已为独立 Opt2 登记同介质、同内核的固定四步试次。当前使用独立的 Windows Edge 配置，从浏览器访问该轮 StarryOS 客户机网关的 Studio 页面。试验程序在同源页面内刷新项目快照、轮询机器人状态、重复下载 GLB（二进制 glTF 三维模型）。请求间隔分别为收到上次响应后 1000、250、1000 毫秒。每次快照必须对应本轮场景，每次状态必须包含实际机器人，完整模型须核验文件头、版本号及声明字节数。每项前台技能都要采到三类请求的进展，并保存四步物理结果。该试验测量网页流量与搬运的重叠，未测量网页绘制帧率。20:15 时共享场景正由联合组正式第 3 对连续搬运使用，该网页试验已排队。预登记条件（本机 `build/bench/D2-opt2-integration/browser-control-order.json`） · 控制器状态（本机 `build/bench/D2-opt2-integration/browser-control-state.json`）

从仓库根目录使用 `python3 scripts/bench/current_native_trial.py build/bench/D2-opt2-integration --save` 可查看场景占用。控制器入口为 `python3 build/bench/D2-opt2-integration/run_fixed_buffer_control.py --studio-browser`，本轮已有控制器。在试次归档后，可用 `python3 scripts/bench/audit_studio_browser.py build/bench/D2-diag-fixed-browser-opt2-feedback-r1 --save` 按技能复算。浏览器已收字节数包括跨技能传输的片段，完整模型数仅在校验整文件后增加。

## 联合组第 3 对正式连续两箱

20:20 完成。两次提交均使用真实 DeepSeek Flash。相同的 QEMU（客户机虚拟机进程）、Pilot（执行技能的客户机进程）和 MuJoCo（物理仿真进程）贯穿两箱，场景代数从 2 变为 3。两个工作流有 8 个不同技能执行编号，各关联 24 条物理命令。实际底盘路径合计 3.433 米，两次路径规划给出的理想总距离为 3.400 米，SPL（结合搬运成功与实际路径长度的指标）为 0.9905。两箱均在双爪接触、抬升、释放后稳定，首次双爪均离开后直至末帧都没有再次显示夹爪接触。整链回执（本机记录）<!-- build/bench/D2-formal-chain-idle-opt12-cycles-r3/chain-result.json --> · 逐箱落点与接触（本机 `build/bench/D2-opt2-integration/formal-chain-placement.json`）

| 实测项 | 第 1 箱 | 第 2 箱 |
|---|---:|---:|
| 应用开始计时至工作流终态 | 318.57 秒 | 288.37 秒 |
| 开始计时至待审批计划通过资源核对 | 33.51 秒 | 8.54 秒 |
| 从该核对点至首次可测物理运动 | 19.46 秒 | 18.70 秒 |
| 从首次物理运动至工作流终态 | 265.60 秒 | 261.12 秒 |
| 已审批回执至首条宿主物理命令 | 19.10 秒 | 18.38 秒 |
| 最大抬升 / 末帧落点水平误差 | 316.70 / 1.290 毫米 | 316.66 / 1.535 毫米 |
| 匹配的内核反馈控制周期 | 75 | 84 |

首箱比次箱多用 30.20 秒，其中 **24.97 秒** 出现在计划就绪前。两份首案都匹配实际机器人，均未触发在线纠正。应用在创建会话前开始计时，计划就绪包含查询与机型核对；首段耗时不能单独归因于模型推理。原轨迹采样器以底盘位移超过 1 毫米、偏航或关节变化超过 5 毫弧度中任一条件判定首动。表中三个连续区间之和等于总耗时，审批至命令一行使用独立回执，已与上述区间重叠。两次应用侧首次可见文本分别为 6.69、7.94 秒。全工作流分别计量 10、9 次模型调用及 68770、65802 个 Token（模型文本计量单位）。在仓库根目录运行 `python3 scripts/bench/audit_chain_timing.py build/bench/D2-opt2-integration --save` 可复算；已归档的 10 个正式箱次和 6 个复测箱次均保留组别与归属。超时后未启动的第二箱没有虚构计时。逐箱计时及口径（本机 `build/bench/D2-opt2-integration/chain-timing.json`）

## 独立 Opt2 第 13 至 15 轮候选与姿态的续测

20:24 第三次启动完成上一轮尚未提交的 5 项。第 13 轮返回行进姿态用时 5.075 秒。第 14、15 轮生成抓取候选分别用时 1.805、1.833 秒，返回行进姿态分别用时 4.708、4.201 秒。三次姿态动作各有 1 条宿主物理命令，单关节最大变化分别为 0.670、0.667、0.667 弧度。两次候选计算各有一次内核作业及回收，宿主运动命令数为零。第 13 轮为准备姿态而重算的候选保持在计时分母外。两类能力目前在独立组各通过 15/30 轮，在联合组各通过 10/30 轮。正式单项汇总（本机 `build/bench/D2-opt2-integration/s1-workers-summary.json`）

三轮准备动作均在第一次完整核验时通过。第 13 轮新深度帧和安全帧最终年龄上界分别为 130.67、694.15 毫秒，均低于原 1500 毫秒门槛。上一次第 13 轮准备时，安全帧已达 1590.82 毫秒，保持后没有向宿主下发命令。此次续测验证了新客户机上的正常分支及 5 个正式能力调用；针对拒绝后再取一帧并重提的恢复分支触发次数为零。前两次原始拒绝均保留。本次三轮核验与五项回执（本机记录）<!-- build/bench/D2-formal-s1-workers-opt2-feedback-r3-a3/setup-continuation-reviewed.json --> · 前次拒绝记录（本机记录）<!-- build/bench/D2-formal-s1-workers-opt2-feedback-r3-a2/setup-expiry-reviewed.json -->

独立 Opt2 的 S2 空载固定四步第 2 对也已归档。四个技能均通过，端到端用时 244.24 秒，落点误差 2.372 毫米，抬升 316.67 毫米，共核对 24 条宿主动作及 51 次缓冲导入。两组各完成 2/10 轮。[四步回执](../实验数据/d2-opt2-matched/D2-formal-s2-fixed-opt2-feedback-r2/fixed-result.json) · 释放时序（本机记录）<!-- build/bench/D2-formal-s2-fixed-opt2-feedback-r2/placement-timeline.json -->

### Studio 浏览器首试与状态校验修复

原生网关在实际 Edge 中打开了 Semantic Studio，启动窗口内核验 144 份项目快照、35 个完整 GLB（三维模型，共 421399580 字节）。576 次机器人状态响应被脚本拒绝。实际 HTTP 响应与服务端实现都将机器人列表置于 `snapshot.robots`，首试读取顶层 `robots`。已用同一个真实响应核验旧路径找不到机器人、新路径能找到本轮机器人。首试在启动窗口结束后归档，前台技能提交 0 次。修复仅改变取值路径，新试次沿用相同的设备身份要求、内核、负载频率和时间门槛。首试复核（本机记录）<!-- build/bench/D2-diag-fixed-browser-opt2-feedback-r1/browser-schema-review.json --> · 首试终态（本机记录）<!-- build/bench/D2-diag-fixed-browser-opt2-feedback-r1/fixed-result.json -->

#### 浏览器请求与放置终态的分别核对

修正机器人列表字段后，独立 Opt2 的第二次浏览器试次累计获得 219 份正确的场景快照、825 次正确的机器人状态和 33 个通过文件头与长度核验的完整模型（397,319,604 字节），正常运行窗口内请求错误为 0。四项技能的窗口内都观测到三类负载继续推进。搬运在 335.41 秒后以等待处理结束：箱体最大抬升 316.61 毫米，前三步完成，放置时的下降动作已通过图像门控并抵达宿主。轨迹上箱体中心从 0.6223 米下降至约 0.3195 米，末帧两爪仍接触，释放命令数为零。该轮没有有效放置误差。原始动作回执未保留下降命令的关节终态，不能仅凭轨迹断定超时或关节超差。已登记保留宿主命令终态、关节误差及技能错误的原条件续测，结果在新目录记录。浏览器及物理结果分项复核（本机记录）<!-- build/bench/D2-diag-fixed-browser-opt2-feedback-r1-a2/place-approach-review.json --> · 现场优先队列（本机 `build/bench/D2-opt2-integration/s4-priority-order.json`）

空载联合组第 4 对连续两箱已独立核验，分别用时 294.19、299.39 秒，水平落点误差 1.574、0.800 毫米。同一客户机完成 8 步，按原始路径计算的 SPL 为 0.9910。累计正式 4 条已测，3 条通过，1 条失败。第 4 对整链记录（本机记录）<!-- build/bench/D2-formal-chain-idle-opt12-cycles-r4/chain-result.json -->

#### 原生 Studio 浏览器随完整搬运通过

独立 Opt2 第三次启动沿用第二次的内核、介质、真实网页、负载频率、3 秒求解预算和原放置门槛，新增动作结束后的命令回读。这轮在 366.80 秒内完成四步，抬升 316.70 毫米，末帧落点误差 0.787 毫米；相同资源的空载固定四步为 205.91 秒、1.817 毫米。观测到 24 条宿主命令、51 次图像缓冲导入，两条释放命令已送达，末帧两爪均无接触。下降命令的最大关节误差为 0.0008812 弧度，原容差为 0.012 弧度，宿主回执为成功。此前失败轮缺少这一终态，无法据此判定其具体超差值。同条件比较（本机记录）<!-- build/bench/D2-diag-fixed-browser-opt2-feedback-r1-a3/browser-comparison.json --> · 下降命令与轨迹（本机记录）<!-- build/bench/D2-diag-fixed-browser-opt2-feedback-r1-a3/place-descent.json -->

浏览器窗口内共取得 250 份场景快照、945 次状态、39 个完整 GLB，共 469,559,532 字节。记录到请求错误 0 次；结束时主动取消 1 个在途请求。以下各行只计完整落在该技能起止时刻之内的浏览器采样区间，故不能与总数相加核销。

| 前台技能 | 场景快照 | 机器人状态 | 完整模型 | 传输字节 |
|---|---:|---:|---:|---:|
| 首次导航 | 17 | 66 | 2 | 31,168,443 |
| 抓取 | 99 | 380 | 15 | 173,101,569 |
| 携物导航 | 48 | 184 | 8 | 93,520,668 |
| 放置 | 79 | 293 | 13 | 157,174,785 |

在仓库根目录运行 `python3 scripts/bench/audit_studio_browser.py build/bench/D2-diag-fixed-browser-opt2-feedback-r1-a3 --save` 可复算上表。首试和第二次失败分别保存在独立目录中。这三轮均为单因素诊断。四种干扰同开另设独立组与联合组资格试次，并按预登记顺序安排正式固定四步。每次保留宿主命令时钟、四类负载共同区间和物理结果。逐技能浏览器取样（本机记录）<!-- build/bench/D2-diag-fixed-browser-opt2-feedback-r1-a3/browser-interval-audit.json --> · [四负载配对与成功条件](../实验数据/d2-opt2-matched/D2-opt2-integration/s4-fixed-order.json)
#### S4 首次合载与启动修复

独立 Opt2 首次同时施加四类干扰，在搬运提交前达到 60 秒的负载就绪时限。浏览器、缓冲和后台规划已启动。处理器负载脚本经客户机控制台串行投送，在写入探针源文件后约 60.37 秒才取到启动脚本，单因素对照为 0.23 秒。首次工作回报在 63.88 秒可见 3 个工作线程，到 64.06 秒结束回报才可见全部 4 个。四项负载均已收尾，没有可计算的搬运用时或落点误差。

复测将脚本投送与负载运行分开。客户机先逐个校验三个探针并回报已待命，真实浏览器就绪后，由同一个信号放行处理器、图像缓冲和规划负载。原 60 秒就绪检查仍要求四个处理器工作线程均取得进展，并保留缓冲、规划与浏览器的实际活动检查。新目录保存待命、放行、就绪和技能起止时间。记录启动成功与验证四类干扰贯穿实际搬运，分别取自两个阶段。首次启动失败的时序对照（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1/bootstrap-delay-review.json --> · [复测登记](../实验数据/d2-opt2-matched/D2-opt2-integration/s4-fixed-order.json)

#### 四负载已启动，抓取在复观测前安全停止

第二次独立 Opt2 资格试次越过了启动故障。自共同放行算起，图像缓冲在 1.99 秒、四路处理器竞争在 2.34 秒、后台规划在 9.08 秒达到实测就绪条件，9.10 秒提交首次导航。首次导航完成，用时 71.69 秒；抓取在 182.49 秒后进入等待处理。全轮 254.67 秒，四项技能仅完成一项，箱体没有可测抬升，也没有有效落点。已取得两项技能的不同执行号、20 次缓冲导入和五条真实宿主命令。运行与命令终态（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a2/motion-terminals.json --> · 逐步结果（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a2/fixed-result.json -->

两次接近命令的旧候选观测年龄上界分别为 42.69 和 38.64 秒。运动门控先准入当时的安全帧，随后保持并确认静止花去约 1.43 和 1.03 秒，到达复观测环节时剩余寿命已耗尽，两次轮询数均为零。第三次尝试的两个夹爪命令所见年龄上界为 2.526 和 2.553 秒，超过 1.5 秒限值，门控均拒绝。五条已送达宿主的命令均已成功，其中不含这两次被拒的接近命令。

修复将确认静止提前到接近动作的安全帧请求之前。找到更新的独立深度帧后，由原门控检查该次读取的实际图像字节，省去重复取帧。场景代次、图像缓冲、几何位移、两个新鲜度检查、1.5 秒年龄上限和 3 秒求解预算保持原值。两组各自生成独立介质增量，已逐字节核对并保留旧版本。新版本的空载与满载试次分别登记，共用同组修复后的同一介质。物理及机制验收需读取新试次终态。失败时序与重测原因（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a2/clearance-hold-review.json --> · [复测顺序](../实验数据/d2-opt2-matched/D2-opt2-integration/s4-fixed-order.json)

按宿主单调时钟取四类负载共同覆盖的区间，首次导航有 70.90 秒重叠，四个处理器工作线程各获得 7.71 至 7.76 秒处理器时间；后台规划实际完成 823 批，缓冲新增 2254 次配额拒绝，浏览器取得 27 份快照、104 次状态、2 个完整模型。失败的抓取仍有 181.31 秒重叠，分别记录 1650 批规划、5675 次配额拒绝、62 份快照、253 次状态与 5 个完整模型。后两项技能没有执行记录。失败试次的实际重叠窗口（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a2/partial-overlap.json -->

修复后独立组的同镜像空载对照已完成四步，耗时 224.45 秒，抬升 316.68 毫米，释放后水平误差 1.637 毫米。保持确认先于安全帧请求。接近动作检查的安全帧序号为 28，独立复观测序号为 29，提交时各自年龄上界为 687.69 和 110.03 毫秒，均小于 1.5 秒，宿主收到同一命令号。空载数据单独保留，用于计算相同版本的满载退化。空载结果（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1/fixed-result.json --> · 保持与帧龄回执（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1/hold-first-audit.json -->

#### 满载下取帧往返与客户机校验分段

第三次独立组满载资格试次已实际检验提前确认静止的修改。首次导航完成；抓取以等待处理结束。全轮 269.98 秒，完成 1/4 步，无有效抬升或落点。第三次接近尝试中，原生安全帧 349 通过了内核检查。独立取帧已实际发起 1 次，但完成时原安全帧已过期。另有两条夹爪命令和一条接近命令，在取得有效门控许可前被拒。

| 被拒的观测 | 宿主捕获到提供（毫秒） | 客户机请求往返（毫秒） | 客户机收图到内核判定（毫秒） | 判定时帧龄上界（毫秒） |
|---|---:|---:|---:|---:|
| 夹爪，帧 180 | 221.0 | 1047.0 | 1033.6 | 2301.6 |
| 夹爪，帧 179 | 548.2 | 813.8 | 1353.3 | 2715.3 |
| 接近，帧 276 | 560.7 | 803.4 | 793.3 | 2157.5 |

为单独验证收图后本地处理的影响，门控现在直接从已封印并受内核管理的文件描述符回读图像，与真实传入的图像字节比较，检查深度图格式和样本，最后照常执行内核时效检查。门控回执新增缓冲处理、线程实际占用处理器和完成深度验证的时间。原生感知能力仍输出原图工件和回执。对这一版本另行登记空载与满载试次，已失败的满载数据不进入成功样本。实际拒绝的分段耗时（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a3/gate-latency-review.json --> · 逐条命令终态（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a3/motion-terminals.json -->

旧镜像的独立组空载连续搬运第 4 对，第一箱有实际释放，386.15 秒，误差 1.545 毫米。该箱机制核验失败，第二箱未发起，整链保留为正式失败。第一箱同时段宿主有低优先级镜像校验，耗时比较另需同条件试次。上述单因素及满载资格测试使用独立目录。连续搬运终态（本机记录）<!-- build/bench/D2-formal-chain-idle-opt2-feedback-r4/chain-result.json --> · 宿主并发记录（本机记录）<!-- build/bench/D2-formal-chain-idle-opt2-feedback-r4/host-staging-overlap.json -->

直接读取受管缓冲的空载对照完成四步，242.61 秒，抬升 316.65 毫米，释放后误差 1.519 毫米。实测 51 次缓冲导入，30 次门控都读取内核管理的已封印文件描述符，缓冲处理墙钟时间中位数为 1.44 毫秒。单次空载总用时受各技能及物理反馈影响，这一轮不能用于推断整体提速。镜像配对的空载结果（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a2/fixed-result.json --> · 每次门控的交付与处理时间（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a2/direct-frame-audit.json -->

#### 满载中两次取帧的实测间隔

第四次独立组满载资格试次耗时 278.89 秒，完成首次导航，抓取失败，无有效抬升或落点。六条夹爪指令均通过，三次接近动作的第一张安全帧也都进入了门控。判定后至 1.5 秒期限只剩 110、406 和 124 毫秒。每次均实际发起第二次取帧，每次都在第一次安全帧到期后返回。原始失败留档。三次命令与剩余有效期（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a4/paired-depth-review.json -->

下一版本为同一个接近命令成对传输深度图。原生客户机确认机器人保持后发起请求，物理宿主读取原传感器生产器在请求后连续发布的两张真实深度图、保持状态下的场景几何及底盘位姿。每帧保留捕获时刻、序号、原始像素和场景代次。客户机仍逐图完成缓冲导入和内核时效判定；原候选一旦过期，仍须独立复观测与几何检查。以请求发出、宿主收到、宿主响应、客户机收到四个时刻保守限定时钟偏移，并为时钟速率差留余量。物理宿主在接收同一命令时另以自己的单调时钟检查两张实际图像均不超过 1.5 秒。两组另配同版本空载对照；分组使用的内核调度机制和资源规格延续原设置。

成对取帧版本的独立组空载对照通过。四步 236.81 秒，抬升 316.62 毫米，最终误差 2.677 毫米。原生客户机在提交时对序号 31 和 32 的深度帧判定年龄上界为 720.89 和 103.21 毫秒；物理宿主收到同一命令时，用实际捕获时刻算得帧龄为 734.79 和 117.19 毫秒。这两个位置之间包含命令传输时间。空载物理结果（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a3/fixed-result.json --> · 两帧的客户机与宿主回执（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a3/paired-depth-audit.json -->

#### 首次满载启动后物理搬运完成，宿主睡眠使本轮失去满载资格

第五次独立组资格试次的四个技能均完成。按原始轨迹复算，实际双爪接触、抬升 316.58 毫米、运输、释放、落稳均通过，最终水平误差为 2.114 毫米。客户机与宿主所在 WSL 的单调钟记录 604.29 秒；这一数值不包含整段 Windows 睡眠，不能用于同条件耗时比较。Windows 系统事件确认睡眠原因为按钮或合盖。四项技能各自窗口内的原生网页采样数为 204、170、0、0，本轮没有严格 S4 通过记录。原控制器在浏览器收尾异常后跳过了部分机制汇总，独立物理复核保留四个执行号和原始轨迹。后续试次读取 Windows 系统事件，在浏览器收尾失败时仍归档物理和内核回执；下轮使用相同客户机镜像、宿主程序、浏览器及四项负载。原始物理记录（本机 `build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a5/result.json`） · 物理与浏览器分项结论（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a5/interrupted-physical-review.json --> · 宿主系统事件（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a5/background-browser/host-power-event.json -->

#### 连续满载中的最后一次命令传输

第六次独立组满载资格试次取得完整的 Windows 系统事件查询和浏览器结束回执，未发现睡眠事件。首次导航完成，抓取的接近命令未获宿主接受。前台耗时 148.46 秒，无有效抬升与落点。序号 165、166 的两张帧在客户机提交前的年龄上界为 1304.25 和 814.64 毫秒，两次检查通过。请求的往返时间为 1462.9 毫秒，其中包含 828.1 毫秒的宿主服务时间（包括等待相机真实发布）。宿主用自身单调钟验收命令时返回 HTTP 409，实际年龄已越过 1500 毫秒上限。原回执没有拒绝时的数值年龄。原始失败分解（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a6/command-transit-review.json -->

后续版本在取帧前发送完整的原始接近轨迹，物理宿主只暂存经过原接口模型验证的命令。客户机照常执行双帧与几何检查，通过后在同一条 TCP 连接上发出一次性提交。提交关联同一机器人、场景代次、命令号和暂存回执。宿主收取提交时再次核对两帧实际年龄，实际发给物理引擎的载荷就是暂存载荷。若连接失效，沿用原命令号查询执行状态。该版本新设独立的空载和满载试次；提交后的回执另存宿主收取时刻和两帧捕获时刻。

联合组空载第 21 次路径规划在正式能力提交前遇到预热故障。原生物理服务等待首张彩色图像超时，返回 HTTP 500。原虚拟机中复核宿主相机后能读到 31,384 字节的彩色图和 5,435 字节的深度图，但同客机再次通过真实能力接口取帧仍超时。两次预热分别归档，该实例已释放；正式路径规划未发起。新试次先核对相同场景代次的两路真实传感器，再通过客户机提交取图能力。预热检查（本机记录）<!-- build/bench/D2-formal-s1-route-opt12-cycles-r21/camera-startup-review.json --> · 未提交的原始故障（本机记录）<!-- build/bench/D2-formal-s1-route-opt12-cycles-r21/startup-failure.json -->

暂存命令版本的同镜像空载对照通过。完整四步用时 184.56 秒，抬升 316.69 毫米，最终误差 1.567 毫米。实际接近轨迹载荷 98,292 字节。宿主确认收到同一连接的一次性提交时，两个实际捕获年龄为 602.94 和 76.70 毫秒。暂存载荷及提交时钟（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a4/staged-clearance-audit.json --> · 空载结果（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a4/fixed-result.json -->


### Opt2 满载第七次资格试验与放箱后撤臂

场景代次 2 的四个执行均有四类干扰重叠，实测公共时窗依次为 54.2、337.0、108.5、187.6 秒。原生 Studio 收到 302 次场景快照、1,232 次机器人状态和 24 个完整三维模型。Windows 在本轮持续运行。抓取避障命令在同一连接获宿主接受时，两幅深度图年龄为 1,115.31、590.26 毫秒，箱体抬升 316.60 毫米。两次释放能力均成功，末帧左右夹爪均已脱离，箱体水平误差为 3.898 毫米。第 4 步在释放后的最后一次撤臂进入等待决策。前台共用时 692.81 秒，正式四步完成 3 步，本次资格验证失败。

该撤臂请求取到的深度图在宿主发送时已存在 572.01 毫秒，请求往返 847.73 毫秒，客户机收包至内核检查再耗时 270.10 毫秒，合计年龄上界 1,689.84 毫秒，超过 1,500 毫秒。内核拒绝后机器人确认保持，宿主没有收到该条运动命令。新试次要求普通机械臂运动读取原生深度相机在请求抵达后发布的一帧，记录宿主的请求、捕获、发送时钟，并把同一帧与实际运动编号关联。客户机继续导入并验证真实图像，由内核执行时限检查，物理运行时在接收命令时再按捕获时刻校验。该修改已登记同镜像空载对照和新的满载重测。

失败终态及四阶段真实干扰（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a7/retreat-motion-review.json --> · 原始运行结果（本机 `build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a7/result.json`）

请求后取帧版本的 Opt2 空载对照四步全部完成，用时 188.13 秒，抬升 316.78 毫米，落点误差 1.596 毫米。12 条普通机械臂运动的深度帧均由实际相机在对应请求抵达后发布，其中双爪释放后的四次运动，在宿主接收其命令时图像年龄分别为 113.21、109.55、163.57、154.59 毫秒。逐命令时钟与内核检查（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a5/post-request-motion-audit.json --> · 七项验收（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a5/priority-verdict.json -->

### Opt2 满载第八次资格试验

首次导航完成，抓取返回等待决策。前台 208.00 秒，未形成有效抬升。第一条避障候选在内核检查时的图像年龄上界为 1,618.1 毫秒；从开始上传轨迹至读回两帧共 2,036.6 毫秒，其中真正的宿主取帧服务占 1,086.9 毫秒。后续一次避障运动成功，宿主接受时两帧年龄为 1,056.7、498.4 毫秒。另有两条运动返回 Pinocchio 逆运动学未收敛，最终接近动作没有提交到物理运行时。本轮没有到达释放后的撤臂。未归档该轮逐次求解的迭代和处理器时间，不能据此判定是几何不可达还是墙钟预算耗尽。

下一对照将同一网络连接分为上传、取帧、提交三步，各有独立确认。取帧时钟从上传完成后的短请求开始计，深度图仍由同一相机发布，仍通过两次内核检查和物理运行时的年龄检查。每轮归档求解器既有的停止原因、迭代数、线程实际占用处理器的时间和墙钟时间，保留原版 3 秒预算。抓取失败的动作与时钟（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a8/pair-ik-review.json -->

将上传与取帧分开计时的空载对照用时 178.75 秒，落点误差 1.448 毫米，八项验收通过。98,377 字节的真实轨迹上传并确认用时 24.82 毫秒，随后独立取帧请求往返 994.47 毫秒，其中宿主服务用时 980.59 毫秒。物理运行时接受命令时两帧分别已有 797.83 和 83.65 毫秒。求解器单独归档 734 条调用，预算均为 3 秒，734 次均收敛。独立时钟、原版求解器校验（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a6/split-observation-audit.json --> · 逐次求解记录（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a6/ik-stop-during-transport.json -->

### Opt2 独立组首次严格 S4 满载通过

第九次资格试验在同一台分配 1 个虚拟处理器和 4 GiB 内存的 KVM 客户机完成四步搬运。KVM 是 Linux 内核提供的硬件虚拟化机制。前台用时 575.68 秒，首次物理运动在 50.50 秒出现。原生相机、内核门控、加速队列与物理运行时的运动编号对应。箱体抬升 316.57 毫米，双爪释放并稳定后水平误差 3.937 毫米，共有 24 条宿主物理命令。配对空载用时 178.75 秒，落点误差 1.448 毫米，本对照满载耗时是空载的 3.22 倍。单次资格试验不足以推断总体成功率和第 99 百分位时延。

| 动作 | 四类干扰重叠秒数 | 后台规划完成批数 | 新增缓冲配额拒绝 | 网页快照 / 状态 / 完整模型 |
|---|---:|---:|---:|---:|
| 到箱导航 | 64.62 | 918 | 2083 | 26 / 102 / 2 |
| 抓取 | 225.82 | 3947 | 8513 | 111 / 448 / 10 |
| 携物导航 | 83.96 | 1529 | 3193 | 41 / 164 / 3 |
| 放置与撤臂 | 194.64 | 3492 | 7459 | 96 / 370 / 9 |

各动作都观察到四个竞争线程分别获得处理器时间，后台保留 2 MiB 缓冲的同时持续触发配额拒绝，两个规划线程实际完成工作。原生 Studio 全程读取 286 次快照、1,133 次状态、25 个完整三维模型。整场 Windows 没有休眠。一次 98,430 字节轨迹的单独上传用时 331.54 毫秒，随后取双帧往返 764.85 毫秒；物理接收时帧龄为 881.73、410.98 毫秒。744 次逆运动学求解有 1 次未收敛，记录显示墙钟耗时 3.003 秒，实际线程处理器时间 0.343 秒，迭代 1,022 次，同时触发墙钟和数值停止条件，后续原有候选流程完成了任务。此前第八次的逐调用原因仍缺测。

本轮通过 13 项检查，属于固定动作资格试验，不计入正式重复轮次。四个动作逐项干扰（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a9/s4-overlap.json --> · 物理结果（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a9/fixed-result.json --> · 全部验收（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a9/priority-verdict.json -->

### 联合组同镜像对照与满载自然语言登记

联合组同镜像空载四步完成，用时 196.06 秒，抬升 316.75 毫米，落点误差 1.466 毫米。实际记录到 54 个调度预留和 124 个可与反馈样本对应的控制周期，能区分联合组和独立 Opt2。已据此启动同规格联合组满载验证。空载物理结果（本机记录）<!-- build/bench/D2-qual-hold-idle-opt12-cycles-r1/fixed-result.json --> · 调度周期（本机记录）<!-- build/bench/D2-qual-hold-idle-opt12-cycles-r1/control-period-verification.json -->

已将两组各十轮满载 DeepSeek Flash 单箱登记到独立试次目录。每轮的前台命令由正式自然语言接口产生，配额、四路计算竞争、后台规划和原生网页传输在提交提示词前就绪。该路径使用一次场景复位，之后校验同一代次、真实模型计费、对话和工作流编号，并在每个技能两次实际观测到运行状态之间核对四类干扰。登记数量与已测数量分别记录。自然语言试次顺序（本机 `build/bench/D2-opt2-integration/s4-natural-order.json`）

### 两个机制组的严格 S4 资格实测

S4 指设计稿要求的四类同时干扰，分别是客户机四路计算、后台缓冲配额竞争、后台规划，以及原生 Studio 场景快照、状态和三维模型传输。两组都在同一轮中从到箱导航、抓取、携物导航执行到放置、释放与撤臂。每组各一个独立资格样本。

| 组别 | 配对空载秒 | 满载秒 | 首次物理运动秒 | 满载 / 空载 | 抬升毫米 | 落点误差毫米 | 物理命令数 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Opt2 | 178.75 | 575.68 | 50.50 | 3.22 | 316.57 | 3.937 | 24 |
| Opt1+Opt2 | 196.06 | 437.94 | 31.49 | 2.23 | 316.63 | 1.735 | 24 |

联合组四阶段的实测重叠时窗为 47.54、163.60、83.85、136.70 秒；窗口内后台规划分别完成 872、2,701、1,478、2,358 批。可归属到前台执行的调度预留 52 次、控制周期 25 次。745 次原版逆运动学调用均成功。浏览器共读得 220 次快照、866 次状态和 19 个完整模型，窗口内无错误。两次资格样本相差 137.74 秒，正式重复试验和同规格 Linux 对照用于判断差异是否可重复。联合组逐阶段干扰（本机 `build/bench/D2-qual-s4-fixed-opt12-cycles-r1/s4-overlap.json`） · 联合组原始成绩（本机 `build/bench/D2-qual-s4-fixed-opt12-cycles-r1/fixed-result.json`） · 联合组调度回执（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt12-cycles-r1/control-period-verification.json -->

### Opt2 首轮正式 S4 的落点误差

原版门槛判定本轮失败。四步均返回完成，前台用时 593.30 秒，抬升 316.63 毫米，稳态落点误差 5.970 毫米。四步完成、抬升、双爪持物、释放和静置均满足要求，水平误差超出 5 毫米。开始最后下降时箱体水平偏移为（−0.68，−3.98）毫米，第一次释放前为（−0.72，−5.92）毫米。两次释放相隔 6.234 秒，此后没有再次接触，完全脱爪至最终位置仅移动 0.050 毫米。

针对误差在释放前已存在的证据，新诊断版本在双手持物竖直下降前通过原生 SDK（软件开发工具包）读取该箱体与目标位姿，并检验真实深度帧。水平调整取当前偏差，最多 5 毫米，原有高度、姿态、碰撞、力限、轨迹求解器和落点验收条件延续。箱体位姿来自平台已有的仿真场景观测，深度图用于新鲜度门控。本轮失败保留在正式分母中，另设新镜像的空载和满载诊断。

[正式终态](../实验数据/d2-opt2-matched/D2-formal-s4-fixed-opt2-feedback-r1/s4-formal-terminal.json) · 释放前后的实际轨迹（本机记录）<!-- build/bench/D2-formal-s4-fixed-opt2-feedback-r1/failed-placement-timeline.json -->

### 满载自然语言首轮的撤臂

Opt2 首轮使用真实 DeepSeek Flash 提交自然语言，服务端生成提案并批准了可追踪的工作流。两个导航和抓取均完成，先后两个释放能力成功。放置技能的一条撤臂运动在宿主实际接收时被拒绝，HTTP 409 表示物理服务拒绝当前请求。原因是命令抵达时对应深度图已过期。原生执行进入中断，工作流进入暂停对账，正式运行器已按原有时限归档。

新的独立对照将普通机械臂动作也改为先上传完整的不可变轨迹，再通过同一连接请求一次新的深度图。只有内核通过年龄检查后才发送仅含执行标识的一次性提交，物理侧仍按原始 1.5 秒门槛检查。已分别登记此版本的空载、固定四步满载和真实自然语言诊断；它们与释放前落点校正使用独立版本和试次目录。工作流与中断动作（本机记录）<!-- build/bench/D2-formal-s4-natural-opt2-feedback-r1/single-frame-transit-review.json -->

该自然语言试次正式返回工作流超时。DeepSeek Flash 实际调用 11 次，输入 62,924 个词元、输出 6,484 个词元，共 69,408 个词元。词元是服务商账单记录的文本计量单位。首次提案耗时 20.96 秒，首次物理运动耗时 83.70 秒。从提示词提交回执到第一次观察到放置暂停为 645.56 秒，完整用时 1,823.04 秒包含原有 1,800 秒工作流等待窗口。箱体抬升 316.50 毫米，末帧双爪释放，水平偏差 4.669 毫米，放置执行中断，正式结果失败。真实模型与原始结果（本机记录）<!-- build/bench/D2-formal-s4-natural-opt2-feedback-r1/transport/round-01/result.json --> · 计时边界（本机记录）<!-- build/bench/D2-formal-s4-natural-opt2-feedback-r1/natural-time-breakdown.json -->

首轮原生内核导入的 49 个图像缓冲可以逐个对账，其中 19 个来自取图能力，28 个用于运动门控，2 个由后台进程持有后释放。后台收到的 79,671 次额度拒绝均落在内核按持有者计数的 `buffer_reject_owner`，原审计只读取了另一个额度计数。修正后的审计同时对照三类拒绝计数之和、实际错误次数和关闭的句柄。前台实际发起并完成 3 个仲裁任务（两次路径规划、一次抓取候选生成），后台完成 41,613 个，合计与内核的授予、完成、终态计数 41,616 分别一致。撤臂中断使最后的回位能力 `MoveToPosture` 未被执行，完整仲裁覆盖和正式轮次仍判失败。该撤臂请求在客机门控放行时记录的年龄上界为 1,104.21 毫秒，宿主接收时返回帧过期，原始日志未给出宿主拒绝时的精确年龄。独立对账（本机记录）<!-- build/bench/D2-formal-s4-natural-opt2-feedback-r1/natural-accounting-reconciliation.json --> · 首轮原始判定（本机记录）<!-- build/bench/D2-formal-s4-natural-opt2-feedback-r1/s4-formal-terminal.json -->

### 从已通过的固定四步满载记录复核两段导航

每组各取一轮同场搬运的实际底盘轨迹，逐条匹配技能执行编号、提交与完成时刻、场景与代次。下表的导航误差是底盘到达导航目标的水平偏差；箱体落点仍按双爪释放后的箱体位置独立验收。加加速度（jerk）为位置对时间的三阶导数，表中使用平台原有算法计算底盘水平加加速度的均方根。携物段的 2,097 个、2,113 个采样均记录到双爪接触，空载段均为零。这里各有一次观测，设计稿 Exp-E 所需的十轮交替导航、三十轮单关节连续定位及同规格对照仍须另行验证。

| 组别 | 导航段 | 采样频率（Hz，每秒样本数） | 导航误差（毫米） | 底盘加加速度均方根（米/秒³） |
|---|---|---:|---:|---:|
| Opt2 | 空载 | 24.83 | 0.003 | 10.20 |
| Opt2 | 携物 | 24.55 | 9.999 | 17.90 |
| Opt1+Opt2 | 空载 | 24.71 | 0.005 | 13.25 |
| Opt1+Opt2 | 携物 | 24.76 | 9.999 | 16.72 |

Opt2 两段导航原始指标（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a9/navigation-leg-measurements.json --> · Opt1+Opt2 两段导航原始指标（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt12-cycles-r1/navigation-leg-measurements.json -->

### Opt1+Opt2 首轮正式满载自然语言搬运通过

本轮经真实 DeepSeek Flash 自然语言入口提出并批准计划。首次提案用时 18.16 秒，首次物理运动用时 75.50 秒，四阶段全部完成用时 534.03 秒（8 分 54 秒）。服务商计量为 11 次调用、81,515 个词元。双爪持物 220.89 秒，最大抬升 316.61 毫米，释放后观测到稳定 65.10 秒，最终箱体水平落点误差 0.763 毫米。宿主共执行 24 条物理命令，四个不同执行编号分别对应取物导航、抓取、携物导航和放置。

原生 Studio 通过浏览器完成 266 次场景快照、1,002 次状态读取、24 次完整三维场景文件下载，并在四步各自的执行窗口内与后台处理器竞争、图像缓冲占用、批量路径规划同时工作。内核导入 53 个缓冲，前台 4 个仲裁任务和后台 9,722 个任务与内核 9,726 次授予、完成与终态逐项相符。联合组记录 52 次线程预留和 25 个实际控制周期，每个周期都匹配到真实反馈样本。两段导航的直线参考长度合计 1.700 米，实测底盘路径长 1.734 米，用平台的直线分段参考计算的路径加权成功值为 0.981。这个参考长度来自本轮实际规划目标坐标，未单独求解有障碍地图的全局最短路径。

正式终态（本机记录）<!-- build/bench/D2-formal-s4-natural-opt12-cycles-r1/s4-formal-terminal.json --> · 四类负载与仲裁计数（本机记录）<!-- build/bench/D2-formal-s4-natural-opt12-cycles-r1/natural-s4-evidence.json --> · 控制周期（本机记录）<!-- build/bench/D2-formal-s4-natural-opt12-cycles-r1/control-period-verification.json --> · 导航长度复核（本机记录）<!-- build/bench/D2-formal-s4-natural-opt12-cycles-r1/resolved-routes-review.json -->

Opt2 的普通机械臂单帧提交修复通过第一轮匹配空载对照。四步耗时 164.49 秒，抬升 316.78 毫米，最终误差 1.381 毫米。12 条普通机械臂命令均有同一连接的接收证据，其中 4 条在双爪释放后执行，宿主接收时帧龄分别为 97.90、92.57、90.21、91.22 毫秒，原始 1,500 毫秒有效期保持不变。四条撤臂轨迹中最大的一条为 274,822 字节，先传轨迹再请求新帧，使大包上传时间位于该帧产生之前。空载实测（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a8/fixed-result.json --> · 按动作对账（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a8/single-frame-commit-audit.json -->

联合组首轮满载自然语言中能核对的 25 个周期分别属于持物载荷检查 14 个、抓握检查 7 个、持物抬升 4 个。其中 15 个含预定释放时间，另外 10 个为这些反馈循环的首样本。Exp-E 需要空载与携物导航、单关节定位各自的周期起止和线程实际执行时间，且需按同规格对照计算唤醒延迟的第 99 百分位。这 25 个样本证实了抓取反馈的内核参与，导航与单关节定位的调度指标仍缺测。周期对应的动作与线程（本机记录）<!-- build/bench/D2-formal-s4-natural-opt12-cycles-r1/control-period-verification.json -->

同一修复镜像随后通过四类干扰同时在线的固定四步试次。用时 552.00 秒，抬升 316.54 毫米，落点误差 3.403 毫米，14/14 项核验通过。释放后的单帧提交在宿主接收时对应帧龄依次为 243.0、723.6、286.1、234.0 毫秒。满载固定四步终态（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a11/priority-verdict.json --> · 命令级帧龄（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a11/single-frame-commit-audit.json -->

### Opt2 满载自然语言复测的机器人终态与核验任务

本轮保留原始自然语言、DeepSeek Flash、1,500 毫秒视觉门槛和求解预算。四个机器人执行编号均返回完成，宿主确认 24 条物理命令。实测箱体抬升 316.52 毫米，双爪持物 285.51 秒，释放后稳定观测 149.28 秒，落点水平偏差 2.982 毫米。释放后四个撤臂命令被物理服务接收时，帧龄分别为 143.2、427.0、209.3、462.6 毫秒。标准四步均有四类干扰同时在线的证据，单帧提交修复在本轮生效。

除四步机器人任务外，批准的计划还安排了结果核验任务。它的四个文本处理步骤中，第一个完成，第二个在读取 Worker（执行核验的智能体）返回的 JSON（结构化数据格式）时遇到意外的输入结束，另外两个停止。全工作流在 704.73 秒后正式失败，共调用模型 25 次、计量 257,653 个词元。原始证据能定位到 Worker 输出格式，无法从现有计量记录确定是服务商截断还是模型主动结束。物理四步复核通过，整轮端到端复测记失败，原始正式首轮继续保留。

下一版本在原生服务启动、角色配置载入前为非机器人 Worker 增加精简证据返回说明，保留原批准的任务、模型调用、JSON 校验和物理执行逻辑。改变的是核验输出的表达方式，仍要求报告真实测量值、单位与来源。启动回执将记录实际安装指导的角色和文件摘要；如果新规划没有核验类步骤，单箱可照常判定，但该轮无法验证额外核验任务的修复。

单帧与辅助任务复核（本机记录）<!-- build/bench/D2-qual-s4-natural-opt2-feedback-r1-a2/post-placement-contract-review.json --> · 机器人与工作流分项终态（本机记录）<!-- build/bench/D2-qual-s4-natural-opt2-feedback-r1-a2/robot-vs-workflow-terminal.json --> · 真实模型原始结果（本机记录）<!-- build/bench/D2-qual-s4-natural-opt2-feedback-r1-a2/transport/round-01/result.json -->

从提示词提交回执开始计时，第 633.48 秒的轮询请求仍对应最后一个机器人动作，第 636.31 秒首次收到四个动作均完成的状态。从该状态到最后一次工作流轮询又经过 66.90 秒，期间核验 Worker 仍在工作。这一试次的四步仿真搬运在满载下已超过十分钟。机器人与核验耗时边界（本机记录）<!-- build/bench/D2-qual-s4-natural-opt2-feedback-r1-a2/phase-time-review.json -->

释放前的落点反馈分支在首个空载试次中运行到下降准备。深度图二次核验通过，构造双腕调整目标时触发安全保持，箱体仍由双爪持有，试次用时 126.20 秒，未获得释放后的落点。归档的 SDK 源码表明目标位姿是 Pydantic 模型，最初实现却用 Python 的 dataclasses 函数复制目标。新版本从原模型导出位姿、只改水平分量，再调用同一原生模型的验证器重建，保留高度、坐标系和四元数姿态。原失败目录和未执行的原满载计划均保留，修正版本另设空载与满载试次。失败分支定位（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a7/placement-type-review.json --> · 试次变更记录（本机 `build/bench/D2-opt2-integration/placement-pose-amendment.json`）

修正后的空载实跑四步全部完成，用时 168.06 秒，双爪实际释放，最终水平误差 2.140 毫米。在下降前的同一条执行中，平台对两个腕部施加相同的水平调整，X 为 −1.079 毫米，Y 为 −0.409 毫米，图像二次门控通过。满载同版本仍需单独验证。修复后的放置反馈与落点（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a10/placement-feedback-audit.json --> · 空载原始终态（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a10/priority-verdict.json -->

原生客机已读回 developer（开发）、map（地图）和 monitor（监测）三个非机器人 Worker 的配置摘要。相同配置的空载固定搬运耗时 164.65 秒，落点 1.347 毫米。正式的 Worker 修复证据取自实际核验子任务的终态及其角色。若本轮自然语言仅规划四个机器人动作，运行器在主试次归档、四类负载退出后，另发一条仅允许地图或监测角色的只读核验请求。专项另存工作流编号、模型用量、场景代次以及物理命令数是否增加，独立于满载主试次。原生角色回执（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a9/native-worker-profile-receipts.json --> · 匹配空载试次（本机记录）<!-- build/bench/D2-qual-hold-idle-opt2-feedback-r1-a9/priority-verdict.json -->

同一 Worker 配置的 Opt2 满载固定四步耗时 526.39 秒，箱体抬升 316.62 毫米、落点误差 2.359 毫米，共 14 项核验通过。两组第 1 轮正式 S4 自然语言原始数据仍归入各自的旧版本；第 2 至 10 轮共 18 个尚未提交的名额已预先登记为同一应用版本，维持原交替顺序、任务、轮数与资源配置。联合组另行登记了这一版本的空载和满载固定四步对照。分析时按实际版本列出样本数与成功率。满载固定四步核验（本机记录）<!-- build/bench/D2-qual-s4-fixed-opt2-feedback-r1-a12/priority-verdict.json --> · 两组后续试次的版本与原登记（本机记录）<!-- build/bench/D2-opt2-integration/s4-natural-revision-cohorts.json -->

### Opt2 满载自然语言整轮通过，额外 Worker 核验仍有失败

本次实际批准的计划分配了一个机器人任务。真实 DeepSeek Flash 共调用 12 次，计量 91,593 个词元；首次提案 19.33 秒，首次物理运动 74.21 秒，工作流完成 639.60 秒（10 分 39.60 秒）。四个机器人执行均完成，宿主接收 24 条物理命令；箱体抬升 316.57 毫米，双爪持物 286.77 秒，释放后稳定观测 83.96 秒，最终误差 3.220 毫米。四个技能内能由四路采样共同证明的重叠时长下界为 27.9、207.7、66.8、167.2 秒。内核导入 53 个缓冲，记录 12,104 个后台规划任务，浏览器完整下载 29 份三维模型。原始独立组第 1 轮正式失败继续列入分母，本次另计为修复资格通过。真实模型与物理测量（本机记录）<!-- build/bench/D2-qual-s4-natural-opt2-feedback-r1-a3/natural-result.json --> · 同轮四类负载（本机记录）<!-- build/bench/D2-qual-s4-natural-opt2-feedback-r1-a3/natural-s4-evidence.json --> · 资格判定（本机记录）<!-- build/bench/D2-qual-s4-natural-opt2-feedback-r1-a3/priority-verdict.json -->

满载主任务未分配非机器人核验角色。随后在同一客机、同一场景代次、负载退出后执行了独立只读核验。DeepSeek 生成并获准的核验计划由 map 和 monitor 角色执行，未追加物理命令。地图核验中一个步骤交回符合契约的结果，原生服务接受；槽位占用核验步骤的 Worker 结果未通过契约，专项工作流最终失败。此次记录未出现上一试次的 JSON 提前结束标识。采集到的服务端契约计数足以确认拒绝，留存的该轮字段不足以判定具体违反了哪一条结构规则；后续专项将记录剔除模型正文片段的解析错误。精简角色说明已在 StarryOS 客机生效，尚不足以保证所有文本核验均能完成。只读专项与计量（本机记录）<!-- build/bench/D2-qual-s4-natural-opt2-feedback-r1-a3/worker-review-control/result.json --> · 原生服务契约判定（本机记录）<!-- build/bench/D2-qual-s4-natural-opt2-feedback-r1-a3/worker-review-control/native-contract-checks.json -->

### Opt2 落点反馈满载复测及连续两箱停止原因

在 `D2-qual-s4-fixed-opt2-feedback-r1-a13` 中，放置前按真实位姿将末端横向校正 (+1.019, +1.840) mm。单箱抬升 316.586 mm，持物 264.74 s，经两侧释放后稳定观测 61.07 s，末次水平距离为 0.602 mm。总用时 557.17 s。第四步中的第三个释放后撤离动作，客机判断帧龄上界为 862.44 ms，提交到宿主时触发原有 1.5 s 新鲜度限制，宿主拒绝。四步完成三步，只有 21 个宿主运动命令，正式口径的最终成功落点留空。本次为资格复测，原正式失败和本次失败均保留独立目录。详见该目录的 `post-release-stale-review.json`、`result.json` 和 `motion-terminals.json`。

后续 `placement-commit` 版合并两项各自有实测依据的修改：保留放置前的小幅横向校正，普通机械臂动作先上传完整轨迹，再按新深度帧做一次性短提交。原 1.5 s 上限、夹爪条件、物理模型、3 s 逆运动学求解预算和 5 mm 落点线保持一致。空载与满载分别使用新目录 a11、a14，归档的实测终态决定资格。

在空载连续两箱 `D2-formal-chain-idle-opt2-feedback-r4` 中，第一箱四步完成，386.15 s，误差 1.545 mm；第二箱没有被提交。导航深度帧龄上界 2616.04 ms，内核拒绝了它并确认保持。新帧上界 457.74 ms，同一执行编号重试，宿主收到时帧龄 600.29 ms。44 个物理采样中底盘最大位移 0.00243 mm，24 条获准命令各有唯一宿主回执，被拒命令无回执。原检查要求每次尝试均获准，因此在两箱之间停止。本轮仍列为正式连续搬运失败。单独核验记录在第一箱的 `held-navigation-retry-review.json`；独立重测允许核验有完整保持和重试证据的情形，每箱均需真实完成并检查场景、启动身份及编号。原始正式轮的判据和结果保留。

合并版首次匹配空载运行 `D2-qual-hold-idle-opt2-feedback-r1-a11` 实测通过。四步耗时 163.50 s，抬升 316.792 mm，落点误差 1.837 mm。横向校正 (+0.936, −0.506) mm；两侧释放后四次撤离命令到达宿主时的视觉帧龄依次为 101.36、94.59、90.35、84.69 ms，均能关联到独立上传和原生短提交回执。

合并版同镜像满载复测 `D2-qual-s4-fixed-opt2-feedback-r1-a14` 通过全部 15 项审计。实测 538.92 s，抬升 316.572 mm，持物 249.11 s，释放后稳定观测 79.55 s，水平误差 2.308 mm。客机放置前横向校正 (+0.238, +4.994) mm；宿主收到全部 24 条运动命令，释放后的四次撤离帧龄分别为 710.24、400.14、496.64、410.38 ms。后台完成 10,205 个规划任务，浏览器取得 282 次快照、1,124 次状态和 25 个完整 GLB 模型。各步可实证的四项共同负载窗口依次为 47.19 s、218.42 s、82.05 s、184.88 s。该组同镜像固定四步满载/空载时间比为 3.30；设计稿理想值小于 1.25，本次单对观测仍高于理想值。

`build/bench/D2-opt2-integration/s4-fixed-revision-cohorts.json` 登记了尚未开始的两组正式固定搬运第 2 至 10 轮，共 18 轮；两组将使用相同应用修订和各自匹配的空载对照，联合组先独立验证合并版本。第 1 轮沿用原协议和实测结果。自然语言第 2 至 10 轮另按先前登记的紧凑文字输出版本比较。满载单项路线规划通过独立能力调试接口重复请求，在新的场景代次中记录每次调用、前台任务编号、后台队列、轨迹及四类干扰，资格样本由 `s4-route-block-order.json` 登记，单独报告。

### 联合组首轮正式满载固定搬运与单能力实测

`D2-formal-s4-fixed-opt12-cycles-r1` 四步全成，432.01 s，抬升 316.634 mm，持物 192.26 s，双侧释放后稳定观测 61.29 s，最终落点误差 2.142 mm；24 个宿主运动回执，13 项审计全部通过，场景已释放。这是联合组首个满载固定正式样本。独立组正式首轮的 5.970 mm 超线仍计失败。

另在同一联合组客机上重置为新场景代次，通过原生能力接口单独发出 30 次 `PlanRoute`（路线规划）请求。`D2-qual-s4-s1-planroute-opt12-b1` 的 30 次均返回了匹配目标与真实工作线程回执，延迟中位数 2.111 s。四项后台干扰共同覆盖本批 64.55 s，期间浏览器完成 36 次快照、130 次状态轮询和 3 个完整模型下载；1,225 个后台作业加 30 个前台请求，分别与 1,255 次内核授予、完成和终态计数相符。规划期间底盘位移 0 mm，没有宿主运动命令。覆盖时长按整批计算，每个请求另存起止时刻。这是单项资格数据。第一次汇总把批次执行标识和技能名传成了不同字段导致报错；原异常保存在父级 `s4-route-block-error.json`，修正读数器后用同一批原始真实回执重算为 `route-block-reviewed.json`。已另外登记同组同版本的新客机复测 `D2-qual-s4-s1-planroute-opt12-b1-a2`。

### 连续两箱的旧记录兼容核对

在读取历次连续两箱时，汇总器把后来新增的机器人四步完成状态和附加文字任务状态当作每份旧记录都应有的字段，触发了 KeyError。逐一从 13 份原始箱记录重新提取，已有字段全部一致。修正只针对两项均缺失的旧格式；新版继续逐字段核对。重新汇总八条正式链后，Opt2 仍为 2/4 通过，Opt1+Opt2 为 3/4 通过。停止记录保存在 `chain-pair4-legacy-summary-stop.json`，补测控制器已恢复并等待共用场景。

### 联合组紧凑文字输出版本的固定流程配对对照

空载 `D2-qual-hold-idle-opt12-cycles-r1-a2` 实测 182.94 s，落点误差 2.197 mm。相同镜像的四类干扰满载 `D2-qual-s4-fixed-opt12-cycles-r1-a2` 实测 423.33 s，落点误差 1.372 mm，抬升 316.656 mm，持物 187.06 s，释放后稳定观测 60.97 s。宿主收到 24 条真实运动命令，四步共同干扰窗口依次为 43.4 s、158.58 s、82.08 s、133.58 s。浏览器获取 216 次快照、844 次状态和 20 份完整模型；后台完成 7,842 个规划作业。两轮均通过，场景已释放。此配对验证联合组正式自然语言第 2 至 10 轮所需的应用版本和基础搬运动作；附加文字任务是否完成仍按每次真实方案和工作流终态判定。

### 联合组原版撤离故障与独立路线规划入口

联合组 `D2-qual-s4-fixed-opt12-cycles-r1-a4` 使用此前通过的 split-observation 修订。该资格试次 395.60 s，抬升 316.666 mm、双侧释放后稳定 36.42 s，最后观测水平误差 2.257 mm。释放后第三次机械臂撤离的客机帧龄上界为 672.897 ms；宿主到接收阶段时以 HTTP 409 拒绝过期观测，21 条运动有宿主回执，该条命令没有回执。只完成三步，整轮判失败。该现象与同修订独立组的释放后过期故障一致，前台运动的联合调度不能替代宿主接收阶段的新鲜度核对。

原路线规划复测约定在父级搬运成功后才启动。这次未提交任何 PlanRoute 资格请求。为独立测试设计稿 S1，已登记新客机和独立入口 `--s4-route-block`。同一客机版本和内核、相同资源和场景，在两次重置后按原目标、四项负载和队列条件调用规划，保留真实图像预热与来源证据。首次样本在已成功搬运后重置，新入口先重置再单测。搬运失败原档和补测目录均保留。

### 联合组独立客机原生路线规划复测

`D2-qual-s4-route-opt12-cycles-r1-a3` 已成功退出并释放场景。新客机使用与前次相同的内核、镜像与物理运行时补丁，场景重置至第 3 代。`D2-qual-s4-s1-planroute-opt12-b1-a3` 的 30 个真实 PlanRoute（路线规划）调用均返回匹配目标和独立的工作线程回执，时延中位数 2.189 s。后台 1,127 个规划作业加前台 30 个，内核授予、完成、终态各为 1,157。四类负载共同覆盖本批 66.17 s；底盘位移 0 mm，宿主运动命令 0 条。

额外逐调用核对显示，28/30 个调用内部均有四类采样，两次调用内部缺少后台规划采样，前后均有采样。这两次能证明前台路线规划成功，调用期间规划拥塞的独立证据不足。资格批次以整批负载和真实调用计数判通过。原首次资格样本的同口径逐调用复核为 30/30。两组未来各 30 次正式调用另行登记，按各次内部四类采样、内核回执、目标、轨迹和释放条件计分；原始资格数据保留。

### 原生 S1 满载单项的启动与读数

从 WSL 仓库根目录进入已登记的试次队列。独立客机方案在 `build/bench/D2-opt2-integration/s4-route-standalone-order.json`，每批对应的能力、重复数与结果目录在同目录的 `s4-route-block-order.json`。队列持有共用场景锁后，路线规划进入 `run_camera_clock.py --s4-route-block`，读取机器人状态进入 `--s4-state-block`；两者都使用原生能力调试接口，三维浏览器、计算、缓冲、后台规划同时启动。

查看当前客机和已返回的调用数，可在仓库根目录运行以下命令。

```bash
python3 scripts/bench/current_native_trial.py build/bench/D2-opt2-integration
```

在该批次的结果目录中，`submission-NN.json` 表示已准备提交，`call-NN.json` 保存接口返回及单调时钟起止。读取 `route-block.json` 或 `state-block.json` 的 `calls` 可核对每次调用编号与时延，`call_pressure_windows` 记录每类负载在单次调用内部及前后的采样，`queue_counts` 为整批内核计数。状态读取额外核对同一场景代次、底盘与 20 个关节的真实物理采样。验收条件预先登记为底盘 1 毫米以内、关节返回值超出物理采样范围不超过 0.00001 个该关节的原生坐标单位。

### 联合组合并版的成对实测

联合组 `D2-qual-hold-idle-opt12-cycles-r1-a3` 与 `D2-qual-s4-fixed-opt12-cycles-r1-a3` 采用同一合并版。空载四步 178.67 s，落点误差 2.026 mm；满载四步 434.28 s，落点 2.162 mm，抬升 316.62 mm，持物 186.08 s，释放后稳定 65.78 s。满载全部 15 项核验通过，两侧释放、24 条宿主真实运动命令均可关联。四个释放后撤离命令的宿主帧龄依次为 745.44、486.14、632.48、533.98 ms，均低于 1,500 ms。满载/空载墙钟比为 2.43。四类干扰在四个技能中的共同窗口依次为 44.27、166.74、78.47、140.09 s。两组用于后续正式固定搬运的匹配版本至此均有合格的空载与满载实测。

### 联合组满载固定搬运正式第 2 轮

`D2-formal-s4-fixed-opt12-cycles-r2` 使用预登记的放置校正与分段提交合并版。正式结果为四步全部成功、422.71 s、误差 2.210 mm、抬升 316.67 mm、持物 188.29 s、释放后稳定观测 53.56 s。宿主收到 24 条运动命令，后台完成 7,845 个规划作业，满载审计 15/15 通过，场景已释放。第 1 轮采用较早修订，两轮分别列入各自版本。另起场景代次测得 30 次满载路线规划资格调用，每次内部均有四类负载采样，前台 30 个和后台 1,213 个作业与内核授予、完成、终态各 1,243 次对应。资格记录在 `D2-qual-s4-s1-planroute-opt12-placement-b1`。

### Exp-C 同一视觉帧的溯源核对

分别抽取 Opt2 与联合组各一次已通过的满载固定搬运和一次已通过的满载自然语言搬运，共四个独立试次。每次业务 CaptureRGBD（采集所请求的相机通道）发布的 21 条回执均属于彩色相机 `camera.rgb`；每次 LocateObject（定位物体）的 5 个新鲜度检查均读取真实深度 `camera.depth`，通过内核检查并释放缓冲。按场景、代次、机器人、相机、序号、宿主采集时刻与文件摘要逐项匹配，20 次定位均无来自这些业务采集回执的同一深度帧。这解释了为什么搬运成功及视觉门控生效仍不足以填写 Exp-C。另做的单能力 CaptureRGBD 确实可同时请求彩色与深度工件。正式 Exp-C 还需把该次捕获的同一深度工件送给定位，在 CPU/缓冲竞争下分别验证正常和持留 2.2 s 两种输入的物理动作与内核回执。本项核对归档在 `D2-opt2-integration/exp-c-source-frame-lineage-review.json`。

### 满载单能力与导航轨迹复核

独立 Opt2 在新启动的原生客机上连续发出 30 次独立 PlanRoute（路线规划）请求，30 次均返回目标匹配的路线和独立调用编号，中位时延 2.246 s。每次请求内部都采到计算、缓冲、后台规划与原生浏览器四类活动，四种负载在整批内共同覆盖 66.38 s。内核授予、完成与终态各 1,217 次，恰好对应前台 30 个和后台 1,187 个作业；无运动命令，底盘位移为零。该资格批次保存在 `D2-qual-s4-s1-planroute-opt2-split-b1/route-block.json`。

Exp-E（控制节拍与运动平滑度）还要求区分底盘导航和关节控制。在合并版的两个固定满载试次中，按技能执行编号分别截取空载与携物导航。Opt2 的宿主采样为 24.84 / 24.58 Hz，联合组为 24.81 / 24.60 Hz。两组携物段分别有 2,056 / 2,065 次物理采样，每次均记录双侧夹爪接触。两组的携物导航终点误差分别为 10.002 / 10.000 mm；这项测量取自底盘到导航目标的位置差，最终箱体落点另行测量。联合组归档中的 38 条控制周期回执全部来自工具负载、抓取或抬升核验，未取得导航周期的唤醒延迟。独立 Opt2 该档案的专用调度回执为空。现有轨迹可核验单轮物理运动，完整 Exp-E 仍缺对应的导航控制周期、成组重复、单关节连续定位与同规格对照。分段执行编号、采样间隔和原始轨迹位置在 `D2-opt2-integration/exp-e-matched-s4-navigation-observability.json`。

对照联合组固定满载第 2 轮的代码和周期回执，FollowRoute（跟随路线）向 SDK 提交已规划路线，MoveToPosture（移到指定关节姿态）提交关节运动命令；Guest 的反馈接口每次读取一次命令快照。执行中命令的逐步推进和 MuJoCo 的物理积分在宿主进程内完成。因此，即使底盘两个导航段各有上千条真实位姿记录，仍不能从这批宿主采样计算 StarryOS 导航线程的唤醒延迟。现有 38 条客机周期记录来自 18 次工具负载核验、5 次持物抬升、15 次抓取核验。代码位置、内容摘要及实测周期来源（本机记录）<!-- build/bench/D2-opt2-integration/exp-e-guest-host-timing-boundary.json -->

逐次对齐空载 S1（单能力）已登记的 45 份姿态命令、执行编号和运动起止时间，Opt2 的 25 次、联合组的 20 次全部请求行进姿态（`travel`），且每次两侧手臂第一关节都实际移动。两组所有试次中，左侧角度变化范围为 0.6670～0.6699 弧度，右侧为 0.5839～0.5858 弧度。这 45 次可以验证整套姿态切换。设计稿 E 的单关节跟踪仍需执行指定关节、记录目标随时间的变化和实际角度，另算跟踪误差。逐执行编号的观测保存在 `exp-e-s1-posture-joint-observability.json`。

### 两组满载读取机器人状态的原生实测

GetRobotState 通过 StarryOS 内的原生接口读取机器人状态。两组各启动独立客机，两次重置后在场景代次 3 提交 30 次请求。每次都核对调用编号、框架任务编号、同一时间窗口的 20 个关节坐标与底盘位姿；每次请求内部都有计算、缓冲、规划与原生 Studio 网页四类负载的采样。表中“底盘最大差”取各次返回位置与同步物理轨迹最近点的距离，再取 30 次的最大值。

| 资格组别 | 逐次核验通过 | 时延中位数（秒） | 四载共同窗口（秒） | 后台规划作业数 | 底盘最大差（毫米） |
|---|---:|---:|---:|---:|---:|
| Opt2 | 30/30 | 1.781 | 53.42 | 1,377 | 0.000 |
| Opt1+Opt2 | 30/30 | 1.995 | 66.24 | 1,460 | 0.000 |

两组的物理运动命令与前台加速作业均为 0。内核授予、完成、终态三个计数各自等于该组后台规划作业数。全部场景已释放。原始返回、轨迹、每次请求的负载窗口和内核计数分别在 `D2-qual-s4-s1-robot-state-opt2-feedback-b1/state-block.json` 与 `D2-qual-s4-s1-robot-state-opt12-cycles-b1/state-block.json`。这 60 次属于资格批次。正式的两组各 30 次已在启动前独立登记并沿用相同版本和门槛，继续使用新的试次目录。正式计数只在实际提交后按原次序登记，重复执行归档不会增加分母。

### 联合组满载自然语言正式第 2 轮与独立文字核验

本轮使用 DeepSeek Flash 与紧凑文字输出版本。生成首个计划用时 24.42 秒，首次物理运动在 76.63 秒；从提交到终态共 510.42 秒。四个真实机器人执行均完成，箱体抬升 316.61 毫米，持物 217.54 秒，释放后稳定观测 55.31 秒，最终水平落点误差 1.885 毫米。工作流 `wf-3d5ff324-4b01-4a7f-9d67-0b1dff9afb89` 对应 24 条宿主物理命令。前台 4 个与后台 9,717 个作业对应内核授予、完成、终态各 9,721 次。原生网页读到 262 次快照、977 次状态和 24 个完整场景模型。四技能内四类干扰的共同窗口依次为 26.91、139.62、65.24、116.22 秒。

主计划包含四个机器人动作。负载退出后，另在同一场景提交只读核验工作流 `wf-32998fdf-8340-41ac-a7aa-c339e77d4b69`。两个地图步骤和一个监测步骤完成，一个地图步骤的模型输出未通过服务端 JSON（结构化文本）语法检查。解析器在第 1 行、第 3,118 个字符、第 3,980 个字节的位置期待对象字段名，却遇到左花括号。此错误发生在返回文本的解析阶段，未进入字段契约检查；没有新增物理命令，场景代次保持为 2。本次捕获了具体解析原因；早期缺少错误位置的失败仍按原记录保留。主实验通过，附加文字流程失败。原始文件见 自然语言及物理结果（本机记录）<!-- build/bench/D2-formal-s4-natural-opt12-cycles-r2/natural-result.json -->、四类负载与内核回执（本机记录）<!-- build/bench/D2-formal-s4-natural-opt12-cycles-r2/natural-s4-evidence.json -->、附加工作流逐步结果（本机记录）<!-- build/bench/D2-formal-s4-natural-opt12-cycles-r2/worker-review-control/result.json -->。

原生服务日志按模型运行编号另核对到 5 条文字结果校验，其中 3 条接受、2 条拒绝，均为各次运行的首次校验。地图角色的拒绝有上述具体语法位置；另一个监测角色的拒绝只由服务计数确认。服务端 `validateTaskOutcome` 先做严格 JSON 解码，再检查 `kind`、`summary` 和 `evidence` 字段；非机器人任务在首次校验出错时结束该次运行，以免重复调用已执行的工具。原生校验事件（本机记录）<!-- build/bench/D2-formal-s4-natural-opt12-cycles-r2/worker-review-control/native-contract-checks.json -->

### 满载定位能力的启动与读取

预登记的独立客机试次使用 `run_camera_clock.py --s4-locate-block`。调度队列先取得共享场景锁，核对本组镜像、内核和资源，随后执行两次场景重置，在第 3 代场景连续提交 30 次 LocateObject（定位目标物体）请求。满载组合沿用已验证的原生 Studio 网页、处理器竞争、缓冲竞争和后台规划。前台读到的箱体世界坐标与调用窗口内的物理轨迹对照，允许偏差 1 毫米。原模型由 MuJoCo 提供场景几何，深度帧经过 StarryOS 内核的新鲜度检查；这里没有注入感知停顿。

运行中使用 `python3 scripts/bench/current_native_trial.py build/bench/D2-opt2-integration` 查看已返回请求数。读取批次目录的 `call-NN.json` 可查看接口原始返回；`gate-window.json` 留有深度帧序号、时间戳、摘要和缓冲释放记录；`scheduler-window.json` 区分联合组按次注册的感知线程与独立组；`locate-block.json` 将这些记录按调用编号关联到物理采样及四类负载。该资格方案与 Exp-C 的“采集与定位使用同一张刻意持留的深度帧”分开登记。

文字核验的下一次格式复测已预先登记在 `worker-review-format-order.json`。若指定试次的原只读核验在相同场景代次因结构化 JSON 语法失败，且未追加物理命令，将另开只读工作流，只调整交付说明，要求证据使用字符串数组。复测将核对真实模型计量、各子任务实际返回的结构、源工作流或场景或执行编号，以及物理命令数。此前失败的结果维持原样。

### 四类干扰下两组 LocateObject 资格结果

| 组别 | 目标位置与内核回执均通过 | 端到端时延中位数（秒） | 深度帧龄上界范围（毫秒） | 感知线程调度登记数 | 后台规划作业数 |
|---|---:|---:|---:|---:|---:|
| Opt2 | 30/30 | 2.104 | 153.36–734.08 | 0 | 1,550 |
| Opt1+Opt2 | 30/30 | 2.056 | 88.19–498.27 | 30 | 1,532 |

每组各有 30 个不同的调用编号和 30 个不同的框架任务编号。每次请求内均采到四种负载。全部 60 个目标位置满足与对应物理采样相差不超过 1 毫米的门槛，全部 60 张深度帧通过内核检查并释放缓冲。两组都没有前台运动命令，后台加速作业与内核授予、完成、终态分别逐组对平。联合组每次定位均有一份 SC（软关键性感知线程）的实际注册、执行和注销回执；独立 Opt2 保留同一视觉门控，调度注册为 0 次。资格样本仅说明在本轮满载配置下机制被用到，两组的正式独立 30 次已另行预登记。独立 Opt2 逐次证据（本机记录）<!-- build/bench/D2-qual-s4-s1-locate-opt2-feedback-b1/locate-block.json --> · 联合组逐次证据（本机记录）<!-- build/bench/D2-qual-s4-s1-locate-opt12-cycles-b1/locate-block.json -->

### 历史故障对照的逐轮复核

对照设计稿 Exp-F（异常安全与恢复），复核了历史原生 Linux 和基础 StarryOS 的物理轨迹及故障回执。这些数据来自早期版本和实验批次，保留为历史基线；当前 Opt2 和联合组的正式轮数仍单独统计。

| 设计要求 | 历史原生 Linux | 历史基础 StarryOS |
|---|---|---|
| F1 携物急停 | 10/10 条轨迹在双侧夹持过程中进入保持状态，从首次采到保持至稳定的最大水平位移 0.030 毫米。技能明确确认保持 0/10，10 轮终态均为 interrupted（中断）。 | 10/10 条轨迹在双侧夹持时进入保持，之后最大位移 0.050 毫米。技能确认保持 10/10，从发出停止请求就开始计滑行的原严格判据通过 2/10。 |
| F2 实际断线重连 | 10/10 的连接编号改变，10/10 只有一个执行编号。9/10 次原执行完成且地图检查点有前后物理采样支持。第 2 次重连后原执行失败，工作流停滞，没有新的箱体检查点。 | 首批 4 次中 3 次实际断线并通过，另 1 次工作流在注入前失败。第二批 7 次均通过。两批实际断线的 10 次具有不同执行编号，逐次核对到原执行完成、单一执行记录、地图检查点与抬升期间的物理采样。 |
| F4 含糊自然语言 | 早期 1 次因模型端点未就绪失败。独立复测 10/10 次产生澄清交互，零新增机器人执行，底盘和机械臂关节位移为零。箱体最大漂移 0.0645 毫米。 | 10/10 次产生澄清交互，零新增机器人执行，底盘和机械臂关节位移为零。 |
| F4 非法技能参数 | 10/10 次返回 HTTP 500 和 ROBOT_OPERATION_FAILED，记录的底盘位移均为零。现存回执未给出执行前参数校验器的拒绝位置。 | 相同表现，共 10 次。 |

历史脚本中标为 `f2_idempotency` 的项目重复提交同一请求键。上表 F2 另读实际断开 Pilot（机器人通信代理）、恢复连接、核对原执行编号和地图检查点的专项档案。历史脚本标为 `f3_invalid_contract` 的项目实际测试非法参数，归入设计稿 F4；设计稿 F3 要求视觉停顿后对物理动作和内核门控分别取证。急停原始文件中相邻行记录的时间偶有倒序，最大 0.770 毫秒。本次按每轮单调时钟时间戳排序后计算进入保持的位置，20 轮均与原保存的保持后位移一致，原轨迹文件保持其初始散列值。

在仓库根目录执行 `python3 scripts/bench/read_historical_fault_controls.py build/bench /tmp/d2-historical-fault-controls.json` 可重新读取并核对历史数据。归档结果中记录了各轮执行编号、两种滑行距离、澄清会话编号以及原始文件的 SHA-256（文件内容摘要）。逐轮数据（本机记录）<!-- build/bench/D2-opt2-integration/historical-fault-control-audit.json --> · [Linux 真实断线](../实验数据/d2-first-three/L0-stock014-pilot-reconnect/result.json) · [Linux 含糊指令复测](../实验数据/d2-first-three/L0-formal-F4-ambiguous-r2/result.json)

### 合并版第 2 轮满载固定搬运的两组对照

两组均采用预登记的放置校正与分段提交合并版，每台 StarryOS 客机配置 1 个虚拟处理器、4,096 MiB 内存和 KVM 硬件虚拟化，逆运动学求解预算保持 3 秒。两侧各有 4 个不同的技能执行编号，均以完成状态结束。独立 Opt2 第 2 轮是该组首个通过的正式满载固定搬运样本。第 1 轮终态箱体距离为 5.970 毫米，超出 5 毫米门槛，在正式矩阵仍计失败。

| 正式第 2 轮 | 空载导航（秒） | 抓取（秒） | 携物导航（秒） | 放置（秒） | 整轮（秒） | 箱体落点误差（毫米） |
|---|---:|---:|---:|---:|---:|---:|
| 独立 Opt2 | 46.22 | 227.28 | 86.47 | 209.96 | 570.87 | 1.489 |
| Opt1+Opt2 | 47.23 | 153.87 | 83.96 | 136.65 | 422.71 | 2.210 |

独立组抬升 316.60 毫米，持物 280.97 秒，释放后稳定观测 78.04 秒。宿主收到 24 条物理运动命令，后台完成 10,083 个规划作业。四个技能内四类负载的共同活动窗口依次为 45.16、226.49、85.65 和 208.78 秒，满载审计 15/15 通过，场景已释放。联合组本对少用 148.16 秒，其中抓取与放置分别少用 73.41 秒和 73.31 秒。这一对可以定位时间差所在的动作；总体组间差异仍需后续配对。独立组随后在新的场景代次完成 30 次额外的满载路线规划，每次内部都采到四类负载。内核授予、完成、终态各 1,282 次，对应 30 个前台与 1,252 个后台作业。这 30 次另计资格样本。独立组终态（本机记录）<!-- build/bench/D2-formal-s4-fixed-opt2-feedback-r2/priority-verdict.json --> · 联合组终态（本机记录）<!-- build/bench/D2-formal-s4-fixed-opt12-cycles-r2/priority-verdict.json --> · 额外规划资格批次（本机 `build/bench/D2-qual-s4-s1-planroute-opt2-b1/route-block.json`）

故障实验另预登记两组各一次 F4 非法参数资格测试，排在各自正式满载 PlanRoute 批次采样完成和四类负载退出后。`f4-invalid-order.json` 定义了资格样本路径。将速度上限设为每秒 −5 米，记录真实接口对该字段及下界的拒绝信息、提交前后原生机器人执行编号、宿主运动命令、底盘、箱体和各关节轨迹。复用同一版本已成功导航的技能编号。这两次待实跑，含糊自然语言及正式十轮另列。

### 独立 Opt2 空载连续两箱第 4 轮复测

原正式第 4 轮第一箱物理搬运已完成，箱体误差 1.545 毫米。内核拒绝了帧龄上界 2.616 秒的导航请求，机器人保持后，同一执行编号取新帧重试。旧汇总器要求每一次尝试都获准，遂在第一箱后终止，两箱链的原始验收失败。新试次沿用同一客机、Pilot 和场景，在场景代次 2、3 分别由真实 DeepSeek Flash 生成并执行计划。两箱共 8 个不同的机器人执行编号，均完成。第一箱耗时 193.96 秒，抬升 316.72 毫米，落点误差 1.538 毫米；第二箱耗时 192.95 秒，抬升 316.77 毫米，落点误差 1.607 毫米。两箱的物理验收和机制验收均通过，释放后稳定观测分别为 33.74 和 23.45 秒。本次计入复测，原正式轮仍计失败。此链在空载环境完成，满载连续两箱须另行测量。原正式链（本机记录）<!-- build/bench/D2-formal-chain-idle-opt2-feedback-r4/chain-result.json --> · 复测逐箱结果（本机记录）<!-- build/bench/D2-formal-chain-idle-opt2-feedback-r4-a2/chain-result.json -->

F4 导航速度字段的模型级对照已实跑。在 Linux 已安装的 Pilot 技能环境直接加载原版 semantic-navigation 0.4.7 的 SemanticNavigationInput 输入模型。该技能包与 StarryOS 基础镜像内的 ZIP 内容逐字节一致，使用技能锁定的 Pydantic 2.13.4（输入数据校验库）。保持目标和导航用途一致，0.15 米/秒通过，−5 米/秒被拒。校验器给出了字段名 maximum_speed_mps、错误类型 greater_than 以及下界 0。该对照验证了参数限制，原生 HTTP 入口是否在建立执行记录前拒绝以及是否保持物理静止，仍由两组独立资格试次测量。技能包摘要与原始校验结果（本机记录）<!-- build/bench/D2-opt2-integration/f4-semantic-navigation-model-control.json -->

### 定位接口能否显式使用上一张采集帧

在已安装的机器人能力环境加载与 StarryOS 基础镜像逐字节一致的原版能力包，使用真实归档的 LocateObject 请求和 CaptureRGBD 深度工件编号做输入模型对照。原请求通过；增加 capture_ref（指向上次采集的调用和候选工件编号）后，Pydantic 返回 extra_forbidden（模型禁止未声明字段）。LocateObjectInput 声明物体引用、区域、位姿或尺寸提示和模型配置等字段，未声明图像工件引用。原生补丁在定位时另向后端申请深度帧，现有 managed_gate 对预先取得的深度帧仅在 MoveEndEffector（移动末端执行器）调用中接受。要验证设计稿的同帧门控，需要同时接通定位的输入模型和门控调用端，并在客机核对真实文件、采集时刻、场景代次及拒绝后零动作。本项只核对应用接口，正式 Exp-C 轮数未增加。实际模型、输入字段与字段拒绝记录（本机记录）<!-- build/bench/D2-opt2-integration/exp-c-base-input-frame-reference-review.json -->

### 独立 Opt2 正式满载自然语言第 2 轮的释放前偏差

DeepSeek Flash 生成的原生工作流 `wf-5bc07c33-e34d-424e-8c7b-ba7e6a840890` 正常终止，4 个机器人动作均完成，宿主收到 24 条运动命令，4 种干扰在每个技能内都存在。整轮 610.73 秒，箱体抬升 316.54 毫米，持物 273.19 秒，释放后稳定观测 80.02 秒。最终落点误差 5.213 毫米，超出原有 5 毫米验收门槛，归档为正式失败。

按放置执行编号 `rex-17539f6e-6427-4a36-bf9a-5237caf9d316`，把两个夹爪的释放回执与同场景、同代次的 MuJoCo 轨迹对齐。在第一个释放命令到达宿主**之前**，水平误差已为 5.206 毫米，X、Y 分量分别为 −0.406、−5.190 毫米。两个夹爪松开后首个无接触样本误差 5.208 毫米，此后箱体水平方向只移动 0.030 毫米，没有再次接触。此轮偏差主要在释放前形成。该自然语言试次的应用修订 `compact-worker` 没有启用下降前按实测箱体位置校正的逻辑，记录中相应门控调用为 0 次。对照同组已通过的正式满载固定第 2 轮，`placement-commit` 版本实际执行过一次该校正，释放前误差 1.441 毫米，最终 1.489 毫米。

另设独立真实 DeepSeek 满载复测 `D2-qual-s4-natural-opt2-feedback-r2-a2`，复用已通过空载和满载固定验证的 `placement-commit` 镜像。验收须包括实际校正调用、相应宿主运动命令、双爪释放轨迹、四类负载重叠和原落点门槛。两版还包含不同的附加文字输出配置，本次复测用于验证机器人搬运，不用于判断文字核验改进。原正式失败与正式分母保留。失败终态（本机记录）<!-- build/bench/D2-formal-s4-natural-opt2-feedback-r2/natural-result.json --> · 释放和轨迹（本机记录）<!-- build/bench/D2-formal-s4-natural-opt2-feedback-r2/placement-timeline.json --> · 复测登记（本机记录）<!-- build/bench/D2-opt2-integration/s4-natural-r2-pre-release-review.json -->

### Opt2 自然语言满载第 2 轮的定向复测已通过

在同一项原生 Studio、CPU 竞争、缓冲区压力、后台规划同时存在的搬运任务中，对比原始正式轮次和独立验证轮次。两次都使用真实 DeepSeek Flash，沿用同一物理模型、每次逆运动学求解 3 秒上限和最终水平误差 5 毫米门槛。

| 观测 | 原正式第 2 轮 | 放置校正资格复测 |
|---|---:|---:|
| 首次释放前的水平误差 | 5.206 mm | 1.484 mm |
| 两个夹爪释放后的首个无接触样本 | 5.208 mm | 1.487 mm |
| 最终水平误差 | 5.213 mm | 1.505 mm |
| 自然语言输入至工作流终态 | 610.73 s | 741.55 s |
| 物理验收 | 失败 | 通过 |

复测的工作流为 `wf-1e28cb36-2fa4-4f1f-9dcd-138cf6d2672c`。放置执行 `rex-10f487d2-53f2-44bf-9723-03a214fbd3ae` 在下降前实际使用第 1053 帧，按观测对两臂目标分别沿场景 X、Y 方向平移 +0.827、+1.919 mm。轨迹记录抬升 316.29 mm、持箱 274.17 秒，释放后稳定观察 79.70 秒。复测使用了 13 次模型调用。首次方案用时 18.04 秒，首次物理运动用时 73.26 秒。落点进入门槛，本次端到端用时增加了 130.82 秒，单次对照无法分离时间差中各因素的贡献。

四个机器人执行编号均已归档，宿主收到 38 条物理命令。前台 5 个作业和后台 14,334 个作业与内核的 14,339 次授权、完成、终止记录对应。缓冲区所有者限额实际拒绝 29,863 次。原生浏览器累计取得 388 次快照、1,501 次状态更新，完整读取 35 份 GLB（三维场景二进制模型）。四个动作逐段的负载重叠、内核参与、放置时间线、观测校正和单帧提交复核均通过。原正式失败继续计入正式矩阵，资格复测单独保存在 `build/bench/D2-qual-s4-natural-opt2-feedback-r2-a2/`。这次方案只分配四个机器人动作，先前附加文字核验的失败仍单独追踪。

为同时保留放置校正和已登记的文字核验，已在任何后续自然语言轮次开始前，给两组的第 3～10 轮登记同一软件组合。组合使用两套已有修订的原始源码，先在两个组分别验证同镜像空载和四类干扰满载固定搬运，再运行配对的自然语言试次。前两轮维持原记录，按软件版本分层比较。组合的预登记、源码摘要及修改前的轮次配置保存在 `build/bench/D2-opt2-integration/placement-worker-repair/preregistration.json`。组合镜像的实跑结论仍待取得。

### 满载独立路径规划正式轮次与 F4 非法速度专项结果

两组各在新启动的客机中正式执行 30 次 PlanRoute（只规划底盘路径）。60 个调用编号互异，每组的 30 个框架任务编号也互异。逐次调用时间窗内均采到浏览器、缓冲区、CPU 和后台规划四类干扰。两组均无宿主运动命令，底盘实际位移为 0 毫米。

| 满载 PlanRoute 正式指标 | Opt2 | Opt1+Opt2 |
|---|---:|---:|
| 通过／已跑／设计轮数 | 30／30／30 | 30／30／30 |
| 单次调用耗时中位数 | 2.321 秒 | 2.250 秒 |
| P95（按排序第 29 个值计算的第 95 百分位） | 3.325 秒 | 3.448 秒 |
| 最长一次 | 3.737 秒 | 8.381 秒 |
| 前台／后台规划作业 | 30／1,169 | 30／1,333 |
| 内核授权、完成、终止计数，每项 | 1,199 | 1,363 |

联合组的中位数低 0.071 秒，但尾部耗时更长；仅凭这两个批次不能判定调度优化让路径规划整体加速。逐调用结果分别在 `build/bench/D2-formal-s4-s1-planroute-opt2-feedback-b1/`、`build/bench/D2-formal-s4-s1-planroute-opt12-cycles-b1/`，配对汇总在 `s4-formal-route-paired-review.json`。每个目录内的 `route-block.json` 可按调用编号回查负载重叠、内核计数和轨迹。

随后对每组在同一客机、同一场景代次单独提交了一次速度上限为 −5 米／秒的导航请求。两组原生接口均返回 HTTP 500，并指出 `maximum_speed_mps` 未通过声明输入模型的正数约束。Opt2 在 0.980 秒返回，联合组在 0.954 秒返回。两边各取 88 个物理样本，均无新增执行编号和宿主运动命令，底盘和关节位移为零，箱体位移低于 0.000001 毫米。HTTP 500 单独不能说明参数被正确拦截；本次结论有字段级错误、执行列表和物理轨迹三方面证据。两次均为资格样本，正式故障轮次仍待完成。详见两个 `D2-qual-s5-invalid-*/result.json` 及同目录的 `validation.json`、`trajectory.jsonl`。两组的含糊指令澄清已单列预登记，使用相同原始指令和原生 DeepSeek Flash，不批准方案，记录澄清内容、模型计量及全过程位移。

### 满载机器人状态正式读数与 Opt2 空载连续搬运第 5 轮

两组均已完成 GetRobotState（读取机器人状态）的 30 次正式满载调用。每次调用都有互异的调用编号和框架任务编号，并在同一场景代次、同一调用时间窗内对照了宿主物理轨迹中的底盘和 20 个关节。全部 60 次调用都观测到四类干扰。两组的底盘位移均为 0 毫米，宿主收到的运动命令均为零。

| S4 状态读取指标 | Opt2 | Opt1+Opt2 |
|---|---:|---:|
| 正式通过／已跑 | 30／30 | 30／30 |
| 单次耗时中位数 | 1.813 秒 | 1.681 秒 |
| 第 95 百分位（排序第 29 项） | 2.973 秒 | 2.747 秒 |
| 最长一次 | 3.085 秒 | 2.848 秒 |
| 前台／后台加速队列作业 | 0／1,397 | 0／1,390 |

读取状态本身没有投递加速作业。两组的内核授权、完成、终止三项增量分别都等于各自的后台规划作业数。按每次调用核对状态值和负载窗口，见对应 `D2-formal-s4-s1-robot-state-*-b1/state-block.json`。配对汇总存于 `s4-formal-state-paired-review.json`。

Opt2 空载连续搬运第 5 轮使用真实 DeepSeek Flash。在同一客机和同一场景实例中，按设计稿重置场景后继续第二箱，场景代次由 2 变为 3。两箱各有独立工作流、4 个机器人执行编号、10 次模型调用，实际抬升分别为 316.73、316.76 毫米。

| 第 5 轮实测 | 第一箱 | 第二箱 |
|---|---:|---:|
| 从指令到终态 | 191.49 秒 | 186.67 秒 |
| 持箱时间 | 79.41 秒 | 80.66 秒 |
| 释放后稳定观察 | 31.64 秒 | 32.17 秒 |
| 最终水平误差 | 1.528 毫米 | 1.391 毫米 |

独立组的空载连续搬运已经跑完设计的 5 轮，其中第 1、2、5 轮正式通过。第 3 轮第一箱出错，搬运未完成；第 4 轮第一箱物理落点合格，但原始机制核验失败，正式结果保留失败。后续通过的专项复测单列。联合组同期已有 4 轮正式结果，其中 3 轮通过。第 5 轮两箱的原始轨迹、工作流和逐箱判定在 `build/bench/D2-formal-chain-idle-opt2-feedback-r5/`。

满载 CaptureRGBD（采集彩色与深度图像）已为两组分别登记独立客机试次，每组先验证 3 次，再按相同资源配置正式调用 30 次。原生图像文件在四类干扰退出后取摘要，逐项比对发布的文件、传感器归属、场景代次、调用编号、内核句柄及其释放状态。独立组不登记关键线程预约，联合组每次须有一对登记和注销回执。已用两组各 30 次已归档空载调用重读了这些字段，60 次均匹配。满载资格与正式样本另行采集。逐组登记见 `s4-route-block-order.json`，空载复核见 `s4-capture-reader-idle-replay.json`。

### Opt2 的 F4 含糊指令原生资格结果

原生 Studio 收到“把那个箱子放到 B 托盘已经放满的槽位”后，DeepSeek Flash 在 15.28 秒内返回澄清交互。模型指出指令中“已经放满”的前提与查询到的槽位状态矛盾，并要求用户确认。交互编号为 `int-16290040-8683-4f02-ae11-49d9f00a47ef`，模型计量为 9 次调用。全程未批准方案，没有新增机器人执行编号或宿主运动命令。326 个物理样本中底盘和机械臂关节位移均为零，箱体位移低于 0.000001 毫米。原始回复、场景代次、模型计量和轨迹见 `build/bench/D2-qual-s5-ambiguous-opt2-feedback-r1/`。

两组的 F4 正式协议均为 10 轮，每轮包括一次非法速度和一次含糊指令，按轮次交替先后顺序。每轮使用新的场景代次和对话，两项都要满足各自的接口、执行编号与物理轨迹判据才记为通过。正式试次将在本组满载采图资格测量及四类干扰退出后启动，须先取得两组四项故障资格的通过回执。每轮原始终态逐轮写入矩阵，失败即保留现场记录，未执行项保留缺测。登记顺序见 `build/bench/D2-opt2-integration/f4-formal-order.json`。

从仓库根目录执行下列只读命令，可以查看本轮工作流、两箱逐次物理结果、故障资格以及已有的正式 F4 结果。正式故障与采图任务由持锁的原生实验控制器按登记顺序启动。

```bash
python3 scripts/bench/current_native_trial.py build/bench/D2-opt2-integration
python3 - <<'PY'
import json
from pathlib import Path

bench = Path('build/bench')
for path in sorted((bench/'D2-formal-chain-idle-opt2-feedback-r5').glob('box-*/box-result.json')):
    row = json.loads(path.read_text())
    print(path.parent.name, row['terminal'], row['execution_ids'], row['elapsed_s'], row['final_xy_mm'])
for path in sorted(bench.glob('D2-qual-s5-*/result.json')):
    row = json.loads(path.read_text())
    print(path.parent.name, row['passed'], row.get('outcome', row.get('validation')), row.get('new_execution_ids'))
for path in sorted(bench.glob('D2-formal-s5-f4-*/f4-formal-terminal.json')):
    row = json.loads(path.read_text())
    print(row['group'], row['group_round'], row['passed'], row['conditions'])
PY
```

### 满载定位、连续两箱及含糊指令的配对结果

两组正式满载 LocateObject（按对象引用定位）均完成 30/30 次。共 60 个互异调用编号，全部在各自调用窗口内采到四类干扰。两组位置均与同一场景代次内的静止目标位姿一致。这项对照衡量平台返回的场景位置一致性；能否从输入图像独立估计物体位置仍须另测。

| 每组 30 次正式调用 | Opt2 | Opt1+Opt2 |
|---|---:|---:|
| 单次耗时中位数 | 2.207 秒 | 2.093 秒 |
| 耗时第 95 百分位（排序第 29 项） | 2.969 秒 | 3.819 秒 |
| 最长一次 | 3.008 秒 | 4.425 秒 |
| 已核验的内核深度帧门控 | 30 次 | 30 次 |
| 深度帧年龄上界的最大值 | 629.52 毫秒 | 737.39 毫秒 |
| 关键线程预约登记并注销 | 0 次 | 30 次 |
| 后台规划授权、完成、终止数，各项 | 1,530 | 1,526 |

两组每次门控均满足原 1,500 毫秒新鲜度门槛，且有数据缓冲区释放回执，前台定位没有产生物理运动命令。联合组的 30 次关键线程预约与 30 个定位调用一一对应。单独启用 Opt2 的组没有这类预约。详见 `s4-formal-locate-paired-review.json`，每次调用的深度帧摘要、年龄上界、轨迹核验及预约见对应 `D2-formal-s4-s1-locate-*-b1/locate-block.json`。

联合组的空载连续两箱第 5 轮也已完成。两箱依次用时 211.80 和 213.89 秒，抬升 316.76 和 316.82 毫米，落点水平误差 3.676 和 1.339 毫米。全程为同一客机和同一场景实例，两次工作流共 8 个机器人执行编号，按设计重置后的场景代次为 2 和 3。至此空载连续两箱 5 轮全部执行，Opt2 正式通过 3/5 轮，联合组正式通过 4/5 轮，失败原始记录保留。联合组最终一轮原始数据在 `D2-formal-chain-idle-opt12-cycles-r5/`。

联合组 F4 含糊指令资格试次在 9.15 秒内返回澄清交互 `int-6437dabf-b138-446c-a8f0-d817d748e77a`，计量确认 4 次 DeepSeek Flash 调用。204 个物理样本中底盘和机械臂关节位移为零，无新增机器人执行或宿主运动命令。至此两组均有非法速度拒绝、含糊指令澄清的独立资格回执。正式 F4 仍按各自试次的两项实际结果逐轮判定。

满载队列现在也有独立启动入口。早期实现由空载固定或单能力队列在启动新客机前顺带推进一个满载批次，空载轮次先完成时，剩余满载工作可能停在已登记状态。在仓库根目录运行 `python3 scripts/bench/run_native_s4_queue.py build/bench/D2-opt2-integration` 可接续。已有队列实例运行时，重复调用直接返回。队列等待与原控制器相同的两把场景锁，每个批次结束后释放；遇到仍在运行的客机不会重启。调度状态写入 `s4-dispatch-state.json`，成绩只取各试次终态。

### 同规格 Linux 客机的逆运动学求解器核对

从历史 Linux 成功轮次实际使用的磁盘镜像和当前 StarryOS 基础镜像，以只读方式提取了各自的 `local_kinematics.py`（根据目标末端位姿求关节位置的逆运动学模块）。两份文件的摘要与登记值一致。两个版本默认预算均为 3 秒，选择逐请求预算的表达式也相同。

两份源代码有两项会改变计算量的差异。Linux 原版使用 Pinocchio（运动学与碰撞计算库）同时装载可视模型和碰撞模型，StarryOS 规划器只装载碰撞模型。对于连续的双臂小步目标，StarryOS 还会试一次受限牛顿更新：没有固定末端、速度增量各分量绝对值最大不超过 0.05，且更新后总误差降至原值的一半以下，才采用该步，否则继续原先的回退搜索。StarryOS 还增加了数值迭代和停止原因的记录。独立 Opt2 与联合组使用同一份求解器。历史 Linux 试次可作为原版平台对照，尚不足以把跨系统总耗时差归因于内核。两个实际镜像的文件路径、完整摘要和逐行差异在 `build/bench/D2-opt2-integration/board-solver-image-comparison.json`。

### 满载采图资格与正式 F4 的两种原始失败

两组都已在满载下完成 3 次 CaptureRGBD 资格调用。每组取得 3 对彩色与深度图像，6 份原生文件的 SHA-256（内容摘要）均与发布证据及内核记录相符，每份都有句柄、租约和释放回执。每组在此期间共导入 8 个缓冲对象，含 6 个传感器对象和 2 个后台对象；后台各完成 372 个规划作业，内核授权、完成、终止各 372 次。关键线程预约在联合组为 3 次，在独立组为 0 次。每次调用期间均实测四类干扰，正式 30 次采图仍须另跑。

F4 正式故障试次已出现两种不同的失败。判定要求同轮既完成非法参数拦截，又对含糊指令给出澄清。下表记录首轮直接提交的结果。

| 组别 | 通过／已跑／应跑 | 首次失败及定位 | 未执行项 |
|---|---:|---|---|
| Opt2 | 2／3／10 | 第 3 轮非法速度已拦截。澄清对话运行 2.64 秒后失败，原生串口记录 Leader（负责处理用户输入的代理）请求了未注册的 `minimap_query`。74 个物理样本中底盘和机械臂未动。 | 第 4～10 轮 |
| Opt1+Opt2 | 1／2／10 | 第 2 轮先测含糊指令。已计量 3 次模型调用，随后模型服务路径返回 HTTP 522，响应体为空，原生运行器报告解析 JSON 时提前结束。317 个物理样本中底盘和机械臂未动。 | 第 2 轮非法参数子项、第 3～10 轮 |

两次失败均无新增机器人执行和宿主运动命令，但都没有向用户提出澄清问题，因此正式判为失败。原生串口中的失败运行编号与会话或计量记录已交叉核对，摘要存于原试次 `ambiguous/original-failure-review.json`。Opt2 的日志还记录成功调用过平台工具 `map.query`；源码将工具名中的点转为下划线，模型实际可用名称为 `map_query`。联合组的 522 只能定位到模型服务调用路径，尚无足够证据进一步归因。

针对两类失败预登记了同规格新客机的独立复测。首次仍提交原指令。只有原生串口证实本会话再次出现已识别错误，且场景代次、执行列表、待确认计划和交互未变，也没有新运动命令时，诊断客户端才准许同会话跟进一次：名称错误时提示已注册工具名；522 时重发原指令。它不会批准方案。复测记录是否真的触发恢复，分别保存首次失败、跟进提交和最终回执；自然通过只说明新试次成功。后续正式轮次保持原先的一次提交策略。复测与剩余原轮次的对应关系见 `f4-readonly-recovery-order.json`。

### Opt2 放置校正与文字结果格式合并版的真实固定搬运

Opt2 使用同一份已封存客机镜像完成空载与满载两次资格搬运，两次各有 4 个互异执行编号和 24 条宿主物理命令。空载的 10 项核验与满载的 15 项核验全部通过。

| 指标 | 空载 | S4 四类干扰满载 |
|---|---:|---:|
| 固定四步总用时 | 163.64 秒 | 542.01 秒 |
| 箱体最大抬升 | 316.80 毫米 | 316.59 毫米 |
| 最终水平落点误差 | 1.678 毫米 | 1.624 毫米 |
| 下降前校正的 X、Y 位移 | +0.960、−0.289 毫米 | +0.898、+3.865 毫米 |

满载时占用 2 MiB 后台缓冲，4 个 CPU 竞争进程和两条后台规划工作线程持续运行，实际完成 10,327 个后台规划作业、4 个前台加速作业。空手导航、抓取、携物导航、放置四步内实测四类干扰的共同覆盖时间依次为 44.96、210.74、84.60、190.62 秒。满载耗时是本次同镜像空载的 3.31 倍。原生启动回执确认开发、地图和监测三个文字角色均加载了相应配置；这两轮使用固定步骤，尚不能据此判断文字角色处理自然语言的成功率或耗时。逐步证据见 `D2-qual-hold-idle-opt2-feedback-r1-a12/`、`D2-qual-s4-fixed-opt2-feedback-r1-a15/` 的 `priority-verdict.json`、`placement-feedback-audit.json` 和满载试次内的 `s4-overlap.json`。

原生 Studio 浏览器实测读取 285 次场景快照、1,132 次状态和 25 份完整 GLB（三维场景模型），完整模型合计 300,999,700 字节。浏览器进程在 Windows 上运行，页面由本次 StarryOS 客机提供。逐步日志在四个机器人执行编号下均记录了快照、状态和完整模型。计数取自满载试次的 `browser-interval-audit.json`。

按 `fixed-dispatch-audit.json` 中每个执行编号的提交至终态计时，独立 Opt2 的两次资格试验可拆分如下。抓取和放置合计多用 293.62 秒，占整轮新增 378.37 秒的 77.6%。两轮的物理命令数逐步均为 1、13、1、9。四类负载同时开启的这组数据只能定位变慢的动作，无法单独估计每一类干扰的贡献。

| 动作 | 空载（秒） | S4 满载（秒） | 增加（秒） |
|---|---:|---:|---:|
| 空手导航 | 10.40 | 46.40 | 36.00 |
| 抓取 | 57.93 | 215.30 | 157.36 |
| 携物导航 | 39.12 | 87.05 | 47.93 |
| 放置 | 56.08 | 192.34 | 136.26 |

联合组相同更新后的空载固定四步资格试验也已通过，用时 179.69 秒，最大抬升 316.76 毫米，落点误差 1.379 毫米。四个不同执行编号对应 24 条物理命令，抓取时的接触、放置前的校正和释放均保留在该轮轨迹中。内核有 82 次匹配控制周期、52 次调度预留和 52 次缓冲导入。原始证据在 `D2-qual-hold-idle-opt12-cycles-r1-a4/` 的 `fixed-result.json`、`physical-outcome.json` 与 `placement-feedback-audit.json`。

后续满载 GenerateCandidates（根据物体位姿生成抓取候选）已分组登记。每轮先真实定位物体，再将位姿、包围尺寸和观测版本传给原始规划接口；定位准备时间单列。每次验收候选编号、来源图像摘要、队列授权和现场轨迹，正式样本须逐次满足四类负载重叠。新读取逻辑已对照 55 个已归档空载候选调用，新的满载组将另行实跑。

同规格 Linux 客机另登记一次空载 DeepSeek Flash 单箱资格试次，用于区分求解器实现与操作系统对指标的影响。独立入口为 `python3 scripts/bench/run_board_matched_qualification.py build/bench/D2-opt2-integration`。启动程序与 StarryOS 共用场景锁，通过私有 qcow2（写入差异层）保留历史 Linux 根盘，启动时验证 KVM、1 核、4 GiB 和求解器文件相同，结束后读取真实逐次求解预算、四个动作执行编号以及接触和落点。调度状态在 `board-matched-state.json`，正式矩阵不包含这项资格试次。

故障 F1 的触发窗口已用三条正常搬运轨迹离线核对。携物导航启动后 37.09 至 39.60 秒，三条轨迹首次同时满足双夹爪接触、抬升至少 80 毫米、底盘移动超过 5 毫米以及相邻采样间隔不超过 0.5 秒。每条轨迹有 728 至 738 个可用采样点，足以安排在箱子实际移动时发送停止指令。此次离线核对未发送停止指令，携物急停的实测延迟与停车位移仍待真实注入。原始时间索引保存在 `build/bench/D2-opt2-integration/f1-loaded-navigation-trigger-observability.json`。

### 联合组四步均完成、S4 满载资格失败的原因

试次 `D2-qual-s4-fixed-opt12-cycles-r1-a5` 在 391.83 秒内完成四个不同执行编号的动作。箱体抬升 316.62 毫米，抬升期间双侧接触累计 161.72 秒；最终双爪释放，箱体稳定，落点误差 1.990 毫米。原有六项物理门槛均通过。该轮 S4 资格失败，仍保留原始判定。

后台两条规划线程已完成并回收 2,780 个作业。抓取开始约 109.48 秒时，一个低优先级（BE）后台线程向内核申请下一作业，收到 `EDQUOT`（本接口的准入或容量拒绝，错误码 122）。拒绝发生在获得作业编号之前。旧负载程序对所有异常执行相同的退出操作，导致两个规划线程都停止。结束回执显示规划负载在搬运结束前 234.23 秒退出，随后的携物导航与放置缺少这项干扰。原生日志只能确定提交被拒；内核将准入拒绝和容量不足映射到同一个错误码，因此无法从该条记录区分二者。浏览器、CPU 竞争和缓冲负载分别留有结束回执。

修复只处理提交阶段的这种无编号拒绝。程序保留内核拒绝记录，等待 50 毫秒后重新提交，同一作业仍须通过原内核准入；已有编号的错误和其他异常继续终止试次。拒绝次数与实际完成路径分别计数，验收仍逐动作要求两条后台线程均实际完成规划，并与内核授予、完成和回收计数核对。结果采集在后台退出异常时也读取已保存的物理轨迹，分别保留故障来源和搬运结论。原试次实证及修改后的探针摘要在 `build/bench/D2-opt2-integration/s4-batch-admission-recovery.json`。两组同版满载资格复测分别使用新目录 `D2-qual-s4-fixed-opt12-cycles-r1-a6` 与 `D2-qual-s4-fixed-opt2-feedback-r1-a16`。

两组的空载七类单能力现均完成每项 30 次原登记调用，合计每组 210/210 通过。满载单能力仍按各自试次登记，空载记录不补入满载样本。

### 导航段的物理采样与内核周期记录

对照 Exp-E（高干扰下闭环节拍与运动平滑度）重新读取三次已通过满载干扰验收的固定搬运，按执行编号分出六段空手或携物导航。宿主 MuJoCo 的实测采样频率为 24.60 至 24.84 Hz，满足设计的 20 至 50 Hz，可按秒级时间戳计算每段的底盘加加速度和终点误差。联合组正式第 2 轮的每段 FollowRoute（执行规划路线）均有一次客机调度预留，两段均无该调用的逐周期开始、完成记录。携物导航还执行了工具负载检查，属于独立的调用。独立 Opt2 两次搬运中同样没有 FollowRoute 的逐周期记录。因此当前物理轨迹可分析，导航控制循环的唤醒延迟第 99 百分位数仍缺测。原始窗口、轨迹指标和逐段计数见 `build/bench/D2-opt2-integration/s4-follow-route-cycle-observability.json`。这次复核未增加 Exp-E 正式轮次。

### Linux 同规格、同求解器的真实自然语言对照

空载资格试次 `D2-qual-board-linux-matched-r1` 实跑通过。虚拟机使用 KVM（Linux 内核虚拟化加速），1 个虚拟 CPU 核心、4 GiB 内存。Linux 客机读取的求解器源文件与两组 StarryOS 所用文件摘要相同，客机记录的 730 次求解调用均使用原有 3 秒预算。DeepSeek Flash 的真实对话共调用模型 10 次，四个不同的动作执行编号均完成，对话、工作流、场景编号和场景代次可以对应。端到端用时 175.72 秒，箱体最大抬升 316.92 毫米，落点误差 1.425 毫米。3,457 个物理采样中，抬升时双侧接触累计 43.63 秒，放置后观测稳定 27.75 秒。硬件、模型、工作流、物理、场景、求解器和场景释放七项核验均通过。这是一个空载自然语言资格样本，估计系统间性能差异仍需配对正式样本。

运行入口为 `python3 scripts/bench/run_board_matched_qualification.py build/bench/D2-opt2-integration`。结果读取 `build/bench/D2-qual-board-linux-matched-r1/qualification.json`，求解器摘要和实际预算在同目录的 `guest-solver-measurement.json`，逐动作编号在 `executions.json`，原始轨迹在 `exp_a/s3-trajectory.jsonl`。

### 联合组修复后的四类干扰满载复测

联合组资格复测 `D2-qual-s4-fixed-opt12-cycles-r1-a6` 通过。四步耗时 432.05 秒，相同镜像空载 179.69 秒，满载为空载的 2.40 倍。四个不同执行编号对应 24 条物理命令，箱体抬升 316.62 毫米，最终误差 1.355 毫米。15 项核验均通过；两条后台线程共完成并回收 7,995 个规划作业，前台加速作业 4 个，内核有 29 个匹配控制周期与 52 次调度预留。四步内四类干扰均有共同覆盖。此次正常满载运行遇到的后台提交拒绝为 0，能证明修改后可完整搬运；配额拒绝后重新提交的路径需要另取带有实际拒绝的记录。 两组已另行登记队列容量对照。每次在已测窗口结束后占用客机队列的 32 个作业槽，向同场景运行原版 A*（启发式最短路径搜索）规划线程，记录两个线程各自的拒绝、同线程恢复、内核计数和物理轨迹。独立目录与登记顺序见 `s4-batch-admission-control-order.json`。该轮属于固定四步资格试次。

Linux 同规格自然语言空载正式对照已登记 10 轮，与两组 20 个历史正式试次按轮号对应。逐轮核对了与两组历史试次相同的详细提示、1 核 / 4 GiB / KVM、3 秒求解预算、布局及种子。Linux 使用同一份已验证镜像的私有副本。启动命令为 `python3 scripts/bench/run_board_formal_idle.py build/bench/D2-opt2-integration`；登记在 `board-formal-order.json`，调度状态在 `board-formal-state.json`，每轮结果在相应试次的 `formal-result.json`。这些对照单列，尚不能由已通过的单轮资格验证推定成功率。

独立 Opt2 使用相同的修复版后台负载重复满载固定四步，试次 `D2-qual-s4-fixed-opt2-feedback-r1-a16` 的 15 项核验全部通过。四步用时 541.46 秒，箱体抬升 316.63 毫米，最终误差 0.250 毫米；4 个不同执行编号对应 24 条物理命令。两条后台线程完成并回收 10,191 个规划作业，本轮未遇到提交拒绝。该轮与联合组的 432.05 秒均是四类干扰同时生效的固定搬运资格成绩。

### 满载采图复测的结果读取故障

独立 Opt2 试次 `D2-qual-s4-capture-opt2-feedback-r1-a2` 中，3 次满载采图及物理稳定、队列收支、四类干扰重叠的审计均通过。新增的后续对照代码误把审计函数返回的布尔值当作结果字典，发生类型错误，外层试次按失败保留。已修复接口调用，先判布尔值，再从 `capture-block.json` 读取详情。用原始三次调用和实际计数重算通过，登记同条件新客机 `D2-qual-s4-capture-opt2-feedback-r1-a3` 全流程复测，原轮未执行的配额拒绝、F4 和空载设计原句验证绑定到新客机。

### 历史三个平台实际提交的 S3 原句

逐箱读取保存的用户文本、模型调用记录以及已有轨迹验收后，三个历史平台的 60 条输入均与设计原句逐字相同。完整两箱要求同一平台持续运行、两箱物理通过、动作执行编号独立且场景与代次可核验。表中物理完成数按原历史轨迹口径计算。

| 历史平台 | 历史负载 | 原句输入 | 有真实模型计量 | 物理搬运完成 | 已核验的完整两箱 |
|---|---|---:|---:|---:|---:|
| Linux 宿主 | 空载 | 10/10 | 10/10 | 7/10 | 2/5 |
| Linux 宿主 | 当时的 S4 配置 | 10/10 | 10/10 | 8/10 | 3/5 |
| 基础 StarryOS（Fair） | 空载 | 10/10 | 10/10 | 10/10 | 5/5 |
| 基础 StarryOS（Fair） | 当时的 S4 配置 | 10/10 | 10/10 | 8/10 | 4/5 |
| StarryOS Opt1 | 空载 | 10/10 | 10/10 | 10/10 | 5/5 |
| StarryOS Opt1 | 当时的 S4 配置 | 10/10 | 9/10 | 7/10 | 3/5 |

历史 S4 缺少本轮四类负载逐动作取交集的证明，旧客机与现行试次的求解器或启动资源也须分别核对。以上成绩保留在历史平台栏。逐条输入、调用计量和执行编号在 `historic-design-prompt-controls.json`，历史链条判据在 `historical-chain-audit.json`。

同规格 Linux 客机已另行登记按设计原句输入的独立空载资格试次及后续十轮。运行 `python3 scripts/bench/run_board_formal_idle.py build/bench/D2-opt2-integration --design-input`，状态在 `board-design-state.json`。每轮以独立目录记录用户原文摘要、工作流、动作、物理和客机求解器证据。

### 设计原句的审批与 Studio 消息核验

原先启用机器人型号核验时，实验入口只允许详细提示通过。一旦设计原句生成可审批计划，入口会因文本与详细提示不同而提前退出。现已将设计原句加入原有单机器人场景支持的两条指令，保留在线设备型号、计划归属、批准范围与复核条件。新原句试次在计时结束后通过 Studio 的会话消息接口读取服务器保存的首条用户消息，核对内容摘要，记录后续用户消息数量，以区分一次输入和随后补充。回执在单轮目录的 `studio-user-input.json`。读取程序已在同规格 Linux 第一次详细提示正式搬运结束后通过真实接口验证，13 条会话消息中有 1 条用户输入，逐字匹配。此轮真实 DeepSeek 调用 12 次，728 次求解均采用原 3 秒预算，端到端 181.36 秒，误差 2.580 毫米。该轮与设计原句对照分开登记。

### 同规格 Linux 与两组 StarryOS 的首个轮号对照

以下三次均为空载、相同详细提示、相同机器人与槽位，采用 KVM、1 个虚拟 CPU 核心、4 GiB 内存、3 秒求解预算。每次都有独立工作流和 4 个已完成动作执行编号。计划就绪时间自试次开始计至收到可审批任务计划；首次运动时间由仿真轨迹给出。

| 平台 | 计划就绪（秒） | 首次运动（秒） | 全流程（秒） | 最大抬升（毫米） | 终态误差（毫米） | 模型调用 |
|---|---:|---:|---:|---:|---:|---:|
| D2-Board Linux | 5.90 | 23.90 | 181.36 | 316.95 | 2.580 | 12 |
| Opt2 | 10.65 | 25.28 | 212.66 | 316.76 | 1.444 | 10 |
| Opt1+Opt2 | 14.85 | 35.68 | 230.61 | 316.70 | 1.379 | 11 |

本轮 Linux 比独立 Opt2 少用 31.30 秒，比联合组少用 49.25 秒；三个终点误差均在 5 毫米内。三次分别在不同时间请求真实模型，调用数也不同；单个轮号不能估计总体加速比例或将差异全部归因于内核。逐次编号与原始指标在 `build/bench/D2-opt2-integration/board-s3-guided-pair-01-comparison.json`。

### 独立 Opt2 实际拒绝后台作业后的恢复

试次 `D2-control-plan-admission-opt2-feedback-r1` 在三次满载真实采图结束后单独运行。32 个测试作业占满 StarryOS 加速队列，生产搬运使用的两个后台规划线程各收到两次 `EDQUOT`（内核拒绝作业准入）。释放占用后，线程 732 和 733 自首次被拒到首次重新获准提交分别用时 101.77 和 106.66 毫秒，随后各完成并回收 25 个作业。50 个真实规划作业共计算 1,200 条路径，路线摘要均与原场景地图回放相符。

内核新增 51 次运行授权和 51 次运行结束（含 1 个已进入运行态的占位作业）；82 个终态由 32 个占位与 50 个实际规划作业组成，结束时队列为空。56 个物理采样中底盘最大位移 0 毫米，宿主物理指令数为 0。这项对照验证了容量拒绝后同一线程恢复，保留此前异常满载轮的准入或容量具体分支未知这一限制。逐线程拒绝与新作业编号在该试次的 `background-planning/samples.jsonl`。

同一客机上的 S4 `CaptureRGBD`（彩色与深度采图）复测 3 次全部通过，产生 415 个后台规划作业。另目录 F4（含糊指令与非法参数）资格复测，两种输入均在第一次提交时得到预期结果；此前正式轮的工具名称错误这次未复现，没有触发补充消息。

独立 Opt2 的 F4 正式原登记已达到 10 轮，9 轮通过，第 3 轮因模型请求未注册的 `minimap_query` 工具失败。第 4 至 10 轮各用新的会话和试次目录完成；第 3 轮另目录资格复测通过，原正式失败保留。
