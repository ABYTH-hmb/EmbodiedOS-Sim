from pathlib import Path
import os,sys,runpy,time,json,csv,hashlib,collections,math,statistics,datetime as dt
C=Path(__file__).resolve().parent.parent;B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';Q=W/'ce-validation';S=Path('scripts/bench');Doc=Path('docs');K=P/'kernel-ack-v89a';A=K/'tgoskits'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
def csvr(f):
 with f.open(encoding='utf-8-sig')as h:return list(csv.DictReader(h))
def savecsv(f,rows):
 with f.open("w",encoding="utf-8-sig",newline='')as fp:
  writer=csv.DictWriter(fp,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def save(f,obj):
 tmp=f.with_suffix(f.suffix+'.new');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2));tmp.replace(f)
def now():return dt.datetime.now().astimezone().isoformat(timespec='seconds')

import io
D=C/'formal-241';m=read(C/'已锁版.json');keyset=['Linux','Fair','Opt1','Opt2','Opt1+Opt2'];series=[318,319,320,321,418]
def once(p,value):
 if p.exists():assert p.read_text()==value
 else:
  with p.open('x')as h:h.write(value)
def table(p,rows):
 b=io.StringIO();w=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator=chr(10));w.writeheader();w.writerows(rows)
 once(p,chr(0xfeff)+b.getvalue())
import statistics as st


def check(g,p,ordinal):
 out=p.parent;root=out.parent.parent;h=read(p);native=read(out/'native.json')
 start=read(root/'formal-start.json')
 assert h['formal'] and h['group']=='Opt1+Opt2' and h['group_round']==ordinal and h['ability']=='SetOpening'and h['load']=='idle'
 assert h['passed'] and h['status']=='succeeded' and all(v for k,v in h.items()if k.endswith('_ok'))
 assert (h['setup_position_m'],h['target_position_m'],h['maximum_force_n'])==(0,.03,60)
 assert h['kernel']==start['kernel'] and h['scene']==start['scene'] and h['generation']==start['generation']
 if g=='v236':assert h['kernel']==m['kernel']and start['resources']==m['resources']
 else:assert start['resources']==dict(m['resources'],vcpu=1)
 for f,field,target in [('setup.json','setup_invocation',0),('api.json','invocation',.03)]:
  r=read(out/f);d=r['debug'];a=d['result']['tool_states']
  assert r['status']=='succeeded' and r['debug_id']==d['invocation_id']==h[field] and len(a)==2
  for side in ('left','right'):
   q=a['component://tool/'+side];assert q['reached_target']and not q['sensor_fault'] and q['target_position']==target
 assert d['framework_task_id']==h['framework_task'] and h['invocation']!=h['setup_invocation']
 lo,hi=native['begin_ns'],native['end_ns']
 assert not native['scheduler'] and native['before']['registered']==native['after']['registered']==0
 posts=[json.loads(x)for x in(root/'host-command-receipts.jsonl').read_text().splitlines()if lo<=json.loads(x)['received_ns']<=hi]
 assert posts==native['posts']and len(posts)==h['host_commands']==2 and sorted(x['command']for x in posts)==[h['invocation']+':tool:0',h['invocation']+':tool:1']
 assert all(x['scene']==h['scene'] and x['generation']==h['generation']for x in posts)
 trace=[json.loads(x)for x in(out/'trajectory.jsonl').read_text().splitlines()]
 assert len(trace)==h['trajectory_samples'] and trace[0]['t_ns']<=lo<hi<=trace[-1]['t_ns']
 assert all(y['t_ns']>=x['t_ns']for x,y in zip(trace,trace[1:]))
 assert all(x['instance_id']==h['scene']and x['generation']==h['generation']and x['left_contact']is False and x['right_contact']is False for x in trace)
 row=dict(group=g,ordinal=ordinal,execution=h['invocation'],framework_task=h['framework_task'],setup=h['setup_invocation'],elapsed_ms=h['elapsed_s']*1000,wall_ms=(hi-lo)/1e6,frames=len(trace),command_count=len(posts),scheduler_callbacks=len(native['scheduler']),source=str(p),result_sha=sha(p),trajectory_sha=sha(out/'trajectory.jsonl'),native_sha=sha(out/'native.json'),setup_sha=sha(out/'setup.json'),api_sha=sha(out/'api.json'))
 for side in ('left','right'):
  k=side+'_tote_clamp_joint';first=trace[0]['joints'][k];last=trace[-1]['joints'][k]
  assert h['motion'][side]==dict(start_m=first,end_m=last,displacement_m=last-first)
  assert abs(first)<=.003 and last-first>=.020 and abs(last-.030)<=.003
  row.update({side+'_first_mm':1000*first,side+'_last_mm':1000*last,side+'_delta_mm':1000*(last-first),side+'_error_mm':1000*abs(last-.03)})
 row['max_error_mm']=max(row['left_error_mm'],row['right_error_mm'])
 row['min_delta_mm']=min(row['left_delta_mm'],row['right_delta_mm'])
 for k,v in native['before'].items():
  if k.startswith(('smp_ai_','sc_pf_','smp_sensor_','jobs_')):row[k]=native['after'][k]-v
 return row
def main(n):
 if not n:
  labels=[x for x in csvr(D/'能力实验-正式目录与轮次映射.csv')if x['load']=='idle' and x['case']=='SetOpening']
  old=[check('原联合',B/x['reference']/'result.json',int(x['round'])) for x in labels];assert len(old)==30
  print('original',len(old),min(x['min_delta_mm']for x in old),max(x['max_error_mm']for x in old));return
 assert 14<=n<=36
 allrows=csvr(D/f'空闲能力-前{n}目录逐项复核.csv');selected=[x for x in allrows if x['case']=='SetOpening']
 assert len(selected)==sum(5 for i in (14,15,20,21,26,27)if i<=n)
 out=[];seen=set()
 for r in selected:
  for g,f in [('原联合','prior_'),('v236','')]:
   y=check(g,Path(r[f+'source']),int(r['ordinal']))
   assert y['result_sha']==r[f+'sha256']and y['execution']==r[f+'invocation'] and y['execution']not in seen and y['setup']not in seen
   seen.update([y['execution'],y['setup']]);out.append(y)
 dest=D/f'空闲夹爪-前{n}目录复核'
 fields=sorted(set().union(*(r.keys()for r in out)))
 table(dest.with_suffix('.csv'),[{k:r.get(k,'')for k in fields}for r in out])
 lines=[f'# 空闲夹爪开合复核（每组 {len(selected)} 次）','',
 '每次先将左右两侧夹爪复位至 0 毫米，再以最大力 60 牛顿发出 30 毫米开度命令。只统计第二次调用。每侧的初始位置绝对值和最终目标误差均不得超过 3 毫米，实际行程均不得小于 20 毫米。整段物理采样都须无接触。','',
 '| 组别 | 通过 | 中位返回（毫秒） | 最慢返回（毫秒） | 两侧最小行程（毫米） | 两侧最坏误差（毫米） | 轨迹帧数 | 指令数 |',
 '|---|---:|---:|---:|---:|---:|---:|---:|']
 for g in ('原联合','v236'):
  rr=[r for r in out if r['group']==g];v=[q['elapsed_ms'] for q in rr]
  lines.append(f"| {g} | {len(v)}/{len(v)} | {st.median(v):.3f} | {max(v):.3f} | {min(q['min_delta_mm'] for q in rr):.6f} | {max(q['max_error_mm']for q in rr):.6f} | {sum(q['frames']for q in rr)} | {sum(q['command_count']for q in rr)} |")
 counts={k:sum(y[k]for y in rr)for k in rr[0]if k.startswith(('smp_ai_','smp_sensor_','sc_pf_','jobs_'))}
 lines+=['','两版每次均核验独立的复位与测量执行号、框架任务号、左右各一条主机命令、场景代次和轨迹。此处为无物体开合，不能据此证明载物抓取、抬升或释放成功。按原判据，该项不要求调度回调，实测回调为零。', '',
 '当前版在调用窗口中有增量的内核计数为 '+('、'.join(f'`{k}` {q}' for k,q in counts.items()if q)or'无')+'。两组存在核数差异。','',f'[逐轮实测和来源]({dest.name}.csv)']
 once(dest.with_suffix('.md'),'\n'.join(lines)+'\n');print('\n'.join(lines[6:8]));print({k:v for k,v in counts.items()if v})
if __name__=='__main__':main(int(sys.argv[1]))
