"""Run the registered single-box Linux controls, releasing the shared scene between rounds."""
import argparse
from datetime import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from run_board_matched_qualification import measure, read


def stamp():
    return datetime.now().astimezone().isoformat()


def state(work, series, phase, **fields):
    path=work/(series+"-state.json")
    tmp=path.with_suffix(".linux.tmp")
    tmp.write_text(json.dumps(dict(phase=phase,pid=os.getpid(),observed=stamp(),**fields),indent=2)+"\n")
    os.replace(tmp,path)


def score(directory, plan, row):
    report=measure(directory)
    base=read(directory/"result.json")
    scene=read(directory/"board-scene-before.json")
    raw=read(directory/"exp_a/result.json").get("s3_live_ai",{})
    prompt=hashlib.sha256(raw.get("prompt","").encode()).hexdigest()
    report["checks"].update(original_prompt=prompt==plan["prompt_sha256"],
                            requested_seed=base.get("requested_seed")==plan["seed"],
                            scene_layout=scene.get("layout")==plan["layout"] and scene.get("scene_key")==plan["scene_key"],
                            qualified_image=read(directory/"matched-solver-image.json").get("top_sha256")==plan["qualified_top_sha256"])
    if plan.get("input_condition")=="design-verbatim":
        report["checks"]["studio_user_message"]=bool(raw.get("initial_user_message",{}).get("verified"))
    return dict(report,passed=all(report["checks"].values()),formal=row.get("formal",True),
                submitted=(directory/"exp_a/s3-submitted.json").is_file(),group=plan["group"],
                load=plan["load"],directory=directory.name,round=row["round"],observed=stamp(),
                matched_native_originals=row["matched_native_originals"])


def run(work,series,wait_owner=False):
    os.umask(0o077)
    plan=read(work/(series+"-order.json"))
    assert read(work.parent/plan["qualification"]/"qualification.json")["passed"]
    bench=work.parent/"D2-hwaccel-verification"
    sys.path.insert(0,str(bench))
    from run_live import qemu_pids
    with (work/(series+".lock")).open("a") as owner:
        try:
            fcntl.flock(owner,fcntl.LOCK_EX if wait_owner else fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return
        for row in plan["runs"]:
            out=work.parent/row["directory"]
            receipt=out/("formal-result.json" if row.get("formal",True) else "qualification.json")
            if receipt.exists():
                if not read(receipt)["passed"]:
                    state(work,series,"needs_review",directory=out.name)
                    return
                continue
            state(work,series,"waiting_for_scene",directory=out.name)
            with (work/"formal-live-series.lock").open("a") as series_lock,(work/"formal-live.lock").open("a") as scene:
                fcntl.flock(series_lock,fcntl.LOCK_EX)
                fcntl.flock(scene,fcntl.LOCK_EX)
                if not out.exists():
                    if list(qemu_pids()):
                        state(work,series,"occupied_guest",directory=out.name)
                        return
                    state(work,series,"running",directory=out.name)
                    with (work/(out.name+".board.log")).open("x") as log:
                        subprocess.run([sys.executable,"-Bu",str(bench/"board_stock.py"),str(row["case_id"]),
                                              "--matched-solver","--formal-control",*(["--design-input"] if series=="board-design" else [])],stdout=log,stderr=subprocess.STDOUT)
                if not (out/"result.json").exists():
                    state(work,series,"needs_review",directory=out.name,reason="missing guest terminal receipt")
                    return
                report=score(out,plan,row)
                with receipt.open("x") as output:
                    json.dump(report,output,indent=2)
                state(work,series,"verified" if report["passed"] else "needs_review",directory=out.name,
                      passed=report["passed"],submitted=report["submitted"])
                if not report["passed"]:
                    return
            time.sleep(.5)
        state(work,series,"registered_rounds_completed",rounds=len(plan["runs"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("--design-input",action="store_true")
    parser.add_argument("--wait-owner",action="store_true",help="Resume incomplete work after the existing dispatcher releases its lock")
    args=parser.parse_args()
    work=args.work.resolve()
    series="board-design" if args.design_input else "board-formal"
    try:
        run(work,series,args.wait_owner)
    except Exception as error:
        import traceback
        frames=[dict(file=Path(f.filename).name,line=f.lineno) for f in traceback.extract_tb(error.__traceback__)]
        state(work,series,"needs_review",reason=type(error).__name__,frames=frames)
        raise
