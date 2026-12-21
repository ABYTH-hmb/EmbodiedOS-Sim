"""Final loaded-stop supplement, calculated only after all ten reviews."""
from pathlib import Path
import runpy,statistics as st,csv,io,os
R=Path(__file__).parent
def detail(u,rows,history):
 assert len(rows)==10 and all(q['formal']for q in rows)
 read=u['read'];B=u['B'];P=u['P'];X=P/'baseline-ed50f4d';Y=Path('docs/evidence/d2-first-three')
 h=read(X/'cohort-coverage.json')['cohorts'];cells=read(X/'formal-matrix.json')['formal_cells']
 by={}
 for i,name in enumerate(['Linux','Fair','Opt1','Opt2','Opt1+Opt2']):
  if i<3:
   p=Y/h[i]['formal_directory']/'exp_f/loaded-stop/result.json'
   by[name]=[(t['round'],bool(t['motion_started_before_stop']and t['clock']['request_ns']),t['stopping_distance_mm'],t['design_pass'],str(p))for t in read(p)['rounds']]
  else:
   c,=[v for v in cells if v['group']==name and v['case'].startswith('F1')and v['load']=='idle']
   by[name]=[(t['group_round'],t['injected'],t.get('request_to_settle_mm'),t['passed'],t['directory'])for t in c['trials']]
 by['联合复验 v134a']=[(r['group_round'],True,r['stop_mm'],r['accepted134'],r['directory'])for r in rows]
 buff=io.StringIO();writer=csv.writer(buff)
 writer.writerow(['组别','登记轮次','已注入','请求至静止毫米','注入后距离达标','完整通过','该组注入次数','登记次数','新版减该组中位毫米','新版减该组最大毫米','新版减该组完整通过率百分点','来源'])
 d=[q['stop_mm']for q in rows];n=st.median(d);m=max(d);a=sum(r['accepted134']for r in rows)
 total=0
 for group,entries in by.items():
  assert [r[0]for r in entries]==list(range(1,11))
  v=[x[2] for x in entries if x[1]];ok=sum(r[3]for r in entries)
  if group in history:
   assert dict(n=len(v),strict=ok,limit=sum(x<5 for x in v),median=st.median(v),maximum=max(v))==history[group]
  for j,inject,val,passed,ref in entries:
   writer.writerow([group,j,int(inject),val if inject else '',int(val<5)if inject else '',int(passed),len(v),10,n-st.median(v),m-max(v),10*(a-ok),ref]);total+=1
 assert total==60
 path=Path('docs/StarryOS_携物急停原始对照_v143.csv')
 temp=path.with_name('.'+path.name+'.'+str(os.getpid()))
 temp.write_text(chr(65279)+buff.getvalue());os.replace(temp,path)
 counts=sum(q['counts']['jobs_completed']for q in rows);extra=sum(q['counts']['jobs_over_budget']for q in rows)
 both=sum(q['both']for q in rows);frames=sum(q['carry_n']for q in rows)
 assert len(set(x for q in rows for x in q['executions']))==30
 ids=[i+1 for i,q in enumerate(rows)if q['counts']['jobs_over_budget']]
 assert ids==[3,9] and a==9 and not rows[4]['accepted134']
 window=read(B/rows[8]['directory']/'loaded-stop/scheduler-window.json')
 nav=max(q['start_ns']for q in window if q['scope']=='reservation'and q['task']=='FollowRoute')
 cyc=[q for q in window if q['scope']=='control_period']
 found=[]
 for ix,q in enumerate(cyc,1):
  wall=q['end_ns']-q['start_ns'];cpu=q['after_cpu_ns']-q['before_cpu_ns']
  if wall>q['high_ns']and 10*cpu>=8*q['high_ns']:
   assert q['task']=='LiftHeldObject' and q['tid']==636 and wall>q['period_ns']==20000000
   found.append((ix,wall/1e6,cpu/1e6,(nav-q['end_ns'])/1e9))
 assert [x[0]for x in found]==[14,15,16]and len(found)==rows[8]['counts']['jobs_over_budget']
 lines=['','## 十轮结论','',
 f"共核对 30 个不同的执行编号，搬运中 {both}/{frames} 帧保持双侧接触，最低抬升 {min(q['min_lift_mm']for q in rows):.3f} 毫米，最大保持漂移 {max(q['peak_after_hold_mm']for q in rows):.6f} 毫米。十次均实际注入，完整通过 {a}/10。第 5 轮制动超限，原始记录计入全部汇总。",'',
 f"新版距离中位数比原联合组低 {history['Opt1+Opt2']['median']-n:.6f} 毫米，比独立 Opt2 低 {history['Opt2']['median']-n:.6f} 毫米。新版最大距离比独立 Opt2 高 {m-history['Opt2']['maximum']:.6f} 毫米，也是六组中最大的一次。完整通过率与原联合组持平，低于独立 Opt2 10 个百分点。两版联合组各失败一次，原版未注入，新版实际制动距离超限。要达到安全目标，需要缩短偶发的制动指令传递延迟。",'',
 f"内核共计 {counts} 个控制任务，其中 {extra} 次超预算。第 3 轮有 1 次，第 9 轮有 3 次。第 9 轮的三个候选周期均在抬升线程 636，墙钟间隔均大于 20 毫秒的周期长度。它们结束后至少 {min(q[-1]for q in found):.3f} 秒才开始携物导航的资源预留。第 5 轮内核超预算计数为零，现有证据不能将制动超限归因于这些抬升周期。",'',
 '|第 9 轮控制周期序号|墙钟毫秒|处理器计时毫秒|至携物导航预留秒|','|---:|---:|---:|---:|']
 for val in found:lines.append('|%d|%.6f|%.6f|%.3f|'%val)
 lines+=['','[六组逐轮原值与差值](StarryOS_携物急停原始对照_v143.csv) 按舍入前数值计算。未注入的距离留空。重复显示的组间差值按组计算，轮号用于追溯。']
 return lines
