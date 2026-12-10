import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

parser = argparse.ArgumentParser(description="Attach one read-only observer after approval in an existing private S3 trial")
parser.add_argument("guest", type=Path)
parser.add_argument("run_dir", type=Path)
parser.add_argument("--preheat-log", type=Path)
parser.add_argument("--attach-seconds", type=int, default=3600)
parser.add_argument("--observer-seconds", type=int, default=9000)
a = parser.parse_args()
helpers = Path(__file__).resolve().parent
log = a.run_dir / "runner.log"
receipt = a.run_dir / "workflow-first-navigation.json"
deadline = time.monotonic() + a.attach_seconds
while time.monotonic() < deadline:
    if (a.run_dir / "result.json").exists():
        raise SystemExit("The trial produced a result before attachment. Inspect it before retrying.")
    if log.exists():
        text = log.read_text(errors="replace")
        if " ready in " in text and "running|t=" in text:
            inspect = [sys.executable, "-B", str(helpers/"inspect_owned_starry_live.py"),
                       str(a.guest), str(a.run_dir)]
            if a.preheat_log:
                inspect += ["--preheat-log", str(a.preheat_log)]
            peek = subprocess.run(inspect, capture_output=True, text=True, timeout=160)
            if peek.returncode == 0:
                data = json.loads(peek.stdout)
                if (data.get("workflow") or {}).get("status") == "running":
                    with receipt.open("x", encoding="utf-8") as f:
                        json.dump(data, f, indent=2, ensure_ascii=False)
                        f.write("\n")
                    call = [sys.executable, "-B", "-u", str(helpers/"track_owned_s3_physics.py"),
                            str(a.guest), str(a.run_dir), str(receipt),
                            "--observer-seconds", str(a.observer_seconds)]
                    raise SystemExit(subprocess.run(call).returncode)
    time.sleep(12)
raise SystemExit("Attachment window ended. Inspect trial manually.")
