"""Summarize released, matched S1 PlanRoute pairs using original API, worker, and KVM receipts."""
import argparse
import json
from pathlib import Path
from statistics import median

def read(p):
    return json.loads(p.read_text())

def summarize(work):
    expected=read(work/"s1-route-order.json")["runs"]
    pairs=[]
    for file in sorted(work.glob("s1-route-pair-*.json")):
        manifest=read(file)
        pair=manifest["pair"]
        planned=[row for row in expected if row["pair"]==pair]
        if not manifest["verified"] or len(planned)!=len(manifest["trials"]) or len(planned)!=2:
            raise ValueError("Incomplete pair "+str(pair))
        group_rows={}
        for row,plan in zip(manifest["trials"],planned):
            dest=work.parent/row["directory"]
            result=read(dest/"s1-result.json")
            raw=read(dest/"s1-api.json")
            native=read(dest/"s1-native.json")
            identity=read(dest/"s1-virtualization.json")
            release=read(dest/"exp_a/scene-release.json")
            starts=read(dest/"formal-start.json")
            worker,=native["workers"]
            assert row==result and row["group"]==plan["group"] and row["order_in_pair"]==plan["order_in_pair"]
            assert raw["debug"]["invocation_id"]==row["invocation"]==worker["invocation"]
            assert raw["debug"]["framework_task_id"]==row["framework_task"] and raw["debug"]["result"]["route_ref"]==row["route_ref"]
            assert raw["status"]=="succeeded" and raw["elapsed_s"]==row["elapsed_s"] and worker["callback_cpu_ns"]==row["callback_cpu_ns"]
            assert row["passed"] and worker["terminal"]==3 and worker["reaped"] and row["host_commands"]==0
            assert identity["kvm_device_open"] and identity["kvm_vm_open"] and identity["vcpu_handles"]==["0"]
            assert identity["launch_flags"]["-smp"]=="1" and identity["launch_flags"]["-m"]=="4G" and starts["resources"]["solver_wall_s"]==3
            assert release["guest_released"] and release["scene_released"] and starts["seed"]==row["seed"]
            group_rows[row["group"]]=row
        left,right=group_rows["Opt2"],group_rows["Opt1+Opt2"]
        assert left["kernel"]==right["kernel"] and left["scene"]!=right["scene"] and left["seed"]==right["seed"]
        pairs.append(dict(pair=pair,groups=group_rows,joint_minus_opt2_ms=1000*(right["elapsed_s"]-left["elapsed_s"])))
    groups={}
    for group in ("Opt2","Opt1+Opt2"):
        r=[p["groups"][group] for p in pairs]
        groups[group]=dict(matched_calls=len(r),api_latency_ms_median=median(x["elapsed_s"]*1000 for x in r) if r else None,
                           client_wall_ms_median=median(x["wall_s"]*1000 for x in r) if r else None,
                           cpu_ms_median=median(x["callback_cpu_ns"]/1e6 for x in r) if r else None)
    return dict(verified_pairs=len(pairs),target_pairs=len(expected)//2,groups=groups,
                paired_difference_ms_median=median(p["joint_minus_opt2_ms"] for p in pairs) if pairs else None,pairs=pairs)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    report=summarize(args.work)
    if args.save:
        target=args.work/"s1-route-summary.json"
        tmp=target.with_suffix(".tmp")
        tmp.write_text(json.dumps(report,indent=2)+"\n")
        tmp.replace(target)
    print(json.dumps({k:v for k,v in report.items() if k!="pairs"},ensure_ascii=False))
