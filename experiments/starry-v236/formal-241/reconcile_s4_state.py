"""Retain one submitted and independently inspected failed S4 directory without re-execution."""
from pathlib import Path
import shutil,fcntl,contextlib,runpy,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from s4_failure_coverage import *
ctl=runpy.run_path(str(D/'resume_fixed_cpu01.py'))
def reconcile(n,expected,pins,mode):
 assert __debug__ and mode in ('inspect','retain')and 1<=n<=4 and expected
 assert sha(D/'resume_fixed_cpu01.py')=='846ac481a992b5607d6b480e2578314990aca36aa638d32e15e20faf89a24e9f'
 assert sha(D/'s4_failure_coverage.py')=='a4de568b745542b2ccee661ba77d8e75fa41714a8f6f7b4f17b49a2b4779da6a'
 assert sha(D/'ability_s4_retained236.py')=='ad4e2bb2e09b5b31b8f7388402d0a90bf2a532c706436f2b29d90efd497d3e80'
 assert sha(D/'blocks217/engine.py')=='515216a5fcc0089bc8d74558cf2a7b0bde77993add72a269710f9bf861c11fc9'
 assert ctl['clock']()<dt.datetime(2026,12,21,20)and not(C/'PAUSE').exists()and not(D/'PAUSE').exists()
 with (R/'owner.lock').open('a')as lk,contextlib.ExitStack()as stack:
  fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
  u,state=runpy.run_path(str(R/'pair.py'))['locked'](stack)
  def idle():
   assert not list(u['fm'].qemu_pids())and not state['current_trial']and not (Q/'priority.active').exists()
   assert not list(R.glob('nl*/pending.json'))and not list((R/'pending').glob('*.json')) and not list((C/'stops-239').glob('*.pending.json'))
   assert not M['alive'](*M['load']()['prior'])
  idle()
  a=matrix();seal=read(C/'已锁版.json');key=canonical(seal)
  assert a==read(D/'matrix.json')and canonical(a)==seal['matrix']and sha(ELF)==K2==seal['kernel']and all(sha(k)==v for k,v in seal['evidence'].items())
  summary,done=retained_coverage(a,key);slot,runner=ctl['choose'](a,done);sid=slot['id']
  assert sid=='abilities-s4-%03d'%n and runner==D/'grouped.py' and summary['reviewed']==495+30*(n-1)
  fs=C/'正式状态.json';st=read(fs);owner=read(R/'owner.json');status=P/'state.json';rev=D/'failure-review.json'
  pending,=(D/'pending').glob('*.json');ticket=read(pending);rid=ticket['id'];inc=sorted(D.glob('incident-*.json'))[-1]
  assert ticket['runner_sha']==sha(runner) and ticket['runner']==str(runner) and ticket['slot']==st['slot']==sid and st['dispatch']==rid and ticket['seal']==key
  assert ticket['owner']==owner['pid']==st['owner']and st['ticks']==owner['ticks']and not M['alive'](owner['pid'],owner['ticks'])
  assert st['phase']=='running'and st['reviewed']==summary['reviewed']and summary==read(D/'coverage.json')and state['status']=='blocks217_audit_pending'
  assert read(inc)['kind']=='AssertionError' and read(inc)['frames'][-2:]==[['grouped.py',196],['engine.py',111]]
  ledger=state['blocks217'];assert ledger['dispatch']==rid and ledger['phase']=='audit_pending' and not ledger['running']and len(ledger['records'])==n-1
  order=W/'serial-v217a-block-order.json';b,=[x for x in read(order)['runs']if x['original_directory']==slot['control'] and x['formal']]
  r=B/b['parent'];t=B/b['directory'];file,=t.glob('*-block.json');report,=r.glob('*-only-result.json');verdict=r/'priority-verdict.json'
  assert [sha(x)for x in [pending,inc,status,file,verdict,rev]]==pins
  end=read(verdict);assert end==ledger['last']==read(D/'blocks217'/(r.name+'.end.json')) and end['returncode']==1 and end['released']
  assert read(t/'registered.json')==b and b['calls']==30 and len(list(t.glob('submission-??.json')))==len(list(t.glob('call-??.json')))==30
  assert not any(Path('/proc',str(pid)).exists()for pid in [owner['pid'],read(r/'private-runtime.json')['pid'],read(r/'formal-start.json')['guest_pid']])
  assert sha(Path('/tmp')/('eos-'+r.name[3:])/'starryos.elf')==K2 and sha(W/'formal-matrix.json')==M['load']()['matrix']
  assert read(r/'seed-storage.json')['top_sha256']==M['load']()['image']
  sys.path[:0]=[str(S.resolve()),str(W.resolve())]
  import bind_fixed_v92
  boot=bind_fixed_v92.boot(r);power=runpy.run_path(str(M['J']/'register.py'))['power110'](r);assert boot['verified']and not power['count']
  block,calls=runpy.run_path(str(D/'ability_s4_retained236.py'))['verify'](t,'v236')
  assert [row['ordinal']for row in calls if not row['passed']]==expected and len(calls)==30
  assert not read(file)['passed'] and read(report)['submitted'] and not read(report)['passed']and read(report)['calls']==30
  rows=[dict(ordinal=x['ordinal'],case=b['ability'],invocation=x['invocation'],framework=x['framework'],elapsed_s=x['host_s'],passed=x['passed'],submission=x['submission_sha'],terminal=x['call_sha'])for x in calls]
  ids=[x['invocation']for x in rows];assert len(set(ids))==30 and not set(ids).intersection(x for rec in ledger['records']for x in rec['invocations'])
  assert all(not Path(x).exists()for x in [D/'tickets'/pending.name,D/'accepted'/(sid+'.json'),r/'parent-v217a.json',t/'v217a-reviewed.json'])
  snapshot=D/('reconcile-'+sid);assert not snapshot.exists()
  print(now(),sid,expected,block['shared_s'],block['frames'],block['background'],power['count'],boot['verified'],flush=True)
  if mode=='inspect':return
  idle();assert read(status)==state and read(fs)==st and read(pending)==ticket
  snapshot.mkdir(mode=0o700)
  for p in [fs,status,D/'coverage.json',rev,inc,pending,R/'owner.json',verdict,file,report]:shutil.copy2(p,snapshot/p.name)
  detail=snapshot/'offline.json';exclusive(detail,dict(at=now(),block=block,calls=calls,original=read(inc),owner=owner,expected_failed=expected,script=sha(__file__)))
  data=dict(source=str(file),digest=sha(file),parent_verdict=sha(report),generation=read(file)['generation'],scene=read(file)['scene'],rows=rows)
  par=r/'parent-v217a.json';child=t/'v217a-reviewed.json'
  exclusive(par,dict(parent=r.name,boot=boot,kernel=K2,image=M['load']()['image'],release=sha(r/'exp_a/scene-release.json'),power=power,verdict=end,data=data,failed_retained=True,offline=str(detail)))
  exclusive(child,dict(directory=t.name,slot=slot['control'],parent=r.name,parent_proof=sha(par),rows=rows,kernel=K2,actual_image=M['load']()['image'],passed=False,failed_retained=True))
  files=[order,r/'formal-start.json',r/'qemu-identity.json',r/'exp_a/scene-release.json',r/'exp_a/measured-vcpus.json',r/'exp_a/boot-evidence.json',verdict,par,r/'kernel-transition.json',r/'seed-storage.json',t/'registered.json',child,t/'trajectory.jsonl',file,report,S/'register_s4_route.py',detail,inc,t/'counters-before.json',t/'counters-after.json',D/'ability_s4_retained236.py',D/'s4_failure_coverage.py',snapshot/pending.name]
  files.extend([p for pat in ['submission-??.json','call-??.json','background-*/samples.jsonl','background-*/end.json']for p in t.glob(pat)])
  results=[[i,j,x['passed']]for (i,j,_),x in zip(slot['refs'],rows)]
  q=dict(formal=True,released=True,verified=True,seal=key,slot=sid,kernel=K2,resources=RES,directory=t.name,parent=r.name,dispatch=rid,evidence={str(p):sha(p)for p in files},results=results,retained_block_failure=True,parent_returncode=1,block_passed=False,failed_ordinals=expected)
  assert retained(a,slot,q,key)==expected
  assert q['directory']not in {x['directory']for x in done.values()}and ctl['choose'](a,dict(done,**{sid:q}))[0]['n']==n+1
  idle();assert read(status)==state and read(fs)==st and read(pending)==ticket
  ledger['records'].append(dict(stage=slot['stage'],n=n,slot=slot['control'],directory=t.name,invocations=ids,digest=sha(child),results=results))
  ledger['parents'][r.name]=sha(par);ledger['phase']='failed_retained';state.update(status='blocks217_failed_retained',updated=now())
  u['atomic'](status,state);exclusive(D/'accepted'/(sid+'.json'),q);pending.rename(D/'tickets'/pending.name)
  updated,after=retained_coverage(a,key);assert updated['failed']==summary['failed']+len(expected)
  ctl['record']('failure_retained',updated,slot=sid)
  print('archived',canonical(q),sha(status),sha(detail))
if __name__=='__main__':
 assert __debug__ and sys.argv[1:]in (['inspect'],['retain'])
 reconcile(1,[6,17,23,28],['1e35c495074ced7e19b1553048fac511417c711b91fc6a2528fd511839a219d3','57f9e9875400e680c85c900d103e08c6a626ff6aa4c73e2611fe8c471d1f0b37','8ee8e0025a08e0633e0cb3d2f36aa557fe78a2265c3535f66c8b8fc77fb929e9','1d2095124524490a923e57c6b923b714f777bd8d99e83f5eb2da45e1ab5ce07f','a54f6208425180e411c013d4f5d988b0a1f86a8d8b7584cd46e295667771e1b1','00ba56ab99faadb1c2f62ea0e13b42cfd8d8f97483dc52b4e61424d1602a6b24'],sys.argv[1])
