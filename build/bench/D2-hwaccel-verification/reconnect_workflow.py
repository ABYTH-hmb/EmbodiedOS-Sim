"""Observe a real workflow grasp on a private simulator across one Pilot reconnect."""
import json
from pathlib import Path
import subprocess
import sys
import time

from advance import cred
sys.path.insert(0, "scripts/bench")
import common
from exp_a_latency import DEFAULT_S3_PROMPT
from checkpoint_map import mapinfo, outcome, verify_checkpoint_trace

WORK = Path(__file__).resolve().parent
BENCH = Path("build/bench").resolve()


def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2))
    temp.replace(path)


def executions(client, project):
    return client.api("GET", f"/api/v1/projects/{project}/robot-executions")["executions"]


def bound_grasp(client, project, previous):
    for ex in executions(client, project):
        if (ex["id"] in previous or ex.get("status") != "running" or ex.get("skill_name") != "grasp-object"
                or ex.get("robot_id") != client.robot_id or ex.get("project_id") != project
                or not ex.get("workflow_id") or not ex.get("subtask_id") or not ex.get("request_key")):
            continue
        wid = ex["workflow_id"]
        view = client.api("GET", f"/api/v1/projects/{project}/workflows/{wid}/view")["workflow_view"]
        if view["workflow"]["id"] == wid and any(
            sub["id"] == ex["subtask_id"] and sub.get("execution_ref") == ex["id"] for sub in view["subtasks"]
        ):
            return ex
    return None


def reconnect_trial(client, project, relay, directory, out, row, query_ids=None):
    prefix = out.resolve() / f"workflow-{row['round']:02}"
    tag = str(prefix.relative_to(BENCH))
    previous = {ex["id"] for ex in executions(client, project)}
    src = "--guest" if client.target == "starry" else "--linux"
    args = [sys.executable, "-Bu", str(WORK / "chain.py"), src, str(directory), "--tag", tag,
            "--prompt", DEFAULT_S3_PROMPT, "--rounds", "1", "--credential-file", str(cred)]
    receipt = out / f"fault-{row['round']:02}.json"
    with prefix.with_suffix(".log").open("x") as log, subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT) as child:
        try:
            deadline = time.monotonic()+450
            while time.monotonic()<deadline and child.poll() is None:
                ex = bound_grasp(client, project, previous)
                if ex:
                    break
                time.sleep(.6)
            else:
                raise RuntimeError("No new running workflow-bound grasp observed before the deadline or workflow exit")
            eid, key = ex["id"], ex["request_key"]
            row.update(project_id=project, robot_id=client.robot_id, workflow_id=ex["workflow_id"],
                       subtask_id=ex["subtask_id"], execution_id=eid, request_key=key, map_before=mapinfo(client, project))
            instance = client.api("GET", f"/api/v1/projects/{project}/simulation/snapshot")["simulation"]["instance"]
            active = client.runtime("GET", "/api/v1/runtime")["active_instance_id"]
            if not active or active != instance["instance_id"]:
                raise RuntimeError("Project scene differs from the active simulated scene")
            client.instance_id = active
            physics = client.get_mujoco_snapshot()
            row.update(generation=physics.get("generation"), scene_instance_id=physics.get("instance_id"))
            number = relay.current()
            if number is None:
                raise RuntimeError("No single Pilot connection on this test relay")
            state = client.get_robot_execution(eid, after_sequence=2147483647)["execution"]["status"]
            if state != "running":
                raise RuntimeError(f"Grasp changed to {state} before disconnect")
            t0 = time.monotonic()
            relay.disconnect(number)
            row.update(disconnected=True, previous_connection=number, disconnect_unix_s=time.time())
            save(receipt, row)
            deadline = t0+90
            while time.monotonic()<deadline:
                new = relay.current()
                if new is not None and new>number and (client.get_device().get("pilot") or {}).get("status")=="online":
                    break
                time.sleep(.4)
            else:
                raise RuntimeError("Pilot did not reconnect within 90 seconds")
            row.update(reconnected=True, next_connection=new, reconnect_s=time.monotonic()-t0)
            save(receipt, row)
            deadline = time.monotonic()+500
            history = []
            stable_terminal = {"completed","failed","stopped","cancelled","canceled"}
            while time.monotonic()<deadline:
                try:
                    original = client.get_robot_execution(eid, after_sequence=2147483647)["execution"]
                    if original["id"] != eid:
                        raise RuntimeError("The observation changed to a different execution")
                    state = original["status"]
                except common.SemanticError:
                    state = "observation_unavailable"
                if not history or history[-1]["status"] != state:
                    history.append(dict(since_disconnect_s=time.monotonic()-t0,status=state))
                if state in stable_terminal:
                    break
                if child.poll() is not None:
                    break
                time.sleep(1 if state in {"interrupted","observation_unavailable","waiting_agent"} else .4)
            row["execution_observations"] = history
            row["terminal_verified"] = state in stable_terminal
            row["final_status"] = state
            row.update(outcome(client, project, row["map_before"]))
            if query_ids:
                ids = query_ids(project, client.robot_id, key)
            else:
                current = executions(client, project)
                if len(current)>=200:
                    raise RuntimeError("Project execution listing is at its server-side limit")
                ids = [e["id"] for e in current if e.get("request_key")==key and e.get("robot_id")==client.robot_id]
            row.update(execution_rows=ids, duplicate_violations=max(0,len(ids)-1),
                       same_execution_completed=ids==[eid] and state=="completed")
        finally:
            save(receipt, row)
            row["workflow_runner_exit"] = child.wait()
            result = prefix / "round-01/result.json"
            if result.exists():
                wf = json.loads(result.read_text())["s3_live_ai"]
                row.update(workflow_status=wf["status"], workflow_xy_mm=(wf.get("physical") or {}).get("end_place_err_xy_mm"),
                           workflow_result=str(result.relative_to(BENCH)), observed_workflow_id=wf.get("workflow_id"))
            if "map_after" in row:
                verify_checkpoint_trace(row, result.with_name("s3-trajectory.jsonl"))
            save(receipt, row)
    if row.get("workflow_id") != row.get("observed_workflow_id") or not row.get("observed_workflow_id"):
        raise RuntimeError("The injected grasp and submitted workflow could not be matched")


def collect(client, project, relay, directory, out, query_ids=None, recover=None, *, rounds=10):
    rows = []
    if not 1 <= rounds <= 10:
        raise ValueError("Expected between 1 and 10 independent trials")
    for n in range(1, rounds + 1):
        row = dict(round=n, disconnected=False)
        try:
            reconnect_trial(client, project, relay, directory, out, row, query_ids)
        except Exception as err:
            row["error"] = str(err)[:500]
        rows.append(row)
        save(out / "result.json", dict(planned=rounds, rows=rows))
        print(n, row.get("same_execution_completed"), row.get("map_revision_advanced"), row.get("error"), flush=True)
        recovery = out/f"workflow-{n:02}/round-01/scene-recovery.json"
        if row.get("error") or row.get("workflow_runner_exit") or recovery.exists():
            if n<rounds and recover is not None and recovery.is_file() and row.get("disconnected"):
                replacement = recover(recovery)
                if replacement is not None:
                    client, project = replacement
                    continue
            if n<rounds or row.get("error"):
                raise RuntimeError(f"F2 fixture requires review after round {n}; artifacts retained")
