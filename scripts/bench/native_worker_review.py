"""Exercise a native text verification Worker on a completed transport in its original scene."""
import json
import re
import time

from common import TERMINAL_WORKFLOW_STATUSES


def failure_reason(step):
    # Keep the parser diagnostic and byte offset; omit quoted model reply excerpts.
    raw = (step.get("reason") or "").split("附近文本", 1)[0][:400]
    raw = re.sub(r"sk-[A-Za-z0-9_-]+", "[redacted]", raw)
    return re.sub(r"(?i)(?:bearer|api[_-]?key|token|password)\s*[=: ]+\S+", "[redacted]", raw)


def run(client, trial, primary, *, flat_evidence=False, schema_tools=False):
    if schema_tools and not flat_evidence:
        raise ValueError("Schema and native tool review requires source evidence")
    folder = trial / ("worker-review-schema-tools" if schema_tools else "worker-review-flat-evidence" if flat_evidence else "worker-review-control")
    folder.mkdir()
    project = client.resolve_project()
    base = f"/api/v1/projects/{project}"
    runs_path = base + "/runs?page_size=100"
    seen = {r["id"] for r in client.api("GET", runs_path).get("runs", [])}
    old_id = (json.loads((trial/"transport/round-01/s3-approved.json").read_text()) or {}).get("proposal")
    interactions = client.api("GET", f"/api/v1/interactions?status=pending&project_id={project}").get("interactions") or []
    scene = primary["scene"]
    snapshot_path = f"/api/v1/scene-instances/{scene}/snapshot"
    count_commands = lambda: (trial / "host-command-receipts.jsonl").stat().st_size
    initial = count_commands()
    wf = ""
    state = {}
    info = dict(scope="separate read-only verification after S4 loads drained", passed=False,
                parent_workflow=primary["workflow"], scene=scene, generation=primary["generation"])
    try:
        assert client.runtime("GET", snapshot_path)["generation"] == primary["generation"]
        sid = client.create_conversation(title="搬运后的独立结果核验")
        prompt = ("请只读核对已完成的工作流 " + primary["workflow"] +
                  " 中 tote-large-smoke 是否已释放到 pallet-b-slot-r1-c1。请通过 plan.suggest 提交一个可审阅的方案，"
                  "仅分配 map 或 monitor 角色核对当前场景与已有执行证据，说明可以确认的内容及其来源。"
                  "沿用现有场景，禁止复位、移动机器人或重新执行搬运。")
        if flat_evidence:
            prompt += ("请在每个地图及监测子任务的实际任务描述中写清交付格式。核查事实后最终只返回一个 JSON 对象，"
                       "kind 取 result，summary 用一句话说明已证实的内容或缺失证据，evidence 用字符串数组，"
                       "每个元素只写一个实际查到的执行编号或带来源的测量值。没有可引用证据时返回空数组并在 summary 说明。"
                       "evidence 内不用嵌套对象，不复制工具返回的整段 JSON，不猜测编号。")
            info.update(protocol="flat-evidence",reference_control="worker-review-control/result.json")
        if schema_tools:
            prompt += ("请把下面约束逐条写入每个 agent_step 的任务描述。核对地图使用角色提供的 map.query，"
                       "核对工件使用 artifact.list 或 artifact.get，只引用服务端返回的工件或执行编号。"
                       "这些证据在平台接口中；本次无须检索本地文件或调用 grep。"
                       "每步最后一个消息是且仅是一个 JSON 对象，顶层键仅限 kind、summary、evidence；"
                       "子任务编号 subtask_id 不是结果字段。kind 必须为 result，summary 用一句话，"
                       "evidence 为至多三条可核验来源的字符串数组。没有来源时用空数组并如实说明。")
            info.update(protocol="native-schema-and-tools",reference_control="worker-review-control/result.json")
        info["conversation"] = sid
        client.send_plan_message(sid, prompt)
        kind, proposal = client.wait_ready_proposal_or_clarify(
            timeout=300, ignore_run_ids=sorted(seen), ignore_proposal_ids=[old_id] if old_id else [],
            ignore_interaction_ids=[x["id"] for x in interactions])
        info["proposal_kind"] = kind
        if kind != "proposal":
            return
        tasks = (proposal.get("structured_plan") or {}).get("tasks") or []
        roles = [t.get("required_role") for t in tasks]
        info.update(proposal=proposal["id"], revision=proposal["revision"], planned_roles=roles)
        if proposal.get("conversation_id") != sid or not roles or not all(r in ("map", "monitor") for r in roles):
            info["issue"] = "proposal_outside_read_only_worker_scope"
            return
        approved = client.api("POST", f"{base}/plan-proposals/{proposal['id']}/approve", {"revision": proposal["revision"]})
        wf = ((approved.get("workflow_view") or {}).get("workflow") or approved.get("workflow") or {}).get("id", "")
        if not wf:
            raise ValueError("No verification workflow id returned")
        info["workflow"] = wf
        until = time.monotonic() + 300
        while time.monotonic() < until:
            view = client.api("GET", f"{base}/workflows/{wf}/view")["workflow_view"]
            state = view["workflow"]
            if state["status"] in TERMINAL_WORKFLOW_STATUSES:
                break
            time.sleep(2)
        info["terminal"] = state.get("status")
        observed = {t["id"]: t for t in view.get("tasks", [])}
        steps = [dict(id=s["id"], kind=s.get("kind"), role=observed[s["task_id"]].get("required_role"),
                      status=s.get("status"), execution=s.get("execution_ref") or s.get("execution_id"), failure=failure_reason(s),
                      unexpected_eof="unexpected EOF" in (s.get("reason") or "")) for s in view.get("subtasks", [])]
        info["steps"] = steps
        info["physical_commands_added"] = count_commands() != initial
        info["generation_preserved"] = client.runtime("GET", snapshot_path)["generation"] == primary["generation"]
        metered = []
        for job in client.api("GET", runs_path).get("runs", []):
            if job["id"] in seen or job.get("task_id") not in observed or job.get("kind") != "task_execution":
                continue
            trace = job.get("trace_id")
            if not trace:
                continue
            records = client.api("GET", f"/api/v1/metering/traces/{trace}?page_size=100").get("records") or []
            metered.append(dict(run=job["id"],trace=trace,endpoint=job.get("endpoint"),calls=len(records),
                                tokens=sum(int(r.get("total_tokens") or 0) for r in records),
                                models=sorted({r.get("model") or "" for r in records})))
        info["worker_metering"] = metered
        active_roles = {row["role"] for row in json.loads((trial/"native-worker-profile-receipts.json").read_text())["profiles"]}
        info["passed"] = bool(info["terminal"]=="completed" and steps and not info["physical_commands_added"]
                              and info["generation_preserved"] and all(s["status"]=="completed" and s["kind"]=="agent_step"
                              and not s["execution"] and s["role"] in active_roles for s in steps)
                              and any(r["calls"] and r["tokens"] and r["endpoint"]=="deepseek-flash" for r in metered))
        if flat_evidence:
            known={primary["workflow"],primary["scene"],*primary["executions"]}
            receipts=[]
            for step in view.get("subtasks",[]):
                result=step.get("result") or {}
                result=result if isinstance(result,dict) else {}
                evidence=result.get("evidence")
                flat=isinstance(evidence,list) and all(isinstance(item,str) and item.strip() for item in evidence)
                matched=sorted(ref for ref in known if flat and any(ref in item for item in evidence))
                receipts.append(dict(id=step["id"],flat_evidence=bool(flat),source_refs=matched,
                                     summary_present=bool(isinstance(result.get("summary"),str) and result["summary"].strip())))
            info["format_receipts"]=receipts
            info["terminal_and_motion_verified"]=info["passed"]
            info["passed"]=bool(info["passed"] and receipts and all(r["flat_evidence"] and r["summary_present"] for r in receipts)
                                and any(r["source_refs"] for r in receipts))
    except Exception as exc:
        info["issue"] = type(exc).__name__
    finally:
        if wf and state.get("status") not in TERMINAL_WORKFLOW_STATUSES:
            try:
                state = client.api("GET", f"{base}/workflows/{wf}/view")["workflow_view"]["workflow"]
                if state["status"] not in TERMINAL_WORKFLOW_STATUSES:
                    client.api("POST", f"{base}/workflows/{wf}/stop", {"expected_revision": state["revision"]})
            except Exception as exc:
                info["cleanup_issue"] = type(exc).__name__
        with (folder/"result.json").open("x") as out:
            json.dump(info,out,indent=2,ensure_ascii=False)


def compare_failed_review(client, trial, primary, work):
    """Run a separately registered, read-only reporting comparison after the original is terminal."""
    plan=work/"worker-review-format-order.json"
    if not plan.is_file():
        return
    spec=next((x for x in json.loads(plan.read_text())["runs"] if x["directory"]==trial.name),None)
    if spec is None:
        return
    outcome=json.loads((trial/"worker-review-control/result.json").read_text())
    eligible=(not outcome["passed"] and outcome.get("terminal")=="failed" and
              outcome.get("physical_commands_added") is False and outcome.get("generation_preserved") is True and
              outcome.get("parent_workflow")==primary["workflow"] and outcome.get("scene")==primary["scene"] and
              outcome.get("generation")==primary["generation"] and
              any("must be structured JSON" in step.get("failure","") for step in outcome.get("steps",[])))
    if eligible:
        run(client,trial,primary,flat_evidence=True)
    with (trial/"worker-review-format-disposition.json").open("x") as handle:
        json.dump(dict(eligible=eligible,original_workflow=outcome.get("workflow"),source=spec,
                       compared=(trial/"worker-review-flat-evidence/result.json").is_file()),handle,indent=2)
