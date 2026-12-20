import runpy
from pathlib import Path
P=Path('build/bench/D2-opt2-integration/postcompare')
mod=runpy.run_path(str(P/'s4-v132a-formal/review.py'))
globals().update({k:v for k,v in mod.items()if not k.startswith('_')})

def aggregate87(data):
 assert len(data)==10
 passed=[v for v in data if v['passed']]
 phys=[v for v in data if v['physical']['strict_pass']]
 def seq(k,rows):return [(x['summary'][k]if k in x['summary']else x['raw'][k]if k in x['raw'] else read(B/x['directory']/'fixed-result.json')[k]) for x in rows]
 vals={185:10*len(passed),186:10*len(phys),187:statistics.mean(seq('goal_completion',data)),188:statistics.mean(seq('spl',data))}
 def pair(k,v):
  assert all(isinstance(n,(int,float))and math.isfinite(n) for n in v) and len(v)>0
  vals[k]=statistics.median(v);vals[k+1]=sorted(v)[math.ceil(.99*len(v))-1]
 for j,k in enumerate(('elapsed_s','ttfm_s','elapsed_s','ttfm_s','final_xy_mm','nav_error_mm_max','rms_jerk_mps3','path_length_m','lift_mm','held_s','settled_s')):
  pair(189+j*2,seq(k,data if j<2 else passed))
 vals[211]=100*sum(u>600 for u in seq('elapsed_s',passed))/len(passed)
 for j in range(4):pair(212+2*j,[u['steps'][j]['elapsed_s'] for u in passed])
 return vals
def compare87(vals,old):
 chart={};counts={g:collections.Counter()for g in groups+['v92a']}
 for k,v in vals.items():
  r=old['metrics'][str(k)]
  matches={}
  for g in counts:
   base=r['value']if g=='v92a'else float(refs[k][g])
   delta=v-base
   flag=('记录'if r['direction']=='记录'else '持平'if abs(delta)<1e-10 else '领先'if (delta>0)==(r['direction']=='高优')else '落后')
   counts[g][flag]+=1
   matches[g]=dict(base=base,delta=delta,verdict=flag)
  chart[k]=dict(r,value=v,comparison=matches)
 return chart,counts

def nav87(t):
 w=read(t/'s4-overlap.json')['steps'][2]
 assert w['skill']=='semantic-navigation'
 start,end=w['step_ns']
 raw=read(t/'motion-terminals.json')['host_commands']
 cmd,=[q for q in raw if q['type']=='base_trajectory'and start<=q['received_ns']<end]
 arr=[json.loads(l)for l in next(t.glob("trajectories/*.jsonl")).open()]
 arr=[u for u in arr if start<=u['t_ns']<end]
 stxy=arr[0]['base_pos'][:2];endxy=arr[-1]['base_pos'][:2]
 dist=math.dist(stxy,endxy)
 assert dist>0.1
 def prog(i):return sum((i['base_pos'][k]-stxy[k])*(endxy[k]-stxy[k])for k in (0,1))/(dist*dist)
 def offset(i):return (i['t_ns']-cmd['received_ns'])/1e9
 ms=[]
 for perc in (.01,.1,.25,.5,.75,.9,.99):
  q=next(r for r in arr if prog(r)>=perc)
  ms.append(round(offset(q),4))
 traj=[r for r in arr if .01<=prog(r)<=.99]
 speed=[math.dist(a['base_pos'][:2],b['base_pos'][:2])*1e9/(b['t_ns']-a['t_ns']) for a,b in zip(traj,traj[1:])if b['t_ns']>a['t_ns']]
 stop=sum((y['t_ns']-z['t_ns'])/1e9 for z,y in zip(traj,traj[1:])if math.dist(z['base_pos'][:2],y['base_pos'][:2])*1e9<.001*(y['t_ns']-z['t_ns']))
 return dict(directory=t.name,execution=w['execution'],elapsed=(end-start)/1e9,pre=(cmd['received_ns']-start)/1e9,from_receive=ms,distance=dist,sec=ms[-1]-ms[0],low_speed_s=stop,median_speed=statistics.median(speed),residual=(end-cmd['received_ns'])/1e9-ms[-1],peak=max(speed))
def cpu87(t):
 v=read(t/'control-period-verification.json')
 out=[]
 for r in v['data']:
  d=(r['finish_ns']-r['start_ns'])/1e6
  if r['cpu_ns']>=8000000 and d>10 or r['exhaustions']:
   out.append((r['task'],r['tid'],round(d,3),round(r['cpu_ns']/1e6,3),r['exhaustions']))
 return out

def inspect87():
 f=st['core132a'];assert not st['current_trial'] and not list(fm.qemu_pids())
 assert sha(Path(f['order']))==f['order_sha256']and all(sha(Path(k))==v for k,v in f['sealed'].items())
 series=[];extra=[];ids=set();dirs=[];end=None
 for n,r in enumerate(f['records'][2:],1):
  t=B/r['directory'];v=t/'v132-reviewed.json'
  assert n==r['group_round'] and r['formal']and r['load']=='S4'
  assert sha(v)==r['review_sha256']and sha(t/'fixed-result.json')==r['result']
  q=read(v);ver=q['verdict']
  assert ver==read(t/'priority-verdict.json')and ver['released']and ver['passed']==q['passed']==r['passed']
  assert all(sha(t/k)==h for k,h in q['digests'].items())
  assert not end or end<=ver['started']
  end=ver['ended']
  if q['passed']:assert all(q['checks'].values())and len(ver['audits'])==19 and all(ver['audits'].values())
  assert len(set(r['executions']))==4 and not ids.intersection(r['executions'])
  ids.update(r['executions']);dirs.append(t)
  raw=read(t/'result.json')['loads']['S4']['rounds'][0]
  assert sha(Path(raw['trajectory_file']))==q['trajectory_sha'] and [i['execution_id']for i in raw['steps']]==r['executions']
  assert not q['clock']['requires_review'] and q['ratio']['consistent'] and q['controller']==controller110()
  assert q['matched']==q['counts']['jobs_completed']==len(q['timing'])
  assert sha(Path(r['extra']))==r['extra_sha'] and sha(t/'loaded-joint-reference.jsonl')==r['joint_raw']
  d=read(r['extra'])
  assert d['power']['count']==0 and sha(D92/(t.name+'.usage.jsonl'))==r['samples_sha']==d['usage']['source_sha256']
  assert d['index']==n
  assert r['executions']==[s['execution']for s in d['usage']['steps']]==[s['execution']for s in d['phase']]
  assert sha(D92/f'formal-132a-{n:02d}.json')==r['extra_sha']
  assert q['pair']==d['paired']==pair_receipts(t) and q['ack_boot']==d['ack'] and q['route']==d['routes']==route_receipts(t)
  assert r['physical_host_commands']==24 and len(d['paired'])==1 and d['paired'][0]['verified']
  assert q['raw']['end_grippers_released'] and q['raw']['carry_hold_stable'] and q['physical']['strict_pass']
  assert d['locate']==q['locate']==locate92(t) and q['checks']['locate_link']
  nav=nav87(t)
  gates=[dict(seq=z['sequence'],allowed=z['allowed'],age=(z['check_ns']-z['capture_earliest_ns'])/1e6,read_ms=(z['guest_receive_ns']-z['guest_request_ns'])/1e6)for z in read(t/'gate-during-transport.json')if z['task']=='FollowRoute']
  d['navigation']=dict(nav,gates=gates)
  d['cycles']=cpu87(t)
  series.append(q);extra.append(d)
 return series,extra

def reference110():
 f=st['fixed92']
 assert sha(f['summary'])==f['summary_sha'] and sha(f['comparison'])==f['comparison_sha']
 ref=read(f['summary'])
 rows=[]
 for r in f['records'][2:]:
  p=B/r['directory']/'v92-reviewed.json'
  assert sha(p)==r['review_sha256'];rows.append(read(p))
 actual=aggregate87(rows)
 assert len(actual)==35 and set(actual)==set(range(185,220))
 for k,z in actual.items():
  prior=ref['metrics'][str(k)]
  assert abs(z-prior['value'])<1e-10
  assert all(abs(float(refs[k][g])-prior['comparison'][g]['base'])<1e-10 for g in groups)
 return ref
def table110(data,keys):
 return '\n'.join('| '+' | '.join(map(str,line))+' |' for line in [keys,['---']*len(keys),*data])
def held_here_or_lock(scope,path):
    # lease98 already leases every existing P/*/validation.lock.
    # Require the exact device, inode, and our PID. Take new locks normally.
    import os
    inode=path.stat()
    for line in Path('/proc/locks').read_text().splitlines():
        v=line.split()
        if len(v)<6 or v[1:5]!=['FLOCK','ADVISORY','WRITE',str(os.getpid())]:continue
        a,b,i=v[5].split(':')
        if (int(a,16),int(b,16),int(i))==(os.major(inode.st_dev),os.minor(inode.st_dev),inode.st_ino):
            return
    fcntl.flock(scope.enter_context(path.open('r')),fcntl.LOCK_EX|fcntl.LOCK_NB)

def export110():
 import io,csv,runpy
 J=pc/'deadline-v132a'
 util=runpy.run_path(str(pc/'parallel-runner-v98.py'))
 with contextlib.ExitStack() as stack:
  util['lease98'](stack)
  for path in [J/'owner.lock',D92/'validation.lock',pc/'s4-v132a/validation.lock']:
   held_here_or_lock(stack,path)
  assert read(pc/'state.json')==st
  q=st['core132a']
  assert q['phase']=='formal_audit_pending' and len(q['records'])==12
  events=[json.loads(line) for line in (J/'events.jsonl').read_text().splitlines()]
  assert events[-1]['phase']=='ten_completed'
  assert [r['ordinal'] for r in events if r['phase']=='reviewed' and r['directory'].startswith('D2-formal-')]==list(range(1,11))
  ref=reference110()
  series,extra=inspect87()
  assert len(series)==len(extra)==10
  for a in series:
   t=B/a['directory']
   assert read(t/'kernel-transition.json')['observed']==q['kernel']
   assert read(t/'seed-storage.json')['top_sha256']==q['seed']
   assert a['checks']['joint_frame'] and len(a['joint_frame']['retreat'])==4 and sha(t/'joint-depth-v132.jsonl')==a['joint_frame']['sha']
   assert len(a['release_reads'])==2 and len(a['close'])==2
   assert a['passed'] and a['physical']['strict_pass']
  vfy=[x for r in series for x in r['entry_scope'] if x['task']=='VerifyGrasp']
  assert len(vfy)>=20 and all(r['margin_ms']>0 and r['stable_ms']>=500 for r in vfy)
  request_delay=[z['before_ms']+z['setup_ms']for z in vfy]
  vals=aggregate87(series)
  chart,counts=compare87(vals,ref)
  best={}
  for k,r in chart.items():
   if r['direction']=='记录':
    best[k]=dict(group='—',base=None,delta=None,verdict='记录');continue
   v0=(max if r['direction']=='高优'else min)(r['comparison'][g]['base']for g in groups[1:4])
   gs=[g for g in groups[1:4]if r['comparison'][g]['base']==v0]
   best[k]=dict(group='/'.join(gs),**r['comparison'][gs[0]])
  totals=collections.Counter(x['verdict']for x in best.values())
  counts['StarryOS最佳']=totals
  data=[];fmt=io.StringIO()
  tags=groups+['v92a']
  writer=csv.writer(fmt,lineterminator='\n')
  writer.writerow(['行号','指标','单位','方向','设计要求','v132a','最佳 StarryOS 单组','最佳原值','相对最佳差值','结论']+[t+post for t in tags for post in ('','差值','结论')])
  for k in range(185,220):
   r=chart[k];w=best[k];cmp=r['comparison']
   writer.writerow([k,r['metric'],r['unit'],r['direction'],r['goal'],r['value'],*list(w.values())]+[cmp[g][j] for g in tags for j in ('base','delta','verdict')])
   data.append([k,r['metric'],r['unit'],f"{r['value']:.4f}",*[f"{cmp[g]['base']:.4f}" for g in tags],w['verdict']])
  d=Path('docs')
  comp=d/'StarryOS_满载固定四步35项对比_v132a.csv'
  report=d/'StarryOS_满载固定四步10轮复验_v132a.md'
  summary=V/'s4-complete-v132a.json'
  behind=[n for n,v in best.items() if v['verdict']=='落后']
  records=q['records'][2:]
  assert len({i for r in records for i in r['executions']})==40
  proof=[[a['summary']['group_round'],*[round(a['summary'][k],3)for k in ('elapsed_s','ttfm_s','lift_mm','final_xy_mm','held_s','settled_s')],a['counts']['jobs_completed'],a['counts']['buffer_imported_objects'],'、'.join(a['summary']['executions'])]for a in series]
  n600=sum(r['elapsed_s']<=600 for r in records)
  summary_data=dict(tag='v132a',stage='formal_reviewed',records=records,metrics=chart,counts=counts,extra=extra,star_best=best,still_behind=behind,passed=10,count=10,n600=n600,seed=q['seed'],kernel=q['kernel'],finished=stamp())
  text=f"""# 满载固定四步同盘正式复验 v132a

使用 v97f 原内核和 v120a 系统盘。v126a 前两轮通过，第 3 轮撤离图像帧龄上界 1828.289 毫秒，门控拒绝，随后 7 轮未启动。v129a 已登记的预算线程不允许设置普通优先级，资格机制未通过。v132a 恢复原盘，仅为关节轨迹单帧图像按每段最多 4096 字节、目标间隔 4 毫秒发送。第一帧先发送，第二帧由相机独立发布后校验完整内容。v117a 第五轮首次双帧过期，恢复后 26 条指令，前四轮通过，余下五轮未提交。v114a 满载资格帧超龄，恢复后共 26 条物理指令，未进入正式。v114a 将宿主端原 25 Hz 采样器移到独立进程，与任务回执解析分开，沿用相同观测和判据。v112c 前 2 轮通过，第 3 轮四步完成，末尾采样间隔 532.919 毫秒超过 500 毫秒，按失败保留，余下 7 轮未提交。旧的双箱结果未计入新版。仅统计这次独立登记的整批 10 轮。上一版 v110a 的第 2 轮在独立抓取验证超时，旧批次完成 1/2 次尝试，剩余 8 轮未发起。原版 3 秒求解，1 个虚拟处理器，4096 二进制兆字节内存。S4 指浏览器、处理器、缓冲区和规划四种干扰同时启用。本项为固定四步搬运，自然语言搬运另计。两次资格试验排除在正式统计之外。

严格通过 10/10，实际完成 10/10，600 秒内 {n600}/10。整箱中位和最慢为 {vals[189]:.3f}、{vals[190]:.3f} 秒。水平落点误差中位和最大为 {vals[197]:.3f}、{vals[198]:.3f} 毫米。相对 Fair、Opt1、Opt2 中各项最佳值，领先 {totals['领先']} 项、持平 {totals['持平']} 项、落后 {totals['落后']} 项，{totals['记录']} 项只记录。落后项行号为 {behind}。

全部 {len(vfy)} 次独立抓取验证均采用入口调度。预算开始至首次请求的中位与最慢时间为 {statistics.median(request_delay):.3f} 和 {max(request_delay):.3f} 毫秒，最小读取余量 {min(z["margin_ms"]for z in vfy):.3f} 毫秒。原 1500 毫秒预算与连续 500 毫秒稳定要求均保留。

Fair 为同规格 StarryOS 基线，Opt1 和 Opt2 为单项优化，Opt1+Opt2 列为历史联合组。v92a 为前版固定搬运。P50 取中位数，P99 按最近秩计算，十轮时取最大值。单位 s 为秒，mm 为毫米。首动表示提交至首次实际动作。保持时间为抬升后的连续双侧接触。表中数值已舍入，结论按原精度计算。单项领先不代表统计显著。

{table110(proof,['轮','整箱秒','首动秒','抬升毫米','误差毫米','保持秒','释放后稳定秒','完成作业','缓冲导入','执行编号'])}

{table110(data,['行','指标','单位','v132a',*tags,'相对最佳'])}

[原值与逐组差值]({comp.name})。每轮均核查 24 条物理命令、四个执行编号、物理轨迹、双侧接触、抬升、释放、落点、内核任务、原始四类干扰及宿主连续性。证据索引在 {summary}。
"""
  assert not any(p.exists()for p in [comp,report,summary])
  write_once(summary,summary_data);write_once(report,text);write_once(comp,'\ufeff'+fmt.getvalue())
  assert len(list(csv.DictReader(comp.open(encoding='utf-8-sig'))))==35
  for k,p in [('summary',summary),('report',report),('comparison',comp)]:
   q[k]=str(p);q[k+'_sha']=sha(p)
  q.update(phase='complete_reviewed',pending=None)
  st.update(updated=stamp(),status='core132a_complete_reviewed',next_step='继续同版空载和携物急停、故障。')
  atomic(pc/'state.json',st)
  print(stamp(),totals,n600,vals[189],vals[197],behind)
if __name__=='__main__':export110()
