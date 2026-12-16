"""Offline recorded timing replay over loopback. Not a real motion or speed test."""
import ast,json,sys,threading
from dataclasses import dataclass
from types import SimpleNamespace as NS
from datetime import datetime
from pathlib import Path
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler,HTTPServer
from http.client import HTTPConnection,HTTPSConnection,HTTPException
from urllib.parse import urlsplit
sys.path.insert(0,'scripts/bench')
from stage_load_probe import span_probe, verify_stream_probe
from importlib.util import spec_from_file_location,module_from_spec
spec=spec_from_file_location("mte",Path("platform/guest/managed_tool_evidence.py"))
module=module_from_spec(spec);spec.loader.exec_module(module)
load_evidence=module.load_evidence
review=Path(__file__).parent
bench=review.parents[2]
source=(review.parent/"opening-stage-v1/joint/tool_load.original.py").read_text()
channel=(review/"alignment-v1-source/managed_clearance_transport.py").read_text()
T=next(t for t in ast.parse(channel).body if isinstance(t,ast.ClassDef)and t.name=="ClearanceTransport")
exec(compile(ast.Module(body=[T],type_ignores=[]),"http_stream","exec"))
robot="r1_pro_tote_gripper-1"
class Service(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def do_GET(self):
        assert self.path=="/robot/state"
        i=len(self.server.calls)
        payload=json.dumps(dict(robot_id=robot,generation=self.server.generation,
                            observed_at=self.server.times[i],sample=i)).encode("utf-8")
        self.server.calls.append(self.client_address[1])
        self.send_response(200)
        self.send_header("Content-Length",str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
    def log_message(self,*args):pass

@dataclass(frozen=True)
class Assessment:
    reasons:tuple
    engaged:bool
    tool_states:dict
    sensor_fault:bool
    overloaded:bool
    slipping:bool
    @property
    def safe(self):
        return self.engaged and not(self.sensor_fault or self.overloaded or self.slipping)

def run(src,row,generation,stream):
    samples=row["load_samples"]
    feedback=row["samples"]
    assert all(s.get("mode_after_job",0)==0 and not s.get("recovery_observation",False)for s in feedback)
    policy=NS(**row["load_policy"])
    count=0
    info=dict(task="VerifyToolLoad")
    moment=row["load_deadline_ns"]/1e9-policy.acquisition_timeout_s
    server=HTTPServer(("127.0.0.1",0),Service)
    server.generation=generation;server.calls=[]
    server.times=row["load_state_times"]
    threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.02},daemon=True).start()
    class Trace:
        def __init__(self,*unused):self.info=info
        def __enter__(self):return self
        def __exit__(self,*exc):pass
        @contextmanager
        def sample(self):
            nonlocal moment
            moment=samples[count]["sample_start_ns"]/1e9
            yield
        def wait(self,*unused):pass
    def decode(data):
        return NS(**dict(data,observed_at=datetime.fromisoformat(data["observed_at"].replace("Z","+00:00"))))
    def assess(state,*args):
        nonlocal moment,count
        assert state.sample==count
        one=samples[count]
        moment=(row["last_load_read_ns"] if count==len(samples)-1 else feedback[count]["finish_ns"])/1e9
        count+=1
        return Assessment(tuple(one['reasons']),one['accepted'],{k:NS(**v)for k,v in one['tools'].items()},one["sensor_fault"],one["overloaded"],one["slipping"])
    def old_reader(*unused):
        state=decode(dict(sample=count,observed_at=server.times[count]))
        return state,assess(state)
    backend=NS(_check_robot=lambda x:None,_robot_path=lambda path:"/robot/"+path,
            endpoint="http://127.0.0.1:%d"%server.server_port,timeout_seconds=2,_decode_robot_state=decode)
    sdk=NS(state=NS(robot_id=robot,backend=backend,capabilities=lambda:NS(tools=[])))
    functions=[n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef)and n.name in
               ("_lift_reader","_wait_for_tool_load","wait_for_stable_tool_load")]
    for n in functions:
        n.body=[i for i in n.body if not isinstance(i,ast.ImportFrom)]
    test=ast.Module(body=ast.parse("from __future__ import annotations").body+functions,type_ignores=[])
    env=dict(globals(),FeedbackTrace=Trace,load_evidence=load_evidence,DEFAULT_TOOL_LOAD_POLICY=policy,
        observe_mode=lambda *args:False,assess_tool_load=assess,read_tool_load=old_reader,monotonic=lambda:moment,sleep=lambda x:None)
    exec(compile(test,"replayed_read","exec"),env)
    try:
        _,load,duration=env["wait_for_stable_tool_load"](sdk,list(samples[0]["tools"]),policy)
    finally:
        server.shutdown()
        server.server_close()
    expected=row['load_confirmed_ms']
    assert duration==info["load_confirmed_ms"]==expected and count==len(samples)
    assert bool(load.safe)==bool(expected)
    assert [x["accepted"] for x in info["load_samples"]]==[x["accepted"] for x in samples]
    if stream:
        rows=info['verify_state_reads']
        assert len(server.calls)==len(rows)==count and len(set(server.calls))==1
        assert [r["same_connection"] for r in rows]==[False]+[True]*(count-1)
        assert [r["observed_at"]for r in rows]==server.times
    return dict(confirmed_ms=duration,reads=count,loopback_requests=len(server.calls),connections=len(set(server.calls)))

results=[]
for n,bx,idx in [(18,2,0),(19,1,0),(19,1,1)]:
    folder=bench/("D2-qual-carry-opt12-cycles-r%d/box-0%d"%(n,bx))
    row=[x for x in json.loads((folder/"feedback-window.json").read_text())if x["task"]=="VerifyToolLoad"][idx]
    gen=json.loads((folder/"before.json").read_text())["generation"]
    old=run(span_probe(source),row,gen,False)
    new=run(verify_stream_probe(source),row,gen,True)
    results.append(dict(trial=folder.parent.name,box=folder.name,invocation=row['invocation'],prior=old,candidate=new))
    print(n,bx,idx,new)
if "--save" in sys.argv:
    report=dict(scope="Recorded sample start/end, decisions and observed timestamps. Local HTTP exercise of the candidate only. No real motion or speed inference.",checks=results)
    path=review/"verify-stream-v1-control-replay.json"
    if path.exists():assert json.loads(path.read_text())==report
    else:
        with path.open("x")as fp:json.dump(report,fp,indent=2)
