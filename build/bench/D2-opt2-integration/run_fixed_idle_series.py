"""Run the preregistered fixed S2 pairs in a single shared scene and register each terminal."""
from datetime import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import time

work=Path(__file__).resolve().parent

def read(p):
    return json.loads(p.read_text())
def replace(p, data):
    tmp=p.with_suffix(".fixed.tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    tmp.replace(p)
def state(phase,**fields):
    replace(work/"fixed-idle-state.json",dict(phase=phase,observed=datetime.now().astimezone().isoformat(),**fields))

with (work/"fixed-idle-series.lock").open("a") as owner:
    fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
    state("waiting_for_scope_retest",reason="give the first corrected two-box comparison the shared scene")
    repair=work/"D2-formal-chain-idle-opt12-cycles-r1-scope-retest.json"
    while not repair.exists():
        time.sleep(5)
    if not read(repair)["passed"]:
        state("scope_retest_needs_review")
        raise SystemExit(1)
    match=read(work/"matched-storage-state.json")
    pair=read(work.parent/match["trial"]/"paired-geometry-storage.json")
    assert match["phase"]=="verified" and pair["matched"]
    spec={}
    try:
        for spec in read(work/"fixed-idle-order.json")["runs"]:
            replacements=work/"fixed-idle-launch-recovery.json"
            if replacements.exists():
                replacement=next((r for r in read(replacements)["runs"] if r["original"]==spec["directory"]),None)
                if replacement:
                    import hashlib
                    failure=read(work/replacement["launch_failure"])
                    assert failure["verified"] and not failure["submitted"] and failure["failed_directory"]==spec["directory"]
                    assert hashlib.sha256((work/failure["log"]).read_bytes()).hexdigest()==failure["sha256"]
                    spec=replacement
            target=work.parent/spec["directory"]
            state("waiting_for_scene",**spec)
            with (work/"formal-live-series.lock").open("a") as series,(work/"formal-live.lock").open("a") as scene:
                fcntl.flock(series,fcntl.LOCK_EX)
                fcntl.flock(scene,fcntl.LOCK_EX|fcntl.LOCK_NB)
                if not target.exists():
                    joint=spec["group"]=="Opt1+Opt2"
                    donor=Path("/tmp")/("eos-"+pair["joint" if joint else "independent"][3:])
                    cmd=[sys.executable,"-Bu",str(work/"run_camera_clock.py"),str(spec["pair"]),"--formal-s2-fixed",
                         "--gate","--feedback","--reuse="+str(donor)]
                    if spec.get("attempt",1)>1:cmd.append("--attempt="+str(spec["attempt"]))
                    if joint: cmd.extend(["--combined","--cycles"])
                    with (work/(target.name+".log")).open("x") as out:
                        proc=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT)
                        state("running",pid=proc.pid,**spec)
                        rc=proc.wait()
                else:
                    rc=None
                if not (target/"fixed-result.json").exists():
                    raise RuntimeError("Missing fixed terminal for "+target.name)
                terminal=read(target/"fixed-result.json")
                assert all(terminal[k]==v for k,v in spec.items())
                if terminal["submitted"]:
                    p=work/"formal-matrix.json"
                    matrix=read(p)
                    cell,=[c for c in matrix["formal_cells"] if c["group"]==spec["group"] and c["load"]=="idle"
                           and c["scenario"]=="S2" and c["experiment"]=="A/B"]
                    prior=[t for t in cell["trials"] if t["group_round"]==spec["group_round"]]
                    if prior:
                        assert prior==[terminal]
                    else:
                        cell["trials"].append(terminal)
                        cell["attempted"]=len(cell["trials"])
                        cell["passed"]=sum(r["passed"] for r in cell["trials"])
                        cell["failed"]=cell["attempted"]-cell["passed"]
                        cell["missing"]=cell["target"]-cell["attempted"]
                        matrix["updated"]=datetime.now().astimezone().isoformat()
                        replace(p,matrix)
                if not terminal["passed"] or rc not in (0,None):
                    raise RuntimeError("Inspect original fixed terminal "+target.name)
        state("verified",pairs=10)
    except Exception as e:
        state("needs_review",reason=type(e).__name__+": "+str(e)[:160],**spec)
        raise
