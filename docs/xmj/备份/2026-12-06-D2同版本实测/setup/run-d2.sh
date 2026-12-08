#!/usr/bin/env bash
set -euo pipefail
root=$HOME/EmbodiedOS/d2-matched-20261206
archive='/mnt/e/EmbodiedOS/华东/备份/2026-12-06-D2同版本实测'
os=$1
label=$2
case "$os" in
 linux) port=13000; secret=$root/linux/configs/secrets.json ;;
 starry) port=13003; secret=$root/g-live/admin-password ;;
 *) exit 2;;
esac
base="$root/bench/build/bench/$label"
target="$archive/$os/$label"
mkdir -p "$base" "$target"
cd "$root/bench"
export PYTHONDONTWRITEBYTECODE=1
common_args=(--target "$os" --stage-tag "$label" --studio-url "http://127.0.0.1:$port" --runtime-url http://127.0.0.1:18037 --password-file "$secret")
date --iso-8601=seconds > "$target/start-time.txt"
case_start() {
 local case_id=$1 file=$2; shift 2
 local rc=0
 local -a python_entry=(python3)
 if [[ $label == D2-recovery-* ]]; then python_entry+=("$root/run/d2-ready-window.py"); fi
 timeout 18m "${python_entry[@]}" "scripts/bench/$file" "${common_args[@]}" "$@" > "$target/$case_id.log" 2>&1 || rc=$?
 printf '%s %s %s\n' "$(date --iso-8601=seconds)" "$case_id" "$rc" | tee -a "$target/status.txt"
 if [[ -d "$base/$case_id" ]]; then cp -a "$base/$case_id" "$target/"; fi
}
shift 2
for case_id in "${@:-all}"; do
 case "$case_id" in
  all)
   case_start exp_a exp_a_latency.py --iters 5 --s2-iters 2 --load both
   case_start exp_b exp_b_pick_place.py --rounds 1 --load both
   case_start exp_c exp_c_vision_aoi.py --iters 5 --stall-trials 2 --gate-mode both
   case_start exp_d exp_d_mixed_concurrency.py --mode platform --via pilot --iters 5 --load both
   case_start exp_e exp_e_control_smoothness.py --rounds 1 --load both
   case_start exp_f exp_f_safety_fault.py
   ;;
  exp_a) case_start exp_a exp_a_latency.py --iters 5 --s2-iters 2 --load both ;;
  exp_b) case_start exp_b exp_b_pick_place.py --rounds 1 --load both ;;
  exp_c) case_start exp_c exp_c_vision_aoi.py --iters 5 --stall-trials 2 --gate-mode both ;;
  exp_d) case_start exp_d exp_d_mixed_concurrency.py --mode platform --via pilot --iters 5 --load both ;;
  exp_e) case_start exp_e exp_e_control_smoothness.py --rounds 1 --load both ;;
  exp_f) case_start exp_f exp_f_safety_fault.py ;;
  *) exit 2 ;;
 esac
done
python3 scripts/bench/analyze_results.py --dir "$base" --out-dir "$base/report" > "$target/analyze.log" 2>&1
cp -a "$base/report" "$target/"
date --iso-8601=seconds > "$target/end-time.txt"
