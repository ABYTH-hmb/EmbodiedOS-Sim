"""Link native natural-language failures to their persisted workflow and original robot execution."""
import json
from pathlib import Path
import sqlite3

BENCH=Path("build/bench")
ROOT=Path("/tmp/eos-linux014-qualified/recovery-install-1")


def audit(folder):
    target=folder/"terminal-diagnosis.json"
    if target.exists():
        return json.loads(target.read_text())
    sample=json.loads((folder/"result.json").read_text())["s3_live_ai"]
    wf=sample.get("workflow_id")
    if sample.get("status")=="completed" or not wf:
        return None
    stages=[v for task in sample.get("tasks",[]) for v in task.get("subtasks",[])]
    halted=next((s for s in stages if s["status"]!="completed"),{})
    eid=halted.get("execution_id")
    for source in sorted(ROOT.glob("data*/semantic.db")):
        with sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True) as db:
            workflow=db.execute("SELECT status,reason,updated_at FROM workflows WHERE id=?",(wf,)).fetchone()
            if workflow is None:
                continue
            result=dict(conversation_id=sample.get("conversation_id"),workflow_id=wf,benchmark_status=sample["status"],
                        later_workflow_status=workflow[0],later_workflow_reason=workflow[1],later_update_time=workflow[2],
                        executed_stage=halted.get("skill_name"),execution_id=eid,lift_mm=(sample.get("physical") or {}).get("max_tote_lift_m"),
                        landing_error_mm=None,events=[])
            if result["lift_mm"] is not None:
                result["lift_mm"]*=1000
            if eid:
                row=db.execute("SELECT status,body FROM robot_executions WHERE id=?",(eid,)).fetchone()
                if row:
                    err=json.loads(row[1]).get("error") or {}
                    result.update(execution_status=row[0],execution_error_code=err.get("code"),execution_reason=err.get("message"))
                for raw, in db.execute("SELECT body FROM robot_execution_events WHERE execution_id=? ORDER BY sequence",(eid,)):
                    e=json.loads(raw);payload=e.get("payload") or {}
                    if (e["type"]=="action.terminal" and payload.get("status")=="failed") or e["type"] in {"decision.required","agent.resolved","execution.terminal","stop.outcome"}:
                        result["events"].append(dict(sequence=e["sequence"],type=e["type"],timestamp=payload.get("occurred_at") or e.get("occurred_at"),
                            stage=payload.get("stage"),error=(payload.get("error") or {}).get("code") if isinstance(payload.get("error"),dict) else None,
                            summary=payload.get("summary"),physical_state=payload.get("physical_state"),safe=payload.get("safe")))
            target.write_text(json.dumps(result,indent=2,ensure_ascii=False))
            return result
    return None


def table():
    rows=[]
    for sample in sorted(BENCH.glob("L0-S3-pairs-*/pair-*/round-*/result.json")):
        row=audit(sample.parent)
        if row is None:
            continue
        load=sample.parent.parent.parent.name.rsplit("-",1)[-1]
        label=("空载" if load=="idle" else "强干扰")+" "+sample.parent.parent.name.rsplit("-",1)[-1]+"/"+sample.parent.name.rsplit("-",1)[-1]
        errors=list(dict.fromkeys(v["error"] for v in row["events"] if v["error"]))
        code="、".join(errors) or row.get("execution_error_code") or "未记录动作错误码"
        physical=row.get("lift_mm")
        lift=f"{physical:.3f}" if physical is not None else "缺测"
        ref=sample.with_name("terminal-diagnosis.json")
        rows.append(f"| {label} | {row['benchmark_status']} | {row.get('executed_stage') or '缺测'} | {code} | {row.get('later_workflow_reason') or '缺测'} | {lift} | [记录](../{ref}) |")
    if not rows:
        return []
    return ["","### Linux 连续自然语言搬运的失败回执","",
            "试次按工况、对号和箱号列出。观测终态来自当轮测量，数据库原因来自随后读取的同一工作流。已停止或持续暂停的箱体没有有效落点。AGENT_ABORTED_GRASP 指机器人代理终止抓取；LOAD_NOT_STABLE 指抬升前承载检查未通过；LOAD_UNSTABLE_DURING_LIFT 指抬升中途失稳。","",
            "| 工况与对/箱 | 试次观测 | 首个未完成技能 | 原执行动作错误码 | 后续工作流原因 | 最大抬升（毫米） | 证据 |",
            "|---|---|---|---|---|---:|---|",*rows,""]
