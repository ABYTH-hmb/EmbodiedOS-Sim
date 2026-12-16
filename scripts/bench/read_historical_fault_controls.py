"""Recompute historical S5 control evidence from archived receipts and physical trajectories."""
import hashlib
import json
from math import dist
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def loaded_stops(root):
    table=read(root/"result.json")["rounds"]
    archived={r["round"]:r for r in read(root/"hold-metrics.json")}
    rows=[]
    for r in table:
        path=root/("motion-%02d.jsonl"%r["round"])
        trace=[json.loads(line) for line in path.open()]
        backwards=[a["t_ns"]-b["t_ns"] for a,b in zip(trace,trace[1:]) if a["t_ns"]>b["t_ns"]]
        # The original recorder occasionally appended contemporaneous samples out of timestamp order.
        trace.sort(key=lambda sample:sample["t_ns"])
        req=r["clock"]["request_ns"]
        prior=[s for s in trace if s["t_ns"]<req]
        after=[s for s in trace if s["t_ns"]>=req]
        first=next(s for s in after if s["in_hold"])
        assert len({sample.get("instance_id") for sample in trace})==1
        assert {s["generation"] for s in trace}=={r["generation"]}
        travel=1000*dist(first["base_pos"][:2],r["pos_after_settle"][:2])
        ref=archived[r["round"]]
        assert abs(travel-ref["first_sampled_hold_to_settle_xy_mm"])<1e-6
        transition=bool(prior and not prior[-1]["in_hold"] and first["left_contact"] and first["right_contact"]
                        and r["carried_object_ref"]=="tote-large-smoke" and r["motion_started_before_stop"])
        rows.append(dict(round=r["round"],execution=r["execution_id"],generation=r["generation"],
                         loaded_hold_transition=transition,post_hold_mm=travel,raw_timestamp_reversals=len(backwards),
                         largest_reversal_ns=max(backwards,default=0),
                         post_hold_under_5mm=bool(transition and travel<5),request_to_settle_mm=ref["request_to_settle_mm"],
                         terminal=r["final_status"],skill_confirmed_hold=r["hold_confirmed"],
                         original_strict_pass=ref["strict_request_to_settle_pass"],raw=str(path),sha256=digest(path)))
    assert len({r["execution"] for r in rows})==len(rows)
    return rows


def reconnects(root):
    rows=[]
    for entry in read(root/"result.json")["rows"]:
        path=root/("fault-%02d.json"%entry["round"])
        r=read(path)
        if not r.get("disconnected"):
            assert not entry.get("disconnected")
            rows.append(dict(round=r["round"],injected=False,execution=r.get("execution_id"),workflow=r.get("workflow_id"),
                             workflow_terminal=r.get("workflow_status"),full_pass=False,raw=str(path),sha256=digest(path)))
            continue
        assert r["execution_id"]==entry["execution_id"] and r["workflow_id"]==entry["workflow_id"]
        no_duplicate=r["execution_rows"]==[r["execution_id"]] and r["duplicate_violations"]==0
        reconnect=r["disconnected"] and r["reconnected"] and r["previous_connection"]!=r["next_connection"]
        completed=r["terminal_verified"] and r["same_execution_completed"] and r["final_status"]=="completed"
        errors=r.get("checkpoint_xyz_errors_mm") or []
        mapped=bool(r["map_revision_advanced"] and r["grasp_checkpoint_correlated"] and r["alignment_status"]=="bracketed"
                    and r["lifted_dual_contact_at_checkpoint"] and errors and max(errors)<=5)
        rows.append(dict(round=r["round"],injected=True,execution=r["execution_id"],workflow=r["workflow_id"],
                         reconnect=reconnect,no_duplicate=no_duplicate,same_execution_completed=completed,
                         grasp_checkpoint_verified=mapped,full_pass=bool(reconnect and no_duplicate and completed and mapped),
                         workflow_terminal=r["workflow_status"],alignment=r["alignment_status"],raw=str(path),sha256=digest(path)))
    injected=[r for r in rows if r["injected"]]
    assert len({r["execution"] for r in injected})==len(injected)
    return rows


def ambiguous(root):
    source=root/"result.json"
    rows=[]
    for r in read(source)["rows"]:
        questions=r.get("clarification_questions") or []
        interaction=any(x.get("type")=="input" and x.get("id") and x.get("run_id") for x in r.get("responses",[]))
        rows.append(dict(round=r["round"],conversation=r["conversation_id"],outcome=r["outcome"],
                         clarifying_input=bool(interaction and questions),new_execution_ids=r["new_robot_execution_ids"],
                         samples=r["samples"],max_base_mm=r["max_base_mm"],max_tote_mm=r["max_tote_mm"],
                         max_arm_joint_rad=r["max_arm_joint_rad"],original_pass=r["pass"]))
    assert len({r["conversation"] for r in rows})==len(rows)
    return dict(raw=str(source),sha256=digest(source),rows=rows)


def collect(bench):
    result={"scope":"Historical fault controls only; current paired cohorts not merged."}
    for stage,clarification in [("L0-formal","L0-formal-F4-ambiguous-r2"),("D2-fair-formal","D2-fair-formal-F4-ambiguous")]:
        r=bench/stage/"exp_f"
        invalid=[]
        for path in sorted(r.glob("round-*/result.json")):
            v=read(path)["f3_invalid_contract"]
            invalid.append(dict(raw=str(path),sha256=digest(path),**v))
        result[stage]=dict(f1=loaded_stops(r/"loaded-stop"),f4_ambiguous=ambiguous(bench/clarification),f4_invalid=invalid)
    result["native_linux_original_ambiguous"]=ambiguous(bench/"L0-formal-F4-ambiguous")
    result["native_linux_f2"]=reconnects(bench/"L0-stock014-pilot-reconnect")
    fair_runs=["D2-fair-fault-only-F2","D2-fair-fault-only-F2-r2"]
    result["fair_f2"]={name:reconnects(bench/name) for name in fair_runs}
    injected=[r["execution"] for rows in result["fair_f2"].values() for r in rows if r["injected"]]
    assert len(set(injected))==len(injected)
    return result


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bench",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    full=collect(args.bench)
    temp=args.output.with_suffix(".fault-audit.tmp")
    temp.write_text(json.dumps(full,indent=2,ensure_ascii=False)+"\n")
    temp.replace(args.output)
