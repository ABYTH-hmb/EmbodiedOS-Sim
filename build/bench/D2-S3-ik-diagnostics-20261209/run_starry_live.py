import argparse
import datetime
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request

sys.dont_write_bytecode = True
ROOT = Path.cwd()
RUNTIME = "http://127.0.0.1:8036"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
sys.path.insert(0, str(ROOT / "scripts/bench"))
from common import SemanticClient


def stamp():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def host_idle():
    with OPENER.open(RUNTIME + "/api/v1/runtime", timeout=8) as response:
        status = json.load(response)
    if status.get("state") not in ("ready", "idle") or status.get("active_instance_id"):
        raise SystemExit("Shared MuJoCo already has an active scene")


def qemu_pids():
    for p in Path("/proc").glob("[0-9]*"):
        try:
            if (p / "comm").read_text().startswith("qemu-system"):
                yield p.name
        except OSError:
            continue


def main():
    parser = argparse.ArgumentParser(description="Run the original S3 benchmark on a private snapshot")
    parser.add_argument("guest", type=Path)
    parser.add_argument("--credential-file", type=Path)
    parser.add_argument("--review-seconds", type=int, default=10800)
    args = parser.parse_args()
    guest = args.guest.resolve()
    cfg = json.loads((guest / "continue-run.json").read_text())
    out = ROOT / "build/bench" / cfg["stage"] / "exp_a"
    url = f"http://127.0.0.1:{cfg['port']}"
    assert not list(qemu_pids())
    host_idle()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", cfg["port"]))
    assert int(next(line for line in Path("/proc/meminfo").read_text().splitlines()
                    if line.startswith("MemAvailable:")).split()[1]) >= 4800 * 1024
    assert not (guest / "run").exists()
    assert (guest / "seed.img").stat().st_ino == cfg["seed_inode"]

    os.umask(0o077)
    out.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, EMBODIED_GUEST_DIR=str(guest),
               EMBODIED_STUDIO_PORT=str(cfg["port"]),
               EMBODIED_OVMF_CODE=str(ROOT / "build/ovmf/OVMF_CODE_4M.fd"),
               EMBODIED_OVMF_VARS=str(ROOT / "build/ovmf/OVMF_VARS_4M.fd"),
               PYTHONDONTWRITEBYTECODE="1")
    env["PATH"] = ":".join(str(Path.home() / part) for part in (
        ".cargo/bin", "local/bin", ".local/opt/qemu-8.2.2/bin")) + ":" + env["PATH"]
    env.pop("DEEPSEEK_API_KEY", None)

    with (out / "runner.log").open("x", buffering=1) as log:
        def emit(message):
            log.write(message + "\n")
            print(message, flush=True)

        def run(command, child_env, redact=None):
            with subprocess.Popen(command, env=child_env, text=True, errors="replace",
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as child:
                for line in child.stdout:
                    emit(line.rstrip("\n").replace(redact, "[REDACTED]") if redact else line.rstrip("\n"))
                return child.wait()

        emit(f"{stamp()} PHASE=BOOT {cfg['stage']}")
        rc = run(["bash", "scripts/democtl.sh", "start-test"], env)
        if rc:
            return rc
        pid = int((guest / "run/pid").read_text())
        pidpath = Path("/proc") / str(pid)
        try:
            deadline = time.monotonic() + 450
            while time.monotonic() < deadline:
                try:
                    with OPENER.open(url + "/api/v1/system/healthz", timeout=7) as reply:
                        if reply.status == 200:
                            break
                except OSError:
                    if not pidpath.exists():
                        raise RuntimeError("Guest exited before healthz")
                time.sleep(5)
            else:
                raise RuntimeError("Guest healthz timed out")
            c = SemanticClient(url, RUNTIME, "admin", (guest / "admin-password").read_text().strip(),
                               timeout=40, target="starry")
            c.login()
            assert c.api("GET", "/api/v1/system/embodied/status")["available"] is cfg["expect_embodied"]
            host_idle()
            (out / "boot-evidence.json").write_text(json.dumps(dict(cfg, boot_time=stamp(), guest_pid=pid,
                actual_embodied=cfg["expect_embodied"], guest_cpu=1, guest_mib=4096), indent=2) + "\n")
            emit(f"{stamp()} PHASE=PREHEAT")
            preheater = """import os,runpy,sys
sys.path.insert(0,'scripts/bench')
import common
factory=common.SemanticClient
def client(*a,**k): return factory(os.environ['S3_STUDIO_URL'],*a[1:],**k)
common.SemanticClient=client
runpy.run_path('build/preheat_starry.py',run_name='__main__')"""
            rc = run([sys.executable, "-B", "-u", "-c", preheater], dict(env, S3_STUDIO_URL=url))
            if rc:
                return rc
            emit(f"{stamp()} PHASE=S3")
            key = (args.credential_file.read_text().strip() if args.credential_file
                   else os.environ["DEEPSEEK_API_KEY"])
            assert key.strip()
            command = [sys.executable, "-B", "-u", "scripts/bench/exp_a_latency.py",
                       "--target", "starry", "--stage-tag", cfg["stage"], "--studio-url", url,
                       "--runtime-url", RUNTIME, "--password-file", str(guest / "admin-password"),
                       "--out-dir", str(out), "--ready-timeout", "3600", "--exec-timeout", "600",
                       "--mode", "live-ai", "--llm-model", "deepseek-flash",
                       "--llm-base-url", cfg["model_base_url"]]
            return run(command, dict(env, DEEPSEEK_API_KEY=key), redact=key)
        finally:
            emit(f"{stamp()} PHASE=REVIEW_READY")
            deadline = time.monotonic() + args.review_seconds
            while pidpath.exists() and time.monotonic() < deadline:
                time.sleep(3)


if __name__ == "__main__":
    raise SystemExit(main())
