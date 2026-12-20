"""Cross-check reviewed motion receipts and pair by original trial. No simulation."""
from pathlib import Path
import csv,io,json,hashlib,os,statistics,datetime as dt
R=Path(__file__).resolve().parent.relative_to(Path.cwd());W=R.parent.parent;B=W.parent;F=R/'typed166';Q=W/'ce-validation'
read=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def publish(name,body):
 p=Path('docs')/name;tmp=p.with_name('.'+p.name+'.'+str(os.getpid()))
 with tmp.open('x')as f:f.write(body)
 tmp.replace(p)
def extract(t):
 q=read(t/'measurement.json');a=read(t/'motion-identifiers.json');p=q['periods'];s=q['metric']
 loop,=[k for k in read(t/'motion-after.json')['streams']['feedback'] if k.get('loop')=='navigation_feedback']
 points=loop['samples']
 assert len(points)==p['samples']==p['jobs']==q['counter_delta']['jobs_completed']
 assert p['over_20ms']==sum(y['finish_ns']-y['release_ns']>20000000 for y in points)
 assert p['skipped']==sum(y.get('skipped',0)for y in points)
 assert q['clock']['rate_in_range']and not q['clock']['requires_review'] and q['passed']and all(q['checks'].values())
 slow=max(points,key=lambda y:y['finish_ns']-y['release_ns'])
 dur=(slow['finish_ns']-slow['release_ns'])/1e6
 assert abs(dur-p['max_response_ms'])<1e-6
 io={v['kind']:(v['finish_ns']-v['start_ns'])/1e6 for v in slow['io']}
 assert set(io)=={'command','persist'}
 e=dict(seconds=s['t_local_s']if q['design']=='A'else s['total_s'],first_move_s=s['ttfm_s'],endpoint_mm=q['endpoint_mm'],cycles=len(points),over20=p['over_20ms'],skipped=p['skipped'],max_ms=dur,command_ms=io['command'],persist_ms=io['persist'],io_cpu_ms=sum(v['cpu_ns']for v in slow['io'])/1e6,foreground=0,background=0,trajectory_n=q['clock']['samples'],trajectory_hz=q['clock']['actual_hz'],accepted_frames=q['counter_delta']['vision_frame_accepts'])
 if q['load']=='S4':
  pressure=read(t/'pressure-check.json')
  assert pressure['verified']and all(pressure['checks'].values())
  e.update(foreground=pressure['foreground_jobs'],background=pressure['background_jobs'])
 else:e.update(foreground=None,background=None)
 assert a['execution_status']=='completed'
 return e,a['execution_id']
def main():
 assert __debug__
 reg=read(F/'motion.json')['runs'];rows=[]
 files=sorted((R/'accepted').glob('motion-*.json'))
 for i,tkt in enumerate(files,1):
  c=read(tkt);t=B/c['directory'];spec=reg[i-1];pr=t/c['proof'];v=read(pr)
  assert c['n']==i and c['slot']==spec['reference_trial']and t.name==spec['directory']and c['verified']and c['released']and sha(pr)==c['digest']
  assert v['verified'] and v['boot']['verified']and c['actual_image']==v['actual_image']==spec['seed_image']
  assert c['results']==[[v['case'],v['round'],True]] and v['passed']
  assert sha(t/'measurement.json')==v['files']['measurement.json']
  a,x=extract(t);b,y=extract(B/c['slot'])
  assert v['execution']==x and x!=y
  rows.append(dict(trial=i,case=v['case'],design=spec['design'],load=spec['load'],group_round=spec['group_round'],directory=t.name,reference=c['slot'],execution=x,reference_execution=y,proof=c['digest'],**a,**{'ref_'+k:z for k,z in b.items()},**{'delta_'+k:q-b[k]for k,q in a.items()if q is not None and b[k]is not None}))
 assert len(set(d['execution']for d in rows))==len(rows)>0
 first=rows[0]
 assert first['execution']=='rex-bd435ab1-45c2-4e79-a3eb-e0e7378893bc'
 txt=['# 导航和底盘控制正式复验','',
 f'按原联合组的工况、负载与轮序逐一配对。已核验 {len(rows)}/40 轮。A 为单独导航，E 为导航与末端动作的组合。S4 为同时叠加处理器压力、图像缓冲压力、后台规划和浏览器场景传输的满载，idle 为空闲。计时只含任务本身。','',
 '|实验|负载|已审|耗时中位秒|原联合对应轮中位秒|首动中位秒|终点误差中位毫米|超 20 毫秒周期 / 已测周期|跳过周期|',
 '|---|---|---:|---:|---:|---:|---:|---:|---:|']
 for key in [('A','S4'),('A','idle'),('E','S4'),('E','idle')]:
  q=[a for a in rows if (a['design'],a['load'])==key]
  if not q:continue
  md=lambda k:statistics.median(a[k]for a in q)
  txt.append(f'|{key[0]}|{key[1]}|{len(q)}/10|{md("seconds"):.3f}|{md("ref_seconds"):.3f}|{md("first_move_s"):.3f}|{md("endpoint_mm"):.6f}|{sum(a["over20"]for a in q)}/{sum(a["cycles"]for a in q)}|{sum(a["skipped"]for a in q)}|')
 txt+=['','## 满载导航首轮','',
 '原入口把优化组的新登记与历史登记逐字段比较，导致尚未下发运动就被拒绝。原件保留在 serial-v135/audit166，不计为完成或物理失败。独立版 v166a 对照原登记核验不变量，再按当前登记核验实际内核、镜像、计时脚本和试次名。资源仍为单虚拟处理器、4096 MiB 内存、硬件虚拟化和 3 秒求解预算。','',
 '首轮实际测量结束后，审核器将登记表里的 clock 脚本路径误当作轨迹中的同名统计字段。已分开验证计时脚本摘要与原始轨迹重算结果，并核对其余登记字段。原始审核错误和派发记录保留在 audit167。使用同一份原始证据补审，没有再次移动机器人。','',
 f'首轮执行编号为 {first["execution"]}。任务耗时 {first["seconds"]:.3f} 秒，原联合组同轮 {first["ref_seconds"]:.3f} 秒，多用 {first["delta_seconds"]:.3f} 秒。其中首动前多用 {first["delta_first_move_s"]:.3f} 秒。轨迹 {first["trajectory_n"]} 个采样点，实测每秒 {first["trajectory_hz"]:.3f} 个。终点误差是底盘相对导航目标的距离，不能作为箱体落点。四种干扰均核验通过。前台与后台分别记录 {first["foreground"]} 和 {first["background"]} 个加速任务。','',
 '首轮完成导航且证据完整，但实测 5 个控制周期全部超过 20 毫秒，另跳过 181 个周期。最长响应 1196.748 毫秒，其中命令交互 874.162 毫秒，持久化 301.936 毫秒。这两段合计占用处理器约 30 毫秒。原联合对应轮也有 7/7 个周期超时，跳过 150 个周期。交互和持久化时段包含等待，不能据此把全部耗时归因于网络或存储。跳过的周期单列，不当成实测周期。本轮任务通过不代表控制时延达标。','',
 '[逐轮执行编号、原联合值与未舍入差值](StarryOS_导航与控制逐轮对照_v167.csv) · [五组逐工况比较](StarryOS_联合组逐工况五组差值_v135.md)']
 buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 publish('StarryOS_导航与控制逐轮对照_v167.csv','﻿'+buf.getvalue());publish('StarryOS_导航和控制复核_v167.md','\n'.join(txt)+'\n')
 print('verified',len(rows),'latest',rows[-1]['seconds'],rows[-1]['over20'],rows[-1]['cycles'],rows[-1]['endpoint_mm'])
if __name__=='__main__':main()