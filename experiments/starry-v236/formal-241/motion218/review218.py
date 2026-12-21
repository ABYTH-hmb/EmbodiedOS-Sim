"""Reuse the exact archived readers up to (but not including) matrix publication."""
from pathlib import Path
import sys,os,runpy,json,math,importlib,datetime as dt
BENCH=B=Path('build/bench').resolve()
WORK=W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';Q=W/'ce-validation';S=Path('scripts/bench').resolve()
sys.path[:0]=[str(S),str(W),str(B/'D2-hwaccel-verification')]
from run_live import qemu_pids
m=runpy.run_path(str(R/'relay.py'));sha=m['sha'];read=m['read'];persist=m['put']
def paths(row):
 n=row['directory'];return B/n,Q/'jobs'/(n+'.json'),Q/'runs'/(n+'.json'),B/n/'original-audit.json'
def prepare(family,variant):
 # Check the live boundary in review(), independently of archived evidence replay.
 if family=='motion':
  p=S/'run_formal_motion.py';src=p.read_text()
  code=src[src.index('def recs(path):'):src.index('def finish(row):')]
  assert code.count('assert not list(qemu_pids()) and not (q/\'priority.active\').exists()')==1
  code=code.replace("assert not list(qemu_pids()) and not (q/'priority.active').exists()","assert release['guest_released'] and release['scene_released']")
  code=code.replace("assert cell['attempted'] in (row['group_round']-1,row['group_round'])","assert cell['trials'][row['group_round']-1]['directory']==row.get('reference_trial',name)")
  # The producer overwrites the registration's clock path with measured clock statistics.
  # Verify the registered timer by source digest, then the measured statistics by raw trace.
  expected="assert all(m[k]==v for k,v in spec.items()) and all(digest(Path(k))==v for k,v in spec['source_sha256'].items())"
  assert code.count(expected)==1
  code=code.replace(expected,"""assert all(m[k]==v for k,v in spec.items() if k!='clock') and all(digest(Path(k))==v for k,v in spec['source_sha256'].items())
    assert isinstance(m['clock'],dict) and spec['clock']==str((w/'serial_v218a_formal_motion_clock_v1.py').resolve())
    assert spec['source_sha256'][spec['clock']]==spec['clock_sha']==m['clock_sha']==digest(Path(spec['clock']))
    assert read(w/'postcompare/serial-v135/typed218/motion.json')['runs'][spec['ordinal']-1]==spec""")
  assert "inspect(trace)==m['clock']" in code
  assert code.count('dict(vcpu=1')==1
  code=code.replace('dict(vcpu=1','dict(vcpu=2')
  func='verify'
 elif family=='vision':
  mode={'standard':'fresh','kernel':'stale','user':'stale','none':'none'}[variant]
  p=S/('run_formal_vision_'+mode+'.py');src=p.read_text()
  func='audit_record'if mode=='none'else 'review_one'
  code=src[src.index('def '+func+'(row):'):]
  code=code[:code.index('    persist(trial/')]+ '    return result\n'
  assert code.count(' and not list(qemu_pids())')==1
  code=code.replace(' and not list(qemu_pids())','')
  code=code.replace('    persist(review,proof)','    result_proof.append(proof)').replace('review=sha(review)','review=sha(receipt)')
 else:
  assert family=='wrist'
  p=W/'formal_wrist_finish.py';src=p.read_text();func='finish'
  code=src[src.index('def finish(row):'):src.index('    mat=read(MATRIX)')]+'    return result\n'
  code=code.replace('not list(qemu_pids()) and read','read')
 env=dict(globals(),result_proof=[])
 exec(compile(code,str(p),'exec'),env)
 return env[func],env['result_proof']
def wrist(row):
 t=B/row['directory'];r=read(t/'measurement.json');a=read(t/'wrist-raw.json')
 if r['passed']:return prepare('wrist',None)[0](row)
 assert all(r[k]==v for k,v in row.items()if k!='calls')
 assert read(t/'exp_a/scene-release.json')['guest_released'] and read(t/'exp_a/scene-release.json')['scene_released']
 assert r['original']==a and a['round']==row['group_round'] and a['physical_success'] and a['requested_offset_rad']==row['controls']['offset_rad']
 assert [k for k,v in r['checks'].items()if not v]==['loads'] and not r['common']['verified'] and not r['clock']['requires_review']
 call,=r['calls'];per=call['periods']
 assert call['invocation']==a['debug_id'] and per['executed']==per['native_periods']==r['counts']['jobs_completed']>0 and per['verified']
 return dict(passed=False,reason='S4 common window below requirement',raw=a,periods=per,counts=r['counts'],common=r['common'])
def review(row,archive=False):
 t,job,receipt,proof=paths(row)
 if archive:
  assert row['directory'] in m['load']()['roots']
 else:
  assert not list(qemu_pids()) and not (Q/'priority.active').exists()
  assert row['family']==row['kind']and row['kind']=='motion' and '-v218a-'in row['directory'] and not proof.exists()
 assert read(job)==row and read(receipt)['directory']==t.name
 assert read(t/'exp_a/scene-release.json')['guest_released'] and read(t/'exp_a/scene-release.json')['scene_released']
 assert read(t/'formal-start.json')['kernel']==row['kernel']
 if row['kind']=='wrist':
  result=wrist(row);ev=[]
 else:
  check,ev=prepare(row['kind'],row.get('variant'))
  result=check(row)
  if row['kind']=='motion':result.update(passed=result['verified'])
 if ev and not archive:
  assert len(ev)==1;persist(proof,ev[0]);result['review']=sha(proof)
 assert bool(result['passed'])==bool(read(t/'measurement.json')['passed'])==(read(receipt)['returncode']==0)
 if not archive:persist(t/'result.json',result)
 return result