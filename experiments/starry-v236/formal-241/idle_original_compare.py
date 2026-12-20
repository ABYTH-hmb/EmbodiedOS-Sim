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


D=C/'formal-241'
s=read(P/'state.json')
Hist=next(C.parent.glob('*五组实验与优化复验全指标*数据.csv'))
hist={int(x['行号']):x for x in csvr(Hist)}
seal=read(C/'已锁版.json');old=read(P/'baseline-ed50f4d/manifest.json')
def idle():
 records=s['language210']['records'];assert len(records)==5
 rows=[];ids=set();summary=collections.Counter()
 for n,r in enumerate(records,1):
  ticket=read(D/'accepted'/('chain-idle-%03d.json'%n));t=B/r['directory']
  assert ticket['directory']==t.name and ticket['verified']and ticket['released']and ticket['kernel']==seal['kernel']
  assert ticket['results']==[[9,n,True]]and r['passed']and len(r['boxes'])==2 and len(r['executions'])==8
  assert not ids.intersection(r['executions']);ids.update(r['executions'])
  assert read(t/'formal-start.json')['resources']==seal['resources']
  for j,b in enumerate(r['boxes'],1):
   box=t/('box-%02d'%j);run=box/'transport/round-01';v=read(run/'result.json')['s3_live_ai']
   assert v['status']=='completed'and v['model']=='deepseek-flash'and v['metering']['calls']==b['model_calls']>0
   assert b['dual']>0 and b['max_lift_m']>=.08 and b['held_s']>=1 and b['settled_s']>=1 and b['final_xy_mm']<=5
   before=read(box/'before.json')['counters'];after=read(box/'after.json')
   for k in before:
    if k.startswith(('sc_pf_','smp_ai_','smp_sensor_')):summary[k]+=after[k]-before[k]
   g=read(box/'gate-window.json');assert all(e['age_upper_ns']<=1500000000 for e in g if e['allowed'])
   summary['motion_gate_rejected']+=sum(not e['allowed']for e in g)
   rows.append([b['elapsed_s'],v['ttfm_s'],v['ttfp_s'],b['final_xy_mm'],b['model_calls'],v['metering']['total_tokens'],1000*b['max_lift_m'],b['held_s'],b['settled_s']])
 assert len(ids)==40 and len(rows)==10
 assert summary['smp_sensor_failures']==summary['smp_ai_failed']==summary['sc_pf_errors']==0
 assert summary['smp_sensor_relocated']==summary['smp_sensor_restored']and summary['smp_ai_moved']==summary['smp_ai_restored']
 return [100,100,100,100,8,100*sum(x[0]>600 for x in rows)/len(rows)]+[f(x)for x in zip(*rows)for f in (statistics.median,max)],dict(summary)
def main():
 result,counts=idle()
 print('original',old['commit'][:12])
 print('counter',[(k,v)for k,v in counts.items()if k in ['sc_pf_large','sc_pf_pages','smp_ai_moved','smp_sensor_relocated','smp_sensor_frames','smp_sensor_primary','motion_gate_rejected','sc_pf_errors','sc_pf_throttles']])
 rows=[]
 for i,v in enumerate(result,105):
  h=hist[i];base=float(h['Opt1+Opt2'])
  rows.append({'行号':i,'指标':h['指标'],'单位':h['单位'],'历史原联合':base,'v236正式':v,'变化':v-base})
  if i<121:print(i,h['指标'],round(base,3),round(v,3))
 savecsv(D/'正式空载双箱原联合对照.csv',rows)
 for name in ['空载','携物']:
  x=csvr(D/(name+'时序-10.csv'));q=[float(a['stop_mm'])for a in x if a['stop_mm']]
  print(name,len(q),statistics.median(q),max(q),sum(v<5 for v in q))
if __name__=='__main__':main()
