# NOTES — 环境、坑、状态

## 环境（2026-11-15 实测）

- VMware 虚拟机 `101`：Ubuntu 22.04，`ssh abyth@192.168.138.128` 免密，4 核 / 12.9G 内存 / 磁盘 98G（可用 45G）。已决策用这台机，**不用 WSL**。
- Rust 1.99 stable + 上游工具链 `nightly-2026-09-04`；目标 `riscv64gc-unknown-none-elf` 已装。
- QEMU：**用 apt 版 6.2.0（`/usr/bin`，含 user 网络）**；自编译 8.2.2（`~/.local/bin`）缺 slirp，已弃用。musl 交叉 gcc 在 `~/toolchains/riscv64-linux-musl-cross`；`libudev-dev`、`gcc-riscv64-unknown-elf` 已装。

## 已修的坑

1. **rustup 镜像 403**：下载地址写死在 `~/.rustup/toolchains/<tc>/lib/rustlib/multirust-channel-manifest.toml`，改环境变量无效；把 tuna 地址批量换成 `rsproxy.cn/dist/` 后正常。镜像变量已写入 `~/.bashrc`。
2. **lwprintf-rs 报 "gcc -print-sysroot NotFound"**：它要的是 `riscv64-linux-musl-gcc`（Ubuntu 没有这个包），装 arceos-org/setup-musl 预编译包解决。上游 README 默认你在它的容器里，容器已预装同款。
3. **磁盘扩容**：VMware 扩的是虚拟盘，guest 里还要 `parted resizepart 3 100%` + `resize2fs`（parted 会问"分区正被使用"，答 yes）。

## 当前状态 / 阻塞

- ✅ 上游冻结 `dev@3686ff71`，vendor 入库；`diff-upstream.sh` 输出为空 = 与上游一致。
- ✅ rootfs 构建（11m24s）、内核构建（release + fat-LTO，10m36s）成功。
- ✅ **基线启动成功（2026-11-15）**：`Welcome to Starry OS!` + root shell，日志在 `build/logs/`。
  注意：换 QEMU 版本会让 axbuild 触发全量重编，首次 `starryos` fat-LTO 链接约 15 分钟，之后有缓存。
  脚本 PATH 已改为 musl 工具链在前、`/usr/bin` 在前于 `~/.local/bin`（防止坏 QEMU 遮蔽）。
- ✅ **P0 内核骨架已落地（2026-11-15）**：`kernel/src/embodied/{mod.rs,abi.rs}` + `pseudofs/dev/embodied.rs`，
  `/dev/embodied` 节点（DeviceId 240:2）启动可见；`cat` 输出计数快照，写入即计数（submissions/submission_bytes）。
  坑：字符设备 `read_at` **必须按 offset 切片并在越界返回 0**，否则 `cat` 读不到 EOF 会死循环刷屏。
- ⏳ `lcr`/`xmj` 还没被邀请为仓库协作者；赛事章程要素（组别/提交格式/截止时刻）11-17 前要确认。

## 验证内核行为（重要：axbuild 不转发 stdin）

`cargo xtask starry qemu` 拉起 QEMU 时**不转发标准输入**，管道喂命令进不去，只能看启动日志。
要在 guest 里跑命令，手动起 QEMU（参数照抄 axbuild 打印的那条）：

```bash
REL=~/rust/EmbodiedOS-Sim/source/tgoskits/target/riscv64gc-unknown-none-elf/release
{ sleep 540                       # TCG 下启动到 shell 约 9 分钟
  printf "ls -l /dev/embodied\n"; sleep 5
  printf "cat /dev/embodied\n"; sleep 5
} | timeout 1200 /usr/bin/qemu-system-riscv64 -machine virt -m 512M -nographic -cpu rv64 \
  -device nvme,drive=disk0,serial=tgoskits,max_ioqpairs=64,msix_qsize=65 \
  -drive id=disk0,if=none,format=raw,file=$HOME/rust/EmbodiedOS-Sim/source/tgoskits/target/axbuild/rootfs/rootfs-riscv64-alpine.img,snapshot=on \
  -device virtio-net-pci,netdev=net0 -netdev user,id=net0 \
  -kernel "$REL/starryos.bin" -initrd "$REL/starryos.initramfs.cpio"
```

改内核后编译约 1.5 分钟（增量），启动验证约 10 分钟。`pkill -f 'qemu-system-[r]iscv64'` 可清理残留（方括号写法避免误杀自己的 shell）。

## 写报告的表述红线（防止答辩翻车）

- EDF、CBS、memfd、KPU 驱动都是上游已有的，**不能当原创**；我们的增量是 embodied 画像/准入/LO-HI、缓冲配额/在途引用、AI job 仲裁/取消。
- 强基线是"原生 Deadline + 同 HI 预留"（B 组），只有超过它的收益能归因本项目。
- QEMU 结果只谈相对比较，禁止写"保证硬实时/真实 NPU 加速 X 倍"。
