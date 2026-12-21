"""Validate the actual v97f transport image against the v92a fixed workload."""
from pathlib import Path
from stage_release_reader_v97 import verify, REV
from bind_fixed_v92 import validate as validate_reference
from stage_fixed_locate_v92 import read, sha


def validate(work, spec):
    ref = read(work / "postcompare-fixed-v92a.json")["runs"] if not spec["formal"] else read(work / "postcompare-fixed-v92a-formal.json")["runs"]
    base, = [r for r in ref if r["reference_trial"] == spec["reference_trial"] and r['group_round'] == spec['group_round'] and r['load'] == spec['load']]
    old, kernel = validate_reference(work, base)
    current = verify(work)
    owner = read(work / "postcompare/state.json")["chain97f"]
    assert owner['phase'] == 'complete_reviewed' and len(owner['records']) == 5
    assert spec['seed_image'] == owner['seed'] == current['top_sha256']
    assert current['pair_revision'] == spec['software_cohort'] == spec['locate_seed'] == spec['fixed_implementation'] == REV
    assert spec['kernel'] == old['kernel'] == sha(kernel) == owner['kernel']
    assert current['kernel'] == old['parent_kernel'] == spec['parent_kernel']
    for k in ('donor_trial','donor_sha256','original_solver_sha256','fixed_reference','measurement_revision','control_kernel'):
        assert old[k] == current[k], k
    assert {k for k in current['modules'] if current['modules'][k] != old['modules'].get(k)} == {'managed_clearance_transport', 'managed_gate', 'semantic-server'}
    assert set(current['modules']) == set(old['modules'])
    mutable = {'directory','registered','protocol','seed_image','software_cohort','fixed_implementation','locate_seed','baseline','predecessor'}
    assert set(base)==set(spec)
    assert all(spec[k] == base[k] for k in base.keys() - mutable)
    assert spec['baseline']==base['baseline'].replace('v92a-', 'v110a-')
    assert spec['directory']==base['directory'].replace('v92a-', 'v110a-')
    assert spec['predecessor']==(base['predecessor'].replace('v92a-', 'v110a-') if base['predecessor'] else None)
    return dict(current, parent_kernel=current['kernel'], kernel=old['kernel'], kernel_candidate=old['kernel_candidate'], kernel_audit=old['kernel_audit']), kernel
