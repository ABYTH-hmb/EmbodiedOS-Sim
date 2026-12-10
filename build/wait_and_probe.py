#!/usr/bin/env python3
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

repo = Path("/home/oslab/core_race/EmbodiedOS-Sim")
serial_log = repo / "build/guest/run/serial.log"
pw_file = repo / "build/guest/admin-password"
studio_url = "http://127.0.0.1:3000"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def http_json(method, path, data=None, token=None, timeout=180.0):
    headers = {"Accept": "application/json"}
    body = None
    if data is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(data).encode("utf-8")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(studio_url + path, data=body, headers=headers, method=method)
    with opener.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

print("Waiting up to 900s for StarryOS boot + Studio Gateway healthz...", flush=True)
t0 = time.monotonic()
saw_embodied = False
saw_gateway = False
saw_skills = False
health_ok = False
last_len = 0

while time.monotonic() - t0 < 900:
    if serial_log.is_file():
        txt = serial_log.read_text(encoding="utf-8", errors="replace")
        if len(txt) > last_len:
            chunk = txt[last_len:]
            last_len = len(txt)
            for line in chunk.splitlines():
                if any(k in line for k in ("embodied:", "Guest Semantic", "Guest robot skill", "PANIC", "panic", "failed", "Error", "EXT4", "starry")):
                    print(f"[serial] {line}", flush=True)
            if "embodied: devfs ready" in txt:
                saw_embodied = True
            if "Studio Gateway PID" in txt:
                saw_gateway = True
            if "Guest robot skill ready: place-object" in txt or "Guest robot skill ready: semantic-navigation" in txt:
                saw_skills = True
        if "Kernel panic" in txt or "panicked at" in txt:
            print("DETECTED KERNEL PANIC IN SERIAL LOG!", file=sys.stderr, flush=True)
            print("\n".join(txt.splitlines()[-40:]), file=sys.stderr, flush=True)
            sys.exit(2)
    try:
        res = http_json("GET", "/api/v1/system/healthz", timeout=5.0)
        if res.get("status") == "ok":
            health_ok = True
            if saw_skills or saw_gateway:
                break
    except Exception:
        pass
    time.sleep(5)

dt = time.monotonic() - t0
print(f"Boot summary ({dt:.1f}s): health_ok={health_ok}, embodied={saw_embodied}, gateway={saw_gateway}, skills={saw_skills}", flush=True)
if not health_ok:
    if serial_log.is_file():
        print("=== SERIAL TAIL ===", flush=True)
        print("\n".join(serial_log.read_text(encoding="utf-8", errors="replace").splitlines()[-50:]), flush=True)
    sys.exit(1)

pw = pw_file.read_text(encoding="utf-8").strip()
print("Logging into Guest Studio (up to 300s)...", flush=True)
t_login = time.monotonic()
login = http_json("POST", "/api/v1/auth/login", {"username": "admin", "password": pw}, timeout=300.0)
token = login["token"]
print(f"Login OK in {time.monotonic() - t_login:.1f}s", flush=True)

st = http_json("GET", "/api/v1/system/embodied/status", token=token, timeout=30.0)
print("EMBODIED_STATUS:", json.dumps(st, ensure_ascii=False), flush=True)
if not st.get("available"):
    print("ERROR: /dev/embodied not available!", file=sys.stderr)
    sys.exit(3)

c0 = http_json("POST", "/api/v1/system/embodied/vision-check", {"captured_ns": 0}, token=token, timeout=30.0)
c_fresh = http_json("POST", "/api/v1/system/embodied/vision-check", {"captured_ns": c0["checked_ns"]}, token=token, timeout=30.0)
time.sleep(1.7)
c_stale = http_json("POST", "/api/v1/system/embodied/vision-check", {"captured_ns": c0["checked_ns"]}, token=token, timeout=30.0)
print("VISION_CHECK_T0:", json.dumps(c0), flush=True)
print("VISION_CHECK_FRESH:", json.dumps(c_fresh), flush=True)
print("VISION_CHECK_STALE:", json.dumps(c_stale), flush=True)
assert c_fresh.get("allowed") is True
assert c_stale.get("allowed") is False
print("GUEST_BOOT_AND_EMBODIED_PROBE_OK", flush=True)
