#!/usr/bin/env bash
set -euo pipefail
export MUJOCO_ASSET_ROOT=/home/oslab/.local/share/semantic/releases/0.1.0-musl.3/assets/mujoco
export MUJOCO_GL="${MUJOCO_GL:-egl}"
export PLUGIN_MUJOCO_HOST=127.0.0.1
export PLUGIN_MUJOCO_PORT=8036
export PLUGIN_MUJOCO_PUBLIC_ENDPOINT=http://10.0.2.2:8036
exec /home/oslab/.local/share/semantic/runtime-envs/local-native-mujoco/0.4.0-dev.0/bin/plugin-mujoco
