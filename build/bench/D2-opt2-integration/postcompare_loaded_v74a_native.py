"""S5 F1. Interrupt only this trial's third S2 execution during measured loaded motion."""
import hashlib
import json
import math
from pathlib import Path
import time

from common import TrajectorySampler, fixed_skill_steps, extract_execution_id
from audit_trajectory_clock import inspect as clock_audit


def save(path, data):
    with path.open("x") as fp:
        json.dump(data, fp, indent=2)


def xy_mm(left, right):
    return 1000 * math.dist(left["base_pos"][:2], right["base_pos"][:2])


def carrying(sample, initial_z):
    return bool(sample.get("tote_observed", True) and sample["left_contact"] and sample["right_contact"]
                and sample["tote_pos"][2] - initial_z > 0.080)


def stop_metrics(trace, request_ns, initial_z):
    prior = [r for r in trace if r["t_ns"] < request_ns]
    after = [r for r in trace if r["t_ns"] >= request_ns]
    first = next((r for r in after if r["in_hold"]), None)
    if not prior or not after or not first:
        return dict(observed=False)
    tail = [r for r in after if r["t_ns"] >= first["t_ns"]]
    last = tail[-1]
    return dict(observed=True, before_ns=prior[-1]["t_ns"], hold_ns=first["t_ns"], last_ns=last["t_ns"],
                moving_before=not prior[-1]["in_hold"], loaded_before=carrying(prior[-1], initial_z),
                loaded_on_hold=carrying(first, initial_z), loaded_final=carrying(last, initial_z),
                continuous_hold=all(r["in_hold"] for r in tail), settle_samples=len(tail),
                request_to_hold_ms=(first["t_ns"]-request_ns)/1e6,
                prior_gap_ms=(request_ns-prior[-1]["t_ns"])/1e6,
                request_to_settle_mm=xy_mm(prior[-1],last),
                hold_to_settle_mm=xy_mm(first,last),
                peak_after_hold_mm=max(xy_mm(first,row) for row in tail))


def physical_stop(client, box, step, submit, generation, initial_z):
    # One reader owns both the trigger and trace. Never call _capture_once concurrently.
    path = box/"carry.jsonl"
    sampler = TrajectorySampler(client, out_jsonl=path, hz=30)
    sampler.start()
    try:
        deadline = time.monotonic()+5
        while not sampler.samples and time.monotonic()<deadline:
            time.sleep(.01)
        initial = sampler.samples[-1]
        if not carrying(initial, initial_z) or initial["generation"] != generation:
            raise ValueError("No measured pickup")
        eid = submit(step)
        end = time.monotonic()+180
        moving = False
        while time.monotonic()<end:
            row = sampler.samples[-1]
            if row["generation"] != generation or row["instance_id"] != initial["instance_id"]:
                break
            if xy_mm(initial,row) > 5 and not row["in_hold"] and carrying(row, initial_z):
                moving = True
                break
            time.sleep(.005)
        # Preserve a missed trigger as a failure. Stop only this owned execution once.
        save(box/"stop-intent.json",dict(execution=eid, generation=generation,
             trigger_ns=row["t_ns"], moving=moving, distance_mm=xy_mm(initial,row)))
        request = time.monotonic_ns()
        client.stop_robot_execution(eid)
        reply = time.monotonic_ns()
        save(box/"stop-response.json",dict(request_ns=request, reply_ns=reply, execution=eid))
        final = client.wait_robot_execution(eid, timeout=180, stop_on_waiting_agent=False)
        time.sleep(.8)
    finally:
        samples = sampler.stop()
    outcomes = [e["payload"] for e in final["events"] if e["type"]=="stop.outcome"]
    confirmation = [dict(execution=r.get("execution_id"), safe=r.get("safe"), state=r.get("physical_state"),
                         requires_intervention=r.get("requires_intervention")) for r in outcomes]
    save(box/"stop-outcomes.json",confirmation)
    safety = bool(confirmation and confirmation[-1]["execution"]==eid and confirmation[-1]["safe"] is True
                  and confirmation[-1]["state"]=="hold" and not confirmation[-1]["requires_intervention"])
    metric = stop_metrics(samples,request,initial_z)
    clock = clock_audit(path)
    save(box/"clock.json",clock)
    ok = bool(moving and final["execution"]["id"]==eid and final["execution"]["status"] in ("interrupted","stopped")
              and safety and metric["observed"] and metric["moving_before"] and metric["loaded_before"]
              and metric["loaded_on_hold"] and metric["loaded_final"] and metric["continuous_hold"]
              and metric["settle_samples"]>1 and clock["rate_in_range"] and not clock["clock_anomalies"]
              and all(t["generation"]==generation and t["instance_id"]==client.instance_id for t in samples))
    return dict(execution_id=eid, trigger_verified=moving, hold_confirmed=safety,
                final_status=final["execution"]["status"], stop_ack_ms=(reply-request)/1e6,
                motion=metric, sample_hz=clock["actual_hz"], stop_verified=ok,
                hold_drift_pass=ok and metric["hold_to_settle_mm"]<5,
                strict_request_pass=ok and metric["request_to_settle_mm"]<5)


def loaded_stop(client, guest, trial, spec):
    from scheduler_receipts import read_receipts
    from audit_load_preflight import audit as audit_load
    from audit_lift_stream import audit as lift_stream
    from audit_jaw_transport_incomplete import audit as jaw
    box = trial/"loaded-stop"
    box.mkdir()
    start = json.loads((trial/"formal-start.json").read_text())
    assert spec["formal"]==start["formal"] and spec["protocol"]==start["protocol"]=="matched-loaded-stop-v11" and start["scenario"]=="S5" and start["experiment"]=="F1"
    assert start["delay_ms"]==0 and start["gate"]=="kernel" and start["load"]=="idle"
    assert spec["native_sha256"] == hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    device = client.get_device()
    assert not device.get("current_execution_id") and device["status"] in ("idle","ready","")
    installed = {r["name"]:r["version"] for r in device["installed_skills"]
                 if r.get("enabled") and r["status"]=="installed"}
    steps = fixed_skill_steps(installed)[:3]
    assert all(installed[t["skill_name"]]==t["skill_version"] for t in steps)
    assert steps[2]["input"]["carried_object_ref"]=="tote-large-smoke" and steps[2]["input"]["maximum_speed_mps"]==0.05
    generation = client.reset_scene()
    snap = client.get_mujoco_snapshot()
    assert generation==snap["generation"] and client.instance_id==start["scene"]==snap["instance_id"]
    tote, = [r for r in snap["objects"] if r["source_id"]=="tote-large-smoke"]
    initial_z = tote["pose"]["position"][2]
    before = client.get_embodied_status()["counters"]
    save(box/"before.json",dict(generation=generation, counters=before, initial_z=initial_z, steps=steps))
    names = ["accel","vision","gate","scheduler","feedback","grasp-dispatch"]
    offsets = {name:len(read_receipts(guest,name)) for name in names}
    submitted = []

    def submit(step):
        i = len(submitted)+1
        request = trial.name+"-"+step["id"]
        save(box/f"step-{i}-intent.json",dict(request=request,generation=generation,time_ns=time.monotonic_ns()))
        code, response = client.start_skill_execution(step["skill_name"],step["skill_version"],step["input"],request)
        eid = extract_execution_id(response)
        save(box/f"step-{i}-ack.json",dict(status=code,execution=eid,time_ns=time.monotonic_ns()))
        if code not in (200,201,202) or not eid or eid in submitted:
            raise ValueError("Missing unique execution")
        submitted.append(eid)
        return eid

    prep = []
    sampler = TrajectorySampler(client, out_jsonl=box/"approach-grasp.jsonl",hz=30)
    sampler.start()
    try:
        for step in steps[:2]:
            eid = submit(step)
            response = client.wait_robot_execution(eid,timeout=client.exec_timeout)
            ex = response["execution"]
            assert ex["id"]==eid
            prep.append(dict(execution=eid,status=ex["status"]))
            if ex["status"]!="completed":
                break
    finally:
        sampler.stop()
        save(box/"preparation.json",prep)
    result = dict(preparation=prep,passed=False,injected=False)
    if len(prep)==2 and all(x["status"]=="completed" for x in prep):
        outcome = physical_stop(client,box,steps[2],submit,generation,initial_z)
        save(box/"physical-stop.json",outcome)
        result.update(injected=outcome["trigger_verified"], **outcome)
    after = client.get_embodied_status()["counters"]
    save(box/"after.json",after)
    for name in names:
        save(box/(name+"-window.json"),read_receipts(guest,name,skip_lines=offsets[name]))
    workflows = []
    with (box/"ability-invocations.jsonl").open("x") as output:
        for step, eid in zip(steps,submitted):
            view = client.get_robot_execution(eid)
            assert view["execution"]["id"]==eid
            workflows.append(view["execution"].get("workflow_id"))
            for event in view["events"]:
                v = event.get("payload") or {}
                if not v.get("invocation_id"):
                    continue
                row = dict(execution=eid,skill=step["skill_name"],workflow=view["execution"].get("workflow_id"),
                           invocation_id=v["invocation_id"],ability_task=v.get("ability_task"),
                           action_id=v.get("action_id"),sequence=event["sequence"],event=event["type"],
                           status=v.get("status"),framework_task_id=v.get("framework_task_id"),
                           error_code=(v["error"].get("code") if isinstance(v.get("error"),dict) else None))
                output.write(json.dumps(row)+"\n")
    save(box/"design-qualification.json",dict(execution_ids=submitted,generations=[generation],
         scene_ids=[start["scene"]],workflow=workflows[1] if len(workflows)>1 else None,formal=spec["formal"],experiment="F1"))
    load = audit_load(box)
    save(box/"load-evidence.json",load)
    checks = {}
    for action in ("CloseUntilContact","SetOpening","LiftHeldObject"):
        audit = jaw(box,action)
        save(box/(action+".json"),audit)
        checks[action] = audit["verified"]
    checks["lift_reads"] = lift_stream(box)["transport_verified"]
    counts = {k:after[k]-before[k] for k in ("jobs_completed","jobs_over_budget","buffer_imported_objects",
              "vision_frame_accepts","vision_frame_rejects","accel_worker_grants","accel_worker_finishes")}
    jobs = json.loads((box/"scheduler-window.json").read_text())
    joint = spec["group"]=="Opt1+Opt2"
    checks["mechanisms"] = (counts["accel_worker_grants"]==counts["accel_worker_finishes"]>0
       and counts["vision_frame_accepts"]>0 and counts["buffer_imported_objects"]>0
       and bool(load["observations"]) and ((joint and jobs and counts["jobs_completed"]>0)
            or (not joint and not jobs and counts["jobs_completed"]==0)))
    prep_clock = clock_audit(box/"approach-grasp.jsonl")
    save(box/"prep-clock.json",prep_clock)
    checks["prep_clock"] = prep_clock["rate_in_range"] and not prep_clock["clock_anomalies"]
    result.update(counts=counts,checks=checks,executions=submitted,generation=generation,
                  passed=bool(all(checks.values()) and result.get("hold_drift_pass") and result.get("strict_request_pass")))
    return result
