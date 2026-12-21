"""Qualification only. Bind v11 disk bytes to the one-parameter StarryOS build."""
from pathlib import Path
from stage_stop_trace import read,sha,once
import stage_stop_wire_v11 as baseline
REV='stop-fair-v29'
K='kernel-fair-v29a'
PARAM='components/ax-task/src/runtime/config.rs'
def files(work):
    b=work/'postcompare'/K
    return [b/i for i in ('kernel.json','settings.json','source-change.json','fair.patch','clippy3.log','kernel.log','tgoskits/'+PARAM,'starryos.elf')]
def kernel(work,orig):
    b=work/'postcompare'/K
    src=read(b/'source-change.json')
    base=work/'inode-reader-kernel-r1'
    ref=read(base/'kernel.json')
    cfg=read(b/'settings.json')
    new=read(b/'kernel.json')
    assert new['control_sha256']==src['baseline_kernel']==ref['sha256']==orig
    assert cfg==read(base/'settings.json') and cfg['smp']==new['smp']==1 and new['feature']==cfg['features']=='starry-kernel/embodied'
    assert src['changed']==PARAM and src['ns']==new['slice_ns']==2000000
    assert new['source']==sha(b/'source-change.json')
    stock=work.parents[2]/'source/tgoskits'
    assert src['before']==sha(stock/PARAM) and src['after']==sha(b/'tgoskits'/PARAM)
    assert (b/'tgoskits'/PARAM).read_text()==once((stock/PARAM).read_text(),'NORMALIZED_FAIR_SLICE_NS: u64 = 700_000;','NORMALIZED_FAIR_SLICE_NS: u64 = 2_000_000;')
    assert src['restored']==read(work/'be-admission-kernel-r1/source-change.json')['before']
    for path,digest in src['restored'].items():
        assert sha(b/'tgoskits'/Path(path).relative_to('source/tgoskits'))==digest
    assert 'passed checks: 6, failed checks: 0, skipped checks: 0' in (b/'clippy3.log').read_text()
    elf=b/'starryos.elf'
    assert new['sha256']==sha(elf)!=orig and elf.stat().st_size==new['size']
    return elf
def verify(work,group,parent):
    assert group=='joint'
    v=baseline.verify(work,group,parent)
    row=read(work/'matched-empty-stop-order-v11.json')['qualification'][1]
    assert row['kernel']==v['kernel'] and row['seed_image']==v['top_sha256']
    assert row['stop_variant']==v['pair_revision']==baseline.REV
    elf=kernel(work,v['kernel'])
    return dict(v,baseline_pair=v['pair_revision'],baseline_builder=v['pair_builder'],baseline_kernel=v['kernel'],
                pair_revision=REV,pair_builder=sha(Path(__file__)),kernel=sha(elf))
def check_transition(work,row,version,control):
    assert not row['formal'] and row['group']=='Opt1+Opt2' and row['stop_variant']==REV
    assert version['baseline_kernel']==row['baseline_kernel']==sha(control)
    path=kernel(work,version['baseline_kernel'])
    assert sha(path)==row['kernel']==version['kernel']!=row['baseline_kernel']
    assert version['top_sha256']==row['seed_image'] and version['pair_parent']==row['parent_image']
    return path
