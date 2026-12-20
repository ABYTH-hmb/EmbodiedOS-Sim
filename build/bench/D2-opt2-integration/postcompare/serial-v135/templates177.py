"""Isolated S4 profile retaining v146a timing, original inputs, approval rules and measurements."""
from pathlib import Path
import os,runpy,json,hashlib,sys,datetime as dt
R=Path(__file__).resolve().parent.relative_to(Path.cwd());P=R.parent;W=P.parent;Q=W/'ce-validation';B=W.parent;S=Path('scripts/bench');D=P/'chain-v177a';A=W/'postcompare-chain-v177a.json';N=R/'nl177'
m=runpy.run_path(str(R/'relay142.py'));put=m['put'];read=m['read'];sha=m['sha'];z=m['load']()
def once(s,k,v):
 assert s.count(k)==1,k
 return s.replace(k,v)
def transform(f,src):
 s=src.replace('v146a','v177a').replace('chain135a','chain177a')
 if f.name=='postcompare_chain_v146a_clock.py':
  old="""    versioned=parent
    assert parent['top_sha256']==spec['seed_image']==spec['hardware_parent'] and parent['fixed_parent']==spec['image_parent']"""
  new="""    import runpy
    versioned=runpy.run_path(str(w/'postcompare/serial-v135/image177.py'))['verify'](w)
    lang=read(w/'ce-validation/nl-v172/joint/seal.json')
    assert parent['top_sha256']==spec['hardware_parent']==lang['fixed_parent']==hardware['seed_image']
    assert versioned['top_sha256']==spec['seed_image'] and versioned['fixed_parent']==spec['image_parent']==lang['top_sha256']
    assert set(versioned['fixed_changes'])=={'tool_load'} and set(lang['fixed_changes'])=={'semantic-server'}"""
  s=once(s,old,new)
  k='    assert receipt==read(bench/spec["hardware_reference"]/"runtime-clearance-version.json")'
  s=once(s,k,k+"""
    from stage_state_wire import host as load_state_host
    state_wire=load_state_host(overlay)
    assert state_wire==read(w/'postcompare/serial-v135/nl177/expected-wire.json')
    save(out/'load-state-host.json',state_wire)""")
 if f.name=='audit_pair.py':
  s=once(s,'def server93(storage):','''def server93(storage):
  # Keep the original server lineage proof, then verify the exact two descendants.
  import runpy
  base=read(Q/'stream-pair-v120/joint/seal.json')
  assert server_parent(base)
  lang=read(Q/'nl-v172/joint/seal.json')
  actual=runpy.run_path(str(W/'postcompare/serial-v135/image177.py'))['verify'](W)
  assert lang['fixed_parent']==base['top_sha256'] and actual['fixed_parent']==lang['top_sha256']
  assert storage['top_sha256']==actual['top_sha256']
  for k in ('measurement_modules','stop_modules','modules'):
   for key in ('semantic-server','tool_load'):
    if key in actual[k]:assert storage[k][key]==actual[k][key]
  return True
def server_parent(storage):''')
 if f.name=='postcompare_exp_a_v146a.py':
  s=once(s,'import common\n',"""sys.path.insert(0,str(Path('build/bench/D2-opt2-integration/postcompare/serial-v135/nl172/src/scripts/bench').resolve()))
import common
assert Path(common.__file__).resolve()==Path(sys.path[0])/'common.py'
""")
  assert 'remaining, limit' in s and 'limit = 4.0' in s
 return s
def tree():
 v=read(R/'pairs146a/inventory.json');files={}
 for k,p in v['install'].items():
  assert sha(k)==sha(p)==v['files'][p]
  f=Path(k)
  if f.name=='run.py':continue
  t=Path(k.replace('v146a','v177a'))
  assert t!=f and t not in files
  files[t]=transform(f,Path(p).read_text())
 for a,b in [('observer146','observer177'),('run149','run177')]:
  f=R/(a+'.py');s=transform(f,f.read_text())
  if b=='run177':
   prev=next(l for l in s.splitlines()if l.startswith('   assert (prev['))
   s=once(s,prev,"   assert prev['passed'] and sha(B/prev['directory']/'v177a-reviewed.json')==prev['review_sha']")
   s=once(s,"runpy.run_path(str(pc/'parallel-runner-v98.py'))['lease98'](g)","runpy.run_path(str(pc/'serial-v135/pair149.py'))['locked'](g)")
  files[R/(b+'.py')]=s
 for t,src in files.items():
  if t.suffix=='.py':compile(src,str(t),'exec')
 return files
