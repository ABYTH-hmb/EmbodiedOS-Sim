"""Replay only the recorded lift samples, without inventing more points."""
from pathlib import Path
import ast,sys,json
from contextlib import contextmanager
from datetime import datetime
from types import SimpleNamespace
sys.path.insert(0,'scripts/bench')
from stage_load_probe import full_probe, span_probe
from importlib.util import spec_from_file_location, module_from_spec
spec=spec_from_file_location("mte",Path("platform/guest/managed_tool_evidence.py"))
obs=module_from_spec(spec)
spec.loader.exec_module(obs)
root=Path('build/bench')
here=root/'D2-opt2-integration/ce-validation'
source=(here/'load-window-v2/joint/tool_load.original.py').read_text()

class NextReadNeeded(Exception):
    pass

def replay(src,row):
    from dataclasses import dataclass
    @dataclass(frozen=True)
    class Assessment:
        reasons: tuple
        tool_states: dict
        sensor_fault: bool
        overloaded: bool
        slipping: bool

    samples=row["load_samples"]
    data=row["lift_state_reads"]
    policy=SimpleNamespace(**row["load_policy"])
    start=row["load_deadline_ns"]/1e9-policy.acquisition_timeout_s
    assert len(samples)==len(data)
    pos=0
    now=start
    info=dict(task="LiftHeldObject")

    class Trace:
        def __init__(self,*args):
            self.info=info
        def __enter__(self):
            return self
        def __exit__(self,*args):
            pass
        @contextmanager
        def sample(self):
            nonlocal pos,now
            if pos==len(samples):
                raise NextReadNeeded
            now=samples[pos]["sample_start_ns"]/1e9
            yield
        def wait(self,*args):
            pass

    def read():
        nonlocal now,pos
        sample=samples[pos]
        state=SimpleNamespace(observed_at=datetime.fromisoformat(data[pos]['observed_at'].replace("Z","+00:00")))
        now=(row['last_load_read_ns'] if pos==len(samples)-1 else row["samples"][pos]["finish_ns"])/1e9
        pos+=1
        return state, Assessment(tuple(sample['reasons']),{k:SimpleNamespace(**v)for k,v in sample["tools"].items()},sample['sensor_fault'],sample['overloaded'],sample['slipping'])

    @contextmanager
    def reader(*args):
        yield read

    functions=[n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.name in (
        "_wait_for_tool_load","wait_for_confirmed_tool_engagement")]
    for n in functions:
        n.body=[z for z in n.body if not isinstance(z,ast.ImportFrom)]
    test=ast.Module(body=ast.parse("from __future__ import annotations").body+functions,type_ignores=[])
    env=dict(monotonic=lambda:now,sleep=lambda _:None,FeedbackTrace=Trace,load_evidence=obs.load_evidence,
             _lift_reader=reader,DEFAULT_TOOL_LOAD_POLICY=policy)
    exec(compile(test,"replay","exec"),env)
    try:
        _,_,duration=env["wait_for_confirmed_tool_engagement"](None,list(samples[0]["tools"]),policy)
        decision="confirmed" if duration else "not_confirmed"
    except NextReadNeeded:
        decision="another_observation_needed"
        duration=0
    assert [x["accepted"]for x in samples[:pos]]==[x["accepted"]for x in info["load_samples"]]
    return dict(decision=decision,reads=pos,confirmed_ms=duration)

results=[]
for n in [13,14]:
    trial=root/("D2-qual-carry-opt12-cycles-r"+str(n))
    for f in sorted(trial.glob('box-??/feedback-window.json')):
        for row in json.loads(f.read_text()):
            if not row.get("lift_state_reads"): continue
            old=replay(full_probe(source),row)
            new=replay(span_probe(source),row)
            if n==13: assert old==new
            if n==14 and f.parent.name=="box-01":
                assert old["decision"]=="confirmed" and new["decision"]=="another_observation_needed"
            print(n,f.parent.name,old['decision'],new['decision'],new['reads'])
            results.append(dict(trial=trial.name,box=f.parent.name,invocation=row['invocation'],control=old,candidate=new))
assert len(results)>=7
if "--save" in sys.argv:
    assert len({(r["trial"],r["box"]) for r in results})==4
    dest=here/'reviews/load-span-v1-control-replay.json'
    record=dict(scope="Offline replay of recorded lift preflight samples. No added state samples or commands.",windows=results)
    if dest.exists():assert json.loads(dest.read_text())==record
    else:
        with dest.open('x')as out:json.dump(record,out,indent=2)
