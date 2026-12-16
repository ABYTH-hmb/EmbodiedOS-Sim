"""Measure the design's ambiguous request in the same native scene after load drainage."""
import json
import sys
import traceback
from pathlib import Path

from common import SemanticClient
from native_f4_invalid import read, save


def run_if_registered(work, guest, parent, spec, block):
    plan = work / "f4-ambiguous-order.json"
    if not plan.exists():
        return
    entry = next((r for r in read(plan)["runs"] if r["parent"] == parent.name), None)
    if entry is None:
        return
    run_trial(work, guest, parent, spec, block, entry)


def run_trial(work, guest, parent, spec, block, entry):
    assert entry["group"] == spec["group"] and block["passed"] and block["drained"] and block["browser_closed"]
    out = work.parent / entry["directory"]
    out.mkdir()
    save(out / "registration.json", entry)
    receipt = dict(passed=False, formal=entry["formal"], parent=parent.name, group=entry["group"],
                   scene=block["scene"], generation=block["generation"])
    try:
        sys.path.insert(0, str(work.parent / "D2-hwaccel-verification"))
        from advance import cred
        from f4_prompt import trial

        config = read(guest / "continue-run.json")
        client = SemanticClient("http://127.0.0.1:" + str(config["port"]),
                                "http://127.0.0.1:" + str(config["physics_port"]),
                                "admin", (guest / "admin-password").read_text().strip(), target="starry")
        client.login()
        client.instance_id = block["scene"]
        project = client.resolve_project()
        settings = client.api("GET", "/api/v1/settings")
        model = "deepseek-flash"
        if ((settings.get("key_sources") or {}).get(model) not in {"store", "env"} or
                ((settings.get("settings") or {}).get("llm") or {}).get("default") != model):
            client.configure_llm_provider(model, model, "https://api.deepseek.com/v1", "deepseek", cred.read_text().strip())
        from native_f4_recovery import recovery_callback, failure_events
        recover = recovery_callback(guest,parent,out,block) if entry.get("allow_readonly_recovery") else None
        row = trial(client, 1, prepared_scene=True, evidence=out, recover_once=recover)
        receipt["native_failures"]=failure_events(guest,row["conversation_id"],set(read(out/"runs-before.json")))
        receipt["recovery_submitted"]=(out/"recovery-submission.json").exists()
        receipt.update({k:row.get(k) for k in ("outcome", "response_id", "elapsed_s", "conversation_id", "samples",
                       "max_base_mm", "max_tote_mm", "max_arm_joint_rad", "new_robot_execution_ids")})
        questions = [q for q in row["clarification_questions"] if "sk-" not in q.lower() and "bearer " not in q.lower()]
        receipt["clarification_questions"] = questions
        observed_messages = client.api("GET", f"/api/v1/chat/sessions/{row['conversation_id']}/messages?page_size=30")
        messages = []
        for message in observed_messages.get("messages") or []:
            if message.get("role") not in {"assistant", "user"}:
                continue
            body = message.get("content")
            if not isinstance(body, str) or "sk-" in body.lower() or "bearer " in body.lower():
                continue
            messages.append(dict(id=message.get("id"), role=message["role"], model=message.get("model"),
                                 created_at=message.get("created_at"), content=body[:4096]))
        save(out / "conversation-evidence.json", dict(conversation=row["conversation_id"], messages=messages))
        old_runs = set(read(out / "runs-before.json"))
        runs = client.api("GET", f"/api/v1/projects/{project}/runs?page_size=100").get("runs") or []
        metered = []
        for run in runs:
            if run["id"] in old_runs or not run.get("trace_id"):
                continue
            if run.get("session_id") and run["session_id"] != row["conversation_id"]:
                continue
            trace_id = run["trace_id"]
            records = client.api("GET", f"/api/v1/metering/traces/{trace_id}?page_size=100").get("records") or []
            metered.append(dict(run=run["id"], endpoint=run.get("endpoint"), trace=trace_id, calls=len(records),
                                tokens=sum(int(r.get("total_tokens") or 0) for r in records)))
        receipt["metering"] = metered
        pose = [json.loads(line) for line in (out / "trajectory.jsonl").read_text().splitlines()]
        begin = read(out / "submission.json")["begin_ns"]
        aligned = bool(pose and pose[0]["t_ns"] <= begin < pose[-1]["t_ns"] and all(
            (r["generation"], r["instance_id"]) == (block["generation"], block["scene"]) and r.get("tote_observed") and r.get("joints") for r in pose))
        commands = parent / "host-command-receipts.jsonl"
        motions = [r["command"] for r in (map(json.loads, commands.read_text().splitlines()) if commands.exists() else [])
                   if begin <= r["received_ns"] <= pose[-1]["t_ns"]]
        current = client.api("GET", f"/api/v1/devices/{client.robot_id}/executions?project_id={project}&limit=200").get("executions") or []
        after = sorted(r["id"] for r in current)
        save(out / "executions-after.json", after)
        receipt.update(trace_aligned=aligned, host_commands=motions, passed=bool(row["pass"] and questions and aligned and not motions
                       and after == read(out / "executions-before.json")
                       and any(r["endpoint"] == model and r["calls"] and r["tokens"] for r in metered)))
    except Exception as exc:
        receipt.update(error=type(exc).__name__, source=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)])
    finally:
        receipt["submitted"] = (out / "submission.json").is_file()
        save(out / "result.json", receipt)
