#!/usr/bin/env bash
set -euo pipefail
options=()
while (($#)); do
  if [[ $1 == -cpu && ${2:-} == max ]]; then
    options+=(-cpu host)
    shift 2
  else
    options+=("$1")
    shift
  fi
done
exec setsid /usr/bin/qemu-system-x86_64 -accel kvm "${options[@]}"
