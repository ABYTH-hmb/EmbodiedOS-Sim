"""Audit accepted F2 registrations and reconstruct the nine metrics from immutable sources."""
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

base=list(csv.DictReader(gap.open(encoding='utf-8-sig')))[308:317]
assert [int(r['行号'])for r in base]==list(range(309,318))
five=['Linux','Fair','Opt1','Opt2','Opt1+Opt2']
cc=SimpleNamespace(**{k:v for k,v in runpy.run_path(str(B/'D2-hwaccel-verification/cohort_coverage.py')).items()if k in ('COHORTS','reconnect_batches')})
ns=dict(ROOT=Path('.'),B=B,A=D/'evidence/d2-first-three',R={},read=read,N=five,
 cc=cc,M=read(snapshot/'formal-matrix.json')['formal_cells'],
 H=read(snapshot/'cohort-coverage.json')['cohorts'],mean=statistics.mean,median=statistics.median,math=math)
src=orig.read_text().splitlines()
def lines(a,b):return '\n'.join(src[a-1:b])+'\n'
exec(compile(lines(41,44)+lines(112,134)+lines(184,184)+lines(220,225)
 +"    l='idle'\n"+lines(380,395),str(orig)+'[F2]','exec'),ns)
raw=ns['R'];assert len(raw)==9
def obs(r):return raw[r['实验'],r['负载'],r['指标']]['obs']
for r in base:
 for g in five:
  v,n,h,*_=obs(r)[g]
  assert abs(v-float(r[g]))<1e-6 and n==int(r[g+' 样本数']) and (''if h is None else str(h))==r[g+' 分子']
a=read(P/'state.json')['pilot152']
reg=read(R/'pilot152/pilot-drop.json')['runs']
assert len(reg)==10
trials=[];seen=set()
for k,p in enumerate(sorted((R/'accepted').glob('pilot-drop-*.json')),1):
 c=read(p);row=reg[k-1];v=a['records'][k-1];t=B/row['directory'];q=read(t/c['proof'])
 assert t.name==c['directory']==v['directory'] and c['n']==v['n']==k and c['verified']and c['released']
 assert sha(t/c['proof'])==c['digest']==v['digest'] and q['verified']
 assert q['kernel']==c['kernel']==row['kernel'] and q['actual_image']==c['actual_image']==row['seed_image']
 assert q['job_sha']==sha(W/'ce-validation/jobs'/(t.name+'.json')) and q['terminal_sha']==sha(W/'ce-validation/runs'/(t.name+'.json'))
 assert q['release']==sha(t/'exp_a/scene-release.json')
 assert all(sha(t/nm)==digest for nm,digest in q['files'].items())
 r=q['result']
 assert r==read(t/'result.json') and r['injected'] and r['passed'] and all(r['checks'].values())
 assert r['model_calls']>0 and r['periods']==r['jobs']==r['cycles']>0 and r['counters']['jobs_completed']>=r['periods']
 assert len(r['executions'])==len(set(r['executions']))==4 and not seen.intersection(r['executions'])
 seen.update(r['executions'])
 assert r['grasp']==q['execution']==r['executions'][1]
 for name in ['disconnect-intent','disconnected','reconnected','grasp-observation','pilot-reconnect']:
  u=read(t/(name+'.json'));assert u['execution_id']==r['grasp'] and u['workflow_id']==r['workflow']
 assert u['same_execution_completed'] and u['before_status']=='running' and u['final_status']=='completed' and u['execution_rows']==[r['grasp']]
 assert u['previous_connection']+1==u['next_connection']==u['final_connection'] and u['duplicate_violations']==0
 box=read(t/'box-01/design-box.json')
 assert box['physical_success'] and box['terminal']=='completed' and box['execution_ids']==r['executions']
 assert r['held_s']>=1 and r['released_s']>=1 and r['max_lift_m']>=.08 and r['final_xy_mm']<=5
 gates=read(t/'box-01/gate-window.json')
 j=max(n for n,g in enumerate(gates)if g['task']=='Release'and g['allowed'])
 ret=[g for g in gates[j+1:]if g['task']=='MoveEndEffector'and g['boundary']=='motion' and g['allowed']]
 assert len(ret)==4 and len(set(g['reference']for g in ret))==4 and all(len(g['sha256'])==64 and 0<=g['age_upper_ns']<=1500000000 for g in ret)
 checkpoint=read(t/'exp_a/scene-release.json')
 assert checkpoint['guest_released'] and checkpoint['scene_released']
 out={key:r[key]for key in ('group_round','injected','passed','reconnect_s','duplicate_violations','map_error_mm','duration_s','final_xy_mm','max_lift_m','held_s','released_s','model_calls','periods','command_count','directory','workflow','grasp')}
 out.update(r['counters']);out.update({f'execution_{n}':ex for n,ex in enumerate(r['executions'],1)})
 out['retreat_peak_ms']=max(g['age_upper_ns']for g in ret)/1e6;out['proof']=c['digest']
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
 if not n:return
 assert n<=10 and all(v['passed']and v['injected'] for v in trials)
 diag=read(R/'audit152/preboot-retirement.json')
 assert not any(diag[k]for k in ('submitted','booted','scene_created','matrix_credit'))and diag['physics_released']
 extra=[]
 lines=['# Exp-F2 抓取时断线重连与原五组对照','',
 f'联合优化版 v152a 已审 {n}/10 轮，实际注入 {n} 次，原抓取执行完成 {n}/{n}，未重复执行 {n}/{n}，整箱完成 {n}/{n}。余下 {10-n} 轮未计入当前结果。'+('本批收齐。'if n==10 else '样本尚未收齐，原五组保留完整分母，暂不据此排名。'),'',
 '本实验在空闲负载下，由 DeepSeek Flash 根据原句生成搬运计划。F2 指抓取执行中故意断开 Semantic Pilot 执行端连接，随后重连。检查断线前后的工作流、抓取执行编号和物理场景代次是否相同，再查是否只执行过一次、箱体是否完成抬升、搬运、松爪和稳定放置。按原设计保留单虚拟处理器、4096 MiB 内存、KVM 硬件虚拟化、3 秒求解预算、原有物理模型与已登记的故障代理。','',
 '## 运行前失败与修复','',
 '旧启动核验器只查原五组的登记表。v136c 第 1 轮使用独立目录，旧表查不到该目录，虚拟机启动前即退出。核对启动日志、进程、端口、场景和提交记录，确认未创建场景、未提交任务、未注入断线。原始失败与待处理票据保存在 serial-v135/audit152，未抵作正式记录。新版在原登记单基础上逐项核对组别、轮次、原始输入、客机镜像、内核、调度锁和新票据，再执行原有启动检查。新试次使用独立目录。','',
 f'原口径按正式登记统计。本次审核通过的正式登记中注入 {n}/{n}。把 v136c 启动前退出也计入已知尝试时，为 {n}/{n+1}。原始表中 Fair、Opt1 包含历史补轮，独立 Opt2 有一次未成功注入，登记和已注入的分母分别列在原始对照表中。','',
 '## 实测与原五组','',
 'P50 是中位数，P99 取排序后第 99 百分位向上取整。样本不超过 10 时 P99 等于最大值。地图位置和物理位置的误差按各版检查点计算，历史采样对齐方式有差异。百分比差值使用百分点。','',
 '|指标|单位|Linux 参考|Fair 基础|Opt1|独立 Opt2|原联合|本次已审|','|---|---|---:|---:|---:|---:|---:|---:|']
 for i,r in enumerate(base,309):
  o=obs(r)
  k='reconnect_s' if i<314 else 'map_error_mm' if i<316 else 'final_xy_mm'
  vals=[v[k]for v in trials]
  val=100 if i<312 else statistics.median(vals) if i%2==0 else max(vals)
  item={k:r[k]for k in ('行号','指标','单位','方向','目标')}
  item.update(已审核样本=n,已审实测=val,分子=n if i<312 else '',计划=10)
  for g in five:
   item[g],item[g+' 样本数'],item[g+' 分子']=o[g][:3]
   item['本次减'+g]=val-o[g][0]
  extra.append(item)
  lines.append('|'+r['指标']+'|'+r['单位']+'|'+'|'.join('%.6f'%item[g]for g in five)+'|%.6f|'%val)
 lines+=['','## 逐轮核验','','|轮|重连秒|整箱秒|落点毫米|抬升毫米|保持秒|释放后稳定秒|模型调用数|内核周期|超预算数|撤离最大帧龄毫秒|','|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
 for x in trials:
  lines.append('|%d|%.3f|%.3f|%.3f|%.3f|%.3f|%.3f|%d|%d|%d|%.3f|'%(x['group_round'],x['reconnect_s'],x['duration_s'],x['final_xy_mm'],x['max_lift_m']*1000,x['held_s'],x['released_s'],x['model_calls'],x['periods'],x['jobs_over_budget'],x['retreat_peak_ms']))
 lines+=['','首轮在抓取已运行时从第 1 次连接切换到第 2 次，原执行编号为 '+trials[0]['grasp']+'。内核记录两个超预算周期。与抓取校验线程相符的两次处理器计时为 17.838 和 14.454 毫秒，超过 10 毫秒预算。视觉拒绝计数为 1，31 个动作及其他检查点均获准。单凭计数不能把这次拒绝归到某一动作。保留超预算和视觉拒绝记录。','',
 '整箱时长不含开机和归档。撤离帧龄上限为 1500 毫秒。原始明细见[逐轮执行与计数](StarryOS_断线重连逐轮核验_v152.csv)和[九项逐组差值](StarryOS_断线重连九项对照_v152.csv)。每次复核读取正式接收票据、真实调用编号、断连和重连证明、内核计数、运动与场景释放回执。']
 sendcsv('StarryOS_断线重连逐轮核验_v152.csv',trials)
 sendcsv('StarryOS_断线重连九项对照_v152.csv',extra)
 atomic('StarryOS_断线重连复验_v152.md','\n'.join(lines)+'\n')
if __name__=='__main__':render()
