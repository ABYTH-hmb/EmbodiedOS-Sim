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

def main(n):
 baseline()
 assert 1<=n<=30
 series={}
 for g,fold in zip(keyset[:3],['L0-formal','D2-fair-formal','D2-opt1-formal']):
  series[g]=read(Doc/'evidence/d2-first-three'/fold/'exp_e_single_wrist_s4/result.json')['rows'][:n]
 for c in read(W/'formal-matrix.json')['formal_cells']:
  if c['case']=='MoveToPosture 连续定位'and c['load']=='S4'and c['group']in keyset[3:]:series[c['group']]=[x['raw']for x in c['trials'][:n]]
 series['v236']=[x['raw'] for x in read(D/f'腕关节-S4-{n}轮逐项核验.json')['rows']]
 assert len(series)==6
 md=[f'# 满载腕关节前 {n} 轮物理对照','',
 '按每组正式轮次取相同序号，正负 0.03 弧度交替回位。覆盖全部这些轮次，严格负载失败也保留。表中五列连续量均为中位数且越小越好。终点误差为绝对值，mrad 指毫弧度，1 毫弧度为 0.001 弧度。末列先取各轮物理轨迹的最长相邻采样间隔，再取组内中位数。','',
 '|组别|物理到位|耗时（秒）|终点误差（mrad）|超调（mrad）|其他关节最大偏移（mrad）|最长采样间隔（毫秒）|',
 '|---|---:|---:|---:|---:|---:|---:|']
 raw=[]
 for g in keyset+['v236']:
  rows=series[g];assert len(rows)==n
  for i,x in enumerate(rows,1):
   assert x['round']==i and x['joint']=='left_arm_joint7' and x['requested_offset_rad']==(.03 if i%2 else -.03)
   raw.append(dict(group=g,**{k:x[k] for k in ['round','debug_id','physical_success','requested_offset_rad']+keys}))
  vs=[]
  for k in keys:
   if any(x[k]is None for x in rows):vs.append("缺测")
   else:vs.append(f"{st.median(x[k]for x in rows)*(1000 if k.endswith('_rad')else 1):.6f}")
  md.append(f"|{g}|{sum(r['physical_success']for r in rows)}/{n}|"+'|'.join(vs)+'|')
 assert len({r['debug_id']for r in raw})==len(raw)
 out=D/f'腕关节-前{n}轮物理对照'
 md+=['','Linux 为参考，Fair、Opt1、Opt2 与原联合 Opt1+Opt2 为历史 StarryOS 组，v236 为本次双核组。前三组历史汇总的通过列按物理回位统计，未按当前四路共同窗口逐轮审核。物理成功不能当作各组严格满载通过。版本与核数也不同。','',f'[逐轮原始单位与执行号]({out.name}.csv)。历史来源为 docs/evidence/d2-first-three 各组 exp_e_single_wrist_s4/result.json 和正式矩阵 formal-matrix.json。当前来源为腕关节-S4-{n}轮逐项核验.json。']
 table(out.with_suffix('.csv'),raw);once(out.with_suffix('.md'),'\n'.join(md)+'\n')
 print('\n'.join(md[6:12]))
if __name__=='__main__':main(int(sys.argv[1]))