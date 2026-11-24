#!/usr/bin/env bash
# 上游星舷基线测试（P0 门禁第二项）。
#
# 用法：
#   bash scripts/run-tests.sh list                # 只列用例（不启动 QEMU）
#   bash scripts/run-tests.sh top                 # 跑 6 个顶层用例（每个约 5~10 分钟，TCG）
#   bash scripts/run-tests.sh case qemu/pid1      # 跑单个用例
#   bash scripts/run-tests.sh innovations         # 分别跑三个创新点的Linux A/B
#   bash scripts/run-tests.sh system [N]          # 跑 system 大组；N 限制前 N 个（默认全跑，数小时）
#
# 产物：build/logs/tests-<时间戳>/{summary.txt, <case>.log}
# 说明：TCG 下单用例启动约 9 分钟；首次跑会重建 test 配置（约 13 分钟），之后有缓存。
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
SRC=$ROOT/source/tgoskits
source "$HOME/.cargo/env" 2>/dev/null || true
export PATH="$HOME/local/bin:$HOME/toolchains/riscv64-linux-musl-cross/bin:/usr/bin:$PATH"
# Keep verified base images and injected case assets between invocations.  The
# xtask default is a disposable multi-GB directory, which makes every single
# case spend several minutes extracting the same archive again.
export AXBUILD_STARRY_ROOTFS_SCOPE_DIR="${AXBUILD_STARRY_ROOTFS_SCOPE_DIR:-$SRC/target/starry-test-rootfs-cache}"

STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT=$ROOT/build/logs/tests-$STAMP
mkdir -p "$OUT"

command -v clang >/dev/null 2>&1 || {
  echo "[FATAL] 缺少 clang：测试用例的 C 子用例与 initramfs 由 clang 交叉编译。" >&2
  echo "        Ubuntu: sudo apt install -y clang   （101 机已装 libclang-14 运行库，缺的只是编译器本体）" >&2
  exit 2
}

run_case() {
  local case=$1
  local name=${case//\//_}
  echo "=== $case  $(date -u +%H:%M:%SZ) ===" | tee -a "$OUT/summary.txt"
  local t0=$SECONDS
  ( cd "$SRC" && timeout 3600 cargo xtask starry test qemu --arch riscv64 -c "$case" ) \
      > "$OUT/$name.log" 2>&1
  local rc=$?
  local dt=$((SECONDS - t0))
  local verdict
  if [ $rc -eq 0 ]; then verdict=PASS
  elif [ $rc -eq 124 ]; then verdict=TIMEOUT
  else verdict=FAIL; fi
  printf '%-8s %-40s rc=%-3s %ss\n' "$verdict" "$case" "$rc" "$dt" | tee -a "$OUT/summary.txt"
  grep -E "_BENCH group=" "$OUT/$name.log" | tee -a "$OUT/summary.txt"
  grep -E "^(PASS|FAIL|SKIP)|result:|failed:" "$OUT/$name.log" | tail -3 | tee -a "$OUT/summary.txt"
}

case "${1:-list}" in
  list)
    ( cd "$SRC" && cargo xtask starry test qemu --arch riscv64 --list ) 2>&1 \
      | tee "$ROOT/build/logs/test-list.log" | tail -20
    echo "用例清单已写入 build/logs/test-list.log" ;;
  top)
    for c in openrc pid1 pid1-exit pid1-exit-thread pid1-fault tty-console-input-burst; do
      run_case "qemu/$c"
    done ;;
  case)
    [ $# -ge 2 ] || { echo "用法: bash scripts/run-tests.sh case qemu/pid1" >&2; exit 2; }
    run_case "$2" ;;
  innovations)
    export FEATURES="${FEATURES:-starry-kernel/embodied}"
    for c in embodied-sched embodied-buffer embodied-accel; do
      run_case "qemu/system/$c"
    done ;;
  system)
    N=${2:-0}
    mapfile -t CASES < <(ls -d "$SRC"/test-suit/starryos/qemu/system/*/ 2>/dev/null | xargs -n1 basename)
    [ "$N" -gt 0 ] && CASES=("${CASES[@]:0:$N}")
    echo "system 子用例数: ${#CASES[@]}" | tee -a "$OUT/summary.txt"
    for c in "${CASES[@]}"; do run_case "qemu/system/$c"; done ;;
  *)
    sed -n '3,12p' "$0"; exit 2 ;;
esac

echo "汇总: $OUT/summary.txt" | tee -a "$OUT/summary.txt"
