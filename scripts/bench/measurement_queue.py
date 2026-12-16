"""Run predeclared mechanism checks at a boundary owned by the scene controller."""
import json
import os
from datetime import datetime
from pathlib import Path
import subprocess
import sys
import time


def read(path):
    return json.loads(path.read_text())


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    tmp.replace(path)


def stamp():
    return datetime.now().astimezone().isoformat()


def serve(work):
    work = work.resolve()
    queue = work / "ce-validation"
    sys.path[:0] = [str(work), str(work.parent/"D2-hwaccel-verification")]
    from run_s4_priority import inherited_slot
    from run_live import qemu_pids
    owner = inherited_slot()
    if not owner:
        raise RuntimeError("Measurement queue needs both scene locks")
    state = queue / "state.json"
    while (queue/"priority.active").is_file():
        pending = [f for f in (queue/"jobs").glob("*.json") if not (queue/"runs"/f.name).is_file()]
        if not pending:
            time.sleep(3)
            continue
        if list(qemu_pids()):
            raise RuntimeError("Scene is occupied")
        file = min(pending,key=lambda p:read(p)["registered"])
        spec = read(file)
        trial = work.parent / spec["directory"]
        log = queue / "runs" / (trial.name+".log")
        if trial.exists() or log.exists():
            save(state,dict(directory=trial.name,phase="needs_review",observed=stamp()))
            time.sleep(5)
            continue
        pair=read(work.parent/read(work/"matched-storage-state.json")["trial"]/"paired-geometry-storage.json")
        joint=spec["group"]=="Opt1+Opt2"
        donor=Path("/tmp")/("eos-"+pair["joint" if joint else "independent"][3:])
        args=[sys.executable,"-Bu",str(work/"run_camera_clock.py"),str(spec["index"]),
              "--measure="+spec["kind"],"--gate","--feedback","--reuse="+str(donor)]
        if joint:
            args.extend(["--combined","--cycles"])
        with log.open("x") as out:
            proc=subprocess.Popen(args,stdout=out,stderr=subprocess.STDOUT)
            run=dict(directory=trial.name,group=spec["group"],phase="running",started=stamp(),
                     runner_pid=proc.pid,controller=os.getpid(),scene_owner=owner)
            save(state,run)
            rc=proc.wait()
        verdict=trial/"measurement.json"
        released=trial/"exp_a/scene-release.json"
        ok=bool(rc==0 and verdict.exists() and read(verdict).get("passed") and released.exists()
                and read(released).get("guest_released"))
        run.update(phase="verified" if ok else "needs_review",passed=ok,ended=stamp(),returncode=rc)
        save(queue/"runs"/file.name,run)
        save(state,run)
        if list(qemu_pids()):
            while list(qemu_pids()):
                time.sleep(4)


def enqueue(work, kind, revision, group, index, guest_verify=False, mss=False, *, studio_session=False, policy=None, idle_control=False, idle_reference=None, paired_close=False, step_trace=False, close_rate=False, preload_slew=False, arm_reaction=False):
    queue=work/"ce-validation"
    for part in ("jobs","runs"):
        (queue/part).mkdir(exist_ok=True)
    joint=group=="joint"
    seal=read(queue/revision/group/"seal.json")
    assert kind in ("vision","navigation","posture","gripper","arm","p2a","expiry","carry","loadedstop","pilotdrop","mixed") and group in ("joint","independent")
    assert seal["verified"] and seal["navigation"]==(kind in ("navigation","posture","gripper","arm","p2a"))
    assert seal.get("p2a",False)==(kind=="p2a")
    assert seal.get("posture",False)==(kind=="posture")
    variant="opt12-cycles" if joint else "opt2-feedback"
    tag=f"D2-qual-{kind}-{variant}-r{index}"
    record=dict(directory=tag,group="Opt1+Opt2" if joint else "Opt2",index=index,revision=revision,
                seed_image=seal["top_sha256"],kind=kind,registered=stamp(),formal=False,
                design="C + F3" if kind=="vision" else "E",
                controls=["kernel","user"] if kind=="vision" else ["unladen","carried"],
                kernel=seal["kernel"],solver_seconds=3,vcpu=1,mib=4096)
    if kind in ("navigation","posture","gripper","arm","mixed"):
        reference="D2-qual-s4-fixed-opt12-cycles-r1-a6" if joint else "D2-qual-s4-fixed-opt2-feedback-r1-a16"
        original=read(work.parent/reference/"fixed-result.json")
        assert original["passed"] and original["group"]==record["group"]
        record.update(pair=index,load="S4",batch_size=original["batch_size"],baseline=original["baseline"],
                      retry_pending=True,clearance_repair="placement-worker",strict_s4_requested=True,
                      require_continuous_host=True,reference_workflow=reference)
    assert bool(seal.get("reconcile"))==(kind in ("expiry","carry","loadedstop","pilotdrop","mixed"))
    if kind == "mixed":
        import hashlib
        from measurement_kernel import inode_reader_kernel
        from exp_d_policy import MASKS
        assert not guest_verify and not mss and not studio_session and revision in ("be-admission-v1","state-wire-v1")
        ref, = [r for r in read(work/"design-s4-chain-order.json")["runs"]
                if not r["formal"] and r["group"] == record["group"]]
        assert ref["seed_image"] == seal["parent_sha256"]
        assert inode_reader_kernel(work,group,seal,ref["kernel"]).is_file()
        code = [Path(__file__).resolve().with_name(name) for name in
                ("exp_d_policy.py", "exp_d_policy_guest.py", "measurement_kernel.py", "measurement_queue.py",
                 "s4_buffer_guest.py", "s4_buffer_host.py", "s4_batch_guest.py", "s4_cpu_guest.py",
                 "s4_studio_browser.py", "audit_batch_planning.py", "exp_b_pick_place.py")]
        code += [work/"formal_s2_fixed.py", work/"run_camera_clock.py", work/"prepare_formal_live.py"]
        if revision == "state-wire-v1":
            code += [Path(__file__).resolve().with_name(name) for name in ("stage_state_wire.py","exp_d_state_wire.py")]
        if paired_close:
            assert revision=="state-wire-v1" and (idle_control or idle_reference is not None)
            code += [Path(__file__).resolve().with_name(name) for name in ("stage_paired_close.py","exp_d_paired_close.py")]
            record["paired_close"] = True
        if close_rate:
            assert paired_close
            code += [Path(__file__).resolve().with_name("stage_close_rate.py")]
            record["close_rate"]=True
        if preload_slew:
            assert close_rate
            code += [Path(__file__).resolve().with_name("stage_preload_slew.py")]
            record["preload_slew"]=True
        if arm_reaction:
            assert preload_slew
            code += [Path(__file__).resolve().with_name("stage_arm_reaction.py")]
            record["arm_reaction"]=True
        if step_trace:
            assert paired_close and idle_reference and not idle_control and not record["formal"]
            code += [Path(__file__).resolve().with_name(name) for name in ("stage_contact_steps.py","exp_d_step_trace.py")]
            record.update(step_trace=True,diagnostic_only=True)
        record.update(scenario="S2+S4", design="D", experiment="fixed", policy=policy,
                      policy_mask=MASKS[policy], controls=[policy], resources=ref["resources"],
                      control_kernel=ref["kernel"],control_revision=seal["control_revision"],
                      test_delay_ms=0,runtime_patch_sha=seal["runtime_patch_sha"],
                      policy_sources={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in code},
                      diagnostic="one separate overload job and eight recovery jobs after measurement")
        if idle_control:
            assert idle_reference is None and revision=="state-wire-v1"
            record.update(scenario="S2",load="idle",strict_s4_requested=False,control_only=True,
                          controls=["idle",policy],require_continuous_host=False)
        elif idle_reference is not None:
            assert Path(idle_reference).name==idle_reference
            idle=read(work.parent/idle_reference/"fixed-result.json")
            assert idle["control_only"] and idle["passed"] and idle["policy_verified"] and idle["load"]=="idle"
            assert idle.get("paired_close", False) == paired_close
            if not step_trace:
                assert idle.get("close_rate", False) == close_rate
                assert idle.get("preload_slew", False) == preload_slew
                assert idle.get("arm_reaction", False) == arm_reaction
                if arm_reaction:
                    source=str(Path(__file__).resolve().with_name("stage_arm_reaction.py"))
                    assert idle["policy_sources"][source]==record["policy_sources"][source]
                    assert read(work.parent/idle_reference/"runtime-clearance-version.json")["arm_reaction"]["adapter"]==record["policy_sources"][source]
                if preload_slew:
                    source=str(Path(__file__).resolve().with_name("stage_preload_slew.py"))
                    assert idle["policy_sources"][source]==record["policy_sources"][source]
                    assert read(work.parent/idle_reference/"runtime-clearance-version.json")["preload_slew"]["adapter"]==record["policy_sources"][source]
                if close_rate:
                    source=str(Path(__file__).resolve().with_name("stage_close_rate.py"))
                    assert idle["policy_sources"][source]==record["policy_sources"][source]
                    assert read(work.parent/idle_reference/"runtime-clearance-version.json")["close_rate"]["adapter"]==record["policy_sources"][source]
            if paired_close:
                assert idle["paired_start_verified"] and read(work.parent/idle_reference/"measurement.json")["passed"]
                for name in ("stage_paired_close.py","exp_d_paired_close.py"):
                    source=str(Path(__file__).resolve().with_name(name))
                    assert idle["policy_sources"][source] == record["policy_sources"][source]
            assert read(work.parent/idle_reference/"exp_a/scene-release.json")["guest_released"]
            for field in ("kernel","seed_image","resources","group","revision","policy_mask","solver_seconds"):
                assert idle[field]==record[field]
            record.update(baseline=idle_reference)
    else:
        assert policy is None and not idle_control and idle_reference is None and not paired_close and not step_trace and not close_rate and not preload_slew and not arm_reaction
    if studio_session:
        assert kind=="loadedstop" and revision=="stop-atomic-v1"
        record["studio_session"]=True
    if kind=="loadedstop":
        import hashlib
        from measurement_kernel import inode_reader_kernel
        assert not guest_verify and not mss and revision in ("lift-stage-v1","stop-trace-v1","stop-wal-v1","stop-atomic-v1")
        ref,=[r for r in read(work/"design-s4-chain-order.json")["runs"] if not r["formal"] and r["group"]==record["group"]]
        assert ref["seed_image"]==seal["parent_sha256"]
        assert inode_reader_kernel(work,group,seal,ref["kernel"]).is_file()
        record.update(scenario="S5",design="F",experiment="F1",load="idle",controls=["interrupt_loaded_navigation"],
                      control_kernel=ref["kernel"],control_revision=seal["control_revision"],
                      test_delay_ms=0,runtime_patch_sha=seal["runtime_patch_sha"],sample_hz=30,
                      resources=ref["resources"], motion_threshold_mm=5, slide_limit_mm=5,
                      source_sha256=hashlib.sha256(Path(__file__).with_name("native_loaded_stop.py").read_bytes()).hexdigest())
    if kind in ("expiry","carry"):
        ref,=[r for r in read(work/"design-s4-chain-order.json")["runs"] if not r["formal"] and r["group"]==record["group"]]
        assert ref["boxes"]==2 and ref["seed_image"]==seal["parent_sha256"]
        if revision in ("inode-reader-v1","load-evidence-v1","lift-window-v1","jaw-stage-v1","load-stream-v1","load-window-v2","load-span-v1","placement-stream-v1","opening-stage-v1","verify-stream-v1","release-stage-v1","lift-stage-v1","carry-grasp-v1","carry-replan-v1"):
            from measurement_kernel import inode_reader_kernel
            assert kind=="carry" and mss
            inode_reader_kernel(work, group, seal, ref["kernel"])
            record.update(control_kernel=ref["kernel"],control_revision=seal["control_revision"])
        else:
            assert ref["kernel"]==seal["kernel"]
        record.update({k:ref[k] for k in ("pair","order_in_pair","group","scenario","load","experiment","matched_s4",
                       "resources","input_condition","prompt_sha256","prerequisites")})
        record.update(design="B",controls=["expired-before-submit"] if kind=="expiry" else ["consecutive"],
                      boxes=1 if kind=="expiry" else 2,original=ref["directory"],baseline_seed=ref["seed_image"],
                      runtime_patch_sha=seal["runtime_patch_sha"],test_delay_ms=1600 if kind=="expiry" else 0,
                      release_depth=bool(seal.get("release_depth")),release_depth_patch_sha=seal.get("release_depth_patch_sha"),
                      reobserve=seal.get("reobserve"),close_depth=bool(seal.get("close_depth")),close_depth_patch_sha=seal.get("close_depth_patch_sha"))
    if kind=="pilotdrop":
        from measurement_kernel import inode_reader_kernel
        assert revision in ("pilot-drop-v1","pilot-drop-v2") and not guest_verify and mss and not studio_session
        ref,=[r for r in read(work/"design-s4-chain-order.json")["runs"] if not r["formal"] and r["group"]==record["group"]]
        assert ref["seed_image"]==seal["parent_sha256"]
        assert inode_reader_kernel(work,group,seal,ref["kernel"]).is_file()
        record.update(scenario="S5",design="F",experiment="F2",load="idle",controls=["running_grasp_disconnect"],
                      control_kernel=ref["kernel"],control_revision=seal["control_revision"],
                      test_delay_ms=0,runtime_patch_sha=seal["runtime_patch_sha"],resources=ref["resources"],
                      input_condition=ref["input_condition"],prompt_sha256=ref["prompt_sha256"],boxes=1,
                      relay=seal["pilot_drop"]["relay"],baseline_seed=seal["pilot_drop"]["parent_sha256"])
    if mss:
        assert kind in ("carry","pilotdrop") and record["test_delay_ms"]==0
        import hashlib
        source=Path(__file__).resolve().with_name("qemu_https_mss.c")
        record.update(https_mss=1200,https_mss_source_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    if kind=="p2a":
        record.update(protocol="guest_verify" if guest_verify else "pilot_debug",design="C + F3",load="CPU+memory",controls=["kernel","user"],sample_hz=25,
                      delay_ms=2200,maximum_frame_age_ms=1500,sequence=["stale","fresh","GenerateCandidates","SetOpening"])
    if kind=="arm":
        record.update(design="A/S1",ability="MoveToPosture",controls=["direct_bilateral","clearance","travel"],
                      calls=1,sample_hz=25)
    if kind=="gripper":
        setup,=[row for row in read(work/"s4-gripper-qualification-order.json")["runs"] if row["group"]==record["group"]]
        assert record["batch_size"]==setup["batch_size"] and record["kernel"]==setup["kernel"]
        record.update(design="A/S1",controls=["closed","open"],sample_hz=25,
                      **{k:setup[k] for k in ("calls","setup_position_m","target_position_m","maximum_force_n","ability")})
    if kind=="posture":
        record.update(design="E",ability="MoveToPosture",controls=["single_joint","travel"],
                      fixture_joint="left_arm_joint7",offsets_rad=[0.03,-0.03,0.03],sample_hz=25)
    assert not (work.parent/tag).exists() and not (queue/"jobs"/(tag+".json")).exists()
    save(queue/"jobs"/(tag+".json"),record)
    print(tag)


if __name__=="__main__":
    options=sys.argv[5:]
    verify=options==["--guest-verify"] and sys.argv[1]=="p2a"
    mss=options==["--https-mss-1200"] and sys.argv[1]=="carry"
    if options and not (verify or mss):
        raise ValueError("Invalid qualification option for this workflow")
    enqueue(Path("build/bench/D2-opt2-integration"),*sys.argv[1:4],int(sys.argv[4]),verify,mss)
