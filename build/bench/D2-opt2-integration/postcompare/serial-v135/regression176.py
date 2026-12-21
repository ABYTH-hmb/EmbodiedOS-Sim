"""Rebuild candidate status solely from audited nonoverlapping receipts. Never emit requests or credentials."""
import runpy,json,csv,io,math,statistics,datetime as dt,os
from pathlib import Path
R=Path(__file__).resolve().parent.relative_to(Path.cwd());P=R.parent;W=P.parent;B=W.parent;D=R/'nl172';DOC=Path('docs')
m=runpy.run_path(str(R/'relay142.py'));sha=m['sha'];read=m['read'];publish=runpy.run_path(str(R/'motion167.py'))['publish']
groups=['Fair','Opt1','Opt2','Opt1+Opt2']
def audited(r,old=False):
 t=B/r['directory']
 pr=t/r['proof']if old else Path(r['review'])
 assert sha(pr)==r['digest'if old else'review_sha']
 v=read(pr);ispass=v['passed']
 if not ispass:return dict(n=r.get('index',r.get('n')),passed=False,directory=t.name)
 assert v['terminal']==sha(t/'design-formal.json') and v['boot']['verified']
 a,=read(t/'design-formal.json')['rounds'];b,=v['boxes'];eid=a['execution_ids']
 assert a['passed'] and a['live_plan_verified']and a['physical_success']and a['completed_prefix']==4 and a['terminal']=='completed'
 assert a['model']=='deepseek-flash' and a['model_calls']>0 and a['workflow']==b['workflow']
 assert eid==b['execution_ids']and len(set(eid))==4 and b['dual']>0 and b['max_lift_m']>=.08 and b['settled_s']>=1 and b['held_s']>=1
 assert b['counts']['periods']>0 and b['counts']['allowed_gates']>0 and b['counts']['workers']>0 and b['counts']['vision']>0
 trace=t/'box-01/transport/round-01'
 assert sha(trace/'s3-trajectory.jsonl')==b['trajectory_sha']
 raw=read(trace/'result.json')['s3_live_ai']
 assert abs(raw['e2e_wct_s']-a['elapsed_s'])<.001
 return dict(n=r.get('index',r.get('n')),passed=True,directory=t.name,executions=' '.join(eid),elapsed=a['elapsed_s'],first=raw['ttfm_s'],plan=raw['ttfp_s'],mm=a['final_xy_mm'],calls=a['model_calls'],tokens=a['tokens'],lift=a['max_lift_m']*1000,held=a['held_s'],stable=a['settled_s'],frames=a['trajectory_samples'],dual=b['dual'],jobs=b['counts']['periods'],gate=b['counts']['allowed_gates'],vision=b['counts']['vision'])
def metrics(x):
 good=[v for v in x if v['passed']];out={}
 if x:out[284]=(100*len(good)/len(x),len(x))
 if good:
  out[285]=(100*sum(v['elapsed']>600 for v in good)/len(good),len(good))
  for j,k in enumerate(['elapsed','first','plan','mm','calls','tokens','lift','held','stable']):
   vals=[r[k] for r in good if r[k]!=None]
   if vals:out[286+j*2]=(statistics.median(vals),len(vals));out[287+j*2]=(sorted(vals)[math.ceil(.99*len(vals))-1],len(vals))
 return out
def main():
 assert __debug__
 st=read(P/'state.json');snap=read(D/'registration.json');before=snap['original_results']
 assert all(sha(k)==v for k,v in before.items())
 for k in before:
  c=read(k);assert c['released']and c['verified']and sha(B/c['directory']/c['proof'])==c['digest']
 assert all(sha(k)==v for k,v in snap['files'].items())
 assert all(sha(k)==v['before']for k,v in read(D/'source.json').items())
 assert sha(W/'formal-matrix.json')==m['load']()['matrix']
 for key,digest in read(R/'prior.json').items():
  import hashlib
  assert hashlib.sha256(json.dumps(st[key]['records'],sort_keys=True).encode()).hexdigest()==digest
 baseline=DOC/'Opt1+Opt2_五组完整差距表.csv'
 assert sha(baseline)=='a56447360ef4789c0562bbdb3d9e3ea767a6c5435a7306319dc487677d5a37c9'
 rows=list(csv.DictReader(baseline.open(encoding='utf-8-sig')))
 orig=[audited(read(R/'accepted'/('single-idle-%03d.json'%j)),True)for j in range(1,6)]
 assert sum(v['passed']for v in orig)==2
 live=st['language172'];new=[audited(it)for it in live['records']]
 assert len(new)<=5 and [v['n'] for v in new]==list(range(1,len(new)+1))
 assert len({e for r in new if r['passed'] for e in r['executions'].split()})==4*sum(x['passed']for x in new)
 ref=metrics(orig);now=metrics(new);n=len(new);a=sum(x['passed']for x in new)
 details=[];counts=[]
 txt=['# 原生自然语言控制复验与保留条件','',
 f'更新于 {m["now"]()}。原五组取自 ed50f4d。新候选 v172c 与原复验独立登记，已审 {n}/5 轮，严格通过 {a} 轮，仍有 {5-n} 轮未审。资格和启动前失败不进正式分母。','',
 '原联合已经启用关键线程调度和预算计账，以及图像缓冲、排队、加速仲裁和视觉新鲜度检查。新候选继承原搬运盘的全部模块，语义服务只调整地图和方案工具说明。宿主客户程序对活动方案读取断连允许在原时限内再读一次，不重复发送输入、审批和动作。仍使用原句、真实 DeepSeek Flash、原审批边界、单虚拟处理器、4096 MiB 内存、3 秒求解和原安全门槛。','',
 f'原 {len(before)} 份试次回执及其关联审核文件、固定四步与两项急停台账、原始源码、正式矩阵均已复核摘要。原记录留存不等于新版本已重现成绩。新镜像 {snap["actual_image"][:16]}，原搬运盘 {snap["parent"][:16]}。','',
 '## 单箱对照','',
 'P50 是中位数，P99 是最近秩第 99 百分位，五轮时即最大值。成功率取所有正式尝试，时间和落点只取成功箱。缺测留空。Fair 是基础组，Opt1 为调度组，Opt2 为缓冲和门控等机制组。Opt1 旧单箱使用 24 秒预算，单列参考。严格目标仍取四组最佳，原复验更好时还要保住原复验值。','',
 '|指标|单位|Fair|Opt1|Opt2|原联合|原复验 v156a|候选|目标|结果|','|---|---|---:|---:|---:|---:|---:|---:|---:|---|']
 for r in rows[283:303]:
  idx=int(r['行号']);direct=r['方向']
  assert 284<=idx<=303
  vals=[float(r[g])if r[g]else None for g in groups]
  old=ref.get(idx,(None,0))[0];value,num=now.get(idx,(None,0));target=None;mark='记录'
  if direct!='记录':
   f=min if direct=='低优'else max
   target=f(v for v in vals+[old] if v!=None)
   mark='未收齐' if n<5 else ('缺测'if value==None else '达到'if f(value,target)==value else '落后')
   counts.append(mark)
  fmt=lambda v:'—'if v==None else f'{v:.4f}'.rstrip('0').rstrip('.')
  txt.append('|'+'|'.join([r['指标'],r['单位']]+[fmt(v) for v in vals+[old,value,target]]+[mark])+'|')
  details.append(dict(row=idx,metric=r['指标'],unit=r['单位'],direction=direct,**{g:v for g,v in zip(groups,vals)},v156a=old,candidate=value,denominator=num,target=target,result=mark,**{'new_minus_'+g:value-x if value!=None and x!=None else None for g,x in zip(groups+['v156a'],vals+[old])}))
 txt+=['','## 逐轮证据','', '|轮次|通过|耗时秒|落点毫米|抬升毫米|双侧接触帧|门控允许次数|控制周期|','|---|---|---:|---:|---:|---:|---:|---:|']
 for v in new:
  txt.append('|'+str(v['n'])+'|'+('是' if v['passed']else '否')+'|'+'|'.join(fmt(v.get(k))for k in ('elapsed','mm','lift','dual','gate','jobs'))+'|')
 txt+=['','## 前版对照与推广条件','',
 '独立复测必须保留原来的物理和审批判据。单箱候选不能代表下列工况。未获得新版原始凭证前，以下结果一律不计为本版通过。','',
 '|工况|保留目标|当前状态|','|---|---|---|','|空闲连续双箱|5/5 对，10 箱各不超过 600 秒，成功箱时间中位不高于 200.417 秒|待复验|','|满载连续双箱|四组最佳 4/5，历史候选 v97f 为 5/5，按 5/5 验收|待复验|','|含糊指令、抓取断线恢复|各 10/10，禁止误动作和重复执行|待复验|','|满载、空闲固定四步|各 10/10，时间和落点按旧版原精度核对|待复验|','|并发|空闲 30/30、满载保留 28/30 并追平此前 29/30|待复验|','|两种急停|均须 10/10 且两阶段位移严格小于 5 毫米|待复验|','',
 '在已有工作流通过原标准的基础上，还需逐项核验成功率、耗时、落点与安全，没有合格证据不得推广或覆盖旧版。','',
 '[各组未舍入差值](StarryOS_自然语言候选对照_v176.csv) · [旧版证据](StarryOS_联合组改动与全套复验依据_v171.md)']
 def emit(name,data):
  buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=list(dict.fromkeys(k for v in data for k in v)));w.writeheader();w.writerows(data)
  publish(name,'﻿'+buf.getvalue())
 emit('StarryOS_自然语言候选对照_v176.csv',details)
 if new:emit('StarryOS_自然语言候选实测_v176.csv',new)
 publish('StarryOS_自然语言候选与原成绩复核_v176.md','\n'.join(txt)+'\n')
 print('preserved',len(before),'independent',n,a,'metrics',len(details),'met',counts.count('达到'))
if __name__=='__main__':main()