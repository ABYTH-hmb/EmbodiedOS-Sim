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

D=C/'formal-241'
def update():
 m=runpy.run_path(str(D/'start.py'));a=m['matrix']();done={}
 while True:
  t,p=m['choose'](a,done)
  if t is None:break
  assert t['id'] not in done
  done[t['id']]=t
 status=[]
 for key in dict.fromkeys(t['stage']for t in a['slots']):
  slots=[t for t in a['slots'] if t['stage']==key]
  status.append(dict(stage=key,cells=len({i for t in slots for i,_,_ in t['refs']}),directories=len(slots),decisions=sum(len(t['refs']) for t in slots),static_ready=sum(t['id']in done for t in slots)))
 savecsv(D/'适配清单.csv',status)
 save(D/'static-status.json',dict(updated=now(),meaning='stage dispatch only, not run or scored',ready_stages=sum(x['directories']==x['static_ready']for x in status),directories=len(done),decisions=sum(len(t['refs'])for t in done.values()),remaining=[x['stage']for x in status if x['directories']!=x['static_ready']]))
 print(read(D/'static-status.json'))
if __name__=='__main__':update()
