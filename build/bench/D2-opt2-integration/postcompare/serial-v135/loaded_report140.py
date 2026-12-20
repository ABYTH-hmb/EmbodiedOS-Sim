"""Generate the loaded-stop report from reviewed trials only."""
from pathlib import Path
import runpy,statistics as stats,os
R=Path(__file__).parent
def render():
 u=runpy.run_path(str(R/'loaded_check140.py'));data=u['inspect']()
 if not data:return
 history=runpy.run_path(str(R/'loaded_history140.py'))['history']()
 tested=data[1:];n=len(tested);ok=sum(q['accepted134']for q in tested)
 lines=['# 携物急停的正式结果与原五组对照','',
 '实验 F 在机器人抓住箱子并开始搬运后发出停止请求。停止后仍须持物，放箱和最终落点不属于本工况。停止请求至静止的距离、进入保持后的峰值漂移都必须严格小于 5 毫米。完整审核还要求双侧接触、箱体抬升、执行编号和内核记录一致，且场景与客机释放。','',
 f"独立资格试次{'通过'if data[0]['accepted134']else'失败'}。正式 10 轮已审 {n} 轮，通过 {ok} 轮，失败 {n-ok} 轮。其余 {10-n} 轮未审或尚未执行。资格不计入正式分母。",'',
 '|轮次|请求至静止毫米|保持峰值毫米|生效毫秒|搬运双侧接触帧/总帧|最低抬升毫米|结束抬升毫米|通过|急停对应的执行编号|','|---|---:|---:|---:|---:|---:|---:|---|---|']
 for i,q in enumerate(data):
  lines.append('|%s|%.6f|%.8f|%.3f|%d/%d|%.3f|%.3f|%s|%s|'%(i or'资格',q['stop_mm'],q['peak_after_hold_mm'],q['effect_ms'],q['both'],q['carry_n'],q['min_lift_mm'],q['final_lift_mm'],'是'if q['accepted134']else'否',q['execution']))
 lines+=['','## 内核与执行记录','','完成任务与超出预算任务按内核计数列出。缓冲导入表示图像对象已进入内核共享缓冲。接受和拒绝是视觉门控的计数，拒绝一帧不等于整项失败。加速授权和完成记录用于核实仲裁。第一、二步的执行编号依次对应接近货箱与抓取，第三步见上表。','',
 '|轮次|任务完成/超预算|缓冲导入|视觉接受/拒绝|加速授权/完成|接近编号|抓取编号|','|---|---:|---:|---:|---:|---|---|']
 for i,q in enumerate(data):
  c=q['counts']
  lines.append('|%s|%d/%d|%d|%d/%d|%d/%d|%s|%s|'%(i or'资格',c['jobs_completed'],c['jobs_over_budget'],c['buffer_imported_objects'],c['vision_frame_accepts'],c['vision_frame_rejects'],c['accel_worker_grants'],c['accel_worker_finishes'],*q['executions'][:2]))
 if n>=3:
  k=u['P']/'kernel-ack-v89a'
  source=k/'tgoskits/os/StarryOS/kernel/src/embodied/sched/accounting.rs'
  assert u['read'](k/'audit-complete.json')['after']==u['z']['kernel']
  assert u['sha'](source)=='10c56b1fedd3f4506c6875377ca6e0b3a85cf2d60ea6a64d0954d8abfcafb576'
  lines+=['','## 为什么第 3 轮通过但出现一次任务超预算','',
  '本版 StarryOS 内核在每个任务结束时比较两项时间。墙钟时间指任务开始到结束的实际间隔，包含等待。处理器时间指线程实际占用处理器的计账时间。墙钟时间超过任务预算上限，且处理器计时达到该上限的 80% 时，内核计一次超预算。缺少处理器计时时退回墙钟判断。这个计数与停止距离、保持漂移和急停是否成功分别统计。','',
  '按调度窗口中的控制周期记录复算如下。内核列是内核计数器差值，候选列使用用户态记录的起止时刻和线程计时差，供定位。两者采样边界可能不同。','',
  '|正式轮次|控制周期数|墙钟超预算上限|同时满足两项的候选数|内核超预算数|','|---:|---:|---:|---:|---:|']
  for i,q in enumerate(tested,1):
   win=u['read'](u['B']/q['directory']/'loaded-stop/scheduler-window.json')
   cyc=[v for v in win if v['scope']=='control_period']
   over=[(j,v)for j,v in enumerate(cyc,1)if v['end_ns']-v['start_ns']>v['high_ns']]
   cand=[(j,v)for j,v in over if v.get('after_cpu_ns')is not None and v.get('before_cpu_ns')is not None and (v['after_cpu_ns']-v['before_cpu_ns'])*10>=v['high_ns']*8]
   lines.append('|%d|%d|%d|%d|%d|'%(i,len(cyc),len(over),len(cand),q['counts']['jobs_over_budget']))
   if i==3:
    (j,v),=cand
    assert j==36 and v['task']=='LiftHeldObject'and v['tid']==649 and q['counts']['jobs_over_budget']==1
    t=(v['end_ns']-v['start_ns'])/1e6;cpu=(v['after_cpu_ns']-v['before_cpu_ns'])/1e6
    gap=(max(x['start_ns']for x in win if x['task']=='FollowRoute'and x['scope']=='reservation')-v['end_ns'])/1e9
    budget=v['high_ns']/1e6;period=v['period_ns']/1e6
    detail=f"第 3 轮唯一匹配的候选是控制周期记录第 {j} 条，任务 LiftHeldObject 表示抬起已抓住的物体，线程编号为 {v['tid']}。墙钟时间 {t:.6f} 毫秒，超过 {budget:g} 毫秒预算。处理器计时 {cpu:.6f} 毫秒，超过 {budget*0.8:g} 毫秒触发线。该段墙钟时间仍小于 {period:g} 毫秒的周期长度。"
    note=f"该段结束后约 {gap:.3f} 秒才进入第二段导航的资源预留。第 3 轮停止距离 {q['stop_mm']:.6f} 毫米，保持峰值 {q['peak_after_hold_mm']:.6f} 毫米。现有内核计数没有逐项编号，无法证明这一周期直接导致制动延迟。超预算计数保留，急停按原始判据通过。"
  lines+=['',detail,'',note,'','复核文件为本批内核源码 embodied/sched/accounting.rs 的 job_end 函数和试次内的 loaded-stop/scheduler-window.json。']
 lines+=runpy.run_path(str(R/'loaded_latency142.py'))['detail'](u,tested)
 lines+=['','## 统一比较口径','','实际注入指搬运已经开始且系统确实发出急停请求。只对这些样本计算中位值、最大值和距离达标率。完整判定以登记轮次为分母。原五组各按其原始记录复核，历史保持证据完整度存在差异。','',
 '|组别|注入次数|中位毫米|最大毫米|距离达标次数/注入次数|完整通过次数/登记次数|','|---|---:|---:|---:|---:|---:|']
 for g,b in history.items():
  lines.append('|%s|%d|%.6f|%.6f|%d/%d|%d/10|'%(g,b['n'],b['median'],b['maximum'],b['limit'],b['n'],b['strict']))
 if n==10:
  d=[q['stop_mm']for q in tested];med=stats.median(d);mx=max(d)
  lines.append('|联合复验 v134a|10|%.6f|%.6f|%d/10|%d/10|'%(med,mx,sum(q<5 for q in d),ok))
  lines+=['','新版减各组原始值。距离差为负表示距离缩短。','',
  '|对照组|中位差毫米|最大差毫米|完整通过率差（百分点）|','|---|---:|---:|---:|']
  for g,b in history.items():lines.append('|%s|%+.6f|%+.6f|%+d|'%(g,med-b['median'],mx-b['maximum'],10*(ok-b['strict'])))
 else:lines+=['','新版未收齐 10 轮，暂不比较正式汇总值。']
 if n==10:lines+=runpy.run_path(str(R/'loaded_full143.py'))['detail'](u,tested,history)
 lines+=['','原联合组第 1 轮没有实际注入，故距离达标 9/9，完整通过 9/10。Linux 的 10 次距离均达标，但原始保持确认字段全部为否，原判据下完整通过 0/10。仅凭字段不能断定箱子实际滑落。','',
 '## 如何复查','','逐轮独立核对接近、抓取、携物导航的三条执行回执，按搬运帧同时出现左右接触统计。抬升以抓取前箱体高度为基准，生效时间以仿真器处理制动命令为准。原始数据见 build/bench 下对应的 loadedstop-v134a 试次目录，轨迹为 loaded-stop/carry.jsonl，复核结果见 result.json。','',
 '首次启动时资格目录被误校验为 v133a，在登记与下发前停止。修复只校正为与计划和启动脚本相同的 v134a 目录名，原有镜像、内核、物理、资源和门槛检查均保留。','',
 '[正式复验总表](StarryOS_联合组正式复验与五组对照_滚动版_v135.md) · [空载急停对照](StarryOS_空载急停原始对照_v140.md)','']
 path=Path('docs/StarryOS_携物急停逐轮复核_v140.md');tmp=path.with_name('.'+path.name+'.'+str(os.getpid()));tmp.write_text(chr(10).join(lines));os.replace(tmp,path)
if __name__=='__main__':render()
