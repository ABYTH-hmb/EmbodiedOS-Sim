#!/usr/bin/env bash
# 基线构建：冻结提交的 StarryOS，目标 QEMU RISC-V64。
# 用法：
#   bash scripts/build-baseline.sh
# 产出：
#   source/tgoskits/target/ 下的镜像与 rootfs
#   experiments/raw/baseline-build/<UTC 时间戳>.log
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT/source/tgoskits"
LOG_DIR="$ROOT/experiments/raw/baseline-build"
ARCH="${ARCH:-riscv64}"

export PATH="$HOME/.local/bin:$HOME/toolchains/riscv64-linux-musl-cross/bin:$PATH"

die() { echo "[FAIL] $*" >&2; exit 1; }

[ -f "$ROOT/source/UPSTREAM_COMMIT.txt" ] || die "缺少 source/UPSTREAM_COMMIT.txt，先运行 scripts/sync-upstream.sh"
[ -f "$SRC/Cargo.toml" ] || die "缺少上游源码树（vendor 模式），先运行 scripts/sync-upstream.sh"

# --- 工具链与依赖检查：缺失即非零退出 ---
need_bin() { command -v "$1" >/dev/null 2>&1 || die "缺少命令：$1"; }
for b in git cargo cmake ninja make pkg-config mkfs.ext4 fakeroot qemu-system-riscv64 qemu-img; do
  need_bin "$b"
done
pkg-config --exists libudev || die "缺少 libudev 开发包（sudo apt install libudev-dev）"

# riscv64-unknown-elf-gcc 用于编译 C 组件；缺失只告警不阻断（Rust 链路可独立工作）
command -v riscv64-unknown-elf-gcc >/dev/null 2>&1 \
  || echo "[warn] 未安装 riscv64-unknown-elf-gcc，若构建 C 组件失败请安装 gcc-riscv64-unknown-elf" >&2

mkdir -p "$LOG_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
LOG="$LOG_DIR/$STAMP.log"

{
  echo "== 基线构建记录 =="
  echo "commit=$(grep '^commit=' "$ROOT/source/UPSTREAM_COMMIT.txt" | cut -d= -f2)"
  echo "arch=$ARCH"
  echo "started_at=$STAMP"
  echo "host=$(uname -srm)"
  echo "cpus=$(nproc)"
  echo "rustc=$(rustc --version)"
  echo "cargo=$(cargo --version)"
  echo "qemu=$(qemu-system-riscv64 --version | head -1)"
  echo "cmake=$(cmake --version | head -1)"
  echo "ninja=$(ninja --version)"
  echo
} | tee "$LOG"

echo "==> cargo xtask starry rootfs --arch $ARCH" | tee -a "$LOG"
( cd "$SRC" && cargo xtask starry rootfs --arch "$ARCH" ) 2>&1 | tee -a "$LOG"

echo "==> 构建完成：$LOG"
echo "==> 下一步：bash scripts/run-baseline.sh"
