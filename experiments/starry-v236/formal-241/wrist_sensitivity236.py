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

def main(n,excl):
 baseline()
 assert 9<=n<=30 and 9 in excl and all(i in range(1,n+1)for i in excl)
 groups={}
 for g,fold in zip(keyset[:3],['L0-formal','D2-fair-formal','D2-opt1-formal']):
  groups[g]=[dict(raw=x,passed=None)for x in read(Doc/'evidence/d2-first-three'/fold/'exp_e_single_wrist_s4/result.json')['rows'][:n]]
 for cell in read(W/'formal-matrix.json')['formal_cells']:
  if cell['case']=='MoveToPosture 连续定位'and cell['load']=='S4'and cell['group']in keyset[3:]:groups[cell['group']]=cell['trials'][:n]
 groups['v236']=read(D/f'腕关节-S4-{n}轮逐项核验.json')['rows']
 for i in excl:
  r=read(D/'accepted'/f'wrist-{i:03}.json')
  assert r['host_exclusivity'] and groups['v236'][i-1]['directory']==r['directory']
 labels=['物理到位率 (%)','严格通过率 (%)']+[name+' '+stat for name in ('耗时 (秒)','终点误差 (弧度)','超调 (弧度)','其他关节偏移 (弧度)','最大采样间隔 (毫秒)')for stat in ('中位','最大')]
 def values(rr):
  ret=[100*sum(x['raw']['physical_success']for x in rr)/len(rr),None if any(x['passed']is None for x in rr)else 100*sum(x['passed']for x in rr)/len(rr)]
  for k in keys:
   vals=[r['raw'].get(k) for r in rr]
   ret+=([None,None] if None in vals else [st.median(vals),max(vals)])
  return ret
 def flag(i,x,y):
  if x is None or y is None:return '不可比'
  if x==y:return '持平'
  return '领先'if (x>y)==(i<2)else '落后'
 results={};rows=[];changed=[]
 for g,rr in groups.items():
  assert len(rr)==n and all(x['raw']['round']==i for i,x in enumerate(rr,1))
  results[g]=(values(rr),values([x for x in rr if x['raw']['round']not in excl]))
  if n==30:
   orig=metric([x['raw']for x in rr],True)if g in keyset[:3]else metric(rr)
   assert all((i==1 and g in keyset[:3])or a==b for i,(a,b)in enumerate(zip(orig,results[g][0])))
 for g in keyset:
  for i,label in enumerate(labels):
   x,y=results['v236'][0][i],results['v236'][1][i];a,b=results[g][0][i],results[g][1][i]
   c,h=flag(i,x,a),flag(i,y,b)
   if c!=h:changed.append(f'- 相对 {g}，{label}由{c}变为{h}。')
   rows.append(dict(对照=g,指标=label,全量轮数=n,全量当前=x,全量对照=a,全量方向=c,敏感性轮数=n-len(excl),敏感性当前=y,敏感性对照=b,敏感性方向=h))
 tag='、'.join(str(x)for x in sorted(excl));out=D/f'腕关节-前{n}轮同去第{tag}轮'
 md=[f'# 满载腕关节前 {n} 轮敏感性检查','',f'各组同时排除第 {tag} 轮，只检查结果是否受宿主独占性存疑的试次影响。正式统计保留全部 {n} 轮和各自失败，排除后每组 {n-len(excl)} 轮。前三组只有物理到位率可按此口径核实，严格通过率留空。','',
 '|组别|全量耗时中位（秒）|排除后耗时中位（秒）|全量严格通过率|排除后严格通过率|','|---|---:|---:|---:|---:|']
 pct=lambda v:'不可比' if v is None else f'{v:.2f}%'
 for g in keyset+['v236']:
  u,w=results[g];md.append(f'|{g}|{u[2]:.3f}|{w[2]:.3f}|{pct(u[1])}|{pct(w[1])}|')
 md+=['',f'与各对照的比较方向发生变化的共 {len(changed)} 项。方向以原始数值判定，微小差值不代表有实际意义。',*changed,'',f'[全部同口径计算]({out.name}.csv)。数据来自历史五组原始腕关节记录和当前正式逐轮核验，轮次与执行号见同轮物理对照。']
 table(out.with_suffix('.csv'),rows);once(out.with_suffix('.md'),'\n'.join(md)+'\n');print('\n'.join(md[6:15]))
if __name__=='__main__':main(int(sys.argv[1]),set(map(int,sys.argv[2:])))
