import argparse
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, "scripts/bench")
from common import SemanticClient

parser = argparse.ArgumentParser()
parser.add_argument("--guest", type=Path, required=True)
parser.add_argument("--previous", type=Path, required=True)
parser.add_argument("--tag", required=True)
parser.add_argument("--base-url", required=True)
parser.add_argument("--credential-file", type=Path, required=True)
args = parser.parse_args()
cfg = json.loads((args.guest / "continue-run.json").read_text())
previous = args.previous
old = json.loads((previous / "result.json").read_text())["s3_live_ai"]
assert old["status"] == "error" and not old.get("workflow_id")
port = cfg["port"]
studio = f"http://127.0.0.1:{port}"
runtime = "http://127.0.0.1:8036"
c = SemanticClient(studio, runtime, "admin", (args.guest / "admin-password").read_text().strip(), timeout=25, target="starry")
c.login()
d = c.get_device()
assert d["status"] == "idle" and not d.get("current_execution_id")
assert len([s for s in d.get("installed_skills", []) if s.get("enabled")]) >= 3
scene = c.runtime("GET", "/api/v1/runtime")["active_instance_id"]
assert scene and "PREHEAT_OK instance_id=" + scene in (previous / "runner.log").read_text()
key = args.credential_file.read_text().strip()
assert key
os.umask(0o077)
out = Path("build/bench") / args.tag / "exp_a"
out.mkdir(exist_ok=False, parents=True)
(out / "boot-evidence.json").write_bytes((previous / "boot-evidence.json").read_bytes())
command = [sys.executable, "-B", "-u", "scripts/bench/exp_a_latency.py",
           "--target", "starry", "--stage-tag", args.tag, "--studio-url", studio,
           "--runtime-url", runtime, "--password-file", str(args.guest / "admin-password"),
           "--out-dir", str(out), "--ready-timeout", "3600", "--exec-timeout", "600",
           "--mode", "live-ai", "--llm-model", "deepseek-flash", "--llm-base-url", args.base_url]
with (out / "runner.log").open("x", buffering=1) as log:
    log.write(datetime.datetime.now().astimezone().isoformat() + f" PHASE=S3; reused idle scene {scene}\n")
    with subprocess.Popen(command, env=dict(os.environ, DEEPSEEK_API_KEY=key), text=True,
                          errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as p:
        for line in p.stdout:
            line = line.replace(key, "[REDACTED]")
            log.write(line)
            print(line, end="", flush=True)
        raise SystemExit(p.wait())
