import runpy
from pathlib import Path
P=Path('build/bench/D2-opt2-integration/postcompare')
mod=runpy.run_path(str(P/'s4-v92a-formal/review_one.py'))
globals().update({k:v for k,v in mod.items()if not k.startswith('_')})
import sys
power=json.loads(sys.argv[1])
section="v77a 停车和携物急停各 10/10。最近完整满载固定四步是 v87a 物理、按期和严格均 10/10，整箱中位 409.491 秒、最慢 484.697 秒，落点中位 1.252 毫米、最远 1.583 毫米。对各项最佳 StarryOS 为 15 领先、4 平、10 落后，另 6 项记录。v88a 加导航分段。v89a 主动连接立即确认内核 77a08fd721a85a0b，正式首箱抓取双帧超龄重开夹爪，共 26 条指令而规定 24 条，严格失败。v90a 受管线程不允许调整普通优先级，保留内核防护，撤销该尝试。v91c 保留 v89a 内核，增加抓取双帧无损压缩。空闲与满载资格通过。正式做到第 5 轮，物理、按期与严格各 4/5，成功箱中位 414.570 秒、1.061 毫米，五次双帧全部通过。第 5 轮携物导航开始前的定位帧 382 超龄，安全保持，未释放，无落点。v91c 及以前已归档，不重跑。见 P/round2/result-91c-06.md。\n\nv92a 只复用同一次定位调用内的快照和深度只读连接，保留前版压缩、内核及原安全拒绝。两次资格空闲 174.290 秒、1.537 毫米，满载 420.035 秒、0.861 毫米。核实 10 次调用线程与宿主端口。与 v91c 满载资格比较，最高定位帧龄上界从 1012.250 降至 542.976 毫秒，问题位置 518.139 毫秒，整箱多 0.058 秒。见 P/round2/result-92a-01b-review.md。单次不证明尾部改善。\n当前仅接续同版满载固定四步正式十轮。查 P/state.json 的 fixed92、current_trial，P/s4-v92a-formal 及 W/postcompare-fixed-v92a-formal.json。按 run.py 单个索引启动，索引等于 fixed92.records 长度，2 至 11 对应第 1 至 10 轮。资格已入账不得重复。每轮全部退出后先核对 Windows 电源事件和运行时钟。原 19 项通过后，按 finish_checked.py 传入电源证据复核并归档。核验定位线程及端口、同一连接、两次独立采集、压缩与原文摘要、线程和内核计数、24 条指令、四段负载、关节跟踪、接触抬升持物释放与再接触。失败先查原始报告，保留未过项及未跑轮次，不能绕过审计。满十轮按原表第 185 至 219 行与五组和 v87a 完整十轮逐项核对，尾部和退步照列。"

def monitor_result(t,cpu):
 p=D92/(t.name+'.usage.jsonl')
 rows=[json.loads(l)for l in p.open()]
 one=read(t/'fixed-result.json')
 rr=read(t/'result.json')['loads'][one['load']]['rounds'][0]
 assert len(rr['steps'])==4
 ids={k:read(t/f)['pid']for k,f in [('qemu','qemu-identity.json'),('physics','private-runtime.json')]}
 assert all(v['dir']==t.name and v['pid']==ids['qemu'] for v in cpu)
 tid,={i for v in rows if 'qemu' in v for i,k in v['qemu']['threads'].items() if k[0]=='vcpu'}
 out=[]
 for i,step in enumerate(rr['steps']):
  low,high=step['submit_monotonic_ns'],step['terminal_observed_monotonic_ns']
  batch=[u for u in rows if low<=u['ns']<=u['done']<=high and all(k in u for k in ids)]
  assert len(batch)>=2 and all(r[k]['pid']==u for r in batch for k,u in ids.items())
  v=dict(execution=step['execution_id'],n=len(batch),elapsed_s=(high-low)/1e9,span=(batch[-1]['ns']-batch[0]['ns'])/1e9)
  assert v['execution']==one['executions'][i]
  for k in ids:
   assert len(set(r[k]['boot_tick'] for r in batch))==1
   first,last=batch[0][k],batch[-1][k]
   overlap=first['threads'].keys() & last['threads'].keys()
   threads={n:dict(cpu=(last['threads'][n][1]-first['threads'][n][1])/1e9,wait=(last['threads'][n][2]-first['threads'][n][2])/1e9,slices=last['threads'][n][3]-first['threads'][n][3])for n in sorted(overlap)}
   hot=max(threads,key=lambda n:threads[n]['cpu'])
   v[k]=dict(user_s=(last['user']-first['user'])/batch[0]['hz'],kernel_s=(last['system']-first['system'])/batch[0]['hz'],active_threads=len(threads),hot=hot,threads=threads)
   if k=='qemu':v['vcpu']=threads[tid]
   else:v['raster_s']=sum(z['cpu']for key,z in threads.items()if first['threads'][key][0]=='raster'and last['threads'][key][0]=='raster')
  out.append(v)
 vals=[(z['done']-z['ns'])/1e6 for z in rows]
 return dict(pid=ids,vcpu=tid,proof=cpu,source_sha256=sha(p),steps=out,sample_ms=statistics.median(vals),max_ms=max(vals))

def decompose86(t):
 trial=read(t/'fixed-result.json')
 host=read(t/'motion-terminals.json')['host_commands']
 windows=read(t/'s4-overlap.json')['steps']
 bg=read(t/'batch-interval-audit.json')['steps']
 thermal=read(t/'cpu-interval-audit.json')['steps']
 scheduler=read(t/'scheduler-during-transport.json')

 ts=lambda x:datetime.datetime.fromisoformat(x.replace('Z','+00:00')).timestamp()
 out=[]
 for j,(w,a,c) in enumerate(zip(windows,bg,thermal)):
  assert w['execution']==a['execution']==c['execution']==trial['executions'][j]
  start,end=w['step_ns']
  duration=(end-start)/1e9
  jobs=[m for m in host if start<=m['received_ns']<=end]
  assert all(m['status']=='succeeded' for m in jobs)
  window=sum(ts(m['updated_at'])-ts(m['started_at']) for m in jobs)
  cpus=sum(b['guest_cpu_s'] for b in c['workers'])
  jobs_s=w['background_planning_jobs']/w['common_window_s']
  b0,b1=a['guest_time_bracket_ns']
  aux=[x for x in scheduler if x['start_ns']>=b0 and x['end_ns']<=b1 and x.get('scope')=='reservation']
  out.append(dict(execution=w['execution'],skill=w['skill'],elapsed=duration,window=w['common_window_s'],num_cmd=len(jobs),terminal_sum=window,
   cpu4=cpus,batchcpu=a['inside_cpu_s'],batch_n=a['computed_inside'],cpu4_rate=1000*cpus/sum(b['completed_batches']for b in c['workers']),plan_per_s=jobs_s,
   plan_cpu_ms=a['inside_cpu_s']*1000/a['computed_inside'],worker_s=sum(x['after_cpu_ns']-x['before_cpu_ns'] for x in aux)/1e9,worker_n=len(aux)))
 assert sum(len([q for q in host if z['step_ns'][0]<=q['received_ns']<=z['step_ns'][1]])for z in windows)==len(host)
 return out

t=B/st['current_trial'];assert st['fixed92']['phase']=='audit_pending'
x=evaluate(t);print('audit',x['passed'],[k for k,v in x['checks'].items()if not v],sum(x['verdict']['audits'].values()))
assert x['passed']and x['verdict']['released'] and not list(fm.qemu_pids())
j=x['verdict']['index']
print('trial',x['summary']['executions'],x['reference']['hits'],x['reference']['clamp'],x['reference']['cached'],x['reference']['count'],x['both'],x['matched'],x['counts']['jobs_over_budget'],x['counts']['buffer_imported_objects'],x['counts']['accel_worker_grants'],x['wire']['final_age'])
print('windows',[round(b['common_window_s'],2)for b in x.get('overlap',{}).get('steps',[])])
q=Path(read(t/'private-runtime.json')['package']).parents[3]/'bin/python'
out=subprocess.run([str(q),'-B',str(V/'joint-contribution-v84.py'),str(t)],capture_output=True,text=True,env=dict(os.environ,MUJOCO_GL="disable",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1"))
assert out.returncode==0,out.stderr[-180:]
a=json.loads(out.stdout)
cont=read(V/f'joint-compare-92a-1.json')['reconstruction']['rows'][0]
old=read(prior(92,1)/'v92-reviewed.json')
now=a['rows'][0]
def metrics(data,x):
 rows=data['samples']
 r=min(rows,key=lambda r:abs(r['ms']-4940))
 assert rows[-1]['valid'] and abs(r['ms']-4940)<10
 c=r['contributions']
 assert abs(sum(i[1] for i in c.values())-r['error'])<.005
 z=x['summary']
 return dict(elapsed=z['elapsed_s'],first=z['ttfm_s'],xy=z['final_xy_mm'],lift=z['lift_mm'],jerk=x['raw']['rms_jerk_mps3'],nav=x['raw']['nav_error_mm_max'],age=x['wire']['final_age'],over=x['counts']['jobs_over_budget'],cycles=x['matched'],sample_time=r['ms'],height=r['tote_mm'],goal=r['y_ref'],actual=r['y'],error=r['error'],box_y=r['box_y'],arm=c['left_arm_joint1'][1]+c['right_arm_joint1'][1],torso=c['torso_joint2'][1]+c['torso_joint3'][1],near=next(i['error']for i in rows if i['tote_mm']<=320),peak=max(abs(i['error'])for i in rows),end=rows[-1]['error'],trough=min(i['box_y']for i in rows))
m0=metrics(cont,old);m1=metrics(now,x)

n=j-1;expect=read(D92/'registration.json')['runs'][j]
assert x['summary']['formal'] and n==x['summary']['group_round']==expect['pair'] and len(x['verdict']['audits'])==19 and all(x['verdict']['audits'].values())
assert power['count']==0 and power['started'][:19]==x['verdict']['started'][:19]
v=read(t/'placement-timeline.json')
assert v['verified'] and x['physical']['strict_pass']
prior_ids=set()
for r in st['fixed92']['records']:
 assert not prior_ids.intersection(r['executions'])
 prior_ids.update(r['executions'])
assert len(set(x['summary']['executions']))==4 and not prior_ids.intersection(x['summary']['executions'])
assert read(B/st['fixed92']['records'][-1]['directory']/'priority-verdict.json')['ended']<=x['verdict']['started']
obs=monitor_result(t,[])
segments=decompose86(t)
assert len(obs['steps'])==4 and all(z['span']>=z['elapsed_s']-3 for z in obs['steps'])
cuts=obs['steps']
span=sum(u['span']for u in cuts);cpu=sum(u['vcpu']['cpu']for u in cuts);wait=sum(u['vcpu']['wait']for u in cuts)
ph=sum(u['physics']['user_s']+u['physics']['kernel_s']for u in cuts)
rast=sum(u['raster_s']for u in cuts)
rec=sum(k['samples']for k in v['recontact_intervals'])
old83=read(V/'s4-complete-v87a.json')['records'][n-1]
stats=dict(index=n,traced=m1,vs_qual={k:m1[k]-m0[k]for k in m1},usage=obs,phase=segments,power=power,fk=a,recontact_frames=rec,drift_mm=v['horizontal_motion_after_first_free_mm'],first_free_mm=v['first_free_after_second']['radial_error_mm'])
print('r',n,'full contact check',round(m1['elapsed'],3),round(m1['first'],3),round(m1['xy'],4),round(m1['lift'],3),round(m1['jerk'],4),'recontact',rec,round(stats['drift_mm'],4),'cpu',round(cpu,2),round(span,2),round(wait,3),'previous physical',old83['passed'])

assert x['ack_boot']['marker_count']==1 and x['checks']['ack_active_receive']and x['controller']==st['fixed92']['controller']
assert x['raw']['carry_hold_stable'] and x['raw']['end_grippers_released'] and all(x['physical']['checks'].values())
assert x['matched']==x['counts']['jobs_completed']==len(x['timing']) and not x['clock']['requires_review'] and x['ratio']['consistent']
assert not set(x['summary']['executions']).intersection(e for r in st['fixed87']['records']+st['fixed88']['records']+st['fixed89']['records']+st['fixed90']['records']+st['fixed91']['records']for e in r['executions'])
def gateclock(u):
 h0,h1,h2=(u['host_'+i+'_ns']for i in ['request','capture','serve'])
 g0,g1,b0,b1,check=(u[k+'_ns']for k in ['guest_request','guest_receive','buffer_begin','buffer_end','check'])
 return dict(seq=u['sequence'],ok=u['allowed'],age=(check-u['capture_earliest_ns'])/1e6,read=(g1-g0)/1e6,host=(h2-h0)/1e6,capture=(h1-h0)/1e6,serve=(h2-h1)/1e6,remain=(g1-g0-h2+h0)/1e6,post=(check-g1)/1e6,buf=(b1-b0)/1e6,guard=u['clock_guard_ns']/1e6)
def gg87(t):return [gateclock(u) for u in read(t/'gate-during-transport.json')if u['task']=='FollowRoute']

def wire89(t):
 rows=[]
 for z in read(t/'gate-during-transport.json'):
  if z.get('single_staged')and z['task']in ('FollowRoute','MoveEndEffector','CloseUntilContact','LiftHeldObject','Release','SetOpening'):
   d=gateclock(z);k=z.get('route_wire')or z.get('close_wire')
   d.update(task=z['task'],size=z['size'],body=(k['body_ns']-k['headers_ns'])/1e6 if k else None)
   rows.append(d)
 return rows

frames=wire89(t)
assert frames and len(x['route'])>=2 and sum(w['allowed']for w in x['route'])==2
for w in x['route']:
 sched,=[s for s in read(t/'scheduler-during-transport.json')if s['scope']=='reservation'and s['invocation']==w['id']]
 assert sched['tid']==w['tid']and sched['registered']and sched['unregistered']
stats.update(ack=x['ack_boot'],frames=frames,routes=x['route'])
z=x['route'][1]
print('carry',x['steps'][2]['elapsed_s'],len(x['route']),z['allowed'],[round(z[i],3)for i in ('age_ms','tx_ms','headers_ms','body_ms','host_ms','remain_ms')],len(frames),round(statistics.median(r['remain']for r in frames),3))

def norm_ctrl(c):
 return {k:v for k,v in c.items()if k not in ('observer','shoulder_adapter','scalar_adapter','address_adapter')}
assert norm_ctrl(x['controller'])==norm_ctrl(st['fixed89']['controller'])and x['ack_boot']['verified']
assert x['controller']==st['fixed92']['controller']
assert x['summary']['physical_host_commands']==24 and read(t/'fixed-dispatch-audit.json')['verified']
pr,=x['pair']
assert pr['verified'] and pr['allowed'] and pr['age_ms']<=1500
print('pair',[pr[k]for k in ('seq','second','tid','codec')], {k:round(r,3)for k,r in pr.items()if k.endswith('_ms')})
stats.update(paired=x['pair'])

assert x['locate']==locate92(t) and x['checks']['locate_link']
stats.update(locate=x['locate'])
print('loc',[(u['step'],u['seq'],round(u['age_ms'],1),round(u['remain_ms'],1))for u in x['locate']])

proof=V/f'formal-92a-{n:02d}.json'
write_once(proof,stats)
old_qty=old83['final_xy_mm']
running=st['fixed92']['records'][2:]+[dict(x['summary'],passed=True)]
passed=sum(vv['passed']for vv in running);physical=sum(vv['physical_pass']for vv in running);n600=sum(vv['physical_pass']and vv['elapsed_s']<=600 for vv in running)
msg=f"v92a 正式第 {n} 轮通过，已测 {len(running)}/10，物理完成 {physical}，600 秒内完成 {n600}，严格通过 {passed}。所有提交耗时中位 {statistics.median(r['elapsed_s']for r in running):.3f} 秒，严格通过箱落点中位 {statistics.median(r['final_xy_mm']for r in running if r['passed']):.3f} 毫米。"
note=msg+f""" 当前实际命中关节地址 {x['reference']['cached']} 次，涉及 {x['reference']['count']} 个关节。下放区间内部限幅复用 {x['reference']['clamp'][0]} 次，保留通用限幅 {x['reference']['clamp'][1]} 次；左右肩调节调用 {x['reference']['hits']['left']} 和 {x['reference']['hits']['right']} 次。双时钟与系统电源事件通过。释放后再接触 {rec} 帧，首次脱离后移动 {stats['drift_mm']:.3f} 毫米。与同版满载资格比较，整箱 {m1['elapsed']-m0['elapsed']:+.3f} 秒，落点 {m1['xy']-m0['xy']:+.3f} 毫米。与 v87a 同序号物理样本比较，整箱 {m1['elapsed']-old83['elapsed_s']:+.3f} 秒，落点 {m1['xy']-old_qty:+.3f} 毫米。""" + ("v87a 同次网页审计失败，差值只对照物理数据。"if not old83['passed']else'')+f"""

下放 {m1['sample_time']/1e3:.3f} 秒时夹具纵向跟踪差 {m1['error']:+.3f} 毫米，箱心首次不高于 320 毫米时 {m1['near']:+.3f} 毫米。轨迹加加速度均方根 {m1['jerk']:.3f} 米每三次方秒。四段后台规划吞吐分别为 """+'、'.join(f"{z['plan_per_s']:.2f}"for z in segments)+f""" 项/秒。共同观察 {span:.3f} 秒内，虚拟处理器运行 {cpu:.3f} 秒，等待调度 {wait:.3f} 秒。模拟器多线程共消耗 {ph:.3f} 处理器秒，其中可识别的软件渲染线程占 {rast:.3f} 秒。[本轮扩展明细](../{proof})
"""
note+=f"""
核验客机首次收包的立即确认标记 1 次。携物导航 {x['steps'][2]['elapsed_s']:.3f} 秒，含 {len(x['route'])-1} 次跟随动作门控。首次携物帧 {z['seq']}，{'通过' if z['allowed'] else '拒绝'}，年龄上界 {z['age_ms']:.3f} 毫秒。发送、等待响应头、读正文分别为 {z['tx_ms']:.3f}、{z['headers_ms']:.3f}、{z['body_ms']:.3f} 毫秒。宿主报告处理 {z['host_ms']:.3f} 毫秒，往返扣除宿主后 {z['remain_ms']:.3f} 毫秒。全程 {len(frames)} 次单次预提交动作取帧的宿主外时间中位 {statistics.median(r['remain']for r in frames):.3f} 毫秒。资格和对照按原记录单列。
"""
codec=pr['codec']
note+=f"""
抓取双帧 {pr['seq']} 和 {pr['second']}，受管线程 {pr['tid']}，原文 {codec['raw_bytes']} 字节、传输正文 {codec['wire_bytes']} 字节。解压长度和内容摘要均一致，原指令 24 条。首帧年龄上界 {pr['age_ms']:.3f} 毫秒，双帧往返 {pr['total_ms']:.3f} 毫秒，扣宿主 {pr['remain_ms']:.3f} 毫秒，等响应头 {pr['header_ms']:.3f} 毫秒，读正文 {pr['body_ms']:.3f} 毫秒。
"""
note+="""
### 定位调用内的连接核对

同一执行调用的场景快照及随后深度请求分别执行一次。两次请求间须保持原套接字，宿主分别记录到同一源端口，客机线程须与调度预约相符。快照请求在深度计时窗口之前。所有时间为毫秒，耗时含线程等待，处理器列只计读正文时该调用线程的实际消耗。

|步骤|帧|线程|端口|快照|深度往返|宿主|扣宿主|发出|等响应头|读正文|读正文处理器|返回至门控|帧龄上界|预约耗尽次数|
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
"""
for u0 in x['locate']:
 note+='|'+'|'.join(str(u0[k]) for k in ('step','seq','tid','port'))+'|'+'|'.join(f'{u0[k]:.3f}' for k in ('snapshot_ms','total_ms','host_ms','remain_ms','tx_ms','headers_ms','body_ms','body_cpu_ms','post_ms','age_ms'))+'|'+str(u0['exhaustions'])+'|\n'

archive83(note.replace('；','。'))
st=read(pc/'state.json')
with contextlib.ExitStack()as g:
 lease92(g)
 assert not st['current_trial'] and st['fixed92']['records'][-1]['directory']==t.name
 st['fixed92']['records'][-1].update(extra=str(proof),extra_sha=sha(proof),joint_raw=x['reference']['sha256'],samples_sha=obs['source_sha256'])
 st.update(next_step=msg+('下一步执行十轮汇总。' if n==10 else '只可按序接续下一轮。'),updated=stamp())
 st['second_round']['outcome']=msg
 atomic(pc/'state.json',st)
 tmp=V/'current-flight.part'
 p=V/'continue.md'
 write_once(tmp,'\n\n'.join(p.read_text().split('\n\n')[:2]+[section,st['next_step']])+'\n');tmp.replace(p)
 subprocess.run([sys.executable,'-B',str(pc/'snapshot_dashboard_v87a.py')],check=True)
 print(msg)
 print([l for l in lines(V/f'result-92a-{j:02d}.md').splitlines() if '端到端 P50（s）'in l])
