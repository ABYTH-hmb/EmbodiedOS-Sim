"""Queue a single nonformal two-cycle S4 supplement, between healthy trials."""
import argparse
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from contextlib import ExitStack

PROTOCOL="matched-s4-supplement-v1"


def read(p):
    return json.loads(p.read_text())


def write(p, value):
    with p.open("x") as h:
        json.dump(value,h,ensure_ascii=False,indent=2)


def stamp():
    return datetime.datetime.now().astimezone().isoformat()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(work,group,index):
    assert not sys.flags.optimize
    sys.path[:0]=[str(work),str(work.parent/"D2-hwaccel-verification")]
    from run_live import qemu_pids
    from run_s4_priority import inherited_slot
    from native_s4_matched_abilities import TASKS
    q=work/"ce-validation"
    dest=q/"reviews"/PROTOCOL
    hist=read(dest/"protocol.json")
    joint=group=="joint"
    variant="opt12-cycles" if joint else "opt2-feedback"
    tag="D2-qual-arm-"+variant+"-r"+str(index)
    trial=work.parent/tag
    job=q/"jobs"/(tag+".json")
    result=q/"runs"/job.name
    log=q/"runs"/(tag+".log")
    guest=Path("/tmp")/("eos-"+tag[3:])
    assert index>1 and all(not p.exists()for p in (guest,trial,job,log,result))
    for evidence in hist["sources"].values():
        assert sha(work.parent/evidence["relative"])==evidence["sha256"]
    assert hist["per_group"]==30
    pair=read(work.parent/read(work/"matched-storage-state.json")["trial"]/"paired-geometry-storage.json")
    donor=Path("/tmp")/("eos-"+pair[group][3:])
    assert pair["matched"] and donor.is_dir()
    base=read(q/"jobs"/("D2-qual-arm-"+variant+"-r1.json"))
    assert not base["formal"] and base["revision"]=="nav-v5" and base["load"]=="S4"
    seed=read(q/base["revision"]/group/"seal.json")
    assert seed["verified"] and seed["top_sha256"]==base["seed_image"] and seed["kernel"]==base["kernel"]
    assert Path(seed["image"]).is_file()
    assert base["solver_seconds"]==3 and (base["vcpu"],base["mib"],base["batch_size"])==(1,4096,24)
    for kind in ("arm","gripper"):
        old=work.parent/("D2-qual-"+kind+"-"+variant+"-r1")
        assert read(old/"measurement.json")["passed"] and read(old/"exp_a/scene-release.json")["guest_released"]
    code={k:sha(Path(__file__).with_name(k))for k in ("native_arm_measurement.py","native_s4_matched_abilities.py")}
    record=dict(base,directory=tag,protocol=PROTOCOL,registered=stamp(),index=index,pair=index,calls=2,controls=TASKS,
                source_sha256=code,measurement="qualification only, counted abilities 0",formal=False)
    state=dest/(tag+".json")
    def status(phase,**fields):
        tmp=state.with_suffix(".tmp")
        write(tmp,dict(directory=tag,phase=phase,pid=os.getpid(),updated=stamp(),**fields))
        tmp.replace(state)
    with ExitStack() as stack:
        lock=stack.enter_context((dest/"qualification.lock").open("a"))
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert not state.exists()
        write(dest/(tag+"-plan.json"),record)
        status("waiting_for_scene")
        try:
            for name in ("formal-live-series.lock","formal-live.lock"):
                lock=stack.enter_context((work/name).open("a"))
                fcntl.flock(lock,fcntl.LOCK_EX)
            assert inherited_slot()==os.getpid() and not list(qemu_pids())
            assert not (q/"priority.active").exists() and all(not p.exists()for p in (guest,trial,job,log,result))
            assert all(sha(Path(__file__).with_name(k))==v for k,v in code.items())
            matrix=read(work/"formal-matrix.json")
            assert matrix["profile"]==hist["profile"]=="matched-cohort-v1"
            cells=[c for c in matrix["formal_cells"] if c["group"]==base["group"] and c["load"]=="S4" and c["case"]in TASKS and c["case"]!="LocateObject"]
            assert len(cells)==3 and all(c["target"]==30 and not c["trials"]for c in cells)
            write(job,record)
            command=[sys.executable,"-Bu",str(work/"run_camera_clock.py"),str(index),"--measure=arm","--gate","--feedback","--reuse="+str(donor)]
            if joint:
                command.extend(["--combined","--cycles"])
            with log.open("x") as h:
                proc=subprocess.Popen(command,stdout=h,stderr=subprocess.STDOUT)
                started=stamp()
                status("running",runner_pid=proc.pid,started=started)
                rc=proc.wait()
            release=trial/"exp_a/scene-release.json"
            ok=bool(rc==0 and (trial/"measurement.json").exists() and read(trial/"measurement.json")["passed"]
                    and release.exists() and read(release)["guest_released"] and read(release)["scene_released"] and not list(qemu_pids()))
            status("verified" if ok else "needs_review",started=started,ended=stamp(),runner_pid=proc.pid,returncode=rc,
                   group=base["group"],formal=False,passed=ok)
            write(result,read(state))
            return ok
        except Exception as error:
            status("needs_review",error=type(error).__name__)
            raise


if __name__=="__main__":
    os.umask(0o077)
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("group",choices=("independent","joint"))
    args.add_argument("index",type=int)
    a=args.parse_args()
    raise SystemExit(0 if run(Path("build/bench/D2-opt2-integration").resolve(),a.group,a.index) else 1)
