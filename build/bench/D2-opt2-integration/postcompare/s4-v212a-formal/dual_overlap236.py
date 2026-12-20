"""Verify four simultaneous native-platform loads and the physical result of one fixed workflow."""
import argparse
import json
from pathlib import Path



def locked_pair(path,machine):
    start=read(path/'formal-start.json')
    return (start['kernel']=='5541b1886edefa4faf0baaf437831e661e27640f7b9364f91bd050d1f39bab96' and start['resources']=={'vcpu': 2, 'mib': 4096, 'acceleration': 'kvm', 'solver_wall_s': 3}
            and machine['kvm_vm_open'] is True and machine['launch_flags']=={'-machine': 'q35', '-accel': 'kvm', '-cpu': 'host,+invtsc', '-smp': '2', '-m': '4G'}
            and machine['vcpu_handles']==['0','1']
            and read(path/'exp_a/boot-evidence.json')['guest_cpu']==2
            and read(path/'qemu-identity.json')['vcpu_handles']==['0','1']
            and read(path/'exp_a/measured-vcpus.json')['vcpu_handles']==['0','1'])

def read(path):
    return json.loads(path.read_text())


def reports(path):
    with path.open() as handle:
        return [json.loads(line) for line in handle if line.strip()]


def common_activity(step, streams):
    begin, end = step["submit_monotonic_ns"], step["terminal_observed_monotonic_ns"]
    samples = {k:[r for r in rows if begin <= r.get("host_request_ns",r["host_received_ns"])
                  and r["host_received_ns"] <= end] for k,rows in streams.items()}
    evidence = dict(execution=step["execution_id"],skill=step["skill_name"],step_ns=[begin,end],
                    samples={k:len(rows) for k,rows in samples.items()},verified=False)
    if any(len(rows)<4 for rows in samples.values()):
        return evidence
    # Both ends come from the host monotonic clock. A sample used for browser progress
    # must have its complete request/response inside the common interval.
    lo=max(rows[0]["host_received_ns"] for rows in samples.values())
    hi=min(rows[-1].get("host_request_ns",rows[-1]["host_received_ns"]) for rows in samples.values())
    evidence["common_host_ns"]=[lo,hi]
    inside={k:[r for r in rows if lo<=r.get("host_request_ns",r["host_received_ns"]) and
               r["host_received_ns"]<=hi] for k,rows in samples.items()}
    if any(len(rows)<3 for rows in inside.values()):return evidence
    cpu=inside["cpu"]
    cpu_totals={}
    for index in range(4):
        observed={r["wall_ns"]:r for row in cpu for r in row["workers"] if r["worker"]==index
                  and cpu[1]["guest_ns"]<=r["wall_ns"]<=cpu[-1]["guest_ns"]}
        if len(observed)<2:continue
        a,b=observed[min(observed)],observed[max(observed)]
        if b["batches"]>a["batches"]:
            cpu_totals[index]=(b["cpu_ns"]-a["cpu_ns"])/1e9
    bg=inside["planning"]
    jobs=[j for row in bg for j in row["events"]
          if bg[1]["guest_ns"]<=j["begin_ns"]<j["end_ns"]<=bg[-1]["guest_ns"] and
          j.get("reaped") and j["terminal"]==3 and j["cpu_ns"]>0]
    buffers=inside["buffer"]
    buffer_rejects=buffers[-1]["edquot"]-buffers[1]["edquot"]
    browser=inside["browser"]
    counts={k:browser[-1]["sample"][k]-browser[0]["sample"][k] for k in
            ("snapshot","status","glb","streamBytes")}
    held={r["held_bytes"] for r in buffers}
    background_tids=sorted({j["tid"] for j in jobs})
    evidence.update(guest_cpu_s_by_worker=cpu_totals,held_bytes=sorted(held),buffer_new_rejections=buffer_rejects,
                    background_planning_jobs=len(jobs),planning_threads=background_tids,browser=counts,
                    common_window_s=(hi-lo)/1e9)
    evidence["verified"]=bool(len(held)==1 and min(held)>0 and buffer_rejects>0 and
        len(cpu_totals)==4 and min(cpu_totals.values())>0 and len(background_tids)==2 and
        all(counts[k]>0 for k in ("snapshot","status","streamBytes")))
    return evidence


def audit(trial):
    result=read(trial/"fixed-result.json")
    if not result.get("strict_s4_requested") or result["load"]!="S4":
        raise ValueError("Expected a registered four-load trial")
    baseline=trial.parent/result["baseline"]
    idle=read(baseline/"fixed-result.json")
    start,ref=(read(d/"formal-start.json") for d in (trial,baseline))
    same_settings=all(start[k]==ref[k] for k in ("kernel","resources","seed","layout","scene_key","gate",
                                                  "delay_ms","mechanisms","start_mode","ablation"))
    v,rv=(read(d/"fixed-virtualization.json") for d in (trial,baseline))
    same_disk=(read(trial/"seed-reuse.json")["inode"]==read(baseline/"seed-reuse.json")["inode"] and
               read(trial/"seed-storage.json")["top_sha256"]==read(baseline/"seed-storage.json")["top_sha256"])
    same_runtime = read(trial/"private-runtime.json")["patch_sha"] == read(baseline/"private-runtime.json")["patch_sha"]
    version = "runtime-clearance-version.json"
    # Every run that uses a versioned runtime must have the same patch digests as its idle control.
    versioned = (result.get("clearance_repair") not in (None,"hold-first","direct-frame")
                 or any((path/version).is_file() for path in (trial,baseline)))
    if versioned:
        same_runtime = (same_runtime and all((path/version).is_file() for path in (trial,baseline))
                        and read(trial/version) == read(baseline/version))
    same_machine=(v["launch_flags"]==rv["launch_flags"] and locked_pair(trial,v) and locked_pair(baseline,rv))
    raw=read(trial/"result.json")["loads"]["S4"]["rounds"][0]
    streams={}
    for name in ("buffer","cpu","planning","browser"):
        rows=reports(trial/("background-"+name)/"samples.jsonl")
        phase={"buffer":"holding","cpu":"working","planning":"working"}.get(name)
        streams[name]=[r for r in rows if phase is None or r.get("phase")==phase]
    steps=[common_activity(step,streams) for step in raw["steps"]]
    proofs={k:read(trial/f)["verified"] for k,f in
            (("cpu","cpu-interval-audit.json"),("buffer","buffer-interval-audit.json"),
             ("batch","batch-interval-audit.json"),("browser","browser-interval-audit.json"),
             ("dispatch","fixed-dispatch-audit.json"),("placement","placement-timeline.json"))}
    import runpy
    cpu_report=runpy.run_path(str(Path(__file__).with_name("dual_cpu236.py")))["audit"](trial)
    proofs["cpu"]=bool(proofs["cpu"] and cpu_report["verified"] and cpu_report["actual_dual_kvm_vcpu"]
                       and json.loads(json.dumps(cpu_report))==read(trial/"cpu-interval-audit.json"))
    if result.get("require_continuous_host"):
        power=read(trial/"background-browser/host-power-event.json")
        proofs["continuous_windows_host"]=bool(power["verified"] and power["uninterrupted"])
        window=[read(trial/"background-browser/start.json"),*streams["browser"],read(trial/"background-browser/end.json")]
        gaps=[(b["host_received_ns"]-a["host_received_ns"])/1e9 for a,b in zip(window,window[1:])]
        proofs["browser_within_sample_deadline"]=bool(gaps and min(gaps)>=0 and max(gaps)<=25.4)
    release=read(trial/"exp_a/scene-release.json")
    armed=read(trial/"pressure-activation.json")
    activated=armed["activated_host_ns"]
    staged_ok=(armed["generation"]==raw["generation"] and armed["scene"]==start["scene"] and
               set(armed["armed_host_ns"])=={"background-buffer","background-cpu","background-planning"} and
               all(t<=activated<=read(trial/n/"start.json")["first_qualified"]["host_received_ns"]<=raw["steps"][0]["submit_monotonic_ns"]
                   for n,t in armed["armed_host_ns"].items()))
    proofs["staged_then_ready"]=staged_ok
    passed=bool(result["physical_pass"] and result["mechanism_pass"] and idle["passed"] and same_settings and
                same_disk and same_machine and same_runtime and all(proofs.values()) and len(steps)==4 and
                len({s["execution"] for s in steps})==4 and all(s["verified"] for s in steps) and
                release["scene_released"] and release["guest_released"])
    return dict(verified=passed,strict_s4_verified=passed,formal=result["formal"],group=result["group"],
                directory=trial.name,baseline=baseline.name,same_settings=same_settings,same_disk=same_disk,
                same_virtualization=same_machine,same_runtime=same_runtime,physical_pass=result["physical_pass"],checks=proofs,
                elapsed_s=result["elapsed_s"],idle_elapsed_s=idle["elapsed_s"],
                wall_time_ratio=result["elapsed_s"]/idle["elapsed_s"],xy_mm=result["final_xy_mm"],
                host_commands=result["physical_host_commands"],steps=steps)
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    evidence=audit(args.trial)
    if args.save:
        path=args.trial/"s4-overlap.json"
        tmp=path.with_suffix(".audit.tmp")
        tmp.write_text(json.dumps(evidence,indent=2)+"\n");tmp.replace(path)
    print(json.dumps(evidence))
    raise SystemExit(0 if evidence["verified"] else 1)
