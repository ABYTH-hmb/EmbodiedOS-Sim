"""Advance predeclared formal route pairs one at a time so other queued scenes can interleave."""
from datetime import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import time

w=Path(__file__).resolve().parent
state=w/"remaining-route-state.json"
def read(p):
    return json.loads(p.read_text())
def mark(phase,**record):
    tmp=state.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(phase=phase,updated=datetime.now().astimezone().isoformat(),**record),indent=2))
    tmp.replace(state)
low,high=map(int,sys.argv[1:])
assert 1<=low<=high<=30
with (w/"remaining-route.lock").open("a") as owner:
    fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
    mark("waiting_for_prior_work",first=low,last=high)
    try:
        # Never occupy the route or shared scene lock while earlier physical work is active.
        while True:
            candidate=read(w/"grasp-reobservation-state.json")
            prior=read(w/"s1-route-series.json")
            if prior["phase"]=="needs_review":
                raise RuntimeError("Earlier formal pair needs review")
            if (w/f"s1-route-pair-{low-1:02}.json").is_file() and candidate["phase"] in ("verified","needs_review"):
                break
            time.sleep(5)
        for pair in range(low,high+1):
            archive=w/f"s1-route-pair-{pair:02}.json"
            if archive.is_file():
                assert read(archive)["verified"]
                continue
            with (w/f"route-pair-{pair:02}-{datetime.now().strftime('%Y%m%d-%H%M%S')}.log").open("x") as log:
                p=subprocess.Popen([sys.executable,"-Bu",str(w/"run_formal_s1_route.py"),str(pair),str(pair)],
                                   stdout=log,stderr=subprocess.STDOUT)
                mark("pair_in_progress",pair=pair,pid=p.pid,last=high)
                rc=p.wait()
            if rc or not archive.is_file() or not read(archive)["verified"]:
                raise RuntimeError(f"Pair {pair} requires review, runner {rc}")
        mark("verified",first=low,last=high)
    except Exception as exc:
        prev=read(state)
        mark("needs_review",prior_phase=prev["phase"],pair=prev.get("pair"),reason=f"{type(exc).__name__}: {exc}"[:250])
        raise
