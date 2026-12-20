"""Bind the network idle-budget change to the original kernel tree and the v81a guest."""
from pathlib import Path
from hashlib import sha256
from audit_net_kernel_v37 import digest,settings,printf_archive
from bind_fixed_v81 import validate as base_validate
import json, subprocess, re
REV='net-idle-window-v82'
def read(p):return json.loads(p.read_bytes())
def folder(work):return work/'postcompare/kernel-net-v82a'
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
    assert set(source['after'])=={'net/ax-net/src/lib.rs','net/ax-net/src/poll_runtime.rs'}
    assert changed==dict(source['after'],**{str(Path(p).relative_to('source/tgoskits')):h for p,h in source['restored'].items()})
    assert digest(k/'net.patch')==source['patch']
    for name in ('green','fmt','fmtcheck','clippy','kernel'):
        assert (k/(name+'.rc')).read_text().strip()=='0'
    red=(k/'red4.log').read_text()
    green=(k/'green.log').read_text()
    assert 'std tests failed for 1 package(s): ax-net' in red and 'idle wait charged to service' in red
    assert 'only_a_full_idle_interval_restarts_the_service_window ... ok' in green and 'ok: ax-net' in green and '[18/18]' in green and ' ... FAILED' not in green
    assert 'passed checks: 9, failed checks: 0, skipped checks: 0' in (k/'clippy.log').read_text()
    elf=k/'starryos.elf'
    assert digest(elf)==digest(tree/'target/x86_64-unknown-none/release/starryos')!=source['baseline_kernel']
    assert b'D2_NET_IDLE_RESTART wait_ns=' in elf.read_bytes()
    paths=[k/n for n in ('starryos.elf','source-change.json','net.patch','toolchain.json','settings.json','red4.log','green.log','clippy.log','kernel.log','tools/receipt.json')]
    paths+=[tree/name for name in changed]
    return dict(revision=REV,tracked=sum(map(bool,files)),changed=changed,settings=flags,
                seed=read(work/'ce-validation/fixed-depth-wire-v81/joint/seal.json')['top_sha256'],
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
    stamps=re.findall(rb'D2_NET_IDLE_RESTART wait_ns=(\d+)',p.read_bytes())
    assert len(stamps)==1 and int(stamps[0])>=2000000
    return dict(wait_ns=int(stamps[0]),first_observation_only=True,boot_log=digest(p))
