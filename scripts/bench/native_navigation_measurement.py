"""Qualify guest FollowRoute feedback with the real four-step workflow."""
import json
from pathlib import Path
import subprocess
import sys

from audit_full_s4 import common_activity
from audit_native_navigation_control import nav_metrics, p99
from native_s4_design_chain import pressure_streams


def read(path):
    return json.loads(path.read_text())


def check_acquisition(loop, samples, with_persistence):
    """Validate actual SDK reads inside each measured job, including the blocking wait."""
    expected = ["command", "load_state"] if loop["carried"] else ["command"]
    if with_persistence:
        expected = [kind for name in expected for kind in (name, "persist")]
    grouped={name:[] for name in expected}
    tids=set()
    wall, cpu, both = [], [], []
    for sample in samples:
        parts=sample.get("io", [])
        if [v["kind"] for v in parts] != expected:
            return {"verified": False}
        previous=sample["start_ns"]
        for part in parts:
            if not (previous <= part["start_ns"] < part["finish_ns"] <= sample["finish_ns"]
                    and part["cpu_ns"] > 0 and part["tid"] != loop["tid"]):
                return {"verified": False}
            previous=part["finish_ns"]
            tids.add(part["tid"])
        for name in grouped:
            grouped[name].append(sum(v["cpu_ns"] for v in parts if v["kind"]==name)/1e6)
        wall.append(sum(v["finish_ns"]-v["start_ns"] for v in parts)/1e6)
        cpu.append(sum(v["cpu_ns"] for v in parts)/1e6)
        both.append(cpu[-1]+sample["thread_cpu_ns"]/1e6)
    reader="sdk-io-persist" if with_persistence else "sdk-io"
    return dict(verified=len(tids)==1 and loop.get("reader")==reader,tids=sorted(tids),
                cpu_by_operation_p99_ms={name:p99(values) for name,values in grouped.items()},
                reads_per_cycle=len(expected),io_wall_p99_ms=p99(wall),io_cpu_p99_ms=p99(cpu),
                combined_thread_cpu_p99_ms=p99(both))


def audit_release(trial, task="Release"):
    """Match the two new gate observations to separate successful gripper commands."""
    terminal=read(trial/"motion-terminals.json")
    gates=[g for g in read(trial/"gate-during-transport.json") if g["task"]==task and g["boundary"]=="motion"]
    evidence=[]
    for g in gates:
        actions=[a for a in terminal["actions"] if a["task"]==task and a["invocation"]==g["invocation"]]
        commands=[x for x in terminal["host_commands"] if x["command"]==g["reference"]]
        arrival=commands[0]["received_ns"] if len(commands)==1 else None
        capture=g["host_capture_ns"]
        entered=g.get("host_request_ns")
        verified=bool(len(actions)==1 and actions[0]["status"]=="succeeded"
                      and arrival and commands[0]["type"]=="gripper_command" and commands[0]["status"]=="succeeded"
                      and g["scene"]==terminal["scene"] and g["generation"]==terminal["generation"]
                      and g["reference"] in (g["invocation"]+":tool:0",g["invocation"]+":tool:1") and g["mode"]=="kernel"
                      and g["allowed"] and g["buffer_released"] and g.get("post_request_motion")
                      and entered and 0<entered<=capture<=g["host_serve_ns"]<=arrival
                      and 0<=g["age_upper_ns"]<=1_500_000_000 and arrival-capture<=1_500_000_000)
        evidence.append(dict(command=g["reference"],sequence=g["sequence"],invocation=g["invocation"],
                             arrival_age_ms=None if not arrival else (arrival-capture)/1e6,
                             age_upper_ms=g["age_upper_ns"]/1e6,verified=verified))
    verified=len(evidence)==2 and all(x["verified"] for x in evidence)
    if verified and task=="Release":
        verified=(evidence[0]["invocation"]!=evidence[1]["invocation"]
                  and evidence[0]["sequence"]<evidence[1]["sequence"]
                  and all(r["command"]==r["invocation"]+":tool:0" for r in evidence))
    elif verified:
        # The two concurrent calls may legitimately observe the same new depth sequence.
        inv=evidence[0]["invocation"]
        verified=({x["command"] for x in evidence}=={inv+":tool:0",inv+":tool:1"}
                  and evidence[1]["invocation"]==inv)
    return dict(verified=verified,observations=evidence)


def navigation(client, guest, trial, spec):
    work = trial.parent/"D2-opt2-integration"
    with (trial/"navigation-run.log").open("x") as log:
        run = subprocess.run([sys.executable,"-Bu",str(work/"formal_s2_fixed.py"),str(guest),"--s4-full"],
                             stdout=log,stderr=subprocess.STDOUT)
    fixed = read(trial/"fixed-result.json")
    raw = read(trial/"result.json")["loads"]["S4"]["rounds"][0]
    streams = pressure_streams(trial)
    windows = [common_activity(step,streams) for step in raw["steps"] if step.get("execution_id")]
    feedback = read(trial/"feedback-during-transport.json")
    loops = [r for r in feedback if r.get("loop")=="navigation_feedback"]
    joined = spec["group"]=="Opt1+Opt2"
    checks = dict(fixed=run.returncode==0 and fixed["passed"],
                  loads=len(windows)==4 and all(v["verified"] for v in windows),
                  feedback=len(loops)==2 and {x["carried"] for x in loops}=={False,True},
                  host=read(trial/"background-browser/host-power-event.json")["uninterrupted"])
    result = dict(passed=False, checks=checks, windows=windows, navigation=[],
                  scope="Guest FollowRoute status and carrying safety feedback, S4 qualification")
    if spec["revision"] not in {"nav-v1","nav-v2","nav-v3"}:
        result["release"]=audit_release(trial)
        checks["fresh_release"]=result["release"]["verified"]
        if spec["revision"]!="nav-v4":
            for phase in ("SetOpening","CloseUntilContact"):
                result[phase]=audit_release(trial,phase)
                checks["fresh_"+phase]=result[phase]["verified"]
    if not checks["fixed"] or not checks["loads"]:
        return result
    physical = nav_metrics(trial, qualification_steps=windows)
    native = read(trial/"scheduler-during-transport.json")
    for leg in physical["navigation"]:
        match = [r for r in loops if r["command"]==leg["command"] and r["invocation"]==leg["invocation"]]
        if len(match)!=1:
            checks["feedback"]=False
            continue
        loop,=match
        samples=loop["samples"]
        period=loop["interval_ns"]
        assert period==20_000_000 and len(samples)>1
        jobs=[r for r in native if r["scope"]=="control_period" and r["invocation"]==loop["invocation"]
              and r["tid"]==loop["tid"] and r["begun"] and r["ended"]]
        matched=all(0 < r["release_ns"] <= r["wake_ns"] <= r["start_ns"] <= r["finish_ns"]
                    and r["thread_cpu_ns"]>=0 for r in samples)
        if joined:
            matched &= len(jobs)==len(samples) and all(
                j["release_ns"]==s["release_ns"] and j["start_ns"]<=s["start_ns"]<=s["finish_ns"]<=j["end_ns"]
                for j,s in zip(jobs,samples))
        else:
            matched &= not native
        if spec["revision"]!="nav-v1":
            leg["acquisition"]=check_acquisition(loop,samples,spec["revision"]!="nav-v2")
            matched &= leg["acquisition"]["verified"]
        # No later release is counted after the terminal command is observed.
        matched &= all(b["release_ns"]-a["release_ns"]==period*(1+a.get("skipped",0))
                       for a,b in zip(samples,samples[1:]))
        leg["feedback_elapsed_p99_ms"]=p99([(x["finish_ns"]-x["release_ns"])/1e6 for x in samples])
        leg["start_lag_p99_ms"]=p99([(x["start_ns"]-x["release_ns"])/1e6 for x in samples])
        skipped=sum(r.get("skipped",0) for r in samples)
        missed=sum(s["finish_ns"]>s["release_ns"]+period for s in samples)
        verified=(matched and samples[-1]["status"]=="succeeded" and leg["physical_window_verified"]
                  and loop["carried"]==(leg["step"]==3) and
                  (not loop["carried"] or all(r["load_check"] for r in samples)))
        leg.update(tid=loop["tid"],pid=loop["pid"],verified=verified,feedback_samples=len(samples),
                   skipped_releases=skipped,late_completions=missed,
                   miss_ratio=(missed+skipped)/(len(samples)+skipped),
                   wake_lag_p99_ms=p99([(r["wake_ns"]-r["release_ns"])/1e6 for r in samples]),
                   cpu_p99_ms=p99([r["thread_cpu_ns"]/1e6 for r in samples]),
                   jitter_abs_p99_ms=p99([abs(b["wake_ns"]-a["wake_ns"]-period)/1e6 for a,b in zip(samples,samples[1:])]))
        result["navigation"].append(leg)
    checks["both_legs"]=len(result["navigation"])==2 and all(l["verified"] for l in result["navigation"])
    result["passed"]=all(checks.values())
    return result
