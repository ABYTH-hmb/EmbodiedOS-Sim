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

old=C/'kernel234';O=C/'kernel236';T=W/'multicore-194/tgoskits';U=T/'os/StarryOS/kernel/src';H=O/'build';D=R/'nl200'

import subprocess as sp,shutil,fcntl
os.umask(0o077)
assert __debug__
n=2;tree=T;arch=C/'kernel-source.tgz'
d=H
with (R/'owner.lock').open('a')as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 st=read(P/'state.json')
 assert not st['current_trial'] and not list(R.glob('nl*/pending.json')) and not list((R/'pending').glob('*.json'))
 assert not any(p.read_text().strip().startswith('qemu-system') for p in Path('/proc').glob('[0-9]*/comm')if p.exists())
 assert not (C/'PAUSE').exists() and not (C/'已锁版.json').exists()
 assert dt.datetime.now()<dt.datetime(2026,12,20,16,30)
 baseline=sha(K/'starryos.elf')
 assert baseline=='77a08fd721a85a0bcf3d9caaeebc66e961b496c4f88969a88e903858c23b6adc'
 control,=C.glob('k2-*/seal.json')
 dual=sha(W/'multicore-194/starryos-2.elf')
 assert dual==read(control)['kernel']==sha(control.parent/'starryos.elf')=='a9dd696e8bf4215e9c1a910ace84446d0975fb44b962a1442aa88f7113d1406e'
 change=read(O/'change.json')
 assert sha(O/'starry236.patch')==change['patch']
 assert all(sha(tree/name)==h==sha(O/'src'/name) for name,h in change['after'].items())
 assert all(sha(A/name)==h for name,h in change['before'].items())
 assert sha(A/'Cargo.lock')==sha(tree/'Cargo.lock') and sha(arch)==read(control)['source']
 d.mkdir()
 tools=read(K/'toolchain.json')
 assert tools['compiler']==sha(Path.home()/'local/bin/x86_64-linux-musl-gcc')
 assert tools['specs']==sha(Path.home()/'.local/opt/musl/musl-gcc.specs')
 env=dict(HOME=str(Path.home()),PATH=str(Path.home())+'/.cargo/bin:'+str(Path.home())+'/local/bin:/usr/local/bin:/usr/bin:/bin',USER='oslab',LANG='C.UTF-8',CARGO_NET_OFFLINE='true',FEATURES='starry-kernel/embodied',CARGO_BUILD_JOBS='3',MALLOC_ARENA_MAX='2')
 cmd=['cargo','xtask','starry','build','--preset','qemu-x86_64','--smp',str(n)]
 info=dict(original_dual=dual,change=change,cores=n,guest_mib=4096,build_jobs=3,base=baseline,tools=tools,source=sha(arch),arg=cmd,features=env['FEATURES'],start=time.time())
 save(d/'settings.json',info);print(d.name,flush=True)
 with (d/'build.log').open('xb')as f:rc=sp.call(cmd,cwd=tree,env=env,stdout=f,stderr=sp.STDOUT)
 save(d/'exit.json',dict(rc=rc,end=time.time()));assert rc==0
 log=(d/'build.log').read_text()
 assert ('SMP='+str(n)+'\n')in log and any(t.startswith('cargo build ')and 'starry-kernel/embodied'in t for t in log.splitlines())
 elf=tree/'target/x86_64-unknown-none/release/starryos'
 assert elf.stat().st_mtime>info['start'] and 'ELF64' in sp.check_output(['readelf','-h',elf],text=True)
 assert b'D2_ACTIVE_RX_ACK immediate=1' in elf.read_bytes()
 dest=d/'starryos.elf';shutil.copyfile(elf,dest);info.update(kernel=sha(dest),elapsed=time.time()-info['start'])
 assert info['kernel'] not in (baseline,dual) and b'sc_pf_large' in elf.read_bytes() and info['kernel']!=read(old/'build/seal.json')['kernel']
 assert all(sha(tree/name)==h for name,h in change['after'].items())
 save(d/'seal.json',info);print(info['kernel'],info['elapsed'])
