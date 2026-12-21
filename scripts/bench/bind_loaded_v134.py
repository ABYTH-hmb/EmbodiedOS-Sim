"""Verify the full parent image, the control and the running kernel separately."""
from pathlib import Path
from bind_core_v132a import validate
from stage_fixed_locate_v92 import read,sha
from stage_stream_pair_v120 import REV
import stage_stream_pair_v120 as disk

def verify(w,spec,base,old):
    original=read(w/'matched-loaded-stop-order-v11.json')
    cohort='runs' if spec['formal'] else 'qualification'
    ref,=[r for r in original[cohort] if r['group']=='Opt1+Opt2' and r['group_round']==spec['group_round']]
    assert spec['side']=='joint' and spec['revision']=='stop-atomic-v1'
    assert spec['parent_kernel']==ref['kernel']==sha(old)==base['kernel']
    assert spec['parent_image']==ref['parent_image']==base['top_sha256']
    assert spec['directory']==ref['directory'].replace('loadedstop-v11-','loadedstop-v134a-')
    mutable={'directory','index','registered','seed_image','kernel','source_sha256','protocol','clock','stop_variant','baseline','native_sha256'}
    assert all(spec[k]==ref[k]for k in ref.keys()-mutable)
    assert all(sha(k)==v==spec['source_sha256'][k]for k,v in ref['source_sha256'].items())
    assert spec['native_sha256']==sha(w/'postcompare_loaded_v74a_native.py') and spec['studio_session']
    assert spec['protocol']==ref['protocol']=='matched-loaded-stop-v11'
    assert spec['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
    assert spec['sample_hz']==30 and spec['slide_limit_mm']==spec['motion_threshold_mm']==5
    row=read(w/'postcompare-fixed-v132a.json')['runs'][0]
    live,kernel=validate(w,row)
    assert live['kernel']==sha(kernel)==spec['kernel']
    assert live['parent_kernel']==spec['parent_kernel']
    assert live['pair_revision']==spec['stop_variant']==REV
    assert live['pair_builder']==sha(disk.__file__) and live['pair_parent']==spec['parent_image']
    for key in ('donor_trial','donor_sha256','original_solver_sha256','runtime_patch_sha','atomic_builder','control_kernel','control_revision','measurement_revision'):
        assert base[key]==live[key],key
    assert live['verified'] and live['top_sha256']==spec['seed_image']
    return disk_metadata(live,w),kernel

def disk_metadata(live,w):
    v=read(w/'ce-validation'/REV/'joint/seal.json')
    assert all(live[k]==x for k,x in v.items() if k!='kernel')
    assert v['kernel']==live['parent_kernel']
    return v
