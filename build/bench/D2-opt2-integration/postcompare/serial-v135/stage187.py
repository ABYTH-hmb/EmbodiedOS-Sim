"""Record all physical successes and the strict S4 failure. Register independent host-reply-only retest."""
from pathlib import Path
import json,os,sys,fcntl,contextlib,hashlib,runpy,re
R=Path(__file__).resolve().parent.relative_to(Path.cwd());P=R.parent;W=P.parent;Q=W/'ce-validation';S=Path('scripts/bench');B=W.parent
D=P/'chain-v177a';N=R/'nl177';A=W/'postcompare-chain-v177a.json';D1=P/'chain-v187a';N1=R/'nl187';A1=W/'postcompare-chain-v187a.json'
m=runpy.run_path(str(R/'relay142.py'));put=m['put'];read=m['read'];sha=m['sha'];z=m['load']()
def once(s,k,v):
 assert s.count(k)==1,k
 return s.replace(k,v)
def prepare():
 st=read(P/'state.json');a=st['chain177a']
 assert all(sha(k)==v for k,v in a['sealed'].items()) and sha(A)==a['order_sha']==sha(D/'registration.json')
 assert sha(S/'s4_batch_guest.py')=='a513f1fb4bc4c3f9b5f25e9c978a24051c28a3f0db455ddcda302bd2b650399c'
 assert not D1.exists()and not N1.exists() and not A1.exists()
 lib=runpy.run_path(str(R/'wire187.py'));lib['test']()
 scripts={S/'s4_planning_host_v187a.py':lib['code']()[1]}
 for f in [Path(k)for k in a['sealed'] if ('v177a'in k and k.endswith(('.py','.sh'))) or Path(k).name in ['run177.py','observer177.py','check177.py','queue177.py']]:
  def change(text):
   for old,new in [('v177a','v187a'),('chain177a','chain187a'),('supplement177','supplement187'),('s4-177-','s4-187-'),('run177.py','run187.py'),('observer177.py','observer187.py'),('check177.py','check187.py'),('queue177.py','queue187.py')]:
    text=text.replace(old,new)
   return text
  dest=Path(change(str(f)));assert dest!=f and not dest.exists()
  s=change(f.read_text())
  if f.name in ('queue177.py','check177.py'):
   end=next(l for l in s.splitlines()if l.startswith('globals().update('))
   s=once(s,end,end+"\nD=P/'chain-v187a';N=R/'nl187';A=W/'postcompare-chain-v187a.json'")
  if f.name=='queue177.py':
   s=once(s,"   if 'chain187a'not in st:","   assert 'chain187a'in st\n   if 'chain187a'not in st:")
   s=s[:s.index("   if 'chain187a'not in st:")]+s[s.index("   st=verify()\n   for n in range"):]
  if f.name=='postcompare_chain_v177a_native.py':
   s=once(s,'from s4_buffer_host import BatchPlanning, BufferPressure, CpuContention','from s4_buffer_host import BufferPressure, CpuContention\nfrom s4_planning_host_v187a import BatchPlanning')
  if f.name=='postcompare_chain_v177a_clock.py':
   s=once(s,'    assert attempt==(2 if n==1 else 1)','    assert attempt==1')
  if f.name=='run177.py':s=once(s,"'--attempt='+('2' if j==1 else '1'),","")
  scripts[dest]=s
 for p,s in scripts.items():
  assert not p.exists()
  if p.suffix=='.py':compile(s,str(p),'exec')
 assert len(scripts)==17
 return scripts
def archive(a):
 t=B/a['last']['directory'];ticket=read(N/'pending.json')
 assert a['last']['released']and a['phase']=='audit_pending' and not a['records']
 assert ticket['directory']==t.name and ticket['n']==1
 assert read(t/'priority-verdict.json')==a['last']and read(t/'exp_a/scene-release.json')['scene_released'] and read(t/'exp_a/scene-release.json')['guest_released']
 raw=read(t/'design-s4-chain.json');assert not raw['passed']and raw['physical_successes']==2 and raw['completed_workflows']==2
 pre=read(D/(t.name+'.precheck.json'))
 assert not pre['passed']and pre['physical']==2 and pre['prefix']==8 and pre['submitted']
 assert all(sha(k)==v for k,v in pre['sha256'].items())
 assert {k for k,v in pre['checks'].items()if not v}=={'original','windows','loads','full'}
 end=read(t/'background-planning/end.json')
 assert end['last']['phase']=='error'and end['last']['error']=='TimeoutError'and end['last']['jobs']==14921
 win=read(t/'box-02/s4-box-audit.json')['windows']
 assert win[-1]['samples']['planning']==0 and len(win)==4 and all(x['verified']for x in win[:-1])
 assert not pre['boxes'][1]['passed'] and pre['boxes'][0]['passed']
 extra=runpy.run_path(str(R/'proofs.py'));crit=runpy.run_path(str(R/'check177.py'))
 frames=extra['frameproof'](t)
 ids=[k for b in pre['boxes'] for k in b['details']['execution_ids']]
 assert len(ids)==len(set(ids))==8 and len(extra['jsonlines'](t/'host-command-receipts.jsonl'))==48
 for j,b in enumerate(pre['boxes'],1):
  assert b['details']['physical_success']and b['details']['terminal']=='completed'
  assert b['observables']['dual_above_80mm']>0 and b['observables']['clear']>0
  assert sha(t/('box-%02d'%j)/'feedback-window.json')==pre['sha256'][str(t/('box-%02d'%j)/'feedback-window.json')]
 transfer=[crit['summary'](crit['load_reads'](t/x,True))for x in ('box-01','box-02')]
 return t,ticket,dict(pre,frames=frames,transfers=transfer,reason='planning progress timed out during second placement',can_replay=False),ids
def main(apply=False):
 os.umask(0o077)
 scripts=prepare()
 with contextlib.ExitStack()as g:
  fcntl.flock(g.enter_context((R/'owner.lock').open('a')),fcntl.LOCK_EX|fcntl.LOCK_NB)
  owner=read(R/'owner.json');assert owner['pid']==73278 and not m['alive'](owner['pid'],owner['ticks'])
  u,st=runpy.run_path(str(R/'pair149.py'))['locked'](g)
  assert not list(u['fm'].qemu_pids())and not (Q/'priority.active').exists()
  assert sha(P/'state.json')=='6e925c3bb55b1a02f01d99c4fd12f6ad94b14360ad717fad0b449ece6462eb45'
  a=st['chain177a'];t,ticket,review,ids=archive(a)
  book=read(A);book.update(version='v187a',registered=m['now']())
  for i,r in enumerate(book['runs'],1):
   assert r['pair']==i and r['interference_probe_sha256']==sha(S/'s4_batch_guest.py')
   name='D2-postcompare-chain-s4-v187a-opt12-cycles-r'+str(i)
   assert not(B/name).exists() and not (Path('/tmp')/('eos-'+name[3:])).exists()
   r.update(directory=name,protocol='postcompare-chain-v187a',registered=book['registered'],supplementary='nl-v187a',response_host_sha=hashlib.sha256(scripts[S/'s4_planning_host_v187a.py'].encode()).hexdigest())
  print('verified',len(scripts),len(ids),review['physical'],[b['passed']for b in review['boxes']],len(review['sha256']))
  if not apply:return
  D1.mkdir();N1.mkdir()
  for path,code in scripts.items():
   with path.open('x')as h:h.write(code)
   if path.suffix=='.sh':path.chmod(0o700)
  put(D1/'registration.json',book);put(A1,book);assert sha(A1)==sha(D1/'registration.json')
  path=t/'v177a-reviewed.json';put(path,review)
  rec=dict(directory=t.name,pair=1,passed=False,physical=2,prefix=8,strict=1,submitted=True,timely=1,executions=ids,review_sha=sha(path),result=sha(t/'design-s4-chain.json'),transfer=review['transfers'],reason=review['reason'],can_replay=False)
  a.update(phase='failed_retained',released=True,records=[rec])
  old=read(N/'armed.json');assert all(sha(k)==v for k,v in old['source'].items())
  held=dict(old['history'],chain177a=hashlib.sha256(json.dumps([rec],sort_keys=True).encode()).hexdigest())
  sealed=dict(a['sealed'])
  for path in [*scripts,R/'wire187.py',R/'stage187.py',S/'s4_buffer_host.py',S/'s4_batch_guest.py',t/'v177a-reviewed.json']:sealed[str(path)]=sha(path)
  state={k:a[k]for k in ('kernel','seed','parent','hardware')}
  st['chain187a']=dict(state,tag='v187a',phase='ready',sealed=sealed,order=str(A1),order_sha=sha(A1),records=[],running=None)
  put(N1/'armed.json',dict(source=sealed,history=held,created=m['now'](),parent_trial=t.name))
  (N/'pending.json').rename(N/(ticket['id']+'.failed.json'));(N/'armed.json').rename(N/'completed.json')
  st.update(status='chain187a_ready',updated=m['now']());u['atomic'](P/'state.json',st)
  m['event']('failed_retained',stage='supplement177',n=1,passed=0,physical=2,strict=1,source='planning_timeout')
if __name__=='__main__':main('--install' in sys.argv)
