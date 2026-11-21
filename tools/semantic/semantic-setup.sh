#!/usr/bin/env bash
# semantic-setup.sh — Semantic 部署/登录/Project 配置自动化（owner: xmj，GUIDE §4.1/§5.2/§5.3）
#
# 用法（在仓库根目录执行）:
#   bash tools/semantic/semantic-setup.sh           # 全流程：构建→init→启动→健康检查→登录→建 Project→探测
#   bash tools/semantic/semantic-setup.sh status    # 健康检查/登录/状态探测，不启动服务
#   bash tools/semantic/semantic-setup.sh connect   # 平台连接：注册 runtime→激活场景目录→起场景实例→补齐四 ID
#                                                   # （依赖 ~/EmbodiedOS/mujoco-runtime 与 mujoco-asset，可用
#                                                   #  MUJOCO_RT_DIR / MUJOCO_ASSET_DIR 覆盖路径）
#
# 秘密与产物位置（全部不入库）:
#   platform/semantic/.env                 # SEMANTIC_ADMIN_PASSWORD（首次自动生成；被根与 vendor 两级 .gitignore 忽略）
#   platform/semantic/.output/semantic.token  # 登录 token（.output/ 已忽略）
#   tools/bridge/config.yaml               # project_id 等四个 ID（GUIDE §5.3；仓库只提交 config.example.yaml）
#
# 依赖: go 1.23+、curl、python3、jq 或 python3（用 python3 解析 JSON）
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
SEM_DIR="$ROOT/platform/semantic"
ENV_FILE="$SEM_DIR/.env"
TOKEN_FILE="$SEM_DIR/.output/semantic.token"
BRIDGE_CFG="$ROOT/tools/bridge/config.yaml"
BASE=${SEMANTIC_BASE:-http://127.0.0.1:8080}
PROJECT_NAME=${SEMANTIC_PROJECT:-embodied-baseline}
MODE=${1:-setup}

log() { printf '[semantic-setup] %s\n' "$*" >&2; }   # stderr：避免被命令替换捕获
die() { printf '[semantic-setup] 错误: %s\n' "$*" >&2; exit 1; }

jget() { python3 -c "import sys,json;d=json.load(sys.stdin);print(d$1)" 2>/dev/null; }

# ---------- 1. 秘密管理 ----------
ensure_env() {
  if [[ ! -f $ENV_FILE ]]; then
    PW="EmbOS-$(tr -dc a-z0-9 </dev/urandom | head -c 16)"
    printf 'SEMANTIC_ADMIN_PASSWORD=%s\nSEMANTIC_USER=admin\n' "$PW" > "$ENV_FILE"
    chmod 600 "$ENV_FILE"
    log "已生成管理员密码 → $ENV_FILE（该文件被 gitignore，绝不入库）"
  fi
  # shellcheck disable=SC1090
  set -a; . "$ENV_FILE"; set +a
}

# ---------- 2. 构建与启动 ----------
build_and_init() {
  command -v go >/dev/null || die "需要 go 1.23+（WSL: sudo apt install golang-1.23 && sudo ln -sf /usr/lib/go-1.23/bin/go /usr/local/bin/go）"
  cd "$SEM_DIR"
  log "make build（首次需下载依赖，已默认走 goproxy.cn）"
  go env -w GOPROXY=https://goproxy.cn,direct
  make build >/dev/null
  log "make init（写入 .output/configs/semantic-server.yaml）"
  make init >/dev/null
  cd "$ROOT"
}

start_server() {
  if curl -sf -m 3 "$BASE/api/v1/system/healthz" >/dev/null 2>&1; then
    log "服务已在运行，跳过启动"; return
  fi
  log "后台启动 semantic-server（日志: /tmp/semantic-server.log）"
  ( cd "$SEM_DIR" && set -a && . "$ENV_FILE" && set +a && \
    nohup make run >/tmp/semantic-server.log 2>&1 & )
  for i in $(seq 1 20); do
    sleep 1
    curl -sf -m 2 "$BASE/api/v1/system/healthz" >/dev/null 2>&1 && { log "健康检查通过（${i}s）"; return; }
  done
  die "服务 20 秒内未就绪，查看 /tmp/semantic-server.log"
}

# ---------- 3. 登录 ----------
login() {
  local resp
  resp=$(curl -sf -m 5 -X POST "$BASE/api/v1/auth/login" \
    -H "Content-Type: application/json" \
    -d "{\"username\":\"$SEMANTIC_USER\",\"password\":\"$SEMANTIC_ADMIN_PASSWORD\"}") \
    || die "登录失败（检查 $ENV_FILE 中密码是否与首次建库时一致；不一致则删除 $SEM_DIR/.output/data/semantic.db 后重跑）"
  TOKEN=$(printf '%s' "$resp" | jget "['token']") || die "token 解析失败: $resp"
  mkdir -p "$SEM_DIR/.output"
  printf '%s' "$TOKEN" > "$TOKEN_FILE"; chmod 600 "$TOKEN_FILE"
  log "登录成功，token → $TOKEN_FILE（有效期至 $(printf '%s' "$resp" | jget "['expires_at']")）"
}

# ---------- 4. Project（幂等：重名即复用） ----------
ensure_project() {
  local list existing pid
  list=$(curl -sf -m 5 "$BASE/api/v1/projects" -H "Authorization: Bearer $TOKEN")
  existing=$(printf '%s' "$list" | python3 -c "
import sys,json
for p in json.load(sys.stdin)['projects']:
    if p['name']=='$PROJECT_NAME': print(p['id']); break")
  if [[ -n $existing ]]; then
    pid=$existing; log "Project '$PROJECT_NAME' 已存在，复用: $pid"
  else
    pid=$(curl -sf -m 5 -X POST "$BASE/api/v1/projects" \
      -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
      -d "{\"name\":\"$PROJECT_NAME\"}" | jget "['project']['id']") || die "Project 创建失败"
    log "Project 已创建: $pid"
  fi
  echo "$pid"
}

# ---------- 5. 状态探测（scene/runtime 是 lcr 的 plugin-mujoco 部分） ----------
probe() {
  log "--- scene-catalog: $(curl -s -m 5 "$BASE/api/v1/simulation/scene-catalog" -H "Authorization: Bearer $TOKEN" | head -c 120)"
  log "--- runtime-installations: $(curl -s -m 5 "$BASE/api/v1/simulation/runtime-installations" -H "Authorization: Bearer $TOKEN" | head -c 120)"
}

# ---------- 6. 平台连接（connect 模式：注册 runtime + 激活场景目录 + 起实例） ----------
MUJOCO_RT_DIR=${MUJOCO_RT_DIR:-$HOME/EmbodiedOS/mujoco-runtime}
MUJOCO_ASSET_DIR=${MUJOCO_ASSET_DIR:-$HOME/EmbodiedOS/mujoco-asset}
SCENE_KEY=${SEMANTIC_SCENE_KEY:-palletizing_depalletizing_tote_v1}
LAYOUT=${SEMANTIC_SCENE_LAYOUT:-layout_smoke}
SEED=${SEMANTIC_SCENE_SEED:-7}

ensure_plugin() {
  if curl -sf -m 3 http://127.0.0.1:8090/healthz >/dev/null 2>&1; then
    log "plugin-mujoco 已在 8090 运行"
    return 0
  fi
  if [[ ! -d $MUJOCO_RT_DIR || ! -d $MUJOCO_ASSET_DIR ]]; then
    log "警告: plugin 未运行且缺少 $MUJOCO_RT_DIR 或 $MUJOCO_ASSET_DIR（lcr 部署项），只做注册不开场景"
    return 1
  fi
  log "启动 plugin-mujoco（asset_root=$MUJOCO_ASSET_DIR）"
  ( cd "$MUJOCO_RT_DIR" && set -a && . "$HOME/.local/bin/env" 2>/dev/null; set +a; \
    nohup env MUJOCO_ASSET_ROOT="$MUJOCO_ASSET_DIR" PLUGIN_MUJOCO_PORT=8090 \
    uv run --frozen plugin-mujoco >/tmp/plugin-mujoco.log 2>&1 & )
  for i in $(seq 1 15); do
    sleep 1
    curl -sf -m 2 http://127.0.0.1:8090/healthz >/dev/null 2>&1 && { log "plugin 就绪（${i}s）"; return 0; }
  done
  log "警告: plugin 15s 未就绪（看 /tmp/plugin-mujoco.log），继续只做注册"
  return 1
}

activate_platform() {
  local SEM_OUT="$SEM_DIR/.output"
  # 场景目录（yaml + authoring 模板必须一起）
  mkdir -p "$SEM_OUT/content/scene-catalogs"
  cp -r "$SEM_DIR/configs/scenes.d/." "$SEM_OUT/content/scene-catalogs/" 2>/dev/null || true
  # runtime 注册
  mkdir -p "$SEM_OUT/runtimes.d"
  cat > "$SEM_OUT/runtimes.d/native-mujoco.yaml" <<EOF
schema_version: 1
installation_id: local-native-mujoco
development: true
profile:
  runtime_profile_id: native-mujoco
  name: Native MuJoCo
  engine: mujoco
  loader: native
  api_version: v1
  scene_kinds: [scene_document, asset_scene]
  capabilities:
    editable_scene: true
    native_evaluator: false
    viewer: true
    viewer_camera_modes: [free, fixed]
    scene_step: true
    scene_reset: true
    robot_models: [r1_pro_chassis]
    sensor_kinds: [rgb, depth, contact, holding, robot_state]
launch_mode: uv
endpoint: http://127.0.0.1:8090
workdir: $MUJOCO_RT_DIR
command: [uv, run, --frozen, plugin-mujoco]
asset_data_mounts:
  - kind: assets
    source: $MUJOCO_ASSET_DIR
    target: /assets
    read_only: true
hardware_requirements:
  cpu: x86_64
enabled: true
installed_version: 0.4.0-dev
EOF
  if curl -s -m 5 "$BASE/api/v1/simulation/runtime-installations" -H "Authorization: Bearer $TOKEN" \
      | grep -q local-native-mujoco; then
    log "runtime local-native-mujoco 已注册，跳过 reload（活动场景期间 reload 会被拒绝）"
  else
    log "reload runtime 安装: $(curl -s -m 15 -X POST "$BASE/api/v1/simulation/runtime-installations/reload" -H "Authorization: Bearer $TOKEN" | head -c 100)"
  fi
  log "设置 runtime preference: $(curl -s -m 15 -X PUT "$BASE/api/v1/projects/$PID/simulation/runtime-preference" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"runtime_profile_id":"native-mujoco","preferred_runtime_installation_id":"local-native-mujoco"}' -o /dev/null -w '%{http_code}')"
}

ensure_instance() {
  # 复用 config.yaml 里已 running 的实例；Semantic 记录必须与 plugin 实际活动实例一致
  # （WSL 重启等硬关机后 Semantic 会留下陈旧的 running 记录，plugin 侧已清空）
  local OLD_INST PLUGIN_ACTIVE
  OLD_INST=$(grep '^instance_id:' "$BRIDGE_CFG" 2>/dev/null | cut -d'"' -f2)
  if [[ -n $OLD_INST && $OLD_INST != "" ]]; then
    local ST
    ST=$(curl -s -m 5 "$BASE/api/v1/projects/$PID/simulation/instances/$OLD_INST" -H "Authorization: Bearer $TOKEN" \
      | python3 -c 'import sys,json;print(json.load(sys.stdin)["instance"]["state"])' 2>/dev/null || echo "")
    PLUGIN_ACTIVE=$(curl -s -m 3 http://127.0.0.1:8090/api/v1/runtime \
      | python3 -c 'import sys,json;print(json.load(sys.stdin).get("active_instance_id") or "")' 2>/dev/null || echo "")
    if [[ $ST == running && $PLUGIN_ACTIVE == "$OLD_INST" ]]; then
      log "实例已在运行且 plugin 一致，复用: $OLD_INST"
      echo "$OLD_INST"; return 0
    fi
    [[ -n $ST ]] && log "旧实例不可复用（Semantic=$ST plugin_active=${PLUGIN_ACTIVE:-无}），走恢复流程"
  fi
  local RESP INST
  RESP=$(curl -s -m 150 -X POST "$BASE/api/v1/projects/$PID/simulation/scenes/$SCENE_KEY/instances" \
    -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
    -d "{\"request_id\":\"setup-$(date +%s)\",\"runtime_installation_id\":\"local-native-mujoco\",\"layout\":\"$LAYOUT\",\"seed\":$SEED,\"headless\":true,\"render_backend\":\"egl\"}")
  INST=$(printf '%s' "$RESP" | python3 -c 'import sys,json;print(json.load(sys.stdin)["instance"]["instance_id"])' 2>/dev/null)
  if [[ -z $INST ]]; then
    # 重启后 Semantic 可能残留"活动场景"锁：先恢复中断场景再试一次
    log "启动受阻（$(printf '%s' "$RESP" | head -c 120)），尝试 recover-interrupted 后重试"
    curl -s -m 30 -X POST "$BASE/api/v1/projects/$PID/simulation/runtime/recover-interrupted" \
      -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{}' >/dev/null || true
    sleep 2
    RESP=$(curl -s -m 150 -X POST "$BASE/api/v1/projects/$PID/simulation/scenes/$SCENE_KEY/instances" \
      -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
      -d "{\"request_id\":\"setup-$(date +%s)\",\"runtime_installation_id\":\"local-native-mujoco\",\"layout\":\"$LAYOUT\",\"seed\":$SEED,\"headless\":true,\"render_backend\":\"egl\"}")
    INST=$(printf '%s' "$RESP" | python3 -c 'import sys,json;print(json.load(sys.stdin)["instance"]["instance_id"])' 2>/dev/null)
  fi
  if [[ -z $INST ]]; then
    log "场景启动失败: $(printf '%s' "$RESP" | head -c 200)"
    echo ""; return 1
  fi
  for i in $(seq 1 24); do
    sleep 5
    ST=$(curl -s -m 5 "$BASE/api/v1/projects/$PID/simulation/instances/$INST" -H "Authorization: Bearer $TOKEN" \
      | python3 -c 'import sys,json;print(json.load(sys.stdin)["instance"]["state"])' 2>/dev/null || echo "")
    [[ $ST == running ]] && { log "实例 running: $INST"; echo "$INST"; return 0; }
    [[ $ST == failed || $ST == error ]] && { log "实例失败(state=$ST)"; echo ""; return 1; }
  done
  log "实例 120s 未 running（state=$ST）"; echo ""; return 1
}

# ---------- 主流程 ----------
ensure_env
case $MODE in
  setup)   build_and_init; start_server ;;
  status)  start_server ;;
  connect) start_server ;;
  *) die "未知模式: $MODE（可用: setup / status / connect）" ;;
esac
login
PID=$(ensure_project)

INST_ID=""; ROBOT_ID=""; GEN=0
if [[ $MODE == connect ]]; then
  PLUGIN_OK=0
  ensure_plugin && PLUGIN_OK=1
  activate_platform
  if (( PLUGIN_OK )); then
    INST_ID=$(ensure_instance)
    if [[ -n $INST_ID ]]; then
      ROBOT_ID=$(curl -sf -m 5 "$BASE/api/v1/projects/$PID/simulation/instances/$INST_ID/robots" \
        -H "Authorization: Bearer $TOKEN" \
        | python3 -c 'import sys,json;print(json.load(sys.stdin)["robots"][0]["robot_id"])' 2>/dev/null || echo "")
      GEN=$(curl -sf -m 5 "$BASE/api/v1/projects/$PID/simulation/instances/$INST_ID/robots/$ROBOT_ID/state" \
        -H "Authorization: Bearer $TOKEN" \
        | python3 -c 'import sys,json;print(json.load(sys.stdin)["state"]["generation"])' 2>/dev/null || echo 0)
    fi
  fi
fi
probe

# 写本地 bridge 配置（真实文件不入库；模板是 tools/bridge/config.example.yaml）
cat > "$BRIDGE_CFG" <<EOF
# 由 tools/semantic/semantic-setup.sh 生成（本地文件，不入库）
# 字段含义见 tools/bridge/config.example.yaml
project_id: "$PID"
instance_id: "$INST_ID"
robot_id: "$ROBOT_ID"
scene_generation: $GEN
semantic_base: "$BASE"
token_file: "$TOKEN_FILE"
EOF
log "已写入 $BRIDGE_CFG"
if [[ $MODE == connect ]]; then
  if [[ -n $INST_ID ]]; then
    log "平台连接完成：instance=$INST_ID robot=$ROBOT_ID generation=$GEN"
  else
    log "平台注册完成但场景实例未就绪（缺 plugin/资产或启动失败，见上方日志）"
  fi
fi
