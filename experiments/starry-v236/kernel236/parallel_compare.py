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


O=C/'kernel236';display=[135,229,204,223,227,228,230,231,232,233,234,236]
if (C/'parallel-237/faults.json').exists():display.append(237)
items=[];lines=[];constraints={}
for n in display:
 t=B/('D2-qual-parallel-v2-v%dq-opt12-cycles-r2'%n)
 v=read(t/'priority-verdict.json');assert v['released'] and not v['formal']
 b=read(t/'formal-start.json');z=read(t/'measurement.json');p=read(t/'direct/result.json')['platform']
 checks=z['checks'];assert all(checks[k]for k in ('continuous','balanced','pressure','no_motion','scheduling','accel','calls'))
 assert p['s4']['interference_receipt']['verified'] and z['max_base_mm']==0 and z['trajectory_samples']>0
 if n>=236:assert b['kernel']==read(O/'build/seal.json')['kernel']
 seed=read(t/'formal-start.json')['seed']
 fs=lambda name:{x['invocation']:x for x in read(t/(name+'-window.json'))}
 jobs=fs('scheduler');gates=fs('gate');ts=fs('parallel-time')
 scores=[];count=ok=0;seen=set()
 for mode in ['idle','s4']:
  reqs=p[mode]['samples'];assert len(reqs)==24
  groups=0
  for i in range(8):
   batch=reqs[i*3:i*3+3];hit=True
   for x in batch:
    key=x['invocation'];assert key not in seen and x['observed_invocation']==key;seen.add(key)
    good=x['business_status']=='succeeded';timely=good and not x['deadline_miss']
    ok+=int(good);count+=int(timely);hit=hit and timely
    j=jobs.get(key);f=gates.get(key);stamp=ts[key]
    if j:
     assert (j['low_ns'],j['high_ns'],j['period_ns'])==(2000000,3000000,33000000)
     assert j['registered'] and j['unregistered']
    service=(stamp['ready_ns']-stamp['request_ns'])/1e6
    row=dict(试次=n,负载=mode,轮次=i+1,请求=stamp['task'],调用号=key,成功=good,按期=timely,总耗时=round(x['elapsed_ms'],3),服务=round(service,3),服务外=round(x['elapsed_ms']-service,3),计费=round((j['after_cpu_ns']-j['before_cpu_ns'])/1e6,3)if j else '',耗尽=j['after_cbs_exhaustions']-j['before_cbs_exhaustions']if j else '',帧龄=round(f['age_upper_ns']/1e6,3)if f else '',内核=b['kernel'],轨迹点=z['trajectory_samples'])
    items.append(row)
    if mode=='idle' and i==0 and stamp['task']=='LocateObject':first=row
   groups+=int(hit)
  scores.append(groups)
 assert len(seen)==48 and first['试次']==n
 lines.append('|v%dq|%d|%d/8|%d/8|%d/48|%d/48|%.2f|%.2f|%d|%.2f|%d|'%(n,b['resources']['vcpu'],*scores,ok,count,first['总耗时'],first['计费'],first['耗尽'],first['帧龄'],z['trajectory_samples']))
savecsv(O/'并发逐请求.csv',items)
txt=['# 双核连续写映射与三路并发对照','',now()+'。每轮同时提交规划、视觉定位和状态读取。三者分别须在 1000、1000 和 500 毫秒内成功。全表保留首轮。v135q 为单核，v229q 为原双核，v204q、v223q 为第一核视觉，v227q、v228q 增加第二核计算分工，v230q 增加缺页计时，v231q、v232q 增加连续写批量准备，v233q 仅用于请求分段诊断，v234 内核允许连续写在已准备的末页之后接续。v236 允许确认后的连续写批次最多准备 15 页。各次实测底盘位移为零，均有负载和释放记录。这里只测三路并发，未执行抓取。','','|试次|核数|空闲|满载|业务|按期成功|首次定位毫秒|线程计费毫秒|预算耗尽次数|首帧年龄上界毫秒|轨迹点|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|',*lines,'','[逐次计时及执行编号](并发逐请求.csv)。线程计费取同一预约前后运行时间之差，预算上限为每 33 毫秒 3 毫秒。服务外时间包括请求到达前与结果就绪后两段，不能单独判定为网络延迟。']
(O/'三路对照.md').write_text('\n'.join(txt)+'\n')
print('\n'.join(lines[-3:]))