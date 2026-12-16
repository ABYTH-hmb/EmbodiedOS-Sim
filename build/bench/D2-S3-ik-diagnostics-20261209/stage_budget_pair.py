import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess

os.umask(0o077)
root = Path.cwd()
work = root / "build/bench/D2-S3-ik-diagnostics-20261209"
plan = json.loads((work / "planned-input.json").read_text())
budget = json.loads((work / "budget-candidate.json").read_text())
dbg = Path.home() / ".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
old = Path("/tmp/eos-s3-opt1-iktrace-1209-r4/seed.img")
data = Path("/tmp/eos-s3-budget24-seed")
data.mkdir(mode=0o700)
image = data / "seed.img"

subprocess.run(["cp", "--reflink=auto", "--sparse=always", str(old), str(image)], check=True)
assert image.stat().st_ino != old.stat().st_ino and not image.is_symlink()

def image_command(command, write=False):
    return subprocess.run([str(dbg)] + (["-w"] if write else []) + ["-R", command, str(image)],
                          capture_output=True, check=True).stdout

def sha(data):
    return hashlib.sha256(data).hexdigest()

target = plan["source"]
new = work / "local_kinematics-budget24.py"
assert sha(image_command("cat " + target)) == budget["base_sha256"]
assert sha(new.read_bytes()) == budget["candidate_sha256"]
pyc = target.rsplit("/", 1)[0] + "/__pycache__/local_kinematics.cpython-313.pyc"
if image_command("cat " + pyc):
    image_command("rm " + pyc, write=True)
image_command("rm " + target, write=True)
image_command("write " + str(new) + " " + target, write=True)
assert sha(image_command("cat " + target)) == budget["candidate_sha256"]
assert not image_command("cat " + pyc)
assert image_command("cat " + plan["marker"]) == (work / "trace-ik-stop").read_bytes()

for name, old_dir, new_dir, endpoint in (
    ("D2-Opt1", "/tmp/eos-s3-opt1-iktrace-1209-r4", "/tmp/eos-s3-opt1-ik24-1209",
      "https://api.deepseek.com/v1"),
    ("D2-Fair", "/tmp/eos-s3-fair-relay-1209-r3", "/tmp/eos-s3-fair-ik24-1209",
      "http://10.0.2.2:18846/v1")):
    old_guest = Path(old_dir)
    guest = Path(new_dir)
    cfg = json.loads((old_guest / "continue-run.json").read_text())
    guest.mkdir(mode=0o700)
    (guest / "seed.img").symlink_to(image)
    for name_in_guest in ("starryos.elf", "admin-password"):
        (guest / name_in_guest).symlink_to((old_guest / name_in_guest).resolve())
    (guest / "smp").write_text("1\n")
    cfg.update(stage=f"{name}-S3-20261209-ik24", seed_inode=image.stat().st_ino,
               diagnostic_sha256=budget["candidate_sha256"], solver_wall_budget_s=24.0,
               model_base_url=endpoint, staging_time=datetime.datetime.now().astimezone().isoformat())
    (guest / "continue-run.json").write_text(json.dumps(cfg, indent=2) + "\n")
    print(cfg["stage"], "read-back verified", cfg["port"], flush=True)
