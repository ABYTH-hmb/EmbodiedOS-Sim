#!/usr/bin/env bash
set -euo pipefail

repo=$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
export EMBODIED_GUEST_DIR="${EMBODIED_NATIVE_GUEST_DIR:-$repo/build/native-guest}"
export EMBODIED_STUDIO_PORT="${EMBODIED_NATIVE_PORT:-13101}"
export EMBODIED_GUEST_MEMORY="${EMBODIED_NATIVE_MEMORY:-4G}"
exec bash "$repo/scripts/democtl.sh" "$@"
