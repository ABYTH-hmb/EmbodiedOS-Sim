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


d=C/'formal-241'
def inspect_pair(t,rec,name):
 a=read(t/(name+'-reviewed.json'));rel=read(t/'exp_a/scene-release.json')
 assert rel['scene_released'] and rel['guest_released'] and a['passed'] and all(a['checks'].values())
 assert rec['strict']==rec['physical']==2 and rec['prefix']==len(set(rec['executions']))==8
 if name=='v209a':
  hw=read(t/'exp_a/measured-vcpus.json')
  assert hw['vcpu_handles']==['0','1'] and hw['kvm_device_open'] and hw['kvm_vm_open']
 for i,b in enumerate(rec['boxes'],1):
  root=t/('box-%02d'%i);box=root/'transport/round-01';live=read(box/'result.json')['s3_live_ai']
  assert live['model']=='deepseek-flash' and live['observed_workflow_status']==live['status']=='completed'
  with (box/'s3-trajectory.jsonl').open('rb')as f:
   f.seek(-min(f.seek(0,2),16384),2);last=json.loads(f.read().splitlines()[-1])
  assert last['tote_observed'] and not last['left_contact'] and not last['right_contact']
  xy=math.dist(last['tote_pos'][:2],last['slot_pos'][:2])*1000
  assert abs(xy-b['final_xy_mm'])<.001
  g=read(root/'gate-window.json');z=next(x for x in g if x['task']=='LocateObject')
  rs=[x for x in read(root/'scheduler-window.json')if x['scope']=='reservation']
  assert all(x['age_upper_ns']<=1500000000 for x in g if x['allowed'])
  assert read(root/'s4-box-audit.json')['verified'] and z['buffer_released'] and z['size']>0
  m=[x for x in g if x['boundary']=='motion'];sent=[x for x in m if x['allowed']];blocked=[x for x in m if not x['allowed']]
  assert len(sent)==24 and all(x.get('runtime_ack') for x in sent) and all(x.get('hold_confirmed') and not x.get('runtime_ack') for x in blocked)
  v=a['boxes'][i-1];tm=v['timing'];obs=v['observables']
  before=read(root/'before.json')['counters'];after=read(root/'after.json')
  delta={k:after[k]-before[k] for k in after if k.startswith(('sc_pf_','smp_ai_','smp_sensor_'))}
  yield dict(pair=rec['pair'],box=i,model=live['model'],calls=b['model_calls'],plan=tm['start_to_ready_s'],first=tm['start_to_first_motion_s'],seconds=b['elapsed_s'],xy=xy,dual=obs['dual_above_80mm'],clear=obs['clear'],lift_mm=b['max_lift_m']*1000,held=b['held_s'],settled=b['settled_s'],first_ms=(z['depth_validated_ns']-z['buffer_end_ns'])/1e6,first_ok=z['allowed'],age=z['age_upper_ns']/1e6,holds=len(blocked),max_age=max(x['age_upper_ns'] for x in g)/1e6,charge_ms=sum(x['after_cpu_ns']-x['before_cpu_ns']for x in rs)/1e6,exhaust=sum(x['after_cbs_exhaustions']-x['before_cbs_exhaustions']for x in rs),ids=b['execution_ids'],directory=t.name,**delta)

def report():
 rows=[];ids=set();passed=[];failed=[]
 for i in range(1,6):
  p=d/'accepted'/('chain-s4-%03d.json'%i)
  if not p.exists():break
  q=read(p);t=B/q['directory']
  assert q['verified'] and q['formal'] and q['released'] and q['kernel'].startswith('5541b1886edefa4f') and q['results'][0][:2]==[25,i]
  if not q['results'][0][2]:failed.append(i);continue
  rec=read(d/'proofs'/(q['dispatch']+'.json'))['review']
  assert rec['directory']==t.name and rec['pair']==i and not ids.intersection(rec['executions'])
  ids.update(rec['executions']);passed.append(i)
  rows.extend(inspect_pair(t,rec,'v209a'))
 n=len(passed)+len(failed)
 if not rows:print('暂无通过整对');return
 assert len(rows)==2*len(passed)
 base=csvr(C/'s4-242/整对通过逐箱-5.csv')
 lines=['# 正式 S4 满载自然语言连续双箱','',f'{now()}，仅统计已归档回执。整对严格通过 {len(passed)}/{n}，未通过序号 {failed}。逐箱性能仅比较双方首次都通过的同序整对，剔除资格重测。不同对照可用序号可能不同。单核与双核资源不同。','', '| 对照 | 对序号 | 版本 | 每箱平均 s | 平面误差均值 mm | 首次深度校验中位 ms |','|---|---|---|---:|---:|---:|']
 for g in ('单核','原双核','v236'):
  old=[x for x in base if x['group']==g and x['retest']=='False' and int(x['n'])in passed]
  seq=sorted({int(x['n']) for x in old})
  if not seq:continue
  for name,ds in [('历史或资格',old),('双核正式',[r for r in rows if r['pair']in seq])]:
   assert len(ds)==len(seq)*2
   vals=[(statistics.median if k=='first_ms'else statistics.mean)(float(x[k])for x in ds)for k in ('seconds','xy','first_ms')]
   lines.append('| '+g+' | '+str(seq)+' | '+name+' | '+' | '.join('%.3f'%y for y in vals)+' |')
 lines+=['','| 对 | 箱 | 首次方案 s | 首次动作 s | 整箱 s | 抬升 mm | 双侧接触样本 | 落点 mm | 最大帧龄 ms | 运动阻断次数 |','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
 for r in rows:lines.append('| {pair} | {box} | {plan:.3f} | {first:.3f} | {seconds:.3f} | {lift_mm:.2f} | {dual} | {xy:.3f} | {max_age:.2f} | {holds} |'.format(**r))
 lines+=['','每箱复核真实模型终态、抬升超过 80 毫米后的双侧接触、末帧脱离与坐标、运动门控、负载、双核硬件及释放。CSV 含执行号、计费、耗尽与内核计数增量。失败的整对单独复核，不用通过箱替代失败结果。']
 savecsv(d/f'正式满载双箱-{n}.csv',rows)
 (d/f'正式满载双箱-{n}.md').write_text('\n'.join(lines)+'\n')
 print('\n'.join(lines[:12]))
if __name__=='__main__':report()
