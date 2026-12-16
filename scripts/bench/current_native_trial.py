"""Read the live KVM process, task ledger, and last complete records without touching the robot."""
import argparse
from datetime import datetime
import json
import os
import re
from pathlib import Path


def read(path):
    return json.loads(path.read_text()) if path.is_file() else {}


def tail_record(path):
    if not path.is_file() or not path.stat().st_size:
        return {}
    with path.open("rb") as stream:
        size = stream.seek(0, 2)
        stream.seek(max(0, size - 65536))
        for line in reversed(stream.read().splitlines()):
            try:
                return json.loads(line)
            except (ValueError, UnicodeDecodeError):
                continue
    return {}


def qemu_runtime_identity(pid):
    proc=Path("/proc")/str(pid)
    args=(proc/"cmdline").read_bytes().split(b"\0")
    flags={}
    for flag in ("-machine","-accel","-cpu","-smp","-m"):
        token=flag.encode()
        if token in args:
            flags[flag]=os.fsdecode(args[args.index(token)+1])
    kvm_device=kvm_vm=False
    vcpus=set()
    readable=False
    try:
        for fd in (proc/"fd").iterdir():
            try:
                target=os.readlink(fd)
            except FileNotFoundError:
                continue
            kvm_device |= target=="/dev/kvm"
            kvm_vm |= target=="anon_inode:kvm-vm"
            if target.startswith("anon_inode:kvm-vcpu:"):
                vcpus.add(target.rsplit(":",1)[-1])
        readable=True
    except PermissionError:
        pass
    seed_drives=[os.fsdecode(a).split(",") for a in args if a.startswith(b"file=/tmp/eos-") and b"seed.img," in a]
    seed_flags=dict(part.split("=",1) for part in seed_drives[0] if "=" in part) if len(seed_drives)==1 else {}
    storage={k:seed_flags[k] for k in ("format","snapshot","file") if k in seed_flags}
    return dict(pid=pid,launch_flags=flags,seed_drive=storage,kvm_device_open=kvm_device,kvm_vm_open=kvm_vm,
                vcpu_handles=sorted(vcpus),fd_directory_readable=readable,
                boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                observed=datetime.now().astimezone().isoformat())


def standalone_ability_progress(work, trial):
    plans=read(work/"s4-route-block-order.json").get("runs",[])
    cfg=next((r for r in plans if r["parent"]==trial.name),None)
    if not cfg:
        return {}
    out=work.parent/cfg["directory"]
    ended=len(list(out.glob("call-*.json")))
    submitted=max(ended,len(list(out.glob("submission-*.json"))))
    row=dict(scenario="S1",load="S4",ability=cfg["ability"],formal=cfg["formal"],box_in_chain=None,
             ability_block=out.name,calls_submitted=submitted,calls_returned=ended,calls_target=cfg["calls"])
    if out.exists():
        row["phase"]="s4_ability_calls" if submitted else "arming_s4_ability_loads"
    kind={"LocateObject":"locate","GetRobotState":"state","PlanRoute":"route","CaptureRGBD":"capture","GenerateCandidates":"candidates"}[cfg["ability"]]
    terminal=read(trial/(kind+"-only-result.json"))
    if terminal:
        row.update(phase="s4_ability_terminal",passed=terminal.get("passed"))
    elif cfg["ability"]=="CaptureRGBD":
        for check in read(work/"f4-formal-order.json").get("runs",[]):
            if check["parent"]!=trial.name:
                continue
            folder=work.parent/check["directory"]
            if not folder.exists() or (folder/"f4-formal-terminal.json").is_file():
                continue
            condition=next((k for k in check["order"] if not (folder/k/"result.json").is_file()),"collecting")
            row.update(scenario="S5",load="按设计故障条件",formal=True,phase="f4_formal_measurement",
                       fault_trial=folder.name,group_round=check["group_round"],fault_condition=condition)
            break
    return row


def live_trials(work):
    results = []
    formal = read(work/"formal-live-active.json")
    for entry in Path("/proc").glob("[0-9]*/comm"):
        try:
            if not entry.read_text().strip().startswith("qemu-system"):
                continue
            argv = (entry.parent/"cmdline").read_bytes().split(b"\0")
            drives = [os.fsdecode(arg).split(",", 1)[0][5:] for arg in argv
                      if arg.startswith(b"file=/tmp/eos-") and b"seed.img," in arg and b"snapshot=on" in arg]
            if len(drives)!=1:
                continue
            guest = Path(drives[0]).parent
            pid = int(entry.parent.name)
            pidfile = guest/"run/pid"
            if not pidfile.is_file() or int(pidfile.read_text()) != pid:
                continue
        except (FileNotFoundError, ProcessLookupError, ValueError):
            continue
        config = read(guest/"continue-run.json")
        if not config.get("stage") or Path(config["stage"]).name != config["stage"]:
            continue
        trial = work.parent/config["stage"]
        boot = read(trial/"exp_a/boot-evidence.json")
        start = read(trial/"formal-start.json")
        scene_ready = read(trial/"exp_a/fault-ready.json")
        chain_trial=trial.name.startswith("D2-formal-chain-idle-")
        active=read(trial/"chain-active.json") if chain_trial else {}
        box=active.get("box_in_chain")
        design_idle=trial.name.startswith(("D2-formal-design-single-idle-","D2-formal-design-chain-idle-"))
        natural_s4=trial.name.startswith(("D2-qual-s4-natural-","D2-formal-s4-natural-"))
        design_s4_chain=trial.name.startswith(("D2-qual-design-chain-s4-","D2-formal-design-chain-s4-"))
        if design_idle or design_s4_chain:
            box=next((i for i in (2,1) if (trial/f"box-{i:02}").is_dir()),None)
        evidence=trial/f"box-{box:02}" if box in (1,2) else trial
        result = read(evidence/"transport/round-01/result.json").get("s3_live_ai") or {}
        act = tail_record(evidence/"ability-invocations.jsonl")
        trace = evidence/"transport/round-01/s3-trajectory.jsonl"
        fixed_trial=trial.name.startswith(("D2-qual-hold-idle-","D2-formal-s2-fixed-","D2-qual-s4-fixed-","D2-formal-s4-fixed-","D2-diag-fixed-buffer-","D2-diag-fixed-batch-","D2-diag-fixed-cpu-","D2-diag-fixed-browser-"))
        if fixed_trial:
            fixed_traces=list((trial/"trajectories").glob("traj_*.jsonl"))
            if len(fixed_traces)==1:
                trace=fixed_traces[0]
        sample = tail_record(trace)
        mechanisms = boot.get("mechanisms",config.get("mechanisms",[]))
        group = "Opt1+Opt2" if "periodic-control-accounting" in mechanisms else (
                "Opt2" if "vision-frame-gate" in mechanisms and "ability-scheduler" not in mechanisms else "unclassified")
        row = dict(directory=trial.name, group_by_configuration=group, pid=pid,
                   kernel_sha256=boot.get("kernel_sha256",config.get("kernel_sha256")),
                   staging_sha256=boot.get("userland_staging_sha256"),seed_inode=boot.get("seed_inode"),
                   qemu_acceleration=boot.get("qemu_accel"),guest_cpu=boot.get("guest_cpu"),
                   guest_mib=boot.get("guest_mib"), mechanisms=mechanisms, phase="preheat")
        try:
            row["live_virtualization"]=qemu_runtime_identity(pid)
        except (FileNotFoundError,ProcessLookupError):
            continue
        diagnostic=re.fullmatch(r"D2-diag-(stale|accounting|candidate|dispatch|reobserve-fixed|reobserve|reclaim)-opt(?:12|2)-(?:cycles|feedback)-r([0-9]+)(?:-a([0-9]+))?",trial.name)
        if diagnostic:
            case,number,attempt=diagnostic.groups()
            row.update(formal=False,diagnostic=case,diagnostic_round=int(number),attempt=int(attempt or 1),
                       pair=None,group_round=None)
            if case in ("stale","reclaim","reobserve","reobserve-fixed") and (trial/"transport/round-01").is_dir():
                row.update(box_in_chain=1,scenario="navigation stale hold followed by one recovery box" if case=="stale" else ("single-box grasp clearance reobservation" if case.startswith("reobserve") else "single-box post-reclamation diagnostic"))
        if formal.get("directory")==trial.name:
            row.update({k:formal[k] for k in ("pair","group_round","attempt","box_in_chain","formal","order_in_pair")
                        if k in formal})
        if chain_trial:
            planned=re.sub(r"-a[0-9]+$","",trial.name)
            design=next((r for r in read(work/"chain-idle-order.json").get("runs",[]) if r["directory"]==planned),{})
            row.update({k:design[k] for k in ("formal","pair","order_in_pair","group_round","attempt") if k in design})
            attempt=config.get("chain_attempt",design.get("attempt",1))
            row.update(formal=attempt==1,attempt=attempt,scenario="S3",experiment="B",box_in_chain=box,
                       approval_policy="live_scope_and_task_model_v2" if config.get("verify_robot_model") else "original",
                       chain_phase=active.get("phase","preheat"))
        if design_idle or natural_s4 or design_s4_chain:
            order="design-native-idle-series-order.json" if design_idle else "s4-natural-order.json"
            if design_s4_chain:order="design-s4-chain-order.json"
            spec=next((r for r in read(work/order).get("runs",[]) if r["directory"]==trial.name),{})
            row.update({k:spec[k] for k in ("formal","load","scenario","pair","group_round","input_condition","prompt_sha256") if k in spec})
            row["application_revision"]=config.get("clearance_revision")
            if design_idle or design_s4_chain:
                row.update(box_in_chain=box,registered_boxes=spec.get("boxes"))
        if start:
            row.update(seed=start["seed"],scene=start["scene"],initial_generation=start["generation"])
        elif scene_ready:
            row["scene"]=scene_ready.get("scene_id")
        if sample:
            row.update(scene=sample.get("instance_id"),sample_generation=sample.get("generation"),
                       trajectory_written=datetime.fromtimestamp(trace.stat().st_mtime).astimezone().isoformat(),
                       phase="observing_trajectory")
        round_dir=evidence/"transport/round-01"
        initial=read(round_dir/"studio-user-input.json")
        if initial:
            row.update(server_confirmed_input=initial.get("verified"),followup_user_messages=initial.get("followup_user_messages"))
        submitted=read(round_dir/"s3-submitted.json")
        ready=read(round_dir/"first-ready-proposal.json")
        approved=read(round_dir/"s3-approved.json")
        if submitted:
            row.update(phase="model_request_submitted",conversation=submitted["conversation"],model=submitted["model"],
                       submitted_at=submitted["observed"])
        if ready:
            row.update(phase="model_proposal_ready",conversation=ready["conversation"],proposal=ready["proposal"])
        if approved:
            row.update(phase="workflow_approved",workflow=approved["workflow"],approval_at=approved["observed"])
        observed=tail_record(round_dir/"active-observations.jsonl")
        if approved and observed and observed.get("workflow")==approved["workflow"]:
            active=[s for s in observed["subtasks"] if s.get("execution_id") and s.get("status") in ("running","paused")]
            if len(active)==1:
                step=active[0]
                row.update(phase="workflow_"+step["status"],skill=step["skill_name"],skill_execution=step["execution_id"],
                           status_observed_host_ns=observed["receive_ns"])
            elif not active:
                finished=[step for step in observed["subtasks"] if step.get("execution_id") and step["status"]=="completed"]
                if finished:
                    waiting=[step for step in observed["subtasks"] if not step.get("execution_id") and step["status"]=="running"]
                    phase="workflow_between_steps" if len(finished)<4 else "workflow_awaiting_terminal"
                    if len(finished)==4 and waiting:
                        phase="post_transport_agent_work"
                    row.update(phase=phase,completed_robot_steps=len(finished),last_observation_ns=observed["receive_ns"])
        host=tail_record(trial/"host-command-receipts.jsonl")
        if host and sample and host.get("scene")==sample.get("instance_id") and host.get("generation")==sample.get("generation"):
            row.update(physical_command_observed=True,last_host_command=host["command"],last_host_received_ns=host["received_ns"])
        resource_wait=read(trial/"approved-scope-resource-wait.json")
        if resource_wait and not act and not result:
            row.update(workflow=resource_wait["workflow"],proposal=resource_wait["proposal"],
                       last_observed_task_reason=resource_wait["task"]["reason"],
                       resource_observed_at=resource_wait["observed"])
        if chain_trial and row["phase"]=="workflow_approved" and not act and not result and not row.get("physical_command_observed"):
            wait=read(evidence/"waiting-resource-observed.json")
            if wait and wait.get("workflow")==row.get("workflow") and wait.get("subtask_count")==0:
                log=evidence/"transport/round-01/runner.log"
                if log.is_file():
                    last_state=next((line for line in reversed(log.read_text(errors="replace").splitlines())
                                     if "|t=" in line and "|st=" in line),"")
                    if ":pending:waiting_resource" in last_state and last_state.rstrip().endswith("|st="):
                        row.update(phase="waiting_resource_before_first_skill",last_observed_task_reason="waiting_resource",
                                   resource_observed_at=wait["observed"],approved_models=wait["approved_models"],
                                   observed_device_model=wait["device_model"])
        if act:
            row.update(phase="workflow" if act.get("workflow") else row["phase"],workflow=act.get("workflow"),skill_execution=act.get("execution"),
                       skill=act.get("skill"),ability=act.get("ability_task"),last_event=act.get("event"))
        if row.get("physical_command_observed") and act:
            row["phase"]="workflow_with_physical_commands"
        if result:
            row.update(phase="collecting_terminal_evidence",workflow=result.get("workflow_id"),
                       workflow_terminal=result.get("status"))
        if trial.name.startswith("D2-diag-") and not sample:
            row["phase"]="native_diagnostic" if (trial/"clock-smoke.json").is_file() else "preheat"
        if trial.name.startswith("D2-formal-s1-route-"):
            planned=re.sub(r"-a[0-9]+$","",trial.name)
            design=next((r for r in read(work/"s1-route-order.json").get("runs",[]) if r["directory"]==planned),{})
            if planned!=trial.name:
                design=dict(design,attempt=int(trial.name.rsplit("-a",1)[1]))
            row.update({k:design[k] for k in ("formal","pair","order_in_pair","group_round","box_in_chain","attempt") if k in design})
            row.update(scenario="S1",ability="PlanRoute")
            if start:
                row["phase"]="ready_for_ability"
            if (trial/"s1-preflight.json").is_file():
                row["phase"]="measuring_ability"
            terminal=read(trial/"s1-result.json")
            if terminal:
                row.update(phase="collecting_terminal_evidence",invocation=terminal["invocation"],ability_terminal=terminal["status"])
        gripper=read(trial/"gripper-series-state.json")
        if gripper:
            row.update(scenario="S1", ability="SetOpening", phase="gripper_series_"+gripper["phase"])
            if gripper.get("group_round"):
                row.update(pair=gripper["pair"],group_round=gripper["group_round"],host_route_pair=gripper["route_pair"],
                           gripper_directory=gripper["directory"])
            row.pop("ability_terminal",None)
            row.pop("invocation",None)
        sensor=read(trial/"sensor-series-state.json")
        if sensor:
            row.update(scenario="S1",phase="sensor_series_"+sensor["phase"])
            if sensor.get("ability"):
                row.update(ability=sensor["ability"],pair=sensor["pair"],group_round=sensor["group_round"],
                           host_route_pair=sensor["route_pair"],sensor_directory=sensor["directory"])
                row.pop("ability_terminal",None)
                row.pop("invocation",None)
        if trial.name.startswith("D2-formal-s1-workers-"):
            plans=read(work/"s1-workers-order.json").get("blocks",[])
            plans=plans+read(work/"s1-workers-continuations.json").get("runs",[])
            cohort=next((x for x in plans if x["directory"]==trial.name),{})
            row.update(scenario="S1",formal=True,block=cohort.get("block"),order_in_pair=cohort.get("order_in_pair"),
                       attempt=cohort.get("attempt"),box_in_chain=None)
            active_worker=read(trial/"workers-active.json")
            if active_worker:
                row.update(phase=active_worker["phase"],ability=active_worker.get("ability"),group_round=active_worker.get("group_round"),
                           pair=active_worker.get("pair"))
        if fixed_trial:
            buffer_control=trial.name.startswith("D2-diag-fixed-buffer-")
            if trial.name.startswith(("D2-qual-s4-fixed-","D2-formal-s4-fixed-")):
                spec=next((s for s in read(work/"s4-fixed-order.json").get("runs",[]) if s["directory"]==trial.name),{})
                row.update(load="S4",strict_s4_requested=True)
                row["loads_started"]=[n for n in ("browser","buffer","planning","cpu") if (trial/("background-"+n)/"start.json").is_file()]
            elif trial.name.startswith("D2-diag-fixed-browser-"):
                spec=read(work/("browser-control-motion-order.json" if trial.name.endswith("-a3") else "browser-control-retest-order.json" if trial.name.endswith("-a2") else "browser-control-order.json"))
                if spec.get("directory")!=trial.name: spec={}
                row.update(formal=False,load="native_studio_browser_only")
                sample=tail_record(trial/"background-browser/samples.jsonl")
                if sample: row["load_observation"]=sample["sample"]
            elif trial.name.startswith("D2-diag-fixed-cpu-"):
                spec=read(work/"cpu-control-order.json")
                if spec.get("directory")!=trial.name: spec={}
                row.update(formal=False,load="four_guest_cpu_workers_only")
                load_sample=tail_record(trial/"background-cpu/samples.jsonl")
                baseline={w["worker"]:w for w in load_sample.get("initial",[])}
                if load_sample:
                    row["load_observation"]=dict(phase=load_sample["phase"],host_received_ns=load_sample["host_received_ns"],
                        workers=[dict(pid=w["pid"],tid=w["tid"],batches=w["batches"],
                                      cpu_s_since_first=(w["cpu_ns"]-baseline[w["worker"]]["cpu_ns"])/1e9
                                      if w["worker"] in baseline else None) for w in load_sample.get("workers",[])])
            elif trial.name.startswith("D2-diag-fixed-batch-"):
                spec=read(work/"batch-control-order.json")
                if spec.get("directory")!=trial.name: spec={}
                row.update(formal=False,load="class3_batch_planning_only")
            elif buffer_control:
                spec=read(work/("buffer-control-retest-order.json" if trial.name.endswith("-a2") else "buffer-control-order.json"))
                if spec.get("directory")!=trial.name:
                    spec={}
                row.update(formal=False,load="class3_retained_buffers_only")
                buffer=read(trial/"background-buffer/start.json").get("first_qualified",{})
                if buffer:
                    row.update(buffer_owner=buffer.get("owner_pid"),held_bytes_at_start=buffer.get("held_bytes"))
            else:
                ordered=read(work/"fixed-idle-order.json").get("runs",[])
                spec=next((t for t in ordered if t["directory"]==trial.name),{})
            row.update({k:spec[k] for k in ("formal","pair","group_round","attempt","order_in_pair") if k in spec})
            row.update(scenario="S2",experiment="A/B",box_in_chain=None)
            dispatched=sorted(trial.glob("step-??-submitted.json"))
            if dispatched:
                last=read(dispatched[-1])
                reply=read(trial/f"step-{last['step']:02}-response.json")
                row.update(phase="fixed_skill_submitted",step=last["step"],skill=last["skill"],
                           skill_execution=reply.get("execution"),submitted_at=last["observed"],
                           http_status=reply.get("status"))
                if sample and sample.get("instance_id")==start.get("scene"):
                    row.update(observed_at=sample.get("observed_at"),base_position=sample.get("base_pos"),
                               tote_position=sample.get("tote_pos"),left_contact=sample.get("left_contact"),
                               right_contact=sample.get("right_contact"))
                since=last.get("submitted_ns")
                if since and row.get("physical_command_observed") and row["last_host_received_ns"]>=since:
                    row["phase"]="fixed_skill_with_host_commands"
            if (trial/"result.json").exists():
                row["phase"]="collecting_terminal_evidence"
            if (trial/"fixed-result.json").exists():
                row.update(phase="fixed_round_terminal",passed=read(trial/"fixed-result.json").get("passed"))
        if trial.name.startswith(("D2-formal-s4-route-","D2-qual-s4-route-","D2-qual-s4-state-","D2-formal-s4-state-","D2-qual-s4-locate-","D2-formal-s4-locate-","D2-qual-s4-capture-","D2-formal-s4-capture-","D2-qual-s4-candidates-","D2-formal-s4-candidates-")):
            row.update(standalone_ability_progress(work,trial))
        if trial.name.startswith(("D2-qual-vision-", "D2-qual-navigation-", "D2-qual-posture-", "D2-qual-gripper-", "D2-qual-arm-", "D2-qual-p2a-", "D2-qual-expiry-", "D2-qual-carry-")):
            spec=read(work/"ce-validation/jobs"/(trial.name+".json"))
            row.update(formal=False,experiment=spec.get("design"),load=start.get("load"),
                       measurement_revision=spec.get("revision"),scene=start.get("scene"))
            if start:
                row["phase"]="preparing_native_measurement"
            if spec.get("kind") in ("expiry","carry"):
                row.update(group=spec["group"],scenario="S3",load="S4",model="deepseek-flash")
                for number in (1,2):
                    bx=trial/f"box-{number:02}"
                    if not bx.is_dir():break
                    rd=bx/"transport/round-01"
                    for field in ("step","step_name","execution","workflow","status_observed_host_ns","completed_executions"):
                        row.pop(field,None)
                    row.update(box_in_chain=number,registered_boxes=spec["boxes"],phase="setting_up_chain")
                    if (rd/"s3-submitted.json").exists():row["phase"]="model_submitted"
                    if (rd/"s3-approved.json").exists():row["phase"]="workflow_approved"
                    if (rd/"active-observations.jsonl").exists():
                        obs=tail_record(rd/"active-observations.jsonl")
                        approval=read(rd/"s3-approved.json")
                        row.update(phase="chain_execution",workflow=approval.get("workflow"))
                        if obs and approval.get("workflow") and obs.get("workflow")==approval["workflow"]:
                            tasks=obs.get("subtasks",[])
                            live=[(i,t) for i,t in enumerate(tasks,1) if t.get("status") in ("running","paused")]
                            row.update(status_observed_host_ns=obs.get("receive_ns"),completed_executions=[
                                t["execution_id"] for t in tasks if t.get("status")=="completed" and t.get("execution_id")])
                            if len(live)==1:
                                i,t=live[0]
                                row.update(step=i,step_name=t.get("skill_name"),execution=t.get("execution_id"),
                                           phase="chain_"+t["status"] if t.get("execution_id") else "chain_waiting_for_execution")
                    if (bx/"s4-box-audit.json").exists():row["phase"]="box_audited"
            if spec.get("kind")=="navigation":
                row.update(group=spec["group"],scenario="S2",load=spec["load"])
                for number,name in enumerate(("empty_route","pick","loaded_route","place"),1):
                    if not (trial/f"step-{number:02}-submitted.json").is_file():
                        break
                    response=read(trial/f"step-{number:02}-response.json")
                    row.update(step=number,step_name=name,execution=response.get("execution"),
                               phase="skill_submitted" if not response else "skill_response_received")
                # S2 resets the scene between guest bootstrap and the four loaded steps.
                active=read(trial/"pressure-activation.json")
                for path in (trial/"trajectories").glob("*.jsonl"):
                    sample=tail_record(path)
                    if (sample and active.get("guest_pid")==pid and sample.get("instance_id")==active.get("scene")==start.get("scene")
                            and sample.get("generation")==active.get("generation")):
                        row["measurement_generation"]=active["generation"]
                        row.update(latest_contact=[sample.get("left_contact"),sample.get("right_contact")],
                                   base_pos=sample.get("base_pos"),tote_pos=sample.get("tote_pos"),
                                   sample_observed=sample.get("observed_at"))
                if (trial/"result.json").is_file():
                    row["phase"]="collecting_navigation_receipts"
                fixed=read(trial/"fixed-result.json")
                if fixed:
                    row.update(phase="fixed_workflow_terminal",physical_pass=fixed.get("physical_pass"),
                               fixed_pass=fixed.get("passed"))
            if spec.get("kind")=="arm":
                row.update(group=spec["group"],scenario="S1",load=spec["load"],ability=spec["ability"])
                if (trial/"source-request.json").is_file():
                    row.update(phase="arm_source_navigation",execution=read(trial/"source-request.json").get("execution"))
                if (trial/"arm-start.json").is_file():
                    row.update(phase="arm_qualification")
                for name in ("LocateObject","GenerateCandidates","SetOpening","MoveEndEffector","MoveToPosture"):
                    if (trial/(name+"-input.json")).is_file():
                        row.update(step_name=name,invocation=read(trial/(name+".json")).get("row",{}).get("invocation"))
            if spec.get("kind") in ("posture","gripper"):
                row.update(group=spec["group"],scenario="S1",load=spec["load"],ability=spec["ability"],
                           calls_submitted=len(list(trial.glob("submission-*.json"))),
                           calls_returned=len(list(trial.glob("call-*.json"))))
                if (trial/("posture-start.json" if spec["kind"]=="posture" else "before.json")).exists():
                    row["phase"]=spec["kind"]+"_qualification"
            if spec.get("kind") in ("vision","p2a"):
                cases=("kernel-fresh","kernel-stale","user-fresh","user-stale")
                if spec.get("kind")=="p2a":
                    row.update(group=spec["group"],scenario="S1+S5",load=spec["load"],execution=read(trial/"source-request.json").get("execution"))
                    cases=("kernel-stale","kernel-fresh","user-stale","user-fresh")
                for case in cases:
                    if (trial/case).is_dir():
                        row.update(phase="same_frame_measurement",condition=case,
                                   capture=read(trial/case/"capture.json").get("debug_id"),
                                   locate=read(trial/case/"locate.json").get("debug_id"))
            if (trial/"measurement.json").is_file():
                row.update(phase="measurement_terminal",passed=read(trial/"measurement.json").get("passed"))
        intent=read(trial/"exp_a/final-scene-intent.json")
        if intent.get("guest_pid")==pid and intent.get("retired_scene")==row.get("scene"):
            row["phase"]="releasing_after_measurement"
        launch=read(trial/"launch-attempt.json")
        if launch and launch.get("directory")==trial.name:
            row.update(launch_attempt=launch["launch_attempt"],prior_launch_log=launch["prior_log"])
        results.append(row)
    return results


def snapshot(work):
    names=["s4-priority-state","design-s4-chain-state","design-native-idle-series-state","board-design-state","board-formal-state","browser-control-state","cpu-control-state","batch-control-state","buffer-control-retest-state","buffer-control-state","fixed-idle-state","formal-live-series","after-idle-joint-stale","after-joint-stale-slots","after-capacity-candidate","scope-recovery-queue","reclaim-validation-state","s1-route-series","dispatch-validation-state","grasp-reobservation-state","remaining-route-state","fixed-geometry-state","joint-geometry-state","matched-storage-state","chain-series-state","s1-workers-state"]
    queued={n:read(work/(n+".json")).get("phase") for n in names}
    queued["ce-validation"]=read(work/"ce-validation/state.json").get("phase")
    cells=read(work/"formal-matrix.json")["formal_cells"]
    counts={c["group"]:{k:c[k] for k in ("attempted","passed","failed","missing","target")}
            for c in cells if (c["experiment"],c["scenario"],c["load"])==("A","S3","idle")}
    return dict(observed=datetime.now().astimezone().isoformat(),
                boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                live_native_guests=live_trials(work),controller_phases=queued,formal_idle_counts=counts)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("--save",action="store_true",help="Also update the latest local observation atomically.")
    args=parser.parse_args()
    data=json.dumps(snapshot(args.work),indent=2,ensure_ascii=False)+"\n"
    if args.save:
        dest=args.work/"current-observation.json"
        temp=dest.with_suffix(f".{os.getpid()}.tmp")
        temp.write_text(data)
        temp.replace(dest)
    print(data,end="")
