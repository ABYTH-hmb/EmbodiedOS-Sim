"""Run one preregistered Linux guest control under the same scene locks as StarryOS."""
import argparse
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback


def read(path):
    return json.loads(path.read_text()) if path.exists() else {}


def measure(out):
    sys.path.insert(0,str(out.parent/"D2-hwaccel-verification"))
    from settling import calculate
    base=read(out/"result.json")
    raw=read(out/"exp_a/result.json").get("s3_live_ai",{})
    image=read(out/"matched-solver-image.json")
    diagnostic=read(out/"guest-solver-measurement.json")
    observed=read(out/"executions.json")
    track=out/"exp_a/s3-trajectory.jsonl"
    trace=[json.loads(l) for l in track.read_text().splitlines()] if track.exists() else []
    settled=calculate(track) if trace else {}
    sub=[v for t in raw.get("tasks",[]) for v in t["subtasks"] if v.get("skill_name") or v.get("execution_id")]
    ids=[s.get("execution_id") for s in sub]
    receipt_ids=[s.get("execution_id") for s in observed.get("executions",[]) if s.get("status")=="completed"]
    model=raw.get("metering") or {}
    model_ok=bool(raw.get("model")=="deepseek-flash" and raw.get("base_url")=="https://api.deepseek.com/v1" and
                  raw.get("conversation_id") and raw.get("workflow_id")==observed.get("workflow") and model.get("calls",0)>0 and model.get("total_tokens",0)>0)
    complete_tasks=all(t.get("status")=="completed" and all(st.get("status")=="completed" for st in t.get("subtasks",[]))
                       for t in raw.get("tasks",[]))
    endpoint=bool(raw.get("status")=="completed" and raw.get("observed_workflow_status")=="completed" and observed.get("status")=="completed" and complete_tasks and
                  [s.get("skill_name") for s in sub]==["semantic-navigation","grasp-object","semantic-navigation","place-object"]
                  and all(s.get("status")=="completed" for s in sub) and len(set(ids))==4 and all(ids) and set(receipt_ids)==set(ids))
    physical=raw.get("physical") or {}
    error=settled.get("final_xy_mm")
    released=bool(trace and not trace[-1]["left_contact"] and not trace[-1]["right_contact"])
    scene=read(out/"board-scene-before.json")
    generations={r.get("generation") for r in trace}
    owned=bool(trace and {r.get("instance_id") for r in trace}=={base.get("scene")} and len(generations)==1
               and None not in generations and scene.get("instance_id")==base.get("scene") and isinstance(scene.get("snapshot_generation"),int) and scene["snapshot_generation"]+1 in generations)
    motion_ok=bool(released and physical.get("max_tote_lift_m",0)>=.08 and settled.get("lifted_dual_contact_at_least_1s")
                   and settled.get("released_for_at_least_1s") and error is not None and error<=5)
    resources=bool((base.get("query-kvm") or {}).get("enabled") and len(base.get("query-cpus-fast") or [])==1 and
                   (base.get("query-memory-size-summary") or {}).get("base-memory")==4*2**30)
    solver=bool(image.get("raw_equivalent") and diagnostic.get("all_original_budget") and diagnostic.get("loaded_source_sha256")==image.get("installed_solver_sha256"))
    checks=dict(qualified_hardware=resources,live_model=model_ok,workflow=endpoint,physical=motion_ok,
                scene_and_generation=owned,solver_and_actual_budget=solver,released=bool(base.get("scene_released")))
    return dict(formal=False,passed=all(checks.values()),checks=checks,physical_pass=motion_ok,workflow=raw.get("workflow_id"),
                terminal=raw.get("observed_workflow_status"),executions=ids,scene=base.get("scene"),generation=sorted(x for x in generations if x is not None),
                model=raw.get("model"),model_calls=model.get("calls"),solver_calls=diagnostic.get("calls"),elapsed_s=raw.get("e2e_wct_s"),
                lift_m=physical.get("max_tote_lift_m"),final_xy_mm=error,held_s=settled.get("lifted_dual_contact_s"),
                settled_s=settled.get("settled_observed_s"),trajectory_samples=len(trace))


def run(work):
    os.umask(0o077)
    plan=read(work/"board-matched-order.json")
    output=work.parent/plan["directory"]
    def state(phase, **details):
        p=work/"board-matched-state.json"
        tmp=p.with_suffix(".linux.tmp")
        tmp.write_text(json.dumps(dict(phase=phase,pid=os.getpid(),directory=output.name,
                            observed=datetime.now().astimezone().isoformat(),**details),indent=2)+"\n")
        os.replace(tmp,p)
    with (work/"board-matched.lock").open("a") as single:
        try:fcntl.flock(single,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        try:
            state("waiting_for_scene")
            with (work/"formal-live-series.lock").open("a") as series,(work/"formal-live.lock").open("a") as scene:
                fcntl.flock(series,fcntl.LOCK_EX)
                fcntl.flock(scene,fcntl.LOCK_EX)
                if (output/"qualification.json").exists():
                    state("archived",passed=read(output/"qualification.json")["passed"])
                    return
                if not output.exists():
                    sys.path.insert(0,str(work.parent/"D2-hwaccel-verification"))
                    from run_live import qemu_pids
                    if list(qemu_pids()):
                        state("occupied_guest")
                        return
                    state("running")
                    with (work/"board-matched-launch.log").open("x") as log:
                        subprocess.run([sys.executable,"-Bu",str(work.parent/"D2-hwaccel-verification/board_stock.py"),"7","--matched-solver"],
                                       stdout=log,stderr=subprocess.STDOUT)
                if not (output/"result.json").exists():
                    state("needs_review",reason="no terminal guest receipt")
                    return
                report=measure(output)
                with (output/"qualification.json").open("x") as stream:json.dump(report,stream,indent=2)
                state("verified" if report["passed"] else "needs_review",passed=report["passed"])
        except Exception as error:
            state("needs_review",error=type(error).__name__,source=[(Path(f.filename).name,f.lineno) for f in traceback.extract_tb(error.__traceback__)])
            raise


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    run(parser.parse_args().work.resolve())
