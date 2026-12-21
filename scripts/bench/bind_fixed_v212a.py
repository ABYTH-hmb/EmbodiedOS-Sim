from pathlib import Path
from bind_core_v132a import validate as prior
from stage_fixed_locate_v92 import read,sha
def validate(work,spec):
 original=work/'postcompare-fixed-v132a-formal.json'
 assert sha(original)=='277869e82c7c4bb2a1d1e54a9fd92637eb560cfb3a55c6c4e937e1236aca2c0b'
 prior_rows=read(original)['runs']
 order=work/'postcompare-fixed-v212a-formal.json'
 st=read(work/'postcompare/state.json');a=st['core212a']
 assert a['order_sha256']==sha(order)==sha(work/'postcompare/s4-v212a-formal/registration.json')
 rows=read(order)['runs']
 assert len(rows)==len(prior_rows)
 ix,=[i for i,x in enumerate(rows)if spec==x]
 ref=prior_rows[ix]
 assert set(spec)==set(ref) and all(spec[k]==ref[k]for k in ref.keys()-{'kernel','kernel_candidate','kernel_audit','registered','directory','baseline','predecessor'})
 for k in ('directory','baseline','predecessor'):
  z=ref[k]
  if z:z=z.replace('fixed-v132a-','fixed-v212a-').replace('hold-idle-v132a-','hold-idle-v212a-').replace('fixed-v135b-','fixed-v213b-')
  assert spec[k]==z
 metadata,kernel=prior(work,ref)
 assert sha(kernel)==ref['kernel']==metadata['kernel']==st['core132a']['kernel']==st['ack89']['candidate_kernel']
 assert metadata['top_sha256']==a['seed']==spec['seed_image'] and ref['kernel_audit']==st['ack89']['audit']
 target=work/'multicore-236/starryos-2.elf'
 assert sha(target)==spec['kernel']==a['kernel']==st['chain238a']['kernel']=='5541b1886edefa4faf0baaf437831e661e27640f7b9364f91bd050d1f39bab96'
 assert spec['kernel_audit']=='41df445f416a72c4bdea400c13d50a3554b0d899cdeaba9f762e77aab2fbd612' and spec['kernel_candidate']=='smp-vision-v236a'
 return dict(metadata,kernel=spec['kernel'],kernel_candidate=spec['kernel_candidate'],kernel_audit=spec['kernel_audit']),target
