"""Run preregistered, alternating idle Exp-B pairs with exclusive use of a single simulator."""
import argparse
from datetime import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import time

w=Path(__file__).resolve().parent

if __name__ == "__main__" and json.loads((w/"formal-matrix.json").read_text()).get("profile")=="matched-cohort-v1":
    print("Retired detailed-prompt series. Use scripts/bench/dispatch_design_s3_idle.py with the registered order.")
    raise SystemExit(0)

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--first",type=int,default=1)
parser.add_argument("--last",type=int,default=5)
parser.add_argument("--after-current",action="store_true",help="Continue after the existing series owner releases its lock")
args=parser.parse_args()
assert 1<=args.first<=args.last<=5
def read(path):
    return json.loads(path.read_text())
def replace(path, data):
    temp=path.with_suffix(".chain.tmp")
    temp.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n")
    temp.replace(path)
def mark(phase,**data):
    replace(w/"chain-series-state.json",dict(phase=phase,observed=datetime.now().astimezone().isoformat(),**data))
def register(result):
    assert result["formal"] and result["attempt"]==1
    matrix=read(w/"formal-matrix.json")
    cell,=[r for r in matrix["formal_cells"] if r["group"]==result["group"] and r["load"]=="idle" and
           r["case"]=="同客机连续两箱"]
    matching=[r for r in cell["trials"] if r["group_round"]==result["group_round"]]
    if matching:
        if matching != [result]:
            raise RuntimeError("Round already has a different original result")
        return
    if not result["submitted"]:
        return
    cell["trials"].append(result)
    cell["attempted"]=len(cell["trials"])
    cell["passed"]=sum(t["passed"] for t in cell["trials"])
    cell["failed"]=cell["attempted"]-cell["passed"]
    cell["missing"]=cell["target"]-cell["attempted"]
    matrix["updated"]=datetime.now().astimezone().isoformat()
    replace(w/"formal-matrix.json",matrix)

def run_attempt(spec, pair):
    trial=w.parent/spec["directory"]
    if not trial.exists():
        joint=spec["group"]=="Opt1+Opt2"
        donor=Path("/tmp")/("eos-"+pair["joint" if joint else "independent"][3:])
        command=[sys.executable,"-Bu",str(w/"run_camera_clock.py"),str(spec["pair"]),
                 "--formal-chain","--gate","--feedback","--reuse="+str(donor),"--attempt="+str(spec["attempt"])]
        if spec.get("review_held_route_retry"):
            command.append("--review-held-route-retry")
        if joint:
            command.extend(["--combined","--cycles"])
        with (w/(trial.name+".log")).open("x") as log:
            proc=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT)
            mark("running",pid=proc.pid,**spec)
            rc=proc.wait()
    else:
        rc=None
    if not (trial/"chain-result.json").exists():
        raise RuntimeError(f"No archived terminal for {trial.name}, exit {rc}")
    result=read(trial/"chain-result.json")
    if not all(result[k]==spec[k] for k in ("formal","group","pair","group_round","attempt","directory")):
        raise RuntimeError(f"Archived trial identity differs for {trial.name}")
    if result["passed"] and rc not in (0,None):
        raise RuntimeError(f"Successful chain with unexpected process exit {rc}: {trial.name}")
    return result

def verified_resource_wait(original):
    if original["passed"] or not original["submitted"]:
        return False
    folder=w.parent/original["directory"]
    observation=folder/"box-01/waiting-resource-observed.json"
    if not observation.exists() or not (folder/"exp_a/scene-release.json").exists():
        return False
    wait=read(observation)
    return bool(read(folder/"exp_a/scene-release.json")["guest_released"] and original["box_count"]==1
                and wait["workflow"]==original["rounds"][0]["workflow"] and not any(original["rounds"][0]["execution_ids"])
                and wait["subtask_count"]==0 and wait["approved_models"] and wait["device_model"] not in wait["approved_models"]
                and any(t["reason"]=="waiting_resource" for t in wait["tasks"]))

with (w/"chain-series.lock").open("a") as owner:
    fcntl.flock(owner,fcntl.LOCK_EX if args.after_current else fcntl.LOCK_EX|fcntl.LOCK_NB)
    mark("waiting_for_matched_storage_control",first_pair=args.first,last_pair=args.last)
    while read(w/"matched-storage-state.json")["phase"]!="verified":
        time.sleep(5)
    match=read(w/"matched-storage-state.json")
    pair=read(w.parent/match["trial"]/"paired-geometry-storage.json")
    assert pair["matched"] and pair["disk_format"]=="qcow2"
    order=read(w/"chain-idle-order.json")["runs"]
    current={}
    try:
        for spec in order:
            if not args.first<=spec["pair"]<=args.last:
                continue
            current=spec
            trial=w.parent/spec["directory"]
            mark("waiting_for_scene",**spec)
            with (w/"formal-live-series.lock").open("a") as series,(w/"formal-live.lock").open("a") as scene:
                fcntl.flock(series,fcntl.LOCK_EX)
                fcntl.flock(scene,fcntl.LOCK_EX|fcntl.LOCK_NB)
                result=run_attempt(spec,pair)
                register(result)
                subprocess.run([sys.executable,"scripts/bench/summarize_chain_pairs.py",str(w),"--save"],check=True)
                if not result["passed"]:
                    if verified_resource_wait(result):
                        reason="scope"
                    elif (trial/"proposal-timeout-reviewed.json").is_file():
                        saved=read(trial/"proposal-timeout-reviewed.json")
                        if not (saved.get("verified") and saved.get("classification")=="provider_response_header_timeout"
                                and saved["trial"]==trial.name and saved["session"]==result["rounds"][-1]["conversation"]
                                and read(trial/"exp_a/scene-release.json")["guest_released"]):
                            raise RuntimeError("Provider timeout evidence requires review")
                        reason="provider-timeout"
                    elif (trial/"box-01/held-navigation-retry-review.json").is_file():
                        review=read(trial/"box-01/held-navigation-retry-review.json")
                        if not (result["box_count"]==1 and not result["passed"] and result["rounds"][0]["physical_success"]
                                and review["workflow"]==result["rounds"][0]["workflow"] and not review["strict_gate"]
                                and review["all_dispatches_verified"] and review["route_retry_review"]["verified"]
                                and read(trial/"exp_a/scene-release.json")["guest_released"]):
                            raise RuntimeError("Held navigation evidence requires review")
                        reason="held-navigation"
                    else:
                        raise RuntimeError(f"Measured chain needs review: {trial.name}")
                    retry=dict(spec,formal=False,attempt=2,directory=trial.name+"-a2")
                    if reason=="held-navigation":
                        retry["review_held_route_retry"]=True
                    current=retry
                    reviewed=run_attempt(retry,pair)
                    replace(w/(trial.name+"-"+reason+"-retest.json"),dict(
                        original=trial.name,retest=reviewed["directory"],passed=reviewed["passed"],
                        formal_denominator_changed=False,retest_reason=reason,approval_policy=reviewed["approval_policy"],
                        boxes=[{k:b.get(k) for k in ("workflow","verified","approval_checked","first_model_compatible",
                               "replacement_approved","elapsed_s","final_xy_mm")} for b in reviewed["rounds"]]))
                    if not reviewed["passed"]:
                        raise RuntimeError("Separate chain retest requires review: "+retry["directory"])
            mark("trial_verified" if result["passed"] else "original_failed_retest_verified",**spec)
        mark("selected_pairs_verified",first_pair=args.first,last_pair=args.last)
    except Exception as exc:
        mark("needs_review",reason=type(exc).__name__+": "+str(exc)[:220],**current)
        raise
