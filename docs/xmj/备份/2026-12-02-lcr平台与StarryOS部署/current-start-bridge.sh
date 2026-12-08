#!/usr/bin/env bash
# start-bridge.sh — serve_control 桥接守护入口（systemd 调用）
# 前置：Semantic Server 存活 + 场景 running + 设备在线；然后拉起桥接（含 QEMU guest）
set -uo pipefail
export PATH="$HOME/.cargo/bin:$HOME/toolchains/riscv64-linux-musl-cross/bin:$PATH"
B=http://127.0.0.1:8034/api/v1
ROBOT=r1_pro_tote_gripper-1

api() { curl -s -m "$1" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" "${@:2}"; }

# 1. Server 就绪
for i in $(seq 1 40); do curl -sf -m 3 $B/system/healthz >/dev/null 2>&1 && break; sleep 3; done
curl -sf -m 3 $B/system/healthz >/dev/null || { echo "[start-bridge] Server 未就绪"; exit 1; }

TOKEN=$(curl -s -m 10 -X POST $B/auth/login -H "Content-Type: application/json" \
  -d "{\"username\":\"admin\",\"password\":\"$(python3 -c 'import json;print(json.load(open("/home/xmj18/.local/share/semantic/configs/secrets.json"))["SEMANTIC_ADMIN_PASSWORD"])')\"}" \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')

# 2. 设备在线（embodied-robot 负责场景+设备；此处只等待）
for i in $(seq 1 60); do
  ST=$(api 8 "$B/devices" | python3 -c "import sys,json;ds=json.load(sys.stdin)['devices'];print(next((d['status'] for d in ds if d.get('robot_id')=='$ROBOT'),''))" 2>/dev/null)
  [[ $ST == idle || $ST == busy ]] && break
  sleep 5
done
[[ $ST == idle || $ST == busy ]] || { echo "[start-bridge] 设备未上线(状态=$ST)"; exit 1; }
echo "[start-bridge] 设备 $ST，启动桥接"

# 3. 复用通过校验的 prepared guest。源码变更后使用完整测试入口。
cd "$HOME/EmbodiedOS/lcr-bridge"
guest_mode=test
if PYTHONPATH=tools/bridge python3 -c 'from prepared_guest import load, DEFAULT_MANIFEST; load(DEFAULT_MANIFEST)' >/dev/null 2>&1; then
  guest_mode=prepared
else
  rm -f source/tgoskits/test-suit/starryos/embodied-bridge/qemu-riscv64.toml
fi
run="build/starry-control/session-$(date +%Y%m%d-%H%M%S)"
exec env CARGO_PROFILE_RELEASE_LTO=false CARGO_BUILD_JOBS=1   python3 -u tools/bridge/serve_control.py   --guest-mode "$guest_mode"   --api http://127.0.0.1:3000/api/v1   --camera-origin http://127.0.0.1:8036   --out "$run"
