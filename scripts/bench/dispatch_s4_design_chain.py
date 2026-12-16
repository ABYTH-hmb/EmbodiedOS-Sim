"""Dispatch S4 two-box trials only at an unoccupied, locked scene boundary."""
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def read(p):
    return json.loads(p.read_text()) if p.is_file() else {}


def status(work, row, phase, **fields):
    path=work/"design-s4-chain-state.json"
    tmp=path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(dict(directory=row["directory"],group=row["group"],formal=row["formal"],phase=phase,
                    observed=datetime.now().astimezone().isoformat(),**fields),indent=2))
    tmp.replace(path)


def register(work,trial):
    verdict=read(trial/"design-s4-chain.json")
    if not verdict.get("formal") or not verdict.get("submitted"):
        return
    if not read(trial/"exp_a/scene-release.json").get("guest_released"):
        return
    path=work/"formal-matrix.json"
    matrix=read(path)
    cell,=[c for c in matrix["formal_cells"] if c["group"]==verdict["group"] and c["case"]=="同客机连续两箱" and c["load"]=="S4"]
    row=dict(group=verdict["group"],directory=trial.name,group_round=verdict["pair"],formal=True,
             passed=verdict["passed"],input_condition=verdict["input_condition"],box_count=len(verdict["rounds"]),
             workflows=[r.get("workflow") for r in verdict["rounds"]],
             successful_boxes=sum(bool(r.get("verified")) for r in verdict["rounds"]),
             evidence="design-s4-chain.json")
    original=[r for r in cell["trials"] if r["group_round"]==row["group_round"]]
    if original:
        assert original==[row]
        return
    cell["trials"].append(row)
    cell["attempted"]=len(cell["trials"])
    cell["passed"]=sum(r["passed"] for r in cell["trials"])
    cell["failed"]=cell["attempted"]-cell["passed"]
    cell["missing"]=cell["target"]-cell["attempted"]
    assert cell["missing"]>=0
    matrix["updated"]=datetime.now().astimezone().isoformat()
    tmp=path.with_suffix(".s4chain.tmp")
    tmp.write_text(json.dumps(matrix,indent=2,ensure_ascii=False));tmp.replace(path)


def launch(work,row):
    sys.path[:0]=[str(work),str(work.parent/"D2-hwaccel-verification")]
    from run_live import qemu_pids
    from run_s4_priority import inherited_slot
    if not inherited_slot():
        raise RuntimeError("Both scene locks are required for a native launch")
    trial=work.parent/row["directory"]
    receipt=trial/"design-s4-chain.json"
    if receipt.exists():
        register(work,trial)
        return bool(read(receipt)["passed"] and read(trial/"exp_a/scene-release.json").get("guest_released"))
    if trial.exists() or list(qemu_pids()):
        status(work,row,"needs_review",reason="existing guest or trial directory")
        return False
    if not all(read(work.parent/p).get("passed") for p in row["prerequisites"]):
        status(work,row,"waiting_for_qualification")
        return False
    pair=read(work.parent/read(work/"matched-storage-state.json")["trial"]/"paired-geometry-storage.json")
    joint=row["group"]=="Opt1+Opt2"
    donor=Path("/tmp")/("eos-"+pair["joint" if joint else "independent"][3:])
    args=[sys.executable,"-Bu",str(work/"run_camera_clock.py"),str(row["pair"]),"--s4-design-chain",
          "--gate","--feedback","--reuse="+str(donor)]
    if joint:args+=["--combined","--cycles"]
    if not row["formal"]:args.append("--qualification-chain")
    with (work/(trial.name+".chain.log")).open("x") as log:
        proc=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT)
        status(work,row,"running",runner_pid=proc.pid)
        rc=proc.wait()
    register(work,trial)
    ok=rc==0 and read(receipt).get("passed") and read(trial/"exp_a/scene-release.json").get("guest_released")
    status(work,row,"verified" if ok else "needs_trial_review",returncode=rc)
    return bool(ok)


def before_primary(work,name):
    plan=read(work/"design-s4-chain-order.json")
    row=next((r for r in plan.get("runs",[]) if r.get("before_primary")==name),None)
    if row is None or (work.parent/row["directory"]/"design-s4-chain.json").is_file():
        return
    sys.path.insert(0,str(work))
    from run_s4_priority import inherited_slot
    if not inherited_slot():
        return
    started=datetime.now().astimezone().isoformat()
    passed=launch(work,row)
    # Only this separately registered experiment uses the interval. The primary run
    # still opens its own image, scene, and clocks after all chain hardware is released.
    from run_live import qemu_pids
    if list(qemu_pids()):
        raise RuntimeError("A guest still owns the scene after the chain")
    path=work/(name+".chain-boundary.json")
    if not path.exists():
        path.write_text(json.dumps(dict(before_primary=name,chain=row["directory"],chain_passed=passed,
                        started=started,ended=datetime.now().astimezone().isoformat()),indent=2))


def series(work):
    rows=read(work/"design-s4-chain-order.json")["runs"]
    with (work/"design-s4-chain-dispatch.lock").open("a") as own:
        try:fcntl.flock(own,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        for row in rows:
            for ref in row["prerequisites"]:
                while not (work.parent/ref).is_file():time.sleep(10)
                if not read(work.parent/ref).get("passed"):
                    status(work,row,"needs_qualification_review")
                    return
            if not (work.parent/row["directory"]).exists():
                status(work,row,"waiting_for_scene")
            with (work/"formal-live-series.lock").open("a") as series_lock,(work/"formal-live.lock").open("a") as scene:
                fcntl.flock(series_lock,fcntl.LOCK_EX)
                fcntl.flock(scene,fcntl.LOCK_EX)
                if not launch(work,row):return
            time.sleep(.5)
        status(work,rows[-1],"completed")


if __name__=="__main__":
    os.umask(0o077)
    series(Path(sys.argv[1]).resolve())
