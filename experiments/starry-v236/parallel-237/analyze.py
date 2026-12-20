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

D=C/'parallel-237'
s=read(P/'state.json');assert not s['current_trial']
e,=[x for x in s['parallel98']['history'] if x['tag']=='v237q']
t=B/e['directory']
assert e==read(D/'accepted.json')['review'] and e['verdict']==sha(t/'priority-verdict.json') and read(t/'priority-verdict.json')['released']
assert sha(e['summary'])==e['summary_sha'] and not e['formal']
r=read(t/'exp_a/scene-release.json');assert r['guest_released'] and r['scene_released']
start=read(t/'counters-before.json');end=read(t/'counters-after.json')
raw=read(t/'direct/result.json');assert raw['sha256']==sha(t/'direct/probe.pyz')
stamps={x['invocation']:x for x in read(t/'parallel-time-window.json')}
frames={x['invocation']:x for x in read(t/'gate-window.json')}
jobs={x['invocation']:x for x in read(t/'scheduler-window.json')}
live=read(t/'formal-start.json')
assert live['kernel']==read(C/'kernel236/build/seal.json')['kernel'] and live['resources']==dict(vcpu=2,mib=4096,acceleration='kvm',solver_wall_s=3)
deltas={k:v-start[k]for k,v in end.items()if k.startswith(('smp_sensor','smp_ai'))}
assert deltas['smp_ai_failed']==0 and deltas['smp_ai_moved']==deltas['smp_ai_restored']
assert deltas['smp_sensor_restored']==deltas['smp_sensor_relocated']
observed={};rows=[]
for i in range(4):
 k='diag%d_'%i
 a={n[len(k):]:v for n,v in end.items()if n.startswith(k)}
 if a and a['tid'] and not start[k+'tid']:
  assert a['tid'] not in observed
  observed[a['tid']]=a
for mode in ('idle','s4'):
 a=raw['platform'][mode]['samples']
 assert len(a)==24
 for j in range(8):
  items=a[j*3:j*3+3];p,l,b=items;key=l['invocation']
  assert l['label'].endswith('LocateObject') and all(x['observed_invocation']==x['invocation']for x in items)
  assert [x['budget_ms']for x in items]==[1000,1000,500]
  f=frames[key];r=jobs[key];x=stamps[key];assert r['tid']==x['tid'] and r['registered'] and r['unregistered']
  assert f['buffer_released']
  assert (r['low_ns'],r['high_ns'],r['period_ns'])==(2000000,3000000,33000000)
  w=x.get('writes',[]);assert all(z['journal']=='wal' and z['sync']==2 for z in w)
  mm=lambda v:round(v/1e6,3)
  row=dict(负载=mode,轮次=j+1,线程=r['tid'],规划=round(p['elapsed_ms'],3),定位=round(l['elapsed_ms'],3),状态=round(b['elapsed_ms'],3),达标=all(not y['deadline_miss']and y['business_status']=='succeeded'for y in items),门控=f['allowed'],帧龄=mm(f['age_upper_ns']),计费=mm(r['after_cpu_ns']-r['before_cpu_ns']),耗尽=r['after_cbs_exhaustions']-r['before_cbs_exhaustions'],读帧后到门控=mm(f['check_ns']-f['guest_receive_ns']),深度校验=mm(f['depth_validated_ns']-f['buffer_end_ns']),持久化=mm(sum(q['finished_ns']-q['persist_ns'] for q in w)),持久化计费=mm(sum(q['end_cpu_ns']-q['cpu_ns'] for q in w)),定位号=key)
  u=observed.get(r['tid'])
  if u:
   row.update(缺页区间耗尽=u['pf_waits'],最长缺页区间=mm(u['pf_max_ns']))
   assert u['pf']>=u['pf_gate']
   row.update(门控前缺页=u['pf_gate'],门控后缺页=u['pf']-u['pf_gate'])
   for k,title in [('pf','缺页'),('rw','定位读写'),('sync','文件同步'),('fut','锁操作')]:
    row.update({title+'次数':u[k],title+'耗时':mm(u[k+'_ns']),title+'计费':mm(u[k+'_cpu'])})
  rows.append(row)
assert '门控前缺页'in rows[0] and len({x['定位号'] for x in rows})==16
savecsv(D/'定位逐轮.csv',rows)
lines=['# 视觉预约线程的缺页和文件同步耗时','',now()+'。v237q 在 v234 基础上为确认连续写的后续批次准备最多 15 页，单次预约上限仍为 512 页。计时单位均为毫秒。每次开机只记录最早四个传感器类调度预约，通过线程号与实际调用号匹配。预热预约排除在逐轮匹配之外，未采样的字段留空。计费指调度器记录的处理器时间。线程被抢占或等待预算补给时，实际耗时仍增长。','',
'|空闲轮|定位|计费|预算耗尽次数|门控前后缺页数|缺页耗时 / 计费|文件同步耗时 / 计费|定位读写耗时 / 计费|锁操作耗时 / 计费|持久化耗时 / 计费|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
for x in rows:
 if '门控前缺页' not in x:continue
 lines.append('|%d|%.2f|%.2f|%d|%d / %d|'%(x['轮次'],x['定位'],x['计费'],x['耗尽'],x['门控前缺页'],x['门控后缺页'])+'|'.join('%.2f / %.2f'%(x[k+'耗时'],x[k+'计费']) for k in ['缺页','文件同步','定位读写','锁操作'])+'|%.2f / %.2f|'%(x['持久化'],x['持久化计费']))
lines+=['','缺页统计覆盖用户态访问内存产生的陷入。定位读写是 pread64 和 pwrite64。文件同步包括 fsync 和 fdatasync，锁操作统计 futex 系统调用。三类系统调用可能落在持久化区间内，不可将耗时相加。','',
'空闲 %d/8、满载 %d/8 轮全部业务成功且按期。保留首轮与超时。'%tuple(sum(y['达标']for y in x)for x in [rows[:8],rows[8:]]),'','[原始分段与执行号](定位逐轮.csv)']
(D/'缺页与持久化.md').write_text('\n'.join(lines)+'\n')
delta={k:v-start[k] for k,v in end.items()if k.startswith('sc_pf_')}
save(D/'faults.json',delta)
assert delta['sc_pf_large']>0 and delta['sc_pf_errors']==0 and 0<delta['sc_pf_continued']<=delta['sc_pf_adj']
assert delta['sc_pf_pages']<=delta['sc_pf_maps']*15 and delta['sc_pf_maps']<=delta['sc_pf_adj']
with (D/'缺页与持久化.md').open('a') as h:
 h.write('\n实测期内，连续写越过已映射末页后触发 %d 次，批量映射 %d 次，共 %d 页，失败 %d 次。已采样的缺页处理区间内预算耗尽 %d 次，含调度等待的墙钟时间与线程处理器计费须分别比较。\n'%tuple(delta['sc_pf_'+k] for k in ['continued','maps','pages','errors','throttles']))
print('\n'.join(lines[6:]))
print({k:v-start[k]for k,v in end.items()if k.startswith('sc_pf_')})
