"""Correlate measured placement offsets, host Release commands and contact transitions."""
import argparse
from bisect import bisect_left
import itertools
import json
import math
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def inspect_trial(trial, *, include_failed=False):
    fixed=trial/"fixed-result.json"
    box=trial/"box-result.json"
    if not box.is_file():
        box=trial/"natural-box.json"
    if fixed.is_file():
        result=read(fixed)
        physical=result["physical_pass"]
        target_error=result.get("final_xy_mm") if physical else result.get("terminal_xy_distance_mm")
        trace,=list((trial/"trajectories").glob("*.jsonl"))
    elif box.is_file():
        result=read(box)
        physical=result["physical_success"]
        target_error=result.get("final_xy_mm")
        trace=trial/"transport/round-01/s3-trajectory.jsonl"
    else:
        raise ValueError("Expected an archived fixed four-step, natural workflow or individual chain box")
    proof=dict(trial=trial.name,physical_pass=physical,source=str(trace))
    if not physical and (not include_failed or target_error is None):
        return dict(proof,verified=False,reason="Physical placement was not verified")
    calls={r["invocation_id"]:r for r in map(json.loads,(trial/"ability-invocations.jsonl").open())
           if r.get("skill")=="place-object" and r["event"]=="action.terminal"}
    commands=[]
    for cmd in map(json.loads,(trial/"host-command-receipts.jsonl").open()):
        inv=cmd["command"].split(":",1)[0]
        if inv in calls:
            commands.append(dict(host_ns=cmd["received_ns"],command=cmd["command"],scene=cmd["scene"],
                                 generation=cmd["generation"],ability=calls[inv]["ability_task"],
                                 execution=calls[inv]["execution"]))
    commands.sort(key=lambda c:c["host_ns"])
    release=[r for r in commands if r["ability"]=="Release"]
    if len(release)!=2 or len({r["command"].split(":",1)[0] for r in release})!=2:
        raise ValueError("Expected two matched Release requests")
    if len({(r["scene"],r["generation"],r["execution"]) for r in commands})!=1:
        raise ValueError("Placement commands span several executions or scenes")
    scene,gen=release[0]["scene"],release[0]["generation"]
    first,second=[r["host_ns"] for r in release]
    samples=[]
    for r in map(json.loads,trace.open()):
        if r.get("instance_id")!=scene or r.get("generation")!=gen or not r.get("tote_observed"):
            raise ValueError("Trace frame not associated with the observed tote, scene and generation")
        xy=[1000*(r["tote_pos"][k]-r["slot_pos"][k]) for k in (0,1)]
        samples.append(dict(t_ns=r["t_ns"],xy_error_vector_mm=xy,radial_error_mm=math.hypot(*xy),
                            left_contact=r["left_contact"],right_contact=r["right_contact"]))
    times=[s["t_ns"] for s in samples]
    if not all(a<b for a,b in zip(times,times[1:])):
        raise ValueError("Nonmonotone host timestamps")
    i=bisect_left(times,first)-1
    if i<0 or bisect_left(times,second)>=len(times):raise ValueError("Release outside trace")
    tail=samples[i:]
    runs=[]
    for flags, group in itertools.groupby(tail,key=lambda s:(s["left_contact"],s["right_contact"])):
        values=list(group)
        runs.append(dict(left=flags[0],right=flags[1],first=values[0],last=values[-1],samples=len(values)))
    free_pos=next((n for n,v in enumerate(runs) if not(v["left"] or v["right"]) and v["last"]["t_ns"]>=second),None)
    if free_pos is None or runs[-1]["left"] or runs[-1]["right"]:
        raise ValueError("No observed free interval after the release requests")
    recontacts=[r for r in runs[free_pos+1:] if r["left"] or r["right"]]
    final=samples[-1]
    if not math.isclose(final["radial_error_mm"],target_error,abs_tol=1e-5):
        raise ValueError("Coordinates of the landing target differ from the reported endpoint")
    def point(s):
        return dict(s,seconds_from_first_request=(s["t_ns"]-first)/1e9)
    pre=point(tail[0])
    free=point(next(s for s in tail if s["t_ns"]>=second and not(s["left_contact"] or s["right_contact"])))
    last_free=point(runs[-1]["first"])
    return dict(proof,verified=True,scene=scene,generation=gen,execution=release[0]["execution"],
                release_commands=release,place_commands=commands,request_gap_s=(second-first)/1e9,
                before_first_request=pre,first_free_after_second=free,begin_final_free_interval=last_free,
                final=point(final),recontact_intervals=[dict(left=r["left"],right=r["right"],samples=r["samples"],
                      begin=point(r["first"]),end=point(r["last"])) for r in recontacts],
                horizontal_motion_after_first_free_mm=math.dist(free["xy_error_vector_mm"],final["xy_error_vector_mm"]),
                horizontal_motion_after_last_contact_mm=math.dist(last_free["xy_error_vector_mm"],final["xy_error_vector_mm"]),
                largest_sample_gap_s=max(b-a for a,b in zip(times[i:],times[i+1:]))/1e9)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    data=inspect_trial(args.trial)
    if args.save:
        dest=args.trial/"placement-timeline.json"
        tmp=dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(data,indent=2)+"\n")
        tmp.replace(dest)
    print(json.dumps(data))
