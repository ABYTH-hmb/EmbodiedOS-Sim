# baseline — 基线证据

目标（方案 §4.3 / 门禁 G0）：证明"未修改内核 + 固定环境"的启动与测试可复现。

清单（逐项补齐，缺的留占位说明）：

| 文件 | 内容 | 状态 |
|---|---|---|
| `logs/baseline-build-*.log` | 依赖预检输出 + rootfs 构建 + 内核构建完整日志 | 已有（rootfs 11m24s、内核 10m36s） |
| `logs/baseline-run-*.log` | QEMU 启动串口日志（含启动完成标志） | **阻塞**：QEMU 缺 user 网络后端，见 environment.md §3.3 |
| `base-commit.txt` | 上游冻结 SHA | 由 `source/UPSTREAM_COMMIT.txt` 承载 |
| `rustc.txt` / `cargo.txt` / `qemu.txt` / `host.txt` | 工具与 host 版本快照（方案 §4.1） | 待 QEMU 修复后一次性采集 |
| `test-list.log` / `system.log` | 上游原有测试清单与首轮结果（含失败/跳过清单） | 待启动修复后采集 |
| `rootfs.sha256` / `elf.sha256` | rootfs 与内核产物哈希 | 待采集 |

注意：QEMU 版本定为哪个（自编译 8.2.2 补 slirp / Ubuntu 包）后，重跑构建并**重采本目录全部证据**，避免工具版本与日志不对应。
