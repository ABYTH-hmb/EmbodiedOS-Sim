"""Promote the staged four-load measurement only after an actual native-browser workflow passes."""
from pathlib import Path
import json, hashlib, sys, datetime
w=Path(__file__).resolve().parent
qualifying_trial=w.parent/sys.argv[1]
assert qualifying_trial.parent==w.parent and qualifying_trial.name.startswith("D2-diag-fixed-browser-")
def load(p):
    return json.loads(p.read_text())
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
active=load(qualifying_trial/"priority-verdict.json")
q=load(qualifying_trial/"fixed-result.json")
assert active["passed"] and q["physical_pass"] and q["mechanism_pass"] and q["passed"]
assert all(load(qualifying_trial/f)["verified"] for f in
           ("fixed-dispatch-audit.json","browser-interval-audit.json","placement-timeline.json"))
assert load(qualifying_trial/"exp_a/scene-release.json")["guest_released"]
baseline=w.parent/q["baseline"]
ref=load(baseline/"formal-start.json");tested=load(qualifying_trial/"formal-start.json")
assert all(ref[k]==tested[k] for k in ("kernel","resources","seed","layout","scene_key","gate","delay_ms","mechanisms","start_mode","ablation"))
assert load(baseline/"seed-reuse.json")["inode"]==load(qualifying_trial/"seed-reuse.json")["inode"]
assert load(baseline/"fixed-virtualization.json")["launch_flags"]==load(qualifying_trial/"fixed-virtualization.json")["launch_flags"]
idle=load(baseline/"fixed-result.json")
comparison=dict(verified=True,formal=False,strict_s4=False,baseline=baseline.name,trial=qualifying_trial.name,
                elapsed_s=q["elapsed_s"],idle_s=idle["elapsed_s"],wall_time_ratio=q["elapsed_s"]/idle["elapsed_s"],
                idle_xy_mm=idle["final_xy_mm"],xy_mm=q["final_xy_mm"],matched_settings=True)
receipt=qualifying_trial/"browser-comparison.json"
if not receipt.is_file():
    with receipt.open("x") as out:json.dump(comparison,out,indent=2)
stage=w/"s4-preparation"
rows=load(stage/"manifest.json")
for f in rows:
    p=Path(f["path"])
    assert not p.is_absolute() and ".." not in p.parts and p.parts[0] in ("scripts","build")
    assert digest(stage/f["staged"])==f["output_sha256"]
    current=digest(p) if p.is_file() else None
    assert current in (f["input_sha256"],f["output_sha256"]),(p,"staged source changed")
for f in rows:
    p=Path(f["path"])
    if not p.is_file() or digest(p)!=f["output_sha256"]:
        tmp=p.with_suffix(".s4-promote.tmp");tmp.write_bytes((stage/f["staged"]).read_bytes());tmp.replace(p)
from pathlib import Path
import json,datetime
w=Path('build/bench/D2-opt2-integration')
def read(p):return json.loads(p.read_text())
def write(p,v):
    tmp=p.with_suffix('.order.tmp');tmp.write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n');tmp.replace(p)
now=datetime.datetime.now().astimezone().isoformat()
browser=qualifying_trial.name
assert read(w.parent/browser/'priority-verdict.json')['passed']
for f in ('fixed-dispatch-audit.json','browser-interval-audit.json','placement-timeline.json'):
    assert read(w.parent/browser/f)['verified']
prefix={'Opt2':'opt2-feedback','Opt1+Opt2':'opt12-cycles'}
baseline={'Opt2':'D2-formal-s2-fixed-opt2-feedback-r1','Opt1+Opt2':'D2-formal-s2-fixed-opt12-cycles-r1'}
d1='D2-qual-s4-fixed-opt2-feedback-r1'
d2='D2-qual-s4-fixed-opt12-cycles-r1'
assert not (w/'s4-fixed-order.json').exists()
audits=['audit_retained_buffers','audit_cpu_contention','audit_batch_planning','audit_studio_browser','audit_fixed_dispatch','audit_placement_timeline','audit_full_s4']
specs=[]
def add(group,pair,order,formal,prereq):
    name=('D2-formal-s4-fixed-' if formal else 'D2-qual-s4-fixed-')+prefix[group]+'-r'+str(pair)
    specs.append(dict(directory=name,group=group,pair=pair,group_round=pair,order_in_pair=order,attempt=1,formal=formal,load='S4',scenario='S2',baseline=baseline[group],registered=now,option='--s4-full',retry_pending=True,batch_size=24,strict_s4_requested=True,prerequisites=prereq,audits=audits))
def passed(name):
    return [[name+'/priority-verdict.json','passed',True],[name+'/exp_a/scene-release.json','guest_released',True]]
add('Opt2',1,1,False,passed(browser))
add('Opt1+Opt2',1,2,False,passed(d1))
prior=d2
for row in read(w/'fixed-idle-order.json')['runs']:
    add(row['group'],row['pair'],row['order_in_pair'],True,passed(prior))
    prior=specs[-1]['directory']
write(w/'s4-fixed-order.json',dict(registered=now,seed=7,protocol='Two qualification rounds followed by ten formal pairs in preregistered idle pair order. Each run has one matched guest and a single scene generation. Require four loaded skill windows, original solver and physical verification.',runs=specs))
p=w/'s4-priority-order.json';priority=read(p);priority['runs'].extend(specs);write(p,priority)
print('registered',len(specs),'full-load entries')