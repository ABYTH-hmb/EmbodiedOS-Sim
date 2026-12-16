"""Continue preregistered S4 trials between native series, respecting their common scene lock."""
import argparse
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import sys
import time
import traceback


def pending(work):
    from review_s4_pressure_gaps import reviewed
    rows = json.loads((work / "s4-priority-order.json").read_text())["runs"]
    superseded = {row.get("retry_of") for row in rows}
    for row in rows:
        verdict = work.parent / row["directory"] / "priority-verdict.json"
        if not verdict.is_file() or (not json.loads(verdict.read_text())["passed"]
                and row["directory"] not in superseded and not reviewed(work, row)):
            return row["directory"]
    return None


def run(work):
    sys.path[:0] = [str(work),str(work.parent / "D2-hwaccel-verification")]
    from run_live import qemu_pids
    from run_s4_priority import run as dispatch

    def state(phase, **fields):
        path=work / "s4-dispatch-state.json"
        tmp=path.with_suffix(".dispatch.tmp")
        tmp.write_text(json.dumps(dict(phase=phase,pid=os.getpid(),updated=datetime.now().astimezone().isoformat(),**fields),
                                  indent=2,ensure_ascii=False)+"\n")
        os.replace(tmp,path)

    with (work / "s4-dispatch.lock").open("a") as owner:
        try:
            fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return
        try:
            while True:
                state("waiting_for_scene",directory=pending(work))
                with (work/"formal-live-series.lock").open("a") as series, (work/"formal-live.lock").open("a") as scene:
                    fcntl.flock(series,fcntl.LOCK_EX)
                    fcntl.flock(scene,fcntl.LOCK_EX)
                    first=pending(work)
                    if first is None:
                        state("registered_order_finished")
                        return
                    if list(qemu_pids()):
                        state("occupied_guest",directory=first)
                        return
                    state("dispatching",directory=first)
                    dispatch()
                    # The next trial can only reuse the scene after the archived S4 checks.
                    transition = work / 'fixed-inode-reader-v1' / 'formal-transition.json'
                    if transition.is_file() and first in json.loads(transition.read_text())['changes']:
                        from review_fixed_inode_formal import review_registered
                        review_registered(work, first)
                    following=pending(work)
                    if first==following:
                        state("needs_review",directory=first)
                        return
                time.sleep(0.5)
        except Exception as exc:
            state("needs_review",directory=pending(work),error=type(exc).__name__,
                  source=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)])
            raise


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    args=parser.parse_args()
    run(args.work.resolve())
