from pathlib import Path
import sys,os,runpy,json,subprocess,tempfile,contextlib,fcntl
R=Path(__file__).resolve().parent.relative_to(Path.cwd())
h=runpy.run_path(str(R/'templates177.py'))
globals().update({k:v for k,v in h.items() if not k.startswith('_')})
def wire():
 import shutil
 sys.path.insert(0,str(S.resolve()))
 from stage_state_wire import host
 p=Path('/tmp/eos-postcompare-chain-s4-v146a-opt12-cycles-r4/runtime-overlay/plugin_mujoco/api/app.py')
 assert sha(p)=='fa40a728c9598cbe15bfd18d3a12f9185ecb5d48ae597e10c834389d747834ad'
 with tempfile.TemporaryDirectory()as tmp:
  test=Path(tmp);t=test/'plugin_mujoco/api/app.py';t.parent.mkdir(parents=True);shutil.copyfile(p,t)
  rec=host(test)
  assert rec['before']==sha(p) and rec['after']==sha(t)and rec['module']==sha(S/'exp_d_state_wire.py')
  return rec
def assets():
 inputs=[S/'exp_d_state_wire.py',S/'stage_state_wire.py',R/'image177.py',R/'test177b.py',R/'state177.py',R/'templates177.py',R/'stage177.py',R/'run149.py',R/'pair149.py',R/'proofs.py',R/'observer146.py',R/'image172.py',R/'nl172/registration.json',R/'nl172/src/scripts/bench/common.py',Q/'nl-v172/joint/seal.json',Q/'verify-entry-v112/joint/tool_load.py',P/'chain-v146a/registration.json',R/'pairs146a/inventory.json']
 return {str(p):sha(p)for p in inputs}
def precheck():
 assert read(P/'state.json')['chain135a']['phase']=='complete_reviewed'
 files=tree()
 runpy.run_path(str(R/'state177.py'))['prepare']()
 for f in files:
  assert not f.exists(),str(f)
  if f.suffix=='.sh':subprocess.run(['bash','-n'],input=files[f].encode(),check=True)
 assert not A.exists()and not D.exists()
 return dict(host=wire(),inputs=assets(),scripts={str(p):hashlib.sha256(v.encode()).hexdigest()for p,v in files.items()})
def install(g):
 # Only the exclusive owner calls this between physical runs.
 u,st=runpy.run_path(str(R/'pair149.py'))['locked'](g)
 assert not list(u['fm'].qemu_pids()) and not (Q/'priority.active').exists()
 assert not list((R/'pending').glob('*.json')) and not(R/'nl172/pending.json').exists()
 assert 'chain177a' not in st and precheck()==read(N/'precheck.json')
 assert len(st['language172']['records'])==5 and all(r['passed']for r in st['language172']['records'])
 x=runpy.run_path(str(R/'image177.py'))
 a=x['verify'](W)if (Q/'nl-v177/joint/seal.json').is_file()else x['stage'](W)
 assert a['fixed_parent']==read(R/'nl172/registration.json')['actual_image']
 files=tree();stamp=m['now']();c=read(P/'chain-v146a/registration.json')
 assert c['reference']=='ed50f4d' and len(c['runs'])==5
 for i,row in enumerate(c['runs'],1):
  assert row['seed_image']==row['hardware_parent']==z['image']and row['pair']==i and row['kernel']==z['kernel']
  assert row['baseline']==z['stages']['chain-s4']['slots'][i-1]
  row.update(directory=row['directory'].replace('v146a','v177a'),protocol='postcompare-chain-v177a',registered=stamp,
             predecessor=row['directory'],seed_image=a['top_sha256'],image_parent=a['fixed_parent'],
             supplementary='nl-v177',qualified_scope='parent hardware only, retest exact configuration')
  assert not(B/row['directory']).exists()
 c.update(registered=stamp,version='v177a')
 assert not D.exists()and not A.exists()
 D.mkdir()
 for p,v in files.items():
  with p.open('x')as f:f.write(v)
  if p.suffix=='.sh':p.chmod(0o700)
  assert sha(p)==read(N/'precheck.json')['scripts'][str(p)]
 put(A,c);put(D/'registration.json',c);assert sha(A)==sha(D/'registration.json')
 sealed=dict(assets(),**read(N/'precheck.json')['scripts'])
 for p in [N/'precheck.json',N/'expected-wire.json',Q/'nl-v177/joint/seal.json',R/'queue177.py',R/'check177.py']:
  sealed[str(p)]=sha(p)
 st['chain177a']=dict(tag='v177a',phase='ready',seed=a['top_sha256'],kernel=z['kernel'],parent=a['fixed_parent'],hardware=z['image'],sealed=sealed,order=str(A),order_sha=sha(A),records=[],running=None)
 st.update(updated=m['now'](),status='chain177a_ready');u['atomic'](P/'state.json',st)
if __name__=='__main__':
 os.umask(0o077)
 q=precheck()
 print('checked',len(q['inputs']),len(q['scripts']),q['host']['after'][:12])
