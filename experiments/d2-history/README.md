# D2 历史实验

本目录保留[设计文档 V6.2](../../docs/设计文档.md)引用的分组数据、阶段复验和复算程序。12 月 21 日双核 v236 的正式结果见[实验记录](../../docs/过程性资料/实验记录/README.md)和[实验数据](../../docs/过程性资料/实验数据/README.md)。

| 阶段 | 记录与数据 |
| --- | --- |
| 12 月 6 至 10 日 | [运行与分析指南](实验记录/D2实验运行与分析指南.md) · [自然语言搬运复验](实验记录/D2_DeepSeek三组自然语言搬运复验报告_20261209.md) |
| 12 月 11 至 16 日 | [五组对照](实验数据/README.md) · [前三组原件](实验数据/d2-first-three/README.md) · [补充两组原件](实验数据/d2-opt2-matched/README.md) · [专项测试](实验记录/专项测试/) |
| 12 月 19 日 | [五组优化复验与阶段数据](实验记录/EmbodiedOS-Sim_五组实验与优化复验全指标_A-F_20261219.md) |

12 月 16 日五组对照中的联合版使用单核。核对该批次的连续搬运时，先查[五组汇总](实验数据/d2-opt2-matched/README.md)，再按[逐轮表](实验数据/d2-opt2-matched/rounds.csv)中的 `terminal` 查找同一轮观测。

在仓库根目录依次校验两批试次和终态索引、从首批原件复算四张表与汇总文件。

~~~bash
python3 -B scripts/bench/verify_published_d2.py
python3 -B experiments/d2-history/实验数据/D2/verify_d2.py experiments/d2-history/实验数据/d2-first-three build/d2-reproduced
~~~
