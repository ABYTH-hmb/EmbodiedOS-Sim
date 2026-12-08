set -eo pipefail
p=$HOME/EmbodiedOS/d2-matched-20261206; x=$HOME/EmbodiedOS/main-20261207; b=/mnt/e/EmbodiedOS/华东/备份/2026-12-07-主线复验
stamp=$(date +%Y%m%d-%H%M%S)
d="$x/bridge-replay-$stamp"
result="$b/bridge/replay-$stamp"
mkdir -p "$d/assets" "$result"
src="$p/main/source/tgoskits"; app="$src/test-suit/starryos/embodied-bridge/c"; target="$src/target/riscv64gc-unknown-none-elf/release/starryos.bin"
export PATH="$HOME/toolchains/riscv64-linux-musl-cross/bin:$HOME/.cargo/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
test -x "$(command -v riscv64-linux-musl-gcc)"
while IFS=$'\t' read -r name size sha url; do
    cat "$x/download-parts/$name"/[0-9][0-9].part >"$d/assets/$name"
    printf '%s  %s\n' "$sha" "$d/assets/$name" | sha256sum -c
    tar -xJf "$d/assets/$name" -C "$d"
done <"$x/run/riscv64-sources.tsv" | tee "$result/assets.log"
alpine="$d/rootfs-riscv64-alpine.img"
busybox="$d/rootfs-riscv64-busybox.img"
test -s "$alpine" && test -s "$busybox"
cmake -S "$app" -B "$d/build" -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=riscv64 -DCMAKE_C_COMPILER="$(command -v riscv64-linux-musl-gcc)" -DCMAKE_BUILD_TYPE=Release >"$result/cmake.log" 2>&1
cmake --build "$d/build" --parallel 2 >>"$result/cmake.log" 2>&1
cp "$b/bridge/external/inittab.bridge" "$d/inittab.bridge"
cp "$b/bridge/external/test_runner.sh" "$d/test_runner.sh"
{
  echo 'rm /etc/inittab'
  printf 'write %s /etc/inittab\n' "$d/inittab.bridge"
  echo 'rm /test_runner.sh'
  printf 'write %s /test_runner.sh\n' "$d/test_runner.sh"
  echo 'set_inode_field /test_runner.sh mode 0100755'
  echo 'rm /usr/bin/embodied-edge-agent'
  printf 'write %s /usr/bin/embodied-edge-agent\n' "$d/build/embodied-edge-agent"
  echo 'set_inode_field /usr/bin/embodied-edge-agent mode 0100755'
} | debugfs -w -f /dev/stdin "$alpine" >"$result/rootfs-overlay.log" 2>&1
debugfs -R 'cat /test_runner.sh' "$alpine" 2>/dev/null | cmp - "$d/test_runner.sh"
sha256sum "$target" "$d/build/embodied-edge-agent" "$d/test_runner.sh" >"$result/artifacts.sha256"
qemu_args=(-nographic -m 512M -cpu rv64 -smp 1 -kernel "$target" -machine virt -bios default -no-reboot
    -device nvme,serial=deadbeef,drive=nvm,max_ioqpairs=64,msix_qsize=65
    -drive "id=nvm,if=none,format=raw,snapshot=on,file=$alpine"
    -device virtio-net-pci,netdev=net0 -netdev user,id=net0
    -device virtio-gpu-pci -device virtio-keyboard-pci -device virtio-tablet-pci
    -device nec-usb-xhci,id=xhci,msi=off,msix=off -audiodev none,id=audio0 -device usb-audio,bus=xhci.0,audiodev=audio0
    -drive "id=usbdisk,if=none,format=raw,snapshot=on,file=$busybox" -device usb-storage,bus=xhci.0,drive=usbdisk,serial=starry-usb-storage)
printf '%q ' qemu-system-riscv64 "${qemu_args[@]}" >"$result/qemu-command.txt"
cd "$p/main"
python3 -u tools/bridge/verify.py --external-qemu --semantic --axes --vision --api http://127.0.0.1:13107/api/v1 --camera-origin http://127.0.0.1:18047 --secrets "$x/run/bridge-secrets.json" --port 19465 --image-port 19469 --out "$x/run/bridge-external-reproduction-$stamp" >"$result/verify.log" 2>&1 &
verify_pid=$!
for i in $(seq 1 70); do
    if ss -H -lnt 'sport = :19465' | grep -q LISTEN; then break; fi
    if ! kill -0 "$verify_pid" 2>/dev/null; then cat "$result/verify.log"; exit 1; fi
    sleep 1
done
qemu-system-riscv64 "${qemu_args[@]}" </dev/null >"$result/qemu.log" 2>&1 &
guest_pid=$!
printf '%s %s\n' "$guest_pid" "$verify_pid" >"$d/owned.pids"
trap 'kill -TERM "$guest_pid" 2>/dev/null || true' EXIT
set +e
wait "$verify_pid"
status=$?
set -e
cp "$x/run/bridge-external-reproduction-$stamp/evidence.json" "$result/"
tail -20 "$result/verify.log"
exit "$status"

