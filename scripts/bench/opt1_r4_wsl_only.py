"""User-selected capacity policy only for sealed r4 on port 13111; never queries Windows memory."""
import datetime,json,os,re,shutil,socket,sys,time,urllib.request
from pathlib import Path
import opt1_prereg_r4_gate as g,opt1_prereg_r4_live as l
IMAGE="8f053c1864c2f4fbf93bc227743791204141372116b6517783a8fec1db81f7b3"
G=g.G; D=g.ROOT/'build/bench/D2-Opt1-r4-operator-design'
def resource_fields(phase):
 m=Path('/proc/meminfo').read_text();v=Path('/proc/vmstat').read_text()
 return dict(time=l.now(),monotonic_ns=time.monotonic_ns(),phase=phase,memory_kib={k:int(n) for k,n in re.findall(r'^(MemTotal|MemAvailable|MemFree|Cached|SwapTotal|SwapFree):\s+(\d+)',m,re.M)},vm_counters={k:int(n) for k,n in re.findall(r'^(pswpin|pswpout|oom_kill)\s+(\d+)',v,re.M)},psi=Path('/proc/pressure/memory').read_text().splitlines())
def state():
 d=resource_fields('preflight')
 return dict(mem_available_mib=d['memory_kib']['MemAvailable']//1024,psi_avg10={k:float(v) for k,v in re.findall(r'^(some|full) avg10=([0-9.]+)','\n'.join(d['psi']),re.M)},**d['vm_counters'])
def enough(*rows):
 return len(rows)>=2 and all(d['mem_available_mib']>=5120 and set(d['psi_avg10'])=={'some','full'} and max(d['psi_avg10'].values())<=.10 for d in rows) and all(len({d[k] for d in rows})==1 for k in ('pswpout','oom_kill'))
def verify_private():
 g.check(g.TAG=='D2-Opt1-S3-prereg-r4' and g.PORT==13111 and g.IMAGE_PIN==IMAGE and not g.O.exists() and not (G/'boot-attempted.json').exists(),'already attempted or different candidate')
 p=json.loads((G/'prepared.json').read_text());g.check(p['image_sha256']==IMAGE and p['disk_sig']==l.disk_sig(G/'seed.img') and p['staging_sha256']==g.digest(g.STAGING)==g.STAGING_PIN and g.digest(g.VERIFIER)==g.VERIFIER_PIN,'private artifact identity changed')
 l.prep_identity_source()
def observe():
 verify_private()
 for p in Path('/proc').glob('[0-9]*'):
  try:
   co=(p/'comm').read_text().strip()
   if co.startswith('qemu-system') or co in ('rustc','cc1','cc1plus','ld.lld','ninja'):raise RuntimeError('competing guest or builder')
   if co in ('cargo','sh','bash') or co.startswith('python'):
    args=(p/'cmdline').read_bytes().split(b'\0')
    if (co=='cargo' and set(args)&{b'build',b'test',b'check',b'rustc'}) or any(a.startswith((b'/tmp/eos-fair-owner-pair',b'/tmp/eos-fpair-')) for a in args):raise RuntimeError('competing benchmark/build')
  except (FileNotFoundError,PermissionError,ProcessLookupError):pass
 with socket.socket() as s:s.bind(('127.0.0.1',13111))
 op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
 with op.open('http://127.0.0.1:8036/api/v1/runtime',timeout=5) as f:r=json.load(f)
 g.check(r.get('state')=='ready' and 'active_instance_id' in r and not r['active_instance_id'],'shared runtime occupied')
 disk=shutil.disk_usage(G).free//1024**2;g.check(disk>=10000,'insufficient disk')
 return dict(time=l.now(),runtime='ready',active_instance=False,qemu_processes=0,free_port=13111,disk_free_mib=disk,**state())
def bound(p):
 g.check(p.get('resource_policy')=={'wsl_min_mib':5120,'windows_memory_check':False} and p.get('wsl_only_source_sha256')==g.digest(Path(__file__).resolve()),'missing case-specific explicit user policy')
 return 5120,None
def free():
 bound(l.handoff());z=observe()
 with (G/'eligibility.jsonl').open('a') as f:f.write(json.dumps(z)+'\n')
 return z
def pair():
 a=free();time.sleep(3);b=free()
 return dict(first=a,second=b,eligible=enough(a,b),minimum_mib=5120,windows_memory_checked=False,guest_mib=4096,guest_vcpu=1,host_reserve_mib=1024,reason='User explicitly requested only WSL memory >= 5GiB for this candidate. Same three preflight observations, local pressure/swap/OOM/occupancy checks; unchanged scientific/robot gates.')
def sample_resource(phase):
 d=resource_fields(phase)
 with (G/'resource-samples.jsonl').open('a') as f:f.write(json.dumps(d)+'\n')
 return d
def pressure(a,b):
 q={k:float(n) for k,n in re.findall(r'^(some|full) avg10=([0-9.]+)','\n'.join(b['psi']),re.M)}
 return b['memory_kib']['MemAvailable']<768*1024 or q.get('full',100)>=1.0 or (b['vm_counters']['pswpout']>a['vm_counters']['pswpout'] and q.get('some',100)>.1) or b['vm_counters']['oom_kill']>a['vm_counters']['oom_kill']
def main():
 mode=sys.argv[1:]
 if mode==['review']:
  now=observe();time.sleep(3);z=[now,observe(),observe()]
  record=dict(time=l.now(),all_pass=enough(*z),windows_memory_checked=False,policy_only_this_candidate=True,WSL_floor_mib=5120,samples=z,source_sha256=g.digest(Path(__file__).resolve()))
  p=D/('wsl-only-readout-'+str(time.time_ns())+'.json')
  with p.open('x') as f:json.dump(record,f,indent=2)
  print(p.name,record['all_pass'],[(d['mem_available_mib'],d['psi_avg10'],d['pswpout'],d['oom_kill']) for d in z])
  return
 g.check(mode==['operate'],'expected review or explicitly authorized operate')
 bound(l.handoff());verify_private()
 l.free=free;l.pair=pair;l.limits=bound;l.eligible=lambda a,b,unused1,unused2:enough(a,b)
 l.sample_resources=sample_resource;l.stressed=pressure
 l.operate()
if __name__=='__main__':main()
