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

import fcntl
D=C/'formal-241'
def busy(f):
 with f.open('rb')as h:
  try:fcntl.flock(h,fcntl.LOCK_SH|fcntl.LOCK_NB);return False
  except BlockingIOError:return True
def alive(pid,ticks):
 f=Path('/proc')/str(pid)/'stat'
 if not f.exists():return False
 vals=f.read_text().rsplit(')',1)[1].split()
 return vals[0]!='Z' and int(vals[19])==int(ticks)
a=read(D/'matrix.json');st=read(C/'正式状态.json');o=read(R/'owner.json');s=read(P/'state.json');seal=read(C/'已锁版.json')
m=runpy.run_path(str(D/'matrix.py'));key=m['canonical'](seal)
assert seal['matrix']==m['canonical'](a) and seal['kernel']==a['kernel']
print(now(),st['phase'],st.get('slot'),st['updated'],s['current_trial'],seal['kernel'][:16])
print('owner',o['role'],o['pid'],alive(o['pid'],o['ticks']),busy(R/'owner.lock'),'status',alive(st['owner'],st['ticks']))
h=read(D/'handoff.json');print('handoff',h['phase'],h['pid'],alive(h['pid'],h['ticks']),busy(D/'handoff.lock'))
receipts={p.stem:read(p)for p in (D/'accepted').glob('*.json')}
for tag,q in receipts.items():
 assert q['slot']==tag and q['seal']==key and q['kernel']==seal['kernel'] and q['formal'] and q['released'] and q['verified']
stats=m['totals'](a,receipts)
print('scored',*(stats[k] for k in ('directories','reviewed','passed','failed','remaining')),'consistent',all(st[k]==stats[k]for k in ('directories','reviewed','passed','failed','remaining')))
for p in (D/'pending').glob('*.json'):
 ticket=read(p);print('ticket',ticket['slot'],ticket['id']==st.get('dispatch'),ticket['owner']==o['pid'],ticket['seal']==key,sha(ticket['runner'])==ticket['runner_sha'])
if s['current_trial']:
 t=B/s['current_trial']
 if (t/'formal-start.json').exists():
  r=read(t/'formal-start.json');print('started',r.get('formal'),r.get('kernel')==seal['kernel'],r.get('resources')==seal['resources'])
 if (t/'qemu-identity.json').exists():
  r=read(t/'qemu-identity.json');print('cores',r.get('vcpu_handles'),r.get('kvm_vm_open'))
 items=[p for p in t.rglob('*')if p.is_file() and 'private'not in p.name and p.suffix in ('.jsonl','.log','.json')]
 print('live',[(p.name,p.stat().st_size,int(time.time()-p.stat().st_mtime))for p in sorted(items,key=lambda p:-p.stat().st_mtime)[:4]])
for p in sorted((D/'accepted').glob('*.json'),key=lambda p:-p.stat().st_mtime)[:4]:
 q=receipts[p.stem];proof=D/'proofs'/(q['dispatch']+'.json')
 print(p.stem,len(q['results']),sum(x[2]for x in q['results']),q.get('execution'))
 if p.stem.startswith('stop-') and proof.exists():
  r=read(proof)['record'];print({k:r[k]for k in ('stop_mm','hold_mm','peak_after_hold_mm','ack_ms','effective_ms','physical_pass','schedule_ok','execution')if k in r})
if not alive(st['owner'],st['ticks']):
 print('last incident',[(p.name,read(p).get('kind'),read(p).get('frames'))for p in sorted(D.glob('incident*.json'))[-1:]])
