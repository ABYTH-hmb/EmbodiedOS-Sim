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

import contextlib,fcntl,shutil
O=C/'s4-242';Z=O/'failure-r2';N=R/'nl238';D=P/'chain-v242a';A=W/'postcompare-chain-v242a.json';m=runpy.run_path(str(R/'relay142.py'))
def change(text,a,b):
 assert text.count(a)==1,(a[:30],text.count(a))
 return text.replace(a,b)
def route(x):
 return x.replace('v238a','v242a').replace('run238.py','run242.py').replace('check238.py','check242.py').replace('observer238.py','observer242.py')
def generate(r):
 original=read(r['order']);book=read(r['order']);scripts={}
 assert sha(r['order'])==r['order_sha']==read(N/'armed.json')['order']
 assert len(r['records'])==1 and r['phase']=='audit_pending'and r['last']['released']
 assert read(Z/'receipt.json')['directory']==r['last']['directory'] and not read(Z/'receipt.json')['strict_pair']
 assert r['kernel']==read(R/'nl236/registration.json')['kernel']
 for k,h in r['sealed'].items():
  old=Path(k);new=Path(route(k))
  if new==old or old.suffix=='.json':continue
  assert old.suffix in ('.py','.sh') and sha(old)==h and not new.exists()
  text=route(old.read_text()).replace('v242a-reviewed.json','v238a-reviewed.json')
  if old.name=='audit_pair.py':
   text=change(text,"exec(compile(wire,'archived-wire-92.py','exec'))", """# An initial frame pass is not a dispatch. Never credit a missing receipt.
assert wire.count("and g['runtime_ack']")==1
wire=wire.replace("and g['runtime_ack']", "and g.get('runtime_ack') is True, 'strict paired motion requires actual dispatch acknowledgement; check final geometry and hold'")
exec(compile(wire,'archived-wire-92.py','exec'))""")
  if old.name=='check238.py':
   text=change(text,"  proof['frames']=", """  assert not set(ids).intersection(i for b in read(P/'chain-v242a/failure-r2.json')['boxes']for i in b['execution_ids'])
  proof['frames']=""")
  if new.suffix=='.py':compile(text,str(new),'exec')
  scripts[new]=text
 assert len(scripts)==16 and R/'check242.py'in scripts
 book.update(version='v242a',registered=now())
 for i,x in enumerate(book['runs'],1):
  assert x['pair']==i and x['kernel']==r['kernel']and x['vcpu']==2 and x['solver_seconds']==3
  if i<=1:assert x['directory']==r['records'][i-1]['directory'];continue
  x.update(directory=route(x['directory']),protocol=route(x['protocol']),registered=book['registered'],supplementary='nl-v242a')
  assert all(v==x[k] for k,v in original['runs'][i-1].items()if k not in ('directory','registered','protocol','supplementary'))
  assert not(B/x['directory']).exists()and not(Path('/tmp')/('eos-'+x['directory'][3:])).exists()
 print(len(scripts),book['runs'][1]['directory'],flush=True)
 return scripts,book
def main():
 assert __debug__ and sys.argv[1:]in (['--register'],['--check'])
 os.umask(0o077)
 with (R/'owner.lock').open('a')as lk,contextlib.ExitStack()as g:
  fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
  owner=read(R/'owner.json');assert not m['alive'](owner['pid'],owner['ticks'])
  u,s=runpy.run_path(str(R/'pair149.py'))['locked'](g)
  assert not s['current_trial']and not list(u['fm'].qemu_pids())and not(C/'PAUSE').exists()and not(C/'已锁版.json').exists()
  assert read(Z/'postcompare-state.json')==s and not D.exists()and not A.exists()
  r=s['chain238a'];scripts,book=generate(r)
  pending=N/'pending.json';ticket=read(pending)
  assert ticket['n']==2 and ticket['directory']==r['last']['directory'] and ticket['order']==r['order_sha']
  assert list(R.glob('nl*/pending.json'))==[pending] and not list((R/'pending').glob('*.json'))
  assert all(sha(k)==v for k,v in r['sealed'].items())and all(not path.exists()for path in scripts)
  assert all(sha(k)==v for k,v in read(Z/'receipt.json')['sha'].items())
  if sys.argv[1:]==['--check']:return
  D.mkdir()
  for path,text in scripts.items():
   with path.open('x')as f:f.write(text)
   if path.suffix=='.sh':path.chmod(0o700)
  put=m['put']
  put(D/'failure-r2.json',read(Z/'receipt.json'))
  put(D/'registration.json',book);put(A,book);assert sha(A)==sha(D/'registration.json')
  sealed=dict(r['sealed'])
  for p in [*scripts,D/'failure-r2.json',S/'s4_studio_browser.py',S/'studio_browser_probe.cjs',r['order']]:sealed[str(p)]=sha(p)
  s['chain238a_r2_failed']=dict(r,phase='failed_retained',released=True,archive=str(Z/'receipt.json'),receipt=sha(Z/'receipt.json'))
  r.update(phase='reviewed',released=True,order=str(A),order_sha=sha(A),sealed=sealed,continuation='v242a',failed_attempts=[dict(directory=ticket['directory'],pair=2,reason='final_safety_age_upper_1501ms_reobserved_extra_commands',passed=False,receipt=sha(Z/'receipt.json'))])
  pending.rename(N/(ticket['id']+'.failed.json'))
  put(N/'armed242.json',dict(source=sealed,created=now(),order=sha(A),original=r['failed_attempts']))
  save(O/'registration.json',read(N/'armed242.json'))
  s.update(updated=now(),status='chain238a_retry_242_ready');u['atomic'](P/'state.json',s)
if __name__=='__main__':main()
