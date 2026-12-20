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

import contextlib,fcntl
D=C/'parallel-237';tag='v237q';H=B/'D2-hwaccel-verification'
elf=W/'multicore-236/starryos-2.elf'
artifact=C/'kernel236/build'
digest=read(artifact/'seal.json')['kernel']
seed=Q/'parallel-v106a/joint/seal.json'
engine=D/'engine.py'
audit=D/'review.py'
def change(x,a,b):
 assert x.count(a)==1,(a[:40],x.count(a))
 return x.replace(a,b)
def prepare():
 assert sha(elf)==sha(artifact/'starryos.elf')==digest!=read(R/'nl200/registration.json')['kernel']
 assert read(artifact/'seal.json')['cores']==2 and read(artifact/'seal.json')['change']==read(artifact.parent/'change.json')
 assert all(sha(k)==v for k,v in read(R/'ready/parallel.json')['files'].items())
 files={}
 live=(H/'run_live.py').read_text()
 live=change(live,'            (out / "boot-evidence.json").write_text','''            from current_native_trial import qemu_runtime_identity
            hw=qemu_runtime_identity(pid)
            assert hw['pid']==pid and hw['kvm_device_open'] and hw['kvm_vm_open'] and hw['vcpu_handles']==['0','1']
            assert hw['launch_flags']=={'-machine':'q35','-accel':'kvm','-cpu':'host','-smp':'2','-m':'4G'}
            assert hw['seed_drive']['snapshot']=='on' and hw['seed_drive']['format']=='qcow2'
            with (out/'measured-vcpus.json').open('x') as f:json.dump(hw,f)
            (out / "boot-evidence.json").write_text''')
 files[H/'run_live_mc237.py']=change(live,'guest_cpu=1','guest_cpu=len(hw["vcpu_handles"])')
 q=(W/'parallel_q2_prepare.py').read_text()
 q=change(q,'boot["guest_cpu"]==1','boot["guest_cpu"]==2')
 q=change(q,'vcpu=1','vcpu=boot["guest_cpu"]')
 files[W/'parallel_q2_prepare_mc237.py']=change(q,'assert row["directory"]','assert row["vcpu"]==boot["guest_cpu"]==2 and row["mib"]==4096 and row["solver_seconds"]==3\nassert row["directory"]')
 files[S/'parallel_mc237.py']=change((S/'postcompare_native_parallel_v98c.py').read_text(),'vcpu=1','vcpu=2')
 x=(P/'parallel-runner-v106a.py').read_text()
 x=change(x,"K98=pc/'kernel-ack-v89a/starryos.elf'","K98=W/'multicore-236/starryos-2.elf'")
 x=change(x,"assert k==st['chain97f']['kernel']",f"assert k=='{digest}'!=st['chain202a']['kernel']\n assert sha(pc/'kernel-ack-v89a/starryos.elf')==st['chain97f']['kernel']")
 x=change(x,'measurement_kernel=w/"postcompare/kernel-ack-v89a/starryos.elf"','measurement_kernel=w/"multicore-236/starryos-2.elf"')
 x=change(x,'owner["chain97f"]["kernel"]',repr(digest))
 x=change(x,'dict(base,directory=name','dict(base,vcpu=2,directory=name')
 x=change(x,'scripts/bench/postcompare_native_parallel_v98c.py','scripts/bench/parallel_mc237.py')
 x=change(x,' compile(src,str(clock)',""" change('D2-hwaccel-verification/run_live.py','D2-hwaccel-verification/run_live_mc237.py')
 change('parallel_q2_prepare.py','parallel_q2_prepare_mc237.py')
 change('        (guest/name).symlink_to(item.resolve(strict=True))','''        if name=="smp":
            assert spec["vcpu"]==2 and item.read_text().strip()=="1"
            with (guest/name).open("x") as f:f.write("2"+chr(10))
        else:
            (guest/name).symlink_to(item.resolve(strict=True))''')
 compile(src,str(clock)""")
 x=change(x,",K98)})",",K98,S98/'parallel_mc237.py',W/'parallel_q2_prepare_mc237.py',B/'D2-hwaccel-verification/run_live_mc237.py',Path(__file__).with_name('review.py'),Path(__file__).with_name('prepare.py'))})")
 files[engine]=x
 y=(P/'parallel-review-v103d.py').read_text()
 y=change(y,"P98/'parallel-runner-v98.py'","Path(__file__).with_name('engine.py')")
 y=change(y,'dict(vcpu=1,','dict(vcpu=row["vcpu"],')
 y=change(y,"  res=detailed98(t,row98)",'''  hw=read(t/'exp_a/measured-vcpus.json');obs=read(t/'qemu-identity.json')
  assert hw['pid']==obs['pid']==read(t/'formal-start.json')['guest_pid']
  assert hw['vcpu_handles']==obs['vcpu_handles']==['0','1'] and row98['vcpu']==2
  assert hw['launch_flags']==obs['launch_flags'] and obs['kvm_vm_open'] and obs['kvm_device_open']
  res=detailed98(t,row98)''')
 y=change(y,"使用 1 个虚拟处理器","使用 2 个虚拟处理器")
 y=change(y,"cp=dc/f","cp=Path(__file__).parent/f")
 y=change(y,"note=V/","note=Path(__file__).parent/")
 y=change(y,'20261218.csv','20261219.csv')
 y=y[:y.index("  subprocess.run([sys.executable,'-B',str(V/'report.py')],check=True)")]+"  atomic(pc/'state.json',st)\n"
 files[audit]=y
 for p,txt in files.items():compile(txt,str(p),'exec')
 n=dict(__name__='dry',__file__=str(engine));exec(compile(x,str(engine),'exec'),n)
 assert n['kernel98']()==digest
 src,row=n['derive98'](tag,False,seed,read(seed),read(Q/'vision-poll-v1/joint/seal.json'))
 donor=Path('/tmp')/('eos-'+read(seed)['donor_trial'][3:])
 assert (donor/'smp').read_text().strip()=='1' and sha(donor/'starryos.elf')==row['control_kernel']
 assert row['vcpu']==2 and row['iterations']==8 and row['deadline_ms']==[1000,1000,500] and row['kernel']==digest
 assert not (B/row['directory']).exists()
 print(tag,row['directory'],row['vcpu'],row['kernel'][:16],row['seed_image'][:16],flush=True)
 return files
if __name__=='__main__':
 assert __debug__ and sys.argv[1:]==['--check']
 files=prepare()
 for f,src in files.items():
  p=D/('preview-'+f.name)
  if not p.exists():p.write_text(src)
  assert p.read_text()==src
 print('dry only',len(files))
