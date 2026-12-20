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

def serial_registration(tag, original):
    # A replay uses a new guest name and the optimized kernel. Match the
    # original F2 slot first, then bind the running job to the sole dispatcher.
    pc = W / 'postcompare'
    root = Path('/mnt/d/core/StarryOS_多核优化_20261219/formal-241')
    state = read(pc/'state.json')
    live = state['pilot214']
    assert state['current_trial']==live['running']==tag
    assert live['stage']=='pilot-drop' and live['phase']=='running'
    dispatch=live['dispatch']
    assert Path(dispatch).name==dispatch
    ticket=read(root/'pending'/(dispatch+'.json'))
    assert ticket['id']==dispatch and ticket['owner']==live['owner']
    n=len(live['records'])+1
    assert 1<=n<=10 and ticket['slot']=='pilot-drop-%03d'%n
    ready=root/'ready/pilot-drop.json'
    spec=read(ready)
    assert spec['stage']=='pilot-drop' and spec['through']==10
    assert ticket['runner_sha']==spec['sha']==digest(root/spec['runner'])
    assert spec['matrix']==read(root.parent/'已锁版.json')['matrix']
    assert all(digest(REPO/key)==value for key,value in spec['files'].items())
    manifest=root/'pilot214/pilot-drop.json'
    assert digest(manifest)==live['order_sha']==spec['files'][str(manifest)]
    row=read(manifest)['runs'][n-1]
    slot,=[t for t in read(root/'matrix.json')['slots'] if t['id']==ticket['slot']]
    assert row['directory']==tag and row['reference_trial']==slot['control']
    assert (Path('/tmp')/('eos-'+tag[3:])/'smp').read_text().strip()=='2'
    assert row['ordinal'] == row['group_round'] == n
    assert row['group'] == 'Opt1+Opt2' and row['side'] == 'joint'
    assert tag == 'D2-formal-pilotdrop-v1-v214a-opt12-cycles-r' + str(n)
    base, = [r for r in original if r['directory'] == slot['control']]
    assert base == read(W / 'ce-validation/jobs' / (slot['control'] + '.json'))
    changed = {'directory', 'clock', 'kernel', 'registered', 'source_sha256','vcpu','resources'}
    assert all(row[k] == base[k] for k in base.keys() - changed)
    assert all(row['source_sha256'][k] == v for k, v in base['source_sha256'].items())
    assert row['parent_kernel'] == base['kernel']
    assert row['kernel'] == spec['kernel'] == state['chain238a']['kernel']
    assert row['seed_image'] == read(W/'ce-validation'/row['revision']/'joint/seal.json')['top_sha256'] == base['seed_image']
    assert row['clock_sha'] == digest(Path(row['clock']))
    assert row['resources'] == dict(vcpu=2, mib=4096, acceleration='kvm', solver_wall_s=3)
    assert row['vcpu']==2 and base['vcpu']==1 and row['resources']==dict(base['resources'],vcpu=2)
    return row, live['owner']


def verify(guest):
    if not __debug__: raise RuntimeError('Assertions required')
    assert guest.parent==Path('/tmp') and guest==guest.resolve(strict=True)
    assert guest.stat().st_uid==os.getuid() and guest.stat().st_mode&0o077==0
    assert guest.name.startswith('eos-formal-pilotdrop-v1-')
    tag='D2-'+guest.name[4:]
    original = schedule()['runs']
    if tag.startswith('D2-formal-pilotdrop-v1-v214a-'):
        row, owner = serial_registration(tag, original)
    else:
        row, = [r for r in original if r['directory'] == tag]
        state = read(W / 'matched-pilot-drop-state.json')
        assert state['directory'] == tag and state['phase'] == 'running'
        assert state['index'] == row['index'] and state['formal']
        owner = state['pid']
    assert row['formal'] and row['protocol']=='matched-pilot-drop-v1' and row['kind']=='pilotdrop' and row['revision']=='pilot-drop-v2'
    assert row==read(W/'ce-validation/jobs'/(tag+'.json'))
    assert all(digest(REPO/p)==v for p,v in row['source_sha256'].items())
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
    assert owner and inherited_slot()==owner and not (root/'formal-start.json').exists()
    assert not (root/'exp_a/fault-ready.json').exists()

if __name__=='__main__':
    verify(Path(sys.argv[1]))
