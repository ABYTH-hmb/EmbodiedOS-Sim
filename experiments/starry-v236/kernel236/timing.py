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


D=C/'kernel236'
n=max(i for i in range(1,6) if (D/('metrics-%d.json'%i)).exists())
rows=[]
for x in csvr(D/('rounds-%d.csv'%n)):
 if int(x['run'])>n:continue
 b=B/x['directory']/'box-01'
 f=next(r for r in read(b/'gate-window.json')if r['task']=='LocateObject')
 j,=[r for r in read(b/'scheduler-window.json') if r['scope']=='reservation' and r['invocation']==f['invocation']]
 t=[j['start_ns'],f['guest_request_ns'],f['guest_receive_ns'],f['buffer_begin_ns'],f['buffer_end_ns'],f['depth_validated_ns'],f['check_ns'],j['end_ns']]
 assert t==sorted(t) and f['invocation']==x['invocation']
 a=read(b/'after.json');z=read(b/'before.json')['counters']
 idx=[i for i in range(4)if a.get('diag%d_tid'%i)==j['tid'] and z.get('diag%d_tid'%i)==0]
 assert len(idx)<=1
 data=dict(版本=x['group'],轮=x['run'],首次放行=f['allowed'],首帧年龄上界=round(f['age_upper_ns']/1e6,3),定位总时长=round((t[-1]-t[0])/1e6,3))
 for label,y,w in zip(['预约开始至发请求','请求至收帧','收帧至缓冲开始','图像缓冲','深度校验','校验至门控','门控至预约结束'],t,t[1:]):
  data[label]=round((w-y)/1e6,3)
 data.update(线程实际计费=round((j['after_cpu_ns']-j['before_cpu_ns'])/1e6,3),预算耗尽=int(x['cbs']),缺页计数=a['diag%d_pf'%idx[0]] if idx else '',调用号=f['invocation'])
 rows.append(data)
assert len(rows)==4*n
savecsv(D/('首次定位分段-%d.csv'%n),rows)
print([(x['轮'],x['预约开始至发请求'],x['深度校验'],x['门控至预约结束'],x['定位总时长'])for x in rows if x['版本']=='236'])
