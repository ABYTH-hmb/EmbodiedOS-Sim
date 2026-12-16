import argparse
import datetime
import json
import pathlib
import re
import secrets
import socket
import time

p = argparse.ArgumentParser(description="Read IK diagnostics from the owned guest console")
p.add_argument("guest", type=pathlib.Path)
p.add_argument("--save", type=pathlib.Path)
args = p.parse_args()
guest = args.guest.resolve()
task = json.loads((guest / "continue-run.json").read_text())
pid = int((guest / "run/pid").read_text())
console = guest / "run/console.sock"
cmdline = (pathlib.Path("/proc") / str(pid) / "cmdline").read_bytes()
assert str(console).encode() in cmdline
nonce = secrets.token_hex(6)
begin = ("EOS_IK_BEGIN_" + nonce).encode()
end = ("EOS_IK_END_" + nonce).encode()
module = "/opt/embodied-platform/robot-bundles/r1pro-mujoco-0.5.0-dev/python/venv/lib/python3.13/site-packages/semantic_robot_sdk_r1pro/providers/local_kinematics.py"
command = f"printf '\\n{begin.decode()}\\n'; sha256sum {module}; "
command += "test -f /etc/embodied-platform/trace-ik-stop && echo MARKER_PRESENT; "
command += "test ! -f /tmp/embodied-ik-stop-cause.jsonl || cat /tmp/embodied-ik-stop-cause.jsonl; "
command += f"printf '{end.decode()}\\n'"
with socket.socket(socket.AF_UNIX) as channel:
    channel.settimeout(2)
    channel.connect(str(console))
    channel.sendall(("\n" + command + "\n").encode())
    received = b""
    cutoff = time.monotonic() + 30
    while time.monotonic() < cutoff:
        try:
            received += channel.recv(32768)
        except socket.timeout:
            continue
        lines = received.splitlines()
        if end in lines:
            break
assert begin in lines and end in lines and lines.index(begin) < lines.index(end), "Missing scoped console response"
body = lines[lines.index(begin) + 1:lines.index(end)]
assert any(x.startswith(task["diagnostic_sha256"].encode() + b" ") for x in body)
assert b"MARKER_PRESENT" in body
records = [json.loads(x) for x in body if x.startswith(b'{"version":')]
receipt = {"time": datetime.datetime.now().astimezone().isoformat(), "guest_pid": pid,
           "module_matches": True, "marker_present": True, "records": records}
if args.save:
    with args.save.open("x") as file:
        json.dump(receipt, file, indent=2)
        file.write("\n")
print("Module and marker verified; solver rows:", len(records))
for row in records[-10:]:
    print({key: row.get(key) for key in ("pid", "arms", "budget_s", "stop_cause",
          "numeric_iterations", "deadline_stops", "stagnation_stops", "pose_convergences", "elapsed_ns")})
