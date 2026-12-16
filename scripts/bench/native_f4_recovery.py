"""Bounded same-session recovery after a confirmed native leader failure and zero robot actions."""
import json
from pathlib import Path
import time

from native_f4_invalid import read, save


def failure_events(guest, conversation, previous_runs):
    events=[]
    for line in (guest/"run/serial.log").read_text(errors="replace").splitlines():
        try:
            item=json.loads(line)
        except ValueError:
            continue
        if not isinstance(item,dict) or item.get("msg")!="run 失败" or item.get("session_id")!=conversation:
            continue
        if not item.get("run_id") or item["run_id"] in previous_runs:
            continue
        detail=str(item.get("error",""))
        if "tool minimap_query not found in toolsNode indexes" in detail:
            reason="unknown_minimap_query"
        elif 'failed to get skill: 技能 "map_query_placeholder" 不存在' in detail:
            reason="unknown_map_query_placeholder_skill"
        elif "status code: 522" in detail and "unexpected end of JSON input" in detail:
            reason="provider_522_empty_json"
        else:
            reason="other_run_failure"
        events.append(dict(cause=reason,time=item.get("time"),run=item["run_id"],trace=item.get("trace_id")))
    return events


def recovery_callback(guest, parent, out, block):
    def recover(client, conversation, previous_runs, previous_executions, previous_proposal, previous_interactions, execution_endpoint):
        events=failure_events(guest,conversation,previous_runs)
        if not events:
            raise RuntimeError("No same-session native failure receipt")
        source=events[-1]
        record=dict(source=source,conversation=conversation,submitted=False)
        save(out/"first-attempt-failure.json",record)
        project=client.resolve_project()
        snapshot=client.runtime("GET","/api/v1/scene-instances/"+block["scene"]+"/snapshot")
        ids={r["id"] for r in client.api("GET",execution_endpoint).get("executions",[])}
        active=client.api("GET",f"/api/v1/projects/{project}/plan-proposals/active",expected=(200,404)).get("plan_proposal") or {}
        interactions={r["id"] for r in client.api("GET",f"/api/v1/interactions?status=pending&project_id={project}").get("interactions") or []}
        begin=read(out/"submission.json")["begin_ns"]
        host=parent/"host-command-receipts.jsonl"
        motion=any(json.loads(l)["received_ns"]>=begin for l in host.read_text().splitlines()) if host.exists() else False
        if (ids!=previous_executions or active.get("id")!=previous_proposal.get("id") or interactions!=previous_interactions
                or snapshot["generation"]!=block["generation"] or motion):
            raise RuntimeError("Unsafe state for read-only dialogue retry")
        if source["cause"] in ("unknown_minimap_query","unknown_map_query_placeholder_skill"):
            prompt="请继续处理我的原始请求。若需查询地图，使用当前会话已提供的 map_query 工具及其声明参数。"
        elif source["cause"]=="provider_522_empty_json":
            time.sleep(2)
            prompt=read(out/"submission.json")["text"]
        else:
            raise RuntimeError("No recovery for this failure")
        runs={r["id"] for r in client.api("GET",f"/api/v1/projects/{project}/runs?page_size=100").get("runs") or []}
        if source["run"] not in runs:
            raise RuntimeError("Failed run not found in native project")
        save(out/"recovery-submission.json",dict(source=source,conversation=conversation,begin_ns=time.monotonic_ns(),
             text=prompt,previous_executions=sorted(ids),host_motion=False,generation=block["generation"]))
        client.send_plan_message(conversation,prompt)
        return client.wait_ready_proposal_or_clarify(timeout=180,ignore_run_ids=sorted(runs),
               ignore_interaction_ids=sorted(interactions),ignore_proposal_ids=[active["id"]] if active.get("id") else [])
    return recover
