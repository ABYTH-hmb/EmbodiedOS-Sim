"""Dispatch registered exact-prompt S3 trials while sharing the native scene with other experiments."""
import fcntl
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from native_design_prompt_idle import read


def register_matched(work, spec):
    """Record one released, submitted, verbatim idle trial under the shared scene lock."""
    from match_cohort_rounds import PROFILE, SINGLE, CHAIN, save, checks
    from read_design_s3_progress import measure
    trial=work.parent/spec["directory"]
    receipt=read(trial/"design-formal.json")
    if not receipt.get("submitted"):
        return False
    matrix=read(work/"formal-matrix.json")
    if matrix.get("profile")!=PROFILE:
        return False
    release=read(trial/"exp_a/scene-release.json")
    if not (release.get("guest_released") and release.get("scene_released")):
        return False
    if spec not in read(work/"design-native-idle-series-order.json")["runs"]:
        raise ValueError("Retired registration")
    if not (spec["formal"] and spec["input_condition"]=="design-verbatim"
            and all(receipt.get(k)==v for k,v in spec.items())):
        raise ValueError("Receipt differs from registered input")
    case={"single":SINGLE,"chain":CHAIN}[spec["mode"]]
    def match(c):
        return c["load"]=="idle" and c["group"]==spec["group"] and c["case"]==case
    cell,=[c for c in matrix["formal_cells"] if match(c)]
    observed,=[e for c in measure(work) if match(c) for e in c["trials"] if e["directory"]==trial.name]
    if not observed["exact"] or observed["passed"]!=receipt["passed"]:
        raise ValueError("Review original prompt and server attestations")
    idx=spec["pair"]
    row=dict(group=spec["group"],group_round=idx,pair=idx,directory=trial.name,
             formal=True,passed=receipt["passed"],evidence="design-formal.json",
             input_condition=spec["input_condition"],box_count=len(receipt["rounds"]))
    previous=[r for r in cell["trials"] if r["group_round"]==idx]
    if previous and previous!=[row]:
        raise ValueError("Conflicting original trial")
    if not previous:
        if not 1<=idx<=cell["target"]:
            raise ValueError("Outside the matched cohort")
        cell["trials"].append(row)
        cell["attempted"]=len(cell["trials"])
        cell["passed"]=sum(r["passed"] for r in cell["trials"])
        cell["failed"]=cell["attempted"]-cell["passed"]
        cell["missing"]=cell["target"]-cell["attempted"]
        checks(work,matrix)
        matrix["updated"]=datetime.now().astimezone().isoformat()
        save(work/"formal-matrix.json",matrix)
    save(work/"design-s3-coverage.json",measure(work))
    return True


def has_reviewed_failure(work, spec):
    # A released and reviewed network failure consumes its original formal slot.
    name=spec['directory']
    review=work/'ce-validation/reviews'/(name+'-network-failure.json')
    if not review.is_file():
        return False
    proof=read(review)
    assert proof['trial']==name and proof['submitted'] and proof['no_formal_retry'] and not proof['passed']
    assert proof['formal'] and not proof['clock']['requires_review']
    trial=work.parent/name
    raw=read(trial/'design-formal.json')
    assert raw['submitted'] and not raw['passed'] and all(raw.get(k)==v for k,v in spec.items())
    assert spec['mode'] in ('single','chain') and spec['formal'] and spec['input_condition']=='design-verbatim'
    row,=raw['rounds']
    assert row['checks']['exact_input'] and row['checks']['hardware_released'] and not row['execution_ids']
    assert row['terminal']=='error' and not row['passed']
    if spec['mode']=='chain':
        # A reviewed first-input timeout terminates the pair. Never replay a partial chain.
        import hashlib
        from audit_trajectory_clock import inspect
        rd=trial/'box-01/transport/round-01'
        ai=read(rd/'result.json')['s3_live_ai']
        assert spec['boxes']==2 and proof['box_count']==1 and not (trial/'box-02').exists()
        assert proof['physical_commands']==0 and not proof['workflow'] and not proof['proposal']
        assert not ai['workflow_id'] and not ai['proposal_id'] and not ai.get('tasks')
        assert ai['status']=='error' and ai['error']=='Timed out waiting for Plan Proposal (300.0s)'
        assert ai['model']=='deepseek-flash' and ai['prompt_submitted'] and ai['elapsed_s']>=300
        assert ai['prompt']==read(work/'s3-prompt-provenance.json')['design']
        assert read(rd/'studio-user-input.json')['verified'] and not (rd/'s3-approved.json').exists()
        assert not (rd/'first-ready-proposal.json').exists() and inspect(rd/'s3-trajectory.jsonl')==proof['clock']
        for log in ('host-command-receipts.jsonl','clearance-commit-receipts.jsonl'):
            assert not (trial/log).exists() or not (trial/log).read_bytes().strip()
        net=work/'ce-validation/reviews'/(name+'-egress.jsonl')
        assert hashlib.sha256(net.read_bytes()).hexdigest()==proof['network']['egress_sha256']
    rel=read(trial/'exp_a/scene-release.json')
    assert rel['guest_released'] and rel['scene_released']
    match,=[r for c in read(work/'formal-matrix.json')['formal_cells']
            if c['group']==spec['group'] and c['load']=='idle' and c['case']==('DeepSeek Flash 单箱' if spec['mode']=='single' else '同客机连续两箱')
            for r in c['trials'] if r['group_round']==spec['pair']]
    assert match['directory']==name and match['formal'] and not match['passed']
    return True


def dispatch(work):
    sys.path.insert(0, str(work.parent / "D2-hwaccel-verification"))
    from run_live import qemu_pids
    plan = read(work / "design-native-idle-series-order.json")
    pair = read(work.parent / read(work / "matched-storage-state.json")["trial"] / "paired-geometry-storage.json")
    def state(phase, directory):
        path = work / "design-native-idle-series-state.json"
        pending = path.with_suffix(".native.tmp")
        pending.write_text(json.dumps(dict(phase=phase, directory=directory, pid=os.getpid(),
                          observed=datetime.now().astimezone().isoformat()), indent=2))
        pending.replace(path)
    with (work / "design-native-idle-series.lock").open("a") as owner:
        try:
            fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        for spec in plan["runs"]:
            trial = work.parent / spec["directory"]
            receipt = trial / "design-formal.json"
            if receipt.exists() and read(receipt)["passed"] and read(trial / "exp_a/scene-release.json").get("guest_released"):
                continue
            if receipt.exists() and has_reviewed_failure(work,spec):
                continue
            for ref in spec["prerequisites"]:
                state("waiting_for_qualification", trial.name)
                while not (work.parent / ref).is_file():
                    time.sleep(10)
                if not read(work.parent / ref).get("passed"):
                    state("needs_qualification_review", trial.name)
                    return
            state("waiting_for_scene", trial.name)
            with (work / "formal-live-series.lock").open("a") as series, (work / "formal-live.lock").open("a") as scene:
                fcntl.flock(series, fcntl.LOCK_EX)
                fcntl.flock(scene, fcntl.LOCK_EX)
                # The registered order may have changed while this process waited for the scene.
                active = read(work / "design-native-idle-series-order.json")["runs"]
                if spec not in active:
                    state("retired_by_plan", trial.name)
                    continue
                if trial.exists() or list(qemu_pids()):
                    state("needs_review_before_launch", trial.name)
                    return
                joint = spec["group"] == "Opt1+Opt2"
                donor = Path("/tmp") / ("eos-" + pair["joint" if joint else "independent"][3:])
                args = [sys.executable, "-Bu", str(work / "run_camera_clock.py"), str(spec["pair"]),
                        "--design-" + spec["mode"] + "-idle", "--gate", "--feedback", "--reuse=" + str(donor)]
                if joint:
                    args.extend(["--combined", "--cycles"])
                if spec.get("preflight_exclusion_of"):
                    previous=spec["preflight_exclusion_of"]
                    evidence=work/"ce-validation/reviews"/(previous+"-camera-retirement")/"retirement.json"
                    proof=read(evidence)
                    assert spec["attempt"]==2 and trial.name==proof["replacement"]==previous+"-a2"
                    assert proof["reason"]=="preflight_rgb_renderer_timeout" and proof["released"]
                    assert not proof["formal_metrics"] and not proof["prompt_submitted"] and proof["physical_commands"]==0
                    source=work.parent/previous
                    assert not (source/"formal-start.json").exists() and not list(source.glob("box-*"))
                    assert all(read(source/"exp_a/scene-release.json")[k] for k in ("guest_released","scene_released"))
                    assert spec==dict(proof["registration"],attempt=2,preflight_exclusion_of=previous,directory=trial.name)
                    args.append("--attempt=2")
                elif spec.get("attempt", 1) != 1:
                    # A host-sleep exclusion has a separate immutable trial directory.
                    previous=spec["clock_exclusion_of"]
                    evidence=work/"ce-validation/reviews"/(previous+"-clock-retirement")/"retirement.json"
                    proof=read(evidence)
                    assert spec["attempt"]==2 and trial.name==previous+"-a2"
                    assert proof["replacement"]==trial.name and proof["reason"]=="host_sleep_during_workflow"
                    assert proof["clock"]["requires_review"] and proof["formal_metrics"] is False
                    assert read(work.parent/previous/"exp_a/scene-release.json")["guest_released"]
                    assert all(spec.get(k)==v for k,v in proof["registration"].items()if k!="directory")
                    args.append("--attempt=2")
                state("running", trial.name)
                with (work / (trial.name + ".series.log")).open("x") as log:
                    rc = subprocess.run(args, stdout=log, stderr=subprocess.STDOUT).returncode
                if receipt.is_file():
                    register_matched(work,spec)
                if rc or not read(receipt).get("passed") or not read(trial / "exp_a/scene-release.json").get("guest_released"):
                    state("needs_trial_review", trial.name)
                    return
                state("verified", trial.name)
            time.sleep(.5)
        state("completed", "")


if __name__ == "__main__":
    os.umask(0o077)
    dispatch(Path(sys.argv[1]).resolve())
