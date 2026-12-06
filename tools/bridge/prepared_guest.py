#!/usr/bin/env python3
"""Create and validate a direct-QEMU manifest from a verified bridge test image."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from verify import ROOT, WORKSPACE, edge_identity, require


DEFAULT_CACHE = ROOT / "build/cache/starry-rootfs"
DEFAULT_MANIFEST = ROOT / "build/demo/manifest.json"
RELEVANT_PATHS = (
    "source/tgoskits/os/StarryOS",
    "source/tgoskits/apps/starry/embodied-runtime",
    "source/tgoskits/test-suit/starryos/embodied-bridge",
)


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def source_identity():
    digest = hashlib.sha256()
    digest.update(git("rev-parse", "HEAD"))
    digest.update(git("diff", "--binary", "--", *RELEVANT_PATHS))
    digest.update(edge_identity().encode())
    return digest.hexdigest()


def signature(path):
    stat = path.stat()
    return {"path": str(path.resolve()), "size": stat.st_size, "mtime_ns": stat.st_mtime_ns}


def prepare(cache, manifest):
    cache_root = cache / "riscv64gc-unknown-none-elf/qemu-cases/embodied-bridge/cache/rootfs"
    cached_images = sorted(cache_root.glob("*.img"), key=lambda path: path.stat().st_mtime_ns)
    require(bool(cached_images), "no verified embodied-bridge rootfs cache; run test mode once")
    artifacts = {
        "system_rootfs": cached_images[-1],
        "usb_rootfs": cache / "rootfs-riscv64-busybox.img",
        "kernel": WORKSPACE / "target/riscv64gc-unknown-none-elf/release/starryos.bin",
        "initrd": WORKSPACE / "target/riscv64gc-unknown-none-elf/release/starryos.initramfs.cpio",
    }
    for name, path in artifacts.items():
        require(path.is_file(), "missing prepared artifact {}: {}".format(name, path))
    qemu = shutil.which("qemu-system-riscv64")
    require(qemu is not None, "qemu-system-riscv64 is not installed")
    data = {
        "version": 1,
        "source_identity": source_identity(),
        "edge_identity": edge_identity(),
        "qemu": qemu,
        "artifacts": {name: signature(path) for name, path in artifacts.items()},
    }
    manifest.parent.mkdir(parents=True, exist_ok=True)
    temporary = manifest.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(manifest)
    return data


def load(manifest):
    require(manifest.is_file(), "prepared manifest is missing; run bridge-democtl.sh prepare")
    data = json.loads(manifest.read_text())
    require(data.get("version") == 1, "unsupported prepared manifest version")
    require(data.get("source_identity") == source_identity(),
            "kernel/guest sources changed; run bridge-democtl.sh prepare after a full test start")
    require(data.get("edge_identity") == edge_identity(), "prepared Edge Agent identity is stale")
    artifacts = data.get("artifacts")
    require(isinstance(artifacts, dict), "prepared manifest has no artifacts")
    for name in ("system_rootfs", "usb_rootfs", "kernel", "initrd"):
        expected = artifacts.get(name)
        require(isinstance(expected, dict), "prepared manifest lacks {}".format(name))
        path = Path(expected.get("path", ""))
        require(path.is_file(), "prepared artifact is missing: {}".format(path))
        actual = signature(path)
        require((actual["size"], actual["mtime_ns"]) == (expected.get("size"), expected.get("mtime_ns")),
                "prepared artifact changed: {}".format(path))
    return data


def qemu_command(data, *, cpus=1):
    artifact = {name: values["path"] for name, values in data["artifacts"].items()}
    return [
        data["qemu"], "-nographic", "-m", "512M", "-cpu", "rv64", "-smp", str(cpus),
        "-device", "nvme,serial=deadbeef,drive=nvm,max_ioqpairs=64,msix_qsize=65",
        "-drive", "id=nvm,if=none,format=raw,snapshot=on,file=" + artifact["system_rootfs"],
        "-device", "virtio-net-pci,netdev=net0", "-netdev", "user,id=net0",
        "-device", "virtio-gpu-pci", "-device", "virtio-keyboard-pci",
        "-device", "virtio-tablet-pci", "-device", "nec-usb-xhci,id=xhci,msi=off,msix=off",
        "-audiodev", "none,id=audio0", "-device", "usb-audio,bus=xhci.0,audiodev=audio0",
        "-drive", "id=usbdisk,if=none,format=raw,snapshot=on,file=" + artifact["usb_rootfs"],
        "-device", "usb-storage,bus=xhci.0,drive=usbdisk,serial=starry-usb-storage",
        "-machine", "virt", "-kernel", artifact["kernel"], "-initrd", artifact["initrd"],
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    data = prepare(args.cache.resolve(), args.manifest.resolve())
    print("PREPARED_DEMO_READY manifest={} source_identity={}".format(
        args.manifest.resolve(), data["source_identity"]))


if __name__ == "__main__":
    main()
