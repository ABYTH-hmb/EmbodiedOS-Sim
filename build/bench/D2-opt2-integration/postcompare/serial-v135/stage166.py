"""Prepare a separate release with exact dual registration for all 40 navigation trials."""
from pathlib import Path
import os,json,runpy,ast
R=Path(__file__).resolve().parent.relative_to(Path.cwd());P=R.parent;W=P.parent;B=W.parent;Q=W/'ce-validation';S=Path('scripts/bench')
orig=R/'typed';F=R/'typed166';D=R/'audit166';m=runpy.run_path(str(R/'relay142.py'));z=m['load']();read=m['read'];sha=m['sha']
def once(p,text):
 if p.suffix=='.py':compile(text,str(p),'exec')
 if not p.exists():
  with p.open('x')as h:h.write(text)
 assert p.read_text()==text
def save(p,o):once(p,json.dumps(o,ensure_ascii=False,indent=1))
def rep(text,old,new):
 assert text.count(old)==1,(old,text.count(old))
 return text.replace(old,new)
def stage():
 os.umask(0o077)
 assert __debug__
 ready=R/'ready/motion.json';assert sha(ready)=='bd6f6997448e37af004426373eaae244de66a135c9b2ea93ee913b87991b5919'
 cfg=read(ready);assert cfg['through']==40 and cfg['plan']==sha(R/'plan.json') and all(sha(k)==v for k,v in cfg['files'].items())
 assert sha(orig/'motion.json')=='ba0f1d8fcb54054d9af0a308c06630341a2e1f2907121c4ecb694ea4896a15c5'
 book=read(orig/'motion.json');key,=book['clocks'];prev=book['clocks'][key]
 assert sha(prev['tmp'])==sha(prev['path'])==prev['digest']
 native=S/'native_matched_motion.py';main=S/'native_measurement.py'
 assert sha(native)=='658ae56b4fe6f65ac43185795d135c572e9ae75a003cdcb0c6320d67d157f3a8'and sha(main)=='42e229d8e48f52cb35f838a614c1549732428a200671f3ca3a96847d12aa2079'
 F.mkdir(exist_ok=True);D.mkdir(exist_ok=True)
 if not (F/'created.txt').exists():once(F/'created.txt',m['now']())
 stamp=(F/'created.txt').read_text();helper=F/'motion_native166.py';driver=F/'measurement166.py'
 text=native.read_text()
 target="""        assert order['profile']==spec['profile'] and spec==order['runs'][spec['index']-1]"""
 guard="""        # Keep the reference identity and full current-run registration distinct.
        w=trial.parent/'D2-opt2-integration'
        ctl=order['runs'][spec['index']-1]
        assert order['profile']==spec['profile'] and ctl==read(w/'ce-validation/jobs'/(spec['reference_trial']+'.json'))
        assert ctl['directory']==spec['reference_trial'] and ctl['kernel']==spec['control_kernel']
        assert all(spec[k]==v for k,v in ctl.items() if k not in ('registered','directory','kernel','source_sha256','clock'))
        reg=w/'postcompare/serial-v135/typed166/motion.json'
        state=read(w/'postcompare/state.json');ledger=state['serial136']
        assert state['current_trial']==ledger['running']==trial.name and ledger['phase']=='running' and ledger['stage']=='motion'
        assert hashlib.sha256(reg.read_bytes()).hexdigest()==ledger['order_sha']
        assert spec['family']=='motion' and 1<=spec['ordinal']<=40 and spec==read(reg)['runs'][spec['ordinal']-1]
        assert spec['directory']==ctl['directory'].replace('-opt12-cycles-','-v166a-opt12-cycles-')
        assert spec['kernel']==state['core132a']['kernel'] and spec['seed_image']==ctl['seed_image']
        assert spec['source_sha256'][str(Path(__file__).resolve())]==hashlib.sha256(Path(__file__).read_bytes()).hexdigest()"""
 revised=rep(text,target,guard)
 assert text.split("    assert spec['calls']==1")[1]==revised.split("    assert spec['calls']==1")[1]
 once(helper,revised)
 src=rep(main.read_text(),'from common import SemanticClient, TrajectorySampler',"sys.path.insert(1,str(Path('scripts/bench').resolve()))\nfrom common import SemanticClient, TrajectorySampler")
 src=rep(src,'from native_matched_motion import motion','from motion_native166 import motion')
 once(driver,src)
 t=Path(prev['tmp']).read_text()
 t=rep(t,'-v136a-opt12-cycles-','-v166a-opt12-cycles-')
 t=rep(t,'postcompare/serial-v135/typed"','postcompare/serial-v135/typed166"')
 t=rep(t,'"scripts/bench/native_measurement.py"','"'+str(driver)+'"')
 clock=W/'serial_v166a_formal_motion_clock_v1.py';cp=F/clock.name;once(cp,t);assert not clock.exists()
 spec=dict(prev,tmp=str(cp),path=str(clock),digest=sha(cp))
 order=read(W/'matched-motion-formal-order.json');runs=[]
 for n,a in enumerate(book['runs'],1):
  slot=z['stages']['motion']['slots'][n-1];old=read(Q/'jobs'/(slot+'.json'))
  assert old==order['runs'][a['index']-1] and a['ordinal']==n and a['reference_trial']==old['directory']==slot
  assert all(sha(p)==v for p,v in a['source_sha256'].items())
  assert all(a[k]==v for k,v in old.items()if k not in ('registered','directory','kernel','source_sha256','clock'))
  assert a['clock']==str(Path(prev['path']).resolve()) and a['kernel']==z['kernel']
  name=slot.replace('-opt12-cycles-','-v166a-opt12-cycles-')
  assert not any(p.exists()for p in [B/name,Path('/tmp')/('eos-'+name[3:]),Q/'jobs'/(name+'.json'),Q/'runs'/(name+'.json')])
  digests=dict(a['source_sha256'])
  for path in (helper,driver):digests[str(path.resolve())]=sha(path)
  digests[str(clock.resolve())]=sha(cp)
  r=dict(a,registered=stamp,directory=name,source_sha256=digests,clock=str(clock.resolve()),clock_sha=sha(cp))
  assert r['solver_seconds']==3 and r['vcpu']==1 and r['mib']==4096 and r['batch_size']==24
  runs.append(r)
 assert len(runs)==40
 save(F/'motion.json',dict(book,registered=stamp,runs=runs,clocks={key:spec}))
 runner=R/'typed166.py';review=R/'typed_review166.py'
 text=(R/'typed.py').read_text().replace("F=R/'typed'","F=R/'typed166'").replace("R/'typed.py'","R/'typed166.py'").replace("R/'typed_review.py'","R/'typed_review166.py'").replace('v136a','v166a')
 text=rep(text,"assert stage in ('motion','vision','wrist')","assert stage=='motion'")
 once(runner,text)
 text=rep((R/'typed_review.py').read_text(),"and '-v136a-'in row['directory']","and row['kind']=='motion' and '-v166a-'in row['directory']")
 once(review,text)
 files=dict(cfg['files'])
 for k in [helper,driver,cp,runner,review,F/'motion.json',R/'stage166.py',W/'matched-motion-formal-order.json']:
  files[str(k)]=sha(k)
 save(F/'ready.json',dict(cfg,files=files,runner=str(runner)))
 # Test that both original and current identities are present and checked before dispatch.
 check=runpy.run_path(str(runner));assert check['order']('motion')==F/'motion.json'
 assert check['F']==F and "R/'typed166.py'" in runner.read_text()
 print('ready',sha(F/'ready.json'),len(runs),runs[0]['directory'])
if __name__=='__main__':stage()