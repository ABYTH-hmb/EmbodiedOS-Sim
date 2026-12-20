"""Check each sealed parent with its own verifier, then verify the actual v83 image and its kernel."""
from stage_fixed_locate_v92 import read,verify,sha
from audit_s2_inode import verify_pair
from measurement_kernel import inode_reader_kernel
def validate(w,spec):
    v=verify(w)
    control=read(w/'grasp-stream-v9-repair/joint/seal.json')
    atomic=read(w/'ce-validation/stop-atomic-v1/joint/seal.json')
    assert spec['group']=='Opt1+Opt2' and v['top_sha256']==spec['seed_image']
    assert v['pair_revision']==spec['fixed_implementation']==spec['software_cohort']==spec['locate_seed']
    assert v['fixed_reference']==spec['reference_v9']==control['top_sha256']
    assert sha(control['image'])==control['top_sha256']
    src,=[r for r in read(w/'s4-fixed-order.json')['runs'] if r['directory']==spec['reference_trial']]
    assert src in read(w/'s4-priority-order.json')['runs']
    assert all(spec[k]==src[k] for k in ('group','load','scenario','audits','option','formal','fixed_kernel','revision','control_kernel','kernel','strict_s4_requested','batch_size','clearance_repair'))
    kernel=verify_pair(w,src,control)
    assert kernel==inode_reader_kernel(w.resolve(),'joint',atomic,v['control_kernel'])
    assert sha(kernel)==spec['kernel']==atomic['kernel']==v['kernel']
    assert v['original_solver_sha256']==control['original_solver_sha256']==atomic['original_solver_sha256']
    return v,kernel
