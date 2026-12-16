#!/usr/bin/env python3
"""Inject a staged rootfs overlay into an ext4 disk image without mounting it."""

from __future__ import annotations

import argparse
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Set, Tuple


def _quote(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _run_debugfs_batch(debugfs_bin: str, image: Path, cmds: List[str], *, check: bool = True) -> subprocess.CompletedProcess:
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as tf:
        tf.write("\n".join(cmds) + "\n")
        cmd_file = Path(tf.name)
    try:
        proc = subprocess.run(
            [debugfs_bin, "-w", "-f", str(cmd_file), str(image)],
            text=True,
            capture_output=True,
        )
        if check and proc.returncode != 0:
            raise RuntimeError(
                f"debugfs batch failed (rc={proc.returncode}): {proc.stderr.strip()}"
            )
        return proc
    finally:
        cmd_file.unlink(missing_ok=True)


def _list_existing_dir(debugfs_bin: str, image: Path, guest_dir: str) -> Set[str]:
    proc = subprocess.run(
        [debugfs_bin, "-R", f"ls -p {_quote(guest_dir)}", str(image)],
        text=True,
        capture_output=True,
    )
    if proc.returncode != 0:
        return set()
    names: Set[str] = set()
    for line in proc.stdout.splitlines():
        if not line.startswith("/"):
            continue
        parts = line.split("/")
        # ls -p format: /inode/mode/uid/gid/name/size/
        if len(parts) >= 6:
            name = parts[5]
            if name and name not in (".", ".."):
                names.add(name)
    return names


def inject_overlay(image: Path, overlay: Path, debugfs_bin: str = "debugfs", batch_size: int = 800) -> None:
    if not image.is_file():
        raise FileNotFoundError(f"Ext4 image not found: {image}")
    if not overlay.is_dir():
        raise FileNotFoundError(f"Overlay directory not found: {overlay}")

    probe = subprocess.run(
        [debugfs_bin, "-R", "stat /etc/init.d/starry-autorun", str(image)],
        text=True,
        capture_output=True,
    )
    if probe.returncode != 0 or "Type: regular" not in probe.stdout:
        raise RuntimeError(
            "This rootfs must contain the upstream StarryOS auto-run service (/etc/init.d/starry-autorun)."
        )

    mkdir_cmds: List[str] = []
    file_cmds: List[str] = []
    dir_cache: Dict[str, Set[str]] = {}
    hardlinks: Dict[Tuple[int, int], str] = {}
    stats = {"dirs": 0, "files": 0, "hardlinks": 0, "symlinks": 0}

    for cur_dir, dirnames, filenames in os.walk(overlay, topdown=True, followlinks=False):
        dirnames.sort()
        filenames.sort()
        cur_path = Path(cur_dir)
        rel_dir = cur_path.relative_to(overlay)
        guest_dir = "/" if str(rel_dir) == "." else "/" + rel_dir.as_posix()

        if guest_dir not in dir_cache:
            dir_cache[guest_dir] = _list_existing_dir(debugfs_bin, image, guest_dir)
        existing_entries = dir_cache[guest_dir]

        for dname in dirnames:
            dpath = cur_path / dname
            if dpath.is_symlink():
                # Treated below as symlink
                continue
            gpath = f"/{dname}" if guest_dir == "/" else f"{guest_dir}/{dname}"
            if dname not in existing_entries:
                mkdir_cmds.append(f"mkdir {_quote(gpath)}")
                existing_entries.add(dname)
                stats["dirs"] += 1

        # Handle directory symlinks if os.walk returned them in dirnames
        real_dirnames: List[str] = []
        entries_to_write = list(filenames)
        for dname in dirnames:
            if (cur_path / dname).is_symlink():
                entries_to_write.append(dname)
            else:
                real_dirnames.append(dname)
        dirnames[:] = real_dirnames

        for name in sorted(entries_to_write):
            host_path = cur_path / name
            gpath = f"/{name}" if guest_dir == "/" else f"{guest_dir}/{name}"
            st = host_path.lstat()

            if name in existing_entries:
                file_cmds.append(f"rm {_quote(gpath)}")

            if stat.S_ISLNK(st.st_mode):
                target = os.readlink(host_path)
                file_cmds.append(f"symlink {_quote(gpath)} {_quote(target)}")
                stats["symlinks"] += 1
            elif stat.S_ISREG(st.st_mode):
                key = (st.st_dev, st.st_ino)
                if key in hardlinks:
                    file_cmds.append(f"ln {_quote(hardlinks[key])} {_quote(gpath)}")
                    stats["hardlinks"] += 1
                else:
                    file_cmds.append(f"write {_quote(str(host_path))} {_quote(gpath)}")
                    hardlinks[key] = gpath
                    stats["files"] += 1
            else:
                raise RuntimeError(f"Unsupported file type in overlay: {host_path}")

    for start in range(0, len(mkdir_cmds), batch_size):
        _run_debugfs_batch(debugfs_bin, image, mkdir_cmds[start : start + batch_size])

    for start in range(0, len(file_cmds), batch_size):
        _run_debugfs_batch(debugfs_bin, image, file_cmds[start : start + batch_size])

    for check_path in ("/test_runner.sh", "/opt/embodied-platform/init.sh", "/etc/embodied-platform/admin-password"):
        chk = subprocess.run(
            [debugfs_bin, "-R", f"stat {_quote(check_path)}", str(image)],
            text=True,
            capture_output=True,
        )
        if chk.returncode != 0 or "Type: regular" not in chk.stdout:
            raise RuntimeError(f"Injected file verification failed: {check_path}\n{chk.stderr}")

    print(
        f"debugfs overlay injected: {stats['dirs']} dirs, {stats['files']} files, "
        f"{stats['hardlinks']} hardlinks, {stats['symlinks']} symlinks",
        flush=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Inject overlay directory into ext4 image via debugfs")
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--overlay", required=True, type=Path)
    parser.add_argument("--debugfs", default="debugfs")
    args = parser.parse_args()
    inject_overlay(args.image.resolve(), args.overlay.resolve(), args.debugfs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
