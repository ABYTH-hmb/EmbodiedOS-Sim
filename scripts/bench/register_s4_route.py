"""Archive the original submitted S4 native ability calls under the shared scene lock."""
from datetime import datetime
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def state_accounting_verified(out, block):
    if not block:
        return False
    before=read(out/"counters-before.json")
    after=read(out/"counters-after.json")
    retained=read(out/"background-buffer/end.json")["last"]
    imports=after["buffer_imported_objects"]-before["buffer_imported_objects"]
    return bool(block["foreground_jobs"]==0 and not read(out/"foreground-workers.json")
                and not read(out/"scheduler-window.json") and before["registered"]==after["registered"]==0
                and before["registration_rejects"]==after["registration_rejects"]
                and imports==retained["acquired"]==retained["released"])


def rows_for(trial, out, spec, block, released):
    cfg=read(out/"registered.json")
    start=read(trial/"formal-start.json")
    capture=read(out/"start.json")
    assert cfg["parent"]==trial.name and cfg["directory"]==out.name and cfg["group"]==spec["group"]
    calls={c["index"]:c for c in block.get("calls",[])}
    windows={x["invocation"]:x for x in block.get("call_pressure_windows",[])}
    ability=cfg["ability"]
    assert ability in ("PlanRoute","GetRobotState","LocateObject","CaptureRGBD","GenerateCandidates")
    state_only=ability=="GetRobotState"
    background_verified=state_accounting_verified(out,block) if state_only else True
    locate=ability=="LocateObject"
    if locate:
        background_verified=False
    if locate and block:
        from native_s4_locate_observation import accounting_verified
        background_verified=accounting_verified(read(out/"counters-before.json"),read(out/"counters-after.json"),
              read(out/"background-buffer/end.json")["last"],read(out/"foreground-workers.json"),read(out/"gate-window.json"),
              read(out/"scheduler-window.json"),cfg["group"],len(calls)) and block["foreground_jobs"]==0
    capture_only=ability=="CaptureRGBD"
    if capture_only:
        from native_s4_capture_observation import capture_accounting
        background_verified=bool(block and block["foreground_jobs"]==0 and capture_accounting(read(out/"counters-before.json"),
              read(out/"counters-after.json"),read(out/"background-buffer/end.json")["last"],read(out/"foreground-workers.json"),
              read(out/"vision-window.json"),read(out/"scheduler-window.json"),len(calls),cfg["group"]))
    candidate_only=ability=="GenerateCandidates"
    if candidate_only:
        from native_s4_candidate_observation import candidate_accounting
        background_verified=bool(block and block["foreground_jobs"]==len(calls) and candidate_accounting(read(out/"counters-before.json"),
              read(out/"counters-after.json"),read(out/"background-buffer/end.json")["last"],read(out/"foreground-workers.json"),
              read(out/"gate-window.json"),read(out/"scheduler-window.json"),list(calls.values()),cfg["group"]))
    if state_only or locate or capture_only or candidate_only:
        from collections import Counter
        invocation_count=Counter(r.get("invocation") for r in calls.values())
        framework_count=Counter(r.get("framework_task") for r in calls.values())
    records=[]
    for file in sorted(out.glob("submission-*.json")):
        sub=read(file)
        idx=sub["index"]
        assert idx==len(records)+1 and file.stem==f"submission-{idx:02}" and 1<=idx<=cfg["calls"]
        assert (sub["scene"],sub["generation"],sub["task"])==(capture["scene"],capture["generation"],ability)
        call=calls.get(idx,{})
        window=windows.get(call.get("invocation"),{})
        functional=bool(call.get("status")=="succeeded" and call.get("worker_verified") and call.get("target_matches")
                        and call.get("framework_task") and call.get("route_ref"))
        if state_only:
            physics=call.get("physics",{})
            functional=bool(call.get("status")=="succeeded" and call.get("target_matches") and
                            call.get("framework_task") and call.get("invocation") and physics.get("verified") and
                            physics.get("joints_observed")==20 and call.get("observation_revision") and
                            invocation_count[call["invocation"]]==1 and framework_count[call["framework_task"]]==1)
        if locate:
            observation=call.get("location",{})
            functional=bool(call.get("status")=="succeeded" and call.get("target_matches") and call.get("revision") and
                            call.get("invocation") and call.get("framework_task") and invocation_count[call["invocation"]]==1
                            and framework_count[call["framework_task"]]==1 and
                            all(observation.get(k) for k in ("gate_verified","reservation_verified","physics_verified")))
        if capture_only:
            artifacts=call.get("capture",{})
            functional=bool(call.get("status")=="succeeded" and call.get("target_matches") and call.get("framework_task")
                            and call.get("invocation") and invocation_count[call["invocation"]]==1 and framework_count[call["framework_task"]]==1
                            and artifacts.get("artifacts_verified") and artifacts.get("reservation_verified"))
        if candidate_only:
            evidence=call.get("candidate",{})
            functional=bool(call.get("status")=="succeeded" and call.get("target_matches") and call.get("framework_task")
                            and call.get("invocation") and invocation_count[call["invocation"]]==1 and framework_count[call["framework_task"]]==1
                            and evidence.get("source_verified") and evidence.get("worker_verified"))
        counters=block.get("queue_counts",{})
        valid_block=bool(background_verified and block.get("queue_balanced") and block.get("common_block_overlap",{}).get("verified")
                         and block.get("stable_physical_trace") and block.get("max_base_displacement_mm",float("inf"))<=1
                         and block.get("host_motion")==0 and block.get("drained") and block.get("browser_closed"))
        passed=bool(functional and valid_block and window.get("verified") and released)
        records.append(dict(directory=out.name,guest_directory=trial.name,group=spec["group"],
                case=ability,load="S4",group_round=idx,formal=True,started=sub["at"],
                submitted=True,passed=passed,api_status=call.get("status"),functional_verified=functional,
                block_verified=valid_block,all_four_sampled_inside=window.get("verified",False),
                scene_released=bool(released),invocation=call.get("invocation"),framework_task=call.get("framework_task"),
                route_ref=call.get("route_ref"),elapsed_s=call.get("latency_s"),
                host_call_begin_ns=call.get("begin_ns"),host_call_end_ns=call.get("end_ns"),
                scene=capture["scene"],generation=capture["generation"],kernel=start["kernel"],seed=start["seed"],
                resources=start["resources"],block_queue_counts=counters,
                trajectory=out.name+"/trajectory.jsonl",submission_file=file.name,
                terminal_file=f"call-{idx:02}.json" if (out/f"call-{idx:02}.json").is_file() else None))
        if state_only:
            row=records[-1]
            row.pop("route_ref")
            row.update(state_physics=physics,observation_revision=call.get("observation_revision"),
                       background_only_verified=background_verified)
        if locate:
            row=records[-1]
            row.pop("route_ref")
            row.update(location=observation,observation_revision=call.get("revision"),sensor_accounting_verified=background_verified)
        if capture_only:
            records[-1].pop("route_ref")
            records[-1].update(capture=artifacts,sensor_accounting_verified=background_verified)
        if candidate_only:
            records[-1].pop("route_ref")
            records[-1].update(candidate=evidence,candidate_ids=call.get("candidate_ids"),revision=call.get("revision"),accounting_verified=background_verified)
    return records


def register(work,trial,spec,state,outcome):
    assert spec["formal"] and spec["option"] in ("--s4-route-block","--s4-state-block","--s4-locate-block","--s4-capture-block","--s4-candidates-block")
    out=work.parent/outcome["block_directory"]
    cfg=read(out/"registered.json")
    assert cfg["formal"] and cfg["calls"]==30
    kind={"--s4-state-block":"state","--s4-route-block":"route","--s4-locate-block":"locate","--s4-capture-block":"capture","--s4-candidates-block":"candidates"}[spec["option"]]
    ability={"state":"GetRobotState","route":"PlanRoute","locate":"LocateObject","capture":"CaptureRGBD","candidates":"GenerateCandidates"}[kind]
    assert cfg["ability"]==ability
    path=out/(kind+"-block.json")
    rows=rows_for(trial,out,spec,read(path) if path.exists() else {},state.get("scene_released"))
    assert rows
    receipt=out/"formal-original-calls.json"
    if receipt.exists():
        assert read(receipt)==rows
    else:
        with receipt.open("x") as handle:json.dump(rows,handle,indent=2)
    path=work/"formal-matrix.json"
    matrix=read(path)
    cell,=[c for c in matrix["formal_cells"] if c["group"]==spec["group"] and c["experiment"]=="A/S1"
           and c["case"]==ability and c["load"]=="S4"]
    prior={r["group_round"]:r for r in cell["trials"]}
    changed=False
    for row in rows:
        idx=row["group_round"]
        if idx in prior:
            if prior[idx]!=row:raise ValueError("Different original S4 ability call already registered")
        else:
            cell["trials"].append(row)
            changed=True
    if not changed:return
    cell["attempted"]=len(cell["trials"])
    cell["passed"]=sum(r["passed"] for r in cell["trials"])
    cell["failed"]=cell["attempted"]-cell["passed"]
    cell["missing"]=cell["target"]-cell["attempted"]
    assert cell["missing"]>=0
    matrix["updated"]=datetime.now().astimezone().isoformat()
    tmp=path.with_suffix(".route.tmp")
    tmp.write_text(json.dumps(matrix,ensure_ascii=False,indent=2)+"\n")
    tmp.replace(path)
