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

O=C/'s4-238';T=W/'multicore-194/tgoskits';U=T/'os/StarryOS/kernel/src';H=C/'kernel236/build';D=P/'chain-v238a';N=R/'nl238';A1=W/'postcompare-chain-v238a.json';old=P/'chain-v190a';prev=R/'nl190';kernel=W/'multicore-236/starryos-2.elf'

import contextlib,fcntl,subprocess as sp
os.umask(0o077);assert __debug__
m=runpy.run_path(str(R/'relay142.py'));put=m['put']
def sub(s,x,y):
 assert s.count(x)==1,(s.count(x),x[:35])
 return s.replace(x,y)
def route(x):
 for k,y in [('v190a','v238a'),('chain190a','chain238a'),('observer190.py','observer238.py'),('run190.py','run238.py'),('check190c.py','check238.py'),('nl190','nl238')]:x=x.replace(k,y)
 return x
def generate(a):
 assert all(sha(k)==v for k,v in a['sealed'].items()) and a['order_sha']==sha(old/'registration.json')==sha(W/'postcompare-chain-v190a.json')
 k=read(H/'seal.json')
 assert k['kernel']==sha(kernel)==sha(H/'starryos.elf') and k['base']==a['kernel']==sha(K/'starryos.elf')
 assert k['cores']==2 and k['guest_mib']==4096
 files=[Path(n)for n in a['sealed']if 'v190a'in n and n.endswith(('.py','.sh'))]+[R/'run190.py',R/'observer190.py',R/'check190c.py']
 scripts={}
 ts=(S/'stage_invariant_tsc_v74.py').read_text()
 ts=sub(ts,'"-smp": "1"','"-smp": "2"')
 ts=sub(ts,'receipt["vcpu_handles"] == ["0"]','receipt["vcpu_handles"] == ["0", "1"]')
 scripts[S/'stage_invariant_tsc_mc238.py']=ts
 identity=(S/'formal_design_s3_idle.py').read_text()
 identity=sub(identity,'qemu["vcpu_handles"] == ["0"]','qemu["vcpu_handles"] == ["0","1"] and qemu["kvm_device_open"] and qemu["launch_flags"]=={"-machine":"q35","-accel":"kvm","-cpu":"host,+invtsc","-smp":"2","-m":"4G"}')
 identity=sub(identity,'dict(vcpu=1, mib=4096','dict(vcpu=2, mib=4096')
 scripts[S/'snapshot_mc238.py']=identity
 for path in files:
  dest=Path(route(str(path)));assert dest!=path and not dest.exists()
  t=route(path.read_text())
  if path.name.endswith('_clock.py'):
   t=sub(t,'    assert parent["kernel"]==spec["kernel"]==sha(measurement_kernel)', '''    assert parent["kernel"]==spec["source_kernel"]==sha(measurement_kernel)
    assert spec["source_audit"]==parent["kernel_audit"] and spec["source_candidate"]==parent["kernel_candidate"]
    measurement_kernel=w/"multicore-236/starryos-2.elf"
    assert sha(measurement_kernel)==spec["kernel"]
    parent=dict(parent,kernel=spec["kernel"],kernel_audit=spec["kernel_audit"],kernel_candidate=spec["kernel_candidate"])''')
   t=sub(t,'        (guest/name).symlink_to(item.resolve(strict=True))','''        if name=="smp":
            assert item.read_text().strip()=="1"
            (guest/name).write_text("2\\n")
        else:
            (guest/name).symlink_to(item.resolve(strict=True))''')
  elif path.name.endswith('_prepare.py'):
   t=sub(t,'vcpu=1','vcpu=2')
  elif path.name.endswith('_check.py'):
   t=sub(t,'dict(vcpu=1','dict(vcpu=2')
   t=sub(t,"    assert all(old[k]==row[k] for k in","""    assert old['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
    assert dict(old['resources'],vcpu=2)==row['resources'] and row['vcpu']==2
    assert all(old[k]==row[k] for k in""")
   t=sub(t,"'input_condition','resources','matched_s4'","'input_condition','matched_s4'")
   t=sub(t,"    assert all(hardware[k]==row[k] for k in","""    assert hardware['kernel']==row['source_kernel']==st['chain190a']['kernel']
    assert hardware['kernel_audit']==row['source_audit'] and hardware['kernel_candidate']==row['source_candidate']
    assert row['kernel']==st['chain238a']['kernel']==st['language236']['records'][0]['boxes'][0].get('kernel',st['chain238a']['kernel'])
    assert sha(work/'multicore-236/starryos-2.elf')==row['kernel']
    assert all(hardware[k]==row[k] for k in""".replace("==st['language236']['records'][0]['boxes'][0].get('kernel',st['chain238a']['kernel'])","==read(work/'postcompare/serial-v135/nl236/registration.json')['kernel']"))
   t=sub(t,"'control_kernel','kernel','controller_sha256','runtime_patch_sha','kernel_audit','parent_kernel','kernel_candidate'","'control_kernel','controller_sha256','runtime_patch_sha','parent_kernel'")
   t=sub(t,'    assert cfg["stage"] == tag',"""    assert (guest/'smp').read_text().strip()=='2' and not (guest/'smp').is_symlink()
    assert sha(guest/'starryos.elf')==row['kernel']
    assert cfg["stage"] == tag""")
  elif path.name.endswith('_native.py'):
   t=sub(t,'from formal_design_s3_idle import','from snapshot_mc238 import')
  elif path.name=='audit_pair.py':
   t=sub(t,'import stage_invariant_tsc_v74 as tsc','import stage_invariant_tsc_mc238 as tsc')
   t=sub(t,"'seed','resources','ablation'","'seed','ablation'")
   t=sub(t," assert d['top_sha256']==job['seed_image']", """ assert read(old/'formal-start.json')['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
 assert a['resources']==job['resources']==dict(vcpu=2,mib=4096,acceleration='kvm',solver_wall_s=3)
 assert d['top_sha256']==job['seed_image']""")
  elif path.name=='postcompare_prompt_v190a.py':
   t=sub(t,'machine["vcpu_handles"]==["0"]','machine["vcpu_handles"]==["0","1"] and machine["launch_flags"]["-smp"]=="2"')
  elif path.name=='check190c.py':
   t=sub(t,"'chain187a','chain238a'","'chain187a','chain190a','language195','language197','language198','language199','language200','chain202a','chain203a','language236','chain238a'")
   # The original one-off sequence numbers refer exclusively to the archived v190a first trial.
   t=sub(t,"  if n==1:assert any(r['seq']==757 and r['reobserved_sequence']==773 for r in proof['frames']['box-01']['joint']['blocked'])","  assert all(q['reobserved_sequence']>q['seq'] for b in proof['frames'].values() for q in b['joint']['blocked'])")
  scripts[dest]=t
 for p,t in scripts.items():
  assert not p.exists()
  if p.suffix=='.py':compile(t,str(p),'exec')
  else:sp.run(['bash','-n'],input=t.encode(),check=True)
 assert len(scripts)==18
 book=read(old/'registration.json');book.update(version='v238a',registered=now())
 for i,r in enumerate(book['runs'],1):
  assert r['pair']==i and r['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
  assert r['kernel']==k['base']and r['vcpu']==1 and r['seed_image']==a['seed']and r['image_parent']==a['parent']
  r.update(directory=route(r['directory']),protocol=route(r['protocol']),registered=book['registered'],supplementary='nl-v238a',source_kernel=r['kernel'],source_candidate=r['kernel_candidate'],source_audit=r['kernel_audit'],kernel=k['kernel'],kernel_candidate='smp-vision-v236a',kernel_audit=sha(H/'seal.json'),vcpu=2,resources=dict(r['resources'],vcpu=2))
  assert not(B/r['directory']).exists()and not(Path('/tmp')/('eos-'+r['directory'][3:])).exists()
 return book,scripts
def setup():
 st=read(P/'state.json');a=st['chain190a'];book,scripts=generate(a)
 print(len(scripts),book['runs'][0]['kernel'][:16],len(book['runs']),a['phase'],flush=True)
 if sys.argv[1:]!=['--register']:return
 with (R/'owner.lock').open('a')as lock,contextlib.ExitStack()as ctx:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  u,st=runpy.run_path(str(R/'pair149.py'))['locked'](ctx)
  assert not st['current_trial']and not list(u['fm'].qemu_pids())and not list(R.glob('nl*/pending.json'))and not list((R/'pending').glob('*.json'))
  assert 'chain238a'not in st and not (C/'已锁版.json').exists() and not (C/'PAUSE').exists()
  assert st['chain190a']==a and len(a['records'])==5 and a['released']and a['phase']=='failed_retained'
  assert st['chain203a']['phase']=='complete_reviewed' and len(st['chain203a']['records'])==5
  assert st['chain202a']['phase']=='complete_reviewed' and len(st['chain202a']['records'])==5
  assert read(C/'kernel236/pipeline.json')['phase']=='qualification_review'
  assert read(C/'kernel236/handoff.json')['phase']=='language_review'
  assert all(read(C/('parallel-%s'%n)/'watch.json')['phase']=='reviewed'for n in [236,237])
  done=st['language236'];assert done['phase']=='reviewed' and len(done['records'])==5
  assert all(x['passed']and sha(x['review'])==x['review_sha']for x in done['records'])
  assert all(sha(p)==v for p,v in read(R/'nl236/registration.json')['files'].items())
  seed=runpy.run_path(str(R/'image177.py'))['verify'](W)
  assert seed['top_sha256']==a['seed'] and seed['fixed_parent']==a['parent']
  assert not D.exists()and not N.exists()and not A1.exists()
  D.mkdir();N.mkdir()
  for path,t in scripts.items():
   with path.open('x')as h:h.write(t)
   if path.suffix=='.sh':path.chmod(0o700)
  put(D/'registration.json',book);put(A1,book);assert sha(A1)==sha(D/'registration.json')
  put(N/'expected-wire.json',read(prev/'expected-wire.json'))
  sealed=dict(a['sealed'])
  for p in [*scripts,kernel,R/'recovery190c.py',R/'audit190b.py',N/'expected-wire.json',S/'stage_invariant_tsc_v74.py',R/'nl236/registration.json',R/'nl190/completed.json']:sealed[str(p)]=sha(p)
  state={k:a[k]for k in ('seed','parent','hardware')}
  st['chain238a']=dict(state,kernel=sha(kernel),tag='v238a',phase='ready',sealed=sealed,order=str(A1),order_sha=sha(A1),records=[],running=None)
  put(N/'armed.json',dict(source=sealed,created=now(),order=sha(A1)))
  u['atomic'](P/'state.json',st)
  save(O/'registration.json',read(N/'armed.json'))
  print('registered',sha(A1))
if __name__=='__main__':setup()
