"""Only post-run evidence. Leaves original qualification, failed measurements and registration untouched."""
from pathlib import Path
import runpy,statistics,csv
def render(h):
 m=h['m'];read=m['read'];sha=m['sha'];out=h['out'];st=h['st'];R=m['R'];B=m['B'];P=m['P'];H=P/'stop-v133b'
 data=st.get('stop133',{}).get('records',[])
 if not data or 'v133b-'not in data[0]['directory']:return
 items=[];seen=set();rows=[];md=statistics.median
 for n,r in enumerate(data):
  if n and not r['accepted133'] and r['passed']:continue
  t=B/r['directory'];q=read(t/'result.json')
  assert sha(t/'result.json')==r['sha256']and q['passed']==r['passed']and q['formal']==bool(n)
  assert sha(H/('confirmed-%02d.json'%n))==r['review133']
  assert q['execution']==r['execution']and q['execution']not in seen
  seen.add(q['execution']);trace=read(H/(t.name+'-trace.json'))
  assert trace['execution']==q['execution']and trace['release']
  sub=read(t/'empty-stop/stop-trace-window.json');a={v['Part']:v['At']for v in sub}
  tr=[a[k][field]for k,field in [('runner','entry'),('afForward','enter'),('afForward','socketReady'),('motionWorker','received'),('motionWorker','wake'),('execution','entry'),('execution','lock'),('execution','sdk')]]
  gaps=[(y-x)/1e6 for x,y in zip(tr,tr[1:])]
  curr=dict(r=r,ex=q['execution'],stop=r['stop_mm'],hold=r['hold_mm'],n=n,ack=q['ack_ms'],effect=q['request_to_effect_ms'],arrival=q['request_to_hold_ms'],start=(tr[3]-tr[0])/1e6,lock=gaps[5],gaps=gaps,passed=r['accepted133'],release=trace['release'],cmd=q['commands']['stop'][0],grants=q['counters']['accel_worker_grants'],finishes=q['counters']['accel_worker_finishes'],imports=q['counters']['buffer_imported_objects'],valid=q['counters']['vision_frame_accepts'])
  assert q['hold']and q['status']in ('stopped','interrupted')and q['checks']['settled']and q['invalid_http']==422
  assert curr['passed']==bool(curr['stop']<5 and curr['hold']<5 and r['policy_ok']and r['schedule_ok']and r['paired']and q['passed'])
  items.append(curr)
 formal=[v for v in items if v['n']];ns=sum(x['passed']for x in formal)
 lines=['# 空载急停逐轮复核和失败归因','',f"北京时间 {h['now']:%Y-%m-%d %H:%M:%S}。联合优化组 v133b 正式 10 轮中已审 {len(formal)} 轮，通过 {ns} 轮，失败 {len(formal)-ns} 轮，待审或未测 {10-len(formal)} 轮。资格独立记录。",'',
 '请求至静止距离与保持阶段最大漂移都必须严格小于 5 毫米。实际停止但超过限制仍判失败。下表时间单位为毫秒。回执指客户端收到答复，生效指仿真器处理停止，保持指轨迹首次记录进入保持状态，三者不能相互代替。','',
 '|轮次|请求至静止毫米|保持峰值毫米|回执|生效|保持|通过|执行编号|','|---|---:|---:|---:|---:|---:|---|---|']
 for v in items:
  lines.append('|%s|%.6f|%.8f|%.3f|%.3f|%.3f|%s|%s|'%(v['n']or'资格',v['stop'],v['hold'],v['ack'],v['effect'],v['arrival'],'是'if v['passed']else'否',v['ex']))
 lines+=['','## 时间花在什么地方','','以同一台客机内的时钟计算，单位为毫秒。第一段从执行端发起请求到能力工作线程收到任务，包含转发、通信与调度。第二段从工作线程收到到唤醒。第三段从进入执行记录处理到取得锁，包含可能的线程调度等待。这些区间只覆盖部分耗时。','',
 '|正式轮次|发起至收到|其中，发起至转发入口|其中，套接字就绪至收到|收到至唤醒|进入至取得锁|加速授权/完成|缓冲导入|视觉接受|','|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
 for v in formal:
  g=v['gaps'];lines.append('|%d|%.3f|%.3f|%.3f|%.3f|%.3f|%d/%d|%d|%d|'%(v['n'],v['start'],g[0],g[2],g[3],v['lock'],v['grants'],v['finishes'],v['imports'],v['valid']))
 if len(formal)>=3:
  f=formal[2];refs=formal[:2]
  assert not f['passed']and f['n']==3 and not f['r']['checks']['request_limit']
  lines+=['','## 第 3 轮为何失败','',
  f"停止距离 {f['stop']:.6f} 毫米，超过限制 {f['stop']-5:.6f} 毫米。保持阶段峰值 {f['hold']:.8f} 毫米。仿真器在请求后 {f['effect']:.3f} 毫秒才执行停止，前两轮分别为 {refs[0]['effect']:.3f} 和 {refs[1]['effect']:.3f} 毫秒。主要偏差在制动生效前。",'',
  f"发起至工作线程收到用了 {f['start']:.3f} 毫秒，较前两轮平均多 {f['start']-statistics.mean(u['start']for u in refs):.3f} 毫秒。进入执行记录至取得锁用了 {f['lock']:.3f} 毫秒，前两轮平均 {statistics.mean(u['lock']for u in refs):.3f} 毫秒。两段都出现延迟。现有记录无法把锁竞争、线程被抢占和消息处理耗时精确分离。后续应分别测量锁申请、持有和唤醒时间，再针对有证据的环节调整。",'',
  '第 3 轮的重复请求、非法输入拦截、内核任务、调度和保持检查均已通过。已核实停止命令和执行编号一致、仿真器已安全保持、客机和场景均释放。保留原始失败，不补投同一轮，也不更改 5 毫米限制。后续同版轮次按原计划在新场景执行。']
 if len(formal)>=5:
  times={}
  lines+=['','## 服务端逐段核对','','全部以同一客机的时间戳相减，单位为毫秒。从收到网页接口请求至写出消息为总耗时，已含目标查找、权限校验和数据库写入。各段包含可能的线程等待，不能直接解释为计算时间。','',
  '|轮次|入口至定位目标|定位至权限通过|入口至权限通过|数据库写入|入口至发出|','|---:|---:|---:|---:|---:|---:|']
  for v in formal:
   t=B/v['r']['directory'];srv=next(p['At']for p in read(t/'empty-stop/stop-trace-window.json')if p['Part']=='server')
   times[v['n']]=d=[(srv[b]-srv[a])/1e6 for a,b in [('httpEnter','targetLocated'),('targetLocated','projectAuthorized'),('httpEnter','projectAuthorized'),('dbWriteBegin','dbWriteEnd'),('httpEnter','wireWritten')]]
   assert min(d)>=0 and d[4]>=d[2]
   lines.append('|%d|%.3f|%.3f|%.3f|%.3f|%.3f|'%tuple([v['n']]+d))
  f=formal[4];d=times[5];assert f['n']==5 and not f['passed'] and not f['r']['checks']['request_limit']
  lines+=['','## 第 5 轮为何失败','',
  f"第 5 轮停止距离 {f['stop']:.6f} 毫米，超出 {f['stop']-5:.6f} 毫米。生效耗时 {f['effect']:.3f} 毫秒，观察到保持时为 {f['arrival']:.3f} 毫秒，保持阶段峰值仅 {f['hold']:.8f} 毫米。唯一失败项为请求至静止距离。",'',
  f"入口至权限通过耗时 {d[2]:.3f} 毫秒，前四轮最大 {max(times[k][2]for k in range(1,5)):.3f} 毫秒。其中定位目标 {d[0]:.3f} 毫秒，后续至权限通过 {d[1]:.3f} 毫秒。数据库写入单独用时 {d[3]:.3f} 毫秒。执行端发出至工作线程收到仅 {f['start']:.3f} 毫秒，进入记录处理至取得锁 {f['lock']:.3f} 毫秒。第 3 轮和第 5 轮的异常耗时出现在不同环节，单独缩短取锁时间无法覆盖这两次失败。",'',
  '没有证据将授权区间全部归因于数据库或权限计算。需要按线程区分运行、等待和抢占时间，并将请求时速度和仿真步与制动轨迹对齐。保留权限、安全和重复请求检查，另版复测单独统计。']
  for v in formal[5:]:
   if not v['passed']:
    lines+=['',f"第 {v['n']} 轮停止距离 {v['stop']:.6f} 毫米，保持峰值 {v['hold']:.8f} 毫米。入口至发出 {times[v['n']][4]:.3f} 毫秒，执行端至工作线程 {v['start']:.3f} 毫秒，生效 {v['effect']:.3f} 毫秒。保留原始失败。"]
 if len(formal)==10:
  p=Path('docs/Opt1+Opt2_五组完整差距表.csv')
  assert sha(p)==read(P/'baseline-gap-report-v1.json')['files'][str(p)]
  with p.open(encoding='utf-8-sig')as stream:base={int(rr['行号']):rr for rr in csv.DictReader(stream)if int(rr['行号'])<=3}
  lines+=['','## 原五组与本轮对照','','按实际注入的停机请求统计。中位数取排序中心值，十轮的第 99 百分位按最近秩即最大值。','',
  '|组别|请求至静止中位毫米|最大毫米|达标次数/注入次数|','|---|---:|---:|---:|']
  for group in ('Linux','Fair','Opt1','Opt2','Opt1+Opt2'):
   lines.append('|%s|%.4f|%.4f|%s/%s|'%(group,float(base[1][group]),float(base[2][group]),base[3][group+' 分子'],base[3][group+' 样本数']))
  nums=[v['stop']for v in formal]
  lines.append('|联合复验 v133b|%.4f|%.4f|%d/10|'%(md(nums),max(nums),ns))
 lines+=['','## 追溯','','原始记录位于 build/bench 下各 D2-formal-emptystop-v133b 目录，时间戳见 empty-stop/stop-trace-window.json，结论见 result.json。核验摘要在 postcompare/stop-v133b 目录。首次路径错误没有下发动作。v133a 资格的物理距离达标，因旧审核混用父内核和实测内核而失败，保留原记录。v133b 重新独立实测，单独校验父内核、对照内核、启动内核和镜像。','',
 '[滚动总表](StarryOS_联合组正式复验与五组对照_滚动版_v135.md) · [满载四步分段分析](StarryOS_满载固定四步分段分析_v132a.md)','']
 out(Path('docs/StarryOS_空载急停逐轮复核_v138.md'),'\n'.join(lines))
