# 脚本说明

所有脚本在虚拟机（Ubuntu 22.04）内运行；依赖与已知坑见 `docs/implementation/environment.md`。

| 脚本 | 作用 | 何时用 |
|---|---|---|
| `sync-upstream.sh` | 把上游 TGOSKits 整树同步到 `source/tgoskits/` 并重写 `source/UPSTREAM_COMMIT.txt`（url/branch/commit/subject/时间）。本地有未提交改动时拒绝执行（保护你的工作）。`TGOSKITS_DEPTH=1` 可浅克隆。 | 仅在冻结基线确立或计划内的上游升级时用 |
| `diff-upstream.sh` | 按冻结 SHA 从 codeload 拉上游快照，与本地树逐文件 diff。**输出即贡献地图**：本仓库相对上游的全部改动。 | 每次内核改动后自查；答辩材料生成 |
| `build-baseline.sh` | 依赖预检（cmake/ninja/qemu/libudev/musl-gcc 并记录版本）→ `cargo xtask starry rootfs --arch riscv64` → 内核构建。日志落 `artifacts/baseline/logs/baseline-build-*.log`。 | 环境/内核变化后；每天开工先跑一次确认基线绿 |
| `run-baseline.sh <秒>` | 启动 QEMU（rootfs + 内核），运行指定秒数后收割，串口输出落 `artifacts/baseline/logs/baseline-run-*.log`。 | 验证内核能启动；采集启动日志 |

约定：构建产物（`target/`）不入库；日志与证据进 `artifacts/` 并随 git 保存（小日志）或按 §14.4 格式归档（大数据）。
