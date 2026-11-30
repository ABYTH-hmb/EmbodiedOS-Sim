# WSL 环境与基线记录（2026-11-15）

> 对应方案 P0 阶段：xmj 11/16「system 测试列表」任务的环境准备与执行记录。
> 环境问题已全部修好，hmb/lcr 可直接复用本记录配置自己的环境。

## 一、开发环境布局

| 位置 | 内容 | 角色 |
| --- | --- | --- |
| Windows `02-参考仓库\tgoskits` | 锁定检出（3686ff71，detached HEAD，保持干净） | 只读参考，不在此开发 |
| WSL `~/EmbodiedOS/tgoskits` | 同一提交的工作副本（经 CRLF/权限修复） | **实际开发与构建位置** |
| WSL `~/EmbodiedOS/tgoskits/artifacts/baseline/` | 基线记录（本目录文件的源头） | 方案 §4.1/4.2 要求的产物 |

> 为什么放 WSL 原生文件系统：`/mnt/c` 上构建 Rust 内核慢 5–10 倍；另外 Windows 检出是 autocrlf(CRLF) 工作区，直接在 /mnt/c 上跑会引入换行符和权限两类假差异。

## 二、环境版本（已存档为本目录 txt 文件）

| 项 | 版本 |
| --- | --- |
| WSL 发行版 | Ubuntu 24.04 LTS（WSL2） |
| rustc / cargo | 1.100.0-nightly（2026-09-03 / 2026-09-02）＝仓库钉定 nightly-2026-09-04 |
| 工具链组件 | rust-src、llvm-tools、rustfmt、clippy + 5 个裸机 target 全部就绪 |
| QEMU | 8.2.2（Ubuntu 发行版；上游推荐与 CI 对齐 11.1.1，目前用于列测试足够，正式实验前再评估是否升级） |
| cmake 3.28.3 / ninja 1.11.1 / gcc 13.3.0 / libudev-dev | 已装 |

## 三、已完成的验证（按时间序）

1. `cargo xtask starry config ls` —— tg-xtask 编译成功（首编约 4.5 分钟），16 个板型配置可见，含 `qemu-riscv64`（riscv64gc-unknown-none-elf）。
2. `cargo xtask starry test qemu --arch riscv64 --list` —— **通过**，输出 7 个顶层用例：
   ```text
   qemu/openrc  qemu/pid1  qemu/pid1-exit  qemu/pid1-exit-thread
   qemu/pid1-fault  qemu/system  qemu/tty-console-input-burst
   ```
   完整输出见 `test-list.log`。
3. `qemu/system` 分组实际含 **366 个子用例目录**（`--list` 只显示到分组级，子用例以 `test-suit/starryos/qemu/system/` 目录为准），覆盖 mmap/futex/网络/信号/bugfix 回归等。
4. 上游已知失败清单：`test-suit/starryos/qemu/system/KNOWN_FAILS.md`，共 **8 个** known-fail 探针（ebpf-attach、io-getevents、io-submit、ioctl、mt-execve、ptrace-exec-stop、sigqueueinfo、sigtimedwait）。这些是 G0 验收"上游已有失败清单"的起点，后续不得算作新增回归。

## 四、本次踩坑与修法（复现环境时按此处理）

| 问题 | 现象 | 修法 |
| --- | --- | --- |
| nightly 工具链半安装 | rustup 卡在"recovering from a partially installed toolchain"，rust-src 组件清单冲突 | `rustup toolchain uninstall nightly-2026-09-04-x86_64-unknown-linux-gnu` 后进仓库目录让 rust-toolchain.toml 触发全新安装 |
| Windows→WSSL 复制后 git 全脏 | 9030 个文件显示 M（CRLF + 可执行位假差异） | 仓库内 `git config core.fileMode false && git config core.autocrlf false && git restore .` |
| tg-xtask 编译失败 | libudev-sys 构建脚本找不到 libudev | `sudo apt install libudev-dev` |

## 五、下一步（11/17 xmj：Semantic 探针）

- 在 WSL 里装 Go（Semantic 的 go.mod 声明 1.23.0），对 `02-参考仓库/Semantic-Framework`（锁定 main@6ade97fb）执行 `go test ./...` 或记录依赖阻塞。
- 11/16 的另一半：`cargo xtask starry test qemu --arch riscv64 -c qemu/system` 完整跑一遍 system 冒烟（需要先 defconfig/rootfs/build，属 hmb 主任务，但本环境已具备全部前置条件）。

## 六、仓库布局更新（2026-11-16）

团队仓库 EmbodiedOS-Sim 采用嵌套布局：tgoskits 位于 source/tgoskits/，本目录位于仓库根 artifacts/baseline/。构建命令需在 source/tgoskits/ 下执行（cd source/tgoskits && cargo xtask starry ...）。
