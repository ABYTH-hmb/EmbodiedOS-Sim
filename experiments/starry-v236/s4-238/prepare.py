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


D=C/'s4-238';base=C/'s4-202'
def one(t,a,b):
 assert t.count(a)==1,a[:45]
 return t.replace(a,b)
for stage in ['stage','run']:
 t=(base/(stage+'202.py')).read_text().replace('202','238').replace('200','236')
 if stage=='stage':
  t=one(t,"'language199','language236','chain238a'","'language199','language200','chain202a','chain203a','language236','chain238a'")
  t=one(t,"  done=st['language236'];", """  assert st['chain203a']['phase']=='complete_reviewed' and len(st['chain203a']['records'])==5
  assert st['chain202a']['phase']=='complete_reviewed' and len(st['chain202a']['records'])==5
  assert read(C/'kernel236/pipeline.json')['phase']=='qualification_review'
  assert read(C/'kernel236/handoff.json')['phase']=='language_review'
  assert all(read(C/('parallel-%s'%n)/'watch.json')['phase']=='reviewed'for n in [236,237])
  done=st['language236'];""")
 else:
  t=one(t,"if k.startswith('smp_sensor_')","if k.startswith(('smp_sensor_','smp_ai_','sc_pf_'))")
  t=one(t,"  assert delta['smp_sensor_eligible']","""  assert delta['smp_ai_failed']==0 and delta['smp_ai_eligible']>0
  assert delta['smp_ai_moved']==delta['smp_ai_restored'] and delta['smp_ai_moved']+delta['smp_ai_local']==delta['smp_ai_eligible']
  assert delta['sc_pf_errors']==0 and delta['sc_pf_pages']<=15*delta['sc_pf_maps']
  assert delta['smp_sensor_eligible']""")
  t=one(t,"    if (O/'PAUSE').exists()", "    if dt.datetime.now()>=dt.datetime(2026,12,20,10) or (O/'PAUSE').exists()")
 p=D/(stage+'238.py')
 compile(t,str(p),'exec')
 if p.exists():assert p.read_text()==t
 else:p.write_text(t)
 print(stage,len(t))
