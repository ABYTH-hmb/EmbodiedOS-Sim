"""S4 single-wrist qualification with unmodified travel target and physical fixture."""
from contextlib import ExitStack
from datetime import datetime
import csv
import json
import math
from pathlib import Path
import threading
import time
import traceback
from urllib.parse import urlparse

from audit_full_s4 import common_activity
from common import TrajectorySampler
from current_native_trial import qemu_runtime_identity
from export_navigation_v1 import HEADER
from measure_posture_joint import JOINT, OFFSET, TOLERANCE, positions, prepare_offset, measure
from native_measurement import read, save, lines
from native_navigation_measurement import check_acquisition
from native_s4_design_chain import pressure_streams
from native_s4_route_block import call_pressure_windows
from s4_buffer_host import BatchPlanning, BufferPressure, CpuContention
from s4_studio_browser import StudioBrowser



from native_posture_measurement import periods
from audit_trajectory_clock import inspect

def validate(trial,spec):
    raw=read(trial/'wrist-raw.json')
    a=read(trial/'wrist-events.json')
    start=read(trial/'formal-start.json')
    result=read(trial/'wrist-after.json')
    native=result['streams']
    before=a['before'];after=result['counters']
    joint=spec['group']=='Opt1+Opt2'
    generation=a['generation']
    i=spec['group_round']
    assert raw['generation']==generation and raw['round']==i
    assert raw['requested_offset_rad']==(OFFSET if i%2 else -OFFSET)
    tracefile=trial/f'round-{i:02}.jsonl'
    trace=lines(tracefile)
    clock=inspect(tracefile)
    dbg=a['response']['debug']
    inv=dbg['invocation_id']
    calls=[dict(index=i,fixture=raw['fixture_id'],invocation=inv,terminal=a['terminal'],
                begin_ns=a['begin_ns'],end_ns=a['end_ns'],api_verified=bool(raw['physical_success'] and
                raw['debug_id']==inv and dbg['framework_task_id'] and dbg['result']['posture']=='travel'))]
    outcome=dict(calls=calls,clock=clock,original=raw)
    commands=lines(trial/"host-command-receipts.jsonl")
    streams=pressure_streams(trial)
    for row,load in zip(calls,call_pressure_windows(calls,streams)):
        row["load"]=load
        if not row["api_verified"] or "terminal" not in row:
            continue
        inv=row["invocation"]
        key=inv+":command"
        section=[x for x in trace if row["begin_ns"]<=x["t_ns"]<=row["end_ns"]]
        if len(section)<3:
            continue
        obs=dict(raw)
        hz=(len(section)-1)*1e9/(section[-1]["t_ns"]-section[0]["t_ns"])
        cmd=row["terminal"]
        obs.update(sample_hz=hz)
        row["physical"]=obs
        row["periods"]=periods(trial,row,native,joint)
        jobs=[r for r in native["accel"] if r["invocation"]==inv and r["task"]=="MoveToPosture"]
        gate=[r for r in native["gate"] if r["invocation"]==inv and r["reference"]==key]
        actual=[r for r in commands if row["begin_ns"]<=r["received_ns"]<=row["end_ns"]]
        row["verified"]=bool(20<=hz<=50 and obs["endpoint_absolute_error_rad"]<=TOLERANCE
            and obs["other_joint_max_abs_rad"]<=TOLERANCE and obs["observed_movement_rad"]>=OFFSET-2*TOLERANCE
            and cmd["command_id"]==key and cmd["scene_generation"]==generation and cmd["robot_id"] and len(commands)==2 and all(x["robot"]==cmd["robot_id"] for x in commands)
            and cmd["status"]=="succeeded" and cmd["type"]=="joint_trajectory"
            and len(actual)==1 and actual[0]["command"]==key and len(jobs)==1 and jobs[0]["command_id"]==key
            and jobs[0]["terminal"]==3 and jobs[0]["reaped"] and jobs[0]["callback_cpu_ns"]>0
            and len(gate)==1 and gate[0]["allowed"] and gate[0]["buffer_released"] and row["periods"]["verified"] and load["verified"])
    common=common_activity(dict(execution_id=trial.name,skill_name="MoveToPosture",
           submit_monotonic_ns=calls[0]["begin_ns"],terminal_observed_monotonic_ns=calls[-1]["end_ns"]),streams)
    ends={k:read(trial/("background-"+k)/"end.json") for k in streams}
    bg=ends["planning"]["last"]["jobs"]
    counts={k:after[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal","jobs_completed")}
    expected={r["fixture"] for r in calls}|{r["invocation"]+":command" for r in calls if r.get("invocation")}
    total=sum(r.get("periods",{}).get("native_periods",0) for r in calls)
    checks=dict(calls=len(calls)==1==len({c["invocation"] for c in calls}) and all(c.get("verified",False) for c in calls),
        commands=len(commands)==len(expected)==2 and {c["command"] for c in commands}==expected
                 and all((r["scene"],r["generation"])==(start["scene"],generation) for r in commands),
        stable=all(x.get("instance_id")==start["scene"] and x["generation"]==generation and not x["left_contact"]
            and not x["right_contact"] and math.dist(trace[0]["base_pos"],x["base_pos"])<=.001 for x in trace),
        loads=common["verified"],workers=bg>0 and len(native["accel"])==1 and all(
            counts[k]==bg+1 for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal")),
        periodic=counts["jobs_completed"]==total and (total>0 if joint else not native["scheduler"]),
        balanced=all(before[k]==after[k] for k in ("registered","buffer_objects","buffer_used_sensor","accel_used_slots")),
        drained=all(ends[n]["released"] for n in ("buffer","cpu","planning")) and ends["browser"]["closed"] and ends["browser"]["ok"])

    checks.update(clock=not clock['requires_review'],continuous=read(trial/'background-browser/host-power-event.json')['uninterrupted'],
                  ready=a['reset_done_ns']<=a['pressure_ready_ns']<=a['begin_ns']<a['end_ns'])
    outcome.update(passed=all(checks.values()),checks=checks,common=common,background_jobs=bg,counts=counts)
    return outcome
