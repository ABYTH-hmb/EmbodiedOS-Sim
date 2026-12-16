"""Match the physical descent to its place skill command and recorded terminal feedback."""
import argparse
import bisect
import json
from pathlib import Path


def read(p):
    return json.loads(p.read_text())


def rows(p):
    return [json.loads(line) for line in p.open() if line.strip()]


def inspect(trial):
    fixed=read(trial/"fixed-result.json")
    path,=list((trial/"trajectories").glob("*.jsonl"))
    trace=rows(path)
    if not trace:raise ValueError("Missing physical trajectory")
    ts=[s["t_ns"] for s in trace]
    if not all(a<b for a,b in zip(ts,ts[1:])):raise ValueError("Unordered physical samples")
    calls={e["invocation_id"]:e for e in rows(trial/"ability-invocations.jsonl")
           if e["event"]=="action.terminal" and e["skill"]=="place-object"}
    commands=[dict(r,ability=calls[inv]["ability_task"],execution=calls[inv]["execution"]) for r in
              rows(trial/"host-command-receipts.jsonl") if (inv:=r["command"].split(":",1)[0]) in calls]
    commands.sort(key=lambda r:r["received_ns"])
    candidates=[]
    for i,c in enumerate(commands):
        if c["ability"]!="MoveEndEffector":continue
        end=commands[i+1]["received_ns"] if i+1<len(commands) else ts[-1]
        start=max(0,bisect.bisect_right(ts,c["received_ns"])-1)
        segment=trace[start:bisect.bisect_right(ts,end)]
        if len(segment)<2:continue
        if any(s["generation"]!=c["generation"] or s["instance_id"]!=c["scene"] or
               not s.get("tote_observed") for s in segment):raise ValueError("Scene or tote identity changed")
        z0=segment[0]["tote_pos"][2]
        drop=z0-min(s["tote_pos"][2] for s in segment)
        if drop<.10:continue
        first=next(s for s in segment if z0-s["tote_pos"][2]>=.9*drop)
        candidates.append(dict(command=c["command"],execution=c["execution"],scene=c["scene"],generation=c["generation"],
                               host_ns=c["received_ns"],drop_m=drop,start_z_m=z0,end_z_m=segment[-1]["tote_pos"][2],
                               t90_s=(first["t_ns"]-c["received_ns"])/1e9,window_s=(segment[-1]["t_ns"]-c["received_ns"])/1e9,
                               samples=len(segment),max_sample_gap_s=max(b["t_ns"]-a["t_ns"] for a,b in zip(segment,segment[1:]))/1e9))
    if len(candidates)!=1:raise ValueError("Expected one distinct held-object descent over 10 cm")
    candidate=candidates[0]
    terminal_path=trial/"motion-terminals.json"
    terminal=read(terminal_path) if terminal_path.exists() else {}
    detail=next((h for h in terminal.get("host_commands",[]) if h["command"]==candidate["command"]),None)
    inv=candidate["command"].split(":",1)[0]
    action=next((a for a in terminal.get("actions",[]) if a.get("invocation")==inv),None)
    return dict(trial=trial.name,physically_placed=fixed["physical_pass"],release_count=sum(c["ability"]=="Release" for c in commands),
                last_contact=[trace[-1]["left_contact"],trace[-1]["right_contact"]],descent=candidate,
                host_terminal=detail,skill_action_terminal=action,
                landing_mm=fixed.get("final_xy_mm") if fixed["physical_pass"] else None)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("trial",type=Path)
    p.add_argument("--save",action="store_true")
    args=p.parse_args();data=inspect(args.trial)
    if args.save:
        dest=args.trial/"place-descent.json";tmp=dest.with_suffix(".audit.tmp")
        tmp.write_text(json.dumps(data,indent=2)+"\n");tmp.replace(dest)
    print(json.dumps(data))
