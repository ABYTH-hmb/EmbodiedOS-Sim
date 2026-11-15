#!/usr/bin/env bash
# 基线启动：在 QEMU 上运行冻结版本的 StarryOS，串口输出落盘。
#
# 用法：
#   bash scripts/run-baseline.sh            # 默认 300 秒后终止
#   bash scripts/run-baseline.sh 600        # 指定超时
#
# 说明：QEMU 是长时间运行的交互式进程，脚本用 timeout 兜底，
#       结束后统一 pkill，保证不残留 qemu 影响下一轮实验。
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT/source/tgoskits"
LOG_DIR="$ROOT/experiments/raw/baseline-run"
ARCH="${ARCH:-riscv64}"
TIMEOUT="${1:-${BOOT_TIMEOUT:-300}}"

export PATH="$HOME/.local/bin:$HOME/toolchains/riscv64-linux-musl-cross/bin:$PATH"

command -v qemu-system-riscv64 >/dev/null 2>&1 || { echo "缺少 qemu-system-riscv64" >&2; exit 1; }
[ -f "$SRC/Cargo.toml" ] || { echo "缺少上游源码树，先运行 scripts/sync-upstream.sh" >&2; exit 1; }

mkdir -p "$LOG_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
LOG="$LOG_DIR/$STAMP.log"

{
  echo "== 基线启动记录 =="
  echo "commit=$(sed -n 's/^commit=//p' "$ROOT/source/UPSTREAM_COMMIT.txt")"
  echo "arch=$ARCH"
  echo "started_at=$STAMP"
  echo "timeout_s=$TIMEOUT"
  echo "qemu=$(qemu-system-riscv64 --version | head -1)"
  echo
} | tee "$LOG"

echo "==> cargo xtask starry qemu --arch $ARCH（最多 $TIMEOUT 秒）"
( cd "$SRC" && timeout "$TIMEOUT" cargo xtask starry qemu --arch "$ARCH" ) >> "$LOG" 2>&1
RC=$?

pkill -f "qemu-system-riscv64" 2>/dev/null

echo "==> 退出码：$RC（124 = 到点被 timeout 终止，属正常）"
echo "==> 完整日志：$LOG"
echo "==> 末尾 30 行："
tail -30 "$LOG"
