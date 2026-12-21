"""Qualify the exact design sentence after the preceding registered work on an idle guest."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import traceback

from common import SemanticClient
from read_chain_box import box_result


def read(path):
    return json.loads(path.read_text()) if path.is_file() else {}


def save(path,data):
    with path.open("x") as f:
        json.dump(data,f,indent=2,ensure_ascii=False)


def run_registered(work,guest,trial):
    rows=[r for r in read(work/"design-prompt-idle-order.json").get("runs",[]) if r["after_trial"]==trial.name]
    if not rows:
        return
    spec,=rows
    out=trial.parent/spec["directory"]
    out.mkdir()
    save(out/"registration.json",spec)
    return measure_box(work,guest,trial,out,spec)


def measure_box(work,guest,trial,out,spec,*,prepared_generation=None):
    result=dict(spec,submitted=False,passed=False)
    try:
        sys.path[:0]=[str(work),str(work.parent/"D2-hwaccel-verification")]
        from advance import cred
        from scheduler_receipts import read_receipts
        from current_native_trial import qemu_runtime_identity
        cfg=read(guest/"continue-run.json")
        start=read(trial/"formal-start.json")
        assert cfg["stage"]==trial.name and start["resources"]==spec["resources"]
        result.update(kernel=start["kernel"],mechanisms=cfg["mechanisms"],
                      application_revision=cfg.get("clearance_revision"),seed_image=read(trial/"seed-storage.json").get("top_sha256"),
                      resources=start["resources"])
        machine=qemu_runtime_identity(start["guest_pid"])
        assert machine["kvm_vm_open"] and machine["vcpu_handles"]==["0","1"] and machine["launch_flags"]["-smp"]=="2"
        prompt=read(work/"s3-prompt-provenance.json")["design"]
        assert hashlib.sha256(prompt.encode()).hexdigest()==spec["prompt_sha256"]
        client=SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:"+str(cfg["physics_port"]),
                              "admin",(guest/"admin-password").read_text().strip(),target="starry",timeout=40)
        client.login()
        client.instance_id=start["scene"]
        assert client.runtime("GET","/api/v1/runtime")["active_instance_id"]==start["scene"]
        assert not client.get_device().get("current_execution_id")
        initial=client.get_mujoco_snapshot()["generation"]
        initial_counters=client.get_embodied_status()["counters"]
        under_load=prepared_generation is not None
        assert (spec.get("load")=="S4") == under_load
        if under_load:
            assert initial==prepared_generation
        else:
            assert initial_counters["accel_used_slots"]==0
        expected_generation=prepared_generation if under_load else initial+1
        offsets={k:len(read_receipts(guest,k)) for k in ("vision","gate","accel","scheduler")}
        if under_load:
            offsets.update({k:len(read_receipts(guest,k)) for k in ("ik-stop","grasp-dispatch","feedback")})
        drop=spec.get("kind")=="pilotdrop" and spec.get("revision")=="pilot-drop-v2"
        save(out/("before-reset.json" if drop else "before.json"),
             dict(scene=start["scene"],generation=initial,counters=initial_counters,offsets=offsets))
        with (out/"run.log").open("x") as log:
            rc=subprocess.run([sys.executable,"-Bu",str(work.parent/"D2-hwaccel-verification/chain_v202a.py"),
                              "--guest",str(guest),"--tag",str(out.relative_to(work.parent)/"transport"),"--prompt",prompt,"--rounds","1",
                              "--credential-file",str(cred),"--verify-robot-model",
                              *(["--prepared-generation",str(prepared_generation)] if under_load else [])],stdout=log,stderr=subprocess.STDOUT).returncode
        rr=out/"transport/round-01"
        raw=read(rr/"result.json").get("s3_live_ai",{})
        # The shared chain launcher only collects approved scope for the default
        # prompt. Capture the design-verbatim plan before the next scene reset.
        if raw.get("workflow_id") and raw.get("proposal_id") and raw.get("status") in ("completed","failed"):
            from plan_scope_evidence import save_terminal
            try:
                save_terminal(client,rr/"result.json")
            except Exception as exc:
                # Keep plan validity missing without discarding independent physical evidence.
                missing=rr/"plan-scope-unavailable.json"
                if not missing.exists():
                    save(missing,dict(phase="terminal_scope",error_type=type(exc).__name__))
        result["submitted"]=(rr/"s3-submitted.json").exists() or bool(raw.get("prompt_submitted"))
        steps=[st for task in raw.get("tasks",[]) for st in task.get("subtasks",[]) if st.get("execution_id")]
        from native_s4_live import record_ability_events
        events=record_ability_events(client,out,steps,raw)
        ids={st["execution_id"] for st in steps}
        linked={e["invocation_id"] for e in events}
        box=box_result(out)
        result.update(box)
        if drop:
            # The idle chain performs one reset after the baseline counter snapshot.
            # Demand agreement between its entire trajectory and the planned reset.
            assert not under_load and box["generations"]==[initial+1] and box["scene_ids"]==[start["scene"]]
            save(out/"before.json",dict(scene=start["scene"],generation=box["generations"][0],
                 before_reset_generation=initial,counters=initial_counters,offsets=offsets,
                 counters_time="before_reset",generation_source="validated_trajectory"))
        receipt={}
        for k,n in offsets.items():
            receipt[k]=read_receipts(guest,k,skip_lines=n)
            save(out/(k+"-window.json"),receipt[k])
        after=client.get_embodied_status()["counters"]
        save(out/"after.json",after)
        worker=receipt["accel"];gate=receipt["gate"];vision=receipt["vision"];scheduler=receipt["scheduler"]
        period=[r for r in scheduler if r.get("scope")=="control_period" and r.get("begun") and r.get("ended")]
        counts=dict(workers=len(worker),vision=len(vision),allowed_gates=sum(bool(r.get("allowed")) for r in gate),periods=len(period))
        joint=spec["group"]=="Opt1+Opt2"
        checks=dict(exact_input=raw.get("prompt")==prompt and bool(raw.get("initial_user_message",{}).get("verified")),live_model=box["live_plan_verified"] and (box["model_calls"] or 0)>0,
                    four_verified_executions=len(ids)==4,physical_and_workflow=box["physical_success"],
                    fresh_generation=box["scene_ids"]==[start["scene"]] and box["generations"]==[expected_generation],
                    workers=len(worker)>=4 and all(r["invocation"] in linked and r.get("reaped") and r.get("terminal")==3 for r in worker),
                    sensor=bool(vision) and all(r["invocation"] in linked and r.get("scene")==start["scene"] for r in vision),
                    gate=any(r.get("allowed") and r["invocation"] in linked and r.get("generation")==expected_generation for r in gate),
                    scheduler=(bool(period) and all(r["invocation"] in linked for r in period)) if joint else not scheduler,
                    hardware_released=after["accel_used_slots"]==0)
        if under_load:
            # The two admitted background planners stay active across boxes. Account for
            # every foreground terminal here, then verify the drained kernel totals once.
            del checks["hardware_released"]
            checks["foreground_reaped"]=bool(worker and all(r.get("reaped") and r.get("terminal")==3 for r in worker))
            checks["solver_budget"]=bool(receipt["ik-stop"] and all(r["budget_s"]==3 for r in receipt["ik-stop"]))
            if joint:
                for src,dest in (("scheduler-window.json","scheduler-during-transport.json"),("feedback-window.json","feedback-during-transport.json")):
                    (out/dest).symlink_to(src)
                save(out/"natural-box.json",box)
                save(out/"transport-mechanisms.json",dict(before=initial_counters,after=after))
                with (out/"control-period-verification.log").open("x") as log:
                    rc_period=subprocess.run([sys.executable,str(work/"verify_control_periods.py"),str(out),"--s4-natural"],
                                             stdout=log,stderr=subprocess.STDOUT).returncode
                checks["scheduler"]=rc_period==0 and read(out/"control-period-verification.json").get("verified") is True

        mechanism_keys=("workers","sensor","gate","scheduler","foreground_reaped" if under_load else "hardware_released")
        result.update(passed=rc==0 and all(checks.values()),checks=checks,counts=counts,
                      mechanisms_verified=all(checks[k] for k in mechanism_keys),executions=sorted(ids))
    except Exception as exc:
        result.update(error=type(exc).__name__,frames=[(Path(f.filename).name,f.lineno) for f in traceback.extract_tb(exc.__traceback__)])
    finally:
        save(out/("design-box.json" if spec.get("formal") else "design-qualification.json"),result)
    return result
