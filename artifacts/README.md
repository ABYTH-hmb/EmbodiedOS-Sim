# artifacts — 实验证据区（方案 §14.4）

原则：**原始数据只追加、永不覆盖**；失败/超时的 run 保留并解释。

| 目录 | 内容 | 格式 |
|---|---|---|
| `baseline/` | 基线证据：构建日志、串口日志、工具版本、rootfs/ELF 哈希 | 见 `baseline/README.md` |
| `<experiment-id>/` | 每个正式实验一个目录 | `manifest.json`、`configs/`、`raw/run-XX.csv`、`logs/`、`summary.csv`、`figures/`、`report.md`（详见 `docs/experiments/README.md`） |

入库规则：小体量文本日志（构建/启动）随 git 入库；大体量原始 CSV（万级样本长测）在 git 外归档，manifest 中记录校验值与保存位置。
