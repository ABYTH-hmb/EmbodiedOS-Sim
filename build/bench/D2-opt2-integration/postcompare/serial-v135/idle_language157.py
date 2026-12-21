"""Compare audited v156a S3 idle receipts against the original five groups from immutable sources."""
from pathlib import Path
import os,csv,hashlib,io,json,math,statistics,datetime as dt,runpy
from types import SimpleNamespace
R=Path(__file__).resolve().parent.relative_to(Path.cwd())
P=R.parent;W=P.parent;B=W.parent;D=Path('docs')
read=lambda p:json.loads(Path(p).read_bytes())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
snapshot=P/'baseline-ed50f4d';orig=P/'compare_raw_v1.py'
gap=D/'Opt1+Opt2_五组完整差距表.csv'
assert sha(orig)=='21731c933867619e0a4e9fb7b43d33bcd8832b0124a296d978b3eb741d98f4e7'
assert sha(snapshot/'formal-matrix.json')=='d3c411d79a85c0e12027a4b9bf1a6b58108b2eb7a5ef7e08adc82e1525163944'
assert sha(gap)=='a56447360ef4789c0562bbdb3d9e3ea767a6c5435a7306319dc487677d5a37c9'


allbase=list(csv.DictReader(gap.open(encoding='utf-8-sig')))
base=[q for q in allbase if q['实验'] in ('A·S3单箱','B·S3双箱') and q['负载']=='idle']
assert len(base)==44
five=['Linux','Fair','Opt1','Opt2','Opt1+Opt2']
cc=SimpleNamespace(**{k:v for k,v in runpy.run_path(str(B/'D2-hwaccel-verification/cohort_coverage.py')).items()if k in ('COHORTS','reconnect_batches')})
ns=dict(Path=Path,ROOT=Path('.'),B=B,A=D/'evidence/d2-first-three',R={},read=read,N=five,
 cc=cc,M=read(snapshot/'formal-matrix.json')['formal_cells'],
 H=read(snapshot/'cohort-coverage.json')['cohorts'],mean=statistics.mean,median=statistics.median,math=math)
src=orig.read_text().splitlines()
def lines(a,b):return '\n'.join(src[a-1:b])+'\n'
exec(compile(lines(41,44)+lines(112,139)+lines(147,161)+lines(184,184)+lines(220,225)+'    for l in ("idle",):\n'+lines(227,227)+lines(257,288)+lines(352,368),str(orig)+'[idle]','exec'),ns)
raw=ns['R'];assert len(raw)==44
def obs(r):return raw[r['实验'],r['负载'],r['指标']]['obs']
for r in base:
 for g in five:
  if not r[g]:
   assert g not in obs(r)
   continue
  v,n,h,*_=obs(r)[g]
  assert abs(v-float(r[g]))<1e-6 and n==int(r[g+' 样本数']) and (''if h is None else str(h))==r[g+' 分子']

assert sum(len(v['obs'])for v in raw.values())==214
version='v156a'
specs=read(R/'language156/order.json')['runs']
assert len(specs)==10 and sha(R/'language156/order.json')==sha(W/'postcompare-language-v156a.json')
state=read(P/'state.json')['language156']
assert state['order_sha']==sha(R/'language156/order.json')
sleep=None
if 'sleep_evidence'in state:
 sleep=read(R/'audit158/exclusion.json')
 assert state['sleep_evidence']==sha(R/'audit158/exclusion.json')and not sleep['matrix_credit']
 assert sleep['original_order']==state['order_sha']and sleep['new_order']==state['sleep_order_sha']==sha(R/'language158/order.json')==sha(W/'postcompare-language-v158.json')
 new,=read(R/'language158/order.json')['runs']
 orig,=[x for x in specs if x['directory']==sleep['original']]
 assert orig['family']=='chain-idle'and orig['pair']==5 and new['directory']==orig['directory']+'-a2'==sleep['replacement']
 assert all(new[k]==v for k,v in orig.items()if k not in ('directory','registered','attempt'))
 assert new['attempt']==2 and new['clock_exclusion_of']==orig['directory']
 assert sleep['terminal_sha']==sha(B/sleep['original']/'design-formal.json')
 if 'capture_evidence'in state:
  capture=read(R/'audit159/preflight.json')
  assert sha(R/'audit159/preflight.json')==state['capture_evidence']=='fcba010c415faa58f8314d7f3ef34dd005603c7c0b94e2c71597cea7662be646'
  assert capture['directory']==new['directory'] and not capture['matrix_credit']and not capture['submitted'] and not capture['normal_scene_release_receipt']
  assert capture['old_order']==state['sleep_order_sha'] and capture['new_order']==state['capture_order_sha']==sha(R/'language159/order.json')==sha(W/'postcompare-language-v159.json')
  nxt,=read(R/'language159/order.json')['runs']
  assert nxt['directory']==orig['directory']+'-a3'==capture['replacement']
  assert nxt['attempt']==3 and nxt['clock_exclusion_of']==orig['directory']
  assert all(nxt[k]==v for k,v in new.items()if k not in ('attempt','registered','directory'))
  new=nxt
 specs[specs.index(orig)]=new
single_power=None
if 'single_evidence' in state:
 p=R/'audit161/exclusion.json';single_power=read(p)
 assert state['single_evidence']==sha(p)=='1228d9dcbbb3d83df61e25c362843bb507b57d0d6cd4ac9885c5c9ee171989f8'
 assert not single_power['matrix_credit']and single_power['original_order']==state['order_sha']
 assert single_power['new_order']==state['single_order_sha']==sha(R/'language161/order.json')==sha(W/'postcompare-language-v161.json')
 assert single_power['terminal_sha']==sha(B/single_power['original']/'design-formal.json')
 assert single_power['release_sha']==sha(B/single_power['original']/'exp_a/scene-release.json')
 assert {e['record'] for e in single_power['power_events']}=={16287,16302,16335}
 single_specs=read(R/'language161/order.json')['runs']
 assert len(single_specs)==5
 for i,retry in enumerate(single_specs,1):
  old,=[u for u in specs if u['family']=='single-idle' and u['pair']==i]
  if i==1:
   assert retry['directory']==single_power['replacement']==old['directory']+'-a2'
   assert retry['clock_exclusion_of']==old['directory']==single_power['original'] and retry['attempt']==2
   assert all(retry[k]==v for k,v in old.items() if k not in ('directory','registered','attempt'))
   specs[specs.index(old)]=retry
  else:assert retry==old
def audit(stage):
 series=[];boxes=[]
 for i,p in enumerate(sorted((R/'accepted').glob(stage+'-*.json')),1):
  c=read(p)
  assert c['stage']==stage and c['n']==i and c['verified']and c['released']
  reg,=[x for x in specs if x['reference_trial']==c['slot']]
  t=B/c['directory'];proof=t/c['proof'];q=read(proof)
  assert c['directory']==reg['directory'] and reg['family']==stage and reg['pair']==i
  assert c['digest']==sha(proof) and c['kernel']==reg['kernel']==q['kernel'] and c['seed']==reg['qualified_top_sha256']==q['seed']
  assert not q['power']['count'] and (not sleep or not set(q['executions']).intersection(sleep['executions']))
  assert not single_power or not set(q['executions']).intersection(single_power['executions'])
  assert q['stage']==stage and q['boot']['verified'] and q['terminal']==sha(t/'design-formal.json')
  assert read(t/'https-mss.json')==read(R/'audit156/first-boot.json')['mss']
  a=read(t/'formal-start.json');v=read(t/'priority-verdict.json');end=read(t/'exp_a/scene-release.json');f=read(t/'design-formal.json')
  assert end['scene_released']and end['guest_released']and end['guest_pid']==a['guest_pid']
  assert a['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3) and a['load']=='idle'
  assert v['released']and v['submitted']and f['submitted'] and q['passed']==f['passed']==v['passed']==c['results'][0][2]
  if not f['passed']:
   assert stage=='single-idle' and i in (1,2,5)
   if i==1:
    assert t.name=='D2-formal-design-single-idle-v156a-opt12-cycles-r1-a2'
    assert c['digest']=='23e0dd16f961dec00899929659e24cc492d6ad59a979a5eb3f6f48c346ac3645'
    kind,reason,ncalls='preapproval_schema','plan.suggest.PARAM_VIOLATION.tasks_note',4
   elif i==2:
    assert t.name=='D2-formal-design-single-idle-v156a-opt12-cycles-r2'
    assert c['digest']=='bb825bf76d14c3151836d61f5486020b44fa9da3748ade0b8952861f0a4120f0'
    kind,reason,ncalls='preapproval_scope','scope_change_rejected.safety_constraints',6
   else:
    assert i==5 and t.name=='D2-formal-design-single-idle-v156a-opt12-cycles-r5'
    assert c['digest']=='4796f7c4250e9fa962936f8bd294611217736d4d4776117c279d190f3561d30e'
    kind,reason,ncalls='preapproval_read','active_proposal_get_disconnected',3
   assert q['failure']==kind and q['release_sha']==sha(t/'exp_a/scene-release.json')
   j,=q['boxes'];r,=f['rounds'];p0=t/'box-01/transport/round-01'
   if i==2:assert sha(p0/'scope-change-rejected.json')==j['change_sha']
   assert not q['executions'] and not r['execution_ids']and not r['workflow']and r['completed_prefix']==0 and not r['verified']
   assert j['terminal']==r['terminal']=='error' and not any(r['counts'].values()) and not j['approved']
   assert j['reason']==reason and j['model_header_count']==ncalls
   assert q['result_sha']==sha(p0/'result.json') and j['trajectory_sha']==sha(p0/'s3-trajectory.jsonl')
   elapsed=(dt.datetime.fromisoformat(v['ended'])-dt.datetime.fromisoformat(v['started'])).total_seconds()
   raw=ns['ai_detail'](p0/'result.json','',False,None,None,None,None,None)
   assert raw['tm'] is None and raw['xy']is None
   raw['calls']=j['model_header_count']
   boxes.append(dict(stage=stage,round=i,box=1,**raw,**r['counts'],dual=0,retreat_peak_ms=None,within_600s=None,terminal='error',workflow='',ids='',review_sha=c['digest'],trajectory_sha=j['trajectory_sha'],directory=t.name,trial_wall_s=elapsed))
   series.append((False,0))
   continue
  assert f['passed'] and len(q['boxes'])==reg['boxes']==len(f['rounds']) and len(c['results'])==1
  elapsed=(dt.datetime.fromisoformat(v['ended'])-dt.datetime.fromisoformat(v['started'])).total_seconds()
  for b,(r,j) in enumerate(zip(f['rounds'],q['boxes']),1):
   folder=t/('box-%02d'%b);p0=folder/'transport/round-01';x=read(folder/'design-box.json')
   assert x['workflow']==j['workflow']==r['workflow'] and x['execution_ids']==r['execution_ids']==j['execution_ids']
   assert r['passed']and r['verified']and r['physical_success']and r['terminal']=='completed'and r['completed_prefix']==4
   assert r['live_plan_verified'] and r['model']=='deepseek-flash'and all(r['formal_checks'].values())and r['mechanisms_verified']
   assert j['clock']['rate_in_range'] and not j['clock']['requires_review'] and j['dual']>0 and j['trajectory_sha']==sha(p0/'s3-trajectory.jsonl')
   assert j['joint']['verified'] and len(j['joint']['retreat'])==4
   peak=max(x['age_ms']for x in j['joint']['retreat']);assert 0<peak<=1500
   assert r['counts']==j['counts'] and all(r['counts'][k]>0 for k in ('vision','workers','periods','allowed_gates'))
   assert len(set(j['execution_ids']))==4 and all(j['execution_ids'])
   raw=ns['ai_detail'](p0/'result.json',r['workflow'],r['verified'],r['final_xy_mm'],r['elapsed_s'],r['max_lift_m']*1000,r['held_s'],r['settled_s'])
   assert raw['calls']==r['model_calls'] and raw['calls']>0 and raw['lift']>=80 and raw['held']>=1 and raw['stable']>=1 and raw['xy']<=5
   boxes.append(dict(stage=stage,round=i,box=b,**raw,**r['counts'],dual=j['dual'],retreat_peak_ms=peak,within_600s=raw['tm']<=600,terminal=r['terminal'],workflow=r['workflow'],ids=' '.join(r['execution_ids']),review_sha=c['digest'],trajectory_sha=j['trajectory_sha'],directory=t.name,trial_wall_s=elapsed))
  series.append((q['passed'],sum(r['completed_prefix']for r in f['rounds'])))
 return boxes,series
def measure():
 out=[]
 for stage,label in [('chain-idle','B·S3双箱'),('single-idle','A·S3单箱')]:
  boxes,series=audit(stage);out.extend(boxes)
  if not series:continue
  ns.update(e=label,l='idle',info='v156a',ref='v156a',g=version,X=boxes,strict=[x[0]for x in series],levels=[x[1]for x in series],phys=[True for x in boxes],den=len(series)*2)
  if stage=='chain-idle':
   code='\n'.join(line[8:] for line in src[282:288]).replace('10-len','den-len')
  else:code='\n'.join(line[4:]for line in src[366:368])
  exec(compile(code,str(orig)+'[v156a]','exec'),ns)
 ids=[i for x in out for i in x['ids'].split()]
 passed=[x for x in out if x['accepted']]
 assert len(set(ids))==len(ids)==4*len(passed) and len({x['workflow']for x in passed})==len(passed)
 return out
def atomic(file,data):
 dest=D/file
 tmp=dest.with_name('.'+str(os.getpid())+'-'+dest.name+'.tmp')
 with tmp.open('x',encoding='utf-8')as f:f.write(data)
 tmp.replace(dest)
def sendcsv(name,items):
 o=io.StringIO()
 w=csv.DictWriter(o,fieldnames=list(items[0]),lineterminator='\n')
 w.writeheader();w.writerows(items)
 atomic(name,'﻿'+o.getvalue())

def render():
 boxes=measure()
 rows=[];glist=five+[version]
 counts=[sum(x['stage']==k for x in boxes)for k in ('chain-idle','single-idle')]
 lines=['# 原句自然语言搬运空闲工况对照','',
 f'当前仅统计已归档并核验的 v156a 记录。双箱已审 {counts[0]//2}/5 对，单箱已审 {counts[1]}/5 箱。正在运行和未启动的试次不计成功，也不提前计入失败。','',
 '双箱要求同一客机连续完成两个箱子，不能把一次重置前后的单箱成功拼成一对。对照组来自 ed50f4d，表内 Opt2 指独立启用该机制，原联合指原 Opt1+Opt2 组。Linux 供参考。初版 v136b 第一对第二箱失败，[原始分母和修复记录](StarryOS_空闲双箱首对失败与启动修复_v156.md)另列。','',
 '端到端时间从原句提交到终态，单位秒。P50 为中位数，P99 取第 99 百分位向上取整，本表小样本下等于最大值。只有严格通过的箱子参与时间和误差统计。每个时间样本对应一个箱子。原五组共 220 个对照值，214 个可以从原始文件核验，6 个缺失用横线标记。','',
 '旧三组的物理完成率用严格成功率近似。历史 Opt1 单箱求解预算为 24 秒，新版为 3 秒，Opt1 单箱不参加同预算排名。百分率差值单位为百分点。随附表列出每一组的原始分母、分子和未舍入差值。']
 if counts[0]==10:
  lines+=['','[双箱五对完成情况、逐段时间与五组对比](StarryOS_空闲双箱五对复核_v160.md) · [正式前 130 条中的九项失败及复测情况](StarryOS_九项失败逐轮说明_v160.md)']
 if counts[0]>=2:
  evidence=R/'audit157/first-pair.json'
  assert sha(evidence)=='690a144904edc1baac10ad464591834480fda0572ee4707afe3c1992a521c2da'
  sample=read(evidence)
  assert [i for x in boxes[:2]for i in x['ids'].split()]==sample['ids']
  lines+=['','## 修复后首对复核','',
   '同一客机两箱依次完成，8 个动作执行编号互异。两箱分别用时 202.656 和 193.412 秒，误差为 1.475 和 1.713 毫米。包含启动和场景回收的整轮耗时 557.943 秒，回收后 7.541 秒自动启动第 2 对。','',
   '新连接实测最大报文段为 1,200 字节，一次取样中发送队列为空。24 次请求均收到成功响应头，等待响应头的最长时间为 351.249 毫秒。第二箱已经完成上版超时的持物搬运阶段并成功释放。鉴于网络波动且每次模型调用内容可能有差异，单对通过只能说明本次跑通，尚不能断定超时已经消除。','',
   '仅看首对，两箱用时中位数为 198.034 秒，原联合组 10 个成功箱的中位数为 220.681 秒。误差中位数分别为 1.594 和 1.823 毫米。前者只有 2 个样本，完整批次表现以以下滚动表为准。']
 if sleep:
  boxes0=sleep['boxes']
  lines+=['','## 第 5 对的电源事件与补测','',
   '原试次从 08:58:46 开始准备。Windows 在 08:59:07 记录休眠事件，09:01:50 记录恢复，StarryOS 客机于 09:02:24 才开始启动。没有证据表明搬运动作本身被休眠打断。整轮审计从启动准备开始检查，因此该次不计入正式分母。原始目录和两箱观测均已保留。','',
   f'原试次两箱均实际完成，耗时 {boxes0[0]["elapsed_s"]:.3f} 和 {boxes0[1]["elapsed_s"]:.3f} 秒，落点误差 {boxes0[0]["final_xy_mm"]:.3f} 和 {boxes0[1]["final_xy_mm"]:.3f} 毫米。控制版本、门槛和资源不变，仅在新的独立场景补测第 5 对。上表及汇总只纳入完整通过电源检查并已审的正式试次。原始记录为 `serial-v135/audit158/exclusion.json`。']
 if 'capture_evidence'in state:
  lines+=['','第二次尝试（目录后缀 -a2）完成了客机预热。传感器预检只查询旧登记表，未找到这次补测，因而在采集相机图像及提交自然语言指令前退出。模型调用为零。没有正常的场景释放回执，经核查客机、专用物理服务均已退出，两个端口均可重新绑定。保留该次异常记录，不计作正式提交。','',
   '第三次尝试（目录后缀 -a3）由专用预检脚本核对本次补测登记、原试次编号、内核和轮序，继续使用原图像采集、时钟核对、物理与电源检查。额外启动不扩大正式分母。详见 `serial-v135/audit159/preflight.json`。']
 if single_power:
  lines+=['','## 单箱第一轮电源事件','',
   '首轮正式窗口内，Windows 于 09 时 48 分 20 秒记录进入休眠，09 时 50 分 19 秒记录唤醒事件。原试次终态已完成，双侧接触 3,387 帧，模型调用 11 次，4 个不同执行编号，抬升 317.134 毫米，落点误差 1.412 毫米，场景与客机已释放。程序记录的 265.003 秒受到休眠影响，不计入正式时间或成功率。原始凭据见 serial-v135/audit161/exclusion.json。','',
   '同一轮按原规格在独立目录 r1-a2 补测，完整电源检查和相机预检均保留。第 2 至 5 轮的登记未改动。只计已审核记录。']
 def display(x):return '—'if x is None else f'{x:.3f}'
 for label in ['B·S3双箱','A·S3单箱']:
  lines+=['','## '+label,'','|指标|单位|Linux|Fair|Opt1|Opt2|原联合|v156a|实测样本|','|---|---|---:|---:|---:|---:|---:|---:|---:|']
  for r in [k for k in base if k['实验']==label]:
   row=dict(id=r['行号'],scenario=label,metric=r['指标'],unit=r['单位'],direction=r['方向'])
   values=obs(r)
   for g in glist:
    v,n,h=values[g][:3] if g in values else (None,0,None)
    row[g]=v;row[g+'_n']=n;row[g+'_hits']=h
   for g in five:
    row['delta_'+g]=row[version]-row[g] if row[version]!=None and row[g]!=None else None
   rows.append(row)
   lines.append('|'+r['指标']+'|'+r['单位']+'|'+'|'.join(display(row[g])for g in glist)+'|'+str(row[version+'_n'])+'|')
 lines+=['','[44 项五组原始值、分母与差值](StarryOS_空闲自然语言五组差值_v157.csv)']
 if boxes:
  completed=[v for v in boxes if v['accepted']]
  lines+=['','## 已审执行记录','',
  '单箱第 1 轮补测在审批前失败，正式记为 0/1。模型请求有 4 次成功响应头，工具参数纠正两次后仍含未许可的 tasks_note 字段。未产生计划或动作编号，316 帧底盘静止且无接触。12.654 秒为报错耗时，未计入成功箱时间。相机预检的内核回执不计入搬运机制次数。','',
  '单箱第 2 轮初次方案的机型不匹配。原有保护流程允许一次机型修正，替代方案又变更了安全约束和其他受保护字段，因此保持未批准。6 次响应头均为成功，758 帧均无运动或接触。30.410 秒为报错耗时，未计入成功箱时间。前两轮正式通过 0/2。','',
  '单箱第 5 轮的方案提交工具已记录完成，随后查询活动方案时连接被关闭，没有收到响应。3 次模型请求已收到成功响应头，未获批准，没有执行编号，563 帧均无运动或接触。22.543 秒是报错时间，单箱最终通过 2/5。','',
  '[单箱前两轮的错误时序、审批保护与待验证改动](StarryOS_单箱审批前失败复核_v163.md)','',
  f'已审 {len(boxes)} 箱中有 {sum(x["within_600s"]for x in completed)} 箱在 600 秒内完成，累计 {sum(x["calls"]for x in boxes)} 次模型调用。已核对 {len(completed)*4} 个独立执行编号和 {4*len(completed)} 次撤离门控，最大帧龄 {max(x["retreat_peak_ms"]for x in completed):.3f} 毫秒。帧龄指使用图像进行判定时距采集的时间上界，门槛为 1,500 毫秒。','',
  '|工况|轮|箱|耗时（秒）|抬升（毫米）|落点误差（毫米）|双侧接触点|门控允许次数|模型调用|','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
  for b in boxes:
   if not b['accepted']:
    lines.append('|单箱（失败）|%d|1|—|—|—|0|0|%d|'%(b['round'],b['calls']))
    continue
   lines.append('|%s|%d|%d|%.3f|%.3f|%.3f|%d|%d|%d|'%('双箱'if b['stage']=='chain-idle'else '单箱',b['round'],b['box'],b['tm'],b['lift'],b['xy'],b['dual'],b['allowed_gates'],b['calls']))
  lines+=['','[逐箱证据索引](StarryOS_空闲自然语言逐箱_v157.csv)中的 trial_wall_s 为包含启动和审核前回收的整轮耗时。同一对中两行的该项是同一个时间，不能相加。']
  sendcsv('StarryOS_空闲自然语言逐箱_v157.csv',boxes)
 sendcsv('StarryOS_空闲自然语言五组差值_v157.csv',rows)
 atomic('StarryOS_空闲自然语言对照_v157.md','\n'.join(lines)+'\n')
if __name__=='__main__':render()
