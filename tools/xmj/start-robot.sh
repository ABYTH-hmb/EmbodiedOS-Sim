#!/usr/bin/env bash
# start-robot.sh — R1 Pro 机器人实例守护入口（systemd 调用）
# 流程：确保场景 runtime 存活 → 全新注册并启动实例（确定性路径）
set -uo pipefail
BIN=/home/xmj18/.local/share/semantic/current/robot-bundles/r1pro-mujoco-0.5.0-dev/bin/semantic-robot-instance
DATA=/home/xmj18/EmbodiedOS/pilot-data
CFG=/home/xmj18/EmbodiedOS/robot-deployment.yaml
IDS=/home/xmj18/EmbodiedOS/secrets/release-ids.txt
B=http://127.0.0.1:8034/api/v1
export SEMANTIC_STARRY_CONTROL=1

api() { curl -s -m "$1" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" "${@:2}"; }
TOKEN=$(curl -s -m 10 -X POST $B/auth/login -H "Content-Type: application/json" \
  -d "{\"username\":\"admin\",\"password\":\"$(python3 -c 'import json;print(json.load(open("/home/xmj18/.local/share/semantic/configs/secrets.json"))["SEMANTIC_ADMIN_PASSWORD"])')\"}" \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])' 2>/dev/null || echo "")

# ---- 1. 确保 Semantic Server 活着 ----
for i in $(seq 1 30); do
  curl -sf -m 3 $B/system/healthz >/dev/null 2>&1 && break
  sleep 3
done
curl -sf -m 3 $B/system/healthz >/dev/null || { echo "[start-robot] Semantic Server 未就绪，退出待重试"; exit 1; }

# ---- 2. 确保 Project / 场景 runtime 存活 ----
PROJ=$(grep '^PROJ=' $IDS 2>/dev/null | cut -d= -f2)
[[ -z $PROJ ]] && PROJ=$(api 8 $B/projects | python3 -c 'import sys,json;ps=json.load(sys.stdin)["projects"];print(ps[0]["id"] if ps else "")' 2>/dev/null)
[[ -z $PROJ ]] && { echo "[start-robot] 无 Project"; exit 1; }
printf 'PROJ=%s\nINST=\n' "$PROJ" > $IDS

SCENE_OK=0
if curl -sf -m 3 http://127.0.0.1:8036/healthz >/dev/null 2>&1; then
  INST=$(api 8 "$B/projects/$PROJ/simulation/snapshot" | python3 -c 'import sys,json;i=json.load(sys.stdin)["simulation"].get("instance");print(i["instance_id"] if i and i.get("state")=="running" else "")' 2>/dev/null)
  [[ -n $INST ]] && SCENE_OK=1
fi
if [[ $SCENE_OK != 1 ]]; then
  echo "[start-robot] 场景不在运行，恢复…"
  api 30 -X POST "$B/projects/$PROJ/simulation/runtime/recover-interrupted" -d '{}' >/dev/null 2>&1
  sleep 3
  RESP=$(api 180 -X POST "$B/projects/$PROJ/simulation/scenes/palletizing_depalletizing_tote_v1/instances" \
    -d "{\"request_id\":\"start-robot-$(date +%s)\",\"layout\":\"layout_smoke\",\"seed\":7,\"headless\":true,\"render_backend\":\"egl\"}")
  INST=$(echo "$RESP" | python3 -c 'import sys,json;print(json.load(sys.stdin)["instance"]["instance_id"])' 2>/dev/null)
  for i in $(seq 1 30); do
    sleep 3
    ST=$(api 8 "$B/projects/$PROJ/simulation/instances/$INST" | python3 -c 'import sys,json;print(json.load(sys.stdin)["instance"]["state"])' 2>/dev/null)
    [[ $ST == running ]] && curl -sf -m 3 http://127.0.0.1:8036/healthz >/dev/null 2>&1 && { SCENE_OK=1; break; }
  done
fi
[[ $SCENE_OK == 1 ]] || { echo "[start-robot] 场景恢复失败"; exit 1; }
printf 'PROJ=%s\nINST=%s\n' "$PROJ" "$INST" > $IDS
echo "[start-robot] 场景 running ($INST)"

# ---- 3. 全新注册并启动实例 ----
rm -rf "$DATA"
CODE=$(api 10 -X POST $B/pilot-enrollments -d '{}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["enrollment"]["code"])' 2>/dev/null)
[[ -z $CODE ]] && { echo "[start-robot] 注册码获取失败"; exit 1; }
echo "[start-robot] join_code=$CODE"
exec "$BIN" start -join-code "$CODE" \
  -server-http http://127.0.0.1:8034 \
  -server-ws ws://127.0.0.1:8035/ws/pilot \
  -config "$CFG" -data-dir "$DATA"
