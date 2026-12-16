"""Guest-only non-motion calls using the native verify.py start/status protocol."""
import base64
import json
import sys
import time
import traceback
from urllib.parse import quote, urlencode
from urllib.request import build_opener, ProxyHandler, Request
import zlib

channel=sys.argv[1]
http=build_opener(ProxyHandler({}))
config=json.load(http.open(channel.rsplit("/",1)[0]+"/input",timeout=10))
endpoint=config["endpoint"]
manifest={}
result={"steps":[],"queries":[]}
state="catalog"


def event(phase,**kw):
    data=json.dumps(dict(phase=phase,guest_ns=time.monotonic_ns(),**kw),separators=(",",":"))
    with http.open(channel+"?"+urlencode(dict(sample=data)),timeout=10) as reply:
        reply.read()


def request(path,body=None):
    data=None if body is None else json.dumps(body).encode()
    req=Request(endpoint+path,data=data,headers={"Content-Type":"application/json"})
    with http.open(req,timeout=30) as response:
        return json.load(response)


def prepare():
    heartbeats=request("/api/ability-heartbeat")
    instances=request("/api/instance")
    for task,ability in config["catalog"].items():
        uid=ability["instance_id"]
        assert any(x.get("id")==uid and x.get("state","").lower()=="running" for x in heartbeats)
        assert any(x.get("instance_id")==uid and x.get("state","").lower()=="running" for x in instances)
        spec=request("/api/manifest/"+quote(ability["ability_name"],safe="")+"/"+quote(ability["version"],safe=""))
        defs={x["taskName"]:x for x in spec["tasks"]}
        assert defs[task].get("physical") is False and type(defs[task]["taskType"]) is int
        manifest[task]=("/api/ability/"+quote(uid,safe="")+"/api/task/",defs)


def submit(task,name,params,deadline):
    path,defs=manifest[task]
    assert name in (task,"GetExecution")
    item=dict(name=name,task=task,start_ns=time.monotonic_ns())
    result["queries"].append(item)
    reply=request(path+"start",dict(task_type=defs[name]["taskType"],input=params))
    item.update(task_id=reply["task_id"],started_ns=time.monotonic_ns(),polls=0)
    while time.monotonic()<deadline:
        response=request(path+"status",dict(task_id=item["task_id"]))
        item["polls"]+=1
        if response["status"]=="completed":
            payload=response["payload"]
            item.update(done_ns=time.monotonic_ns(),status=response["status"])
            return payload.get("execution",payload),item["task_id"]
        if response["status"]!="running":
            item["status"]=response["status"]
            raise RuntimeError("Framework rejected request")
        time.sleep(.075)
    raise TimeoutError(name)


def run(task,payload):
    global state
    state=task
    inv=config["ids"][task]
    data=dict(payload,invocation_id=inv,robot_id=config["robot"])
    record=dict(task=task,invocation=inv,input=data,instance=config["catalog"][task]["instance_id"])
    result["steps"].append(record)
    deadline=time.monotonic()+90
    # One timestamp per transition. The previous terminal acknowledgement
    # brackets the next request without another network round trip.
    if task=="CaptureRGBD":
        event("begin",task=task)
    response,tid=submit(task,task,data,deadline)
    record.update(framework_task_id=tid)
    while response.get("status") not in ("succeeded","failed","cancelled","interrupted","stopped"):
        if "request_rejected" in response or time.monotonic()>=deadline:
            record.update(rejected=True,fields=sorted(response.keys()))
            raise RuntimeError("No accepted execution")
        time.sleep(.025)
        response,_=submit(task,"GetExecution",dict(invocation_id=inv,after_feedback_sequence=0),deadline)
    record.update(execution=response)
    event("end",task=task)
    assert response["invocation_id"]==inv
    return response


def workflow():
    prepare()
    capture=run("CaptureRGBD",dict(sensor_ids=["camera.rgb","camera.depth"]))
    assert capture["status"]=="succeeded"
    frame,=[x for x in capture["result"]["artifact_candidates"] if x["sensor_id"]=="camera.depth"]
    assert frame["generation"]==config["generation"]
    ref=dict(invocation_id=capture["invocation_id"],sequence=frame["sequence"],candidate_id=frame["candidate_id"])
    found=run("LocateObject",dict(config["locate"],capture_ref=ref))
    if found["status"]!="succeeded":
        return
    if config["stale"]:
        raise RuntimeError("Unexpected stale localization")
    pose,=[o for o in found["observations"] if o["kind"]=="target_pose"]
    obj=pose["value"]
    assert obj["object_ref"]==config["locate"]["object_ref"]
    run("GenerateCandidates",dict(object_ref=obj["object_ref"],target_pose=obj["pose"],object_extent_m=obj["extent_m"],
        target_revision=pose["revision"],preferred_strategy="auto",maximum_candidates=4))


try:
    workflow()
except Exception as e:
    result.update(failure=dict(phase=state,kind=type(e).__name__,lines=[x.lineno for x in traceback.extract_tb(e.__traceback__)],
                               field=str(e.args[0])[:40] if isinstance(e,KeyError) and e.args else None))
encoded=base64.urlsafe_b64encode(zlib.compress(json.dumps(result,separators=(",",":")).encode())).decode()
for offset in range(0,len(encoded),3200):
    event("data",offset=offset,body=encoded[offset:offset+3200])
event("released",size=len(encoded))
