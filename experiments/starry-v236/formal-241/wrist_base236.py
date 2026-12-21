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

import io
D=C/'formal-241';m=read(C/'已锁版.json');keyset=['Linux','Fair','Opt1','Opt2','Opt1+Opt2'];series=[318,319,320,321,418]
def once(p,value):
 if p.exists():assert p.read_text()==value
 else:
  with p.open('x')as h:h.write(value)
def table(p,rows):
 b=io.StringIO();w=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator=chr(10));w.writeheader();w.writerows(rows)
 once(p,chr(0xfeff)+b.getvalue())
import statistics as st

keys=['elapsed_s','endpoint_absolute_error_rad','overshoot_rad','other_joint_max_abs_rad','worst_sample_interval_ms']
def metric(rows,legacy=False):
 assert len(rows)==30
 raw=rows if legacy else [x['raw']for x in rows]
 m=[sum(x['physical_success'] for x in raw)*100/30,sum(x['physical_success' if legacy else 'passed']for x in rows)*100/30]
 for k in keys:
  vals=[x[k]for x in raw if x.get(k)is not None]
  m.extend([st.median(vals),max(vals)]if vals else [None,None])
 return m
def baseline():
 ref=[x for x in csvr(Doc/'Opt1+Opt2_五组完整差距表.csv')if x['实验']=='E·腕部'and x['负载']=='S4']
 assert len(ref)==12
 data={}
 for g,fold in zip(keyset[:3],['L0-formal','D2-fair-formal','D2-opt1-formal']):
  rr=read(Doc/'evidence/d2-first-three'/fold/'exp_e_single_wrist_s4/result.json')['rows']
  data[g]=metric(rr,True)
 cells=read(W/'formal-matrix.json')['formal_cells']
 for g in keyset[3:]:
  rr,=[x['trials']for x in cells if x['case']=='MoveToPosture 连续定位'and x['group']==g and x['load']=='S4']
  data[g]=metric(rr)
 for g,vals in data.items():
  for v,q in zip(vals,ref):
   assert (v is None and not q[g])or(v is not None and math.isclose(v,float(q[g]),rel_tol=1e-8,abs_tol=1e-10)),(g,q['行号'],v,q[g])
 return ref,data
