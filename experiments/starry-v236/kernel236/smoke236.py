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

import subprocess as sp,contextlib,fcntl,socket,http.client,re,concurrent.futures as fut
def sample(pid,guest):
 with socket.socket(socket.AF_UNIX)as sock:
  sock.settimeout(4);sock.connect(str(guest/'run/qmp.sock'))
  with sock.makefile('rwb',buffering=0)as f:
   assert 'QMP' in json.loads(f.readline())
   def cmd(s):
    sock.sendall(json.dumps({'execute':s}).encode()+b'\n')
    while True:
     v=json.loads(f.readline())
     if 'return'in v:return v['return']
     assert 'event'in v
   cmd('qmp_capabilities');assert cmd('query-kvm')['enabled']
   cpus=cmd('query-cpus-fast')
 t={}
 for cpu in cpus:
  tid=cpu['thread-id'];x=Path('/proc',str(pid),'task',str(tid));key='%s-%s'%(cpu['cpu-index'],tid)
  st=(x/'stat').read_text().rsplit(')',1)[1].split()
  tick=int(st[11])+int(st[12]);ns=int(tick*1e9/os.sysconf('SC_CLK_TCK'))
  if(x/'schedstat').is_file():ns=int((x/'schedstat').read_text().split()[0])or ns
  t[key]=ns
 return t
def probe(n,port):
 start=time.monotonic();h=http.client.HTTPConnection('127.0.0.1',port,timeout=2)
 try:
  h.request('GET','/api/v1/system/healthz');r=h.getresponse();r.read();return (r.status,round((time.monotonic()-start)*1000,3))
 except (OSError,http.client.HTTPException):return (0,0)
 finally:h.close()
def run(n,tag):
 assert n==2 and __debug__
 d=C/('boot-236-'+tag);d.mkdir()
 guest=Path('/tmp')/('eos-qual-mc236-'+tag);guest.mkdir(mode=0o700)
 kernel=K/'starryos.elf'
 if n>1:
  assert n==2;seal=H/'seal.json';rec=read(seal);kernel=seal.parent/'starryos.elf'
  assert rec['cores']==n and rec['base']==sha(K/'starryos.elf') and sha(kernel)==rec['kernel']
 seed=read(Q/'nl-v172/joint/seal.json')
 assert sha(seed['image'])==seed['top_sha256']=='8027a68be53c8d59051d011a781c1719c19c54c8707ec3edfa62ed0fed780196'
 (guest/'seed.img').symlink_to(seed['image']);(guest/'starryos.elf').symlink_to(kernel.resolve())
 (guest/'smp').write_text(str(n)+'\n');(guest/'seed-format').write_text('qcow2\n')
 port=31945
 with socket.socket()as tmp:tmp.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);tmp.bind(('127.0.0.1',port))
 env=dict(HOME=str(Path.home()),USER='oslab',LANG='C.UTF-8',PATH=':'.join(str(Path.home()/x)for x in ['.cargo/bin','local/bin','.local/opt/qemu-8.2.2/bin'])+':/usr/local/bin:/usr/bin:/bin',EMBODIED_GUEST_DIR=str(guest),EMBODIED_QEMU_ACCEL='kvm',EMBODIED_STUDIO_PORT=str(port),EMBODIED_OVMF_CODE=str(Path('build/ovmf/OVMF_CODE_4M.fd').resolve()),EMBODIED_OVMF_VARS=str(Path('build/ovmf/OVMF_VARS_4M.fd').resolve()))
 def ctl(op):return sp.run(['bash',P/'idle-v172/democtl-v74.sh',op],env=env,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=60)
 row=dict(tag=tag,time=dt.datetime.now().isoformat(),n=n,kernel=sha(kernel),seed=seed['top_sha256'],type='read-only Studio gateway, no motion',guest=str(guest),ok=False)
 t=time.monotonic();pid=None
 try:
  rc=ctl('start-test');row['start_rc']=rc.returncode
  if rc.returncode:
   row['error_kind']='startup';row['startup_sha256']=hashlib.sha256(rc.stdout).hexdigest();return False
  pid=int((guest/'run/pid').read_text());row.update(pid=pid,first=sample(pid,guest))
  while time.monotonic()-t<85:
   if not Path('/proc',str(pid)).is_dir():break
   if probe(0,port)[0]==200:break
   time.sleep(.25)
  row['ready_s']=round(time.monotonic()-t,3);row['ready']=probe(0,port)[0]==200
  row['pre']=sample(pid,guest)
  if row['ready']:
   with fut.ThreadPoolExecutor(max_workers=3)as g:
    a=list(g.map(lambda j:probe(j,port),range(60)))
   row['samples']=a;row['success']=sum(x[0]==200 for x in a);row['p50_ms']=statistics.median(v for c,v in a);row['p95_ms']=sorted(v for c,v in a)[56]
  row['post']=sample(pid,guest)
  row['cpu_delta_ms']={k:round((v-row['pre'][k])/1e6,3)for k,v in row['post'].items()if k in row['pre']}
  row['ok']=bool(row.get('success')==60 and len(row['cpu_delta_ms'])==n and min(row['cpu_delta_ms'].values())>0)
  return row['ok']
 finally:
  if pid and Path('/proc',str(pid)).is_dir():row['stop_rc']=ctl('stop').returncode
  row['released']=not pid or not Path('/proc',str(pid)).exists()
  p=guest/'run/serial.log'
  if p.exists():
   row['serial_sha256']=sha(p)
   row['cpu_log']=[s[:148]for s in p.read_text(errors='ignore').splitlines()if re.search('(?i)cpu[_ ]?(count|num|[01] started|[01] init|[01] is online)|smp[ =]|init primary',s) and not re.search('(?i)key|sk-|token|auth|secret|password',s)][:15]
  save(d/'receipt.json',row);print({k:v for k,v in row.items()if k in ['n','success','ok','released','ready','ready_s','cpu_delta_ms','p50_ms','p95_ms','start_rc']},flush=True)
  assert row['released']
if __name__=='__main__':
 os.umask(0o077)
 with contextlib.ExitStack()as g:
  lk=g.enter_context((R/'owner.lock').open('a'));fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
  u,st=runpy.run_path(str(R/'pair149.py'))['locked'](g)
  assert not list(u['fm'].qemu_pids()) and not(Q/'priority.active').exists() and not list((R/'pending').glob('*.json'))
  for arg in sys.argv[1:]:
   n=int(arg);assert run(n,str(n)+'-'+dt.datetime.now().strftime('%m%d%H%M%S'))
