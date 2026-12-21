from pathlib import Path
from stage_fixed_locate_v92 import read,sha
from bind_loaded_v134 import verify as original
def verify(w,spec,base,old):
 parent=w/'postcompare-loaded-v134a-order.json'
 assert sha(parent)=='ceda0461266e3051d851753cc16eb562783bc4e91de3754b19e736e42a2011fe'
 ref=read(parent)['runs' if spec['formal'] else 'qualification'][spec['index']-1]
 metadata,prior=original(w,ref,base,old)
 assert sha(prior)==ref['kernel']==read(w/'postcompare/state.json')['core132a']['kernel']
 assert spec['directory']==ref['directory'].replace('v134a-','v206a-')
 assert set(spec)==set(ref) and all(spec[k]==ref[k] for k in ref.keys()-{'directory','kernel','resources','vcpu','clock','registered','source_sha256','protocol'})
 assert spec['protocol']==ref['protocol'].replace('v134a','v206a')
 assert spec['resources']==dict(ref['resources'],vcpu=2) and ref['vcpu']==1 and spec['vcpu']==2
 assert spec['resources']==dict(vcpu=2,mib=4096,solver_wall_s=3,acceleration='kvm')
 assert spec['clock']==ref['clock'].replace('v134a','v206a')
 assert all(spec['source_sha256'][k]==h==sha(k) for k,h in ref['source_sha256'].items())
 assert all(sha(k)==h for k,h in spec['source_sha256'].items())
 kernel=w/'multicore-200/starryos-2.elf'
 assert sha(kernel)==spec['kernel']==read(w/'postcompare/state.json')['chain202a']['kernel']=='0963cfb73e16618560975c0dab2649529d92acd178dc59fa6189680bf1429dda'
 assert metadata['top_sha256']==spec['seed_image']
 return metadata,kernel
