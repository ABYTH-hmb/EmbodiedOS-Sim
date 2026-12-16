"""Fingerprint the two immutable backing disks when the shared test scene is idle."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys


def identity(path):
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


work = Path(__file__).resolve().parent
archive = Path(sys.argv[1])
rows = []
for group, directory in [("Opt2","/tmp/eos-opt2-feedback-r1"),("Opt1+Opt2","/tmp/eos-opt12-cycles-r1")]:
    donor = Path(directory)
    config = json.loads((donor / "continue-run.json").read_text())
    disk = (donor / "seed.img").resolve(strict=True)
    before = identity(disk)
    if before[1] != config["seed_inode"]:
        raise ValueError("Seed inode differs from staging evidence")
    digest = sha256(disk)
    kernel = sha256((donor / "starryos.elf").resolve(strict=True))
    if before != identity(disk) or kernel != config["kernel_sha256"]:
        raise ValueError("Backing disk changed during hashing or kernel digest mismatch")
    rows.append(dict(group=group,path=str(disk),device=before[0],inode=before[1],size=before[2],
                     mtime_ns=before[3],ctime_ns=before[4],sha256=digest,kernel_sha256=kernel))
with archive.open("x") as stream:
    json.dump(dict(observed=datetime.now().astimezone().isoformat(),disks=rows),stream,indent=2)
