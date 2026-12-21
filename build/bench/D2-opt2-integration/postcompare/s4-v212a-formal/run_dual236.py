import os,sys,subprocess,json,hashlib,re,datetime,shutil,stat,collections,math,fcntl,contextlib,statistics,csv
from pathlib import Path
B=Path('build/bench'); W=B/'D2-opt2-integration'; pc=W/'postcompare';s=Path('scripts/bench');dc=Path('docs')
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
sys.path[:0]=[str(s),str(W),str(pc)]
import run_formal_motion as fm
def stamp():return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def write_once(p,t):
 data=(t if isinstance(t,str)else json.dumps(t,ensure_ascii=False,indent=2)+'\n').encode()
 if not p.exists():
  with p.open('xb')as f:f.write(data)
 assert p.read_bytes()==data
def atomic(p,t):
 import tempfile
 with tempfile.NamedTemporaryFile(dir=p.parent,mode='w',encoding='utf8',delete=False)as file:
  json.dump(t,file,indent=2,ensure_ascii=False);file.write('\n')
 Path(file.name).replace(p)
def lines(p,begin=0,end=None):
 return '\n'.join(f'{i} {l}'for i,l in enumerate(p.read_text().splitlines(),1)if i>=begin and (not end or i<=end)and not re.search('(?i)token|api_key|auth|sk-|secret|password',l))
seal=read(W/'ce-validation/reviews/matched-pilot-drop-v1/reports-verified-v1.json')
def sel(d,keys):return {k:d[k]for k in keys.split() if k in d}
def est(g='Opt1+Opt2'):return next(c['trials']for c in read(W/'formal-matrix.json')['formal_cells']if c['group']==g and c['case'].startswith('空载停止'))
def state():
 st=read(pc/'state.json');print(stamp(),st['status'],st['candidate']['tag'],st['candidate']['stage'],st.get('current_trial'));return st
V=pc/'round2'
Q=W/'ce-validation'
st=read(pc/'state.json')
def safecheck():
 assert not st['current_trial'] and sha(W/'formal-matrix.json')==seal['matrix']==sha(pc/'baseline-ed50f4d/formal-matrix.json') and not list(fm.qemu_pids())
def lock(scope):
 fcntl.flock(scope.enter_context((pc/'postcompare.lock').open('r')),fcntl.LOCK_EX|fcntl.LOCK_NB)
 fm.full_lock(scope);safecheck()
def change(txt,src,dst):
 assert txt.count(src)==1,(src[:90],txt.count(src))
 return txt.replace(src,dst)
def advance(tag,parent,ver,builder,runner,desc):
 with contextlib.ExitStack()as scope:
  lock(scope)
  assert st['candidate']['stage'] in ('failed_reviewed','diagnosed','reviewed','complete','build_failed','observed','preflight_failed')
  assert not (W/('postcompare-empty-stop-order-'+tag+'.json')).exists()
  st['retired_candidates'].append(st['candidate'])
  st['candidate']=dict(tag=tag,version=ver,parent=parent,stage='building',change=desc,builder=str(builder),runner=str(runner))
  st.update(status='building',updated=stamp(),next_step=desc,stage='safety_round2')
  atomic(pc/'state.json',st)
def script(p,txt):
 compile(txt,str(p),'exec');write_once(p,txt)
def build_pilot(tag,builder):
 mod=__import__(builder.stem)
 assert st['candidate']['version']==mod.REV
 dest=Q/mod.REV
 dest.mkdir(mode=0o700,exist_ok=False)
 mod.build(W.resolve(),(dest/'pilot').resolve())
 mod.stage(W.resolve(),'joint')
 checkbuilt(tag,mod)
def checkbuilt(tag,mod):
 with contextlib.ExitStack() as scope:
  lock(scope)
  assert st['candidate']['tag']==tag and st['candidate']['version']==mod.REV
  version=mod.verify(W.resolve(),'joint',read(Q/'stop-atomic-v1/joint/seal.json'))
  st['candidate'].update(seed=version['top_sha256'],stage='verified',validation=str(pc/('validate_'+tag+'.py')),validation_sha256=sha(pc/('validate_'+tag+'.py')))
  st.update(updated=stamp(),status='built',next_step='隔离镜像已核验，准备原生工作流。')
  atomic(pc/'state.json',st);print(stamp(),'built',tag,version['top_sha256'][:16],flush=True)
import run_matched_loaded_stop_v11 as ll
import stage_stop_budget_read_v77 as pair
H=pc/'loaded-v77a'
co=W/'postcompare-loaded-v77a-order.json'
control=W/'matched-loaded-stop-order-v11.json'
xclock=W/'postcompare_loaded_v77a_clock.py'
xprep=W/'postcompare_loaded_v77a_prepare.py'
entry=H/'run.py'
ll.OUT=H.resolve()
ll.STATE=(H/'trial-state.json').resolve()
ll.ORDER=co.resolve()
ll.pair_stage=pair
def acquire(scope):
 lock(scope)
 for lease in (W/'loaded-stop-section.lock',pc/'stop-v77a/validation.lock',H/'validation.lock',pc/'loaded-v73a/validation.lock',pc/'loaded-v74a/validation.lock',pc/'stop-v74a/validation.lock',pc/'stop-v75a/validation.lock',pc/'stop-v76a/validation.lock',Q/'reviews/matched-pilot-drop-v1/pilot-drop-section.lock'):
  fcntl.flock(scope.enter_context(lease.open('a')),fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert st['candidate']['tag']=='v77a' and st['candidate']['stage']=='empty_verified' and st['empty_qualification']['result_count']==10
 assert read(V/'empty-qualified-v77a.json')==st['empty_qualification']
 assert not st['current_trial']
 assert all(sha(B/a['directory']/'result.json')==a['sha256'] for a in st['empty_qualification']['results'])
D=pc/'s4-v77a'
def clear4(scope):
 acquire(scope)
 assert st['matched77']['phase']=='complete_reviewed'
 assert all(sha(B/r['directory']/'result.json')==r['result'] for r in st['matched77']['records'])
 for p in [D/'validation.lock',*pc.glob('*/validation.lock')]:
  if p.exists() and p not in [pc/(x+'/validation.lock')for x in ['loaded-v77a','stop-v77a','loaded-v73a','loaded-v74a','stop-v74a','stop-v75a','stop-v76a']]:
   if p==D/'validation.lock' and D.exists() and any(z==p for z in pc.glob('*/validation.lock')):continue
   fcntl.flock(scope.enter_context(p.open('r')),fcntl.LOCK_EX|fcntl.LOCK_NB)
 if (D/'validation.lock').exists():fcntl.flock(scope.enter_context((D/'validation.lock').open('r')),fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert not st['current_trial']
E=pc/'s4-v78a'; stage=s/'stage_fixed_port_v78.py'
def lease78(g):
 clear4(g)
 for p in (W/'s4-priority.lock',):
  if p.is_file():fcntl.flock(g.enter_context(p.open('r')),fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert not (Q/'priority.active').exists()
F=pc/'s4-v79a'
stage79=s/'stage_fixed_close_v79.py'
def lease79(g):
 lease78(g)
 assert st['fixed78']['phase']=='failed_reviewed'
 assert all(sha(B/r['directory']/'v78-reviewed.json')==r['review_sha256']for r in st['fixed78']['records'])
G=pc/'s4-v80a'
def lease80(g):
 lease79(g)
 assert st['fixed79']['phase']=='failed_reviewed'
 assert all(sha(B/r['directory']/'v79-reviewed.json')==r['review_sha256']for r in st['fixed79']['records'])
J=pc/'s4-v81a'
def lease81(g):
 lease80(g)
 assert st['fixed80']['phase']=='complete_reviewed'
 assert all(sha(B/r['directory']/'v80-reviewed.json')==r['review_sha256']for r in st['fixed80']['records'])
a78=Q/'fixed-v77-port-v78/joint'
a79=Q/'fixed-close-reader-v79/joint'
K0=pc/'kernel-net-v37a'
K=pc/'kernel-net-v82a'
T=K/'tgoskits'
R=Path('source/tgoskits')
Y=pc/'s4-v82a'
def lease82(g):
 lease81(g)
 assert st['fixed81']['phase']=='qualification_reviewed'
 assert all(sha(B/r['directory']/'v81-reviewed.json')==r['review_sha256']for r in st['fixed81']['records'])
Z=pc/'s4-v83a'
a81=Q/'fixed-depth-wire-v81/joint'
def lease83(g):
 lease82(g)
 assert st['fixed82']['phase']=='qualification_reviewed' and st['net82']['phase']=='archived'
 assert all(sha(B/r['directory']/'v82-reviewed.json')==r['review_sha256']for r in st['fixed82']['records'])
def prior(v,n=1):return B/st['fixed'+str(v)]['records'][n]['directory']
old=prior(81)
t=old

X=pc/'s4-v83b'
probe83=W/'postcompare_probe_v83b.cjs'
def lease83b(g):
 lease83(g)
 prev=st['fixed83']
 assert prev['phase']=='failed_reviewed' and len(prev['records'])==9 and prev['records'][-1]['passed']==False
 for r in prev['records']:
  base=B/r['directory']
  assert sha(base/'v83-reviewed.json')==r['review_sha256'] and sha(base/'fixed-result.json')==r['result']
  assert read(base/'priority-verdict.json')['released']
 assert all(sha(Path(p))==d for p,d in prev['sealed'].items())
 assert not any((B/r['directory']).exists()for r in read(Z/'registration.json')['runs'][9:])

D84=pc/'s4-v84a'
def lease84(g):
 lease83b(g)
 a=st['fixed83b']
 assert a['phase']==st['series83']['phase']=='complete_reviewed' and sha(Path(a['summary']))==a['summary_sha']==st['series83']['sha256']
 assert all(sha(Path(p))==d for p,d in a['sealed'].items())
 assert all(sha(B/r['directory']/'v83-reviewed.json')==r['review_sha256']and sha(B/r['directory']/'fixed-result.json')==r['result'] for r in a['records'])

D85=pc/'s4-v85a'
def lease85(g):
 lease84(g)
 a=st['fixed84']
 assert a['phase']=='qualification_reviewed' and sha(Path(a['summary']))==a['summary_sha']
 assert all(sha(Path(p))==d for p,d in a['sealed'].items())
 assert all(r['passed'] and sha(B/r['directory']/'v84-reviewed.json')==r['review_sha256'] and sha(B/r['directory']/'fixed-result.json')==r['result']and sha(B/r['directory']/'loaded-joint-reference.jsonl')==r['joint_raw'] for r in a['records'])

Y85=pc/'s4-v85b'
def lease85b(g):
 lease85(g)
 f=st['fixed85']
 assert f['phase']=='failed_reviewed' and all(sha(Path(p))==d for p,d in f['sealed'].items())
 r,=f['records']
 assert sha(B/r['directory']/'v85-reviewed.json')==r['review_sha256'] and sha(B/r['directory']/'fixed-result.json')==r['result']
 assert not r['passed'] and read(B/r['directory']/'priority-verdict.json')['released']

D86=pc/'s4-v86a'
def lease86(g):
 lease85b(g)
 f=st['fixed85b']
 assert f['phase']=='qualification_reviewed' and sha(Path(f['summary']))==f['summary_sha']and sha(Path(f['report']))==f['report_sha']
 assert len(f['records'])==2 and all(sha(Path(p))==d for p,d in f['sealed'].items())
 for r in f['records']:
  t=B/r['directory']
  assert r['passed'] and sha(t/'v85-reviewed.json')==r['review_sha256'] and sha(t/'fixed-result.json')==r['result']and sha(t/'loaded-joint-reference.jsonl')==r['joint_raw']
  assert read(t/'priority-verdict.json')['released'] and all(read(t/'v85-reviewed.json')['checks'].values())

D87=pc/'s4-v87a'
def lease87(g):
 lease86(g)
 f=st['fixed86']
 assert f['phase']=='qualification_reviewed' and sha(Path(f['summary']))==f['summary_sha'] and sha(Path(f['metrics']))==f['metrics_sha']
 assert len(f['records'])==2 and all(sha(Path(p))==d for p,d in f['sealed'].items())
 for r in f['records']:
  t=B/r['directory']
  assert r['passed']and sha(t/'v86-reviewed.json')==r['review_sha256']and sha(t/'fixed-result.json')==r['result']and sha(t/'loaded-joint-reference.jsonl')==r['joint_raw']
  assert read(t/'priority-verdict.json')['released']

Dold=pc/'s4-v87a';D88=pc/'s4-v88a';p87=Q/'fixed-poll-socket-v83'/'joint';p81=Q/'fixed-depth-wire-v81'/'joint'
def lease88(g):
 lease87(g)
 f=st['fixed87']
 assert f['phase']=='complete_reviewed' and f['pending']==None and sha(Path(f['summary']))==f['summary_sha']==st['series87']['sha256']
 assert sha(Path(f['report']))==f['report_sha']and sha(Path(f['order']))==f['order_sha256']
 assert len(f['records'])==12 and all(sha(Path(k))==v for k,v in f['sealed'].items())
 for r in f['records']:
  t=B/r['directory']
  assert r['passed']and sha(t/'v87-reviewed.json')==r['review_sha256']and sha(t/'fixed-result.json')==r['result']and sha(t/'loaded-joint-reference.jsonl')==r['joint_raw']
  assert read(t/'priority-verdict.json')['released']
 for q in [W/'board-formal.lock']:
  if q.exists():fcntl.flock(g.enter_context(q.open('r')),fcntl.LOCK_EX|fcntl.LOCK_NB)

K=pc/'kernel-ack-v89a';T=K/'tgoskits';oldK=pc/'kernel-net-v82a';src=Path('source/tgoskits');xt=(src/'target/debug/tg-xtask').resolve();tp=Path('net/ax-net/src/tcp.rs')
def lease89(scope):
 lease88(scope)
 f=st['fixed88'];assert f['phase']=='qualification_reviewed' and f['pending'] is None and len(f['records'])==2
 assert all(sha(Path(k))==v for k,v in f['sealed'].items())
 assert sha(Path(f['summary']))==f['summary_sha'] and sha(Path(f['metrics']))==f['metrics_sha']
 for j,r in enumerate(f['records']):
  t=B/r['directory']
  assert r['passed'] and sha(t/'v88-reviewed.json')==r['review_sha256'] and sha(t/'fixed-result.json')==r['result']
  assert sha(t/'loaded-joint-reference.jsonl')==r['joint_raw'] and read(t/'priority-verdict.json')['released']
 assert not list(fm.qemu_pids()) and read(pc/'state.json')['current_trial'] is None

D89=pc/'s4-v89a'
D91=pc/'s4-v91c';R91=Q/'fixed-pair-deflate-v91/joint'
def lease91(scope):
 lease88(scope)
 for ver,ph,total in [(88,'qualification_reviewed',2),(89,'failed_reviewed',3),(90,'failed_reviewed',1)]:
  f=st['fixed'+str(ver)]
  assert f['phase']==ph and f['pending'] is None and len(f['records'])==total
  assert all(sha(Path(k))==v for k,v in f['sealed'].items())
  assert sha(Path(f['summary']))==f['summary_sha'] and sha(Path(f['metrics']))==f['metrics_sha']
  assert sha(Path(f['order']))==f['order_sha256']
  for j,r in enumerate(f['records']):
   t=B/r['directory']
   assert r['passed']==(ver<90 and j<2) and sha(t/f'v{ver}-reviewed.json')==r['review_sha256'] and sha(t/'fixed-result.json')==r['result']
   assert sha(t/'loaded-joint-reference.jsonl')==r['joint_raw'] and read(t/'priority-verdict.json')['released']
 assert not list(fm.qemu_pids())
 disk=read(pc/'state.json')
 if disk['current_trial'] is not None:
  rec=disk['fixed91']
  item=rec['last']
  assert disk==dict(st,current_trial=item['directory'])
  assert rec['phase']=='audit_pending' and item['released'] and item['passed']
  assert not Path('/proc',str(item['owner'])).exists()
  assert item==read(B/item['directory']/'priority-verdict.json')==read(D91/(item['directory']+'.end.json'))
 else:assert st['current_trial'] is None and disk==st
D92=pc/'s4-v212a-formal';R92=Q/'stream-pair-v120/joint'
def lease92(scope):
 lease88(scope)
 for ver,ph,total in [(88,'qualification_reviewed',2),(89,'failed_reviewed',3),(90,'failed_reviewed',1),(91,'failed_reviewed',7)]:
  f=st['fixed'+str(ver)]
  assert f['phase']==ph and f['pending'] is None and len(f['records'])==total
  assert all(sha(Path(k))==v for k,v in f['sealed'].items())
  assert sha(Path(f['summary']))==f['summary_sha'] and sha(Path(f['metrics']))==f['metrics_sha']
  assert sha(Path(f['order']))==f['order_sha256']
  for j,r in enumerate(f['records']):
   t=B/r['directory']
   assert r['passed']==(ver<90 and j<2 or ver==91 and j<6) and sha(t/f'v{ver}-reviewed.json')==r['review_sha256'] and sha(t/'fixed-result.json')==r['result']
   assert sha(t/'loaded-joint-reference.jsonl')==r['joint_raw'] and read(t/'priority-verdict.json')['released']
 assert not list(fm.qemu_pids())
 disk=read(pc/'state.json')
 if disk['current_trial'] is not None:
  rec=disk['core132a']
  item=rec['last']
  assert disk==dict(st,current_trial=item['directory'])
  assert rec['phase']=='audit_pending' and item['released'] and item['passed']
  assert not Path('/proc',str(item['owner'])).exists()
  assert item==read(B/item['directory']/'priority-verdict.json')==read(D92/(item['directory']+'.end.json'))
 else:assert st['current_trial'] is None and disk==st
import time
def sample86(pid,role):
 path=Path('/proc')/str(pid)
 fields=(path/'stat').read_text().rsplit(')',1)[1].split()
 threads={}
 for p in (path/'task').iterdir():
  try:
   stats=(p/'schedstat').read_text().split()
   kind='main' if p.name==str(pid) else 'worker'
   if role=='qemu':
    if int((p/'stat').read_text().rsplit(')',1)[1].split()[40])>0:kind='vcpu'
   elif (p/'comm').read_text().startswith('llvmpipe'):kind='raster'
   threads[p.name]=[kind,*map(int,stats[:3])]
  except (OSError,ValueError):continue
 return dict(pid=pid,boot_tick=int(fields[19]),user=int(fields[11]),system=int(fields[12]),threads=threads)
def monitor86(cmd,log,t,root):
 # The serial runner remains the owner and waits for the only child until actual exit.
 clock=time.monotonic_ns
 with (root/(t.name+'.usage.jsonl')).open('x',buffering=1) as stream:
  with subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT) as child:
   while True:
    try:return child.wait(timeout=1)
    except subprocess.TimeoutExpired:pass
    start=clock()
    z=dict(ns=start,hz=os.sysconf('SC_CLK_TCK'))
    for key,name in [('physics','private-runtime.json'),('qemu','qemu-identity.json')]:
     try:
      pid=int(read(t/name)['pid'])
      z[key]=sample86(pid,key)
     except (KeyError,ValueError,OSError):pass
    z['done']=clock()
    try:stream.write(json.dumps(z,separators=(',',':'))+'\n')
    except OSError:pass
import run_s4_priority as priority
order83=W/'postcompare-fixed-v212a-formal.json'
def scan():
 f=st['core212a']
 assert f['order_sha256']==sha(order83)==sha(D92/'registration.json')
 assert all(sha(Path(p))==d for p,d in f['sealed'].items())
 return read(order83)['runs']
def do_audits(r,t):
 checks={}
 for name in r['audits']:
  path=s/(name+'.py')
  if (D92/path.name).exists():path=D92/path.name
  if name=='audit_cpu_contention':path=D92/'dual_cpu236.py'
  if name=='audit_full_s4':path=D92/'dual_overlap236.py'
  with (t/(name+'.review.log')).open('x') as log:
   rc=subprocess.run([sys.executable,'-B',str(path),str(t),'--save'],stdout=log,stderr=subprocess.STDOUT).returncode
  evidence=t/priority.AUDITS[name]
  checks[name]=bool(rc==0 and evidence.is_file() and read(evidence).get('verified'))
 return checks
def main(idx):
 with contextlib.ExitStack() as g:
  import runpy
  runpy.run_path(str(pc/"parallel-runner-v98.py"))["lease98"](g)
  rows=scan(); r=rows[idx];t=B/r['directory'];f=st['core212a']
  assert priority.inherited_slot()==os.getpid() and not list(fm.qemu_pids())
  assert 0<=idx<=11 and idx==len(f['records']) and f['phase'] in ('ready','reviewed')
  assert not t.exists() and not (Path('/tmp')/('eos-'+t.name[3:])).exists()
  if idx:
   prev=B/r['predecessor']
   assert prev.name==f['records'][-1]['directory'] and f['records'][-1]['passed']
   assert read(prev/'priority-verdict.json')['passed'] and read(prev/'v132-reviewed.json')['passed']
   assert all(read(prev/'exp_a/scene-release.json')[key] for key in ['guest_released','scene_released'])
  donor=read(B/read(W/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
  cmd=[sys.executable,'-Bu',str(W/'postcompare_fixed_v212a_dual236_clock.py'),str(r['pair']),r['option'],'--gate','--feedback','--reuse=/tmp/eos-'+donor['joint'][3:],'--attempt='+str(r['attempt']),'--combined','--cycles']
  if r['formal']:cmd.append('--formal-s4-round')
  rec=dict(index=idx,started=stamp(),directory=t.name,formal=r['formal'],load=r['load'],owner=os.getpid())
  write_once(D92/(t.name+'.start.json'),rec)
  st.update(status='core212a_running',updated=stamp(),current_trial=t.name);f.update(phase='running',running=rec)
  atomic(pc/'state.json',st);print(stamp(),t.name,flush=True)
  with (D92/(t.name+'.log')).open('x')as log:
   rc=monitor86(cmd,log,t,D92)
  z=read(t/'fixed-result.json') if (t/'fixed-result.json').is_file()else {}
  rel=read(t/'exp_a/scene-release.json') if (t/'exp_a/scene-release.json').is_file()else {}
  checks=do_audits(r,t)if z.get('physical_pass')else{}
  clean=bool(not list(fm.qemu_pids()) and rel.get('guest_released') and rel.get('scene_released'))
  ok=bool(clean and rc==0 and z.get('passed') and len(checks)==len(r['audits']) and all(checks.values()))
  verdict=dict(rec,ended=stamp(),passed=ok,returncode=rc,physical=z.get('physical_pass'),submitted=z.get('submitted'),elapsed_s=z.get('elapsed_s'),xy_mm=z.get('final_xy_mm'),audits=checks,released=clean)
  if t.is_dir():write_once(t/'priority-verdict.json',verdict)
  write_once(D92/(t.name+'.end.json'),verdict)
  if clean and (t/'background-browser/end.json').is_file():
   try:
    net=runpy.run_path(str(pc/'v120a-browser-diagnosis/network_evidence.py'))['network_evidence'](t)
   except Exception as err:
    net=dict(unavailable=type(err).__name__)
   write_once(D92/(t.name+'.network.json'),net)
  f.update(phase='audit_pending' if clean else 'reconcile',last=verdict)
  st.update(status='core212a_awaiting_review' if clean else 'core212a_reconcile',updated=stamp(),current_trial=None if clean else t.name)
  atomic(pc/'state.json',st)
  print(stamp(),sel(verdict,'returncode physical submitted passed elapsed_s xy_mm released'),[k for k,v in checks.items()if not v],flush=True)
if __name__=='__main__':main(int(sys.argv[1]))
