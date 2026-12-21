from pathlib import Path
import os,sys,runpy,time,json,csv,hashlib,collections,math,statistics,datetime as dt
C=Path(__file__).resolve().parent.parent;B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';Q=W/'ce-validation';S=Path('scripts/bench');Doc=Path('docs');K=P/'kernel-ack-v89a';A=K/'tgoskits'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
def csvr(f):
 with f.open(encoding='utf-8-sig')as h:return list(csv.DictReader(h))
def savecsv(f,rows):
 with f.open("w",encoding="utf-8-sig",newline='')as fp:
  writer=csv.DictWriter(fp,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def save(f,obj):
 tmp=f.with_suffix(f.suffix+'.new');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2));tmp.replace(f)
def now():return dt.datetime.now().astimezone().isoformat(timespec='seconds')

D=Path(__file__).resolve().parent;L=P/'loaded-v74a'
sha236='5541b1886edefa4faf0baaf437831e661e27640f7b9364f91bd050d1f39bab96'
elf=W/'multicore-236/starryos-2.elf'
sys.path[:0]=[str(S.resolve()),str(W.resolve()),str(P.resolve())]
def sub(t,a,b):
 assert t.count(a)==1,(a,t.count(a))
 return t.replace(a,b)
def generate(loaded):
 v='240a' if loaded else '239a'
 old='134a' if loaded else '133b'
 base='loaded134' if loaded else 'stop133'
 state=read(P/'state.json')
 src=state[base]
 p=Path(src['order']);assert sha(p)==src['order_sha']
 book=read(p);assert len(book['qualification'])==1 and len(book['runs'])==10
 assert sha(elf)==state['chain238a']['kernel']==sha236
 assert state['chain238a']['phase']=='complete_reviewed' and state['chain238a']['released']
 order=p.with_name(p.name.replace(old,v))
 folder=P/(('loaded-v' if loaded else 'stop-v')+v)
 runner=next(Path(k) for k in book['qualification'][0]['source_sha256'] if '_driver_v'+old[:3] in k)
 driver=D/('driver'+v+'.py')
 name='bind_loaded_v134' if loaded else 'bind_stop_v133b'
 binding=S/('bind_mc'+v+'.py')
 files={}
 files[binding]=f"""from pathlib import Path
from stage_fixed_locate_v92 import read,sha
from {name} import verify as original
def verify(w,spec,base,old):
 parent=w/'{p.name}'
 assert sha(parent)=='{src["order_sha"]}'
 ref=read(parent)['runs' if spec['formal'] else 'qualification'][spec['index']-1]
 metadata,prior=original(w,ref,base,old)
 assert sha(prior)==ref['kernel']==read(w/'postcompare/state.json')['core132a']['kernel']
 assert spec['directory']==ref['directory'].replace('v{old}-','v{v}-')
 assert set(spec)==set(ref) and all(spec[k]==ref[k] for k in ref.keys()-{{'directory','kernel','resources','vcpu','clock','registered','source_sha256','protocol'}})
 assert spec['protocol']==ref['protocol'].replace('v{old}','v{v}')
 assert spec['resources']==dict(ref['resources'],vcpu=2) and ref['vcpu']==1 and spec['vcpu']==2
 assert spec['resources']==dict(vcpu=2,mib=4096,solver_wall_s=3,acceleration='kvm')
 assert spec['clock']==ref['clock'].replace('v{old}','v{v}')
 assert all(spec['source_sha256'][k]==h==sha(k) for k,h in ref['source_sha256'].items())
 assert all(sha(k)==h for k,h in spec['source_sha256'].items())
 kernel=w/'multicore-236/starryos-2.elf'
 assert sha(kernel)==spec['kernel']==read(w/'postcompare/state.json')['chain238a']['kernel']=='{sha236}'
 assert metadata['top_sha256']==spec['seed_image']
 return metadata,kernel
"""
 live=(L/'run_live_v74.py').read_text()
 live=sub(live,'            (out / "boot-evidence.json").write_text','''            from current_native_trial import qemu_runtime_identity
            hw=qemu_runtime_identity(pid)
            assert hw["pid"]==pid and hw["kvm_device_open"] and hw["kvm_vm_open"] and hw["vcpu_handles"]==["0","1"]
            assert hw["launch_flags"]=={"-machine":"q35","-accel":"kvm","-cpu":"host,+invtsc","-smp":"2","-m":"4G"}
            assert hw['seed_drive']['snapshot']=='on' and hw['seed_drive']['format']=='qcow2'
            with (out/'measured-vcpus.json').open('x') as f:json.dump(hw,f)
            (out / "boot-evidence.json").write_text''')
 files[L/('run_live_mc'+v+'.py')]=sub(live,'guest_cpu=1','guest_cpu=len(hw["vcpu_handles"])')
 entry=W/'postcompare_loaded_v74a_entry.py' if loaded else S/'native_empty_stop.py'
 target=W/('loaded_mc'+v+'_entry.py') if loaded else S/('native_empty_stop_mc'+v+'.py')
 files[target]=sub(entry.read_text(),'dict(vcpu=1','dict(vcpu=2')
 clock=Path(book['qualification'][0]['clock'])
 init=clock.with_name(clock.name.replace('clock','prepare'))
 x=sub(init.read_text().replace('v'+old,'v'+v),'boot["guest_cpu"]==1','boot["guest_cpu"]==2')
 files[init.with_name(init.name.replace(old,v))]=sub(x,'dict(vcpu=1','dict(vcpu=boot["guest_cpu"]')
 x=sub(clock.read_text(),name,binding.stem).replace('v'+old,'v'+v)
 x=sub(x,'run_live_v74.py','run_live_mc'+v+'.py')
 x=sub(x,entry.name,target.name)
 x=sub(x,'        (guest/name).symlink_to(item.resolve(strict=True))','''        if name=="smp":
            assert spec["vcpu"]==2 and item.read_text().strip()=="1"
            with (guest/name).open("x")as f:f.write("2"+chr(10))
        else:
            (guest/name).symlink_to(item.resolve(strict=True))''')
 files[clock.with_name(clock.name.replace(old,v))]=x
 x=sub(runner.read_text(),name,binding.stem).replace('v'+old,'v'+v)
 x=sub(x,'==(3,1,4096)','==(3,2,4096)')
 x=sub(x,'stage_invariant_tsc_v74','stage_invariant_tsc_mc238')
 if not loaded:
  x=sub(x,'from native_empty_stop import audit','from '+target.stem+' import audit')
  x=sub(x,"row['kernel']==recorded['kernel']==actual['observed']",f"row['kernel']=='{sha236}'==actual['observed']")
 files[driver]=x
 for k,t in files.items():compile(t,str(k),'exec')
 added={str(k.resolve()):hashlib.sha256(t.encode()).hexdigest() for k,t in files.items()}
 for f in (elf,S/'stage_invariant_tsc_mc238.py',Path(__file__),p,S/'current_native_trial.py',entry,clock,init,runner):
  added[str(f.resolve())]=sha(f)
 for key in ['qualification','runs']:
  for n,row in enumerate(book[key],1):
   assert row['index']==n and row['group_round']==n and row['formal']==(key=='runs')
   assert row['vcpu']==1 and row['sample_hz']==30 and row['slide_limit_mm']==row['motion_threshold_mm']==5
   assert row['seed_image']==state['core132a']['seed'] and row['kernel']==state['core132a']['kernel']
   assert row['clock']==str(clock) and row['resources']==dict(vcpu=1,mib=4096,solver_wall_s=3,acceleration='kvm')
   row.update(registered=now(),directory=row['directory'].replace('v'+old+'-','v'+v+'-'),kernel=sha236,vcpu=2,resources=dict(row['resources'],vcpu=2),protocol=row['protocol'].replace('v'+old,'v'+v),clock=row['clock'].replace('v'+old,'v'+v))
   assert all(k not in row['source_sha256'] or row['source_sha256'][k]==h for k,h in added.items())
   row['source_sha256'].update(added)
   assert not (B/row['directory']).exists() and not (Q/'jobs'/(row['directory']+'.json')).exists()
 assert not order.exists() and not folder.exists()
 return files,book,order,folder,driver,binding
def check(loaded,install=False):
 files,book,order,folder,driver,binding=generate(loaded)
 for p,t in files.items():
  assert not p.exists(),p
  q=D/('preview-'+p.name)
  if not q.exists() and not install:q.write_text(t)
  assert q.read_text()==t
 if install:
  for p,t in files.items():
   with p.open('x')as f:f.write(t)
  folder.mkdir();(folder/'validation.lock').touch(exist_ok=False)
  with order.open('x')as f:json.dump(book,f,ensure_ascii=False,indent=2)
 row=book['qualification'][0]
 for k,h in row['source_sha256'].items():
  if Path(k).exists():assert sha(k)==h,k
  else:assert not install and Path(k).name in [x.name for x in files]
 seed=read(Q/row['revision']/row['side']/'seal.json');pair=read(B/read(W/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
 donor=Path('/tmp')/('eos-'+pair[row['side']][3:]);assert (donor/'smp').read_text().strip()=='1'
 print(row['directory'],len(book['runs']),row['seed_image'][:16],len(row['source_sha256']),flush=True)
 return order,folder,driver
if __name__=='__main__':
 assert sys.argv[1:]==['--check'] and __debug__
 for mode in (False,True):check(mode)
