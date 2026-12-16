"""Run complete predeclared idle PlanRoute pairs serially and persist each observed outcome."""
from datetime import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys

w = Path(__file__).resolve().parent
bench = w.parent
def read(path):
    return json.loads(path.read_text())
def replace(path, value):
    temp = path.with_suffix(".s1-route.tmp")
    temp.write_text(json.dumps(value,indent=2,ensure_ascii=False)+"\n")
    temp.replace(path)
def now():
    return datetime.now().astimezone().isoformat()
state = w / "s1-route-series.json"
order = read(w / "s1-route-order.json")["runs"]
low, high = map(int, sys.argv[1:])
assert 1 <= low <= high <= 30

def register(result):
    matrix = w / "formal-matrix.json"
    data = read(matrix)
    cell, = [c for c in data["formal_cells"] if c["group"] == result["group"] and c["load"] == "idle" and c["case"] == "PlanRoute"]
    if any(r["directory"] == result["directory"] for r in cell["trials"]):
        assert any(r == result for r in cell["trials"])
        return
    assert cell["attempted"] == len(cell["trials"]) < cell["target"]
    cell["trials"].append(result)
    cell["attempted"] += 1
    cell["passed" if result["passed"] else "failed"] += 1
    cell["missing"] = cell["target"]-cell["attempted"]
    data["updated"] = now()
    replace(matrix,data)

def run(row):
    base = bench / row["directory"]
    dest = base
    attempt = 1
    while (dest/"startup-failure.json").is_file():
        prior = read(dest/"startup-failure.json")
        assert prior["ability_submitted"] is False and not (dest/"s1-api.json").exists()
        attempt += 1
        dest = base.with_name(base.name+f"-a{attempt}")
    row = dict(row,directory=dest.name,attempt=attempt)
    if (dest/"s1-result.json").is_file():
        result = read(dest/"s1-result.json")
        released = read(dest/"exp_a/scene-release.json")
        assert result["passed"] and released["guest_released"] and released["scene_released"]
        assert all(result[k]==value for k,value in row.items())
        register(result)
        return result
    guest = Path("/tmp") / ("eos-"+row["directory"][3:])
    if dest.exists() or guest.exists():
        raise RuntimeError(f"Existing run requires review: {dest.name}")
    joint = row["group"] == "Opt1+Opt2"
    flags = ["--combined","--cycles"] if joint else []
    donor = "/tmp/eos-opt12-cycles-r1" if joint else "/tmp/eos-opt2-feedback-r1"
    with (w / (dest.name+".log")).open("x") as log:
        p = subprocess.Popen([sys.executable,"-Bu",str(w/"run_camera_clock.py"),str(row["group_round"]),
                            f"--attempt={attempt}","--formal-s1-route","--reclaim-kernel","--gate","--feedback","--reuse="+donor,*flags],
                            stdout=log,stderr=subprocess.STDOUT)
        replace(state,dict(phase="running",observed=now(),pid=p.pid,**row))
        rc = p.wait()
    path = dest/"s1-result.json"
    if path.is_file():
        result = read(path)
        assert all(result[k]==value for k,value in row.items())
        register(result)
    else:
        raise RuntimeError(f"{dest.name} has no measured result (runner {rc})")
    release = read(dest/"exp_a/scene-release.json")
    if rc or not (result["passed"] and release["guest_released"] and release["scene_released"]):
        raise RuntimeError(f"{dest.name} needs review (runner {rc})")
    return result

with (w/"s1-route-series.lock").open("a") as own:
    fcntl.flock(own,fcntl.LOCK_EX | fcntl.LOCK_NB)
    replace(state,dict(phase="waiting_for_scene",observed=now(),first_pair=low,last_pair=high))
    try:
        with (w/"formal-live-series.lock").open("a") as series,(w/"formal-live.lock").open("a") as shared:
            fcntl.flock(series,fcntl.LOCK_EX)
            fcntl.flock(shared,fcntl.LOCK_EX | fcntl.LOCK_NB)
            validation = read(w/"reclaim-validation-state.json")
            assert validation["phase"]=="verified", "Full native regression requires review"
            for n in range(low,high+1):
                rows = [run(row) for row in order if row["pair"]==n]
                assert len(rows)==2 and rows[0]["group"]!=rows[1]["group"] and rows[0]["kernel"]==rows[1]["kernel"]
                assert rows[0]["scene"]!=rows[1]["scene"] and rows[0]["seed"]==rows[1]["seed"] and rows[0]["invocation"]!=rows[1]["invocation"]
                archive=w/f"s1-route-pair-{n:02}.json"
                report=dict(pair=n,verified=True,trials=rows)
                if archive.is_file():
                    assert read(archive)==report
                else:
                    with archive.open("x") as stream:
                        json.dump(report,stream,indent=2)
                subprocess.run([sys.executable,"scripts/bench/summarize_s1_route_pairs.py",str(w),"--save"],check=True)
                subprocess.run([sys.executable,"scripts/bench/summarize_s1_capabilities.py",str(w),"--save"],check=True)
            replace(state,dict(phase="selected_pairs_verified",first_pair=low,last_pair=high,observed=now()))
    except Exception as error:
        last = read(state)
        last.update(phase="needs_review",observed=now(),reason=f"{type(error).__name__}: {error}"[:300])
        replace(state,last)
        raise
