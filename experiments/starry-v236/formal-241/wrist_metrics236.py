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


def main(n):
 assert 1<=n<=30
 info=runpy.run_path(str(D/'wrist_base236.py'))
 ref,base=info['baseline']()
 assert [int(q['行号'])for q in ref]==list(range(272,284))
 vv=read(D/f'腕关节-S4-{n}轮逐项核验.json')
 assert vv['kernel']==m['kernel'] and vv['resources']==m['resources']
 rr=vv['rows'];assert len(rr)==n and len({r['execution']for r in rr})==n
 hist={}
 for g,fold in zip(keyset[:3],['L0-formal','D2-fair-formal','D2-opt1-formal']):
  hist[g]=[dict(raw=x,passed=x['physical_success'])for x in read(Doc/'evidence/d2-first-three'/fold/'exp_e_single_wrist_s4/result.json')['rows'][:n]]
 for h in read(W/'formal-matrix.json')['formal_cells']:
  if h['case']=='MoveToPosture 连续定位' and h['load']=='S4'and h['group'] in keyset[3:]:hist[h['group']]=h['trials'][:n]
 hist['v236']=rr
 for k,v in hist.items():
  assert len(v)==n and all(x['raw']['round']==i and x['raw']['joint']=='left_arm_joint7' and x['raw']['requested_offset_rad']==(.03 if i%2 else -.03)for i,x in enumerate(v,1))
 def compute(v):
  a=[sum(x['raw']['physical_success']for x in v)*100/n,sum(x['passed']for x in v)*100/n]
  for key in info['keys']:
   vals=[x['raw'][key]for x in v];assert all(math.isfinite(z)for z in vals)
   a.extend([st.median(vals),sorted(vals)[math.ceil(.99*n)-1]])
  return a
 vals={g:compute(v)for g,v in hist.items()}
 if n==30:
  assert vals['v236']==info['metric'](rr)
  for g in keyset:assert vals[g]==base[g]
 excl=[];counts=collections.Counter();review=read(D/'failure-review.json')
 for j,x in enumerate(rr,1):
  sid=f'wrist-{j:03}';a=read(D/'accepted'/(sid+'.json'))
  assert a['directory']==x['directory'] and a['results']==[[32,j,x['passed']]] and a['released'] and a['verified']
  assert a['kernel']==m['kernel'] and a['resources']==m['resources']
  if a.get('host_exclusivity'):excl.append(j)
  if not x['passed']:
   assert review[sid]['execution']==x['execution'] and sha(Path(review[sid]['trace']))==review[sid]['trace_sha']
   counts.update(k for k,b in x['checks'].items() if not b)
   if not x['checks']['loads']:
    if min(x['common']['samples'].values())<4:counts['初筛']+=1
    else:counts['后续检查']+=1
  counts.update({k:x['periods'][k]for k in ['executed','late','skipped']})
  counts.update(x['delta'])
 tab=[];audit=[]
 for i,q in enumerate(ref):
  new=vals['v236'][i];entry={k:q[k]for k in ['行号','实验','负载','指标','单位','方向','可比性']}
  entry['各组样本数']=n
  for g in keyset+['v236']:entry[g]=vals[g][i]
  for g in keyset:
   if i==1 and g in keyset[:3]:
    entry['相对'+g]='不可比';continue
   change=new-vals[g][i];entry['相对'+g]='持平'if change==0 else ('领先'if(change>0)==(q['方向']=='高优')else'落后')
  tab.append(entry)
 fmt=lambda x:f'{x:.10g}'
 lines=[f'# 满载腕关节前 {n} 轮同序对照','',
 '每组取相同轮号。双核 v236 与四个单核 StarryOS 版本的对照包含了核数和版本差异，Linux 仅供参考。各自验收一行按历史表原义列值。Linux、Fair 和 Opt1 的旧汇总采用物理到位口径，该行不参与这三组与 v236 的比较。其余行保留严格判定失败试次。','',
 'P50 为中位数，P99 是采用向上取整秩次的第 99 百分位。在本表的样本数下 P99 等于最大值。百分比越高越好，时间、误差及偏移越低越好。s 为秒，ms 为毫秒，rad 为弧度。','',
 '|行号|指标|单位|Linux|Fair|Opt1|Opt2|原联合|当前双核|对原联合|','|---|---|---|---:|---:|---:|---:|---:|---:|---|']
 for r in tab:lines.append('|'+ '|'.join([r['行号'],r['指标'],r['单位']]+[fmt(r[g])for g in keyset+['v236']]+[r['相对Opt1+Opt2']])+'|')
 out=D/f'腕关节-S4-{n}轮原指标对照'
 lines+=['','## 当前组的审核记录','',
  f"物理到位 {sum(x['raw']['physical_success']for x in rr)}/{n}，严格通过 {sum(x['passed']for x in rr)}/{n}。负载不合格 {counts['loads']} 轮，含单路完整样本不足 4 条的 {counts['初筛']} 轮和后续共同窗口等检查未通过的 {counts['后续检查']} 轮。",
  '',f"实际执行 {counts['executed']} 个反馈周期，{counts['late']} 个超过 20 毫秒，另跳过 {counts['skipped']} 期。处理器计费 {counts['jobs_cpu_caliber']} 次，超过预算 {counts['jobs_over_budget']} 次。加速授予 / 完成 {counts['accel_worker_grants']} / {counts['accel_worker_finishes']}。未增长的计数不能用于证明相应机制的收益。",'',
  '宿主独占性存疑的轮号为 '+('、'.join(map(str,excl))or'无')+'。全部保留，敏感性检查单列。','',
  f'[每组对照方向及原值]({out.name}.csv) · [逐轮核验](腕关节-S4-{n}轮逐项核验.json) · [内核增量汇总]({out.name}-计数.json)']
 table(out.with_suffix('.csv'),tab)
 once(out.with_name(out.name+'-计数.json'),json.dumps(dict(rounds=n,host_check=excl,counts=counts),ensure_ascii=False,indent=2))
 once(out.with_suffix('.md'),'\n'.join(lines)+'\n')
 assert len(csvr(out.with_suffix('.csv')))==12
 print('\n'.join(lines[8:13]+lines[-7:-3]))
if __name__=='__main__':main(int(sys.argv[1]))
