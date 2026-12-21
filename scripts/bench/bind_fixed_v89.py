"""Bind the active-open ACK candidate to the original kernel and v88a disk."""
from pathlib import Path
from hashlib import sha256
from audit_net_kernel_v37 import digest,settings,printf_archive
from bind_fixed_v88 import validate as base_validate
import json, subprocess, re
REV='active-ack-v89'
def read(p):return json.loads(p.read_bytes())
def folder(work):return work/'postcompare/kernel-ack-v89a'
def audit(work):
    k=folder(work)
    tree=k/'tgoskits'
    src=work.parents[2]/'source/tgoskits'
    original=work/'inode-reader-kernel-r1'
    baseline=read(original/'kernel.json')
    reference=read(k.parent/'kernel-net-v37a/source-change.json')
    source=read(k/'source-change.json')
    assert digest(src/'target/debug/tg-xtask')==reference['xtask_sha']
    assert digest(original/'starryos.elf')==source['baseline_kernel']==baseline['sha256']==reference['baseline_kernel']
    assert source['restored']==reference['restored']==read(work/'be-admission-kernel-r1/source-change.json')['before']
    assert read(k/'settings.json')==dict(read(original/'settings.json'),build_swap_mib=0)
    assert digest(tree/'Cargo.lock')==digest(src/'Cargo.lock')
    tools=read(k/'toolchain.json')
    assert tools['compiler']==digest(Path.home()/'local/bin/x86_64-linux-musl-gcc')
    assert tools['specs']==digest(Path.home()/'.local/opt/musl/musl-gcc.specs')
    assert digest(printf_archive(tree))==digest(printf_archive(src))
    flags=settings(original/'build.log',src)
    assert flags==settings(k/'kernel.log',tree) and len(flags)==7
    assert ('SMP=1' in flags) and 'starry-kernel/embodied' in flags[-1]
    assert source['tree']==reference['tree']==subprocess.check_output(['git','-C',src,'rev-parse','HEAD:source/tgoskits']).decode().strip()
    assert not subprocess.check_output(['git','-C',src,'status','--porcelain','-uno','--','.'])
    files=subprocess.check_output(['git','-C',src,'ls-files','-z']).decode().split(chr(0))
    changed={p:digest(tree/p)for p in files if p and digest(tree/p)!=digest(src/p)}
    assert set(source['after'])=={'net/ax-net/src/tcp.rs'}
    assert changed==dict(source['after'],**{str(Path(p).relative_to('source/tgoskits')):h for p,h in source['restored'].items()})
    assert digest(k/'ack.patch')==source['patch']
    for name in ('green','fmtcheck','clippy','kernel'):
        assert (k/(name+'.rc')).read_text().strip()=='0'
    red=(k/'red.log').read_text()
    assert (k/'red.rc').read_text().strip()=='101'
    assert 'outbound ACK timer still active' in red and 'left: 10000' in red
    green=(k/'green.log').read_text()
    assert 'outbound_segments_acknowledged_without_a_timer ... ok' in green and '167 passed; 0 failed' in green and '3 passed; 0 failed' in green and ' ... FAILED' not in green
    assert 'passed checks: 9, failed checks: 0, skipped checks: 0' in (k/'clippy.log').read_text()
    elf=k/'starryos.elf'
    assert digest(elf)==digest(tree/'target/x86_64-unknown-none/release/starryos')!=source['baseline_kernel']
    assert b'D2_ACTIVE_RX_ACK immediate=1' in elf.read_bytes()
    paths=[k/n for n in ('starryos.elf','source-change.json','ack.patch','toolchain.json','settings.json','red.log','green.log','clippy.log','kernel.log','red.patch','fmtcheck.log')]
    paths+=[tree/name for name in changed]
    return dict(revision=REV,tracked=sum(map(bool,files)),changed=changed,settings=flags,
                seed=read(work/'ce-validation/fixed-route-wire-v88/joint/seal.json')['top_sha256'],
                before=baseline['sha256'],after=digest(elf),files={str(p.relative_to(k)):digest(p)for p in paths})
def validate(work,spec):
    k=folder(work)
    doc=k/'audit-complete.json'
    proof=read(doc)
    assert digest(doc)==spec['kernel_audit'] and proof['revision']==spec['kernel_candidate']==REV
    assert all(digest(k/n)==h for n,h in proof['files'].items())
    assert proof['after']==spec['kernel'] and proof['before']==spec['parent_kernel'] and proof['seed']==spec['seed_image']
    parent,kernel=base_validate(work,dict(spec,kernel=spec['parent_kernel']))
    assert digest(kernel)==parent['kernel']==spec['parent_kernel']
    return dict(parent,parent_kernel=parent['kernel'],kernel=proof['after'],kernel_candidate=REV,kernel_audit=digest(doc)),k/'starryos.elf'
def boot(trial):
    p=Path('/tmp')/('eos-'+trial.name[3:])/'run/serial.log'
    n=p.read_bytes().count(b'D2_ACTIVE_RX_ACK immediate=1')
    assert n==1,n
    return dict(verified=True,marker_count=n,first_data_only=True,boot_log=digest(p))
