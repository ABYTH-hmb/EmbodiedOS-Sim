from pathlib import Path
from stage_fixed_locate_v92 import read,sha
from bind_stop_v133b import verify as original
def verify(w,spec,base,old):
 parent=w/'postcompare-empty-stop-order-v133b.json'
 assert sha(parent)=='7df7ca938d09eabf984f7335ec6727272116bfd02e951ec6403057aca3a8fc22'
 ref=read(parent)['runs' if spec['formal'] else 'qualification'][spec['index']-1]
 metadata,prior=original(w,ref,base,old)
 assert sha(prior)==ref['kernel']==read(w/'postcompare/state.json')['core132a']['kernel']
 assert spec['directory']==ref['directory'].replace('v133b-','v239a-')
 assert set(spec)==set(ref) and all(spec[k]==ref[k] for k in ref.keys()-{'directory','kernel','resources','vcpu','clock','registered','source_sha256','protocol'})
 assert spec['protocol']==ref['protocol'].replace('v133b','v239a')
 assert spec['resources']==dict(ref['resources'],vcpu=2) and ref['vcpu']==1 and spec['vcpu']==2
 assert spec['resources']==dict(vcpu=2,mib=4096,solver_wall_s=3,acceleration='kvm')
 assert spec['clock']==ref['clock'].replace('v133b','v239a')
 assert all(spec['source_sha256'][k]==h==sha(k) for k,h in ref['source_sha256'].items())
 assert all(sha(k)==h for k,h in spec['source_sha256'].items())
 kernel=w/'multicore-236/starryos-2.elf'
 assert sha(kernel)==spec['kernel']==read(w/'postcompare/state.json')['chain238a']['kernel']=='5541b1886edefa4faf0baaf437831e661e27640f7b9364f91bd050d1f39bab96'
 assert metadata['top_sha256']==spec['seed_image']
 return metadata,kernel
