"""Summarize terminal skill evidence for failed fixed native transports without changing their outcome."""
from pathlib import Path
import json
import sqlite3

BASE=Path("build/bench/L0-formal/exp_b")
ROOT=Path("/tmp/eos-linux014-qualified/recovery-install-1")


def collect():
    rows=[]
    for path in sorted(BASE.glob("*/result.json")):
        parts=path.parent.name.split("-")
        if len(parts)!=2 or parts[0] not in {"idle","s4"} or not parts[1].isdigit():
            continue
        trial=json.loads(path.read_text())["loads"]["idle"]["rounds"][0]
        if trial["gc_stage"]==4:
            continue
        step=next((s for s in trial["steps"] if not s.get("ok") and s.get("execution_id")), None)
        if not step:
            continue
        receipt=path.with_name("grasp-interruption.json")
        if not receipt.exists() or not json.loads(receipt.read_text()).get("schema"):
            for db in sorted(ROOT.glob("data*/semantic.db")):
                with sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True) as conn:
                    found=conn.execute("select body from robot_executions where id=?",(step["execution_id"],)).fetchone()
                    if not found:
                        continue
                    execution=json.loads(found[0])
                    events=[json.loads(t[0]) for t in conn.execute("select body from robot_execution_events where execution_id=? order by sequence",(step["execution_id"],))]
                details=[]
                for ev in events:
                    payload=ev.get("payload",{})
                    event=ev["type"]
                    if event in {"decision.required","agent.requested","stop.outcome","skill.stop.finalized"} or (event=="action.terminal" and payload.get("status")=="failed") or (event=="stage.completed" and payload.get("stage")=="grasp"):
                        keep={k:payload[k] for k in ["stage","status","summary","reason","safe","physical_state","requires_intervention","error","ability_task"] if k in payload}
                        details.append(dict(sequence=ev["sequence"],time=payload.get("occurred_at") or ev.get("occurred_at"),type=event,details=keep))
                audit=dict(schema=1,execution_id=step["execution_id"],stage=step["id"],observer_status=step["status"],final_recorded_status=execution["status"],
                           max_lift_mm=trial["lift_height_mm"],landing_error_mm=None,events=details)
                receipt.write_text(json.dumps(audit,indent=2,ensure_ascii=False))
                break
        if not receipt.exists():
            continue
        evidence=json.loads(receipt.read_text())
        primary=next((e["details"]["error"] for e in reversed(evidence["events"]) if e["type"]=="action.terminal" and isinstance(e["details"].get("error"),dict)),{})
        rows.append(dict(trial=path.parent.name,steps=trial["gc_stage"],duration=trial["wct_s"],lift=trial["lift_height_mm"],cause=primary.get("code","缺测"),
                         message=primary.get("message",""),receipt=receipt))
    return rows
