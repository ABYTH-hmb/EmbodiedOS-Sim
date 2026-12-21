#!/usr/bin/env bash
set -euo pipefail
umask 077

repo=$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../../../.." && pwd -P)
tgoskits="$repo/source/tgoskits"
guest="$repo/platform/guest"
work=${EMBODIED_GUEST_DIR:-"$repo/build/guest"}

usage() {
    cat <<'EOF'
Usage: bash scripts/democtl.sh COMMAND

  prepare --archive FILE --python-root DIR --config FILE [--glibc-root DIR]
          [--base-rootfs FILE] [--smp CPUS] [--disk-size SIZE]
          [--ability-framework-bin FILE] [--robot-instance-bin FILE] [--compat COMPONENT]...
          [--deepseek-nginx-dir DIR]
      Stage the original Semantic platform and build the x86_64 StarryOS kernel.
      Optional components are server, studio, pilot, ability-worker and waypoint-ik.
  start       Boot the prepared guest with its persistent data disk.
  start-test  Boot a clean, disposable snapshot of the prepared guest.
  status      Show the active guest and check the Studio health endpoint.
  logs [--follow]
      Read the guest serial log.
  stop [--force]
      Power off this guest. Use --force to exit QEMU after a shutdown timeout.

EMBODIED_GUEST_DIR can select an absolute build directory.
EMBODIED_STUDIO_PORT selects the host loopback port (default 3000).
EMBODIED_QEMU_ACCEL selects tcg (default) or kvm for both start modes.
EMBODIED_OVMF_CODE and EMBODIED_OVMF_VARS can select a matching firmware pair.
During prepare, FEATURES can enable optional StarryOS kernel features.
EOF
}

die() {
    printf '%s\n' "$*" >&2
    exit 1
}

need() {
    local command
    for command in "$@"; do
        command -v "$command" >/dev/null || die "Missing host tool: $command"
    done
}

lock_guest() {
    [[ $(uname -s) == Linux ]] || die 'Run this command on the Linux QEMU host.'
    need flock
    mkdir -p -- "$work/run"
    exec 9>"$work/run/lock"
    flock -n 9 || die 'Another democtl command is changing the guest.'
}

control_guest() {
    python3 - "$work/run" "$1" <<'PY'
import json
import socket
import sys
import time
from pathlib import Path

run = Path(sys.argv[1])
action = sys.argv[2]
try:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(1)
        if action == "console-stop":
            conn.connect(str(run / "console.sock"))
            # Cancel the whole shell input, including a continued quoted line.
            # Ctrl-U alone clears only the editable line. Verify execution of a
            # split marker so local terminal echo cannot acknowledge shutdown.
            conn.sendall(b"\x03")
            time.sleep(0.25)
            conn.sendall(b"\x15printf '%s%s\\n' D2_SHELL_ READY\n")
            deadline = time.monotonic() + 8
            recent = b""
            while time.monotonic() < deadline:
                try:
                    chunk = conn.recv(2048)
                except socket.timeout:
                    continue
                if not chunk:
                    sys.exit(1)
                recent = (recent + chunk)[-4096:]
                # The shell can print READY before its line editor owns the
                # terminal. Sending the next command then can duplicate part of
                # it and leave an unmatched quote at the continuation prompt.
                # Ignore the previous prompt, the echoed probe and partial reads.
                _, ack, tail = recent.rpartition(b"D2_SHELL_READY")
                if ack and b"# " in tail.partition(b"root@starry:")[2]:
                    break
            else:
                sys.exit(1)
            conn.sendall(b"printf '%s%s\\n' D2_ SHUTTING_DOWN; sync; poweroff\n")
            # The serial backend can echo one byte at a time; keep it attached
            # until the guest receives the entire poweroff command.
            deadline = time.monotonic() + 15
            recent = b""
            while time.monotonic() < deadline:
                try:
                    chunk = conn.recv(2048)
                except socket.timeout:
                    continue
                if not chunk:
                    sys.exit(0)
                recent = (recent + chunk)[-4096:]
                if b"D2_SHUTTING_DOWN" in recent:
                    sys.exit(0)
            sys.exit(1)
        conn.connect(str(run / "qmp.sock"))
        commands = {"probe": "query-status", "powerdown": "system_powerdown", "quit": "quit"}
        with conn.makefile("rwb") as stream:
            if "QMP" not in json.loads(stream.readline()):
                sys.exit(1)
            for request_id, command in enumerate(("qmp_capabilities", commands[action])):
                request = {"execute": command, "id": request_id}
                stream.write(json.dumps(request).encode() + b"\n")
                stream.flush()
                for line in stream:
                    reply = json.loads(line)
                    if reply.get("id") == request_id:
                        if "return" not in reply:
                            sys.exit(1)
                        break
                else:
                    # QEMU can close its monitor as soon as it handles quit.
                    sys.exit(0 if command == "quit" else 1)
except (OSError, ValueError):
    sys.exit(1)
PY
}

owned_pid() {
    local pid_file=$1 owned_argument=$2 runtime_pid
    [[ -r "$work/run/$pid_file" ]] || return 1
    read -r runtime_pid <"$work/run/$pid_file" || return 1
    [[ $runtime_pid =~ ^[1-9][0-9]*$ && -r "/proc/$runtime_pid/cmdline" ]] || return 1
    # Check the exact launch argument as well as the PID to handle reuse.
    grep -Fzxq -- "$work/run/$owned_argument" "/proc/$runtime_pid/cmdline" || return 1
    printf '%s\n' "$runtime_pid"
}

remembered_instance_alive() {
    owned_pid pid pid >/dev/null || owned_pid loader.pid pid >/dev/null
}

prepare_guest() (
    local config_file='' archive='' python_root='' glibc_root='' base_rootfs='' deepseek_nginx_dir=''
    local cpus=1 disk_size=8G ability_framework= robot_instance= stage mount_backend=loop kernel_path rootfs_log fsck_exit
    local overlay_metadata_exclusions=ownership
    local -a as_root=() prepare_args compat_args=()
    while (($#)); do
        [[ $# -ge 2 ]] || die "Missing value for $1"
        case "$1" in
            --archive) archive=$2 ;;
            --python-root) python_root=$2 ;;
            --config) config_file=$2 ;;
            --glibc-root) glibc_root=$2 ;;
            --base-rootfs) base_rootfs=$2 ;;
            --smp) cpus=$2 ;;
            --disk-size) disk_size=$2 ;;
            --ability-framework-bin) ability_framework=$2 ;;
            --robot-instance-bin) robot_instance=$2 ;;
            --deepseek-nginx-dir) deepseek_nginx_dir=$2 ;;
            --compat)
                case "$2" in
                    server) need go x86_64-linux-musl-gcc patch ;;
                    pilot) need go patch ;;
                    studio) need git node npm ;;
                    ability-worker|waypoint-ik|managed-sensor|managed-vision|managed-gate) need patch ;;
                    managed-threads|managed-accel|managed-cycles) need patch "${CC:-cc}" ;;
                    *) die "Unknown compatibility component: $2" ;;
                esac
                compat_args+=(--compat "$2") ;;
            *) die "Unknown prepare option: $1" ;;
        esac
        shift 2
    done
    [[ -f "$archive" && -d "$python_root" && -f "$config_file" ]] ||
        die 'prepare requires --archive FILE, --python-root DIR and --config FILE.'
    [[ $cpus =~ ^[1-9][0-9]*$ ]] || die '--smp must be a positive integer.'
    [[ $disk_size =~ ^[1-9][0-9]*[MG]$ ]] || die '--disk-size must look like 8G or 4096M.'
    [[ -x "$guest/prepare.sh" || -f "$guest/prepare.sh" ]] || die 'Guest staging script is missing.'
    need cargo python3 resize2fs e2fsck mountpoint
    lock_guest
    if control_guest probe || remembered_instance_alive; then
        die 'Stop the current guest before preparing a new image.'
    fi
    if ((EUID != 0)) && [[ -r /dev/fuse && -w /dev/fuse ]] &&
        command -v fuse2fs >/dev/null && command -v fusermount3 >/dev/null; then
        mount_backend=fuse
        # Existing directories belong to the base rootfs. Copy the overlay
        # without asking FUSE to change their metadata.
        overlay_metadata_exclusions=ownership,mode,timestamps,xattr
    elif ((EUID != 0)) && ! sudo -n true 2>/dev/null && command -v debugfs >/dev/null; then
        mount_backend=debugfs
    else
        need mount umount
        if ((EUID != 0)); then
            need sudo
            sudo -v
            as_root=(sudo --)
        fi
    fi

    stage=$(mktemp -d "$work/.prepare.XXXXXXXX")
    unmount_staging() {
        if [[ $mount_backend == debugfs ]]; then
            return
        fi
        if [[ $mount_backend == loop ]]; then
            "${as_root[@]}" umount "$stage/mount"
            return
        fi
        local attempt
        for ((attempt = 0; attempt < 5; attempt++)); do
            if fusermount3 -u "$stage/mount" 2>/dev/null; then
                return
            fi
            sleep 1
        done
        fusermount3 -u "$stage/mount"
    }
    # This directory is created under work by mktemp and is never user input.
    cleanup_staging() {
        if mountpoint -q -- "$stage/mount"; then
            if ! unmount_staging; then
                printf 'Unmount %s before removing the temporary directory.\n' "$stage/mount" >&2
                return
            fi
        fi
        rm -rf -- "$stage"
    }
    trap cleanup_staging EXIT
    prepare_args=(--archive "$archive" --python-root "$python_root" --config "$config_file"
                  --out "$stage/rootfs" "${compat_args[@]}")
    if [[ -n "$glibc_root" ]]; then
        prepare_args+=(--glibc-root "$glibc_root")
    fi
    if [[ -n "$deepseek_nginx_dir" ]]; then
        prepare_args+=(--deepseek-nginx-dir "$deepseek_nginx_dir")
    fi
    if [[ -n "$ability_framework" ]]; then
        prepare_args+=(--ability-framework-bin "$ability_framework")
    fi
    if [[ -n "$robot_instance" ]]; then
        prepare_args+=(--robot-instance-bin "$robot_instance")
    fi
    bash "$guest/prepare.sh" "${prepare_args[@]}"
    [[ ! -L "$work/admin-password" ]] || die 'The host admin-password file must not be a symlink.'
    if [[ ! -s "$work/admin-password" ]]; then
        python3 -c 'import secrets; print(secrets.token_urlsafe(24))' >"$stage/admin-password"
        mv -- "$stage/admin-password" "$work/admin-password"
    fi
    chmod 600 "$work/admin-password"
    install -m 600 -- "$work/admin-password" "$stage/rootfs/etc/embodied-platform/admin-password"
    cat >"$stage/rootfs/test_runner.sh" <<'EOF'
#!/bin/sh
exec /opt/embodied-platform/init.sh
EOF
    chmod 755 "$stage/rootfs/test_runner.sh"
    mkdir -- "$stage/mount"

    if [[ -z "$base_rootfs" ]]; then
        rootfs_log="$stage/rootfs.log"
        (cd "$tgoskits" && cargo xtask starry rootfs --arch x86_64) | tee "$rootfs_log"
        base_rootfs=$(sed -n 's/^rootfs ready at //p' "$rootfs_log" | tail -1)
    fi
    [[ -f "$base_rootfs" ]] || die "StarryOS rootfs was not found: $base_rootfs"

    (cd "$tgoskits" && cargo xtask starry build --preset qemu-x86_64 --smp "$cpus") | tee "$stage/build.log"
    kernel_path=$(sed -n 's/^\[axbuild\] starry artifact elf=//p' "$stage/build.log" | tail -1)
    [[ -f "$kernel_path" ]] || die "StarryOS ELF was not found: $kernel_path"
    cp -- "$kernel_path" "$stage/starryos.elf"

    stage_image() {
        local source_image=$1 output_image=$2
        cp --reflink=auto --sparse=always -- "$source_image" "$output_image"
        # truncate's '>' prefix grows sparse files without shrinking them.
        truncate --size=">$disk_size" -- "$output_image"
        fsck_exit=0
        e2fsck -fp "$output_image" || fsck_exit=$?
        ((fsck_exit <= 2)) || die "File system check failed for $output_image"
        resize2fs "$output_image"
        if [[ $mount_backend == debugfs ]]; then
            python3 "$guest/inject_ext4.py" --image "$output_image" --overlay "$stage/rootfs"
            fsck_exit=0
            e2fsck -fp "$output_image" || fsck_exit=$?
            ((fsck_exit <= 2)) || die "Post-injection file system check failed for $output_image"
            return
        fi
        if [[ $mount_backend == fuse ]]; then
            fuse2fs "$output_image" "$stage/mount" -o fakeroot
        else
            "${as_root[@]}" mount -o loop -- "$output_image" "$stage/mount"
        fi
        [[ -f "$stage/mount/etc/init.d/starry-autorun" ]] ||
            die 'This rootfs must contain the upstream StarryOS auto-run service.'
        "${as_root[@]}" cp -a --no-preserve="$overlay_metadata_exclusions" -- "$stage/rootfs/." "$stage/mount/"
        unmount_staging
    }

    stage_image "$base_rootfs" "$stage/seed.img"
    if [[ -f "$work/state.img" ]]; then
        stage_image "$work/state.img" "$stage/state.img"
        mv -- "$stage/state.img" "$work/state.img"
    fi
    mv -- "$stage/seed.img" "$stage/starryos.elf" "$work/"
    printf '%s\n' "$cpus" >"$work/smp"
    cleanup_staging
    trap - EXIT
    printf 'Prepared StarryOS guest in %s\n' "$work"
    printf 'Prepared Studio admin password file: %s/admin-password\n' "$work"
)

prepare_efi() {
    local efi=$1 sysroot rust_host objcopy
    local receipt="$work/run/efi.sha256"
    # Copying an old ESP alongside a newer kernel can give the EFI the later mtime.
    if [[ -s "$efi" && -s "$receipt" ]] &&
        (cd "$work" && sha256sum --check --status run/efi.sha256); then
        return
    fi
    need rustc
    sysroot=$(cd "$tgoskits" && rustc --print sysroot)
    rust_host=$(cd "$tgoskits" && rustc -vV | sed -n 's/^host: //p')
    objcopy="$sysroot/lib/rustlib/$rust_host/bin/llvm-objcopy"
    [[ -x "$objcopy" ]] || die 'The TGOSKits Rust toolchain needs llvm-tools-preview.'
    mkdir -p -- "$(dirname -- "$efi")"
    "$objcopy" --strip-all -O binary "$work/starryos.elf" "$efi.new"
    mv -- "$efi.new" "$efi"
    (cd "$work" && sha256sum -- starryos.elf run/esp/EFI/BOOT/BOOTX64.EFI) >"$receipt.new"
    mv -- "$receipt.new" "$receipt"
}

start_guest() {
    local mode=$1 port=${EMBODIED_STUDIO_PORT:-3000} cpus runner attempt
    local run="$work/run" disk="$work/seed.img" snapshot=',snapshot=on'
    local disk_format=raw
    if [[ -f "$work/seed-format" ]]; then
        [[ $(<"$work/seed-format") == qcow2 ]] || die 'Unsupported recorded seed format.'
        disk_format=qcow2
    fi
    local firmware_code=${EMBODIED_OVMF_CODE:-/usr/share/OVMF/OVMF_CODE_4M.fd}
    local firmware_vars=${EMBODIED_OVMF_VARS:-/usr/share/OVMF/OVMF_VARS_4M.fd}
    local LC_ALL=C
    local accel=${EMBODIED_QEMU_ACCEL:-tcg} cpu_model
    case "$accel" in
        tcg) cpu_model=max ;;
        kvm) cpu_model=host,+invtsc ;;
        *) die 'EMBODIED_QEMU_ACCEL must be tcg or kvm.' ;;
    esac
    [[ $port =~ ^[1-9][0-9]{0,4}$ ]] && ((port <= 65535)) ||
        die 'EMBODIED_STUDIO_PORT must be a valid TCP port.'
    [[ -f "$work/starryos.elf" && -f "$work/seed.img" && -f "$work/smp" ]] ||
        die 'Guest artifacts are missing. Run democtl.sh prepare.'
    ((${#run} + 13 < 108)) || die 'Guest directory is too long for QEMU Unix sockets; set EMBODIED_GUEST_DIR.'
    [[ -r "$firmware_code" && -r "$firmware_vars" ]] ||
        die 'Install the host OVMF package or set EMBODIED_OVMF_CODE and EMBODIED_OVMF_VARS.'
    need python3 qemu-system-x86_64 nohup
    lock_guest
    if control_guest probe || remembered_instance_alive; then
        die 'This project already has a running guest.'
    fi
    read -r cpus <"$work/smp"
    [[ $cpus =~ ^[1-9][0-9]*$ ]] || die 'Prepared CPU count is invalid. Run prepare again.'
    if [[ $mode == persistent ]]; then
        disk="$work/state.img"
        snapshot=''
        if [[ ! -f "$disk" ]]; then
            cp --reflink=auto --sparse=always -- "$work/seed.img" "$disk.new"
            mv -- "$disk.new" "$disk"
        fi
    fi
    prepare_efi "$run/esp/EFI/BOOT/BOOTX64.EFI"
    cp -- "$firmware_vars" "$run/ovmf-vars.fd"
    rm -f -- "$run/qmp.sock" "$run/console.sock" "$run/pid" "$run/loader.pid" "$run/serial.log"
    printf '%s %s\n' "$mode" "$port" >"$run/session"

    # Use firmware packaged for the host QEMU version and a private EFI variable store.
    local qemu_run=${run//,/,,}
    local -a qemu_cmd=(qemu-system-x86_64)
    if [[ ${EMBODIED_TEST_HTTPS_MSS:-} == 1200 ]]; then
        [[ $mode == test && -f "$work/qemu_https_mss.so" ]] ||
            die 'The TCP segment limit requires a private test guest.'
        if [[ $work == /tmp/eos-formal-design-chain-s4-* ]]; then
            python3 -B "$repo/scripts/bench/run_matched_s4_carry.py" "$repo/build/bench/D2-opt2-integration"                 --check-boot "$work" || die 'Unverified formal S4 guest.'
        elif [[ $work == /tmp/eos-formal-pilotdrop-v1-* ]]; then
            python3 -B "$repo/scripts/bench/verify_matched_pilot_boot.py" "$work" || die 'Unverified formal F2 guest.'
        elif [[ $work == /tmp/eos-formal-design-chain-idle-v210a-* || $work == /tmp/eos-formal-design-single-idle-v210a-* ]]; then
            python3 -B "$repo/build/bench/D2-opt2-integration/postcompare/serial-v135/verify210.py" "$work" || die 'Unverified formal S3 idle language guest.'
        elif [[ $work != /tmp/eos-qual-* ]]; then
            die 'Unsupported test guest for TCP segment limit.'
        fi
        qemu_cmd=(env "LD_PRELOAD=$work/qemu_https_mss.so" qemu-system-x86_64)
    fi
    nohup "${qemu_cmd[@]}" \
        -machine q35 -accel "$accel" -cpu "$cpu_model" -m 4G -smp "$cpus" -display none -monitor none -no-reboot \
        -drive "if=pflash,format=raw,unit=0,readonly=on,file=${firmware_code//,/,,}" \
        -drive "if=pflash,format=raw,unit=1,file=$qemu_run/ovmf-vars.fd" \
        -drive "format=raw,file=fat:rw:$qemu_run/esp" \
        -device nvme,drive=disk0,serial=embodied,max_ioqpairs=64,msix_qsize=65 \
        -drive "file=${disk//,/,,},if=none,id=disk0,format=$disk_format$snapshot" \
        -device virtio-net-pci,netdev=net0 \
        -netdev "user,id=net0,hostfwd=tcp:127.0.0.1:$port-:3000" \
        -pidfile "$run/pid" -qmp "unix:$qemu_run/qmp.sock,server=on,wait=off" \
        -chardev "socket,id=guestconsole,path=$qemu_run/console.sock,server=on,wait=off,logfile=$qemu_run/serial.log" \
        -serial chardev:guestconsole </dev/null >"$run/loader.log" 2>&1 9>&- &
    runner=$!
    printf '%s\n' "$runner" >"$run/loader.pid"
    for ((attempt = 0; attempt < 60; attempt++)); do
        if control_guest probe; then
            printf 'StarryOS booting (%s). HTTP forward http://127.0.0.1:%s/\n' "$mode" "$port"
            return
        fi
        if ! kill -0 "$runner" 2>/dev/null; then
            tail -n 30 "$run/loader.log" >&2
            die 'QEMU launch failed.'
        fi
        sleep 1
    done
    die "QEMU is still starting. Check $run/loader.log."
}

status_guest() {
    local mode port
    if [[ -S "$work/run/qmp.sock" ]]; then
        need python3
    fi
    if [[ ! -S "$work/run/qmp.sock" ]] || ! control_guest probe; then
        if remembered_instance_alive; then
            printf 'Guest monitor is unavailable. Check %s/run/loader.log\n' "$work"
            return 1
        else
            printf 'Guest stopped.\n'
            return
        fi
    fi
    need curl
    read -r mode port <"$work/run/session"
    if curl -fsS --max-time 2 "http://127.0.0.1:$port/api/v1/system/healthz" >/dev/null 2>&1; then
        printf 'Guest running (%s). HTTP ready at http://127.0.0.1:%s/\n' "$mode" "$port"
        printf 'Prepared Studio admin password file: %s/admin-password\n' "$work"
    else
        printf 'Guest running (%s). HTTP is not responding. Check the guest serial log.\n' "$mode"
    fi
}

stop_guest() {
    local force=false attempt pid shutdown_checks=300
    if [[ ${1:-} == --force ]]; then
        force=true
        shutdown_checks=20
        shift
    fi
    (($# == 0)) || die 'Usage: democtl.sh stop [--force]'
    need python3
    lock_guest
    if ! control_guest probe; then
        if ! remembered_instance_alive; then
            printf 'Guest stopped.\n'
            return
        fi
        [[ $force == true ]] || die 'Guest monitor unavailable. Check logs or use stop --force.'
        pid=$(owned_pid pid pid || owned_pid loader.pid pid) || die 'Guest exited during stop.'
        kill -TERM -- "$pid"
    elif [[ -f "$work/run/serial.log" ]] && grep -q 'root@starry:' "$work/run/serial.log"; then
        control_guest console-stop || control_guest powerdown || true
    else
        control_guest powerdown || true
    fi
    # OpenRC still has services to stop after the shell accepts poweroff.
    # A TCG guest under load can spend several minutes in that phase.
    for ((attempt = 0; attempt < shutdown_checks; attempt++)); do
        if ! control_guest probe && ! remembered_instance_alive; then
            printf 'Guest stopped.\n'
            return
        fi
        sleep 1
    done
    [[ $force == true ]] || die 'Guest did not power off. Check logs or use stop --force.'
    control_guest quit || die 'QEMU did not accept the quit request.'
    for ((attempt = 0; attempt < 5; attempt++)); do
        if ! control_guest probe && ! remembered_instance_alive; then
            printf 'Guest stopped.\n'
            return
        fi
        sleep 1
    done
    die 'QEMU has not exited yet. Check status.'
}

case "${1:-help}" in
    help|-h|--help) usage; exit ;;
esac
[[ $work == /* ]] || die 'EMBODIED_GUEST_DIR must be absolute.'
case "$1" in
    prepare) shift; prepare_guest "$@" ;;
    start) (($# == 1)) || die 'Usage: democtl.sh start'; start_guest persistent ;;
    start-test) (($# == 1)) || die 'Usage: democtl.sh start-test'; start_guest test ;;
    status) (($# == 1)) || die 'Usage: democtl.sh status'; status_guest ;;
    logs)
        [[ $# == 1 || ($# == 2 && $2 == --follow) ]] || die 'Usage: democtl.sh logs [--follow]'
        log="$work/run/serial.log"
        [[ -f "$log" ]] || log="$work/run/loader.log"
        [[ -f "$log" ]] || die 'No guest logs are available.'
        if [[ $# == 2 ]]; then
            tail -n 100 -F "$log"
        else
            tail -n 100 "$log"
        fi
        ;;
    stop) shift; stop_guest "$@" ;;
    *) usage >&2; exit 2 ;;
esac
