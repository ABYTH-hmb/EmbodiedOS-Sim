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


d=C/'formal-241';s=read(P/'state.json');rows=[];ids=set();pairs=[];lines=[]
for i in range(1,6):
 f=d/'accepted'/('chain-s4-%03d.json'%i)
 if not f.exists():break
 q=read(f);t=B/q['directory'];a=read(t/'v209a-reviewed.json');r=s['chain209a']['records'][i-1]
 assert q['verified'] and q['formal'] and q['released'] and q['kernel'].startswith('5541b1886edefa4f') and q['results']==[[25,i,r['passed']]]
 assert t.name==a['directory']==r['directory'] and a['pair']==i and a['passed']==r['passed']
 assert len(a['boxes'])==len(r['boxes']) and sum(b['passed'] for b in a['boxes'])==r['strict']
 assert a['model']['fresh']==a['model']['requests'] and not a['model']['transport_errors']
 rel=read(t/'exp_a/scene-release.json');assert rel['guest_released'] and rel['scene_released']
 pairs.append(r['passed'])
 for j,b in enumerate(a['boxes'],1):
  y=b['details'];m=b['observables'];u=b['timing'];root=t/('box-%02d'%j)
  assert y['physical_success'] and y['terminal']=='completed' and m['dual_above_80mm']>0 and m['clear']>0
  assert len(set(y['execution_ids']))==4 and not ids.intersection(y['execution_ids']);ids.update(y['execution_ids'])
  gates=read(root/'gate-window.json');z=next(x for x in gates if x['task']=='LocateObject')
  assert all(x['age_upper_ns']<=1500000000 for x in gates if x['allowed'])
  zero=read(root/'before.json')['counters'];af=read(root/'after.json')
  delta={k:af[k]-zero[k]for k in af if k.startswith(('sc_pf_','smp_ai_','smp_sensor_'))}
  rs=[x for x in read(root/'scheduler-window.json')if x['scope']=='reservation']
  assert rs and all(x['registered'] and x['unregistered']for x in rs)
  row=dict(pair=i,box=j,pair_pass=r['passed'],box_pass=b['passed'],physical=y['physical_success'],plan_check=b['plan']['classification'],fail_checks=','.join(k for k,v in b['checks'].items()if not v),first_plan_s=u['start_to_ready_s'],first_motion_s=u['start_to_first_motion_s'],elapsed_s=y['elapsed_s'],xy_mm=y['final_xy_mm'],lift_mm=m['peak_mm'],dual=m['dual_above_80mm'],held_s=y['held_s'],settled_s=y['settled_s'],calls=y['model_calls'],first_depth_ms=(z['depth_validated_ns']-z['buffer_end_ns'])/1e6,max_age_ms=max(x['age_upper_ns']for x in gates)/1e6,blocked=sum(not x['allowed']for x in gates),charge_ms=sum(x['after_cpu_ns']-x['before_cpu_ns']for x in rs)/1e6,exhaust=sum(x['after_cbs_exhaustions']-x['before_cbs_exhaustions']for x in rs),workflow=y['workflow'],ids=','.join(y['execution_ids']),directory=t.name,**delta)
  rows.append(row)
  lines.append('| {pair} | {box} | '.format(**row)+('通过'if row['box_pass']else '失败')+' | {elapsed_s:.2f} | {xy_mm:.3f} | {lift_mm:.2f} | {dual} | {settled_s:.2f} | {first_depth_ms:.2f} | {max_age_ms:.2f} | {blocked} | {exhaust} |'.format(**row))
 if len(a['boxes'])==1:lines.append(f'| {i} | 2 | 未提交 | — | — | — | — | — | — | — | — | — |')
n=len(pairs);assert n and rows
savecsv(d/f'满载所有已提交箱位-{n}.csv',rows)
def total(k):return sum(r[k]for r in rows)
def median(k):return statistics.median(r[k]for r in rows)
doc=['# 正式 S4 满载双箱逐箱复核','',now()+f"。已归档 {n} 对，整对严格通过 {sum(pairs)}/{n}。按 {n*2} 个计划箱位计，物理完成 {total('physical')}，严格通过 {total('box_pass')}，未提交 {n*2-len(rows)}。DeepSeek Flash 调用 {total('calls')} 次，共 {len(ids)} 个不同执行号。以下纳入所有已提交箱位，历史对比中的耗时与误差只纳入严格通过箱。",'','| 对 | 箱 | 严格判定 | 整箱 s | 落点 mm | 抬升 mm | 双侧接触样本 | 放稳 s | 首次深度校验 ms | 最大帧龄上界 ms | 拦截数 | 预算耗尽 |','|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|',*lines,'',f"双侧接触样本取抬升超过 80 毫米的记录。已提交箱首次深度校验中位 {median('first_depth_ms'):.3f} 毫秒。主核处理 {total('smp_sensor_primary')}/{total('smp_sensor_frames')} 帧，传感器迁移和恢复各为 {total('smp_sensor_relocated')} 和 {total('smp_sensor_restored')} 次，加速任务迁移和恢复分别为 {total('smp_ai_moved')} 和 {total('smp_ai_restored')} 次。预取 {total('sc_pf_pages')} 页，错误 {total('sc_pf_errors')} 次。各箱预约调度窗口累计计费 {total('charge_ms')/1000:.2f} 秒，耗尽 {total('exhaust')} 次。预算耗尽次数反映调度活动，不能直接折算成延迟。",'','参见 [第三对失败复核](满载第三对失败复核.md) 和 [第四对失败复核](满载第四对失败复核.md)。']
(d/f'满载逐箱复核-{n}.md').write_text('\n'.join(doc)+'\n')
print(doc[2],doc[-3])
