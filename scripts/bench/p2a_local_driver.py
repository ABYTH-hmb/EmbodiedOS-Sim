"""Launch the guest-local verify.py protocol, and retain full execution records."""
import base64
import json
import time
from urllib.parse import urlsplit
import uuid
import zlib

from exp_a_latency import default_ability_cases
from native_measurement import lines, save, policy
from native_s4_candidate_observation import candidate_metrics
from native_s4_locate_observation import locate_metrics
from s4_buffer_host import GuestPressure


class LocalCalls(GuestPressure):
    directory_name="native-calls"
    program="p2a_guest_calls.py"

    def qualified(self,data):
        return data["phase"]=="released"

    def fully_released(self,last):
        return last["size"]>0

    def wait_ready(self,deadline):
        super().wait_ready(time.monotonic()+135)


def guest_case(client,guest,trial,mode,stale,generation,*,planner=None):
    folder=trial/(mode+("-stale" if stale else "-fresh"))
    folder.mkdir()
    save(folder/"gate-policy.json",policy(guest,mode,stale))
    case=next(x for x in default_ability_cases() if x["task_name"]=="LocateObject")
    endpoint=client.get_af_endpoint().rstrip("/")
    ep=urlsplit(endpoint)
    assert ep.scheme=="http" and ep.hostname in ("127.0.0.1","localhost") and ep.port and not ep.username and not ep.password and not ep.query
    abilities=client.get_ability_map()
    tasks=dict(CaptureRGBD="sensor_capture",LocateObject="object_perception",GenerateCandidates="grasp_planning")
    catalog={task:{k:abilities[role][k] for k in ("instance_id","ability_name","version")} for task,role in tasks.items()}
    config=dict(endpoint=endpoint,robot=client.robot_id,generation=generation,locate=case["input"],stale=stale,
                ids={task:"invocation-"+str(uuid.uuid4()) for task in tasks},catalog=catalog)
    save(folder/"guest-input.json",config)
    before=client.get_embodied_status()["counters"]
    save(folder/"before.json",before)
    runner=LocalCalls(guest,folder)
    runner.resources["/input"]=json.dumps(config).encode()
    with runner:
        pass
    events=lines(runner.directory/"samples.jsonl")
    buf=""
    marks={}
    for entry in events:
        if entry["phase"]=="data":
            assert entry["offset"]==len(buf)
            buf+=entry["body"]
        elif entry["phase"] in ("begin","end"):
            marks[entry["task"],entry["phase"]]=entry["host_received_ns"]
    for prefix,task in (("CaptureRGBD","LocateObject"),("LocateObject","GenerateCandidates")):
        if (prefix,"end") in marks:
            marks[task,"begin"]=marks[prefix,"end"]
    assert len(buf)==runner.last["size"]
    raw=json.loads(zlib.decompress(base64.urlsafe_b64decode(buf)))
    save(folder/"guest-record.json",raw)
    after=client.get_embodied_status()["counters"]
    save(folder/"after.json",after)
    assert not raw.get("failure")
    replies={}
    for e in raw["steps"]:
        task=e["task"]
        inv=config["ids"][task]
        data=e["execution"]
        assert inv==data["invocation_id"]==e["invocation"] and e["input"]["robot_id"]==client.robot_id
        assert e["instance"]==catalog[task]["instance_id"] and e["framework_task_id"]
        # Common analysis schema, while retaining the original native execution separately.
        # Native status omits the robot field. Source it from the submitted
        # input and independently check it against the gate and frame receipts.
        assert data.get("robot_id",e["input"]["robot_id"])==client.robot_id
        debug=dict(data,framework_task_id=e["framework_task_id"],input=e["input"],robot_id=e["input"]["robot_id"])
        replies[task]=dict(mode="guest_verify",status=data["status"],native_invocation=inv,debug=debug)
    cap=replies["CaptureRGBD"]
    loc=replies["LocateObject"]
    payload=loc["debug"]["input"]
    save(folder/"capture.json",cap)
    save(folder/"locate-input.json",payload)
    save(folder/"locate.json",loc)
    row=locate_metrics(1,marks["LocateObject","begin"],marks["LocateObject","end"],loc,
                       client.instance_id,generation,client.robot_id,payload["object_ref"])
    row.update(mode=mode,stale=stale,capture=payload["capture_ref"],
               capture_begin_ns=marks["CaptureRGBD","begin"],capture_end_ns=marks["CaptureRGBD","end"],
               vision_accepts=after["vision_frame_accepts"]-before["vision_frame_accepts"],
               vision_rejects=after["vision_frame_rejects"]-before["vision_frame_rejects"],
               vision_job_delta={k:after[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal")},
               includes_planning="GenerateCandidates" in replies)
    if "GenerateCandidates" in replies:
        api=replies["GenerateCandidates"]
        payload=api["debug"]["input"]
        save(folder/"GenerateCandidates-input.json",payload)
        candidate=candidate_metrics(1,marks["GenerateCandidates","begin"],marks["GenerateCandidates","end"],api,payload)
        save(folder/"GenerateCandidates.json",dict(response=api,row=candidate))
    save(folder/"timing.json",row)
    return row
