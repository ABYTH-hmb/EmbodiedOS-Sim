#!/usr/bin/env bash
# robot.sh — R1 Pro 遥控器（平台正式 Robot Command API，Studio 三维画面同步可见）
# 用法: robot.sh {fwd|back|left|right|hold|state} [米或度]
set -uo pipefail
H=~/EmbodiedOS/robot-helper.py
IDS_FILE=~/EmbodiedOS/secrets/release-ids.txt
PW=$(python3 -c 'import json;print(json.load(open("/home/xmj18/.local/share/semantic/configs/secrets.json"))["SEMANTIC_ADMIN_PASSWORD"])')
B=http://127.0.0.1:8034/api/v1
ROBOT=r1_pro_tote_gripper-1
TOKEN=""

api() { # api <timeout秒> METHOD PATH [DATA]
  local T=$1 M=$2 P=$3 D=${4:-}
  if [[ -n $D ]]; then
    curl -s -m "$T" -X "$M" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" "$B$P" -d "$D"
  else
    curl -s -m "$T" -X "$M" -H "Authorization: Bearer $TOKEN" "$B$P"
  fi
}
TOKEN=$(curl -s -m 5 -X POST $B/auth/login -H "Content-Type: application/json" \
  -d "{\"username\":\"admin\",\"password\":\"$PW\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')

PROJ=""; INST=""; ST=""
[[ -f $IDS_FILE ]] && source "$IDS_FILE"
if [[ -z $PROJ ]]; then
  PROJ=$(api 8 GET /projects | python3 -c 'import sys,json;ps=[p for p in json.load(sys.stdin)["projects"] if not p.get("archived_at")];print(ps[0]["id"] if ps else "")' 2>/dev/null)
  [[ -n $PROJ ]] && printf 'PROJ=%s\nINST=\n' "$PROJ" > "$IDS_FILE"
fi
if [[ -z $INST && -n $PROJ ]]; then
  # 从 snapshot 认领当前活动实例（重启/ID丢失后场景往往还在跑）
  INST=$(api 8 GET "/projects/$PROJ/simulation/snapshot" \
    | python3 -c 'import sys,json;i=json.load(sys.stdin)["simulation"].get("instance");print(i["instance_id"] if i and i.get("state")=="running" else "")' 2>/dev/null)
  [[ -n $INST ]] && printf 'PROJ=%s\nINST=%s\n' "$PROJ" "$INST" > "$IDS_FILE" && echo "[场景] 认领活动实例 $INST"
fi
if [[ -n $INST ]]; then
  ST=$(api 8 GET "/projects/$PROJ/simulation/instances/$INST" | python3 $H istate 2>/dev/null || echo "")
fi
if [[ $ST != running ]]; then
  echo "[场景] 恢复中..."
  [[ -n $INST ]] && api 30 POST "/projects/$PROJ/simulation/runtime/release" '{}' >/dev/null 2>&1
  sleep 2
  RESP=$(api 180 POST "/projects/$PROJ/simulation/scenes/palletizing_depalletizing_tote_v1/instances" \
    "{\"request_id\":\"robot-sh-$(date +%s)\",\"layout\":\"layout_smoke\",\"seed\":7,\"headless\":true,\"render_backend\":\"egl\"}")
  INST=$(echo "$RESP" | python3 $H iid 2>/dev/null || echo "")
  for i in $(seq 1 20); do
    sleep 3
    ST=$(api 8 GET "/projects/$PROJ/simulation/instances/$INST" | python3 $H istate 2>/dev/null)
    [[ $ST == running ]] && break
  done
  printf 'PROJ=%s\nINST=%s\n' "$PROJ" "$INST" > "$IDS_FILE"
fi
[[ $ST == running ]] || { echo "场景未运行，稍后再试"; exit 1; }
echo "[场景] running"

pose() { api 8 GET "/projects/$PROJ/simulation/instances/$INST/robots/$ROBOT/state" | python3 $H pose; }
CMD=${1:-state}; ARG=${2:-1}

if [[ $CMD == state ]]; then
  echo "[位姿] $(pose | awk '{printf "x=%.0fmm y=%.0fmm yaw=%.1f°", $1*1000, $2*1000, $3*57.2958}')"
  exit 0
fi
if [[ $CMD == hold ]]; then
  api 10 POST "/projects/$PROJ/simulation/instances/$INST/robots/$ROBOT/hold" '{"scene_generation":1}' >/dev/null
  echo "[HOLD] 机器人已保持"
  exit 0
fi

read -r X Y YAW <<< "$(pose)"
CMDJSON=$(python3 $H mkcmd "$CMD" "$ARG" "$X" "$Y" "$YAW")
DUR=$(echo "$CMDJSON" | python3 $H dur)
echo "[发送] $CMD $ARG （预计 ${DUR}s，Studio 三维画面可实时观看）"
api 20 POST "/projects/$PROJ/simulation/instances/$INST/robots/$ROBOT/commands" "$CMDJSON" >/dev/null
CID=$(echo "$CMDJSON" | python3 $H cid)
for i in $(seq 1 80); do
  sleep 3
  ST=$(api 8 GET "/projects/$PROJ/simulation/instances/$INST/robots/$ROBOT/commands/$CID" | python3 $H status 2>/dev/null)
  case $ST in succeeded) break;; failed|cancelled|rejected) echo "[失败] $ST"; exit 1;; esac
done
read -r NX NY NYAW <<< "$(pose)"
python3 $H delta "$X" "$Y" "$YAW" "$NX" "$NY" "$NYAW"
echo "[结果] $ST"
