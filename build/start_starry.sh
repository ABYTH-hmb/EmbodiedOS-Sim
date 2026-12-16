#!/usr/bin/env bash
set -euo pipefail
cd /home/oslab/core_race/EmbodiedOS-Sim
source build/wsl-env.sh
export PATH="/home/oslab/local/bin:/home/oslab/.local/opt/qemu-8.2.2/bin:$PATH"
export EMBODIED_OVMF_CODE=/home/oslab/core_race/EmbodiedOS-Sim/build/ovmf/OVMF_CODE_4M.fd
export EMBODIED_OVMF_VARS=/home/oslab/core_race/EmbodiedOS-Sim/build/ovmf/OVMF_VARS_4M.fd

setsid -w bash scripts/democtl.sh start </dev/null >/tmp/start_starry.log 2>&1
cat /tmp/start_starry.log
