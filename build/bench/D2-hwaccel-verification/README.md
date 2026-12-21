# D2 三组实验阶段快照

本目录保留本轮实际使用的编排、取证和分析脚本。路径沿用本机部署，以便已有命令和脚本引用继续工作。Python 脚本从仓库根目录调用。正式分组、启动、预热和逐轮取数见[运行指南](../../../experiments/d2-history/实验记录/D2实验运行与分析指南.md)与[阶段报告](../../../experiments/d2-history/实验记录/D2_StarryOS搬运优化与对照实验.md)。

`matrix.py` 管理试验顺序，`pairs.py` 执行连续两箱的自然语言任务，`guest_framework.py` 从客户机测量并发能力，`reconnect_starry.py` 在独立客户机上测量真实的机器人代理断线重连。`formal_report.py` 和 `cohort_coverage.py` 汇总已有逐轮证据。三组的覆盖情况随本地批次推进。

在其他机器上运行前，需准备匹配的发行包、内核、镜像和本机配置，并核对试验目录及端口。需要凭据文件的正式编排默认读取当前用户的 `~/.config/embodied-sim/deepseek-key`，也可用 `DEEPSEEK_API_KEY_FILE` 指定文件，单项驱动按各自参数读取。运行生成的逐轮日志、轨迹、数据库和虚拟机快照保留在实验机；阶段报告中的本地数据链接需配合对应批次的产物使用。
