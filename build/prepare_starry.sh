#!/usr/bin/env bash
set -euo pipefail
cd /home/oslab/core_race/EmbodiedOS-Sim
rm -f build/_probe.sh build/_probe2.sh build/_get_musl.sh build/_get_musl_gh.sh build/_check1.sh build/_gen_patches.py build/_test_patches.sh build/_setup_links.sh build/_setup_musl_deb.sh

source build/wsl-env.sh
mkdir -p /home/oslab/.local/opt/libclang
ln -sf /lib/x86_64-linux-gnu/libclang-10.so.1 /home/oslab/.local/opt/libclang/libclang.so
export LIBCLANG_PATH=/home/oslab/.local/opt/libclang
export PATH="/home/oslab/local/bin:/home/oslab/.local/opt/go-1.25.4/bin:$PATH"
export GOPROXY="https://goproxy.cn,direct"
export FEATURES="starry-kernel/embodied"
export EMBODIED_OVMF_CODE=/home/oslab/core_race/EmbodiedOS-Sim/build/ovmf/OVMF_CODE_4M.fd
export EMBODIED_OVMF_VARS=/home/oslab/core_race/EmbodiedOS-Sim/build/ovmf/OVMF_VARS_4M.fd

PY313_ROOT=$(readlink -f /home/oslab/.local/share/uv/python/cpython-3.13* | head -n 1)
echo "Using PY313_ROOT=$PY313_ROOT"
echo "Using FEATURES=$FEATURES"

if ! curl --noproxy '*' -sf http://127.0.0.1:18086/default.toml >/dev/null 2>&1; then
  nohup python3 -m http.server 18086 --bind 127.0.0.1 --directory /home/oslab/.local/share/tgoskits-registry >/home/oslab/core_race/EmbodiedOS-Sim/build/registry.log 2>&1 &
  sleep 1
fi
rm -rf build/guest/.prepare.*

bash scripts/democtl.sh prepare \
  --archive build/downloads/semantic-0.1.4-linux-x86_64.tar.gz \
  --python-root "$PY313_ROOT" \
  --config build/guest.env \
  --smp 1 \
  --ability-framework-bin /home/oslab/core_race/EmbodiedOS-Sim/build/ability-framework/build/linux/x86_64/release/AbilityFramework \
  --robot-instance-bin /home/oslab/core_race/EmbodiedOS-Sim/build/semantic-deployment/semantic-robot-instance \
  --compat server \
  --compat pilot \
  --compat ability-worker
