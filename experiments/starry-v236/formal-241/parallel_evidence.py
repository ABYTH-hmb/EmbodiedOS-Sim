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

D=C/'formal-241';a=read(P/'state.json')['parallel98'];rows=[];stats=[];seen=set()
for tag in ['v135f','v237f']:
 v,=[y for y in a['history'] if y['tag']==tag]
 assert sha(v['summary'])==v['summary_sha']
 t=B/v['directory'];f=read(v['summary']);z=read(t/'measurement.json')
 assert v['formal'] and f['formal'] and all(z['checks'][k]for k in ['continuous','pressure','calls','no_motion','accel','scheduling']) and f['max_base']==0
 rel=read(t/'exp_a/scene-release.json');assert rel['guest_released'] and rel['scene_released']
 def windows(name):return {x['invocation']:x for x in read(t/(name+'-window.json'))}
 jobs=windows('scheduler');gates=windows('gate');ts=windows('parallel-time')
 for name in ['idle','s4']:
  group=f['loads'][name];assert group['n']==30
  for batch in group['rounds']:
   assert len(batch['requests'])==3
   for item in batch['requests']:
    key=item['invocation'];assert key==item['observed_invocation'] and key not in seen;seen.add(key)
    stamp=ts[key];j=jobs.get(key);g=gates.get(key);ms=item['elapsed_ms']
    assert item['task_id']==stamp['task_id'] and item['ok'] and item['business_status']=='succeeded'
    inside=(stamp['ready_ns']-stamp['request_ns'])/1e6
    isloc=stamp['task']=='LocateObject'
    assert bool(j)==bool(g)==isloc
    if isloc:
     assert j['registered']and j['unregistered']and g['allowed'] and g['buffer_released']
    rows.append(dict(version=tag,load=name,round=batch['index'],task=stamp['task'],task_id=item['task_id'],invocation=key,deadline_ms=item['budget_ms'],hit=not item['deadline_miss'],elapsed_ms=ms,service_ms=inside,external_ms=ms-inside,lock_wait_ms=(stamp['locked_ns']-stamp['lock_request_ns'])/1e6,charged_ms=(j['after_cpu_ns']-j['before_cpu_ns'])/1e6 if j else None,exhaustions=j['after_cbs_exhaustions']-j['before_cbs_exhaustions']if j else None,age_ms=g['age_upper_ns']/1e6 if g else None,buffer_ms=(g['buffer_end_ns']-g['buffer_begin_ns'])/1e6 if g else None,depth_ms=(g['depth_validated_ns']-g['buffer_end_ns'])/1e6 if g else None,after_check_ms=(j['end_ns']-g['check_ns'])/1e6 if g else None))
  subset=[x for x in rows if x['version']==tag and x['load']==name];assert len(subset)==90
  good=sum(all(j['hit']for j in subset if j['round']==i)for i in range(1,31))
  hits=sum(r['hit']for r in subset);assert (good,hits)==(group['good'],group['hits'])
  stats.append((tag,name,good,hits,*group['by_request']))
 if tag=='v237f':
  q=read(D/'accepted/parallel-001.json')
  assert q['directory']==t.name and len(q['results'])==60
  for ix,n,passed in q['results']:
   group='idle'if ix==14 else 's4';assert ix in [14,30]
   check=[w['hit']for w in rows if w['version']==tag and w['load']==group and w['round']==n]
   assert len(check)==3 and all(check)==passed
assert len(rows)==360
savecsv(D/'并发正式逐请求.csv',rows)
lines=['# 三路并发正式结果与超时分段','','单核 v135f 和双核 v237f 使用各自完整的正式试次。双核运行 v236 内核。每种负载 30 轮，规划、定位和状态查询同时发出，各自限时 1000、1000、500 毫秒。一轮的三项都按时才算该轮通过。','','|试次|负载|通过轮数|按时请求|规划|定位|状态|','|---|---|---:|---:|---:|---:|---:|']
for tag,name,good,hits,x,y,z in stats:lines.append('|%s|%s|%d/30|%d/90|%d/30|%d/30|%d/30|'%(tag,name,good,hits,x,y,z))
lines+=['','双核请求执行成功 180/180，按时 178/180，严格通过 58/60 轮。单核按时 177/180，同样通过 58/60 轮。双核满载多过 1 轮，空闲少过 1 轮。对照的处理器数量不同。','','## 与此前五组的同规格轮数对照','','|试次|空闲通过轮数|满载通过轮数|','|---|---:|---:|']
for g in ['Fair','Opt1','Opt2','Opt1+Opt2','Linux','实测']:
 vals=[next(z[g]for z in csvr(Path(v['csv']))if z['指标']=='三请求均按期' and z['负载']==k) for k in ('idle','S4')]
 lines.append('|%s|%d/30|%d/30|'%('v236 双核'if g=='实测' else g,*(round(float(x)*30/100)for x in vals)))
lines+=['','## 超时逐项复核','','服务内从客机接到请求计至结果就绪。服务外是客户端总耗时减去服务内时间，可能包括提交、传输和轮询。计费与预算耗尽仅统计有对应预约记录的定位任务。','','|版本|负载|轮|任务编号|类型|总毫秒|服务内毫秒|服务外毫秒|','|---|---|---:|---|---|---:|---:|---:|']
for r in rows:
 if not r['hit']:lines.append('|%s|%s|%d|%s|%s|%.2f|%.2f|%.2f|'%(r['version'],r['load'],r['round'],r['task_id'],r['task'],r['elapsed_ms'],r['service_ms'],r['external_ms']))
lines+=['','空闲首轮定位的预约持续 1100.60 毫秒，计费 97.85 毫秒，预算耗尽 21 次。图像缓冲处理 226.83 毫秒，深度校验 133.18 毫秒，门控放行后至预约结束还有 646.43 毫秒。帧龄上界 440.64 毫秒，未超龄。','',
'满载末轮状态查询在服务外耗时 755.24 毫秒，已经超过 500 毫秒限制。服务内仅 60.65 毫秒，申请锁到取得锁约 0.05 毫秒。同轮规划的锁等待 529.70 毫秒，属于另一个请求。现有证据不能把状态查询的服务外时间进一步归到某一环节。','',
'实测 60 帧均在第一核处理并放行，87 个加速任务均完成，其中 33 个迁移并恢复，54 个在目标核直接运行。批量准备 394 页，错误 0 次。全程底盘无位移，接触、抬升与落点不适用。','',
'[原始逐请求分段](并发正式逐请求.csv) · [完整指标](StarryOS_并发正式_五组对照_v237f_formal.csv)']
(D/'并发正式复核.md').write_text('\n'.join(lines)+'\n');print(stats);print('\n'.join(lines[14:22]))
