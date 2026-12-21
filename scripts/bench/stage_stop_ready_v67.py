"""Qualification-only clock instrumentation. The original disk and kernel are immutable."""
from pathlib import Path
import json
import stage_stop_queue_probe_v67 as probe
stage=probe.stage
from stage_stop_trace import sha,read

K='kernel-ready-v44a'
REV='stop-ready-v67'

def files(work):
    d=work/'postcompare'/K
    tracked=read(d/'changes.json')
    return [Path(probe.__file__).resolve(),*[d/x for x in ('kernel.json','settings.json','scope.md','changes.json','review.json','ready.patch','starryos.elf')],*[d/'tgoskits'/x for x in tracked]]

def kernel(work,orig):
    d=work/'postcompare'/K
    build=read(d/'kernel.json')
    proof=read(d/'review.json')
    assert proof['settings']==read(d/'settings.json')==dict(read(work/'inode-reader-kernel-r1/settings.json'),build_swap_mib=0)
    assert build['control_sha256']==orig==read(work/'inode-reader-kernel-r1/kernel.json')['sha256']
    assert proof['tracked']>9000 and build['proof']==sha(d/'review.json')
    assert all(sha(d/'tgoskits'/f)==digest for f,digest in proof['sources'].items())
    assert set(proof['sources'])==set(read(d/'changes.json'))
    assert build['sha256']==sha(d/'starryos.elf')!=orig and sha(d/'ready.patch')==build['patch']
    assert proof['settings']['smp']==1 and proof['settings']['features']=='starry-kernel/embodied'
    assert sha(d/proof['build_log'])==proof['build_sha256']
    return d/'starryos.elf'

def verify(work,group,parent):
    v=probe.verify(work,group,parent)
    assert group=='joint' and v['pair_revision']==probe.REV and v['pair_builder']==sha(Path(probe.__file__))
    elf=kernel(work,v['kernel'])
    return dict(v,baseline_pair=v['pair_revision'],baseline_builder=v['pair_builder'],baseline_kernel=v['kernel'],
        pair_revision=REV,pair_builder=sha(Path(__file__)),kernel=sha(elf))

def check_transition(work,row,version,control):
    assert not row['formal'] and row['group']=='Opt1+Opt2' and row['stop_variant']==REV
    assert version['baseline_kernel']==row['baseline_kernel']==sha(control)
    elf=kernel(work,version['baseline_kernel'])
    assert sha(elf)==row['kernel']==version['kernel']
    assert version['top_sha256']==row['seed_image'] and version['pair_parent']==row['parent_image']
    return elf
