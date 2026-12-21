from pathlib import Path
import runpy,sys,os,contextlib
D=Path(__file__).resolve().parent
lib=runpy.run_path(str(D/'matrix.py'))
globals().update({k:v for k,v in lib.items()if not k.startswith('_')})
def register(stage,n,files):
 a=matrix()
 assert a==read(D/'matrix.json') and len([t for t in a['slots']if t['stage']==stage])==n
 if (C/'已锁版.json').exists():
  sealed=read(C/'已锁版.json')
  assert sealed['mode']=='dual236-formal' and sealed['matrix']==canonical(a) and sealed['kernel']==K2
 spec=dict(stage=stage,through=n,matrix=canonical(a),kernel=K2,resources=RES,runner=Path(__file__).name,sha=sha(__file__),files={str(p):sha(p)for p in files})
 ready=D/'ready';ready.mkdir(exist_ok=True)
 p=ready/(stage+'.json')
 if not p.exists():exclusive(p,spec)
 assert read(p)==spec
 print(stage,n,'prepared only')

import subprocess
oldreg=P/'deadline-v132a/register.py'
seal=C/'kernel236/build/seal.json'
def sub(x,y,z):
 assert x.count(y)==1,(y[:80],x.count(y))
 return x.replace(y,z)
def paths(idle):
 return ('idle135b','idle213b','v135b','v213b','idle','idle-v135b') if idle else ('core132a','core212a','v132a','v212a','formal','s4-v132a-formal')
def generate(idle):
 old,key,v,nv,mode,folder=paths(idle)
 s=read(P/'state.json')
 a=s[old];src=P/folder;dest=P/folder.replace(v,nv)
 orig=Path(a['order']);order=orig.with_name(orig.name.replace(v,nv))
 assert sha(orig)==a['order_sha256']==sha(src/'registration.json') and s['core132a']['kernel']==a['kernel']==read(seal)['base']
 assert K2==read(seal)['kernel'] and read(seal)['cores']==2
 assert s['core132a']['seed']==a['seed']==M['load']()['image']
 book=read(orig);created=now()
 def route(x):
  if not x:return x
  return x.replace('fixed-v132a-','fixed-v212a-').replace('hold-idle-v132a-','hold-idle-v212a-').replace('fixed-v135b-','fixed-v213b-')
 assert len(book['runs'])==(10 if idle else 12)
 stage='fixed-idle' if idle else 'fixed-s4'
 slots=M['load']()['stages'][stage]['slots']
 for i,r in enumerate(book['runs']):
  assert r['formal']==(idle or i>=2)and r['load']==('idle'if idle or i==0 else 'S4')
  assert r['strict_s4_requested']==(r['load']=='S4') and r['seed_image']==a['seed'] and r['kernel']==a['kernel']
  assert len(r['audits'])==(14 if r['load']=='idle'else 19)
  if r['formal']:
   assert r['pair']==r['group_round']==(i+1 if idle else i-1)
   if idle:assert r['baseline']==slots[r['pair']-1]
   else:assert r['reference_trial']==slots[-1] and r['directory'].replace('-v132a-','-')==slots[r['pair']-1]
  before=r['directory']
  for field in ('directory','baseline','predecessor'):r[field]=route(r[field])
  assert before!=r['directory'] and nv in r['directory']
  if i:assert r['predecessor']==book['runs'][i-1]['directory']
  r.update(kernel=K2,kernel_candidate='smp-vision-v236a',kernel_audit=sha(seal),registered=created)
 book.update(registered=created,tag=nv,source_control=sha(orig),cohort='dual236-formal')
 if not idle:
  book.pop('qualification_sha',None)
  book.update(diagnostic='同镜像双核固定流程。先空载与满载资格，再同一版本满载十次。',source_qualification=sha(Path(a['qual_order'])))
 files={}
 module='bind_idle_v135b' if idle else 'bind_core_v132a'
 bind='bind_fixed_'+nv
 bsrc=f"""from pathlib import Path
from {module} import validate as prior
from stage_fixed_locate_v92 import read,sha
def validate(work,spec):
 original=work/'{orig.name}'
 assert sha(original)=='{sha(orig)}'
 prior_rows=read(original)['runs']
 order=work/'{order.name}'
 st=read(work/'postcompare/state.json');a=st['{key}']
 assert a['order_sha256']==sha(order)==sha(work/'postcompare/{dest.name}/registration.json')
 rows=read(order)['runs']
 assert len(rows)==len(prior_rows)
 ix,=[i for i,x in enumerate(rows)if spec==x]
 ref=prior_rows[ix]
 assert set(spec)==set(ref) and all(spec[k]==ref[k]for k in ref.keys()-{{'kernel','kernel_candidate','kernel_audit','registered','directory','baseline','predecessor'}})
 for k in ('directory','baseline','predecessor'):
  z=ref[k]
  if z:z=z.replace('fixed-v132a-','fixed-v212a-').replace('hold-idle-v132a-','hold-idle-v212a-').replace('fixed-v135b-','fixed-v213b-')
  assert spec[k]==z
 metadata,kernel=prior(work,ref)
 assert sha(kernel)==ref['kernel']==metadata['kernel']==st['core132a']['kernel']==st['ack89']['candidate_kernel']
 assert metadata['top_sha256']==a['seed']==spec['seed_image'] and ref['kernel_audit']==st['ack89']['audit']
 target=work/'multicore-236/starryos-2.elf'
 assert sha(target)==spec['kernel']==a['kernel']==st['chain238a']['kernel']=='{K2}'
 assert spec['kernel_audit']=='{sha(seal)}' and spec['kernel_candidate']=='smp-vision-v236a'
 return dict(metadata,kernel=spec['kernel'],kernel_candidate=spec['kernel_candidate'],kernel_audit=spec['kernel_audit']),target
"""
 files[S/(bind+'.py')]=bsrc
 prefix='postcompare_fixed_'+v+'_'+mode+'_'
 originals=[W/(prefix+u+'.py')for u in ['clock','main','prepare']]+[src/name for name in ['audit_s2_inode.py','audit_fixed_dispatch.py','audit_placement_feedback.py','run.py','review.py']]
 for path in originals:
  assert sha(path)==a['sealed'][str(path)]
  result=dest/path.name if path.parent==src else W/path.name.replace(v,nv)
  x=path.read_text().replace(orig.name,order.name).replace(folder,dest.name).replace(prefix,prefix.replace(v,nv)).replace('from '+module+' import validate','from '+bind+' import validate')
  if path.name.endswith('_clock.py'):
   x=sub(x,'prefix+"'+v+'-"','prefix+"'+nv+'-"')
   x=sub(x,'run_live_v74.py','run_live_mc239a.py')
   x=sub(x,'        (guest/name).symlink_to(item.resolve(strict=True))','''        if name=="smp":
            assert item.read_text().strip()=="1"
            with (guest/name).open("x")as f:f.write("2"+chr(10))
        else:
            (guest/name).symlink_to(item.resolve(strict=True))''')
  if path.name.endswith('_prepare.py'):
   x=sub(x,'boot["guest_cpu"]==1','boot["guest_cpu"]==2')
   x=sub(x,'dict(vcpu=1','dict(vcpu=boot["guest_cpu"]')
  if path.name.endswith('_main.py'):
   x=sub(x,'qemu["vcpu_handles"]==["0"]','qemu["vcpu_handles"]==["0","1"]')
   x=sub(x,'stage_invariant_tsc_v74','stage_invariant_tsc_mc238')
  if path.name=='audit_s2_inode.py':
   x=sub(x,'dict(vcpu=1','dict(vcpu=2')
  if path.name=='run.py':
   left,right=x.split('def scan():')
   x=left+'def scan():'+right.replace(old,key)
   if not idle:x=sub(x,'2<=idx<=11','0<=idx<=11')
  if path.name=='review.py':
   x=sub(x,'from stage_invariant_tsc_v74 import launch_identity,ratio_bounds','from stage_invariant_tsc_mc238 import launch_identity,ratio_bounds')
   left,right=x.split('def evaluate(t):')
   x=left+'def evaluate(t):'+right.replace("st['core132a']","st['"+key+"']")
   x=sub(x,"'seed','resources','ablation','start_mode'","'seed','ablation','start_mode'")
   x=sub(x," for p in t.glob('step-*-response.json'):", """ ref=read(B/spec['reference_trial']/'formal-start.json')
 assert ref['resources']==dict(vcpu=1,mib=4096,solver_wall_s=3,acceleration='kvm')
 assert a['resources']==dict(ref['resources'],vcpu=2)
 assert read(t/'exp_a/boot-evidence.json')['guest_cpu']==2
 for p in t.glob('step-*-response.json'):""")
   x=sub(x,"a['kernel']==spec['kernel']==st['ack89']['candidate_kernel']",f"a['kernel']==spec['kernel']==st['chain238a']['kernel']=='{K2}' and st['core132a']['kernel']==st['ack89']['candidate_kernel']")
   x=sub(x,"spec['kernel_audit']==st['ack89']['audit']",f"spec['kernel_audit']=='{sha(seal)}' and spec['kernel_candidate']=='smp-vision-v236a'")
   x=sub(x," tid,={i for v in rows if 'qemu' in v for i,k in v['qemu']['threads'].items() if k[0]=='vcpu'}",""" tids=sorted({i for v in rows if 'qemu' in v for i,k in v['qemu']['threads'].items() if k[0]=='vcpu'})
 assert len(tids)==2 and read(t/'qemu-identity.json')['vcpu_handles']==['0','1']""")
   x=sub(x,"   if k=='qemu':v['vcpu']=threads[tid]","""   if k=='qemu':
    per={tid:threads[tid]for tid in tids}
    assert all(y>=0 for a in per.values()for y in a.values())
    v['vcpu_threads']=per
    v['vcpu']={q:sum(a[q]for a in per.values())for q in ('cpu','wait','slices')}""")
   x=sub(x,'return dict(pid=ids,vcpu=tid,proof=cpu','return dict(pid=ids,vcpu=tids,proof=cpu')
   x=sub(x,"  out.append(v)\n vals=[(z['done']", """  out.append(v)
 assert all(sum(v['vcpu_threads'][i]['cpu']for v in out)>0 for i in tids)
 vals=[(z['done']""")
  files[result]=x
 for p,src_text in files.items():compile(src_text,str(p),'exec')
 assert len(files)==9 and dest/'review.py'in files
 return key,book,files,dest,order
