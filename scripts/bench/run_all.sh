#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-/usr/bin/python3}"

TARGET="linux"
STAGE_TAG=""
STUDIO_URL="${EMBODIED_STUDIO_URL:-http://127.0.0.1:3000}"
RUNTIME_URL="${EMBODIED_RUNTIME_URL:-http://127.0.0.1:8036}"
PASSWORD_FILE="${SEMANTIC_PASSWORD_FILE:-/home/oslab/.local/share/semantic/configs/secrets.json}"
ONLY=""
SKIP_KERNEL=0
ITERS=5
S2_ITERS=2
ROUNDS=1

usage() {
  cat <<'EOF'
Usage: bash scripts/bench/run_all.sh [options]

Options:
  --target <linux|starry>     Target platform under test (default: linux)
  --stage-tag <tag>           Stage directory tag (e.g. L0, D2-Fair, D2-Opt1, D2-Opt2)
  --studio-url <url>          Studio / Semantic HTTP origin (default: http://127.0.0.1:3000)
  --runtime-url <url>         MuJoCo Runtime HTTP origin (default: http://127.0.0.1:8036)
  --password-file <path>      Admin password JSON or plaintext file
  --only <list>               Comma-separated subset: exp_a,exp_b,exp_c,exp_d,exp_e,exp_f
  --skip-kernel               Skip StarryOS QEMU kernel mode in Exp-D
  --iters <N>                 Exp-A/C/D ability iterations (default: 5)
  --s2-iters <N>              Exp-A S2 navigation iterations (default: 2)
  --rounds <N>                Exp-B Pick-and-Place rounds per load (default: 1)
  -h, --help                  Show this help message
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="$2"; shift 2 ;;
    --stage-tag) STAGE_TAG="$2"; shift 2 ;;
    --studio-url) STUDIO_URL="$2"; shift 2 ;;
    --runtime-url) RUNTIME_URL="$2"; shift 2 ;;
    --password-file) PASSWORD_FILE="$2"; shift 2 ;;
    --only) ONLY="$2"; shift 2 ;;
    --skip-kernel) SKIP_KERNEL=1; shift ;;
    --iters) ITERS="$2"; shift 2 ;;
    --s2-iters) S2_ITERS="$2"; shift 2 ;;
    --rounds) ROUNDS="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage; exit 2 ;;
  esac
done

TAG="${STAGE_TAG:-$TARGET}"
OUT_BASE="$REPO_ROOT/build/bench/$TAG"

should_run() {
  local name="$1"
  [ -z "$ONLY" ] && return 0
  echo ",$ONLY," | grep -q ",$name,"
}

COMMON_ARGS=(
  --target "$TARGET"
  --stage-tag "$TAG"
  --studio-url "$STUDIO_URL"
  --runtime-url "$RUNTIME_URL"
  --password-file "$PASSWORD_FILE"
)

echo "=== D2 Benchmark Suite | target=$TARGET stage=$TAG studio=$STUDIO_URL ==="

if should_run exp_a; then
  "$PYTHON_BIN" "$SCRIPT_DIR/exp_a_latency.py" "${COMMON_ARGS[@]}" --iters "$ITERS" --s2-iters "$S2_ITERS" --load both
fi
if should_run exp_b; then
  "$PYTHON_BIN" "$SCRIPT_DIR/exp_b_pick_place.py" "${COMMON_ARGS[@]}" --rounds "$ROUNDS" --load both
fi
if should_run exp_c; then
  GATE_MODE="both"
  [ "$TARGET" = "starry" ] && GATE_MODE="all"
  "$PYTHON_BIN" "$SCRIPT_DIR/exp_c_vision_aoi.py" "${COMMON_ARGS[@]}" --iters "$ITERS" --gate-mode "$GATE_MODE"
fi
if should_run exp_d; then
  D_MODE="platform"
  D_VIA="direct"
  if [ "$TARGET" = "starry" ]; then
    D_VIA="pilot"
    if [ "$SKIP_KERNEL" -eq 0 ]; then
      D_MODE="all"
    fi
  fi
  "$PYTHON_BIN" "$SCRIPT_DIR/exp_d_mixed_concurrency.py" "${COMMON_ARGS[@]}" --mode "$D_MODE" --via "$D_VIA" --iters "$ITERS" --load both
fi
if should_run exp_e; then
  "$PYTHON_BIN" "$SCRIPT_DIR/exp_e_control_smoothness.py" "${COMMON_ARGS[@]}" --rounds "$ROUNDS" --load both
fi
if should_run exp_f; then
  "$PYTHON_BIN" "$SCRIPT_DIR/exp_f_safety_fault.py" "${COMMON_ARGS[@]}"
fi

"$PYTHON_BIN" "$SCRIPT_DIR/analyze_results.py" --dir "$OUT_BASE" --out-dir "$OUT_BASE/report"
echo "=== Completed. Summary written to $OUT_BASE/report/summary.md ==="
