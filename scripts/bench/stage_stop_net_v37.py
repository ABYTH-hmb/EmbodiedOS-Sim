"""Qualification only. Bind v36a disk bytes to the one-parameter StarryOS build."""
from pathlib import Path
from stage_stop_trace import read,sha,once
import stage_stop_server_guard_v36 as baseline
REV='stop-net-v37'
K='kernel-net-v37a'
PARAM='net/ax-net/src/lib.rs'
def files(work):
    b=work/'postcompare'/K
    return [b/i for i in ('kernel.json','settings.json','source-change.json','net.patch','clippy-finished.json',read(b/'clippy-finished.json')['name']+'.log','kernel.log','tgoskits/'+PARAM,'starryos.elf')]
def kernel(work,orig):
    b=work/'postcompare'/K
    src=read(b/'source-change.json')
    base=work/'inode-reader-kernel-r1'
    ref=read(base/'kernel.json')
    cfg=read(b/'settings.json')
    new=read(b/'kernel.json')
    assert new['control_sha256']==src['baseline_kernel']==ref['sha256']==orig
    assert cfg==dict(read(base/'settings.json'),build_swap_mib=0) and cfg['smp']==new['smp']==1 and new['feature']==cfg['features']=='starry-kernel/embodied'
    assert src['changed']==PARAM and src['ns']==new['slice_ns']==700000 and src['nice']==new['nice']==-5
    assert new['source']==sha(b/'source-change.json')
    stock=work.parents[2]/'source/tgoskits'
    assert src['before']==sha(stock/PARAM) and src['after']==sha(b/'tgoskits'/PARAM)
    assert src['after']=='bb3a4fdd43b6c15b7ee1f526958f48fed13fa5926657e3e7e5ceef002e1a5767'
    assert sha(b/'net.patch')=='04e26a45c424294cd4c602166c451b75d1772bb5364ac323fd5b5b16b0378192'
    assert sha(stock/'components/ax-task/src/runtime/config.rs')==sha(b/'tgoskits/components/ax-task/src/runtime/config.rs')
    assert src['restored']==read(work/'be-admission-kernel-r1/source-change.json')['before']
    for path,digest in src['restored'].items():
        assert sha(b/'tgoskits'/Path(path).relative_to('source/tgoskits'))==digest
    result=read(b/'clippy-finished.json')
    checks=b/(result['name']+'.log')
    assert sha(checks)==result['log'] and 'passed checks: 9, failed checks: 0, skipped checks: 0' in checks.read_text()
    elf=b/'starryos.elf'
    assert new['sha256']==sha(elf)!=orig and elf.stat().st_size==new['size']
    return elf
def verify(work,group,parent):
    assert group=='joint'
    v=baseline.verify(work,group,parent)
    row=read(work/'postcompare-empty-stop-order-v36a.json')['qualification'][0]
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
