"""One matched S4 supplement per group. Keep the original three calls per round."""
import argparse
from contextlib import ExitStack
from datetime import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
from types import SimpleNamespace

from run_s4_supplement_qualification import read,write,sha,stamp,PROTOCOL

SIDES=("independent","joint")
GROUPS=("Opt2","Opt1+Opt2")
VARIANTS=("opt2-feedback","opt12-cycles")
QUALS=("D2-qual-arm-opt2-feedback-r3","D2-qual-arm-opt12-cycles-r2")
TRIALS=tuple("D2-formal-s4-supplement-"+v+"-r1" for v in VARIANTS)
ORIGINALS=tuple("D2-formal-s4-candidates-"+v+"-r1" for v in VARIANTS)
COUNTED=("MoveToPosture","SetOpening","GenerateCandidates")
SRC=Path(__file__).resolve().parent


def put(path,obj):
    tmp=path.with_suffix(".new-"+str(os.getpid()))
    write(tmp,obj)
    tmp.replace(path)


def check_inputs(trial,hist,round_no,task):
    actual=read(trial/("supplement-%02d"%round_no)/(task+"-input.json"))["input"]
    old=hist[(round_no,task)]
    if task=="GenerateCandidates":
        return actual.keys()==old.keys() and all(actual[k]==old[k] for k in ("object_ref","preferred_strategy","maximum_candidates"))
    return actual==old


def historical(work,root):
    hist=read(root/"protocol.json")
    assert hist["profile"]=="matched-cohort-v1" and hist["per_group"]==30 and not hist["split_candidates_compatible"]
    for src in hist["sources"].values():
        assert sha(work.parent/src["relative"])==src["sha256"]
    path=work.parent/hist["sources"]["D2-opt1-formal"]["relative"]
    rows=[json.loads(s) for s in path.read_text().splitlines()]
    assert len(rows)==90
    calls={(r["round"],r["task"]):r["input"] for r in rows}
    assert set(calls)=={(i,k)for i in range(1,31)for k in COUNTED}
    return calls


def cells(matrix,group):
    assert matrix["profile"]=="matched-cohort-v1"
    matches=[r for r in matrix["formal_cells"] if r["group"]==group and r["experiment"]=="A/S1"
             and r["load"]=="S4" and r["case"] in COUNTED]
    assert len(matches)==3 and all(r["target"]==30 for r in matches)
    return {r["case"]:r for r in matches}


def files(work):
    return [SRC/n for n in ("native_measurement.py","native_arm_measurement.py","native_s4_matched_abilities.py",
        "native_s4_route_block.py","native_s4_candidate_observation.py","native_s4_locate_observation.py",
        "s4_buffer_host.py","s4_studio_browser.py",Path(__file__).name)]+[work/"run_camera_clock.py",work/"prepare_formal_live.py"]


def attest(work,root):
    paired=read(root/"paired-short-check.json")
    assert paired["paired"] and not paired["counted_formal"] and len(paired["checks"])==2
    checks=[]
    for idx,name in enumerate(QUALS):
        data=paired["checks"][idx]
        assert data["trial"]==name and data["qualification"] and not data["formal"]
        assert data["sha256"]==sha(work.parent/name/"measurement.json")
        base=read(work/"ce-validation/jobs"/(name+".json"))
        assert base["group"]==GROUPS[idx] and base["revision"]=="nav-v5"
        assert base["solver_seconds"]==3 and (base["vcpu"],base["mib"],base["batch_size"])==(1,4096,24)
        assert all(base[k]==v for k,v in paired["common"].items())
        assert read(root/(name+"-audit.json"))["matched_qualification"]
        assert sha(SRC/"native_arm_measurement.py")==base["source_sha256"]["native_arm_measurement.py"]
        assert sha(root/"formal-implementation/native_s4_matched_abilities.py.before")==base["source_sha256"]["native_s4_matched_abilities.py"]
        seed=read(work/"ce-validation/nav-v5"/SIDES[idx]/"seal.json")
        assert seed["verified"] and base["kernel"]==seed["kernel"] and seed["top_sha256"]==base["seed_image"]==sha(Path(seed["image"]))
        checks.append(base)
    return checks

def replay(work,trial,spec,hist):
    from native_s4_matched_abilities import TASKS,evidence
    from audit_trajectory_clock import inspect
    from native_s4_design_chain import pressure_streams
    from native_measurement import lines
    m=read(trial/"measurement.json")
    start=read(trial/"formal-start.json")
    release=read(trial/"exp_a/scene-release.json")
    assert release["guest_released"] and release["scene_released"]
    assert start["formal"]==m["formal"]==spec["formal"] and spec["directory"]==m["directory"]==trial.name
    assert start["resources"]==dict(vcpu=1,mib=4096,solver_wall_s=3,acceleration="kvm")
    assert start["load"]==m["load"]=="S4" and start["kernel"]==spec["kernel"]
    assert start["experiment"]=="A/S1" and start["scenario"]=="S1"
    assert m["group"]==spec["group"] and m["protocol"]==PROTOCOL
    assert read(trial/"seed-storage.json")["top_sha256"]==m["seed_image"]==spec["seed_image"]
    before=read(trial/"before-load.json")
    after=read(trial/"supplement-after.json")
    at_source=read(trial/"supplement-start.json")
    robot=next(g["robot"] for g in after["streams"]["gate"] if g.get("robot"))
    records=[]
    for i in range(1,spec["calls"]+1):
        folder=trial/("supplement-%02d"%i)
        for task in TASKS:
            raw=read(folder/(task+".json"))
            r=raw["row"]
            assert r["task"]==task and r["index"]==i
            assert r["invocation"]==raw["response"]["debug_id"] and r["status"]=="succeeded"
            if task in COUNTED:
                assert check_inputs(trial,hist,i,task)
            records.append(r)
    witness=dict(scene=m["scene"],generation=m["generation"],calls=records)
    assert m["scene"]==start["scene"] and read(trial/"source-request.json")["execution"]==m["setup_execution"]
    assert read(trial/"source-navigation.json")["execution"]["status"]=="completed"
    evidence(SimpleNamespace(robot_id=robot),trial,spec,witness,lines(trial/"trajectory.jsonl"),after["streams"],
          pressure_streams(trial),lines(trial/"host-command-receipts.jsonl"),before["counters"],after["counters"],
          after["setup"],at_source["counters"])
    assert all(m[k]==json.loads(json.dumps(v))for k,v in witness.items())
    clocks={name:inspect(trial/(name+".jsonl")) for name in ("navigation-trajectory","trajectory")}
    clean=not any(v["requires_review"]for v in clocks.values())
    assert len(m["rounds"])==spec["calls"] and len(records)==4*spec["calls"]
    checks=m["checks"]
    # Shared invariants cover the scene, queues and frame accounting. Preserve
    # a failed per-call load window on that call, not on the other 89 calls.
    shared=all(v for k,v in checks.items() if k!="all_rounds") and clean
    checked=[]
    for row in records:
        i=row["index"]
        name=row["task"]
        if name not in COUNTED:
            continue
        part=m["rounds"][i-1]
        assert part["index"]==i
        tests=part["checks"]
        relevant={"MoveToPosture":("posture","worker","schedule","commands"),
                  "SetOpening":("opening","commands"),"GenerateCandidates":("source","location")}[name]
        source_window=True if name!="GenerateCandidates" else records[(i-1)*4+2]["load"]["verified"]
        active=bool(row["load"]["verified"] and source_window)
        functional=all(tests[k] for k in relevant)
        folder="supplement-%02d/"%i
        inp=folder+name+"-input.json"
        checked.append(dict(directory=trial.name,guest_directory=trial.name,group=spec["group"],
                case=name,load="S4",group_round=i,formal=spec["formal"],started=read(trial/inp)["at"],
                submitted=True,passed=bool(functional and shared and active),api_status=row["status"],
                functional_verified=functional,block_verified=shared,all_four_sampled_inside=active,
                scene_released=True,invocation=row["invocation"],framework_task=row["framework_task"],
                elapsed_s=row["elapsed_s"],host_call_begin_ns=row["begin_ns"],host_call_end_ns=row["end_ns"],
                scene=m["scene"],generation=m["generation"],kernel=start["kernel"],seed=start["seed"],
                resources=start["resources"],block_queue_counts=m["counts"],trajectory=trial.name+"/trajectory.jsonl",
                submission_file=inp,terminal_file=folder+name+".json",setup_execution=m["setup_execution"],
                round_checks=tests,source_window=source_window))
    stats={}
    for key in COUNTED:
        group=[r for r in checked if r["case"]==key]
        values=[r["elapsed_s"]for r in group if r["passed"]]
        stats[key]=dict(attempted=len(group),passed=len(values),median_s=statistics.median(values)if values else None)
    report=dict(directory=trial.name,qualification=not spec["formal"],group=spec["group"],clock=clocks,
           measurement_sha=sha(trial/"measurement.json"),checks=checks,summary=stats,import_proof=m["import_proof"],
           accepted=clean and m["passed"] and all(r["passed"]for r in checked),clean_clock=clean)
    return report,checked


def register(work,trial,spec,report,rows):
    from match_cohort_rounds import checks
    assert spec["formal"] and report["clean_clock"] and len(rows)==90
    assert trial.name in TRIALS and all(r["formal"] and r["directory"]==trial.name and r["case"] in COUNTED for r in rows)
    assert len({r["invocation"]for r in rows})==90
    path=work/"formal-matrix.json"
    matrix=read(path)
    selected=cells(matrix,spec["group"])
    for key in COUNTED:
        cell=selected[key]
        entry=[r for r in rows if r["case"]==key]
        assert [r["group_round"]for r in entry]==list(range(1,31))
        assert not cell["trials"] or cell["trials"]==entry
        success=sum(r["passed"]for r in entry)
        cell.update(trials=entry,attempted=30,missing=0,passed=success,failed=30-success)
    checks(work,matrix)
    original=trial/"formal-original-calls.json"
    if original.exists():
        assert read(original)==rows
    else:
        write(original,rows)
    if read(path)!=matrix:
        write(trial/"matrix-before-supplement.json",read(path))
        matrix["updated"]=stamp()
        put(path,matrix)
    assert read(path)==matrix

def prepare(work,root,hist):
    # Move the two unstarted candidate-only entries to a dedicated pair.
    # Never touch already executed rows or the order of the other tasks.
    order=work/"s4-supplement-order.json"
    if order.exists():
        plan=read(order)
        assert plan["profile"]=="matched-cohort-v1" and plan["protocol"]==PROTOCOL
        assert [r["directory"] for r in plan["runs"]]==list(TRIALS)
        return plan
    bases=attest(work,root)
    paths=[work/n for n in ("s4-priority-order.json","s4-route-standalone-order.json")]
    before=[read(p)for p in paths]
    matrix=read(work/"formal-matrix.json")
    for group in GROUPS:
        assert all(not c["trials"]for c in cells(matrix,group).values())
    for order_data in before:
        assert [r["directory"]for r in order_data["runs"][-2:]]==list(ORIGINALS)
        assert all(r["formal"] and r["option"]=="--s4-candidates-block" for r in order_data["runs"][-2:])
    for name in ORIGINALS+TRIALS:
        assert not any(p.exists() for p in (work.parent/name,Path("/tmp")/("eos-"+name[3:]),
            work/(name+".priority.log"),work/"ce-validation/jobs"/(name+".json")))
    source={p.name:sha(p)for p in files(work)}
    jobs=[]
    for i,name in enumerate(TRIALS):
        base=bases[i]
        jobs.append(dict(base,formal=True,profile=matrix["profile"],index=1,pair=1,order_in_pair=i+1,
                    directory=name,registered=stamp(),calls=30,counted=list(COUNTED),retry_pending=False,
                    qualification=QUALS[i],source_sha256=source,measurement="30 interleaved rounds; LocateObject is source only"))
    data=dict(profile=matrix["profile"],protocol=PROTOCOL,replaced=list(ORIGINALS),runs=jobs)
    for path,old in zip(paths,before):
        bak=root/(path.name+".before-formal")
        if not bak.exists():
            write(bak,old)
        assert read(bak)==old==read(path)
    try:
        for path,old in zip(paths,before):
            new=dict(old,runs=old["runs"][:-2])
            put(path,new)
            assert read(path)==new
        put(order,data)
        assert read(order)==data
    except BaseException:
        for path,old in zip(paths,before):
            put(path,old)
        raise
    return data


def run(work,side):
    assert not sys.flags.optimize
    sys.path[:0]=[str(work),str(work.parent/"D2-hwaccel-verification")]
    from run_live import qemu_pids
    from run_s4_priority import inherited_slot
    q=work/"ce-validation"
    root=q/"reviews"/PROTOCOL
    hist=historical(work,root)
    idx=SIDES.index(side)
    name=TRIALS[idx]
    trial=work.parent/name
    guest=Path("/tmp")/("eos-"+name[3:])
    job=q/"jobs"/(name+".json")
    state=root/(name+".json")
    log=q/"runs"/(name+".log")
    finish=q/"runs"/(name+".json")
    def status(phase,**extra):
        put(state,dict(directory=name,group=GROUPS[idx],phase=phase,formal=True,pid=os.getpid(),updated=stamp(),**extra))
    with ExitStack()as stack:
        token=stack.enter_context((root/"formal.lock").open("a"))
        fcntl.flock(token,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert not any(p.exists()for p in (state,trial,guest,job,log,finish))
        if idx:
            assert read(root/(TRIALS[0]+".json"))["phase"]=="verified"
        attested=attest(work,root)
        for k,ref in enumerate(QUALS):
            rep,rows=replay(work,work.parent/ref,attested[k],hist)
            assert rep["accepted"] and len(rows)==6 and all(not r["formal"] for r in rows)
            put(root/(name+"-replay-"+SIDES[k]+".json"),rep)
        expected={p.name:sha(p) for p in files(work)}
        status("waiting_for_scene",sources=expected)
        try:
            for f in ("formal-live-series.lock","formal-live.lock"):
                lock=stack.enter_context((work/f).open("a"))
                fcntl.flock(lock,fcntl.LOCK_EX)
            assert inherited_slot()==os.getpid() and not list(qemu_pids())
            assert not (q/"priority.active").exists() and all(not p.exists()for p in (trial,guest,job,log,finish))
            assert expected=={p.name:sha(p)for p in files(work)}
            assert hist==historical(work,root)
            plan=prepare(work,root,hist)
            spec=plan["runs"][idx]
            assert spec["source_sha256"]==expected and spec["directory"]==name and spec["group"]==GROUPS[idx]
            assert spec["calls"]==30 and spec["formal"] and spec["counted"]==list(COUNTED)
            assert all(not c["trials"]for c in cells(read(work/"formal-matrix.json"),spec["group"]).values())
            match=read(work.parent/read(work/"matched-storage-state.json")["trial"]/"paired-geometry-storage.json")
            donor=Path("/tmp")/("eos-"+match[side][3:])
            assert match["matched"] and donor.is_dir()
            write(job,spec)
            cmd=[sys.executable,"-Bu",str(work/"run_camera_clock.py"),"1","--measure=arm","--formal-s4-supplement",
                 "--gate","--feedback","--reuse="+str(donor)]
            if idx:
                cmd.extend(["--combined","--cycles"])
            with log.open("x")as h:
                start=stamp()
                proc=subprocess.Popen(cmd,stdout=h,stderr=subprocess.STDOUT)
                status("running",runner_pid=proc.pid,started=start)
                code=proc.wait()
            status("checking",returncode=code,started=start)
            assert not list(qemu_pids())
            report,rows=replay(work,trial,spec,hist)
            write(root/(name+"-audit.json"),report)
            if report["clean_clock"]:
                register(work,trial,spec,report,rows)
            ok=bool(report["accepted"] and code==0)
            status("verified" if ok else "needs_review",returncode=code,passed=ok,started=start,
                   measured=report["summary"],registered=report["clean_clock"])
            write(finish,read(state))
            return ok
        except Exception as exc:
            status("needs_review",error=type(exc).__name__,submitted_files=len(list(trial.glob("supplement-??/*-input.json"))))
            raise


if __name__=="__main__":
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("side",choices=SIDES)
    raise SystemExit(0 if run(Path("build/bench/D2-opt2-integration").resolve(),parser.parse_args().side)else 1)
