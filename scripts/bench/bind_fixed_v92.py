"""Bind the active-open ACK candidate to the original kernel and paired-depth disk derived from v88a."""
from pathlib import Path
from hashlib import sha256
from audit_net_kernel_v37 import digest,settings,printf_archive
from bind_fixed_disk_v92 import validate as base_validate
import json, subprocess, re
REV='active-ack-v89'
def read(p):return json.loads(p.read_bytes())
def folder(work):return work/'postcompare/kernel-ack-v89a'
def validate(work,spec):
    k=folder(work)
    doc=k/'audit-complete.json'
    proof=read(doc)
    assert digest(doc)==spec['kernel_audit'] and proof['revision']==spec['kernel_candidate']==REV
    assert all(digest(k/n)==h for n,h in proof['files'].items())
    assert proof['after']==spec['kernel'] and proof['before']==spec['parent_kernel'] and proof['seed']==read(work/'ce-validation/fixed-route-wire-v88/joint/seal.json')['top_sha256']
    parent,kernel=base_validate(work,dict(spec,kernel=spec['parent_kernel']))
    prior=read(work/'ce-validation/fixed-pair-deflate-v91/joint/seal.json')
    assert prior['fixed_parent']==proof['seed']
    assert parent['fixed_parent']==prior['top_sha256'] and parent['top_sha256']==spec['seed_image']
    assert digest(kernel)==parent['kernel']==spec['parent_kernel']
    return dict(parent,parent_kernel=parent['kernel'],kernel=proof['after'],kernel_candidate=REV,kernel_audit=digest(doc)),k/'starryos.elf'
def boot(trial):
    p=Path('/tmp')/('eos-'+trial.name[3:])/'run/serial.log'
    n=p.read_bytes().count(b'D2_ACTIVE_RX_ACK immediate=1')
    assert n==1,n
    return dict(verified=True,marker_count=n,first_data_only=True,boot_log=digest(p))
