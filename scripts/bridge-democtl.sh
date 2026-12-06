#!/usr/bin/env bash
# Manage one persistent Semantic <-> StarryOS demo bridge instance.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="$ROOT/build/run"
STATE="$RUN_DIR/starry-control.json"
COMMAND="${1:-status}"

if [ -f "$HOME/.cargo/env" ]; then
  # shellcheck disable=SC1091
  source "$HOME/.cargo/env"
fi
export PATH="$HOME/toolchains/riscv64-linux-musl-cross/bin:/usr/bin:$PATH"

state_value() {
  python3 - "$STATE" "$1" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
if not path.exists():
    raise SystemExit(1)
value = json.loads(path.read_text()).get(sys.argv[2])
if value is None:
    raise SystemExit(1)
print(value)
PY
}

status() {
  local bridge_pid="" guest_pid="" state="stopped" backend="starry" guest_link="disconnected"
  if [ -f "$STATE" ]; then
    state="$(state_value status 2>/dev/null || echo invalid)"
    bridge_pid="$(state_value bridge_pid 2>/dev/null || true)"
    guest_pid="$(state_value guest_pid 2>/dev/null || true)"
    backend="$(state_value decision_backend 2>/dev/null || echo starry)"
  fi

  if ss -nt state established "sport = :18463" | grep -q ':18463'; then
    guest_link="connected"
  elif [ "$backend" = linux ]; then
    guest_link="not-required"
  fi
  if [ "$state" = ready ] && [ "$backend" = starry ] && [ "$guest_link" != connected ]; then
    state="degraded"
  fi

  printf 'bridge_state=%s\n' "$state"
  printf 'decision_backend=%s\n' "$backend"
  printf 'guest_link=%s\n' "$guest_link"
  if [ -n "$bridge_pid" ] && kill -0 "$bridge_pid" 2>/dev/null; then
    printf 'bridge_pid=%s live=yes\n' "$bridge_pid"
  else
    printf 'bridge_pid=%s live=no\n' "${bridge_pid:-none}"
  fi
  if [ -n "$guest_pid" ] && kill -0 "$guest_pid" 2>/dev/null; then
    printf 'guest_pid=%s live=yes\n' "$guest_pid"
  else
    printf 'guest_pid=%s live=no\n' "${guest_pid:-none}"
  fi

  if curl -fsS --max-time 3 http://127.0.0.1:3000/ >/dev/null 2>&1; then
    echo 'semantic_web=ready'
  else
    echo 'semantic_web=down'
  fi
  for port in 18463 18464 18467; do
    if ss -lnt "sport = :$port" | grep -q LISTEN; then
      printf 'port_%s=listening\n' "$port"
    else
      printf 'port_%s=closed\n' "$port"
    fi
  done
}

start() {
  local mode="${1:-prepared}"
  mkdir -p "$RUN_DIR"
  if [ -f "$STATE" ]; then
    local existing=""
    existing="$(state_value bridge_pid 2>/dev/null || true)"
    if [ -n "$existing" ] && kill -0 "$existing" 2>/dev/null; then
      echo "StarryOS control service is already running (pid=$existing)" >&2
      status
      exit 1
    fi
    mv -- "$STATE" "$RUN_DIR/starry-control.stale-$(date +%Y%m%d-%H%M%S).json"
  fi

  local stamp out launcher
  stamp="$(date +%Y%m%d-%H%M%S)"
  out="$ROOT/build/bridge-test/demo-$stamp"
  mkdir -p "$out"
  if [ "$mode" = prepared ] && [ ! -f "$ROOT/build/demo/manifest.json" ]; then
    echo "Prepared manifest is missing; run a test start and then: $0 prepare" >&2
    return 1
  fi
  (
    cd "$ROOT"
    exec setsid python3 -u tools/bridge/serve_control.py --guest-mode "$mode" --out "$out"
  ) >"$out/service.log" 2>&1 </dev/null &
  launcher=$!
  echo "launcher_pid=$launcher"
  echo "output=$out"

  for _ in $(seq 1 20); do
    if [ -f "$STATE" ]; then
      status
      return 0
    fi
    if ! kill -0 "$launcher" 2>/dev/null; then
      echo "StarryOS control service exited during startup" >&2
      tail -80 "$out/service.log" >&2 || true
      return 1
    fi
    sleep 1
  done
  echo "Startup is still initializing; use: bash scripts/bridge-democtl.sh status" >&2
  return 0
}

prepare() {
  local state=""
  state="$(state_value status 2>/dev/null || true)"
  if [ "$state" != ready ]; then
    echo "A verified test-mode guest must be ready before preparing demo artifacts" >&2
    return 1
  fi
  (
    cd "$ROOT"
    python3 tools/bridge/prepared_guest.py
  )
}

stop() {
  if [ ! -f "$STATE" ]; then
    echo "StarryOS control service is not running"
    return 0
  fi
  local pid
  pid="$(state_value bridge_pid)"
  if ! kill -0 "$pid" 2>/dev/null; then
    echo "Removing stale state for dead bridge pid=$pid"
    mv -- "$STATE" "$RUN_DIR/starry-control.stale-$(date +%Y%m%d-%H%M%S).json"
    return 0
  fi
  if ! tr '\0' ' ' <"/proc/$pid/cmdline" | grep -q 'tools/bridge/serve_control.py'; then
    echo "Refusing to signal pid=$pid because it is not serve_control.py" >&2
    exit 1
  fi
  kill -TERM "$pid"
  for _ in $(seq 1 30); do
    kill -0 "$pid" 2>/dev/null || break
    sleep 1
  done
  if kill -0 "$pid" 2>/dev/null; then
    echo "Bridge did not stop within 30 seconds; inspect it manually (pid=$pid)" >&2
    exit 1
  fi
  echo "StarryOS control service stopped"
}

logs() {
  if [ ! -f "$STATE" ]; then
    echo "No active StarryOS control state" >&2
    exit 1
  fi
  local out
  out="$(state_value output)"
  echo "== service.log =="
  tail -80 "$out/service.log" 2>/dev/null || true
  echo "== qemu.log =="
  tail -80 "$out/qemu.log" 2>/dev/null || true
}

case "$COMMAND" in
  prepare) prepare ;;
  start) start prepared ;;
  start-test) start test ;;
  stop) stop ;;
  status) status ;;
  logs) logs ;;
  *) echo "Usage: $0 {prepare|start|start-test|status|stop|logs}" >&2; exit 2 ;;
esac
