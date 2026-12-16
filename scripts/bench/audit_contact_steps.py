"""Read the native diagnostic's binary evidence without importing the simulator."""
from pathlib import Path
from datetime import datetime
from statistics import mean, median, pstdev
from collections import Counter
from itertools import groupby
from math import isfinite, sqrt
import argparse
import hashlib
import json
import struct

from audit_carry_windows import persist


def read(path):
    return json.loads(path.read_text())


def records(path, fmt):
    layout = struct.Struct(fmt)
    with path.open("rb") as file:
        for i in range(1, path.stat().st_size//layout.size+1):
            row = layout.unpack(file.read(layout.size))
            if not row[0]:
                return
            if i != row[0]:
                raise ValueError("Non-contiguous trace at row "+str(i))
            yield row


def load(folder):
    meta = read(folder/"meta.json")
    names = ["i","mono_ns","observer_ns"]+meta["columns"]
    steps = [dict(zip(names,row)) for row in records(folder/"step.bin",meta["step_struct"])]
    states = {}
    for _, us, generation, idx, ns in records(folder/"obs.bin",meta["read_struct"]):
        states.setdefault((us,generation),[]).append((idx,ns))
    return meta, steps, states


def summary(values):
    v = [x for x in values if isfinite(x)]
    if not v:
        return {}
    return dict(min=min(v), median=median(v), max=max(v), mean=mean(v), stdev=pstdev(v))


def correlation(x,y):
    a,b = mean(x),mean(y)
    xx = [v-a for v in x]
    yy = [v-b for v in y]
    denom = sqrt(sum(v*v for v in xx)*sum(v*v for v in yy))
    return sum(i*j for i,j in zip(xx,yy))/denom if denom>1e-12 else None


def window(data, policy, dt):
    if not data:
        return None
    ready = []
    force_min = policy["minimum_hook_force_n"]
    clamp_min = policy["minimum_clamp_force_n"]
    sides = {}
    for x in data:
        ready.append("".join(s[0] for s in ("left","right") if x[s+"_hook"] and x[s+"_hook_n"]>=force_min and
                             x[s+"_clamp"] and x[s+"_clamp_n"]>=clamp_min) or "-")
    runs = [(k,len(list(v))) for k,v in groupby(ready)]
    for side in ("left","right"):
        def vals(key):
            return [x[side+"_"+key] for x in data]
        hook=vals("hook_n")
        sides[side] = dict(no_hook=sum(not v for v in vals("hook")), hook_low=sum(v<force_min for v in hook),
             clamp_low=sum(v<clamp_min for v in vals("clamp_n")), latch_off=sum(not v for v in vals("latched")),
             max_hook_loss_ms=max([0]+[len(list(gr))*dt*1e3 for k,gr in groupby(v<force_min for v in hook) if k]),
             sensor_hook_low=sum(x["sensor_tick"] and x[side+"_reported_hook_n"]<force_min for x in data),
             fields={key:summary(vals(key)) for key in ("hook_n","clamp_n","goal_m","hold_m","jaw_m","jaw_velocity","jaw_actuator")},
             hook_autocorrelation=[correlation(hook[:-i],hook[i:]) for i in range(1,min(13,len(hook)))])
    return dict(first=data[0]["i"],last=data[-1]["i"],n=len(data),sensor_ticks=sum(bool(x["sensor_tick"])for x in data),
        duration_ms=(data[-1]["sim_s"]-data[0]["sim_s"])*1e3, body_z=summary([v["tote_z"]for v in data]),
        both_force_steps=ready.count("lr"),counts=dict(Counter(ready)),support_latch_off=sum(not x["support_latch"]for x in data),
        longest_both_span_ms=max([0]+[(n-1)*dt*1e3 for k,n in runs if k=="lr"]),
        hook_crosscorrelation=correlation([v["left_hook_n"]for v in data],[v["right_hook_n"]for v in data]),
        segments=len(runs),sides=sides)


def audit(root):
    job=read(root.parent/"D2-opt2-integration"/"ce-validation/jobs"/(root.name+".json"))
    assert job["step_trace"] and job["diagnostic_only"] and not job["formal"]
    assert read(root/"exp_a/scene-release.json")["guest_released"]
    assert not (root/"contact-trace-errors.jsonl").exists()
    trace = read(root/"runtime-clearance-version.json")["step_trace"]
    folders=[d for d in root.glob("contact-trace-*") if (d/"meta.json").is_file()]
    pairs=[json.loads(l) for l in (root/"paired-starts.jsonl").read_text().splitlines()]
    first=pairs[0]
    assert len(set(first["started_sim_s"].values()))==1
    start=next(iter(first["started_sim_s"].values()))
    relevant=[]
    for folder in folders:
        m, data, states=load(folder)
        if data and data[0]["sim_s"]-m["step_s"]-1e-6<=start<=data[-1]["sim_s"] and any(k[1]==first["generation"] for k in states):
            relevant.append((folder,m,data,states))
    (folder,m,data,states),=relevant
    dt=m["step_s"]
    assert all(abs(b["sim_s"]-a["sim_s"]-dt)<1e-8 and b["mono_ns"]>a["mono_ns"] for a,b in zip(data,data[1:]))
    refreshed=[x for x in data if x["sensor_tick"]]
    mismatches=[v["i"] for v in refreshed if any(abs(v[s+"_"+field]-v[s+"_reported_"+field])>1e-7
                for field in ("hook","clamp","hook_n","clamp_n") for s in ("left","right"))]
    begin=next(x["i"] for x in data if x["sim_s"]>=start+dt*.5)
    blocks=[]
    for row in read(root/"feedback-during-transport.json"):
        if row["task"] not in ("VerifyToolLoad","LiftHeldObject","VerifyGrasp") or not row.get("load_samples"):
            continue
        if len(blocks)>=5 or any(x["task"]=="VerifyGrasp" for x in blocks):
            break
        samples=[]
        assert len(row["load_samples"])==len(row["load_state_times"])
        for obs, timestamp in zip(row["load_samples"], row["load_state_times"]):
            us=round(datetime.fromisoformat(timestamp).timestamp()*1e6)
            (idx, stamp),=states[(us,first["generation"])]
            current=data[idx-1]
            assert current["mono_ns"]<=stamp and (idx==len(data) or stamp<data[idx]["mono_ns"])
            for tool,v in obs["tools"].items():
                side=tool.rsplit("/",1)[-1]
                for name in ("hook_contact","clamp_contact","hook_force_n","clamp_force_n"):
                    key=side+"_reported_"+name.replace("_contact","").replace("_force","")
                    assert abs(current[key]-v[name])<1e-6, (idx,key)
            latest=idx
            while latest>1 and not data[latest-1]["sensor_tick"]:
                latest-=1
            assert data[latest-1]["sensor_tick"]
            samples.append(dict(utc=timestamp,obs_i=idx,sensor_i=latest,sim_s=current["sim_s"],accepted=obs["accepted"],
                                left_n=current["left_reported_hook_n"],right_n=current["right_reported_hook_n"]))
        section = data[samples[0]["obs_i"]-1:samples[-1]["obs_i"]]
        blocks.append(dict(task=row["task"],invocation=row["invocation"],samples=samples,
                           force_only=window(section,row["load_policy"],dt),policy=row["load_policy"]))
    assert refreshed
    # A failed CloseUntilContact can stop the workflow before any load read.
    # Do not infer an admission or invent observations for that case.
    if not blocks:
        actions=[json.loads(line) for line in (root/"ability-invocations.jsonl").read_text().splitlines()]
        assert any(z["ability_task"]=="CloseUntilContact" and z["status"]=="failed" for z in actions)
        assert not any(z["ability_task"]=="LiftHeldObject" for z in actions)
    focus=data[begin-1:blocks[-1]["samples"][-1]["obs_i"] if blocks else None]
    initial = {}
    for side in ("left","right"):
        for k in ("hook","clamp","latched"):
            first_sample=next((e for e in focus if e[side+"_"+k]),None)
            initial[side+"_"+k+"_ms"]=(first_sample["sim_s"]-start)*1000 if first_sample else None
    return dict(trial=root.name,formal=False,diagnostic_only=True,probe=trace,step_s=dt,first_activation_s=start,
        duration_s=data[-1]["sim_s"]-data[0]["sim_s"],steps=len(data),sensor_ticks=len(refreshed),
        raw_vs_published_mismatch_count=len(mismatches),mismatch_indices=mismatches[:16],
        host_step_observation_cost_ns=summary([x["observer_ns"] for x in data]),
        capture=folder.name,sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest()for f in folder.iterdir()},
        onset=initial,blocks=blocks,force_only="Bilateral hook/clamp minima for diagnosis only. Never a lift authorization.",
        complete=bool(blocks and not mismatches),force_after_close=window(focus[round(.2/dt):],blocks[0]["policy"],dt) if blocks else None)


def impact(root,report):
    meta,data,states=load(root/report["capture"])
    dt=meta["step_s"]
    close=report["first_activation_s"]
    i0=next(i for i,z in enumerate(data)if z["sim_s"]>close+dt*.5)
    ref=data[i0-1]
    first=data[i0:i0+round(.6/dt)]
    policy=report["blocks"][0]["policy"] if report["blocks"] else None
    results={}
    for side in ("left","right"):
        k=side+"_"
        first_touch=next(i for i,z in enumerate(first)if z[k+"clamp"])
        first_latch=next((i for i,z in enumerate(first)if z[k+"latched"]),None)
        approach=first[:first_touch+1]
        results[side]=dict(before_mm=ref[k+"jaw_m"]*1000,
                          first_target_mm=first[0][k+"goal_m"]*1000,latched_goal_mm=first[first_latch][k+"goal_m"]*1000 if first_latch is not None else None,
                          latch_step=first_latch+1 if first_latch is not None else None,contact_step=first_touch+1,
                          peak_approach_m_s=max(abs(z[k+"jaw_velocity"])for z in approach),
                          contact_entry_m_s=first[first_touch-1][k+"jaw_velocity"],
                          first_contact_m_s=first[first_touch][k+"jaw_velocity"],
                          tightest_jaw_mm=1000*min(z[k+"jaw_m"]for z in first),
                          final_jaw_mm=1000*first[-1][k+"jaw_m"],final_hold_goal_mm=1000*first[-1][k+"hold_m"],
                          goal_changes_after_latch=sum(a[k+"goal_m"]!=b[k+"goal_m"] for a,b in zip(first[first_latch:], first[first_latch+1:])) if first_latch is not None else None)
    results.update(start_row=i0+1,sim_start_s=close,peak_body_rise_600ms_mm=1000*(max(z["tote_z"]for z in first)-ref["tote_z"]),
                   max_goal_difference_at_latch_mm=abs(results["left"]["latched_goal_mm"]-results["right"]["latched_goal_mm"]) if all(results[k]["latch_step"] for k in ("left","right")) else None,
                   dz_peak_to_peak_600ms_mm=(max(z["tote_z"]for z in first)-min(z["tote_z"]for z in first))*1000)
    results["common_windows"]={}
    if policy is None:
        for side in ("left","right"):
            section=data[i0+round(.6/dt):i0+round(1.5/dt)]
            results[side]["before_preflight"]={
                "clamp_n":summary([z[side+"_clamp_n"] for z in section]),
                "goal_mm":summary([1000*z[side+"_goal_m"] for z in section]),
                "jaw_mm":summary([1000*z[side+"_jaw_m"] for z in section]),
                "full_trace_latched_steps":sum(bool(z[side+"_latched"]) for z in data[i0:]),
                "max_clamp_n":max(z[side+"_clamp_n"] for z in data[i0:])}
        return results
    for a,b in ((.6,1.0),(1,2),(2,3),(3,4),(4,5),(5,6),(6,8),(8,10)):
        part=data[i0+round(a/dt):i0+round(b/dt)]
        entry=window(part,policy,dt)
        if not entry:
            continue
        entry["grounded_window"]=max(z["tote_z"]for z in part)<ref["tote_z"]+.005
        results["common_windows"][f"{a:g}-{b:g}"]=entry
    return results


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trial",type=Path)
    args=cli.parse_args()
    report=audit(args.trial)
    persist(args.trial/"fixed-window"/"step-audit.json",report)
    persist(args.trial/"fixed-window"/"contact-impact.json",impact(args.trial,report))
    print(report["trial"],report["steps"],report["raw_vs_published_mismatch_count"])
