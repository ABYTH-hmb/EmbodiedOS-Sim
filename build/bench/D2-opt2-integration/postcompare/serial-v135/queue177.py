"""Single-owner, opt-in follow-up. No retry of uncertain work, no takeover of live guests."""
from pathlib import Path
import os,sys,runpy,traceback,contextlib,fcntl,subprocess,time,ssl,socket
R=Path(__file__).resolve().parent.relative_to(Path.cwd())
h=runpy.run_path(str(R/'templates177.py'))
globals().update({k:v for k,v in h.items()if not k.startswith('_')})
def verify():
 arm=read(N/'armed.json')
 assert all(sha(k)==v for k,v in arm['source'].items())
 st=read(P/'state.json')
 assert m['verifyhead'](z)==read(R/'prior.json') and not st['current_trial']
 assert m['choose'](z,m['tickets'](z))[:2]==('motion',28)
 assert not list((R/'pending').glob('*.json')) and not (N/'pending.json').exists()and not (R/'nl172/pending.json').exists()
 assert st['language172']['phase']=='reviewed' and len(st['language172']['records'])==5
 assert all(k['passed']and sha(k['review'])==k['review_sha'] for k in st['language172']['records'])
 for k,v in arm['history'].items():
  assert hashlib.sha256(json.dumps(st[k]['records'],sort_keys=True).encode()).hexdigest()==v
 return st
def main():
 assert __debug__;os.umask(0o077);n=0
 with (R/'owner.lock').open('a')as l:
  fcntl.flock(l,fcntl.LOCK_EX|fcntl.LOCK_NB)
  old=read(R/'owner.json');ticks=int(Path('/proc/self/stat').read_text().split()[21])
  assert (old['pid']==os.getpid()and old['ticks']==ticks and old.get('role')=='supplement172')or not m['alive'](old['pid'],old['ticks'])
  assert not m['alive'](*z['prior'])
  put(R/'owner.json',dict(pid=os.getpid(),ticks=ticks,started=m['now'](),role='supplement177'),True)
  try:
   st=verify()
   if 'chain177a'not in st:
    m['event']('preparing',stage='supplement177',n=0)
    runpy.run_path(str(R/'regression176.py'),run_name='__main__')
    with contextlib.ExitStack()as g:runpy.run_path(str(R/'stage177.py'))['install'](g)
   st=verify()
   for n in range(1+len(st['chain177a']['records']),6):
    a=verify()['chain177a']
    assert a['phase']in ('ready','reviewed')and not a['running']and len(a['records'])==n-1
    assert sha(A)==sha(D/'registration.json')==a['order_sha']and all(sha(k)==v for k,v in a['sealed'].items())
    row=read(A)['runs'][n-1];t=B/row['directory']
    assert row['pair']==n and not t.exists() and not (Path('/tmp')/('eos-'+t.name[3:])).exists()
    with socket.create_connection(('api.deepseek.com',443),timeout=12)as sock:
     with ssl.create_default_context().wrap_socket(sock,server_hostname='api.deepseek.com')as tls:assert tls.version()
    rid='s4-177-%02d-%d'%(n,time.time_ns())
    put(N/'pending.json',dict(id=rid,n=n,directory=t.name,order=sha(A)))
    m['event']('running',stage='supplement177',n=n,slot=t.name,dispatch=rid)
    runpy.run_path(str(R/'observer177.py'))['run_with_observer'](t,[sys.executable,'-Bu',str(R/'run177.py'),str(n)])
    rec=runpy.run_path(str(R/'check177.py'))['finish'](t,n)
    (N/'pending.json').rename(N/(rid+'.json'))
    m['event']('reviewed',stage='supplement177',n=n,directory=t.name,passed=rec['passed'],timely=rec['timely'],elapsed_s=[x['elapsed_s']for x in rec['boxes']],xy=[x['final_xy_mm']for x in rec['boxes']],wire=rec['transfer'])
   assert verify()['chain177a']['phase']=='complete_reviewed'
   (N/'armed.json').rename(N/'completed.json')
  except BaseException as e:
   frames=[[Path(v.filename).name,v.lineno]for v in traceback.extract_tb(e.__traceback__)]
   m['event']('needs_codex',stage='supplement177',n=n,error=type(e).__name__,frames=frames)
   sys.exit(2)
 m['main']()
if __name__=='__main__':main()
