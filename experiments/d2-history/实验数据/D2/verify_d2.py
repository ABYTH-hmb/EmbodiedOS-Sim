"""Python 3.9+   python3 verify_d2.py <path/to/experiments/d2-history/实验数据/d2-first-three> <output directory>"""
from pathlib import Path
import sys, csv, hashlib, json, statistics as st
D=Path(sys.argv[1])
out=Path(sys.argv[2]);out.mkdir(exist_ok=True,parents=True)
def read(n):return json.loads((D/n).read_text(encoding='utf8'))
files=(D/'SHA256SUMS').read_text().splitlines()
assert len(files)==741
for line in files:
 digest,name=line.split(maxsplit=1)
 assert digest==hashlib.sha256((D/name).read_bytes()).hexdigest(), name
co=read('D2-hwaccel-verification/cohort-coverage.json')['cohorts']
assert [len(t['cells']) for t in co]==[23,23,25]
assert all(c['observed']==c['planned'] for t in co for c in t['cells'].values())
def put(name,rows):
 with (out/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader();w.writerows(rows)
raw=[];fixed=[];samples=[];gates=[];data=[]
for prefix,group in [('L0','Linux'),('D2-fair','Fair'),('D2-opt1','Opt1')]:
 base=prefix+'-formal/'
 s=read(base+'summary.json')
 for ld in ['idle','s4']:
  code=dict(platform=group,load=ld)
  name=('L0-S3' if prefix=='L0' else base[:-1])+'-pairs-'+ld
  pairs=read(name+'/result.json')['pairs']
  rr=[];n=0
  for i,p in enumerate(pairs,1):
   n+=int(p['uninterrupted'] and len(p['rounds'])==2 and all(t['strict_success'] for t in p['rounds']))
   for k,r in enumerate(p['rounds'],1):
    ref=f'{name}/pair-{i:02}/round-{k:02}/result.json'
    a=read(ref)['s3_live_ai']
    assert r['submitted'] and r['workflow_id']==a.get('workflow_id'),ref
    if r['strict_success']:
     assert r['steps']==['completed']*4 and r['lift_m']>=0.08 and r['held_s']>=1 and r['settled_s']>=1 and r['xy_mm']<=5
     assert a['physical']['end_grippers_released'] and abs(r['e2e_s']-a['e2e_wct_s'])<0.01
     rr.append(r)
    raw.append(dict(**code,pair=i,box=k,workflow=r['workflow_id'],status=r['status'],steps=r['steps'].count('completed'),success=r['strict_success'],elapsed_s=r['e2e_s'],successful_error_mm=r['xy_mm'] if r['strict_success'] else None,lift_m=r['lift_m'],held_s=r['held_s'],settled_s=r['settled_s'],file=ref))
  assert sum(len(p['rounds']) for p in pairs)==10
  b=s['B'][ld]
  for i,t in enumerate(b['trials'],1):
   fixed.append(dict(**code,run=i,success=t['success'],steps=t['tasks'],elapsed_s=t['elapsed'],final_xy_mm=t['xy'],lift_mm=t['lift'],hold_s=t['held_s'],stable_s=t['stable_s'],file=t['ref'].replace('build/bench/','')))
  good=[t for t in b['trials'] if t['success']]
  assert len(b['trials'])==10 and len(good)==b['strict_success']
  assert abs(st.median(t['elapsed'] for t in good)-b['completed_median_wct_s'])<.001
  src=base+'exp_d_resident_direct'+('-r2' if group=='Opt1' and ld=='s4' else '')+'/result.json'
  d=read(src)['platform'][ld]
  for t in d['samples']:
   samples.append(dict(**code,round=t['round'],label=t['label'],elapsed_ms=t['elapsed_ms'],budget_ms=t['budget_ms'],ok=t['ok'],miss=t['deadline_miss'],file=src))
  on=sum(t['ok'] and not t['deadline_miss'] for t in d['samples'])
  assert len(d['samples'])==90==d['ok_calls'] and on==90-d['deadline_misses']
  c='exp_c' if ld=='idle' else 'exp_c_resident_load'
  v=read(base+c+'/result.json')
  for mode,trial in v['freshness_gate'].items():
   if mode not in s[c]['gates']: continue
   assert len(trial['samples'])==10
   for t in trial['samples']:
    if mode=='kernel':assert t['kernel_vision_check']['allowed']==False and t['gate_blocked']
    gates.append(dict(**code,mode=mode,trial=t['trial'],blocked=t['gate_blocked'],status=t['execution_status'],drift_mm=t['stale_drift_mm'],file=base+c+'/result.json'))
  ab={**{k.split('.')[-1]:v for k,v in s['A'][ld]['abilities'].items()},**s['A_extra'][ld]}
  assert len(ab)==7 and all(t['ok']==t['n']==30 for t in ab.values())
  dat=dict(**code,success=len(rr),pairs=n,median_s=st.median(r['e2e_s'] for r in rr),median_mm=st.median(r['xy_mm'] for r in rr),max_mm=max(r['xy_mm'] for r in rr),slow=sum(r['e2e_s']>600 for r in rr),fixed_n=len(good),fixed_s=b['completed_median_wct_s'],fixed_mm=b['median_xy_mm'],step_frac=b['gc'],on=on,p99=d['t_ability_ms']['p99'],nav=s['A'][ld]['submit_to_terminal_s']['p50'],p2a=s[c]['p2a']['p50'],over=sum(t['stale_over_threshold'] for t in v['vision_pipeline']['samples']),abilities=ab,stop=s['F_loaded'],gate=s[c]['gates'])
  print(group,ld,len(rr),n,round(dat['median_s'],2),len(good),round(dat['fixed_s'],2),on,dat['over'])
  data.append(dat)
assert [len(r) for r in (raw,fixed,samples,gates)]==[60,60,540,140]
for n,r in [('natural',raw),('fixed',fixed),('concurrency',samples),('vision',gates)]:put(n,r)
(out/'summary.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
print('verified',len(files),len(raw),len(fixed),len(samples),len(gates))
