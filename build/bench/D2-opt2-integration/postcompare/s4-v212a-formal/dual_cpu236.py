"""Bound actual per-thread CPU use inside each measured skill on the native guest."""
import argparse
import hashlib
import inspect
import json
from pathlib import Path

import sys
sys.path.insert(0,"scripts/bench")
from common import _cpu_hog

def locked_pair(path,machine):
    start=read(path/'formal-start.json')
    return (start['kernel']=='5541b1886edefa4faf0baaf437831e661e27640f7b9364f91bd050d1f39bab96' and start['resources']=={'vcpu': 2, 'mib': 4096, 'acceleration': 'kvm', 'solver_wall_s': 3}
            and machine['kvm_vm_open'] is True and machine['launch_flags']=={'-machine': 'q35', '-accel': 'kvm', '-cpu': 'host,+invtsc', '-smp': '2', '-m': '4G'}
            and machine['vcpu_handles']==['0','1']
            and read(path/'exp_a/boot-evidence.json')['guest_cpu']==2
            and read(path/'qemu-identity.json')['vcpu_handles']==['0','1']
            and read(path/'exp_a/measured-vcpus.json')['vcpu_handles']==['0','1'])



def read(p):
    return json.loads(p.read_text())


def audit(trial):
    folder=trial/"background-cpu"
    rows=[json.loads(line) for line in (folder/"samples.jsonl").read_text().splitlines()]
    started=read(folder/"start.json")
    end=read(folder/"end.json")
    original=inspect.getsource(_cpu_hog).encode()
    program=(folder/"probe-source.py").read_bytes()
    original_verified=((folder/"original-cpu-loop.py").read_bytes()==original and original in program
                       and hashlib.sha256(program).hexdigest()==started["guest_program_sha256"])
    working=[r for r in rows if r["phase"]=="working"]
    final=end["last"].get("workers",[])
    identity={r["worker"]:(r["pid"],r["tid"]) for r in final}
    stable=(len({r["pid"] for r in rows})==1 and len(identity)==len(set(identity.values()))==4
            and set(identity)==set(range(4)) and all((r["pid"],r["tid"])==identity.get(r["worker"])
            for s in working for r in s["workers"]))
    ordered=all(a["host_received_ns"]<b["host_received_ns"] and a["guest_ns"]<b["guest_ns"] for a,b in zip(rows,rows[1:]))
    record=read(trial/"result.json")
    label=record.get("measured_load")
    if label not in ("S4","four_guest_cpu_workers_only"):raise ValueError("Unexpected foreground load")
    raw=record["loads"][label]["rounds"][0]
    intervals=[]
    for step in raw["steps"]:
        a,b=step["submit_monotonic_ns"],step["terminal_observed_monotonic_ns"]
        window=[s for s in working if a<=s["host_received_ns"]<=b]
        stats=[]
        # After the guest receives the host acknowledgement of the first packet, its
        # next stamp is inside the skill. Last in-window host receipt bounds the end.
        if len(window)>=3:
            lo,hi=window[1]["guest_ns"],window[-1]["guest_ns"]
            for worker in sorted(identity):
                values={r["wall_ns"]:r for s in window for r in s["workers"]
                        if r["worker"]==worker and lo<=r["wall_ns"]<=hi}
                ordered_samples=[values[k] for k in sorted(values)]
                if len(ordered_samples)<2:continue
                first,last=ordered_samples[0],ordered_samples[-1]
                stats.append(dict(worker=worker,pid=first["pid"],tid=first["tid"],samples=len(values),
                            guest_cpu_s=(last["cpu_ns"]-first["cpu_ns"])/1e9,
                            completed_batches=last["batches"]-first["batches"],
                            monotone=all(x["cpu_ns"]<y["cpu_ns"] and x["batches"]<y["batches"] for x,y in zip(ordered_samples,ordered_samples[1:]))))
        inside_cpu=sum(t["guest_cpu_s"] for t in stats)
        guest_bracket_s=(window[-1]["guest_ns"]-window[1]["guest_ns"])/1e9 if len(window)>=3 else None
        intervals.append(dict(skill=step["skill_name"],execution=step["execution_id"],
                              elapsed_s=(b-a)/1e9,workers=stats,
                              background_cpu_s_lower_bound=inside_cpu,guest_bracket_s=guest_bracket_s,
                              background_cpu_fraction_lower_bound=inside_cpu/((b-a)/1e9),
                              dual_vcpu_bound_holds=(guest_bracket_s is not None and guest_bracket_s>0
                                  and inside_cpu<=2*guest_bracket_s and all(0<t["guest_cpu_s"]<=guest_bracket_s for t in stats)),
                              capacity_fraction=inside_cpu/(2*guest_bracket_s) if guest_bracket_s else None))
    released=(end["released"] and rows[-1]==end["last"] and end["last"].get("joined") and all(r["final"] for r in final))
    machine=read(trial/"fixed-virtualization.json")
    dual_vcpu=locked_pair(trial,machine)
    valid=bool(dual_vcpu and original_verified and stable and ordered and released and len(intervals)==4 and
               started["first_qualified"]["host_received_ns"]<=raw["steps"][0]["submit_monotonic_ns"] and
               rows[-1]["host_received_ns"]>=raw["steps"][-1]["terminal_observed_monotonic_ns"] and
               all(s["dual_vcpu_bound_holds"] and len(s["workers"])==4 and all(t["monotone"] and t["completed_batches"]>0 and t["guest_cpu_s"]>0
                   for t in s["workers"]) for s in intervals))
    return dict(verified=valid,formal=False,strict_s4=False,trial=trial.name,original_loop_verified=original_verified,
                actual_dual_kvm_vcpu=dual_vcpu,stable_worker_identities=stable,ordered=ordered,released=released,workers=identity,steps=intervals)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    evidence=audit(args.trial)
    if args.save:
        path=args.trial/"cpu-interval-audit.json"
        tmp=path.with_suffix(".tmp")
        tmp.write_text(json.dumps(evidence,indent=2)+"\n")
        tmp.replace(path)
    print(json.dumps(evidence))
