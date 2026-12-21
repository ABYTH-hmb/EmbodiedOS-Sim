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

D=C/'formal-241';rows=[];ids=set();miss=[]
for f in sorted((D/'accepted').glob('stop-loaded-*.json')):
 q=read(f);p=D/'proofs'/(q['dispatch']+'.json')
 assert sha(p)==q['evidence'][str(p)] and q['formal'] and q['released'] and q['verified']
 proof=read(p);x=proof['record'];y=proof['reference'];t=B/q['directory'];e=t/'loaded-stop';g=read(e/'gate-window.json')
 assert x['execution']==q['execution'] and x['accepted134']==q['results'][0][2]
 assert x['execution'] in x['executions'] and not ids.intersection(x['executions']);ids.update(x['executions'])
 rel=read(t/'exp_a/scene-release.json');assert rel['scene_released'] and rel['guest_released']
 if x.get('preparation_failed'):
  assert not x['passed'] and x['stop_mm'] is None and not (e/'stop-intent.json').exists()
  miss.append(dict(n=x['group_round'],passed=False,execution=x['execution'],directory=t.name,reference_ok=y['accepted134'],reason=x['analysis']))
  continue
 b=read(e/'before.json');a=read(e/'after.json');c={k:a[k]-b['counters'][k] for k in a if k.startswith(('smp_ai_','sc_pf_')) or k in ('smp_sensor_primary','smp_sensor_frames','smp_sensor_failures')}
 trace=e/'carry.jsonl';r=[json.loads(l)for l in trace.read_text().splitlines()if l.strip()]
 both=sum(bool(i['left_contact'] and i['right_contact'])for i in r)
 height=min((i['tote_pos'][2]-b['initial_z'])*1000 for i in r)
 assert len(r)==x['carry_n'] and both==x['both'] and abs(height-x['min_lift_mm'])<0.001
 assert all(v['t_ns']>u['t_ns']for u,v in zip(r,r[1:]))
 rows.append(dict(n=x['group_round'],passed=x['accepted134'],reference_ok=y['accepted134'],stop_mm=x['stop_mm'],reference_mm=y['stop_mm'],hold_mm=x['hold_mm'],peak_mm=x['peak_after_hold_mm'],ack_ms=x['ack_ms'],ref_ack_ms=y['ack_ms'],effect_ms=x['effect_ms'],status=x['final_status'],carry_n=len(r),both=both,min_lift_mm=height,final_lift_mm=x['final_lift_mm'],charged_ms=x['budget_cpu_ms'],exhaust=x['budget_delta'],gates=len(g),blocked=sum(not j['allowed'] for j in g),max_age_ms=max(j['age_upper_ns'] for j in g)/1e6,ids=x['executions'],directory=t.name,trace_sha=sha(trace),**x['counts'],**c))
n=len(rows)+len(miss);assert 0<n<=10
savecsv(D/f'携物时序-{n}.csv',rows)
if miss:savecsv(D/f'携物未触发-{n}.csv',miss)
avg=lambda k:statistics.mean(r[k]for r in rows)
total=lambda k:sum(r[k]for r in rows)
lines=['# 携物急停逐轮复核','',f"前 {n} 轮严格通过 {total('passed')} 轮。实际触发 {len(rows)} 轮，平均停车 {avg('stop_mm'):.3f} 毫米，平均回执 {avg('ack_ms'):.2f} 毫秒。单核在这 {len(rows)} 个相同序号中通过 {total('reference_ok')} 轮，平均停车 {avg('reference_mm'):.3f} 毫米，平均回执 {avg('ref_ack_ms'):.2f} 毫秒。距离和耗时只比较两组均有实测值的同序轮次，含有实测值的失败轮。未触发的试次保留为流程失败，缺测值不填零。",'',
'|轮|通过|停车毫米|保持后峰值毫米|回执毫秒|生效毫秒|双侧接触样本|最低抬升毫米|计费毫秒|耗尽次数|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
for r in sorted(rows+miss,key=lambda v:v['n']):
 if 'reason' in r:
  lines.append('|%d|抓取中断|缺测|缺测|缺测|缺测|缺测|缺测|缺测|缺测|'%r['n'])
  continue
 lines.append('|%d|%s|%.4f|%.4f|%.2f|%.2f|%d/%d|%.2f|%.3f|%d|'%(r['n'],'是'if r['passed']else '否',*[r[k]for k in ('stop_mm','peak_mm','ack_ms','effect_ms','both','carry_n','min_lift_mm','charged_ms','exhaust')]))
lines+=['',f"按携物轨迹复算，双侧接触 {total('both')}/{total('carry_n')} 个样本。急停终态应保持持箱，释放和落点不适用。试次结束后另行核实场景和虚拟机已释放。",'',f"在实际触发的 {len(rows)} 轮中，视觉第一核 {total('smp_sensor_primary')}/{total('smp_sensor_frames')} 帧，加速任务迁移 {total('smp_ai_moved')} 次，恢复 {total('smp_ai_restored')} 次。内核累计视觉拒绝计数增量 {total('vision_frame_rejects')}，逐条门控日志中拒绝 {total('blocked')}/{total('gates')}。两种记录的覆盖范围需分别核对，不能直接等同。",'',f'[逐轮计数、轨迹摘要和执行号](携物时序-{n}.csv)']
lines+=['','## 同序对照与极端值影响','',f"把抓取中断也算入流程失败，双核通过 {total('passed')}/{n}，同序单核通过 {sum(int(r['reference_ok'])for r in rows+miss)}/{n}。下表的每行使用两组相同序号，回执指发出请求至得到确认的时间，与实际停稳时间分开。",'',
'|样本范围|序号|双核停车毫米|单核停车毫米|双核回执毫秒|单核回执毫秒|','|---|---|---:|---:|---:|---:|']
for title,subset,fn in [('已触发，均值',rows,statistics.mean),('已触发，中位数',rows,statistics.median),('双方严格通过，均值',[r for r in rows if r['passed'] and r['reference_ok']],statistics.mean)]:
 if not subset:continue
 lines.append('|%s|%s|%.3f|%.3f|%.2f|%.2f|'%(title,'、'.join(str(r['n'])for r in subset),*[fn(r[k] for r in subset)for k in ('stop_mm','reference_mm','ack_ms','ref_ack_ms')]))
for r in rows:
 if r['n']==5 and not r['reference_ok']:
  lines+=['',f"单核第 5 轮停车 {r['reference_mm']:.3f} 毫米、回执 {r['ref_ack_ms']:.2f} 毫秒，明显抬高均值。该轮保留在全部已触发统计中。双方严格通过的子集只用于检查结论是否依赖失败轮，不能代表总体可靠性。"]
(D/f'携物时序-{n}.md').write_text('\n'.join(lines)+'\n')
if miss:
 with (D/f'携物时序-{n}.md').open('a')as fp:fp.write(f'\n[未触发记录](携物未触发-{n}.csv)\n')
print(lines[2]);print('\n'.join(lines[-5:]))
