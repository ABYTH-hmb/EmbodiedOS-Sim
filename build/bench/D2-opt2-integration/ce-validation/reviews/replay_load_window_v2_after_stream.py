from pathlib import Path
import ast
import json
import sys
from types import SimpleNamespace
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any
sys.path.insert(0,"scripts/bench")
from stage_load_probe import full_probe,stream_probe

from importlib.util import spec_from_file_location, module_from_spec

work=Path('build/bench/D2-opt2-integration/ce-validation')
base=work/"load-stream-v1/joint/tool_load.original.py"
view=work/"reviews/transport-v2-source"
real=work.parent.parent/"D2-qual-carry-opt12-cycles-r9/box-02/feedback-window.json"
rows=[x for x in json.loads(real.read_text()) if x["task"]=="VerifyToolLoad"]
helper=spec_from_file_location("mte",Path("platform/guest/managed_tool_evidence.py"))
obs=module_from_spec(helper);helper.loader.exec_module(obs)
load_evidence=obs.load_evidence
policy=SimpleNamespace(**rows[0]['load_policy'])
DEFAULT_TOOL_LOAD_POLICY=policy

@dataclass(frozen=True)
class Load:
    reasons: tuple
    engaged: bool
    tool_states: dict
    sensor_fault: bool
    overloaded: bool
    slipping: bool
    @property
    def safe(self):return self.engaged and not (self.sensor_fault or self.slipping or self.overloaded)

class FeedbackTrace:
    def __init__(self,*args):
        self.info={"task":"VerifyToolLoad"}
    def __enter__(self):
        return self
    def __exit__(self,*args):
        global trace_info
        trace_info=self.info
    @contextmanager
    def sample(self):
        global moment
        moment=starts[read_count]
        yield
    def wait(self,*args):
        pass

def observe_mode(*args):
    assert all(z["mode_after_job"]==0 for z in feedback);return False

def monotonic():
    return moment

def read_tool_load(*args):
    global moment,read_count
    i=read_count
    moment=finishes[i]
    read_count+=1
    r=samples[i]
    return object(),Load(tuple(r["reasons"]),r["accepted"],{k:SimpleNamespace(**v) for k,v in r["tools"].items()},
                      r["sensor_fault"],r["overloaded"],r["slipping"])

def run(src,handler,row):
    global moment,read_count,starts,finishes,samples,feedback
    feedback=row["samples"]
    moment=10.0
    read_count=0
    samples=row['load_samples']
    origin=samples[0]["sample_start_ns"]
    starts=[10.0+(z["sample_start_ns"]-origin)/1e9 for z in samples]
    finishes=[10.0+(z["finish_ns"]-origin)/1e9 for z in row["samples"]]
    functions=[n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.name in
        ["_lift_reader","_wait_for_tool_load","wait_for_stable_tool_load"]]
    for n in functions:
        n.body=[z for z in n.body if not isinstance(z,ast.ImportFrom)]

    test=ast.Module(body=ast.parse("from __future__ import annotations").body+functions,type_ignores=[])
    args=dict(globals(),sleep=lambda _:None)
    exec(compile(test,"sensor_check","exec"),args)
    _,load,duration=args["wait_for_stable_tool_load"](None,list(samples[0]["tools"]),policy)
    return dict(admitted=load.safe,duration=duration,reads=read_count,confirmed_ms=trace_info.get('load_confirmed_ms'),last_read_ms=round((moment-10)*1000,3))

for idx in [9,13]:
    path=work.parent.parent/('D2-qual-carry-opt12-cycles-r'+str(idx))/'box-02/feedback-window.json'
    vals=[v for v in json.loads(path.read_text()) if v["task"]=="VerifyToolLoad"]
    source=base.read_text()
    for case,x in [('expired',vals[0]),('normal',vals[-1])]:
        assert x['load_policy']==vars(policy)
        before=run(stream_probe(source),None,x)
        after=run(full_probe(source),None,x)
        print(idx,case,before,after)
        assert before['admitted']
        if case=='expired':
            assert after['reads']<before['reads'] and after['last_read_ms']>=1500
            assert not after['admitted'] and after['confirmed_ms']==0
        else:
            assert after['admitted'] and 120<=after['confirmed_ms']==before['duration']
            assert after['last_read_ms']<1500
        receipt=dict(source=str(path),invocation=x['invocation'],control=before,updated=after,case=case,
                     note="Offline replay. Uses observed sensor decisions and original sample start/finish, no hardware or simulator command.")
        dst=work/"reviews"/('load-window-v2-replay-r'+str(idx)+'-'+case+'.json')
        if dst.exists():assert json.loads(dst.read_text())==receipt
        else:
            with dst.open('x')as output:json.dump(receipt,output,indent=2)
