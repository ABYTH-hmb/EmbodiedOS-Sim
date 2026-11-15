# 构建与运行环境

> 只记录**已实测**的环境事实。最后更新：2026-11-15

## 1. 环境现状（2026-11-15 实测）

| 项 | 实测值 | 状态 |
|---|---|---|
| Linux 侧 | VMware 虚拟机 `101`，Ubuntu 22.04.4，主机名 `ABYTH1`，4 vCPU / 12.9 GiB 内存 | OK |
| 访问方式 | `ssh abyth@192.168.138.128`（免密） | OK |
| 磁盘 | `/dev/sda3` 98G，已用 49G，可用 45G（2026-11-15 `parted resizepart` + `resize2fs` 完成） | OK |
| Rust | rustc/cargo 1.99.0 stable；上游工具链 `nightly-2026-09-04`（rustc 1.100.0-nightly，rust-src 已装） | OK |
| 裸机目标 | `riscv64gc-unknown-none-elf`、`riscv64imac-unknown-none-elf` 已安装（已冒烟验证） | OK |
| QEMU | 8.2.2，`~/.local/bin`（源码编译）。**缺 user 网络后端**（见 §3.3） | **阻塞启动** |
| musl 交叉 gcc | `~/toolchains/riscv64-linux-musl-cross`（gcc 11.2.1，来自 arceos-org/setup-musl 预编译包） | OK |
| elf gcc | `riscv64-unknown-elf-gcc` 10.2.0（apt） | OK |
| 构建依赖 | `libudev-dev` 249（pkg-config 可见） | OK |
| 嵌套虚拟化 | 无 `/dev/kvm` | QEMU 只能 TCG，无碍（RISC-V 无 KVM 加速） |
| GitHub | 私有仓库 `ABYTH-hmb/EmbodiedOS-Sim`，账号级 SSH key 已生效 | OK |

已决策：**使用 VMware 虚拟机 101，放弃 WSL2**（QEMU/工具链已就绪、SSH 通路已通）。项目全部在虚拟机内构建；`E:\比赛\os` 只放文档。

## 2. 基线构建状态

- rootfs 构建：成功，11m24s（`artifacts/baseline/logs/baseline-build-*.log`）
- 内核构建：成功，release + fat LTO，10m36s（starryos ELF/BIN/axbt/initramfs 产物齐全）
- QEMU 启动：**失败** —— 见 §3.3

## 3. 已修的坑（换机器/换人时必读）

### 3.1 rustup 镜像导致 target 下载 403

现象：`rustup target add` 报错 URL 指向清华源且 403；改 `RUSTUP_DIST_SERVER` 无效。
原因：下载地址写死在 `~/.rustup/toolchains/<tc>/lib/rustlib/multirust-channel-manifest.toml`。
处理：备份后把 tuna 地址批量替换为 `rsproxy.cn/dist/`。`~/.bashrc` 已写入
`RUSTUP_DIST_SERVER/RUSTUP_UPDATE_ROOT=rsproxy`，以后装 target/新工具链直接可用。

### 3.2 lwprintf-rs 编译报 "gcc -print-sysroot: NotFound"

报错像"没装 gcc"，实际它要的是 `riscv64-linux-musl-gcc`（StarryOS 目标是裸机 none）。
Ubuntu 仓库没有该包。处理：装 arceos-org/setup-musl 预编译 musl 交叉工具链到
`~/toolchains/riscv64-linux-musl-cross`，PATH 已写入 `~/.bashrc`/`~/.profile` 和两个构建脚本。
**上游 README 默认你在它的官方容器里，容器已预装同款工具链**（`container/Dockerfile`）。

### 3.3 QEMU 缺 user 网络后端【当前阻塞】

现象：`qemu-system-riscv64: -netdev user,id=net0: network backend 'user' is not compiled into this binary`
原因：`~/.local/bin` 的自编译 QEMU 8.2.2 配置时未启用 libslirp。
处理（需要 sudo，二选一）：

```bash
# 方案 A（推荐，快）：装 Ubuntu 官方包（版本较低但功能完整）
sudo apt install -y qemu-system-misc libslirp0
# 方案 B（慢，版本可控）：给自编译 QEMU 补 slirp 后重编
sudo apt install -y libslirp-dev
cd ~/qemu-build && ../configure --prefix=$HOME/.local/bin --target-list=riscv64-softmmu --enable-slirp && make -j4 && make install
```

上游官方环境为 QEMU 11.1.1（容器内）；实际版本以 `artifacts/baseline/` 记录为准。

## 4. 冻结命令（基线跑通后填入）

```bash
# 构建：source ~/.cargo/env && bash scripts/build-baseline.sh   （已验证）
# 启动：bash scripts/run-baseline.sh <秒>                        （待 QEMU 修复后验证）
```

## 5. 已知限制（写报告必须声明）

- QEMU TCG 非周期精确模型，绝对时延数值不具硬件意义；只用于同配置下相对比较。
- 无 KVM，实验轮次成本偏高；功能测试可用 `-icount` 保证可复现。
- 虚拟加速器为软件后端，不代表真实 NPU/KPU 性能。
