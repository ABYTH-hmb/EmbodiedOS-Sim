#!/usr/bin/env python3
import json, tarfile, urllib.error, urllib.request
from pathlib import Path

repo = Path("/home/oslab/core_race/EmbodiedOS-Sim")
pw = (repo / "build/guest/admin-password").read_text().strip()
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def req(m, p, body=None, tok=None, ct="application/json"):
    h = {"Accept": "application/json"}
    if ct: h["Content-Type"] = ct
    if tok: h["Authorization"] = f"Bearer {tok}"
    with op.open(urllib.request.Request("http://127.0.0.1:3000" + p, data=body, headers=h, method=m), timeout=60) as r:
        return json.loads(r.read().decode())

tok = req("POST", "/api/v1/auth/login", json.dumps({"username": "admin", "password": pw}).encode())["token"]
existing = {(s["name"], s["version"]) for s in req("GET", "/api/v1/robot-skills", tok=tok).get("skills") or []}
print("Existing skills:", sorted(existing))

with tarfile.open(repo / "build/downloads/semantic-0.1.4-linux-x86_64.tar.gz", "r:gz") as tf:
    rel = json.load(tf.extractfile("release.json"))
    for entry in rel["robot_skills"]:
        k = (entry["name"], entry["version"])
        if k in existing:
            continue
        zbytes = tf.extractfile(entry["path"]).read()
        res = req("POST", "/api/v1/robot-skills", body=zbytes, tok=tok, ct="application/zip")
        print("Uploaded:", k, "->", (res.get("skill") or res).get("name"))

print("All skills ready:", [(s["name"], s["version"]) for s in req("GET", "/api/v1/robot-skills", tok=tok).get("skills") or []])
