"""Run an explicitly queued, independent observation retry while the original private guest is still warm."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

WORK = Path(__file__).parent
BENCH = Path("build/bench")


def complete(guest, cfg, pid):
    todo = guest/"queued-reconciliation-pair.json"
    if not todo.exists():
        return
    request=json.loads(todo.read_text())
    assert request["pid"]==pid and request["stage"]==cfg["stage"]
    assert Path(request["evidence"]).is_file()
    group="opt1" if cfg["expect_embodied"] else "fair"
    tag=f"D2-{group}-S4-reconciliation-repeat-r{int(request['repeat'])}"
    out=BENCH/tag
    log=WORK/(tag+".log")
    if not out.exists():
        start=time.time()
        with log.open("x") as runlog:
            ret=subprocess.run([sys.executable,"-Bu",str(WORK/"pairs.py"),"--guest",str(guest),"--tag",tag,
                                "--load","s4","--pairs","1"],stdout=runlog,stderr=subprocess.STDOUT)
        if not out.exists():
            raise RuntimeError("The explicitly queued verification did not publish a trial directory")
        evidence=dict(guest_pid=pid,queued_receipt=str(todo),start_unix_s=start,end_unix_s=time.time(),returncode=ret.returncode)
        (out/"verification-attempt.json").write_text(json.dumps(evidence,indent=2))
    result=out/"result.json"
    pairs=json.loads(result.read_text())["pairs"] if result.exists() else []
    good=bool(len(pairs)==1 and len(pairs[0]["rounds"])==2 and pairs[0]["load_verified"] and pairs[0]["uninterrupted"] and pairs[0]["completed_prefix"]==8)
    completion=dict(group=group,tag=tag,source_attempt=request["evidence"],guest_pid=pid,strict_pair_pass=good,result_published=result.exists())
    (out/"verification-outcome.json").write_text(json.dumps(completion,indent=2))
    print("Independent recovery observation repeat:",tag,"strict pair pass",good,flush=True)
