"""Encode a staged raw StarryOS image as a byte-equivalent QCOW2 delta against the immutable donor."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

work = Path(__file__).resolve().parent
guest, donor = (Path(x) for x in sys.argv[1:3])
out = work.parent / ("D2-" + guest.name[4:])
if guest.parent != Path("/tmp") or not guest.name.startswith("eos-diag-reobserve-fixed-"):
    raise ValueError("Expected a new fixed-kernel geometry trial")
image = guest / "seed.img"
base = (donor / "seed.img").resolve(strict=True)
if image.exists() or not base.is_file():
    raise ValueError("Expected an absent target and a real donor")
qimg = str(Path.home() / ".local/opt/qemu-8.2.2/bin/qemu-img")
def read(p):
    return json.loads(p.read_text())
def save(p, value):
    with p.open("x") as f:
        json.dump(value, f, indent=2)
def encode(raw, receipt):
    # Safe rebase materializes only sectors that differ between the two raw images.
    subprocess.run([qimg, "create", "-q", "-f", "qcow2", "-F", "raw", "-b", str(raw), str(image)], check=True)
    subprocess.run([qimg, "rebase", "-q", "-f", "qcow2", "-F", "raw", "-b", str(base), str(image)], check=True)
    subprocess.run([qimg, "compare", "-q", "-f", "raw", "-F", "qcow2", str(raw), str(image)], check=True)
    chain = json.loads(subprocess.check_output([qimg, "info", "--backing-chain", "--output=json", str(image)]))
    assert [node["format"] for node in chain] == ["qcow2", "raw"]
    assert Path(chain[0]["full-backing-filename"]).samefile(base)
    assert raw.stat().st_size == chain[0]["virtual-size"] == base.stat().st_size
    seal = dict(format="qcow2", raw_equivalent=True, original_size=raw.stat().st_size, donor=str(base), donor_inode=base.stat().st_ino,
                image_inode=image.stat().st_ino, allocated_bytes=image.stat().st_blocks*512, chain=chain, snapshot=True)
    save(out / "seed-storage.json", seal)
    save(out / "candidate-image.json", dict(receipt, staged_raw_inode=receipt["seed_inode"], seed_inode=image.stat().st_ino,
                                             seed_format="qcow2", verified_virtual_bytes=True))
if len(sys.argv) == 5:
    raw = Path(sys.argv[3])
    original = Path(sys.argv[4])
    receipt = read(original / "candidate-image.json")
    assert receipt["seed_inode"] == raw.stat().st_ino and receipt["donor_inode"] == base.stat().st_ino
    assert read(original / "grasp-reobservation-verification.json")["verified"]
    encode(raw, dict(receipt, reused_from=original.name))
else:
    free = shutil.disk_usage("/dev/shm").free
    mem = int(next(x.split()[1] for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:"))) * 1024
    size = base.stat().st_blocks * 512
    scratch = Path("/dev/shm")
    if free < size + 256*2**20 or mem < size + 1024*2**20:
        scratch = Path("/mnt/c/Users/aaaaa/AppData/Local/Temp")
        if shutil.disk_usage(scratch).free < base.stat().st_size + 2**30:
            raise OSError("Insufficient space for temporary offline staging")
    with tempfile.TemporaryDirectory(prefix=guest.name + "-",dir=scratch) as temp:
        raw = Path(temp) / "private.raw"
        subprocess.run(["cp", "--sparse=always", "--", str(base), str(raw)], check=True)
        subprocess.run([sys.executable, str(work / "stage_candidate_variant.py"),str(guest),str(donor),str(raw)],check=True)
        encode(raw, read(out / "raw-candidate-image.json"))
