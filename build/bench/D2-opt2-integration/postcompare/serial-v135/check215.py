"""Compare all state-body transfers before and after. Count every invocation, never retry commands."""
from pathlib import Path
import runpy,sys,os,contextlib,hashlib,re,statistics
R=Path(__file__).resolve().parent.relative_to(Path.cwd())
h=runpy.run_path(str(R/'templates177.py'))
globals().update({k:v for k,v in h.items() if not k.startswith('_')})
D=P/'chain-v215a';N=R/'nl203';A=W/'postcompare-chain-v215a.json'
def load_reads(b,wire=False):
 fb=read(b/'feedback-window.json');all_reads=[];tasks=set()
 keys={'verify_state_reads':'VerifyToolLoad','grasp_state_reads':'VerifyGrasp','lift_state_reads':'LiftHeldObject'}
 for line in fb:
  for k,task in keys.items():
   if k not in line:continue
   assert line['task']==task
   tasks.add(task)
   for a in line[k]:
    if wire:
     assert a['status']==200 and a['wire_bytes']>0 and a['raw_bytes']>0 and re.fullmatch('[0-9a-f]{64}',a['sha256'])
     assert a['observed_at'] and a['robot'] and a['generation']!=None
    times=[a[i+'_ns'] for i in ('request','sent','headers','body','received')]
    assert times==sorted(times)
    all_reads.append(dict(task=task,body_ms=(times[3]-times[2])/1e6,total_ms=(times[4]-times[0])/1e6,raw=a.get('raw_bytes',0),wire=a.get('wire_bytes',0)))
 if wire:assert tasks==set(keys.values())and all_reads
 return all_reads
def summary(l):
 assert l
 return dict(count=len(l),p50_ms=statistics.median(q['body_ms']for q in l),max_ms=max(q['body_ms']for q in l),total_max_ms=max(q['total_ms']for q in l),raw=sum(r['raw']for r in l),wire=sum(r['wire']for r in l))
def finish(t,n):
 with contextlib.ExitStack()as g:
  u,st=runpy.run_path(str(R/'pair149.py'))['locked'](g);a=st['chain203a']
  assert a['phase']=='audit_pending' and not a['running'] and a['last']['directory']==t.name and a['last']['released']
  assert len(a['records'])==n-1 and sha(A)==a['order_sha'] and not list(u['fm'].qemu_pids())
  assert all(sha(k)==v for k,v in a['sealed'].items())
  rev=runpy.run_path(str(D/'audit_pair.py'));extra=runpy.run_path(str(R/'proofs.py'))
  power=runpy.run_path(str(m['J']/'register.py'))['power110'](t)
  power_path=D/(t.name+'.power.json')
  if power_path.exists():
   assert n==1 and read(power_path)==json.loads(json.dumps(power))
  else:put(power_path,power)
  proof=rev['audit_pair93'](t,power);pre=D/(t.name+'.precheck.json')
  if pre.exists():
   assert n==1 and read(pre)==json.loads(json.dumps(proof))
  else:put(pre,proof)
  assert read(t/'load-state-host.json')==read(N/'expected-wire.json')
  ids=extra['checked'](t,proof)
  assert not set(ids).intersection(i for key in ['language172','chain135a','chain187a','chain190a','language195','language197','language198','language199','language200','chain202a','chain203a']for r in st[key]['records']for i in r.get('executions',[]))
  assert not set(ids).intersection(i for b in read(P/'chain-v215a/failure-r3.json')['boxes']for i in b['execution_ids'])
  assert not set(ids).intersection(i for b in read(P/'chain-v215a/failure-r4.json')['boxes']for i in b['execution_ids'])
  proof['frames']=runpy.run_path(str(R/'recovery190c.py'))['frames'](t)
  proof['observations_audit_sha']=sha(R/'recovery190c.py')
  proof['recovered_declines']=sum(len(p['joint']['blocked'])for p in proof['frames'].values())
  proof['extra_diagnostic_28_observations']=proof['recovered_declines']==0
  assert all(q['reobserved_sequence']>q['seq'] for b in proof['frames'].values() for q in b['joint']['blocked'])
  proof['transfers']=[summary(load_reads(t/b,True))for b in ('box-01','box-02')]
  assert all(sha(p)==v for p,v in proof['sha256'].items())
  proof['tools']=runpy.run_path(str(R/'audit190b.py'))['evidence'](t)
  for f in (t/'tool-depth-v190.jsonl',t/'tool-depth-host.json'):proof['sha256'][str(f)]=sha(f)
  assert read(t/'tool-depth-host.json')['response']==sha(Path('scripts/bench/runtime_tool_depth_v190.py'))
  proof['extra_diagnostic_3_9ms']=all(x['original_gap_test']for x in proof['tools'])
  proof['tool_audit_sha']=sha(R/'audit190b.py')
  proof['tool_audit_reference']='v132 joint frame identity, causal send order, release and physical gates'
  path=t/'v203a-reviewed.json';put(path,proof)
  boxes=[{k:b['details'][k]for k in ('elapsed_s','final_xy_mm','execution_ids','counts','max_lift_m','held_s','settled_s','model_calls')} for b in proof['boxes']]
  rec=dict(directory=t.name,recovered_declines=proof["recovered_declines"],clean_wire=proof["extra_diagnostic_3_9ms"],clean_28=proof["extra_diagnostic_28_observations"],passed=True,pair=n,boxes=boxes,executions=ids,review_sha=sha(path),result=sha(t/'design-s4-chain.json'),wall=proof['clock']['wall'],physical=2,prefix=8,strict=2,timely=sum(x['elapsed_s']<=600 for x in boxes),transfer=proof['transfers'])
  a['records'].append(rec)
  a.update(phase='complete_reviewed' if n==5 else 'reviewed',released=True)
  st.update(status='chain203a_'+a['phase'],updated=m['now']());u['atomic'](P/'state.json',st)
  return rec
if __name__=='__main__':
 for version in ['97f','146a']:
  rows=[r for i in range(1,6)for p in (B/('D2-postcompare-chain-s4-v'+version+'-opt12-cycles-r'+str(i))).glob('box-??/feedback-window.json')for r in load_reads(p.parent)]
  print(version,summary(rows))
