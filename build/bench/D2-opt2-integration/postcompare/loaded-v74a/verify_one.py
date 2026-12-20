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
import stage_stop_writer_time_v73 as pair
H=pc/'loaded-v73a'
co=W/'postcompare-loaded-v73a-order.json'
control=W/'matched-loaded-stop-order-v11.json'
xclock=W/'postcompare_loaded_v73a_clock.py'
xprep=W/'postcompare_loaded_v73a_prepare.py'
entry=H/'run.py'
ll.OUT=H.resolve()
ll.STATE=(H/'trial-state.json').resolve()
ll.ORDER=co.resolve()
ll.pair_stage=pair
def acquire(scope):
 lock(scope)
 for lease in (W/'loaded-stop-section.lock',pc/'stop-v73a/validation.lock',H/'validation.lock'):
  fcntl.flock(scope.enter_context(lease.open('a')),fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert st['candidate']['tag']=='v73a' and st['candidate']['stage']=='empty_verified' and st['empty_qualification']['result_count']==10
 assert read(V/'empty-qualified-v73a.json')==st['empty_qualification']
 assert not st['current_trial']
 assert all(sha(B/a['directory']/'result.json')==a['sha256'] for a in st['empty_qualification']['results'])
def freeze_control():
 src=read(control)['qualification'][1]
 assert src['side']=='joint' and src['index']==2 and src['group_round']==1 and src['studio_session'] and src['qualification_only']and not src['formal']
 assert all(sha(Path(k))==v for k,v in src['source_sha256'].items())
 assert src['native_sha256']==sha(W/'loaded_stop_v11_native.py')
 assert src['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
 assert (src['controls'],src['motion_threshold_mm'],src['slide_limit_mm'],src['sample_hz'])==(['interrupt_loaded_navigation'],5,5,30)
 assert src['kernel']==st['empty_qualification']['kernel']
 atomic=read(Q/'stop-atomic-v1/joint/seal.json')
 assert atomic['top_sha256']==src['parent_image']
 storage=read(B/read(W/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
 assert storage['matched'] and storage['joint']==atomic['donor_trial']and (Path('/tmp')/('eos-'+storage['joint'][3:])).is_dir()
 return src
def verify_frozen(src):
 v=pair.verify(W.resolve(),'joint',read(Q/'stop-atomic-v1/joint/seal.json'))
 assert v['verified']and v['pair_revision']==pair.REV and v['pair_builder']==sha(Path(pair.__file__))
 assert v['kernel']==src['kernel'] and v['top_sha256']==st['empty_qualification']['image']==sha(Path(v['image']))
 assert len(v['chain'])==2 and v['flat_compared']and v['flat_depth']==32
 return v
def check_fields(src,row):
 assert row['protocol']==ll.PROTOCOL and row['group_round']==1 and not row['formal']
 assert row['directory']==src['directory'].replace('loadedstop-v11-','loadedstop-v73a-') and row['index']==1
 assert row['seed_image']==st['empty_qualification']['image'] and row['stop_variant']==pair.REV
 assert row['baseline']==seal['matrix']and row['clock']==str(xclock.resolve())
 assert all(row[k]==src[k]for k in src.keys()-{'directory','index','seed_image','stop_variant','registered','clock','baseline','source_sha256'})
 assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
def audit_loaded(row):
 d,job,receipt,mark=ll.paths(row)
 z=read(mark);box=d/'loaded-stop';res=read(d/'result.json');tr=read(d/'guest-stop-timing.json')
 proof=ll.OUT/(d.name+'-reviewed.json')
 assert not list(fm.qemu_pids()) and read(job)==row and z['phase']=='verified' and z['matrix']==seal['matrix']==sha(ll.MATRIX)
 assert sha(proof)==z['review']==res['review']and sha(receipt)==z['receipt'] and z['result']==sha(d/'result.json')
 assert all(sha(d/k)==v for k,v in read(proof)['files'].items())
 m=read(d/'measurement.json'); evidence=ll.inspect_physical(d,m)
 evidence['checks'].update(continuous=True,moving=m['trigger_verified'],accel=evidence['checks']['mechanisms'])
 assert evidence==read(proof)['evidence']
 assert z['execution']==res['execution']==res['executions'][-1] and res['paired']and res['session_verified']and res['atomic_verified']
 assert res['formal']==read(d/'formal-start.json')['formal']==row['formal']
 assert res['seed_image']==st['empty_qualification']['image'] and res['kernel']==st['empty_qualification']['kernel']
 a={t['Part']:t for t in tr}
 assert len(a)==len(tr)
 w=a['motionWorker']['At'];p=a['pilot']['At'];f=a['afForward']
 assert f['ID']==a['motionWorker']['ID']==a['execution']['ID'] and f['noDelay']==f['attempts']==1 and f['noDelayRC']==f['rc']==0
 assert w['singleSlot']==1 and w['workerTID']==w['takeTid']==a['motionWorker']['tid']!=w['producer']==w['producerEnd']
 assert w['niceBefore']==0 and w['niceAfter']==w['niceEnd']==-5
 assert p['profileTID']==p['profileEndTID'] and p['profileRegisterErr']==p['profileReleaseErr']==0
 assert p['writerMatchedAtEntry']==p['writerChanged']==p['writerMode']==1 and p['writerTID']==p['writerReturnTID']
 assert (p['writerStartNice'],p['writerBoost'],p['writerRestored'])==(0,-5,0)
 assert p['writerCPUStart']<=p['writerCPUEnd']and p['writerStart']<=p['writerEnd']
 def samples(name):return [json.loads(t)for t in (box/(name+'.jsonl')).read_text().splitlines()if t.strip()]
 grasp=samples('approach-grasp');carry=samples('carry');h=read(box/'before.json')['initial_z']
 ct=lambda trace:sum(bool(t['left_contact']and t['right_contact'])for t in trace)
 minlift=min(t['tote_pos'][2]-h for t in carry)*1000
 success=z['passed'] and all(z['checks'].values())and max(z['stop_mm'],z['peak_after_hold_mm'],z['hold_mm'])<5
 return dict(**sel(z,'directory result execution started ended stop_mm peak_after_hold_mm hold_mm ack_ms effect_ms group_round formal paired passed review'),**sel(res,'counts executions final_status final_lift_mm stability_ms trigger_distance_mm'),strict=success,carry_n=len(carry),both=ct(carry),grasp_n=len(grasp),grasp_both=ct(grasp),max_lift_mm=(max(t['tote_pos'][2]for t in grasp)-h)*1000,min_lift_mm=minlift,writer=p['writerTID'],writer_ms=(p['writerEnd']-p['writerStart'])/1e6,writer_cpu_ms=(p['writerCPUEnd']-p['writerCPUStart'])/1e6,lead_ms=(p['entry']-p['writerEnd'])/1e6,worker=w['workerTID'],dispatch_ms=(w['wake']-w['queued'])/1e6,elapsed_s=(datetime.datetime.fromisoformat(z['ended'])-datetime.datetime.fromisoformat(z['started'])).total_seconds())
F=H/'formal'
fo=W/'postcompare-loaded-v73a-matched.json'
fc=W/'postcompare_matched_loaded_v73a_clock.py'
fp=W/'postcompare_matched_loaded_v73a_prepare.py'
fe=F/'verify_one.py'
def preflight():
 assert __debug__
 assert st['loaded_qualification']['phase']=='passed_reviewed'
 assert sha(co)==st['loaded_qualification']['order_sha256']and sha(control)==st['loaded_qualification']['control_sha256']
 assert sha(V/'loaded-qualified-v73a.json')==st['loaded_qualification']['sha256']
 src=freeze_control();qual,=read(co)['qualification'];check_fields(src,qual)
 assert read(V/'loaded-qualified-v73a.json')==audit_loaded(qual)
 assert all(z['formal']and not z['qualification_only']and z['profile']==qual['profile']for z in read(control)['runs']if z['side']=='joint')
 refs=[z for z in read(control)['runs']if z['side']=='joint']
 assert len(refs)==10 and [z['group_round']for z in refs]==list(range(1,11))
 assert all(z['source_sha256']==src['source_sha256']for z in refs)
 ll.OUT=F.resolve()
 ll.STATE=(F/'trial-state.json').resolve()
 ll.ORDER=fo.resolve()
 return refs,qual
def check_setup(row,ref):
 assert row['index']==row['group_round']==ref['group_round']
 assert row['directory']==ref['directory'].replace('loadedstop-v11-','loadedstop-v73a-')
 assert all(row[k]==ref[k]for k in ref.keys()-{'directory','index','seed_image','stop_variant','registered','clock','baseline','source_sha256'})
 assert row['formal']and not row['qualification_only']and row['seed_image']==st['empty_qualification']['image']and row['stop_variant']==pair.REV
 assert row['clock']==str(fc.resolve())and row['baseline']==seal['matrix']
 assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
 assert set(ref['source_sha256'])<=set(row['source_sha256']) and all(str(k.resolve())in row['source_sha256']for k in [fo.parent/'matched-loaded-stop-order-v11.json',fe,fc,fp,Path(ll.__file__),Path(pair.__file__)])
def ledger():
 return st['loaded_recheck']
def inputs():
 refs,qual=preflight();book=ledger()
 assert book['order_sha256']==sha(fo) and book['target']==10
 data=read(fo)
 assert data['qualification']==[]and data['baseline']==seal['matrix']and len(data['runs'])==10
 assert data['profile']==qual['profile']and data['qualification_digest']==st['loaded_qualification']['sha256']
 assert data['runs'][0]['source_sha256']==data['runs'][-1]['source_sha256']
 ids=set(read(V/'loaded-qualified-v73a.json')['executions'])
 for c in read(ll.MATRIX)['formal_cells']:
  if c['case']==ll.CASE:
   for z in c['trials']:ids.update(z.get('executions',[]))
 for i,(row,ref) in enumerate(zip(data['runs'],refs),1):
  if i==1:check_setup(row,ref)
  else:
   assert row['source_sha256']==data['runs'][0]['source_sha256']
   assert all(row[k]==data['runs'][0][k] for k in row.keys()-{'index','group_round','directory'})
   assert row['group_round']==row['index']==i and row['directory']==ref['directory'].replace('loadedstop-v11-','loadedstop-v73a-')
  if i<=len(book['results']):
   t=book['results'][i-1]
   assert read(F/('audit-%02d.json'%i))==t and t['directory']==row['directory'] and t['formal']
   d,j,r,p=ll.paths(row)
   assert t['result']==sha(d/'result.json')==read(p)['result'] and sha(r)==read(p)['receipt']and read(j)==row
   assert t['review']==sha(F/(d.name+'-reviewed.json')) and not ids.intersection(t['executions'])
   ids.update(t['executions'])
  else:
   assert not any(p.exists()for p in (*ll.paths(row),Path('/tmp')/('eos-'+row['directory'][3:])))
 return data['runs'],ids
T=pc/'loaded-v74a'
ea=s/'audit_jaw_transport_incomplete.py'
tsc=s/'stage_invariant_tsc_v74.py'
start74=T/'democtl-v74.sh'
live74=T/'run_live_v74.py'
path74=W/'postcompare-loaded-v74a-order.json'
prep74=W/'postcompare_loaded_v74a_prepare.py'
clock74=W/'postcompare_loaded_v74a_clock.py'
native74=W/'postcompare_loaded_v74a_native.py'
inner74=W/'postcompare_loaded_v74a_entry.py'
agent74=T/'verify_one.py'
origdemo=Path('scripts/democtl.sh')
origlive=B/'D2-hwaccel-verification/run_live.py'
def cold(sc):
 acquire(sc)
 fcntl.flock(sc.enter_context((T/'validation.lock').open('a')),fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert ledger()['phase']=='failed_reviewed'and ledger()['attempted']==3 and ledger()['injected']==2
 assert sha(F/'failure-03.json')==ledger()['failure_sha256']
 assert all(sha(k)==v for k,v in read(F/'failure-03.json')['files'].items())
 assert all(t['result']==sha(B/t['directory']/'result.json')for t in ledger()['results'])
def run74setup():
 orig,qual=preflight()
 ll.OUT=T.resolve();ll.STATE=(T/'trial-state.json').resolve();ll.ORDER=path74.resolve()
 return qual
def checks74(row,qual):
 assert row['directory']==qual['directory'].replace('loadedstop-v73a-','loadedstop-v74a-')
 assert all(row[k]==qual[k]for k in qual.keys()-{'directory','registered','clock','source_sha256','native_sha256'})
 assert row['clock']==str(clock74.resolve())and row['native_sha256']==sha(native74)
 assert set(qual['source_sha256'])<=set(row['source_sha256'])
 assert all(sha(k)==v for k,v in row['source_sha256'].items())
 assert row['qualification_only'] and not row['formal']and row['group_round']==row['index']==1
 assert row['kernel']==st['empty_qualification']['kernel']and row['seed_image']==st['empty_qualification']['image']
from tempfile import TemporaryDirectory
import struct
qe=Path.home()/'local/bin/qemu-system-x86_64'
def query(cpu):
 asm='.code16\n.text\n'
 for leaf in (0,0x40000000,0x40000010,21,22):
  asm+=f'movl ${leaf}, %eax\nxorl %ecx, %ecx\ncpuid\n'
  for r0 in ('eax','ebx','ecx','edx'):
   if r0!='eax':asm+=f'movl %{r0},%eax\n'
   asm+='outb %al, $0xe9\nshrl $8,%eax\n'*4
 asm+='movb $0,%al\noutb %al, $0xf4\nhlt\n.org 0xfff0\nljmp $0xf000,$0\n.org 65536\n'
 with TemporaryDirectory(dir=T)as temp:
  subprocess.run(['as','--32','-o','bios.o','-'],cwd=temp,input=asm,text=True,check=True)
  subprocess.run(['ld','-m','elf_i386','--oformat','binary','-Ttext','0','-e','0','-o','cpuid.bin','bios.o'],cwd=temp,check=True)
  args=[qe,'-machine','q35','-accel','kvm','-cpu',cpu,'-smp','1','-m','4G','-nodefaults','-no-reboot','-display','none','-serial','none','-monitor','none','-nic','none','-bios','cpuid.bin','-debugcon','file:cpuid.readout','-device','isa-debug-exit,iobase=0xf4,iosize=1']
  p=subprocess.run(args,timeout=12,capture_output=True,cwd=temp)
  print(cpu,p.returncode,p.stderr.decode()[:125])
  if p.returncode==1 and (Path(temp)/'cpuid.readout').is_file():
   vals=(Path(temp)/'cpuid.readout').read_bytes()
   if len(vals)==80:
    h=list(struct.iter_unpack('<4I',vals));print(h[0][0],hex(h[1][0]),h[2],h[3],h[4])
    return h
def cpuid_probe():
 data={}
 for k in ['host','host,+invtsc']:
  a=query(k)
  assert not list(fm.qemu_pids())
  assert a[3][0]==a[3][1]==a[4][0]==0
  data[k]=dict(max_hypervisor_leaf=a[1][0],hypervisor_tsc_khz=a[2][0],leaf15=list(a[3]),leaf16=list(a[4]))
 assert data['host']['max_hypervisor_leaf']<0x40000010<=data['host,+invtsc']['max_hypervisor_leaf']
 assert 10000<=data['host,+invtsc']['hypervisor_tsc_khz']<=10000000
 return dict(qemu=sha(qe),machine='q35',vcpu=1,mem_mib=4096,accel='kvm',rows=data)
import stage_invariant_tsc_v74 as launch
def main():
 os.umask(0o077)
 assert __debug__ and st['status']=='clock_probe_ready'
 with contextlib.ExitStack()as sc:
  cold(sc)
  qual=run74setup()
  a=st['clock_probe'];assert sha(path74)==a['order_sha256'] and sha(agent74)==a['entry_sha256']
  data=read(path74);row,=data['qualification'];assert not data['runs']
  checks74(row,qual)
  assert launch.adapt(origdemo,start74,origlive,live74,Path.cwd())==(start74.read_text(),live74.read_text())
  assert not any(p.exists()for p in ll.paths(row))
  assert sha(qe)==read(T/'cpuid.json')['qemu']
  verify_frozen(freeze_control())
  st.update(status='clock_probe_running',current_trial=row['directory'],updated=stamp(),next_step='v74a 试验客机测量时钟速率和携物急停。仅跟踪本轮。')
  a.update(pid=os.getpid(),phase='running',started=stamp())
  atomic(pc/'state.json',st);print(stamp(),'START',row['directory'],flush=True)
  try:
   ll.execute(row)
   assert not list(fm.qemu_pids())
   d,j,r,mark=ll.paths(row)
   launch.launch_identity(read(d/'qemu-identity.json'))
   box=d/'loaded-stop'
   limits=launch.ratio_bounds(read(box/'vision-window.json'),read(box/'gate-window.json'))
   write_once(T/'ratio.json',limits)
   print('ratio',limits,flush=True)
   review=ll.review(row)
   t=audit_loaded(row)
   assert t['strict'] and t['both']==t['carry_n'] and t['min_lift_mm']>0 and t['result']==review['result']
   assert not set(t['executions']).intersection(y for v in ledger()['results']for y in v['executions'])
   write_once(T/'audit.json',t)
   st.update(current_trial=None,status='clock_probe_review_pending',next_step='检查 v74a 资格实测和跨时钟区间。不派发下一轮。')
   a.update(phase='review_pending',execution=t['execution'],result_sha256=t['result'])
   print(stamp(),'archived',t['execution'],t['stop_mm'],t['peak_after_hold_mm'],t['effect_ms'],flush=True)
  except BaseException as e:
   st.update(status='clock_probe_audit_required',next_step='先检查原始终态和时钟，禁止重发。')
   a.update(phase='audit_required',error=type(e).__name__)
   raise
  finally:
   a.update(ended=stamp());st.update(updated=stamp());atomic(pc/'state.json',st)
if __name__=='__main__':main()
