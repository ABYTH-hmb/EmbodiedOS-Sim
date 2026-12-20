import runpy
from pathlib import Path
P98=Path('build/bench/D2-opt2-integration/postcompare')
m98=runpy.run_path(str(P98/'parallel-runner-v98.py'))
globals().update({k:v for k,v in m98.items()if not k.startswith('_')})
z98=st['parallel98'];tag98=z98['tag']
d98,o98,clock98=versions98(tag98);row98=read(o98)['runs'][0];t98=B/row98['directory']
import csv,io,statistics as stats
sys.path.insert(0,str(Path("scripts/bench").resolve()))
import native_parallel_measure as native98,run_matched_parallel_distinct as qual98
def pc98(xs):return dict(p50=stats.median(xs),p99=sorted(xs)[math.ceil(len(xs)*.99)-1],max=max(xs))
def detailed98(t,row):
 m=read(t/'measurement.json');v=read(t/'exp_a/scene-release.json');start=read(t/'formal-start.json')
 assert m['passed']and all(m['checks'].values()) and m['by_load']==native98.review_direct(t,row)
 assert m['max_base_mm']<.1 and m['trajectory_samples']>0 and m['no_motion'] and m['balanced']
 assert v['guest_released'] and v['scene_released'] and start['scene']==v['retired_scene']
 assert start['formal']==row['formal']==m['formal'] and start['experiment']=='D' and start['kernel']==row['kernel']
 assert start['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
 assert start['gate']=='kernel' and start['delay_ms']==0 and start['load']=='idle+s4'
 raw=read(t/'direct/result.json')
 assert raw['sha256']==sha(t/'direct/probe.pyz')
 detail=qual98.distinct_review(t,row)
 accel=read(t/'accel-window.json');frames=read(t/'gate-window.json');sched=read(t/'scheduler-window.json')
 cn=m['counters'];before,after=[read(t/('counters-'+k+'.json'))for k in ('before','after')]
 assert all(after[k]-before[k]==v for k,v in cn.items())
 assert len(accel)==len({x['job']for x in accel})==len({x['invocation']for x in accel})==cn['accel_terminal']==cn['accel_worker_grants']==cn['accel_worker_finishes']
 assert all(x['reaped'] and x['terminal']==3 and x['callback_status']=='succeeded' for x in accel)
 n=row['iterations']
 assert len(frames)==2*n==cn['vision_frame_accepts']==cn['buffer_imported_objects'] and not cn['vision_frame_rejects']
 assert len(sched)==(2*n if row['side']=='joint' else 0)
 assert all(x['scene']==start['scene'] and x['generation']==start['generation']and x['buffer_released'] for x in frames)
 result={}
 for mode in ('idle','s4'):
  calls=raw['platform'][mode]['samples']
  records=[]
  for j in range(n):
   c=calls[j*3:j*3+3];planned,loc,state=c
   assert all(x['round']==j+1 and x['ok'] and x['business_status']=='succeeded' for x in c)
   aw,=[x for x in accel if x['invocation']==planned['invocation']]
   frame,=[x for x in frames if x['invocation']==loc['invocation']]
   sch,=[x for x in sched if x['invocation']==loc['invocation']]
   assert sch['registered']and sch['unregistered']and sch['task_class']==1
   kernel=(aw['finished_ns']-aw['submitted_ns'])/1e6;assert kernel>=0
   rec=dict(index=j+1,requests=c,job=aw['job'],invocation=planned['invocation'],kernel_ms=kernel,kernel_deadline_ms=aw['deadline_ns']/1e6,callback_ms=(aw['callback_end_ns']-aw['callback_start_ns'])/1e6,cpu_ms=aw['callback_cpu_ns']/1e6,queue_ms=(aw['callback_start_ns']-aw['submitted_ns'])/1e6,outside_ms=planned['elapsed_ms']-kernel,age_ms=frame['age_upper_ns']/1e6,locate_ms=(sch['end_ns']-sch['start_ns'])/1e6,locate_outer_ms=loc['elapsed_ms']-(sch['end_ns']-sch['start_ns'])/1e6,post_ms=(frame['guest_receive_ns']-frame['guest_request_ns'])/1e6,hit=sum(not z['deadline_miss']for z in c))
   records.append(rec)
  values={25:100*sum(r['hit']==3 for r in records)/n,26:100.,27:100*sum(r['hit']for r in records)/(3*n)}
  xs=[z['elapsed_ms']for z in calls];values[28]=pc98(xs)['p50'];values[29]=pc98(xs)['p99']
  for i in range(3):
   stamp=pc98(xs[i::3]);k=30+i*4
   values.update({k:100.,k+1:100*sum(not q['deadline_miss']for q in calls[i::3])/n,k+2:stamp['p50'],k+3:stamp['p99']})
  result[mode]=dict(n=n,good=sum(r['hit']==3 for r in records),hits=sum(r['hit']for r in records),job_hits=sum(r['kernel_ms']<=r['kernel_deadline_ms']for r in records),by_request=[sum(not z['deadline_miss']for z in calls[i::3])for i in range(3)],timings={k:pc98([r[k]for r in records]) for k in records[0]if k.endswith('_ms')},values=values,bg=detail[mode]['background_plans'],rounds=records)
 return dict(directory=t.name,formal=row['formal'],counters=cn,identity=sel(start,'scene kernel generation resources'),max_base=m['max_base_mm'],samples=m['trajectory_samples'],loads=result,receipt=detail)
def print98(x):
 for k,d in x['loads'].items():
  print(k,d['good'],d['hits'],d['by_request'],'bg',d['bg'],'kernel',d['job_hits'],[round(d['values'][i],2) for i in (28,29,32,33,36,37,40,41)])
  if k=='s4':print({key:round(v['p50'],3)for key,v in d['timings'].items()})


def original98(mode, table):
 labels=('navigation.PlanRoute','object_perception.LocateObject','robot_state.GetRobotState')
 baseline={'Linux':None,'Fair':None,'Opt1':None,'Opt2':None,'Opt1+Opt2':None}
 original=read(W/'formal-matrix.json')['formal_cells']
 for k in baseline:
  if k in ('Opt2','Opt1+Opt2'):
   v,=[c for c in original if c['case']=='三路并发' and c['group']==k and c['load']==('S4' if mode=='s4' else 'idle')]
   xx=[q for t in v['trials'] for q in t['requests']]
  else:
   src=Path(table[0][k+' 来源'])
   xx=read(src)['platform'][mode]['samples']
  assert len(xx)==90 and {a['label'] for a in xx}==set(labels)
  assert all(a['ok'] and a['deadline_miss']==(a['elapsed_ms']>a['budget_ms']) for a in xx)
  rr={25:100*sum(all(not q['deadline_miss']for q in xx[j:j+3])for j in range(0,90,3))/30,26:100.,27:100*sum(not q['deadline_miss']for q in xx)/90}
  for index,key in enumerate((None,)+labels):
   samples=[x for x in xx if not key or x['label']==key]
   times=pc98([x['elapsed_ms']for x in samples])
   row=28+4*index
   rr[row]=times['p50'];rr[row+1]=times['p99']
   if key:
    assert len(samples)==30
    rr[row-2]=100.;rr[row-1]=100*sum(not x['deadline_miss']for x in samples)/30
  for j,it in enumerate(table,25):
   assert abs(rr[j]-float(it[k]))<1e-7,(k,j,rr[j],it[k])
  baseline[k]=rr
 return baseline

def score98(res,mode):
 vals=res['loads'][mode]['values']
 with (dc/'Opt1+Opt2_五组完整差距表.csv').open(encoding='utf-8-sig') as fh:
  rows=[r for r in csv.DictReader(fh) if r['实验'].startswith('D')and r['负载']==('S4'if mode=='s4'else 'idle')]
  if len(rows)!=17:
   return []
 keys=('Fair','Opt1','Opt2','Opt1+Opt2','Linux')
 scores=[]
 exact=original98(mode,rows)
 for idx,item in enumerate(rows,25):
  v=vals[idx];ref={k:exact[k][idx] for k in keys};best=(max if item['方向']=='高优'else min)(ref[k]for k in keys[:3])
  top='/'.join(k for k in keys[:3]if ref[k]==best)
  obs='持平' if v==best else '领先' if (v>best)==(item['方向']=='高优') else '落后'
  r=dict(行号=item['行号'],指标=item['指标'],负载=item['负载'],目标=item['目标'],单位=item['单位'],轮数=res['loads'][mode]['n'],实测=v,最佳组=top,最佳值=best,差值=v-best,观察=obs if res['formal']else '资格观察 '+obs)
  for k in keys:r[k]=ref[k];r['实测减'+k]=v-ref[k]
  scores.append(r)
 return scores
def make98(tag,comment,next_step):
 with contextlib.ExitStack()as g:
  lease98(g)
  assert z98['tag']==tag and z98['phase']=='audit_pending'
  t=t98;v=read(t/'priority-verdict.json')
  assert v==z98['last']==read(d98/(t.name+'.end.json')) and v['released'] and v['passed']
  assert row98==read(Q/'jobs'/(t.name+'.json')) and all(sha(k)==h for k,h in row98['source_sha256'].items())
  assert read(t/'kernel-transition.json')['observed']==kernel98()==read(t/'formal-start.json')['kernel']
  assert sha(Path('/tmp')/('eos-'+t.name[3:])/'starryos.elf')==row98['kernel']
  assert read(t/'seed-storage.json')['top_sha256']==row98['seed_image']==sha(Path('/tmp')/('eos-'+t.name[3:])/'seed.img')
  assert read(t/'host-power.json')['uninterrupted'] and read(t/'host-power.json')['verified']
  delta=[(v[k+'_end']-v[k])/1e9 for k in ('wall','mono','boot')];assert max(delta)-min(delta)<0.1
  res=detailed98(t,row98);r=res['loads']['s4'];h=res['loads']['idle']
  print98(res)
  control=template98(tag,row98['formal']);old=detailed98(B/control['directory'],control)
  ref=old['loads']['s4'];n=r['n'];hist=z98['history'];pv=read(next(t['summary']for t in reversed(hist)if t['formal'] and t['qualified']))if any(j['formal']and j['qualified']for j in hist)else old
  typ='正式'if row98['formal']else '资格'
  scores=score98(res,'s4')+score98(res,'idle')
  assert len(scores)==34
  buf=io.StringIO();w=csv.DictWriter(buf,list(scores[0]));w.writeheader();w.writerows(scores)
  cp=dc/f'StarryOS_并发{typ}_五组对照_{tag}_20261218.csv'
  write_once(cp,'\ufeff'+buf.getvalue())
  md=[f'## {tag} 原生三路并发 · {typ}验证','',read(o98)['description'],'',
    f"每种负载 {n} 轮，同一原生客机先空闲、再满载。每轮同时提交规划、定位、状态查询，期限依次 1000、1000、500 毫秒。满载包含四个处理器竞争线程、内存压力、后台规划和网页场景数据传输。测量起点和原有 50 毫秒客户端轮询间隔不变。使用 1 个虚拟处理器、4096 MiB 内存和原 3 秒求解预算。内核与用户盘摘要前 16 位分别为 `{row98['kernel'][:16]}` 与 `{row98['seed_image'][:16]}`。启动至释放 {delta[0]:.2f} 秒。",'',
    f"请求执行成功 {6*n}/{6*n}。空闲按期 {h['hits']}/{3*n}，三路同时按期 {h['good']}/{n}。满载按期 {r['hits']}/{3*n}，三路同时按期 {r['good']}/{n}。三项按期各 {r['by_request']} 次。原联合组同轮数对照 {ref['good']}/{n}，按期 {ref['hits']}/{3*n}。上个同规格完整版本 {pv['directory']} 为 {pv['loads']['s4']['good']}/{pv['loads']['s4']['n']}。",'',
    f"内核加速授予及完成各 {res['counters']['accel_worker_grants']} 次，满载期间有 {r['bg']} 个背景规划。共 {2*n} 次真实图像导入、核验、调度注册与注销。满载规划的内核期限 60000 毫秒，按期 {r['job_hits']}/{n}。本实验无物理移动指令，{res['samples']} 个采样中底盘最大位移 {res['max_base']:.6f} 毫米，不计算抓取或落点。",'',
    '|满载时段|中位毫秒|最大毫秒|','|---|---:|---:|']
  for k,key in [('任务内排队及唤醒','queue_ms'),('规划回调','callback_ms'),('回调实际处理器时间','cpu_ms'),('规划内核任务','kernel_ms'),('规划除内核任务以外','outside_ms'),('定位调度区间','locate_ms'),('定位其余等待','locate_outer_ms'),('定位图像帧龄上界','age_ms')]:
   z=r['timings'][key];md.append(f"|{k}|{z['p50']:.6f}|{z['max']:.6f}|")
  md+=['',comment,'','以下满载五组基线各 30 轮。括号为新版本减各组，百分比用百分点。P50 为中位数，P99 为按序取第 99 百分位，在这里等于最大值。正式值按五组原始分子与逐请求时延重建，核对原存档。历史基础组和 Opt1 的固定入参缺每次重算凭证，限于接口返回体验对照。Linux 仅参考。','',
   '|指标|实测|最佳组|差值|基础|Opt1|Opt2|原联合|Linux|','|---|---:|---|---:|---:|---:|---:|---:|---:|']
  for z in scores[:17]:
   vals='|'.join(f"{z[k]:.3f} ({z['实测减'+k]:+.3f})"for k in ('Fair','Opt1','Opt2','Opt1+Opt2','Linux'))
   md.append(f"|{z['指标']}（{z['单位']}）|{z['实测']:.3f}|{z['最佳组']}|{z['差值']:+.3f}|{vals}|")
  summary=t/(tag+'-reviewed.json');note=V/('result-'+tag[1:]+'-01.md')
  md+=['',f"[实测原件](../{t}/measurement.json) · [逐轮编号与时延](../{summary}) · [两种负载五组对比]({cp.name})",'',next_step,'']
  artifacts={str(k):sha(k) for k in t.rglob('*')if k.is_file()and k.suffix in ('.json','.jsonl','.pyz')and k!=summary}
  res.update(clock=delta,sha256=artifacts,comparison=scores)
  write_once(summary,res);write_once(note,'\n'.join(md))
  entry=dict(tag=tag,directory=t.name,formal=row98['formal'],qualified=True,summary=str(summary),summary_sha=sha(summary),report=str(note),report_sha=sha(note),csv=str(cp),csv_sha=sha(cp),verdict=sha(t/'priority-verdict.json'),seed=row98['seed_image'],kernel=row98['kernel'],idle=h['good'],s4=r['good'],hits=r['hits'],n=n,wall=delta[0])
  hist.append(entry)
  z98.update(phase='reviewed',last_review=entry)
  st.update(updated=stamp(),status='parallel_'+tag+'_reviewed',next_step=next_step)
  subprocess.run([sys.executable,'-B',str(V/'report.py')],check=True)
  st['second_round'].update(sha256=sha(st['second_round']['report']),active_version=tag,outcome=next_step)
  handoff=V/'continue.md';prev=handoff.read_text().split('\n\n')[:5]
  pending=handoff.with_suffix('.next98');write_once(pending,'\n\n'.join(prev+[f"Exp-D 并发接续。最新 {tag} 已核验。空闲 {h['good']}/{n}，满载 {r['good']}/{n}，满载按期 {r['hits']}/{3*n}。详见 P/state.json 的 parallel98 和 P/round2/{note.name}。"+next_step])+'\n');pending.replace(handoff)
  atomic(pc/'state.json',st)
