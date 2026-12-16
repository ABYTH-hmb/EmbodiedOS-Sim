#!/usr/bin/env bash
set -euo pipefail
cd /home/oslab/core_race/EmbodiedOS-Sim
SERIAL=build/guest/run/serial.log
echo "=== Waiting for Guest robot skill publication (up to 180s) ==="
for i in $(seq 1 90); do
  if grep -q "Guest robot skill ready: semantic-navigation" "$SERIAL" 2>/dev/null || grep -q "Guest Robot Skill registration incomplete" "$SERIAL" 2>/dev/null; then
    break
  fi
  sleep 2
done
ps aux | grep qemu-system-x86_64 | grep -v grep || { echo "QEMU_NOT_RUNNING"; cat build/guest/run/loader.log 2>&1 || true; exit 1; }
/usr/bin/python3 build/ensure_skills.py

echo "=== Running Exp-A (D2-Opt1, SMP=1) ==="
/usr/bin/python3 scripts/bench/exp_a_latency.py \
  --target starry \
  --stage-tag D2-Opt1 \
  --studio-url http://127.0.0.1:3000 \
  --runtime-url http://127.0.0.1:8036 \
  --password-file build/guest/admin-password \
  --iters 3 \
  --s2-iters 2 \
  --load both
