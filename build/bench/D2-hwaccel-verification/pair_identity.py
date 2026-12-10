"""Record Pilot PID and platform identity outside the timed foreground of a paired trial."""
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sys
import time

sys.path.insert(0, "scripts/bench")
import common


def pilot_identity(guest, root):
    if guest is None:
        ids = []
        for proc in Path("/proc").glob("[0-9]*"):
            try:
                if (proc / "comm").read_text().strip() != "semantic-pilot":
                    continue
                if not str((proc / "exe").resolve(strict=True)).startswith(str(root.resolve()) + "/"):
                    continue
                ids.append([int(proc.name), int((proc / "stat").read_text().rsplit(")",1)[1].split()[19])])
            except (OSError, ValueError):
                continue
        return sorted(ids)
    console = guest / "run/console.sock"
    pid = (guest / "run/pid").read_text().strip()
    assert os.fsencode(console) in (Path("/proc") / pid / "cmdline").read_bytes()
    tag = "D2P" + secrets.token_hex(5)
    command = ("for n in $(pidof semantic-pilot); do awk '{print \"" + tag +
               "\", $1, $22}' /proc/$n/stat; done; echo " + tag + "done")
    received = b""
    with socket.socket(socket.AF_UNIX) as sock:
        sock.connect(str(console))
        sock.settimeout(1)
        sock.sendall(("\n" + command + "\n").encode())
        until = time.monotonic() + 15
        while time.monotonic() < until:
            try:
                piece = sock.recv(8192)
            except socket.timeout:
                continue
            if not piece:
                break
            received += piece
            if re.search(rb"(?:^|\n)"+tag.encode()+rb"done\r?\n", received):
                break
    return sorted([[int(p), int(t)] for p,t in re.findall(rb"(?:^|\n)" + tag.encode() + rb" (\d+) (\d+)\r?(?=\n)", received)])


def identity(guest, root):
    try:
        cfg = json.loads((guest / "continue-run.json").read_text()) if guest else {}
        port = cfg.get("port",19300)
        c = common.SemanticClient(f"http://127.0.0.1:{port}",
                                  "http://127.0.0.1:" + str(cfg.get("physics_port",8036) if guest else 19336),
                                  "admin", (root / "admin-password").read_text().strip(),
                                  target="starry" if guest else "linux")
        c.login()
        project = c.resolve_project()
        inst = c.api("GET", f"/api/v1/projects/{project}/simulation/snapshot")["simulation"]["instance"]
        pilot = c.get_device()["pilot"]
        records = pilot_identity(guest, root)
        boot = int((guest / "run/pid").read_text()) if guest else os.stat(root / "data/semantic.db").st_ino
        return dict(status="observed" if len(records) == 1 else "missing_unique_process", platform_id=boot,
                    scene_id=inst["instance_id"], generation=inst["generation"], project=project,
                    pilot_id=pilot["instance_id"], pilot_processes=records)
    except (common.SemanticError, ValueError, KeyError, OSError, TypeError) as error:
        return dict(status="missing", error=str(error)[:230])


def same_platform(before, after):
    keys = ("platform_id", "scene_id", "project", "pilot_id", "pilot_processes")
    return (before["status"] == after["status"] == "observed" and all(before[k] == after[k] for k in keys))
