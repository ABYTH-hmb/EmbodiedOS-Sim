from pathlib import Path
import ast
import json
import sys
from types import SimpleNamespace
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any
sys.path.insert(0,"scripts/bench")
from stage_load_probe import lift_probe, lift_handler, change
from importlib.util import spec_from_file_location, module_from_spec

work=Path('build/bench/D2-opt2-integration/ce-validation')
base=work/"load-evidence-v1/joint/tool_load.original.py"
view=work/"reviews/transport-v2-source"
real=work.parent.parent/"D2-qual-carry-opt12-cycles-r9/box-01/feedback-window.json"
rows=[x for x in json.loads(real.read_text()) if x["task"]=="LiftHeldObject"]
helper=spec_from_file_location("mte",Path("platform/guest/managed_tool_evidence.py"))
obs=module_from_spec(helper);helper.loader.exec_module(obs)
load_evidence=obs.load_evidence
policy=SimpleNamespace(**rows[0]['load_policy'])
DEFAULT_TOOL_LOAD_POLICY=policy

@dataclass(frozen=True)
class Load:
    reasons: tuple
    tool_states: dict
    sensor_fault: bool
    overloaded: bool
    slipping: bool

class FeedbackTrace:
    def __init__(self,*args):
        self.info={"task":"LiftHeldObject"}
    def __enter__(self):
        return self
    def __exit__(self,*args):
        pass
    @contextmanager
    def sample(self):
        global moment
        moment=starts[read_count]
        yield
    def wait(self,*args):
        pass

def observe_mode(*args):
    raise AssertionError("unexpected scheduler recovery on prelift")

def monotonic():
    return moment

def read_tool_load(*args):
    global moment,read_count
    i=read_count
    moment=finishes[i]
    read_count+=1
    r=samples[i]
    return object(),Load(tuple(r["reasons"]),{k:SimpleNamespace(**v) for k,v in r["tools"].items()},
                      r["sensor_fault"],r["overloaded"],r["slipping"])

def run(src,handler,row):
    global moment,read_count,starts,finishes,samples
    moment=10.0
    read_count=0
    samples=row['load_samples']
    origin=samples[0]["sample_start_ns"]
    starts=[10.0+(z["sample_start_ns"]-origin)/1e9 for z in samples]
    finishes=[10.0+(z["finish_ns"]-origin)/1e9 for z in row["samples"]]
    functions=[n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.name in
        ["_wait_for_tool_load","wait_for_confirmed_tool_engagement"]]
    for n in functions:
        n.body=[z for z in n.body if not isinstance(z,ast.ImportFrom)]
    lift=next(n for n in ast.walk(ast.parse(handler)) if isinstance(n,ast.FunctionDef) and n.name=="_lift")
    lift.body=lift.body[:next(i for i,n in enumerate(lift.body) if isinstance(n,ast.AnnAssign) and n.target.id=="current_poses")]
    lift.body.append(ast.parse('return "admit"').body[0])
    test=ast.Module(body=ast.parse("from __future__ import annotations").body+functions+[lift],type_ignores=[])
    env=dict(globals(),sleep=lambda _:None)
    exec(compile(test,"actual_preflight","exec"),env)
    handler=SimpleNamespace(sdk=None,failed=lambda *v: v[-2:])
    result=env["_lift"](handler,{"tools":list(samples[0]["tools"])},None,None)
    return (result,read_count)

original=(view/'handlers/manipulator_motion.py').read_text()
values={}
for tag,src in (("Joint",base.read_text()),("IndependentTemplate",(view/"tool_load.py").read_text())):
    old=[run(change(src),original,x) for x in rows]
    new=[run(lift_probe(src),lift_handler(original),x) for x in rows]
    print(tag,"original",old,"patched",new)
    assert old[0][0]=="admit" and new[0][0][0]=="LOAD_NOT_STABLE" and new[0][1]==4
    assert old[1][0]==new[1][0]=="admit"
    values[tag]=dict(control=old,updated=new)
out=work/"reviews/lift-window-v1-r9-replay.json"
value=dict(input=str(real),mode="Replay guest code on observed times, no physics execution",results=values)
if out.exists():
    assert json.loads(out.read_text())==json.loads(json.dumps(value))
else:
    with out.open("x")as stream:json.dump(value,stream,indent=2,ensure_ascii=False)
