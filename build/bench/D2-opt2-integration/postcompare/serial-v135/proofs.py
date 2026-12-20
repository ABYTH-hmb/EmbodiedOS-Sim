from pathlib import Path
import json,hashlib,collections,runpy,math
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135'
read=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def jsonlines(p):return [json.loads(line)for line in p.read_text().splitlines()if line.strip()]
def functions():
 # Keep the sealed per-command checks from v132a and select each box's own invocation window.
 src=(P/'s4-v132a-formal/review.py').read_text()
 def extract(name,end):return src[src.index('def '+name+'('):src.index('def '+end+'(')]
 code=extract('verify_scope112','check_observer114')+extract('streamed120','evaluate')
 code=code.replace('scheduler-during-transport.json','scheduler-window.json').replace('feedback-during-transport.json','feedback-window.json')
 code=code.replace('gate-during-transport.json','gate-window.json')
 code=code.replace("path=t/'pair-send-v120.jsonl'", "path=t.parent/'pair-send-v120.jsonl'").replace('logs=jsonlines(path)',"logs=select(t,path,True)")
 code=code.replace("rows=jsonlines(t/'joint-depth-v132.jsonl')","rows=select(t,t.parent/'joint-depth-v132.jsonl',False)").replace("sha(t/'joint-depth-v132.jsonl')","sha(t.parent/'joint-depth-v132.jsonl')")
 assert 'rows=select' in code and 'logs=select' in code
 env=dict(globals());exec(compile(code,'v132a-box-proof.py','exec'),env);return env
def select(t,path,paired):
 gates=read(t/'gate-window.json')
 refs=[g['reference']for g in gates if g.get('paired_depth')or g.get('single_staged') and g['task']in ('MoveEndEffector','LiftHeldObject')]
 assert len(refs)==len(set(refs))
 rows=[r for r in jsonlines(path)if r['command']in refs]
 assert len(rows)==(1 if paired else 14)
 return rows
def frameproof(t):
 env=functions();d={}
 for k in ('joint-depth-v132.jsonl','pair-send-v120.jsonl'):
  rows=jsonlines(t/k);assert len(rows)==(2 if 'pair-'in k else 28) and len({r['command']for r in rows})==len(rows)
  assert collections.Counter(w['command']for w in rows)==collections.Counter(w['command'] for b in (t/'box-01',t/'box-02') for w in select(b,t/k,'pair-'in k))
 for b in (t/'box-01',t/'box-02'):
  d[b.name]=dict(entry=env['verify_scope112'](b),pace=env['streamed120'](b),joint=env['joint132'](b))
  assert len(d[b.name]['joint']['retreat'])==4
 return d
def checked(t,q):
 assert q['directory']==t.name and q['submitted'] and q['physical']==2 and q['prefix']==8 and q['passed'] and all(q['checks'].values())
 assert len(q['boxes'])==2 and q['model']['requests']>=2 and q['model']['transport_errors']==0
 ids=[]
 for b in q['boxes']:
  x=b['details'];ids+=x['execution_ids'];obs=b['observables'];clk=b['clock']
  assert b['passed'] and all(b['checks'].values()) and x['physical_success'] and x['model_calls']>0
  assert not clk['requires_review'] and clk['rate_in_range'] and b['ratio']['consistent']
  assert obs['contact']>0 and obs['dual_above_80mm']>0 and obs['clear']>0
  assert all(x['counts'][k]>0 for k in ('workers','periods','vision','allowed_gates'))
  assert x['elapsed_s']>0 and math.isfinite(x['elapsed_s']) and math.isfinite(x['final_xy_mm'])
 assert len(ids)==len(set(ids))==8
 assert len(jsonlines(t/'host-command-receipts.jsonl'))==48
 return ids