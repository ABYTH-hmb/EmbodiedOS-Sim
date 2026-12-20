"""Authorize only registered, running S3 idle language trials for the tested segment limit."""
from pathlib import Path
import sys,os,runpy,re,json
R=Path(__file__).resolve().parent.relative_to(Path.cwd()); P=R.parent;W=P.parent;B=W.parent
def validate_image(guest,tag,z):
 assert guest==Path('/tmp')/('eos-'+tag[3:]) and guest==guest.resolve(strict=True)
 assert guest.stat().st_uid==os.getuid() and not guest.stat().st_mode&0o077
 root=B/tag
 read=lambda f:json.loads(f.read_bytes())
 import hashlib
 sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
 cfg=read(guest/'continue-run.json');seed=read(root/'seed-storage.json')
 assert cfg['stage']==tag and cfg['kernel_sha256']==z['kernel']==read(root/'kernel-transition.json')['observed']
 assert (guest/'smp').read_text().strip()=='2' and not (guest/'smp').is_symlink()
 assert sha(guest/'starryos.elf')==z['kernel']
 assert cfg['qemu_accel']=='kvm' and cfg['solver_wall_budget_s']==3 and cfg['verify_robot_model']
 assert cfg['seed_inode']==(guest/'seed.img').stat().st_ino==seed['image_inode']
 assert seed['top_sha256']=='8027a68be53c8d59051d011a781c1719c19c54c8707ec3edfa62ed0fed780196' and seed['fixed_parent']==z['image'] and seed['measurement_revision']=='stop-atomic-v1'
 assert seed['revision']==cfg['clearance_revision']=='placement-worker'
 lib=guest/'qemu_https_mss.so'
 assert lib.is_file() and not lib.is_symlink() and lib.stat().st_uid==os.getuid()
 info=read(root/'https-mss.json')
 assert info==read(B/'D2-formal-pilotdrop-v1-v152a-opt12-cycles-r1/https-mss.json')
 assert info['bytes']==1200 and info['source']==sha(Path('scripts/bench/qemu_https_mss.c'))
 assert info['library']==sha(lib)=='86fd563f1c4e9b347215ad0c082a5b5e0ae43fcffc590c9f6fe0e077d33f6201'
 assert not (root/'formal-start.json').exists() and not (root/'exp_a/fault-ready.json').exists()
def main(guest):
 if not __debug__:raise RuntimeError('Assertions required')
 match=re.fullmatch('eos-formal-design-(single)-idle-v236a-opt12-cycles-r([1-5])(?:-a2)?',guest.name)
 assert match
 stage=match[1]+'-idle';n=int(match[2]);tag='D2-'+guest.name[4:]
 m=runpy.run_path(str(R/'relay142.py'));z=m['load']();assert z['kernel']=='77a08fd721a85a0bcf3d9caaeebc66e961b496c4f88969a88e903858c23b6adc';z=dict(z,kernel='5541b1886edefa4faf0baaf437831e661e27640f7b9364f91bd050d1f39bab96');read=m['read'];sha=m['sha']
 st=read(P/'state.json');live=st['language236'];owner=read(R/'owner.json')
 assert st['current_trial']==live['running']==tag and live['phase']=='running' and m['alive'](owner['pid'],owner['ticks'])
 sys.path[:0]=[str(Path("scripts/bench").resolve()),str(W.resolve()),str((B/"D2-hwaccel-verification").resolve())]
 from run_s4_priority import inherited_slot
 assert live['owner']==inherited_slot() and live['owner']
 D=R/'nl236';spec=read(D/'registration.json');ticket=D/'pending.json';req=read(ticket)
 assert req['stage']==stage=='single-idle'and req['n']==n and req['id']==live['dispatch']
 assert req['spec']==sha(D/'registration.json')and spec['plan']==sha(R/'plan.json')and spec['stage']==stage
 assert all(sha(k)==v for k,v in spec['files'].items())
 assert sha(W/'postcompare-language-v236.json')==sha(D/'order.json')==live['single_order_sha']
 assert len(live['records'])==n-1 and not list((R/'pending').glob('*.json'))
 task=read(D/'order.json')['runs'][n-1]
 assert task['directory']==tag and task['pair']==n and task['reference_trial']==req['slot']==z['stages'][stage]['slots'][n-1]
 assert task['formal']and task['load']=='idle'and task['mode']==match[1]and task['scenario']=='S3'and task['group']=='Opt1+Opt2'
 base,=[x for x in read(W/'design-native-idle-series-order.json')['runs']if x['directory']==req['slot']]
 assert all(task[k]==v for k,v in base.items()if k not in ('attempt','clock_exclusion_of','preflight_exclusion_of','registered','kernel','qualified_top_sha256','directory'))
 assert task['attempt']==1 and task['kernel']==z['kernel']and task['qualified_top_sha256']==spec['actual_image']
 validate_image(guest,tag,z)
if __name__=='__main__':main(Path(sys.argv[1]))
