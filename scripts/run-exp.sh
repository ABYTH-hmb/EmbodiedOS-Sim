#!/bin/bash
# run-exp.sh（owner: xmj）——固定配置跑 N 次独立 run，产出 manifest/raw/summary 三件套。
#
# 用法: bash scripts/run-exp.sh <test-case-path> [runs]
#   例: bash scripts/run-exp.sh qemu/system/embodied-sched 10
#
# 产出目录: build/exp/<UTC时间戳>-<case名>/
#   manifest.txt   配置与元数据（内核 SHA、feature 状态、时间、机器）
#   raw/run-XX.log 每次独立 run 的原始输出
#   summary.txt    结果汇总（每 run 的 PASS/FAIL/耗时）
#
# 设计约束（方案 §13/§14）：
#   - 每次 run 独立起 QEMU（snapshot=on），不共享状态；
#   - run 顺序固定（种子无关的确定性用例；随机化组序在 P4 对照实验再引入）；
#   - 原始日志一律保留，summary 只做汇总不覆盖原始数据。

set -u
CASE="$1"
RUNS="${2:-10}"
if [ -z "$CASE" ]; then
    echo "usage: $0 <test-case-path> [runs]" >&2
    exit 1
fi

cd "$(dirname "$0")/.." || exit 1
SRC=source/tgoskits
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
CASE_TAG=$(echo "$CASE" | tr '/' '_')
OUT="build/exp/${STAMP}-${CASE_TAG}"
mkdir -p "$OUT/raw"

FEATURES="${FEATURES:-}"
KERNEL_SHA=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
UPSTREAM_SHA=$(cat source/UPSTREAM_COMMIT.txt 2>/dev/null | grep -i commit | head -1 | awk '{print $NF}' || echo unknown)

cat > "$OUT/manifest.txt" << EOF
case: $CASE
runs: $RUNS
feature_state: ${FEATURES:-<default, embodied off>}
kernel_repo_sha: $KERNEL_SHA
upstream_sha: $UPSTREAM_SHA
host: $(uname -sr) / $(nproc) cores
started_utc: $STAMP
qemu: $(qemu-system-riscv64 --version 2>/dev/null | head -1 || echo unknown)
EOF
echo "manifest -> $OUT/manifest.txt"

SUMMARY="$OUT/summary.txt"
echo "run case_pass wall_seconds" > "$SUMMARY"

for i in $(seq -w 1 "$RUNS"); do
    START=$(date +%s)
    LOG="$OUT/raw/run-$i.log"
    bash scripts/run-tests.sh case "$CASE" > "$LOG" 2>&1
    RC=$?
    END=$(date +%s)
    WALL=$((END - START))
    if [ $RC -eq 0 ] && ! grep -qE '^FAIL' "$LOG"; then
        RESULT=PASS
    else
        RESULT=FAIL
    fi
    echo "$i $RESULT $WALL" >> "$SUMMARY"
    echo "run $i: $RESULT (${WALL}s)"
done

PASSES=$(awk '$2=="PASS"' "$SUMMARY" | wc -l)
echo "total_runs $RUNS passes $PASSES fails $((RUNS - PASSES))" >> "$SUMMARY"
echo "summary -> $SUMMARY"
echo "done. analyze with: python3 tools/analyze/analyze.py $OUT"
