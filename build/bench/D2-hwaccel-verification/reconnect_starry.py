"""StarryOS fault-only deployment. Restrict a real disconnect to the test Pilot and audit its original execution."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading

from reconnect_workflow import collect
from pilot_fault_relay import PilotRelay

sys.path.insert(0, "scripts/bench")
import common

WORK = Path(__file__).parent
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("group", choices=("fair", "opt1"))
parser.add_argument("--run-id",type=int,default=1,help="Use a fresh directory for an independent repeat")
parser.add_argument("--rounds", type=int, choices=range(1, 11), default=10, help="Number of attempts in this independent batch")
options=parser.parse_args()
if options.run_id<1:parser.error("--run-id must be positive")
GROUP=options.group
SUFFIX="" if options.run_id==1 else f"-r{options.run_id}"
GATEWAY, RELAY = (13234,19287) if GROUP=="opt1" else (13236,19289)
TEST_GUEST = Path(f"/tmp/eos-{GROUP}-pilot-fault{SUFFIX}")
BASE = Path("/tmp/eos-kw-opt1-3-r1" if GROUP=="opt1" else "/tmp/eos-kw-fair-3-r2")
OUT = Path(f"build/bench/D2-{GROUP}-fault-only-F2{SUFFIX}")
INIT = "/opt/embodied-platform/init.sh"


def stage():
    cfg = json.loads((BASE / "continue-run.json").read_text())
    assert cfg["expect_embodied"] == (GROUP=="opt1") and cfg["solver_wall_budget_s"] == 3
    TEST_GUEST.mkdir(mode=0o700)
    img = TEST_GUEST / "seed.img"
    subprocess.run(["cp", "--reflink=auto", "--sparse=always", "--", str(BASE / "seed.img"), str(img)], check=True)
    assert img.is_file() and img.stat().st_ino != (BASE / "seed.img").stat().st_ino
    tool = Path.home() / ".local/opt/e2fsprogs-1.47.2/sbin/debugfs"

    def image_cmd(command, write=False):
        args = [str(tool)] + (["-w"] if write else []) + ["-R", command, str(img)]
        return subprocess.run(args, capture_output=True, check=True).stdout

    original = image_cmd("cat " + INIT)
    anchor = b'pilot_ws_peer=$(connect_addr "$SEMANTIC_WEB_ADDR")'
    assert original.count(anchor) == 1
    patched = original.replace(anchor, f"pilot_ws_peer=10.0.2.2:{RELAY}".encode())
    patch = TEST_GUEST / "fault-init.sh"
    patch.write_bytes(patched)
    image_cmd("rm " + INIT, True)
    image_cmd("write " + str(patch) + " " + INIT, True)
    image_cmd("set_inode_field " + INIT + " mode 0100755", True)
    assert image_cmd("cat " + INIT) == patched and b"0755" in image_cmd("stat " + INIT)
    for name in ["admin-password", "starryos.elf"]:
        (TEST_GUEST / name).symlink_to((BASE / name).resolve(strict=True))
    shutil.copyfile(BASE / "smp", TEST_GUEST / "smp")
    cfg.update(stage=f"D2-{GROUP}-fault-only-warmup{SUFFIX}", port=GATEWAY, seed_inode=img.stat().st_ino,
               pilot_route_only_sha256=hashlib.sha256(patched).hexdigest())
    (TEST_GUEST / "continue-run.json").write_text(json.dumps(cfg, indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    if GROUP=="opt1" and options.run_id==1:
        from matrix import run_log,phase
        try:
            run_log("Opt1-fresh-resident-concurrency",WORK/"retry_mixed_opt1.py")
        except (RuntimeError,subprocess.SubprocessError):
            phase("Opt1-fresh-resident-concurrency-needs-review")
            from run_live import host_idle,qemu_pids
            host_idle()
            if list(qemu_pids()):raise RuntimeError("Fresh concurrency guest still owns the simulation")
    stage()
    OUT.mkdir(exist_ok=False, parents=True)
    with PilotRelay(RELAY, GATEWAY) as relay:
        listener = threading.Thread(target=relay.serve_forever, daemon=True)
        listener.start()
        with (OUT/"boot.log").open("x") as boot_log:
            subprocess.run([sys.executable,"-Bu",str(WORK/"run_live.py"),str(TEST_GUEST),"--preheat-only","--review-seconds","0"],
                           env=dict(os.environ,EMBODIED_QEMU_ACCEL="kvm"),stdout=boot_log,stderr=subprocess.STDOUT,check=True)
        try:
            c = common.SemanticClient(f"http://127.0.0.1:{GATEWAY}", "http://127.0.0.1:8036", "admin",
                                     (TEST_GUEST / "admin-password").read_text().strip(), target="starry",
                                     ready_timeout=600, exec_timeout=600)
            c.ensure_ready()
            project = c.resolve_project()
            collect(c, project, relay, TEST_GUEST, OUT, rounds=options.rounds)
        finally:
            try:
                subprocess.run([sys.executable, "-Bu", str(WORK / "release.py"), str(TEST_GUEST), "--fault-only"], check=True)
            finally:
                relay.shutdown()
