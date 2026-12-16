"""Validate the private Pilot-reconnect guest against its F2 registration."""
from pathlib import Path
import sys, os, hashlib, json
REPO=Path(__file__).resolve().parents[2]
W=REPO/'build/bench/D2-opt2-integration'
OUT=W/'ce-validation/reviews/matched-pilot-drop-v1'
ORDER=W/'matched-pilot-drop-order-v1.json'
PRE=OUT/'preboot-01'
INITIAL='119b19476a9938c007a0c8ab68ab5fe28c692dc5a376e41511197f7a47430fb4'
FIRST='dfb28c6806e5417d683729f1953f73dbc26ca31fc181d49da06983f6b38adc1b'
LIB='86fd563f1c4e9b347215ad0c082a5b5e0ae43fcffc590c9f6fe0e077d33f6201'

def read(p):
    return json.loads(p.read_text())

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

SLEEP04='cc548eece59de4ad57901a5b0eabcbd49a118764525b9a4dfadfd17ee483c57d'

def schedule():
    if not __debug__:
        raise RuntimeError('Assertions required for boot verification')
    assert digest(ORDER)==INITIAL==read(OUT/'registration.json')['order']
    assert digest(PRE/'replacement.json')==FIRST
    a=read(ORDER)
    row=read(PRE/'replacement.json')
    orig=a['runs'][0]
    assert row['index']==1 and row['attempt']==2 and row['directory']==orig['directory']+'-a2'
    assert all(row[k]==v for k,v in orig.items() if k not in ('registered','clock','directory','attempt','source_sha256'))
    diag=read(PRE/'diagnostic.json')
    assert digest(PRE/'diagnostic.json')==row['retirement'] and diag['original']==orig['directory']
    assert diag['physics_released'] and not any(diag[k]for k in ('matrix_credit','submitted','booted','scene_created'))
    a['runs'][0]=row
    folder=OUT/'sleep-04'
    assert digest(folder/'registration.json')==SLEEP04
    reg=read(folder/'registration.json')
    assert reg['order']==INITIAL and reg['first']==FIRST
    assert reg['diagnostic']==digest(folder/'retirement.json') and reg['manifest']==digest(folder/'replacement.json')
    diag=read(folder/'retirement.json')
    orig=a['runs'][3]
    assert diag['registration']==orig and diag['diagnostic_only'] and not diag['formal_metrics'] and diag['released']
    assert diag['reason']=='host_sleep_during_workflow' and [e['id']for e in diag['observed_power_events']]==[42,1]
    alt=read(folder/'replacement.json')
    assert alt['index']==4 and alt['attempt']==2 and alt['directory']==orig['directory']+'-a2'==diag['replacement']
    assert all(alt[k]==v for k,v in orig.items() if k not in ('registered','clock','directory','attempt','source_sha256'))
    assert all(alt['source_sha256'][k]==v for k,v in orig['source_sha256'].items())
    a['runs'][3]=alt
    return a

def verify(guest):
    if not __debug__: raise RuntimeError('Assertions required')
    assert guest.parent==Path('/tmp') and guest==guest.resolve(strict=True)
    assert guest.stat().st_uid==os.getuid() and guest.stat().st_mode&0o077==0
    assert guest.name.startswith('eos-formal-pilotdrop-v1-')
    tag='D2-'+guest.name[4:]
    row,=[r for r in schedule()['runs'] if r['directory']==tag]
    assert row['formal'] and row['protocol']=='matched-pilot-drop-v1' and row['kind']=='pilotdrop' and row['revision']=='pilot-drop-v2'
    assert row==read(W/'ce-validation/jobs'/(tag+'.json'))
    assert all(digest(REPO/p)==v for p,v in row['source_sha256'].items())
    state=read(W/'matched-pilot-drop-state.json')
    assert state['directory']==tag and state['phase']=='running' and state['index']==row['index'] and state['formal']
    cfg=read(guest/'continue-run.json')
    root=W.parent/tag
    assert cfg['stage']==tag and cfg['kernel_sha256']==row['kernel']
    assert cfg['qemu_accel']=='kvm' and cfg['solver_wall_budget_s']==row['solver_seconds']==3 and cfg['verify_robot_model']
    seed=read(root/'seed-storage.json')
    assert cfg['seed_inode']==(guest/'seed.img').stat().st_ino==seed['image_inode']
    assert seed['top_sha256']==row['seed_image'] and seed['measurement_revision']==row['revision']
    assert read(root/'relay-start.json')['loopback'] and read(root/'relay-start.json')['port']==row['relay']
    lib=guest/'qemu_https_mss.so'
    assert lib.is_file() and not lib.is_symlink() and lib.stat().st_uid==os.getuid()
    info=read(root/'https-mss.json')
    assert info['bytes']==row['https_mss']==1200
    assert info['source']==row['https_mss_source_sha256']==digest(REPO/'scripts/bench/qemu_https_mss.c')
    assert info['library']==digest(lib)==LIB
    sys.path.insert(0,str(W))
    from run_s4_priority import inherited_slot
    assert inherited_slot()==state['pid'] and not (root/'formal-start.json').exists()
    assert not (root/'exp_a/fault-ready.json').exists()

if __name__=='__main__':
    verify(Path(sys.argv[1]))
