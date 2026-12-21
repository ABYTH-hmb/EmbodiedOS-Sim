"""Record one successful box and one expired frame and the strict S4 failure. Register independent tool-depth-pacing retest."""
from pathlib import Path
import json,os,sys,fcntl,contextlib,hashlib,runpy,re
R=Path(__file__).resolve().parent.relative_to(Path.cwd());P=R.parent;W=P.parent;Q=W/'ce-validation';S=Path('scripts/bench');B=W.parent
D=P/'chain-v187a';N=R/'nl187';A=W/'postcompare-chain-v187a.json';D1=P/'chain-v190a';N1=R/'nl190';A1=W/'postcompare-chain-v190a.json'
m=runpy.run_path(str(R/'relay142.py'));put=m['put'];read=m['read'];sha=m['sha'];z=m['load']()
def once(s,k,v):
 assert s.count(k)==1,k
 return s.replace(k,v)
def prepare():
 st=read(P/'state.json');a=st['chain187a']
 assert all(sha(k)==v for k,v in a['sealed'].items()) and sha(A)==a['order_sha']==sha(D/'registration.json')
 assert sha(S/'s4_batch_guest.py')=='a513f1fb4bc4c3f9b5f25e9c978a24051c28a3f0db455ddcda302bd2b650399c'
 assert not D1.exists()and not N1.exists() and not A1.exists()
 lib=runpy.run_path(str(R/'pace190.py'))
 scripts={S/'runtime_tool_depth_v190.py':lib['code']()}
 for f in [Path(k)for k in a['sealed'] if ('v187a'in k and k.endswith(('.py','.sh'))) or Path(k).name in ['run187.py','observer187.py','check187.py','queue187.py']]:
  def change(text):
   for old,new in [('v187a','v190a'),('chain187a','chain190a'),('supplement187','supplement190'),('s4-187-','s4-190-'),('run187.py','run190.py'),('observer187.py','observer190.py'),('check187.py','check190.py'),('queue187.py','queue190.py')]:
    text=text.replace(old,new)
   return text
  dest=Path(change(str(f)));assert dest!=f and not dest.exists()
  s=change(f.read_text())
  if f.name in ('queue187.py','check187.py'):
   s=once(s,"N=R/'nl187'","N=R/'nl190'")
  if f.name=='queue187.py':
   s=once(s," m['main']()"," m['event']('natural_language_review',stage='supplement190',n=5)")
  if f.name=='check187.py':
   s=once(s,"'chain135a','chain190a'","'chain135a','chain187a','chain190a'")
   s=once(s,"  path=t/'v190a-reviewed.json'",'''  proof['tools']=runpy.run_path(str(R/'pace190.py'))['evidence'](t)
  for f in (t/'tool-depth-v190.jsonl',t/'tool-depth-host.json'):proof['sha256'][str(f)]=sha(f)
  assert read(t/'tool-depth-host.json')['response']==sha(Path('scripts/bench/runtime_tool_depth_v190.py'))
  path=t/'v190a-reviewed.json' ''').replace("'v190a-reviewed.json' ;","'v190a-reviewed.json';")
  if f.name=='postcompare_chain_v187a_clock.py':
   s=once(s,'    save(out/"runtime-clearance-version.json",receipt)',"""    save(out/"runtime-clearance-version.json",receipt)
    import runpy as pace_source
    pace=pace_source.run_path(str(w/'postcompare/serial-v135/pace190.py'))['stage'](overlay)
    assert spec['tool_host_sha']==pace['response']
    save(out/'tool-depth-host.json',pace)""")
   s=once(s,'    env["EMBODIED_JOINT_FRAME_TIMING"]=',"""    env["EMBODIED_TOOL_FRAME_TIMING"]=str(out.resolve()/"tool-depth-v190.jsonl")
    env["EMBODIED_JOINT_FRAME_TIMING"]=""")
  scripts[dest]=s
 for p,s in scripts.items():
  assert not p.exists()
  if p.suffix=='.py':compile(s,str(p),'exec')
 assert len(scripts)==18
 return scripts
def archive(a):
 t=B/a['last']['directory'];ticket=read(N/'pending.json')
 assert a['last']['released']and a['phase']=='audit_pending' and len(a['records'])==1 and a['records'][0]['passed']
 assert ticket['directory']==t.name and ticket['n']==2
 assert read(t/'priority-verdict.json')==a['last']and read(t/'exp_a/scene-release.json')['scene_released'] and read(t/'exp_a/scene-release.json')['guest_released']
 raw=read(t/'design-s4-chain.json');assert not raw['passed']and raw['physical_successes']==1 and raw['completed_workflows']==1
 pre=read(D/(t.name+'.precheck.json'))
 assert not pre['passed']and pre['physical']==1 and pre['prefix']==7 and pre['submitted']
 assert all(sha(k)==v for k,v in pre['sha256'].items())
 assert {k for k,v in pre['checks'].items()if not v}=={'original','windows','full'}
 assert pre['boxes'][0]['passed'] and not pre['boxes'][1]['passed']
 b=t/'box-02';g=read(b/'gate-window.json')[-1]
 assert g['task']=='Release' and not g['allowed'] and g['hold_confirmed'] and g['age_upper_ns']==1776447710
 wire=g['close_wire'];assert wire['body_ns']-wire['headers_ns']>1450000000
 extra=runpy.run_path(str(R/'proofs.py'));crit=runpy.run_path(str(R/'check187.py'))
 ids=[k for b in pre['boxes'] for k in b['details']['execution_ids']]
 receipts=extra['jsonlines'](t/'host-command-receipts.jsonl')
 assert len(ids)==len(set(ids))==8 and len(receipts)==41 and g['reference']not in [q['command']for q in receipts]
 frames=dict(age_ms=g['age_upper_ns']/1e6,body_ms=(wire['body_ns']-wire['headers_ns'])/1e6,hold=True,size=g['size'],sequence=g['sequence'])
 transfer=[crit['summary'](crit['load_reads'](t/x,True))for x in ('box-01','box-02')]
 return t,ticket,dict(pre,frames=frames,transfers=transfer,reason='second release depth expired before dispatch',can_replay=False),ids
def main(apply=False):
 os.umask(0o077)
 scripts=prepare()
 with contextlib.ExitStack()as g:
  fcntl.flock(g.enter_context((R/'owner.lock').open('a')),fcntl.LOCK_EX|fcntl.LOCK_NB)
  owner=read(R/'owner.json');assert owner['pid']==75275 and not m['alive'](owner['pid'],owner['ticks'])
  u,st=runpy.run_path(str(R/'pair149.py'))['locked'](g)
  assert not list(u['fm'].qemu_pids())and not (Q/'priority.active').exists()
  assert sha(P/'state.json')=='8c634ef2b49dcaf0f386979667ca1d8b536941763050e782ebbc885922f1e021'
  a=st['chain187a'];t,ticket,review,ids=archive(a)
  book=read(A);book.update(version='v190a',registered=m['now']())
  for i,r in enumerate(book['runs'],1):
   assert r['pair']==i and r['interference_probe_sha256']==sha(S/'s4_batch_guest.py')
   name='D2-postcompare-chain-s4-v190a-opt12-cycles-r'+str(i)
   assert not(B/name).exists() and not (Path('/tmp')/('eos-'+name[3:])).exists()
   r.update(directory=name,protocol='postcompare-chain-v190a',registered=book['registered'],supplementary='nl-v190a',tool_host_sha=hashlib.sha256(scripts[S/'runtime_tool_depth_v190.py'].encode()).hexdigest())
  print('verified',len(scripts),len(ids),review['physical'],[b['passed']for b in review['boxes']],len(review['sha256']))
  if not apply:return
  D1.mkdir();N1.mkdir()
  for path,code in scripts.items():
   with path.open('x')as h:h.write(code)
   if path.suffix=='.sh':path.chmod(0o700)
  put(D1/'registration.json',book);put(A1,book);assert sha(A1)==sha(D1/'registration.json')
  path=t/'v187a-reviewed.json';put(path,review)
  rec=dict(directory=t.name,pair=2,passed=False,physical=1,prefix=7,strict=1,submitted=True,timely=1,executions=ids,review_sha=sha(path),result=sha(t/'design-s4-chain.json'),transfer=review['transfers'],reason=review['reason'],can_replay=False)
  a.update(phase='failed_retained',released=True,records=a['records']+[rec])
  old=read(N/'armed.json');assert all(sha(k)==v for k,v in old['source'].items())
  held=dict(old['history'],chain187a=hashlib.sha256(json.dumps(a['records'],sort_keys=True).encode()).hexdigest())
  put(N1/'expected-wire.json',read(N/'expected-wire.json'))
  sealed=dict(a['sealed'])
  for path in [*scripts,R/'pace190.py',N1/'expected-wire.json',S/'runtime_joint_depth_v132.py',R/'stage190.py',S/'s4_buffer_host.py',S/'s4_batch_guest.py',t/'v187a-reviewed.json']:sealed[str(path)]=sha(path)
  state={k:a[k]for k in ('kernel','seed','parent','hardware')}
  st['chain190a']=dict(state,tag='v190a',phase='ready',sealed=sealed,order=str(A1),order_sha=sha(A1),records=[],running=None)
  put(N1/'armed.json',dict(source=sealed,history=held,created=m['now'](),parent_trial=t.name))
  (N/'pending.json').rename(N/(ticket['id']+'.failed.json'));(N/'armed.json').rename(N/'completed.json')
  st.update(status='chain190a_ready',updated=m['now']());u['atomic'](P/'state.json',st)
  m['event']('failed_retained',stage='supplement187',n=2,passed=0,physical=1,strict=1,source='release_depth_expired')
if __name__=='__main__':main('--install' in sys.argv)
