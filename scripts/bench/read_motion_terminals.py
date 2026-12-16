"""Collect motion terminal evidence after the measured workflow and before scene teardown."""
import json
from pathlib import Path
import re
from urllib.parse import quote


def safe_message(s):
    value=str(s or "")
    if re.search(r"(?i)(bearer\s|api[_-]?key|sk-[a-z0-9]{10,}|token=|password)",value):
        return "[redacted]"
    return value[:1500]


def contact_evidence(payload, result):
    """Keep physical contact flags if the original action returned them."""
    rows=[]
    for source in (payload, result):
        if not isinstance(source,dict):
            continue
        observations=source.get("observations")
        if not isinstance(observations,list):
            continue
        for obs in observations:
            if not isinstance(obs,dict) or obs.get("kind")!="manipulation.required_tool_contact":
                continue
            value=obs.get("value")
            if not isinstance(value,dict):
                continue
            flags={k:value[k] for k in ("contact_maintained","support_transfer_confirmed","slip_detected",
                                       "overload_detected","sensor_fault","hold_confirmed") if type(value.get(k)) is bool}
            if flags:
                flags["observed_at"]=safe_message(obs.get("observed_at"))
                if flags not in rows:
                    rows.append(flags)
    return rows


def lift_evidence(events, action, generation):
    """Extract only measured load observations for this lift, without another request."""
    import math
    from datetime import datetime

    allowed_tools = ("component://tool/left", "component://tool/right")
    reasons = {"descriptor_unavailable", "state_unavailable", "sensor_fault", "hook_contact_missing",
               "clamp_contact_missing", "hook_force_low", "clamp_force_low", "vertical_support_low",
               "relative_motion_high", "force_limit_exceeded"}
    rows = []
    if not action:
        return rows

    def extract(obs):
        if not isinstance(obs, dict) or obs.get("kind") != "lift_progress":
            return
        data = obs.get("value")
        if not isinstance(data, dict):
            return
        # The guest emits lift-<generation>-<state.observed_at>. Reject stale generations.
        revision = obs.get("revision")
        if not isinstance(revision, str) or not revision.startswith(f"lift-{generation}-"):
            return
        try:
            observed = datetime.fromisoformat(revision.split("-", 2)[2].replace("Z", "+00:00"))
        except (IndexError, ValueError):
            return
        if observed.tzinfo is None:
            return
        state = data.get("tool_states")
        sensors = {}
        for ref in allowed_tools:
            reading = state.get(ref) if isinstance(state, dict) else None
            if not isinstance(reading, dict):
                continue
            values = {k: reading[k] for k in ("hook_contact", "clamp_contact", "sensor_fault")
                      if type(reading.get(k)) is bool}
            for k in ("hook_force_n", "clamp_force_n", "hook_support_ratio", "hook_tangential_speed_m_s"):
                num = reading.get(k)
                if type(num) in (float, int) and math.isfinite(num):
                    values[k] = num
            sensors[ref] = values
        flags = {k: data[k] for k in ("stable_load", "object_follows_tools", "overloaded", "sensor_fault")
                 if type(data.get(k)) is bool}
        causes = data.get("reasons")
        codes = [r for r in causes if isinstance(r, str) and r.rpartition(":")[0] in allowed_tools
                 and r.rpartition(":")[2] in reasons] if isinstance(causes, list) else []
        item = dict(state_at=observed.isoformat(), tools=sensors, flags=flags, reasons=codes)
        if item not in rows:
            rows.append(item)

    for event in events:
        payload = event.get("payload")
        if not isinstance(payload, dict) or payload.get("action_id") != action:
            continue
        if event.get("type") == "observation.recorded":
            extract(payload.get("observation"))
        elif event.get("type") in ("action.terminal", "feedback.emitted"):
            for part in (payload, payload.get("result"), payload.get("feedback")):
                if not isinstance(part, dict):
                    continue
                obs = part.get("observations")
                if isinstance(obs, list):
                    for one in obs:
                        extract(one)
    return rows


def collect(client, trial, executions, generation):
    path=trial/"host-command-receipts.jsonl"
    commands=[]
    for line in path.open() if path.is_file() else ():
        row=json.loads(line)
        if row["scene"]!=client.instance_id or row["generation"]!=generation:continue
        cmd=row["command"]
        record=dict(command=cmd,robot=row["robot"],received_ns=row["received_ns"])
        try:
            got=client.runtime("GET","/api/v1/robots/"+quote(row["robot"],safe="")+"/commands/"+quote(cmd,safe=""))
            if got.get("command_id")!=cmd or got.get("robot_id")!=row["robot"]:
                raise ValueError("Command identity mismatch")
            record.update({k:got.get(k) for k in ("status","type","accepted_at","started_at","finished_at","updated_at","timeout_seconds")})
            record["message"]=safe_message(got.get("message"))
            detail=got.get("details") or {}
            track=detail.get("joint_tracking") or {}
            record["tracking"]={k:v for k,v in track.items()
                                if k in ("max_error_rad","position_tolerance_rad","errors_rad","reached","settled","within_tolerance")}
            points=(got.get("trajectory") or {}).get("points") or []
            if points:
                record["trajectory_duration_s"]=points[-1].get("time_from_start_seconds")
                record["target_positions"]=points[-1].get("positions")
        except Exception as exc:
            record["unavailable"]=type(exc).__name__
        commands.append(record)
    actions=[]
    for eid in executions:
        try:
            view=client.get_robot_execution(eid)
            if view["execution"]["id"]!=eid:raise ValueError("Execution identity mismatch")
            for event in view["events"]:
                data=event.get("payload") or {}
                if event["type"]!="action.terminal":continue
                result=data.get("result") or {}
                error=data.get("error") or (result.get("error") if isinstance(result,dict) else None) or {}
                actions.append(dict(execution=eid,invocation=data.get("invocation_id"),action=data.get("action_id"),
                    task=data.get("ability_task"),status=data.get("status") or (result.get("status") if isinstance(result,dict) else None),
                    error_code=error.get("code") if isinstance(error,dict) else None,
                    error=safe_message(error.get("message") if isinstance(error,dict) else error)))
                if data.get("ability_task")=="MoveEndEffector":
                    actions[-1]["contact_checks"]=contact_evidence(data,result)
                if data.get("ability_task")=="LiftHeldObject":
                    actions[-1]["lift_observations"]=lift_evidence(view["events"],data.get("action_id"),generation)
        except Exception as exc:
            actions.append(dict(execution=eid,unavailable=type(exc).__name__))
    return dict(scene=client.instance_id,generation=generation,host_commands=commands,actions=actions)
