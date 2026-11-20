#!/usr/bin/env bash
# semantic-setup.sh — Semantic 部署/登录/Project 配置自动化（owner: xmj，GUIDE §4.1/§5.2/§5.3）
#
# 用法（在仓库根目录执行）:
#   bash tools/semantic/semantic-setup.sh          # 全流程：构建→init→启动→健康检查→登录→建 Project→探测 scene
#   bash tools/semantic/semantic-setup.sh status   # 只做健康检查/登录/状态探测，不启动服务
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

# ---------- 主流程 ----------
ensure_env
if [[ $MODE == setup ]]; then
  build_and_init
  start_server
elif [[ $MODE != status ]]; then
  die "未知模式: $MODE（可用: setup / status）"
else
  start_server
fi
login
PID=$(ensure_project)
probe

# 写本地 bridge 配置（真实文件不入库；模板是 tools/bridge/config.example.yaml）
cat > "$BRIDGE_CFG" <<EOF
# 由 tools/semantic/semantic-setup.sh 生成（本地文件，不入库）
# 字段含义见 tools/bridge/config.example.yaml
project_id: "$PID"
instance_id: ""     # 依赖 plugin-mujoco（lcr）注册 runtime 后由 scene 启动获得
robot_id: ""        # 同上，GET .../robots 获得
scene_generation: 0  # 同上，启动实例后从 state 读取
semantic_base: "$BASE"
token_file: "$TOKEN_FILE"
EOF
log "已写入 $BRIDGE_CFG"
log "完成。scene/instance/robot 三项待 plugin-mujoco 上线后补齐（GUIDE §5.3，lcr 主责）。"
