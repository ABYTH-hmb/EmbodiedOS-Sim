"""Collect Exp-D evidence outside the original resident benchmark's timed intervals."""
from pathlib import Path
import collections
import json
import math
import os
import subprocess
import sys
import time
import traceback

from common import SemanticClient, TrajectorySampler
from release_native_trial import release_native_trial
from studio_host_power import collect

LABELS = ("navigation.PlanRoute", "object_perception.LocateObject", "robot_state.GetRobotState")
DEADLINES = (1000, 1000, 500)


def read(p):
    return json.loads(p.read_text())


def save(p, obj):
    with p.open("x") as h:
        json.dump(obj, h, ensure_ascii=False, indent=2, allow_nan=False)


def review_direct(root, spec):
    report = read(root/"direct/result.json")
    assert report["group"]==spec["directory"] and report["iters"]==spec["iterations"]
    assert report["source"]=="guest-local official framework"
    trial = report["platform"]
    assert set(trial)=={"idle","s4"}
    result = {}
    ids = set()
    for mode in ("idle","s4"):
        r = trial[mode]
        assert r["via"]=="direct" and r["concurrency"]==3 and r["load"]==mode
        assert r["iters"]==spec["iterations"] and r["total_calls"]==len(r["samples"])==3*spec["iterations"]
        assert r["finished_ns"]>r["started_ns"]
        assert not r["deadline_misses"]<0
        counts = collections.Counter()
        for i, sample in enumerate(r["samples"]):
            j = i%3
            assert sample["round"]==1+i//3 and sample["label"]==LABELS[j] and sample["load"]==mode
            assert sample["budget_ms"]==DEADLINES[j]
            assert math.isfinite(sample["elapsed_ms"]) and sample["elapsed_ms"]>=0
            assert sample["deadline_miss"]==(not sample["ok"] or sample["elapsed_ms"]>DEADLINES[j])
            assert sample["terminal"] in ("failed","completed","stopped","canceled","succeeded")
            assert sample["ok"]==(sample["terminal"] in ("completed","succeeded"))
            assert sample["task_id"] and sample["task_id"] not in ids
            ids.add(sample["task_id"])
            counts["ok"]+=int(sample["ok"])
            counts["miss"]+=int(sample["deadline_miss"])
        assert counts["ok"]==r["ok_calls"] and counts["miss"]==r["deadline_misses"]
        if mode=="s4":
            rec=r["interference_receipt"]
            a,z=rec["before"],rec["latest_during"]
            def alive(b):
                return b["alive_cpu_workers"]==4 and b["alive_memory_workers"]==1 and min(b[k]for k in ("plan_ok","snapshots","glb_ok"))>0
            verified=(alive(a) and alive(z) and all(z[k]>a[k] for k in ("plan_ok","snapshots")) and
                      (z["glb_stream_bytes"]>a["glb_stream_bytes"] or z["glb_ok"]>a["glb_ok"]) and 0<=rec["heartbeat_age_s"]<30)
            assert verified==rec["verified"]
        else:
            verified="interference_receipt" not in r
        result[mode]=dict(ok=r["ok_calls"],calls=r["total_calls"],misses=r["deadline_misses"],verified=verified,
                          timings=[r["started_ns"],r["finished_ns"]])
    assert result["idle"]["timings"][1]<result["s4"]["timings"][0]
    return result


def retain_shutdown_evidence(w,guest,root):
    """Hold a read-only reference after measurement. Read only after QEMU has exited."""
    import contextlib
    import stat
    import hashlib
    evidence = dict(start=time.monotonic_ns(), read_only=True)
    with contextlib.ExitStack() as guard:
        handles = {}
        try:
            assert (root / "measurement.json").exists()
            identity = read(root / "qemu-identity.json")
            pid = int((guest / "run/pid").read_text())
            assert pid == identity["pid"] == read(root / "formal-start.json")["guest_pid"]
            drive = identity["seed_drive"]
            assert drive["snapshot"] == "on" and drive["file"] == str(guest / "seed.img")
            assert os.fsencode(guest / "seed.img") in Path(f"/proc/{pid}/cmdline").read_bytes()
            for fd in Path(f"/proc/{pid}/fd").iterdir():
                try:
                    name = os.readlink(fd)
                    if not name.endswith(" (deleted)") or not name.startswith(("/tmp/", "/var/tmp/", "/dev/shm/")):
                        continue
                    meta = fd.stat()
                    if not stat.S_ISREG(meta.st_mode) or meta.st_uid != os.getuid() or meta.st_size < 65536:
                        continue
                    if meta.st_ino in handles:
                        continue
                    handle = guard.enter_context(fd.open("rb",buffering=0))
                    assert os.fstat(handle.fileno()).st_ino == meta.st_ino
                    handles[meta.st_ino] = handle
                except FileNotFoundError:
                    continue
            evidence.update(candidates=len(handles),before_release=time.monotonic_ns())
        except Exception as exc:
            evidence["capture_error"] = type(exc).__name__
        finally:
            release_native_trial(w,guest,root)
        try:
            released = read(root/"exp_a/scene-release.json")
            assert released["guest_released"] and released["guest_pid"] == pid
            assert not Path(f"/proc/{pid}").exists()
            evidence.update(after_release=time.monotonic_ns(),graceful="shutdown_fallback" not in released)
            picked=[]
            for inode, handle in handles.items():
                header = os.pread(handle.fileno(),32,0)
                if header[:4]==b"QFI\xfb" and int.from_bytes(header[24:32],"big")==8589934592:
                    picked.append((inode,handle))
            evidence["matched"]=len(picked)
            (inode,source),=picked
            size=os.fstat(source.fileno()).st_size
            assert 0 < size < 2**30
            dest=guest/"run/observed-shutdown.qcow2"
            digest=hashlib.sha256()
            with os.fdopen(os.open(dest,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),"wb")as target:
                source.seek(0)
                for chunk in iter(lambda:source.read(1024*1024), b""):
                    target.write(chunk)
                    digest.update(chunk)
            assert size==dest.stat().st_size
            evidence.update(inode=inode,size=size,digest=digest.hexdigest(),end=time.monotonic_ns())
        except Exception as exc:
            evidence["offline_error"] = type(exc).__name__
        save(root/"private-shutdown.json",evidence)

def main(w,guest):
    sys.path.insert(0,str(w))
    from postcompare_parallel_receipts_v98c import read_receipts
    cfg=read(guest/"continue-run.json")
    root=w.parent/cfg["stage"]
    spec=read(w/"ce-validation/jobs"/(root.name+".json"))
    verdict=dict(directory=root.name,group=spec["group"],formal=spec["formal"],design="D",passed=False)
    try:
        start=read(root/"formal-start.json")
        assert spec["protocol"]=="matched-parallel-v1" and spec["design"]==start["experiment"]=="D"
        assert start["kernel"]==spec["kernel"] and start["gate"]=="kernel" and not start["delay_ms"]
        assert start["resources"]==dict(vcpu=1,mib=4096,solver_wall_s=3,acceleration="kvm")
        assert start["formal"]==spec["formal"] and spec["load"]=="idle+s4"
        joint=spec["group"]=="Opt1+Opt2"
        assert joint==("periodic-control-accounting" in cfg["mechanisms"])==("ability-scheduler" in cfg["mechanisms"])
        client=SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:"+str(cfg["physics_port"]),
            "admin",(guest/"admin-password").read_text().strip(),target="starry",timeout=40)
        client.login()
        client.instance_id=start["scene"]
        channels=("gate","vision","scheduler","accel","state-read","parallel-time")
        offsets={k:len(read_receipts(guest,k)) for k in channels}
        save(root/"offsets.json",offsets)
        before=client.get_embodied_status()["counters"]
        save(root/"counters-before.json",before)
        sampler=TrajectorySampler(client,root/"trajectory.jsonl",hz=25)
        sampler.start()
        begin=time.time_ns()
        try:
            time.sleep(.5)
            cmd=[sys.executable,"-Bu",str(w/spec["probe"]),str(guest),str(root/"direct"),"--resident","--iters",str(spec["iterations"])]
            save(root/"probe-start.json",dict(start=begin,iterations=spec["iterations"]))
            proc=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            save(root/"probe-end.json",dict(rc=proc.returncode,end=time.time_ns()))
            time.sleep(.5)
        finally:
            sampler.stop()
        end=time.time_ns()
        after=client.get_embodied_status()["counters"]
        save(root/"counters-after.json",after)
        power=collect(begin,end)
        save(root/"host-power.json",power)
        streams={}
        for k in channels:
            streams[k]=read_receipts(guest,k,skip_lines=offsets[k])
            save(root/(k+"-window.json"),streams[k])
        trace=[json.loads(l) for l in (root/"trajectory.jsonl").read_text().splitlines()if l.strip()]
        assert trace and all(x["instance_id"]==start["scene"] and x["generation"]==start["generation"] for x in trace)
        mm=max(1000*math.dist(x["base_pos"],trace[0]["base_pos"]) for x in trace)
        commands=root/"host-command-receipts.jsonl"
        no_motion=not commands.exists() or not commands.read_text().strip()
        delta={k:after[k]-before[k]for k in ("accel_terminal","accel_worker_grants","accel_worker_finishes",
            "buffer_imported_objects","vision_frame_accepts","vision_frame_rejects","registration_rejects")}
        balanced=all(after[k]==before[k]for k in ("buffer_objects","buffer_closing_bytes","buffer_used_sensor",
            "accel_used_slots","registered","buffer_job_leases"))
        verdict.update(stream_sizes={k:len(x)for k,x in streams.items()},counters=delta,trajectory_samples=len(trace),
            max_base_mm=mm,no_motion=no_motion,balanced=balanced,scene=start["scene"])
        assert not proc.returncode
        observed=review_direct(root,spec)
        verdict.update(by_load=observed)
        plans=2*spec["iterations"]
        sched=streams["scheduler"]
        checks=dict(continuous=power["verified"] and power["uninterrupted"],balanced=balanced,
            no_motion=no_motion and mm<.1,pressure=all(t["verified"]for t in observed.values()),
            calls=all(t["ok"]==t["calls"] for t in observed.values()),
            accel=delta["accel_terminal"]==delta["accel_worker_grants"]==delta["accel_worker_finishes"]>=plans and len(streams["accel"])>=plans,
            gate=delta["vision_frame_accepts"]>=plans and not delta["vision_frame_rejects"] and
                 delta["buffer_imported_objects"]>=plans and len(streams["gate"])>=plans,
            scheduling=(not sched if not joint else len(sched)>=plans and all(x["registered"] and x["unregistered"] for x in sched)))
        verdict.update(checks=checks,passed=all(checks.values()))
    except Exception as exc:
        verdict.update(error=type(exc).__name__,frames=[(Path(x.filename).name,x.lineno)for x in traceback.extract_tb(exc.__traceback__)])
    finally:
        save(root/"measurement.json",verdict)
        if not (root/"exp_a/scene-release.json").is_file():
            retain_shutdown_evidence(w,guest,root)
    return verdict["passed"]


if __name__=="__main__":
    raise SystemExit(0 if main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()) else 1)
