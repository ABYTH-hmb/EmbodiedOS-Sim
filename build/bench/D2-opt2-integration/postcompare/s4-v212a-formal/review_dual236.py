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
 assert not list(fm.qemu_pids())
 disk=read(pc/'state.json')
 if disk['current_trial'] is not None:
  rec=disk['fixed89']
  item=rec['last']
  assert disk==dict(st,current_trial=item['directory'])
  assert rec['phase']=='audit_pending' and item['released'] and item['passed']
  assert not Path('/proc',str(item['owner'])).exists()
  assert item==read(B/item['directory']/'priority-verdict.json')==read(D89/(item['directory']+'.end.json'))
 else:
  assert st['current_trial'] is None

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
def locate92(t):
 from urllib.parse import unquote
 events=jsonlines(t/'ability-invocations.jsonl')
 maps={x['invocation_id']:x['execution']for x in events if x['ability_task']=='LocateObject' and x['event']=='action.started'}
 steps=read(t/'fixed-result.json')['executions']
 pattern=re.compile(r'127\.0\.0\.1:(\d+) - "GET ([^ ]+) HTTP/1\.[01]" 200')
 log=[]
 for ln in (t/'physics.log').read_text(errors='replace').splitlines():
  m=pattern.search(ln)
  if m:log.append((m[1],unquote(m[2])))
 out=[]
 for r in read(t/'gate-during-transport.json'):
  if r['task']!='LocateObject':
   assert not r.get('locate_wire')
   continue
  z=r['locate_wire'];inv=r['invocation']
  a,b=z['requests']
  assert z['invocation']==inv and r['locate_depth_request']==inv+':locate'
  assert a['reused']==False and b['reused']==True
  for req in (a,b):
   wall=[req[k+'_ns']for k in ('begin','sent','headers','body')]
   cpu=[req[k+'_ns']for k in ('cpu0','sent_cpu','headers_cpu','body_cpu')]
   assert wall==sorted(wall)and cpu==sorted(cpu) and req['end_tid']==z['tid'] and req['status']==200 and req['length']>0
  assert a['body_ns']<=r['guest_request_ns']<=b['begin_ns']<=b['body_ns']<=r['guest_receive_ns']<=r['check_ns']
  assert b['length']==r['size'] and r['age_upper_ns']==r['check_ns']-r['capture_earliest_ns'] and r['buffer_released']
  ix,=[i for i,(_,path) in enumerate(log) if inv+':locate' in path]
  port=log[ix][0]
  assert next(path for sock,path in reversed(log[:ix]) if sock==port).endswith('/'+r['scene']+'/snapshot')
  sched,=[u for u in read(t/'scheduler-during-transport.json')if u.get('invocation')==inv and u['scope']=='reservation']
  assert sched['registered']and sched['unregistered'] and sched['tid']==z['tid'] and sched['start_ns']<=a['begin_ns']<r['check_ns']<=sched['end_ns']
  host=(r['host_serve_ns']-r['host_request_ns'])/1e6;total=(r['guest_receive_ns']-r['guest_request_ns'])/1e6
  out.append(dict(inv=inv,execution=maps[inv],step=steps.index(maps[inv])+1,seq=r['sequence'],tid=z['tid'],port=port,allowed=r['allowed'],size=r['size'],host_ms=host,total_ms=total,remain_ms=total-host,age_ms=r['age_upper_ns']/1e6,post_ms=(r['check_ns']-r['guest_receive_ns'])/1e6,exhaustions=sched['after_cbs_exhaustions']-sched['before_cbs_exhaustions'],snapshot_ms=(a['body_ns']-a['begin_ns'])/1e6,tx_ms=(b['sent_ns']-b['begin_ns'])/1e6,headers_ms=(b['headers_ns']-b['sent_ns'])/1e6,body_ms=(b['body_ns']-b['headers_ns'])/1e6,body_cpu_ms=(b['body_cpu_ns']-b['headers_cpu_ns'])/1e6))
 assert len(out)==len(maps) and set(u['inv']for u in out)==set(maps)
 return out
def pair_receipts(t):
 out=[]
 gates=read(t/'gate-during-transport.json')
 for g in gates:
  if not g.get('paired_depth'):continue
  z=g['pair_wire'];assert g['task']=='MoveEndEffector' and g['boundary']=='motion'
  p=[g['guest_request_ns']]+[z[k+'_ns']for k in ('begin','start','sent','headers','body','end')]+[g['guest_receive_ns']]
  cp=[z[k+'_ns']for k in ('cpu0','sent_cpu','headers_cpu','body_cpu','cpu1')]
  assert p==sorted(p) and cp==sorted(cp) and z['tid']==z['end_tid'] and z['tid']>0
  assert g['upload_begin_ns']<=g['upload_ack_ns']<=p[0] and g['hold_confirmed'] if not g['allowed'] else g['upload_begin_ns']<=g['upload_ack_ns']<=p[0] and g['runtime_ack']
  assert g['clearance_hold_confirmed_ns']<=g['upload_begin_ns'] and g['age_upper_ns']==g['check_ns']-g['capture_earliest_ns']
  reg,=[u for u in read(t/'scheduler-during-transport.json')if u['scope']=='reservation' and u['invocation']==g['invocation']]
  assert reg['tid']==z['tid'] and reg['registered'] and reg['unregistered'] and reg['start_ns']<=p[0]<=p[-1]<=reg['end_ns']
  w=[(b-a)/1e6 for a,b in zip(p,p[1:])]
  total=(p[-1]-p[0])/1e6;host=(g['host_serve_ns']-g['host_request_ns'])/1e6
  first=g['sequence']
  later=[u for u in gates if u['boundary']=='clearance-reobservation' and u['invocation']==g['invocation']]
  if g['allowed']:
   assert len(later)==1 and later[0]['pair_wire']==z and later[0]['sequence']>first and later[0]['allowed'] and g['age_upper_ns']<=1500000000
  codec=g['pair_codec']
  assert 0<codec['raw_bytes']<=16777216 and 0<codec['wire_bytes']<=16777216
  assert codec['encode_ns']>0 and codec['decode_ns']>0 and re.fullmatch('[0-9a-f]{64}',codec['digest'])
  if g['allowed']:assert later[0]['pair_codec']==codec and later[0]['host_capture_ns']>g['host_capture_ns'] and later[0]['buffer_released']
  assert g['buffer_released'] and g['age_upper_ns']==g['check_ns']-g['capture_earliest_ns']
  out.append(dict(seq=first,second=later[0]['sequence'] if later else None,tid=z['tid'],codec=codec,allowed=g['allowed'],verified=True,invocation=g['invocation'],
                  total_ms=total,host_ms=host,remain_ms=total-host,age_ms=g['age_upper_ns']/1e6,tx_ms=w[2],header_ms=w[3],body_ms=w[4],cpu_ms=(cp[-1]-cp[0])/1e6,body_cpu_ms=(cp[3]-cp[2])/1e6))
 return out
def route_receipts(t):
 gates=read(t/'gate-during-transport.json')
 routes=read(t/'route-commit-audit.json')
 assert routes['verified']
 receipts=[]
 for r in gates:
  if r['task']!='FollowRoute':
   assert not r.get('route_wire')
   continue
  z=r['route_wire']
  elapsed=[r['guest_request_ns']]+[z[k+'_ns'] for k in ('begin','sent','headers','body','end')]+[r['guest_receive_ns']]
  cpu=[z[k+'_ns'] for k in ('cpu0','sent_cpu','headers_cpu','body_cpu','cpu1')]
  assert elapsed==sorted(elapsed) and cpu==sorted(cpu)
  assert z['tid']==z['end_tid'] and z['tid']>0 and r['single_staged'] and r['post_request_motion'] and not r['close_wire']
  assert r['upload_ack_ns']<=elapsed[0] and r['size']>0
  assert r['age_upper_ns']==r['check_ns']-r['capture_earliest_ns']
  ok=r['allowed']
  cmds=[u for u in routes['routes']if u['command']==r['reference']]
  if ok:
   assert r['age_upper_ns']<=1500000000 and r['runtime_ack'] and len(cmds)==1 and cmds[0]['physical']==1 and cmds[0]['sequence']==r['sequence'] and cmds[0]['verified']
  else:assert not cmds
  host=(r['host_serve_ns']-r['host_request_ns'])/1e6
  total=(elapsed[-1]-elapsed[0])/1e6
  spans=[(b-a)/1e6 for a,b in zip(elapsed,elapsed[1:])]
  receipts.append(dict(seq=r['sequence'],id=r['invocation'],command=r['reference'],tid=z['tid'],allowed=ok,age_ms=r['age_upper_ns']/1e6,
   execution=cmds[0]['execution']if ok else None,size=r['size'],total_ms=total,host_ms=host,remain_ms=total-host,
   tx_ms=spans[1],headers_ms=spans[2],body_ms=spans[3],other_ms=spans[0]+spans[4]+spans[5],
   cpu_ms=(cpu[-1]-cpu[0])/1e6,tx_cpu=(cpu[1]-cpu[0])/1e6,headers_cpu=(cpu[2]-cpu[1])/1e6,body_cpu=(cpu[3]-cpu[2])/1e6))
 assert sum(q['allowed']for q in receipts)==2
 return receipts
def decompose83(t):
 sched=read(t/'scheduler-during-transport.json')
 arms=sorted([r for r in sched if r['scope']=='reservation' and r['task']=='MoveEndEffector'],key=lambda r:r['start_ns'])
 gates=read(t/'gate-during-transport.json')
 detail=read(t/'ik-stop-during-transport.json')
 assert detail['budget_s']==3 and detail['source_sha256']==read(a81/'seal.json')['original_solver_sha256']
 rows=detail['rows'];out=[]
 for i,a in enumerate(arms):
  start,end=a['start_ns'],a['end_ns'];inv=a['invocation']
  assert a['registered'] and a['unregistered']
  if i:assert arms[i-1]['end_ns']<=start
  hit=sorted([k for k in rows if k['pid']==a['pid']and start<=k['begin_ns']<end],key=lambda k:k['begin_ns'])
  ticks=[(k['begin_ns'],k['begin_ns']+k['elapsed_ns'])for k in hit]
  assert all(k['budget_s']==3 for k in hit)
  assert all(x[1]<=y[0]for x,y in zip(ticks,ticks[1:]))
  assert not ticks or ticks[-1][1]<=end
  gs=[k for k in gates if k['invocation']==inv and k['task']=='MoveEndEffector']
  main=[g for g in gs if g['boundary']=='motion']
  assert len(main)<=1
  spans=[]
  for e in gs:
   for left,right in [('upload_begin_ns','upload_ack_ns'),('guest_request_ns','guest_receive_ns')]:
    if e.get(left) and e.get(right):spans.append((e[left],e[right]))
  def union(spans):
   h=start;length=0
   for u,v in sorted(spans):
    length+=max(0,min(v,end)-max(u,h))
    h=max(h,v)
   return length
  calc=union(ticks);io=union(spans);both=union(ticks+spans)
  assert calc+io==both
  cpu=a['after_cpu_ns']-a['before_cpu_ns']
  ikcpu=sum(k['thread_cpu_ns'] for k in hit)
  out.append(dict(index=i+1,invocation=inv,pid=a['pid'],tid=a['tid'],calls=len(hit),wall_s=(end-start)/1e9,cpu_s=cpu/1e9,
   ik_s=calc/1e9,ik_cpu_s=ikcpu/1e9,noncpu_s=(end-start-cpu)/1e9,ik_non_cpu_s=(calc-ikcpu)/1e9,
   upload_depth_s=io/1e9,rest_s=(end-start-both)/1e9,exhaustions=a['after_cbs_exhaustions']-a['before_cbs_exhaustions'],
   deadline_stops=sum(k['deadline_stops']for k in hit),iterations=sum(k['numeric_iterations']for k in hit),
   gate=bool(main and main[0]['allowed'])))
 return out

def audit_poll(t):
 import urllib.parse
 from collections import Counter, defaultdict
 a=read(t/'poll-read-during-transport.json')
 meta=read(t/'motion-terminals.json')
 cmds={k['command']:k for k in meta['host_commands']}
 assert len(cmds)==24 and all(k['status']=='succeeded' for k in cmds.values())
 access=defaultdict(list)
 pattern=re.compile(r'127\.0\.0\.1:(\d+) - "GET /api/v1/robots/[^/]+/commands/([^ ?/]+) HTTP/1\.[01]" 200')
 for l in (t/'physics.log').read_text(errors='replace').splitlines():
  found=pattern.search(l)
  if found:
   ident=urllib.parse.unquote(found[2])
   if ident in cmds:access[ident].append(int(found[1]))
 assert all(x['command'] in cmds and x['status']==200 and x['generation']==meta['generation'] for x in a)
 assert Counter(x['command']for x in a)==Counter({k:len(access[k])-1 for k in cmds})
 sockets=defaultdict(list);bycommand=defaultdict(list)
 for row in a:
  assert row['start_ns']<=row['sent_ns']<=row['headers_ns']<=row['body_ns']<=row['received_ns']<=row['end_ns']
  assert row['size']>0
  sockets[row['pid'],row['socket_id']].append(row)
  bycommand[row['command']].append(row)
 for key,rs in sockets.items():
  rs.sort(key=lambda z:z['serial'])
  assert len(set(z['command']for z in rs))==1
  assert rs[0]['mode']!='reuse' and rs[0]['serial']==key[1]
  assert all(x['mode']=='reuse' and x['start_ns']>=prev['received_ns'] for prev,x in zip(rs,rs[1:]))
 assert set(bycommand)==set(cmds)
 assert len(a)>len(sockets)
 details=[]
 for key,arr in bycommand.items():
  assert 'succeeded' in {z['state'] for z in arr}
  assert len(set(access[key][:-1]))<=len(set((r['pid'],r['socket_id'])for r in arr))
  details.append(dict(command=key,guest=len(arr),host=len(access[key]),ports=len(set(access[key][:-1])),reuse=sum(x['mode']=='reuse'for x in arr)))
 def stats(rs):
  def one(start,end):
   ns=sorted([(r[end]-r[start])/1e6 for r in rs])
   return [statistics.median(ns),ns[math.ceil(.99*len(ns))-1],sum(ns)]
  return dict(n=len(rs),wall=one('start_ns','received_ns'),tx=one('start_ns','sent_ns'),rx=one('sent_ns','headers_ns'),body=one('headers_ns','body_ns'))
 return dict(verified=True,n=len(a),unique=len(sockets),fresh=stats([r for r in a if r['mode']!='reuse']),reuse=stats([r for r in a if r['mode']=='reuse']),by_command=details,all=stats(a))
def result83(x):
 t=x['poll']; a=x['arms']
 z=x['summary'];idx=x['verdict']['index']
 full=idx>=2
 def show(d):
  return ' / '.join(f'{n:.3f}'for n in d['wall'][:2])
 out=[f"命令状态读取 {t['n']} 次，其中 {t['reuse']['n']} 次沿用同一条指令的连接。每次都从宿主重新获取响应，按编号核对宿主的请求计数，另有 24 次终态复核。新连接和已复用连接的读耗时中位数 / 第 99 百分位数分别为 {show(t['fresh'])}、{show(t['reuse'])} 毫秒。逐次时长合计 {t['all']['wall'][2]/1000:.3f} 秒，存在重叠时不能视作整箱可节省的时间。"]
 out.append(f"末端移动 {len(a)} 次，登记区间合计 {sum(i['wall_s']for i in a):.3f} 秒，逆运动学求解 {sum(i['ik_s']for i in a):.3f} 秒，上传及取帧 {sum(i['upload_depth_s']for i in a):.3f} 秒，其他 {sum(i['rest_s']for i in a):.3f} 秒。原 3 秒预算截止 {sum(i['deadline_stops']for i in a)} 次。")
 if not full:
  for v in (81,82):
   r=st['fixed'+str(v)]['records'][idx]
   out.append(f"相对 v{v}a 同负载资格，整箱 {z['elapsed_s']-r['elapsed_s']:+.3f} 秒，首动 {z['ttfm_s']-r['ttfm_s']:+.3f} 秒，落点误差 {z['final_xy_mm']-r['final_xy_mm']:+.3f} 毫米。")
 return '\n\n'.join(out)
def examine_wire(t):
 items=[u for u in read(t/'gate-during-transport.json') if u['boundary']=='placement-alignment']
 assert len(items)==1
 x=items[0]
 d=x['alignment_wire']
 marks=[x['guest_request_ns']]+[d[k+'_ns'] for k in ('begin','connected','sent','headers','body','end')]+[x['guest_receive_ns'],x['check_ns'],x['alignment_final_check_ns']]
 assert marks==sorted(marks) and d['tid']==d['end_tid']
 assert d['payload']==x['size']==d['content_length']==sum(r[1] for r in d['chunks'])
 assert x['mode']=='kernel' and x['post_request_motion'] and x['alignment_final_allowed'] and x['buffer_released']
 assert x['alignment_http'][0]['sent_ns']==d['sent_ns'] and x['alignment_http'][0]['body_ns']==d['body_ns']
 assert not x['alignment_http'][0]['reused'] and x['alignment_http'][1]['reused']
 times=[d['headers_ns']]+[r[0] for r in d['chunks']]
 assert times==sorted(times) and times[-1]<=d['body_ns'] and all(r[1]>0 for r in d['chunks'])
 return dict(tid=d['tid'],payload=d['payload'],parts=len(d['chunks']),connect=(marks[2]-marks[1])/1e6,send=(marks[3]-marks[2])/1e6,
  headers=(marks[4]-marks[3])/1e6,body=(marks[5]-marks[4])/1e6,cpu=(d['cpu1_ns']-d['cpu0_ns'])/1e6,total=(marks[7]-marks[0])/1e6,
  host=(x['host_serve_ns']-x['host_request_ns'])/1e6,slowest=max(b-a for a,b in zip(times,times[1:]))/1e6,age=x['age_upper_ns']/1e6,final_age=(marks[-1]-x['capture_earliest_ns'])/1e6)
def wire_note(x):
 d=x['wire']
 orig=st['fixed80']['records'][x['verdict']['index']]
 z=x['summary']
 note=f"放置对齐在线程 {d['tid']} 上读取 {d['payload']} 字节，分 {d['parts']} 段，以下单位为毫秒。建连 {d['connect']:.3f}，发送 {d['send']:.3f}，等响应头 {d['headers']:.3f}，读数据 {d['body']:.3f}，最长一次读取间隔 {d['slowest']:.3f}。客机取帧总计 {d['total']:.3f}，线程占用处理器 {d['cpu']:.3f}，其中宿主处理窗口为 {d['host']:.3f}，窗口与客机等待重叠。初次和最终帧龄上界为 {d['age']:.3f} 和 {d['final_age']:.3f}，限制 1500。分段统计的是应用读取，不能按网络包数解释。"
 if orig['passed']:
  note+=f" 与 v80a 同一位置的试次比，整箱 {z['elapsed_s']-orig['elapsed_s']:+.3f} 秒，首动 {z['ttfm_s']-orig['ttfm_s']:+.3f} 秒，落点 {z['final_xy_mm']-orig['final_xy_mm']:+.3f} 毫米。"
 return note
def close_receipts(t,task='CloseUntilContact'):
 gates=read(t/'gate-during-transport.json')
 rows=[]
 for g in gates:
  if g['task'] not in ('CloseUntilContact','Release'):
   assert not g.get('close_wire')
   continue
  if g['task']!=task:continue
  assert g['buffer_released'] and 0<=g['age_upper_ns']<=1_500_000_000
  assert g['age_upper_ns']==g['check_ns']-g['capture_earliest_ns']
  a=g['close_wire']
  phase=[g['guest_request_ns']]+[a[k+'_ns']for k in ('begin','start','sent','headers','body','end')]+[g['guest_receive_ns']]
  assert phase==sorted(phase)
  proof=a['before']==0 and a['during']==-5 and a['after']==0 and a['tid']==a['end_tid'] and a['cpu1_ns']>=a['cpu0_ns']
  rows.append(dict(id=g['reference'],tid=a['tid'],nice=[a[k]for k in ['before','during','after']],verified=proof,frame=g['sequence'],allowed=g['allowed'],ack=g.get('runtime_ack',False),hold=g.get('hold_confirmed',False),age_ms=g['age_upper_ns']/1e6,send_ms=(a['sent_ns']-a['start_ns'])/1e6,header_ms=(a['headers_ns']-a['sent_ns'])/1e6,body_ms=(a['body_ns']-a['headers_ns'])/1e6,cpu_ms=(a['cpu1_ns']-a['cpu0_ns'])/1e6,wall_ms=(a['end_ns']-a['begin_ns'])/1e6,ready_ns=g['host_serve_ns'],receive_ns=g['guest_receive_ns']))
 return rows
import audit_jaw_transport as jaw,audit_load_preflight as lpf,audit_lift_stream as lift,audit_trajectory_clock as clock78,audit_carry_windows as win78
from stage_invariant_tsc_mc238 import launch_identity,ratio_bounds
import tempfile
def jsonlines(p):return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
def fixedExtra(t):
 z=read(t/'fixed-result.json');load=z['load']
 trace=read(t/'result.json')['loads'][load]['rounds'][0]
 steps=trace['steps'];ids=[x['execution_id'] for x in steps]
 assert ids==z['executions'] and len(set(ids))==len(ids)
 data=read(t/'transport-mechanisms.json'); before=data['before'];after=data['after']
 control=read(t/'control-period-verification.json')
 feed=read(t/'feedback-during-transport.json');jobs=read(t/'scheduler-during-transport.json')
 act=jsonlines(t/'ability-invocations.jsonl')
 terms=[r for r in act if r['event']=='action.terminal']
 assert len(terms)>0 and all(r['execution']in ids and r.get('workflow') is None for r in terms)
 ev=read(t/'motion-terminals.json')
 assert ev['generation']==trace['generation'] and ev['scene']==z['scene']
 for r,a in zip(terms,ev['actions']):
  assert (a['execution'],a['invocation'],a['task'],a['action'])==(r['execution'],r['invocation_id'],r['ability_task'],r['action_id'])
  r.update(status=a['status'],error_code=a['error_code'])
 assert len(terms)==len(ev['actions'])
 period=win78.fixed_trace_verified(t,load,control,feed,jobs,before,after)
 timings=[]
 for r in feed:
  for k in ('lift_state_reads','grasp_state_reads','verify_state_reads'):
   for i,x in enumerate(r.get(k,[])):
    ts=[x[j]for j in ['request_ns','sent_ns','headers_ns','body_ns','received_ns']]
    assert ts==sorted(ts)
    timings.append(dict(task=r['task'],invocation=r['invocation'],index=i,reused=x['same_connection'],total_ms=(ts[-1]-ts[0])/1e6,send_ms=(ts[1]-ts[0])/1e6,wait_header_ms=(ts[2]-ts[1])/1e6,body_ms=(ts[3]-ts[2])/1e6))
 extra={}
 with tempfile.TemporaryDirectory()as tmp:
  root=Path(tmp);box=root/'fixed';box.mkdir()
  for name in ['formal-start.json','clearance-commit-receipts.jsonl','host-command-receipts.jsonl']:(root/name).symlink_to((t/name).resolve())
  # Same on-disk schema as carry audits, only fixed calls have no surrounding workflow.
  for k in ['gate','feedback','scheduler']:(box/(k+'-window.json')).symlink_to((t/(k+'-during-transport.json')).resolve())
  write_once(box/'before.json',dict(generation=trace['generation'],counters=before))
  write_once(box/'design-qualification.json',dict(execution_ids=ids,workflow=None,generations=[trace['generation']],scene_ids=[z['scene']]))
  write_once(box/'ability-invocations.jsonl',''.join(json.dumps(x)+'\n'for x in terms))
  extra['load']=lpf.audit(box)
  extra['lift']=lift.audit(box)
  for name in ('SetOpening','CloseUntilContact','LiftHeldObject','Release'):extra[name]=jaw.audit(box,name)
 for item in extra.values():item['trial']=t.name
 ct=clock78.inspect(Path(trace['trajectory_file']))
 samples=jsonlines(Path(trace['trajectory_file']))
 assert all(v["generation"]==trace["generation"] and v['instance_id']==z['scene'] for v in samples)
 sensor=[e for e in samples if e['tote_observed'] and e.get('tote_pos')]
 both=sum(bool(e['left_contact'] and e['right_contact'])for e in sensor)
 counts={k:after[k]-before[k] for k in before if k.startswith(('jobs_','accel_worker_','vision_frame_','buffer_imported','submissions','completions')) and type(after.get(k))==int}
 checks={k:bool(v.get('verified',v.get('transport_verified')))for k,v in extra.items()if k!='load'}
 checks.update(jobs=period,load=extra['load']['checked'] and bool(extra['load']['preflights']) and all(r.get('safe_admission') for r in extra['load']['preflights']),clock=not ct['requires_review'])
 return dict(checks=checks,timing=timings,clock=ct,matched=control['matched'],counts=counts,extra=extra,both=both,trajectory_sha=sha(Path(trace['trajectory_file'])),steps=[sel(r,'skill_name execution_id status elapsed_s')for r in steps],raw=sel(trace,'end_grippers_released carry_hold_stable ttfm_s nav_error_mm_max rms_jerk_mps3 wct_s lift_height_mm gc_stage end_in_hold'))

def check_reference(t):
 src=t/'loaded-joint-reference.jsonl'
 rows=[json.loads(l) for l in src.read_text().splitlines()]
 place=read(t/'placement-timeline.json')
 second=place['place_commands'][1]
 down=[r for r in rows if r['command']==second['command']]
 assert any(g['boundary']=='placement-alignment'and g['invocation']+':command'==second['command'] for g in read(t/'gate-during-transport.json'))
 host=set(r['command'] for r in read(t/'motion-terminals.json')['host_commands'])
 assert all(r['command'] in host and len(r['actual'])>=23 and set(r['reference']).issubset(r['actual']) for r in rows)
 assert all(b['t_ns']>a['t_ns'] for a,b in zip(rows,rows[1:]))
 assert second['host_ns']<=down[0]['t_ns']<down[-1]['t_ns']<=place['release_commands'][0]['host_ns']
 gaps=[(b['sim']-a['sim'])*1e3 for a,b in zip(down,down[1:])]
 hits={side:down[-1]['shoulder'][side]-down[0]['shoulder'][side] for side in ('left','right')}
 assert all(n>0 for n in hits.values())
 counts=[down[-1]['clamp'][i]-down[0]['clamp'][i]for i in (0,1)]
 assert counts[0]>0 and min(counts)>=0 and all(b['clamp'][i]>=a['clamp'][i] for i in (0,1) for a,b in zip(down,down[1:]))
 cached=down[-1]['addresses'][0]-down[0]['addresses'][0]
 count=down[-1]['addresses'][1]
 assert cached>0 and count>=18 and all(v['addresses'][1]==count for v in down)
 return dict(hits=hits,clamp=counts,cached=cached,count=count,verified=len(down)>=10 and down[-1]['finished'] and any(not r['finished']for r in down),command=second['command'],sha256=sha(src),n=len(rows),samples=len(down),duration=down[-1]['sim']-down[0]['sim'],max_gap_ms=max(gaps))

def controller110():
 expected=st['fixed92']['controller'].copy()
 assert st['core132a']['controller']==expected
 for name,mod in [('address_adapter','indices_v87'),('observer','reference_v84'),('scalar_adapter','scalar_v86'),('shoulder_adapter','shoulder_v85')]:
  old=W/('postcompare_'+mod+'_r92.py')
  new=W/('postcompare_'+mod+'_r132a.py')
  assert sha(old)==expected[name]==st['fixed92']['sealed'][str(old)]
  assert new.read_text()==old.read_text().replace('_r92','_r132a').replace('reaction_v92','reaction_v132a')
  expected[name]=sha(new)
  assert expected[name]==st['core132a']['sealed'][str(new)]
 return expected

def verify_scope112(t):
 records=read(t/'scheduler-during-transport.json')
 samples=read(t/'feedback-during-transport.json')
 arrivals=[]
 for f in samples:
  if f.get('loop')!='tool_load' or f['task'] not in ('VerifyGrasp','VerifyToolLoad'):continue
  r,=[u for u in records if u['scope']=='reservation' and u['invocation']==f['invocation']]
  assert r['task']==f['task'] and r['tid']==f['tid'] and r['registered'] and r['unregistered']
  assert f.get('verification_entry_scope') is True
  reads=f['grasp_state_reads' if f['task']=='VerifyGrasp' else 'verify_state_reads']
  policy=f['load_policy']
  assert policy['acquisition_timeout_s']==1.50 and policy['sample_interval_s']==0.02
  if f['task']=='VerifyGrasp':assert policy['stable_duration_s']==0.50
  start=f['load_deadline_ns']-1500000000
  assert start<=r['start_ns']<=reads[0]['request_ns']<reads[-1]['received_ns']<=r['end_ns']
  assert all(k['status']==200 for k in reads)
  assert len(f['load_samples'])==len(f['samples'])==len(reads)
  arrivals.append(dict(task=f['task'],tid=r['tid'],invocation=f['invocation'],before_ms=(r['start_ns']-start)/1e6,setup_ms=(reads[0]['request_ns']-r['start_ns'])/1e6,first_ms=(reads[0]['received_ns']-reads[0]['request_ns'])/1e6,margin_ms=(f['load_deadline_ns']-f['last_load_read_ns'])/1e6,stable_ms=f['load_confirmed_ms'],sample_count=len(reads)))
 assert {k['task']for k in arrivals}=={'VerifyToolLoad','VerifyGrasp'}
 return arrivals

def check_observer114(t):
 meta=read(t/'observer-v114.json')
 assert meta['observer']!=meta['parent'] and meta['child_exit']==0 and meta['phase']=='done'
 assert meta['hz']==25 and meta['clock']=='monotonic_ns'
 traj,=(t/'trajectories').glob('*.jsonl')
 z=[json.loads(l)['t_ns'] for l in traj.read_text().splitlines()]
 assert len(z)==meta['count'] and meta['last_ns']==z[-1]
 assert meta['started_ns']<=z[0]<meta['stop_request_ns']<=meta['stop_ns']<=z[-1]
 gaps=[b-a for a,b in zip(z,z[1:])]
 assert min(gaps)>0
 polls=meta['poll_host_ns']
 assert polls and all(0<=c and b>=a for a,b,c in polls)
 m=read(t/'fixed-result.json')
 last=read(t/'result.json')['loads'][m['load']]['rounds'][0]['steps'][-1]['terminal_observed_monotonic_ns']
 assert z[0] < last <=meta['stop_request_ns']
 a,b,c=min(polls,key=lambda r:abs(r[1]-last))
 return dict(verified=True,count=len(z),max_gap_ms=max(gaps)/1e6,tail_max_ms=max(y-x for x,y in zip(z,z[1:]) if y>=last-1000000000)/1e6,final_poll_wall_ms=(b-a)/1e6,final_poll_cpu_ms=c/1e6,stop_ipc_ms=(meta['stop_ns']-meta['stop_request_ns'])/1e6,trace_sha=sha(traj))

def streamed120(t):
 path=t/'pair-send-v120.jsonl'
 logs=jsonlines(path)
 pairs=[g for g in read(t/'gate-during-transport.json') if g.get('paired_depth')]
 assert len(pairs)==len(logs)==1
 g=pairs[0];z=logs[0];w=g['pair_wire'];c=g['pair_codec']
 assert z['command']==g['reference'] and c['protocol']=='zlib-pair-1'
 assert z['wire_bytes']==c['wire_bytes']==z['payload_bytes']+64 and z['footer_bytes']==64
 assert z['plain_sha']==c['digest'] and z['wire_sha']==c['wire_sha']
 assert g['allowed'] and g['runtime_ack'] and 0<g['age_upper_ns']<=1500000000
 assert z['first_ns']==g['host_capture_ns'] and z['serve_ns']==c['served_ns']==g['host_serve_ns']
 assert z['entered_ns']==g['host_request_ns']
 first,second=z['segments']
 assert first[0]==c['prefix_bytes']==w['prefix_bytes'] and first[0]+second[0]==z['wire_bytes']
 assert z['entered_ns']<=z['first_ns']<=first[1]<=first[2]<=z['second_ns']<=z['serve_ns']<=second[1]<=second[2]
 assert w['headers_ns']<=w['prefix_ns']<=w['body_ns'] and w['parts']>=2
 other,=[q for q in read(t/'gate-during-transport.json') if q['invocation']==g['invocation'] and q['boundary']=='clearance-reobservation']
 assert z['second_ns']==other['host_capture_ns'] and other['allowed'] and other['age_upper_ns']<=1500000000
 return dict(verified=True,segments=2,payload=z['wire_bytes'],sha=sha(path),first_bytes=first[0],second_bytes=second[0],
             send_ms=(second[2]-first[1])/1e6,header_ms=(w['headers_ns']-w['sent_ns'])/1e6,
             body_ms=(w['body_ns']-w['headers_ns'])/1e6,body_cpu_ms=(w['body_cpu_ns']-w['headers_cpu_ns'])/1e6,
             first_receive_ms=(w['prefix_ns']-w['headers_ns'])/1e6,tail_receive_ms=(w['body_ns']-w['prefix_ns'])/1e6,
             advance_ms=(z['second_ns']-first[2])/1e6,host_pair_ms=(z['second_ns']-z['first_ns'])/1e6,
             age_ms=g['age_upper_ns']/1e6,slack_ms=(1500000000-g['age_upper_ns'])/1e6)

def joint132(t):
 rows=jsonlines(t/'joint-depth-v132.jsonl')
 gates=read(t/'gate-during-transport.json')
 release=[i for i,y in enumerate(gates)if y['task']=='Release'and y['allowed']and y.get('runtime_ack')]
 assert len(release)==2
 post={g['reference']for g in gates[release[-1]+1:] if g['task']=='MoveEndEffector' and g.get('single_staged')}
 required={g['reference']for g in gates if g['task']=='MoveEndEffector'and g.get('single_staged')}
 assert len(post)==4 and len(required)==12
 observed={w['command']for w in rows}
 assert required.issubset(observed) and len(rows)==len(observed)
 out=[]
 for w in rows:
  g,=[z for z in gates if z.get('single_staged')and z['reference']==w['command']]
  assert g['task'] in ('MoveEndEffector','LiftHeldObject') and g['post_request_motion'] and g['mode']=='kernel'
  assert g['buffer_released']and g['allowed']and g['runtime_ack']and g['age_upper_ns']<=1500000000
  assert (g['size'],g['sha256'],g['sequence'])==(w['size'],w['sha256'],w['sequence'])
  parts=w['pieces']
  assert len(parts)>1 and [p[0]for p in parts]==list(range(0,w['size'],4096))
  assert all(p[1]==min(4096,w['size']-p[0]) and 0<p[2]<=p[3] for p in parts)
  assert all(a[3]<b[2]for a,b in zip(parts,parts[1:]))
  assert g['host_capture_ns']<=g['host_serve_ns']<=parts[0][2]
  out.append(dict(reference=w['command'],task=g['task'],withdrawal=w['command']in post,seq=w['sequence'],size=w['size'],parts=len(parts),send_ms=(parts[-1][3]-parts[0][2])/1e6,request_ms=(g['guest_receive_ns']-g['guest_request_ns'])/1e6,age_ms=g['age_upper_ns']/1e6))
 return dict(verified=True,reads=out,retreat=[q for q in out if q['withdrawal']],sha=sha(t/'joint-depth-v132.jsonl'))

def evaluate(t):
 z=read(t/'fixed-result.json');r=read(t/'priority-verdict.json')
 spec=read(D92/'registration.json')['runs'][r['index']]
 assert all(z[k]==v for k,v in spec.items())
 assert z['submitted'] and r['released'] and not list(fm.qemu_pids())
 assert r==read(D92/(t.name+'.end.json'))
 assert not (Path('/proc')/str(r['owner'])).exists()
 for p,d in st['core212a']['sealed'].items():assert sha(Path(p))==d
 a=read(t/'formal-start.json')
 launch_identity(read(t/'fixed-virtualization.json'))
 assert read(t/'trace-binding.json')['path']==str(t.resolve()/'host-stop-timing.jsonl')
 assert a['kernel']==st['core212a']['kernel'] and read(t/'seed-storage.json')['top_sha256']==st['core212a']['seed']
 for k in ('gate','delay_ms','mechanisms','scene_key','layout','seed','ablation','start_mode'):assert a[k]==read(B/spec['reference_trial']/'formal-start.json')[k],k
 ref=read(B/spec['reference_trial']/'formal-start.json')
 assert ref['resources']==dict(vcpu=1,mib=4096,solver_wall_s=3,acceleration='kvm')
 assert a['resources']==dict(ref['resources'],vcpu=2)
 assert read(t/'exp_a/boot-evidence.json')['guest_cpu']==2
 for p in t.glob('step-*-response.json'):
  x=read(p)
  assert x['status']==202 and x['execution']==z['executions'][int(p.name.split('-')[1])-1]
 x=fixedExtra(t)
 p=read(t/'physical-outcome.json')
 x['physical']=p
 x['ratio']=ratio_bounds(read(t/'vision-during-transport.json'),read(t/'gate-during-transport.json'))
 x['checks'].update(physical=p['strict_pass'],same_judge=p['strict_pass']==z['physical_pass'],native=r['passed'],time_consistent=x['ratio']['consistent'])
 x['summary']=sel(z,'group_round formal load physical_pass submitted mechanism_pass elapsed_s ttfm_s lift_mm goal_completion final_xy_mm terminal_xy_distance_mm worker_jobs buffer_imports matched_periods reservations physical_host_commands held_s settled_s spl executions')
 if z['load']=='S4' and z['physical_pass']:
  import runpy
  full=runpy.run_path(str(D92/"dual_overlap236.py"))["audit"]
  overlap=full(t)
  x['checks'].update(overlap=overlap['verified'] and json.loads(json.dumps(overlap))==read(t/'s4-overlap.json'))
  x['overlap']=overlap
 x['joint_frame']=joint132(t)
 x['checks']['joint_frame']=x['joint_frame']['verified'] and len(x['joint_frame']['retreat'])==4
 x['close']=close_receipts(t)
 x['release_reads']=close_receipts(t,'Release')
 x['checks']['release_priority']=(len(x['release_reads'])==2 and len({a['id'] for a in x['release_reads']})==2 and all(a['verified'] and a['allowed'] and a['ack'] for a in x['release_reads']))
 from bind_fixed_v89 import boot
 assert a['kernel']==spec['kernel']==st['chain238a']['kernel']=='5541b1886edefa4faf0baaf437831e661e27640f7b9364f91bd050d1f39bab96' and st['core132a']['kernel']==st['ack89']['candidate_kernel'] and read(B/spec['reference_trial']/'formal-start.json')['kernel']==spec['parent_kernel']==st['fixed88']['kernel']
 assert spec['seed_image']==st['core212a']['seed'] and spec['kernel_audit']=='41df445f416a72c4bdea400c13d50a3554b0d899cdeaba9f762e77aab2fbd612' and spec['kernel_candidate']=='smp-vision-v236a'
 x['ack_boot']=boot(t)
 x['checks']['ack_active_receive']=x['ack_boot']['verified']
 x['pair']=pair_receipts(t)
 x['checks']['paired_codec']=len(x['pair'])==1 and x['pair'][0]['allowed'] and x['pair'][0]['verified']
 x['locate']=locate92(t)
 x['checks']['locate_link']=bool(x['locate'])and all(k['allowed']and k['age_ms']<=1500 for k in x['locate'])
 x['route']=route_receipts(t)
 x['checks']['follow_route_trace']=[u['execution'] for u in x['route'] if u['allowed']]==z['executions'][::2]
 cfg=read(t/'runtime-clearance-version.json')
 previous=read(B/st['fixed79']['records'][0]['directory']/'runtime-clearance-version.json')
 assert cfg==dict(previous,joint_frame=read(pc/'v129a-scheduler-diagnosis/joint-signature.json'),runtime_clearance_pair=sha(s/'runtime_stream_pair_v120.py'),arm_reaction=controller110(),stream_submit='73c5248fb971406ee9b15d3bf8c427252c9b653024510d0138522929f4faddc5')
 runtime=read(t/'private-runtime.json')
 path=Path(runtime['overlay'])/'plugin_mujoco/native/backend.py'
 assert sha(Path(runtime['overlay'])/'plugin_mujoco/api/app.py')==cfg['joint_frame']['app']
 assert sha(Path(runtime['overlay'])/'plugin_mujoco/runtime_joint_depth_v132.py')==cfg['joint_frame']['response']
 assert sha(Path(runtime['overlay'])/'plugin_mujoco/runtime_clearance_submit.py')==cfg['stream_submit']
 assert sha(Path(runtime['overlay'])/'plugin_mujoco/runtime_clearance_pair.py')==cfg['runtime_clearance_pair']
 assert sha(path)==cfg['arm_reaction']['after']
 assert Path(runtime['imported']).resolve()==path.resolve()
 x['controller']=cfg['arm_reaction']
 fb=read(t/'feedback-during-transport.json')
 support=[]
 for r in fb:
  if r['loop']!='tool_load': continue
  series=r['load_samples']
  hooks=[t['hook_force_n'] for u in series for t in u['tools'].values()]
  support.append(dict(task=r['task'],invocation=r['invocation'],n=len(series),accepted=sum(u['accepted']for u in series),missing=sum(any(not e['hook_contact']for e in u['tools'].values())for u in series),hook_min_n=min(hooks),hook_max_n=max(hooks),confirmed_ms=r.get('load_confirmed_ms'),remaining_ms=(r['load_deadline_ns']-r['last_load_read_ns'])/1e6))
 x['support']=support
 r=read(t/'priority-verdict.json')
 x['checks']['receiver_priority']=len(x['close'])==2 and all(a['verified'] and a['allowed'] and a['ack'] for a in x['close'])
 x['poll']=audit_poll(t)
 x['arms']=decompose83(t)
 x['checks']['command_poll']=x['poll']['verified'] and len(x['arms'])==13 and all(a['gate']for a in x['arms'])
 x['wire']=examine_wire(t)
 x['checks']['alignment_wire']=x['wire']['final_age']<=1500
 if z['load']=='S4':
  end=read(t/'background-browser/end.json')
  sample=end['sample']; diag=sample['diag']
  x['web_observed']=sample
  observed=sum(diag['attempts'].values())
  accounted=sum(sample[k] for k in ['glb','snapshot','status','aborted'])+sum(sample['errors'].values())
  x['checks']['browser_trace']=end['closed'] and end['process_exit']==0 and observed==accounted and not diag['failures'] and not diag['network']
 x['reference']=check_reference(t)
 x['checks']['reference_trace']=x['reference']['verified']
 x['pace']=streamed120(t)
 x['checks']['paced_pair']=x['pace']['verified']
 print('paired_send',x['pace'],flush=True)
 x['observer']=check_observer114(t)
 x['checks']['observer']=x['observer']['verified']
 print('sampler',x['observer'],flush=True)
 x['entry_scope']=verify_scope112(t)
 x['checks']['verification_entry']=bool(x['entry_scope'])
 x.update(passed=all(x['checks'].values()),directory=t.name,digests={f.name:sha(f) for f in t.glob('*.json')if f.name!='v132-reviewed.json'},verdict=r)
 return x
def show78(x):
 print('checks',x['checks'])
 print('summary',x['summary'])
 print('counters',x['counts'],'both',x['both'],'clock',x['clock'])
 print('stages',[(r['skill_name'],r['status'],round(r['elapsed_s'],2)) for r in x['steps']])
 print('initial',[(r['task'],*[round(r[k],3) for k in ('total_ms','send_ms','wait_header_ms','body_ms')]) for r in x['timing']if r['index']==0])
 print('failed audits',[k for k,v in x['verdict']['audits'].items() if not v])
with (dc/'Opt1+Opt2_五组完整差距表.csv').open(encoding='utf-8-sig')as src:
 refs={int(r['行号']):r for r in csv.DictReader(src) if r['实验']=='B·S2'}
groups=['Linux','Fair','Opt1','Opt2','Opt1+Opt2']
def values78(i):return [float(refs[i][k]) if re.match('^-?[0-9]+(\.[0-9]+)?$',refs[i][k]) else refs[i][k] for k in groups]
def compare78(x):
 z=x['summary'];s4=z['load']=='S4';n=185 if s4 else 70
 # The fixed bench template for formal rounds is a known failed box. It has no placement.
 # The comparison column refers to the old qualification, not the registration template.
 qualification=read(D92/'registration.json')['runs'][int(s4)]['reference_trial']
 comp=read(B/qualification/'fixed-result.json')
 assert not comp['formal'] and comp['load']==z['load'] and comp['passed']
 cols=['|指标|本轮|Linux|Fair|Opt1|Opt2|原联合组|同条件旧资格|','|---|---:|---:|---:|---:|---:|---:|---:|']
 for d,k in [(4,'elapsed_s'),(6,'ttfm_s'),(12,'final_xy_mm')]:
  y=z.get(k)
  if y is None:continue
  cells=values78(n+d)+[comp[k]]
  cols.append('|'+refs[n+d]['指标']+'（'+refs[n+d]['单位']+'）|'+f'{y:.3f}|'+'|'.join(f'{v:.3f}（{y-v:+.3f}）'for v in cells)+'|')
 return '\n'.join(cols)
def writeup(x):
 z=x['summary'];load=z['load'];idx=x['verdict']['index'];s4=load=='S4';n=185 if s4 else 70
 d=x['directory'];c=x['counts'];tm=x['timing']
 report=[f"## v132a · 机械臂单帧分段发送四步复验 · {'满载' if s4 else '空闲'}固定四步"+(f"正式第 {z['group_round']} 轮"if z['formal']else"资格")+("通过" if x['passed'] else "未通过"),'']
 report.append(f"关节轨迹单帧取图共 {len(x['joint_frame']['reads'])} 次，原图内容校验值与客机缓冲一致。松爪后撤离帧龄上界为 {[round(w['age_ms'],3) for w in x['joint_frame']['retreat']]} 毫秒。")
 if idx==0:
  report+=['[沿用 v83a 的命令查询](../scripts/bench/stage_fixed_poll_v83.py)仅为同一命令编号的只读状态查询保留一个空闲连接。最长复用间隔为 2 秒。每次仍发送独立的 GET 请求，即只读取数据的网络请求。检查机器人、指令和场景代号。连接不跨指令复用，异常不重放。动作提交、停车专用通道、承载采样及视觉门控未改。沿用 v91c 客机内核、双帧响应和物理控制器。每个定位调用只在自己的场景快照与深度请求间复用连接，保留原帧龄计算。不重放。记录每次请求存在额外开销，不能以单轮判定因果。','']
 first=x['support'][0];total=sum(r['n']for r in x['support']);missing=sum(r['missing']for r in x['support'])
 report+=[f"闭合后首次承载检查合格样本 {first['accepted']}/{first['n']}，至少一侧失去钩接触 {first['missing']} 次。左右钩力范围 {first['hook_min_n']:.3f} 至 {first['hook_max_n']:.3f} 牛顿。全程 {total} 个承载采样中，至少一侧没有挂钩接触 {missing} 次。下表为闭合时的读取线程计时，ms 表示毫秒，调度值为读取前、读取中和恢复后的 nice 值。数值越小，普通调度优先级越高。",'']
 report+=['|闭合线程|调度值变化|帧号|读区间 ms|处理器 ms|发送 ms|等响应头 ms|读响应体 ms|帧龄上界 ms|','|---:|---|---:|---:|---:|---:|---:|---:|---:|']
 for w in x['close']:
  report.append('|'+str(w['tid'])+'|'+' → '.join(map(str,w['nice']))+'|'+str(w['frame'])+'|'+'|'.join(f"{w[k]:.3f}"for k in ('wall_ms','cpu_ms','send_ms','header_ms','body_ms','age_ms'))+'|')
 report+=['']
 if s4:
  report.append('四类负载共同覆盖的秒数与其中后台完成的规划作业数分别为 '+'、'.join(f"{r['common_window_s']:.3f} 秒 / {r['background_planning_jobs']} 项"for r in x['overlap']['steps'])+'。同版空闲对照、各负载及整轮覆盖均经原始程序复核。')
  report.append('')
 report+=[f"[原始记录](../build/bench/{d}/fixed-result.json)与[逐项复核](../build/bench/{d}/v132-reviewed.json)　试次 {x['verdict']['started']} 至 {x['verdict']['ended']}。分步耗时 "+'、'.join(f"{a['elapsed_s']:.3f}"for a in x['steps'])+" 秒。执行编号按接近、抓取、携物导航、放置顺序为 "+'、'.join(z['executions'])+"。",'',
 f"通过 {sum(x['verdict']['audits'].values())}/{len(x['verdict']['audits'])} 项登记审计。现场轨迹 {x['clock']['samples']} 帧，双侧接触 {x['both']} 帧，抬升 {z['lift_mm']:.3f} 毫米，抬升状态的连续双侧持物 {z['held_s']:.3f} 秒，释放后静置 {z['settled_s']:.3f} 秒。轨迹速率 {x['clock']['actual_hz']:.3f} 帧/秒。物理指令 {z['physical_host_commands']} 条。内核匹配周期 {x['matched']}，其中超预算 {c['jobs_over_budget']}，加速授权/完成 {c['accel_worker_grants']}/{c['accel_worker_finishes']}，导入缓冲 {c['buffer_imported_objects']} 个，图像通过/拒绝 {c['vision_frame_accepts']}/{c['vision_frame_rejects']}。周期超预算与整箱物理完成分别判定。",'',
 '每次抬升的首个状态请求以毫秒计，列为总耗时、发送完成、等待响应头、读取响应体。发送阶段含新建连接，不能将其全部归为网络耗时。'+'，'.join(' / '.join(f"{r[k]:.3f}"for k in ('total_ms','send_ms','wait_header_ms','body_ms'))for r in tm if not r['index'] and r['task']=='LiftHeldObject')+'。','',
 '本轮为单次观察。表内为封存组中位数（P50）和本轮减去该值的差，秒记作 s，毫米记作 mm。右列取旧工作流最后一次同负载资格。旧组尾部第 99 百分位数（P99）按同一列顺序，整箱为 '+'、'.join(f'{v:.3f}'for v in values78(n+5))+' 秒，首动为 '+'、'.join(f'{v:.3f}'for v in values78(n+7))+' 秒，严格通过箱落点为 '+'、'.join(f'{v:.3f}'for v in values78(n+13))+' 毫米。历史严格通过率依次为 '+'、'.join(f'{v:.0f}%'for v in values78(n))+'。单轮不能估计尾部或给出同轮次成功率差。不同镜像的分组比较仅作描述。','',compare78(x),'']
 return '\n'.join(report+[wire_note(x),"",result83(x)])

def power110(t):
    import datetime
    mark=read(t/'priority-verdict.json')
    assert mark['released'] and mark['directory']==t.name
    start=datetime.datetime.fromisoformat(mark['started']).isoformat()
    end=datetime.datetime.fromisoformat(mark['ended']).isoformat()
    ps="""$ErrorActionPreference='Stop'
$start=[DateTimeOffset]::Parse('START_TIME').LocalDateTime
$to=[DateTimeOffset]::Parse('END_TIME').LocalDateTime.AddSeconds(1)
$events=Get-WinEvent -FilterHashtable @{LogName='System';StartTime=$start;EndTime=$to;Id=42,107,506,507,1} -ErrorAction SilentlyContinue -ErrorVariable queryErrors | Where-Object { $_.ProviderName -in @('Microsoft-Windows-Kernel-Power','Microsoft-Windows-Power-Troubleshooter') }
if (@($queryErrors | Where-Object { $_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound*' }).Count) { throw 'System log read failed' }
$latest=Get-WinEvent -LogName System -MaxEvents 1 -ErrorAction Stop
if ($latest) { [pscustomobject]@{started=$start.ToString('o');checked=$to.ToString('o');count=@($events).Count;latestSystemEvent=$latest.RecordId} | ConvertTo-Json -Compress }
""".replace('START_TIME',start).replace('END_TIME',end)
    val=json.loads(subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',ps],capture_output=True,check=True,timeout=45).stdout)
    assert val['count']==0 and val['started'][:19]==start[:19] and val['latestSystemEvent']
    return val

def monitor_result(t,cpu):
 p=D92/(t.name+'.usage.jsonl')
 rows=[json.loads(l)for l in p.open()]
 one=read(t/'fixed-result.json')
 rr=read(t/'result.json')['loads'][one['load']]['rounds'][0]
 assert len(rr['steps'])==4
 ids={k:read(t/f)['pid']for k,f in [('qemu','qemu-identity.json'),('physics','private-runtime.json')]}
 assert all(v['dir']==t.name and v['pid']==ids['qemu'] for v in cpu)
 tids=sorted({i for v in rows if 'qemu' in v for i,k in v['qemu']['threads'].items() if k[0]=='vcpu'})
 assert len(tids)==2 and read(t/'qemu-identity.json')['vcpu_handles']==['0','1']
 out=[]
 for i,step in enumerate(rr['steps']):
  low,high=step['submit_monotonic_ns'],step['terminal_observed_monotonic_ns']
  batch=[u for u in rows if low<=u['ns']<=u['done']<=high and all(k in u for k in ids)]
  assert len(batch)>=2 and all(r[k]['pid']==u for r in batch for k,u in ids.items())
  v=dict(execution=step['execution_id'],n=len(batch),elapsed_s=(high-low)/1e9,span=(batch[-1]['ns']-batch[0]['ns'])/1e9)
  assert v['execution']==one['executions'][i]
  for k in ids:
   assert len(set(r[k]['boot_tick'] for r in batch))==1
   first,last=batch[0][k],batch[-1][k]
   overlap=first['threads'].keys() & last['threads'].keys()
   threads={n:dict(cpu=(last['threads'][n][1]-first['threads'][n][1])/1e9,wait=(last['threads'][n][2]-first['threads'][n][2])/1e9,slices=last['threads'][n][3]-first['threads'][n][3])for n in sorted(overlap)}
   hot=max(threads,key=lambda n:threads[n]['cpu'])
   v[k]=dict(user_s=(last['user']-first['user'])/batch[0]['hz'],kernel_s=(last['system']-first['system'])/batch[0]['hz'],active_threads=len(threads),hot=hot,threads=threads)
   if k=='qemu':
    per={tid:threads[tid]for tid in tids}
    assert all(y>=0 for a in per.values()for y in a.values())
    v['vcpu_threads']=per
    v['vcpu']={q:sum(a[q]for a in per.values())for q in ('cpu','wait','slices')}
   else:v['raster_s']=sum(z['cpu']for key,z in threads.items()if first['threads'][key][0]=='raster'and last['threads'][key][0]=='raster')
  out.append(v)
 assert all(sum(v['vcpu_threads'][i]['cpu']for v in out)>0 for i in tids)
 vals=[(z['done']-z['ns'])/1e6 for z in rows]
 return dict(pid=ids,vcpu=tids,proof=cpu,source_sha256=sha(p),steps=out,sample_ms=statistics.median(vals),max_ms=max(vals))

def decompose86(t):
 trial=read(t/'fixed-result.json')
 host=read(t/'motion-terminals.json')['host_commands']
 windows=read(t/'s4-overlap.json')['steps']
 bg=read(t/'batch-interval-audit.json')['steps']
 thermal=read(t/'cpu-interval-audit.json')['steps']
 scheduler=read(t/'scheduler-during-transport.json')

 ts=lambda x:datetime.datetime.fromisoformat(x.replace('Z','+00:00')).timestamp()
 out=[]
 for j,(w,a,c) in enumerate(zip(windows,bg,thermal)):
  assert w['execution']==a['execution']==c['execution']==trial['executions'][j]
  start,end=w['step_ns']
  duration=(end-start)/1e9
  jobs=[m for m in host if start<=m['received_ns']<=end]
  assert all(m['status']=='succeeded' for m in jobs)
  window=sum(ts(m['updated_at'])-ts(m['started_at']) for m in jobs)
  cpus=sum(b['guest_cpu_s'] for b in c['workers'])
  jobs_s=w['background_planning_jobs']/w['common_window_s']
  b0,b1=a['guest_time_bracket_ns']
  aux=[x for x in scheduler if x['start_ns']>=b0 and x['end_ns']<=b1 and x.get('scope')=='reservation']
  out.append(dict(execution=w['execution'],skill=w['skill'],elapsed=duration,window=w['common_window_s'],num_cmd=len(jobs),terminal_sum=window,
   cpu4=cpus,batchcpu=a['inside_cpu_s'],batch_n=a['computed_inside'],cpu4_rate=1000*cpus/sum(b['completed_batches']for b in c['workers']),plan_per_s=jobs_s,
   plan_cpu_ms=a['inside_cpu_s']*1000/a['computed_inside'],worker_s=sum(x['after_cpu_ns']-x['before_cpu_ns'] for x in aux)/1e9,worker_n=len(aux)))
 assert sum(len([q for q in host if z['step_ns'][0]<=q['received_ns']<=z['step_ns'][1]])for z in windows)==len(host)
 return out


def metrics(data,x):
 rows=data['samples']
 r=min(rows,key=lambda r:abs(r['ms']-4940))
 assert rows[-1]['valid'] and abs(r['ms']-4940)<10
 c=r['contributions']
 assert abs(sum(i[1] for i in c.values())-r['error'])<.005
 z=x['summary']
 return dict(elapsed=z['elapsed_s'],first=z['ttfm_s'],xy=z['final_xy_mm'],lift=z['lift_mm'],jerk=x['raw']['rms_jerk_mps3'],nav=x['raw']['nav_error_mm_max'],age=x['wire']['final_age'],over=x['counts']['jobs_over_budget'],cycles=x['matched'],sample_time=r['ms'],height=r['tote_mm'],goal=r['y_ref'],actual=r['y'],error=r['error'],box_y=r['box_y'],arm=c['left_arm_joint1'][1]+c['right_arm_joint1'][1],torso=c['torso_joint2'][1]+c['torso_joint3'][1],near=next(i['error']for i in rows if i['tote_mm']<=320),peak=max(abs(i['error'])for i in rows),end=rows[-1]['error'],trough=min(i['box_y']for i in rows))

def formalextra(t,x):
 power=power110(t)
 prev=B/st['core212a']['records'][1]['directory']
 qualfk=read(D92/'qualification-extra.json')['fk']
 old=read(prev/'v132-reviewed.json')
 j=x['verdict']['index']
 print('trial',x['summary']['executions'],x['reference']['hits'],x['reference']['clamp'],x['reference']['cached'],x['reference']['count'],x['both'],x['matched'],x['counts']['jobs_over_budget'],x['counts']['buffer_imported_objects'],x['counts']['accel_worker_grants'],x['wire']['final_age'])
 print('windows',[round(b['common_window_s'],2)for b in x.get('overlap',{}).get('steps',[])])
 q=Path(read(t/'private-runtime.json')['package']).parents[3]/'bin/python'
 out=subprocess.run([str(q),'-B',str(V/'joint-contribution-v84.py'),str(t)],capture_output=True,text=True,env=dict(os.environ,MUJOCO_GL="disable",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1"))
 assert out.returncode==0,out.stderr[-180:]
 a=json.loads(out.stdout)
 now=a['rows'][0]
 m0=metrics(qualfk['rows'][0],old);m1=metrics(now,x)

 n=j-1;expect=read(D92/'registration.json')['runs'][j]
 assert x['summary']['formal'] and n==x['summary']['group_round']==expect['pair'] and len(x['verdict']['audits'])==19 and all(x['verdict']['audits'].values())
 assert power['count']==0 and power['started'][:19]==x['verdict']['started'][:19]
 v=read(t/'placement-timeline.json')
 assert v['verified'] and x['physical']['strict_pass']
 prior_ids=set(read(pc/'v126a-retreat-diagnosis/retained.json')['trial']['executions'])
 prior_ids.update(q for rec in st['core126a']['records'] for q in rec['executions'])
 for r in st['core212a']['records']:
  assert not prior_ids.intersection(r['executions'])
  prior_ids.update(r['executions'])
 assert len(set(x['summary']['executions']))==4 and not prior_ids.intersection(x['summary']['executions'])
 assert read(B/st['core212a']['records'][-1]['directory']/'priority-verdict.json')['ended']<=x['verdict']['started']
 obs=monitor_result(t,[])
 segments=decompose86(t)
 assert len(obs['steps'])==4 and all(z['span']>=z['elapsed_s']-3 for z in obs['steps'])
 cuts=obs['steps']
 span=sum(u['span']for u in cuts);cpu=sum(u['vcpu']['cpu']for u in cuts);wait=sum(u['vcpu']['wait']for u in cuts)
 ph=sum(u['physics']['user_s']+u['physics']['kernel_s']for u in cuts)
 rast=sum(u['raster_s']for u in cuts)
 rec=sum(k['samples']for k in v['recontact_intervals'])
 old83=read(V/'s4-complete-v92a.json')['records'][n-1]
 stats=dict(index=n,traced=m1,vs_qual={k:m1[k]-m0[k]for k in m1},usage=obs,phase=segments,power=power,fk=a,recontact_frames=rec,drift_mm=v['horizontal_motion_after_first_free_mm'],first_free_mm=v['first_free_after_second']['radial_error_mm'])
 assert x['ack_boot']['marker_count']==1 and x['checks']['ack_active_receive']and x['controller']==controller110()
 assert x['raw']['carry_hold_stable'] and x['raw']['end_grippers_released'] and all(x['physical']['checks'].values())
 assert x['matched']==x['counts']['jobs_completed']==len(x['timing']) and not x['clock']['requires_review'] and x['ratio']['consistent']
 assert not set(x['summary']['executions']).intersection(e for r in st['fixed87']['records']+st['fixed88']['records']+st['fixed89']['records']+st['fixed90']['records']+st['fixed91']['records']for e in r['executions'])
 def gateclock(u):
  h0,h1,h2=(u['host_'+i+'_ns']for i in ['request','capture','serve'])
  g0,g1,b0,b1,check=(u[k+'_ns']for k in ['guest_request','guest_receive','buffer_begin','buffer_end','check'])
  return dict(seq=u['sequence'],ok=u['allowed'],age=(check-u['capture_earliest_ns'])/1e6,read=(g1-g0)/1e6,host=(h2-h0)/1e6,capture=(h1-h0)/1e6,serve=(h2-h1)/1e6,remain=(g1-g0-h2+h0)/1e6,post=(check-g1)/1e6,buf=(b1-b0)/1e6,guard=u['clock_guard_ns']/1e6)
 def gg87(t):return [gateclock(u) for u in read(t/'gate-during-transport.json')if u['task']=='FollowRoute']

 def wire89(t):
  rows=[]
  for z in read(t/'gate-during-transport.json'):
   if z.get('single_staged')and z['task']in ('FollowRoute','MoveEndEffector','CloseUntilContact','LiftHeldObject','Release','SetOpening'):
    d=gateclock(z);k=z.get('route_wire')or z.get('close_wire')
    d.update(task=z['task'],size=z['size'],body=(k['body_ns']-k['headers_ns'])/1e6 if k else None)
    rows.append(d)
  return rows

 frames=wire89(t)
 assert frames and len(x['route'])>=2 and sum(w['allowed']for w in x['route'])==2
 for w in x['route']:
  sched,=[s for s in read(t/'scheduler-during-transport.json')if s['scope']=='reservation'and s['invocation']==w['id']]
  assert sched['tid']==w['tid']and sched['registered']and sched['unregistered']
 stats.update(ack=x['ack_boot'],frames=frames,routes=x['route'])
 z=x['route'][1]
 print('carry',x['steps'][2]['elapsed_s'],len(x['route']),z['allowed'],[round(z[i],3)for i in ('age_ms','tx_ms','headers_ms','body_ms','host_ms','remain_ms')],len(frames),round(statistics.median(r['remain']for r in frames),3))

 def norm_ctrl(c):
  return {k:v for k,v in c.items()if k not in ('observer','shoulder_adapter','scalar_adapter','address_adapter')}
 assert norm_ctrl(x['controller'])==norm_ctrl(st['fixed89']['controller'])and x['ack_boot']['verified']
 assert x['controller']==controller110()
 assert x['summary']['physical_host_commands']==24 and read(t/'fixed-dispatch-audit.json')['verified']
 pr,=x['pair']
 assert pr['verified'] and pr['allowed'] and pr['age_ms']<=1500
 print('pair',[pr[k]for k in ('seq','second','tid','codec')], {k:round(r,3)for k,r in pr.items()if k.endswith('_ms')})
 stats.update(paired=x['pair'])

 assert x['locate']==locate92(t) and x['checks']['locate_link']
 stats.update(locate=x['locate'])

 assert not set(x['summary']['executions']).intersection(e for r in st['fixed92']['records'] for e in r['executions'])
 assert x['summary']['lift_mm']>0 and x['summary']['final_xy_mm'] is not None
 return stats

def review110():
 import runpy
 with contextlib.ExitStack() as guard:
  root=D92
  runpy.run_path(str(pc/'parallel-runner-v98.py'))['lease98'](guard)
  f=st['core212a']
  assert f['phase']=='audit_pending' and f['last']['released'] and not st['current_trial']
  current=B/f['last']['directory']
  assert not Path('/proc',str(f['last']['owner'])).exists()
  assert read(current/'priority-verdict.json')==f['last']==read(root/(current.name+'.end.json'))
  assert read(current/'exp_a/scene-release.json')['guest_released'] and read(current/'exp_a/scene-release.json')['scene_released']
  if not f['last']['passed']:
   f.update(phase='failed_retained')
   st.update(updated=stamp(),status='core132a_failed_retained',next_step='核对原始失败及门槛，单项修复后另开试次，不能重发未知动作。')
   atomic(pc/'state.json',st)
   print('failed_retained',current.name,flush=True)
   return False
  x=evaluate(current)
  assert x['passed'] and x['checks'] and all(x['checks'].values())
  assert len(set(x['summary']['executions']))==4
  ix=len(f['records']);assert ix==f['last']['index']
  details=formalextra(current,x)
  proof=D92/('formal-132a-%02d.json'%(ix-1))
  note=f"v112c 系统盘派生，双帧分段与相机发布重叠，原 v92a 物理判据，正式第 {ix-1}/10 轮。执行编号、起停、时钟、中断、前后台动作和可见性均已核验。"
  write_once(proof,details)
  report=writeup(x)+'\n'+note+'\n'
  print('verification',[(p['task'],round(p['before_ms'],3),round(p['margin_ms'],3),p['stable_ms']) for p in x['entry_scope']],flush=True)
  write_once(current/'v132-reviewed.json',x)
  write_once(V/('result-132a-%02d.md'%ix),report)
  f['records'].append(dict(x['summary'],directory=current.name,passed=x['passed'],review_sha256=sha(current/'v132-reviewed.json'),result=sha(current/'fixed-result.json')))
  f['records'][-1].update(extra=str(proof),extra_sha=sha(proof),joint_raw=x['reference']['sha256'],samples_sha=details['usage']['source_sha256'])
  f.update(phase='reviewed'if ix<11 else'formal_audit_pending',pending='formal_'+str(ix)if ix<11 else'formal_review')
  st.update(status='core132a_'+f['phase'],updated=stamp(),next_step='继续同盘正式四步原轮数' if ix<11 else '核对十轮汇总与五组、原 v92a 对比，不重复其他场景。')
  atomic(pc/'state.json',st)
  print(stamp(),current.name,sel(x['summary'],'physical_pass elapsed_s ttfm_s lift_mm final_xy_mm worker_jobs buffer_imports'),len(x['checks']),flush=True)
  return True
if __name__=='__main__':
 if not review110():sys.exit(3)
