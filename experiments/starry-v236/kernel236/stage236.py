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

O=C/'kernel236';T=W/'multicore-194/tgoskits';U=T/'os/StarryOS/kernel/src';H=O/'build';D=R/'nl236'

import subprocess as sp,shutil,difflib,contextlib,fcntl
os.umask(0o077)
assert __debug__
U=R/'nl172';D=R/'nl236'
m=runpy.run_path(str(R/'relay142.py'))
def put(f,data):
 f.parent.mkdir(parents=True,exist_ok=True)
 if f.exists():
  assert f.read_bytes()==data,f.name
  return
 with f.open('xb')as h:h.write(data)
def dump(f,v):put(f,json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2).encode())
def route(t):
 return t.replace('v172c','v236a').replace('v172','v236').replace('nl172','nl236').replace('chain172','chain236').replace('language172','language236').replace('verify172','verify236').replace('queue172','queue236').replace('supplement172','supplement236').replace('supplement-172-','supplement-236-')
def sub(t,a,b):
 assert t.count(a)==1,('expected unique anchor',a[:24],t.count(a))
 return t.replace(a,b)
def setup(write):
 z=m['load']();old=read(U/'registration.json');book=read(U/'order.json')
 assert z['kernel']==old['kernel']==sha(K/'starryos.elf')
 assert all(sha(k)==h for k,h in {**old['files'],**old['original_results']}.items())
 seed=runpy.run_path(str(R/'image172.py'))['verify'](W)
 assert seed['top_sha256']==old['actual_image'] and seed['fixed_parent']==z['image']
 seal=H/'seal.json';k=read(seal);elf=seal.parent/'starryos.elf';new=k['kernel']
 assert k['cores']==2 and k['base']==old['kernel'] and sha(elf)==new and new!=k['base']
 assert 'SMP=2\n' in (seal.parent/'build.log').read_text()
 allboots=[read(f)for f in C.glob('boot-*/receipt.json')]
 for n,h in [(1,k['base']),(2,new)]:
  passed=[q for q in allboots if q['n']==n and q['kernel']==h and q['seed']==old['actual_image'] and q['ok'] and q['success']==60 and q['released'] and 'smp = '+str(n) in q['cpu_log'] and len(q['cpu_delta_ms'])==n and min(q['cpu_delta_ms'].values())>0]
  assert len(passed)>=2
 kernel=W/'multicore-236/starryos-2.elf'
 if write:kernel.parent.mkdir(exist_ok=True)
 if write and not kernel.exists():shutil.copyfile(elf,kernel)
 if write:assert sha(kernel)==new
 hdr="assert z['kernel']=="+repr(k['base'])+";z=dict(z,kernel="+repr(new)+")"
 scripts={}
 for key,h in old['files'].items():
  f=Path(key)
  if f.suffix not in ('.py','.sh') or f.name in ('test172.py','pair149.py','language161.py','image172.py'):continue
  dst=Path(route(key));assert f!=dst
  t=route(f.read_text())
  if f.name=='queue172.py':
   t=t[:t.index('def main():')]
   t=sub(t,";z=m['load']()",";z=m['load']()\n"+hdr)
   t=sub(t,"['language236','language156']","['language236','language156','language172','language191','language192','chain187a','chain190a','language195','language197','language198','language199','language200','chain202a','chain203a']")
   t=sub(t,"  assert all(a[k]==control[k]for k in ('resources','gate'", """  assert control['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
  assert a['resources']==dict(control['resources'],vcpu=2)
  assert all(a[k]==control[k]for k in ('gate'""")
  if f.name=='verify172.py':
   t=sub(t,";z=m['load']();read=", ";z=m['load']();"+hdr+";read=")
   t=sub(t," assert cfg['qemu_accel']", """ assert (guest/'smp').read_text().strip()=='2' and not (guest/'smp').is_symlink()
 assert sha(guest/'starryos.elf')==z['kernel']
 assert cfg['qemu_accel']""")
  if f.name=='postcompare_language_v172_clock.py':
   t=sub(t,"assert task['kernel']==spec['kernel'] and task", "assert task['kernel']=="+repr(new)+" and spec['kernel']=="+repr(k['base'])+" and task")
   t=sub(t,'        original,measurement_kernel=validate(w,spec)',"""        original,measurement_kernel=validate(w,spec)
        assert sha(measurement_kernel)==spec['kernel']
        measurement_kernel=w/'multicore-236/starryos-2.elf'
        assert sha(measurement_kernel)==task['kernel']
        spec=dict(spec,kernel=task['kernel'])""")
   t=sub(t,"    assert spec==dict(controller_spec,seed_image=versioned['top_sha256'])", "    assert controller_spec['kernel']=="+repr(k['base'])+" and task['kernel']=="+repr(new)+"\n    assert spec==dict(controller_spec,seed_image=versioned['top_sha256'],kernel=task['kernel'])")
   t=sub(t,'        (guest/name).symlink_to(item.resolve(strict=True))',"""        if name=='smp':
            assert item.read_text().strip()=='1'
            (guest/name).write_text('2\\n')
        else:
            (guest/name).symlink_to(item.resolve(strict=True))""")
  if f.name in ('postcompare_language_v172_prepare.py','postcompare_language_v172.py'):t=sub(t,'vcpu=1','vcpu=2')
  if f.name in ('postcompare_language_v172.py','native_design_prompt_idle_v172.py'):
   v='qemu' if f.name.startswith('postcompare') else 'machine'
   t=sub(t,'["0"]','["0","1"] and '+v+'["launch_flags"]["-smp"]=="2"')
  if f.name=='postcompare_capture_v172.py':
   t=sub(t,'identity=qemu_runtime_identity(boot_pid)',"""identity=qemu_runtime_identity(boot_pid)
assert identity['vcpu_handles']==['0','1'] and identity['kvm_vm_open']
assert identity['launch_flags']=={'-machine':'q35','-accel':'kvm','-cpu':'host,+invtsc','-smp':'2','-m':'4G'}""")
  if f.suffix=='.py':compile(t,str(dst),'exec')
  else:sp.run(['bash','-n'],input=t.encode(),check=True)
  scripts[dst]=t
 assert len(scripts)==12
 assert book['origin']==sha(W/'design-native-idle-series-order.json')
 created=now()
 for i,x in enumerate(book['runs'],1):
  assert x['pair']==i and x['qualified_top_sha256']==seed['top_sha256'] and x['kernel']==k['base'] and x['input_condition']=='design-verbatim'
  name=route(x['directory'])
  assert not(B/name).exists() and not(Path('/tmp')/('eos-'+name[3:])).exists()
  x.update(directory=name,kernel=new,registered=created)
 print('silicon',new[:16],'unchanged image',old['actual_image'][:16],'scripts',len(scripts),'registered',write,flush=True)
 if not write:return
 for path,t in scripts.items():
  put(path,t.encode())
  if path.suffix=='.sh':path.chmod(0o700)
 dump(D/'order.json',book);dump(W/'postcompare-language-v236.json',book)
 files={str(f):sha(f)for f in [*scripts,kernel,R/'image172.py',R/'language161.py',R/'pair149.py',U/'registration.json',Q/'nl-v172/joint/seal.json']}
 reg=dict(stage=old['stage'],created=created,plan=old['plan'],actual_image=old['actual_image'],parent=old['parent'],kernel=new,files=files,original_results=old['original_results'],trial_role='independent 2 vCPU SMP sensor kernel qualification, not in the prior 705',control_kernel=k['base'])
 dump(D/'registration.json',reg);dump(C/'registration236.json',reg)
 runpy.run_path(str(R/'queue236.py'))['check_plan']()
if __name__=='__main__':
 with (R/'owner.lock').open('a')as l:
  fcntl.flock(l,fcntl.LOCK_EX|fcntl.LOCK_NB)
  assert not read(P/'state.json')['current_trial'] and not list((R/'pending').glob('*.json'))
  setup(sys.argv[1:]==['--register'])
