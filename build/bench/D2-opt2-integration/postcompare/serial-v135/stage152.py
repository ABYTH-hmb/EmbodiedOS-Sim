from pathlib import Path
import os,sys,runpy,json
os.umask(0o077)
R=Path(__file__).resolve().parent;P=R.parent;W=P.parent;B=W.parent;Q=W/'ce-validation'
repo=Path.cwd()
R=R.relative_to(repo);P=R.parent;W=P.parent;B=W.parent;Q=W/'ce-validation'
m=runpy.run_path(str(R/'relay142.py'));z=m['load']();read=m['read'];sha=m['sha']
F=R/'pilot152';orig=R/'pilot';boot=Path('scripts/bench/verify_matched_pilot_boot.py')
assert __debug__ and sha(boot)=='e1f6bce5f1861dbe127a6fc0c6db84f4da7498817595134702d2f7c904c502c7'
def once(p,txt):
 if not p.exists():
  with p.open('x')as f:f.write(txt)
 assert p.read_text()==txt
def write(p,obj):
 once(p,json.dumps(obj,ensure_ascii=False,indent=1,allow_nan=False))
def stage():
 old=R/'ready/pilot-drop.json'
 assert sha(old)=='f7694d772e005e8044be98c54e6793dae72d6cb701f12fc854a258c6fffcf453'
 cfg=read(old);assert all(sha(k)==v for k,v in cfg['files'].items())
 once(F/'created.txt',m['now']()if not(F/'created.txt').exists()else (F/'created.txt').read_text())
 order=read(orig/'pilot-drop.json')
 runner=R/'pilot152.py'
 src=(R/'pilot.py').read_text().replace("F=R/'pilot'","F=R/'pilot152'").replace("R/'pilot.py'","R/'pilot152.py'").replace('v136c','v152a').replace('pilot136','pilot152')
 assert src.count('pilot152')>=6 and 'v136c'not in src
 compile(src,str(runner),'exec');once(runner,src)
 item,=order['clocks'].values()
 parent=Path(item['tmp']);target=W/'serial_v152a_pilot_drop_v1_clock.py';tmp=F/target.name
 assert sha(parent)==item['digest']==sha(item['path'])
 code=parent.read_text().replace('v136c','v152a').replace('/serial-v135/pilot/','/serial-v135/pilot152/').replace('pilot136','pilot152')
 # Limit cleanup on a pre-boot exception to the owned, inactive private simulator.
 assert code.count('if (formal_carry and physics.poll() is None')==1
 code=code.replace('if (formal_carry and physics.poll() is None','if ((formal_carry or measurement=="pilotdrop") and physics.poll() is None')
 assert 'serial-v135/pilot152/pilot-drop.json' in code and 'v152a-' in code
 compile(code,str(target),'exec');once(tmp,code)
 item.update(tmp=str(tmp),path=str(target),digest=sha(tmp))
 assert not target.exists()
 legacy=runpy.run_path(str(boot))['schedule']()['runs']
 for ix,row in enumerate(order['runs']):
  old=legacy[row['index']-1]
  assert old==read(Q/'jobs'/(row['reference_trial']+'.json')) and old['group_round']==row['group_round']==ix+1
  assert all(sha(k)==v for k,v in row['source_sha256'].items())
  name=row['directory'].replace('v136c','v152a')
  assert name=='D2-formal-pilotdrop-v1-v152a-opt12-cycles-r%d'%(ix+1)
  assert not any(p.exists()for p in (B/name,Q/'jobs'/(name+'.json'),Q/'runs'/(name+'.json'),Path('/tmp')/('eos-'+name[3:])))
  row['source_sha256'].update({str(target.resolve()):sha(tmp),str(boot):sha(boot)})
  row.update(directory=name,registered=(F/'created.txt').read_text(),clock=str(target.resolve()),clock_sha=sha(tmp))
  assert all(row[k]==old[k]for k in old.keys()-{'directory','clock','kernel','registered','source_sha256'})
  assert all(row['source_sha256'][k]==v for k,v in old['source_sha256'].items())
  assert row['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
 neworder=F/'pilot-drop.json';write(neworder,order)
 cfg.update(runner=str(runner))
 for p in [neworder,tmp,runner,boot,R/'stage152.py']:cfg['files'][str(p)]=sha(p)
 write(F/'ready152.json',cfg)
 assert len(order['runs'])==10
 print('sealed',len(cfg['files']),sha(neworder)[:16],sha(F/'ready152.json')[:16])
if __name__=='__main__':stage()
