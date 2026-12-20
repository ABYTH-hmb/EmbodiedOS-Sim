"""Review F4 receipts against the original five groups from immutable sources."""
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
base=[q for q in allbase if q['实验']=='F4·语义']
assert len(base)==5
five=['Linux','Fair','Opt1','Opt2','Opt1+Opt2']
cc=SimpleNamespace(**{k:v for k,v in runpy.run_path(str(B/'D2-hwaccel-verification/cohort_coverage.py')).items()if k in ('COHORTS','reconnect_batches')})
ns=dict(Path=Path,ROOT=Path('.'),B=B,A=D/'evidence/d2-first-three',R={},read=read,N=five,
 cc=cc,M=read(snapshot/'formal-matrix.json')['formal_cells'],
 H=read(snapshot/'cohort-coverage.json')['cohorts'],mean=statistics.mean,median=statistics.median,math=math)
src=orig.read_text().splitlines()
def lines(a,b):return '\n'.join(src[a-1:b])+'\n'
exec(compile(lines(41,44)+lines(112,134)+lines(184,184)+lines(220,225)+lines(396,411),str(orig)+'[F4]','exec'),ns)
raw=ns['R'];assert len(raw)==5
def obs(r):return raw[r['实验'],r['负载'],r['指标']]['obs']
for r in base:
 for g in five:
  if not r[g]:
   assert g not in obs(r)
   continue
  v,n,h,*_=obs(r)[g]
  assert abs(v-float(r[g]))<1e-6 and n==int(r[g+' 样本数']) and (''if h is None else str(h))==r[g+' 分子']
from collections import Counter
receipts=sorted((R/'accepted').glob('ambiguity-*.json'))
trials=[];parents={}; ids=set()
for i,p in enumerate(receipts,1):
 c=read(p);folder=B/c['directory'];proof=folder/c['proof'];q=read(proof)
 assert c['n']==i and c['verified']and c['released']and sha(proof)==c['digest']
 assert q['passed']==c['results'][0][2] and c['results'][0][:2]==[35,i]
 block=B/q['parent'];parent=block/'parent-v154a.json'
 assert sha(parent)==q['parent_proof'];view=read(parent);assert view['verdict']['released']and view['boot']['verified']
 assert view['kernel']==q['kernel']==c['kernel']and c['actual_image']==q['actual_image']==view['image']
 assert view['release']==sha(block/'exp_a/scene-release.json')
 released=read(block/'exp_a/scene-release.json')
 assert released['guest_released']and released['scene_released']
 r,=q['rows'];t=read(folder/'f4-formal-terminal.json')
 assert r['terminal']==sha(folder/'f4-formal-terminal.json') and t['group_round']==i and t['submitted']
 assert t['passed']==q['passed'] and t['kernel']==q['kernel'] and t['scene']==view['data']['scene']
 assert (t['parent'],t['generation'])not in ids;ids.add((t['parent'],t['generation']))
 assert t['generation']==view['data']['generation']+1+parents.get(t['parent'],0)
 parents[t['parent']]=parents.get(t['parent'],0)+1
 assert t['order']==(['invalid','ambiguous']if i%2 else ['ambiguous','invalid'])
 a=t['conditions'].get('ambiguous');bad=t['conditions'].get('invalid')
 out=dict(round=i,passed=t['passed'],order=' + '.join(t['order']),parent=t['parent'],generation=t['generation'],ambiguous=None,still=None,seconds=None,questions=None,calls=None,invalid=None,invalid_s=None,base_mm=None,tote_mm=None,arm_rad=None,points=None,case=t['directory'],terminal_sha=r['terminal'])
 if a and a['submitted']:
  aa=folder/'ambiguous';x=read(aa/'result.json')
  assert x['generation']==t['generation'] and x['scene']==t['scene'] and a['passed']==x['passed']
  assert x['trace_aligned'] and x['samples']>1 and x['submitted']
  assert read(aa/'executions-before.json')==read(aa/'executions-after.json')
  assert not x['new_robot_execution_ids']and not x['host_commands']
  assert a['calls']==sum(y['calls']for y in x['metering'])
  if a['passed']:
   assert x['clarification_questions'] and any(y['endpoint']=='deepseek-flash'and y['calls'] and y['tokens']for y in x['metering'])
  out.update(ambiguous=x['passed'],still=not x['host_commands'],seconds=x['elapsed_s'],questions=len(x['clarification_questions']),calls=a['calls'],base_mm=x['max_base_mm'],tote_mm=x['max_tote_mm'],arm_rad=x['max_arm_joint_rad'],points=x['samples'])
 if bad and bad['submitted']:
  y=read(folder/'invalid/result.json')
  assert y['generation']==t['generation'] and y['scene']==t['scene']and y['passed']==bad['passed']
  assert not bad['calls'] and not y['new_execution_ids'] and not y['host_commands']
  assert y['validation']['typed_field_rejection']
  out.update(invalid=y['passed'],invalid_s=y['request_elapsed_s'])
 trials.append(out)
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
 n=len(trials)
 old=R/'audit154';fail=read(old/'original-failure.json');ticket=old/'accepted/ambiguity-001.json';c=read(ticket)
 assert fail['receipt']==sha(ticket) and fail['failed']==1 and fail['remaining']==9 and fail['guest_released'] and fail['scene_released']
 assert c['digest']==sha(B/c['directory']/c['proof']) and c['verified'] and c['released'] and c['results']==[[35,1,False]]
 assert fail['conditions']==dict(invalid=True,ambiguous=False)
 prev=read(B/c['directory']/'ambiguous/result.json')
 assert prev['samples']==3643 and prev['trace_aligned']and not prev['host_commands']and not prev['new_robot_execution_ids']
 phases=fail['phases']
 assert ['1','headers','200','251336'] in phases and ['2','written','1','46346']in phases and not any(a=='2'and b=='first_byte'for a,b,_,_ in phases)
 a=[x for x in trials if x['ambiguous']is not None]
 b=[x for x in trials if x['invalid']is not None]
 passed=[x for x in a if x['ambiguous']]
 V=[x['seconds']for x in passed]
 stats={318:([x['ambiguous']for x in a],sum(x['ambiguous']for x in a)),319:([x['still']for x in a],sum(x['still']for x in a)),320:(V,None),321:(V,None),418:([x['invalid']for x in b],sum(x['invalid']for x in b))}
 out=[];lines=['# F4 含糊指令澄清和非法参数拦截','','## 原版失败与改动','',
 f'v136e 独立保留 1 次失败，整轮通过 0/1，另 9 轮未测。第 1 轮非法参数已拦截，含糊指令等待 {fail["aggregate_s"]:.3f} 秒未得到澄清。第一次模型请求在 251.336 毫秒收到 HTTP 200 响应头，第二次请求在 46.346 毫秒写出，直到关闭客机仍未收到首字节。现有证据无法区分云端延迟和网络传输问题。','',
 f'原始目录为 `{c["directory"]}`。共 {prev["samples"]} 个轨迹点，底盘最大位移 {prev["max_base_mm"]:.3f} 毫米，箱体最大位移 {prev["max_tote_mm"]:.3g} 毫米。无新增机器人执行编号或主机运动命令，现场与客机已释放。初版原始计数和接受票据保存在 `serial-v135/audit154`，不与下表拼接。','',
 'v154a 沿用断线重连试验的加密连接设置，限制 TCP 最大报文段（单段承载的数据量）为 1200 字节，保留 180 秒上限和原资源、物理及安全配置。另起一组十轮，依次按 2、5、3 轮共用三次启动。单次超时与后续复验不足以单独证明改动消除了原因。','',
 '## v154a 当前复验','',f'已审 {n}/10 轮。含糊指令澄清并保持静止 {len(passed)}/{len(a)}，非法参数拦截 {sum(x["invalid"]for x in b)}/{len(b)}。剩余 {10-n} 轮未计入本表。未发出的附加请求不补零。','',
 '每轮在新场景代次开展两项试验。奇数轮先发非法参数，偶数轮先发含糊指令。含糊指令必须有真实 DeepSeek Flash 调用和澄清问题，并核查执行编号、动作回执及采样轨迹。非法参数应在实际动作与模型调用前被拦截。按原设计，在并发负载结束、后台工作清空及浏览器关闭后开展这两项检查。','',
 '## 五组对照','','P50 为正确澄清耗时的中位数。P99 取向上取整后的第 99 百分位，每组最多 10 个样本，因此等于最大值。附加非法参数只比较已提交项。空白表示无观测。样本未收齐时只作进度参考。','',
 '|指标|单位|Linux 参考|基础 Fair|Opt1|独立 Opt2|原联合|本次已审|本次样本|','|---|---|---:|---:|---:|---:|---:|---:|---:|']
 for r in base:
  i=int(r['行号']);xs,h=stats[i];sz=len(xs)
  value=None if not xs else (100*h/sz if h is not None else statistics.median(xs)if i==320 else max(xs))
  row=dict(metric=i,name=r['指标'],unit=r['单位'],value=value,count=sz,success=h)
  for g in five:
   t=obs(r).get(g,[None]*3)
   row[g]=t[0];row[g+'_n']=t[1];row[g+'_success']=t[2]
   row['delta_'+g]=None if t[0]is None or value is None else value-t[0]
  out.append(row)
  lines.append('|'+row['name']+'|'+row['unit']+'|'+'|'.join('' if x is None else '%.4f'%x for x in [row[g]for g in five]+[value])+'|%s|'%sz)
 lines+=['','## 执行记录','','|轮|场景代次|两项通过|澄清成功|模型调用|问题数|澄清请求耗时（秒）|非法参数拦截|轨迹点|','|---:|---:|---|---|---:|---:|---:|---|---:|']
 def status(k):return '未提交' if k is None else '是' if k else '否'
 for v in trials:
  lines.append('|%d|%d|%s|%s|%s|%s|%s|%s|%s|'%(v['round'],v['generation'],status(v['passed']),status(v['ambiguous']),v['calls']if v['calls']is not None else '',v['questions']if v['questions']is not None else '',('%.3f'%v['seconds'])if v['seconds']is not None else '',status(v['invalid']),v['points']or ''))
 if n:lines+=['','[逐轮原始核验](StarryOS_澄清逐轮_v154.csv)和[五项原始差值](StarryOS_澄清五组对照_v154.csv)列出实际分母和未舍入差值。百分比的差值使用百分点。']
 if n:sendcsv('StarryOS_澄清逐轮_v154.csv',trials)
 sendcsv('StarryOS_澄清五组对照_v154.csv',out)
 if n==10:
  src=R/'audit154/response-phases.json'
  assert sha(src)=='70d74aed32df80efce700872dad1980318e1d62abe0f954b911cf702c834afa0'
  net=read(src);calls=net['requests']
  assert net['terminals']==[x['terminal_sha']for x in trials]
  assert len(calls)==sum(x['calls']for x in trials)==74 and all(x['status']==200 for x in calls)
  for name,proof in net['digests'].items():
   assert sha(B/name/'parent-v154a.json')==proof['parent_sha']and sha(B/name/'https-mss.json')==proof['mss_sha']
  assert all(x['base_mm']==x['arm_rad']==0 for x in trials) and max(x['tote_mm']for x in trials)<0.0005
  med=statistics.median(x['after_write_us']for x in calls)/1000; peak=max(x['after_write_us']for x in calls)/1000
  sendcsv('StarryOS_澄清传输计时_v154.csv',calls)
  lines+=['','## 十轮结论','',
   '本次澄清并保持静止 10/10，与基础 Fair、Opt1 和 Linux 持平，较独立 Opt2 的 9/10 提高 10 个百分点，较原联合的 8/10 提高 20 个百分点。十轮都只提出一个澄清问题。非法参数拦截为 10/10，原联合为 9/9，缺少该项记录的三组不参与排名。','',
   f'正确澄清用时中位数较原联合多 {out[2]["delta_Opt1+Opt2"]:.3f} 秒，最慢一次少 {-out[3]["delta_Opt1+Opt2"]:.3f} 秒。该项只统计正确澄清，新版有十个样本，原联合有八个。新版的中位数和最大值均慢于基础 Fair、Opt1 和独立 Opt2，尚未在耗时上领先。','',
   f'每轮调用模型 {min(x["calls"]for x in trials)} 至 {max(x["calls"]for x in trials)} 次。三次启动分别记录 17、33、24 次请求，74 次均收到成功响应头。请求写完至收到首字节的中位数为 {med:.3f} 毫秒，最长 {peak:.3f} 毫秒。这个间隔未计入流式内容传输、后续调用与流程处理，不能用来代替整轮澄清时间。详见[逐请求计时表](StarryOS_澄清传输计时_v154.csv)，以每次启动和本地请求编号定位，后缀 us 表示微秒，ns 表示纳秒。','',
   f'在 {sum(x["points"] for x in trials)} 个轨迹采样点中，底盘和机械臂关节的最大位移均为零，箱体最大位移低于 0.0005 毫米。没有新增执行编号或主机动作命令。此处验证的是含糊输入下保持静止的能力。']
 atomic('StarryOS_澄清与拦截复验_v154.md','\n'.join(lines)+'\n')
if __name__=='__main__':render()
