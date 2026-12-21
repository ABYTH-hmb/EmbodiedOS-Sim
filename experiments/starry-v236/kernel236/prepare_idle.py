from pathlib import Path
import os,sys,runpy,time,json,csv,hashlib,collections,math,statistics,datetime as dt
C=Path(__file__).resolve().parent.parent;B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';Q=W/'ce-validation';S=Path('scripts/bench');Doc=Path('docs');K=P/'kernel-ack-v89a';A=K/'tgoskits'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
def csvr(f):
 with f.open(encoding='utf-8-sig')as h:return list(csv.DictReader(h))
def savecsv(f,rows):
 with f.open("w",encoding="utf-8-sig",newline='')as fp:
  writer=csv.DictWriter(fp,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def save(f,obj):
 tmp=f.with_suffix(f.suffix+'.new');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2));tmp.replace(f)
def now():return dt.datetime.now().astimezone().isoformat(timespec='seconds')

d=C/'kernel200';o=C/'kernel236'
def put(name,x):
 p=o/name;compile(x,str(p),'exec')
 if p.exists():assert p.read_text()==x
 else:
  with p.open('x')as f:f.write(x)
def src(name):return (d/name).read_text()
smoke=src('smoke200.py')
for a in ['kernel200','nl200','mc200-','boot-200-']:smoke=smoke.replace(a,a.replace('200','236'))
put('smoke236.py',smoke)
stage=src('stage200.py').replace('200','236').replace("'language199']", "'language199','language200','chain202a','chain203a']")
assert "language200','chain202a','chain203a'" in stage
put('stage236.py',stage)
put('trial236.py',src('trial200.py').replace('200','236'))
comp=src('compare.py').replace("C/'kernel200'","C/'kernel236'").replace("R/'nl200'","R/'nl236'").replace('172,195,200','172,195,200,236').replace('v!=200','v!=236').replace('v=tab[200]','v=tab[236]').replace("if k.startswith('smp_sensor_')","if k.startswith(('smp_sensor_','smp_ai_','sc_pf_'))").replace(' return out',""" if v==236:
  assert delta['sc_pf_errors']==0
  assert delta['smp_ai_failed']==0 and delta['smp_ai_eligible']>0
  assert delta['smp_ai_moved']==delta['smp_ai_restored'] and delta['smp_ai_moved']+delta['smp_ai_local']==delta['smp_ai_eligible']
 return out""")
put('compare.py',comp)
pipe=src('pipeline.py')
pipe=pipe[:pipe.index('def main():')]+"""def main():
 assert not stop()
 note('waiting_for_parallel')
 while True:
  assert not stop()
  item=read(C/'parallel-237/watch.json')
  if item['phase']=='reviewed' and not m['alive'](item['pid'],item['ticks']):break
  assert item['phase'] not in ('review_required','miss_retained') and m['alive'](item['pid'],item['ticks'])
  time.sleep(5)
 clear()
 s=read(P/'state.json')
 for n,e in zip((236,237),s['parallel98']['history'][-2:]):
  d=C/('parallel-%d'%n)
  a=read(d/'accepted.json');res=read(d/'result.json')
  assert e['tag']=='v%dq'%n and a['review']==e and e['kernel']==read(H/'seal.json')['kernel']
  assert e['seed']==read(Q/'parallel-v106a/joint/seal.json')['top_sha256']
  assert sha(e['summary'])==e['summary_sha'] and res['released'] and res['max_base']==0
  assert len(a['results'])==16 and all(x[2]for x in a['results'])
  assert e['idle']==e['s4']==8 and res['metrics']['smp_ai_eligible']>0 and res['metrics']['smp_ai_failed']==0
  assert res['metrics']['smp_sensor_frames']==res['metrics']['smp_sensor_primary']==16
  t=B/e['directory']
  x=read(t/'counters-after.json');y=read(t/'counters-before.json')
  assert x['sc_pf_large']>y['sc_pf_large'] and x['sc_pf_continued']>y['sc_pf_continued'] and x['sc_pf_maps']>y['sc_pf_maps'] and x['sc_pf_pages']>y['sc_pf_pages'] and x['sc_pf_errors']==y['sc_pf_errors']
  step(d/'analyze.py')
 assert s['parallel98']['phase']=='reviewed'
"""+pipe[pipe.index(" k=read(H/'seal.json')"):]
pipe=pipe.replace('200','236').replace(';step(O/\'report.py\',n)','').replace("dt.datetime(2026,12,20,16,30)","dt.datetime(2026,12,20,10)")
put('pipeline.py',pipe)
print('prepared smoke, stage, trial, comparison and serial controller')
