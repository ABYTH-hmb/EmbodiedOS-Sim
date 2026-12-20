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
G=next(C.parent.glob('*五组实验与优化复验全指标*数据.csv'))
groups=['Linux','Fair','Opt1','Opt2','Opt1+Opt2']
def quant(v):
 a=[float(x)for x in v if x is not None]
 return [statistics.median(a),max(a)]if a else [None,None]
def complete_from_raw(row):
 r=dict(row)
 if r.get('submitted') and any(r.get(k)is None for k in ('goal_completion','ttfm_s','spl','elapsed_s')):
  path=B/r['directory']/'result.json'
  raw=read(path)['loads'][r['load']]['rounds'][0]
  assert raw['round']==r['group_round'] and 0<=raw['gc_stage']<=4
  for key,val in [('goal_completion',raw['gc_stage']/4),('ttfm_s',raw['ttfm_s']),('spl',raw['spl']),('elapsed_s',raw['wct_s'])]:
   if r.get(key) is None:r[key]=val
 return r
def metrics(rows):
 rows=[complete_from_raw(r)for r in rows]
 assert all(r.get('goal_completion') is not None and r.get('spl')is not None for r in rows)
 pairs=[r for r in rows if r['passed']]
 submitted=[r for r in rows if r.get('submitted')]
 rate=lambda rs:100*len(rs)/len(rows)
 raw=[read(B/r['directory']/'result.json')['loads'][r['load']]['rounds'][0]for r in pairs]
 z=[rate(pairs),rate([r for r in rows if r.get('physical_pass')]),statistics.mean(r['goal_completion'] for r in rows),statistics.mean(r['spl'] for r in rows)]
 for a in [submitted,pairs]:
  for k in ('elapsed_s','ttfm_s'):z.extend(quant(r.get(k) for r in a))
 for a,k in [(pairs,'final_xy_mm'),(raw,'nav_error_mm_max'),(raw,'rms_jerk_mps3'),(pairs,'path_length_m'),(pairs,'lift_mm'),(pairs,'held_s'),(pairs,'settled_s')]:
  z.extend(quant(r[k]for r in a))
 z.append(100*sum(r['elapsed_s']>600 for r in pairs)/len(pairs) if pairs else None)
 for j in range(4):z.extend(quant(r['steps'][j]['elapsed_s'] for r in raw))
 assert len(z)==35
 return z
def compare(load):
 assert load in ('idle','S4')
 stage='fixed-'+load.lower()
 ref=[x for x in csvr(G)if x['实验']=='B·S2'and x['负载']==load]
 assert len(ref)==35
 old=next(r['trials']for r in read(W/'formal-matrix.json')['formal_cells']if r['group']=='Opt1+Opt2' and r['case']=='固定四步'and r['load']==load)
 assert len(old)==10
 historic=metrics(old)
 diff=[(r['行号'],v,r['Opt1+Opt2'])for r,v in zip(ref,historic)if not math.isclose(float(r['Opt1+Opt2']),v,rel_tol=1e-8,abs_tol=1e-9)]
 print(load,'historical differences',diff)
 assert not diff
 seal=read(C/'已锁版.json')
 acc=sorted((D/'accepted').glob(stage+'-*.json'))
 if not acc:return
 rows=[];ids=set()
 for i,p in enumerate(acc,1):
  a=read(p);assert a['slot']==p.stem==f'{stage}-{i:03}' and a['formal'] and a['released'] and a['verified']
  t=B/a['directory'];z=read(t/'fixed-result.json')
  assert z['formal'] and z['group_round']==i and z['load']==load and z['directory']==t.name
  assert read(t/'formal-start.json')['kernel']==a['kernel']==seal['kernel']
  assert read(t/'formal-start.json')['resources']==a['resources']==seal['resources']
  assert a['evidence'][str(t/'fixed-result.json')]==sha(t/'fixed-result.json')
  assert len(a['results'])==1 and a['results'][0][:2]==[24 if load=='S4' else 8,i]
  assert not ids.intersection(z['executions']);ids.update(z['executions'])
  if a['results'][0][2]:
   assert z['passed']and z['physical_pass']and z['mechanism_pass'] and len(set(z['executions']))==4
   assert read(t/'priority-verdict.json')['released'] and read(t/'v132-reviewed.json')['passed']
   if load=='S4':assert read(t/'s4-overlap.json')['verified']and read(t/'cpu-interval-audit.json')['actual_dual_kvm_vcpu']
  rows.append(dict(z,passed=a['results'][0][2]))
 n=len(rows)
 z=metrics(rows);base=metrics(old[:n])
 records=[]
 for r,u,b in zip(ref,z,base):
  g={k:r[k]for k in groups}
  records.append(dict(行号=r['行号'],负载=load,指标=r['指标'],单位=r['单位'],方向=r['方向'],**g,历史轮数=10,本版轮数=n,历史联合前同轮=b,双核v236=u,相对原联合前同轮差值=u-b if u is not None and b is not None else None))
 savecsv(D/f'固定四步-{load}-{n}轮五组对照.csv',records)
 print('official only',load,n,'strict',z[0],'physical',z[1],'elapsed',z[4],'xy',z[12],'IDs',len(ids))
if __name__=='__main__':
 for load in ('idle','S4'):compare(load)
