from pathlib import Path
import os,sys,json,runpy,contextlib,traceback,time,subprocess,datetime as dt,math
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';F=R/'language161';A=W/'postcompare-language-v161.json';Q=W/'ce-validation'
sys.path[:0]=[str(Path('scripts/bench').resolve()),str(W.resolve()),str((B/'D2-hwaccel-verification').resolve())]
base=runpy.run_path(str(R/'pair.py'));m=base['m'];read=m['read'];sha=m['sha'];put=m['put'];z=m['load']()
stamp=lambda:dt.datetime.now().astimezone().isoformat()
def check(t,row,archive=False):
 import formal_design_s3_idle as design,audit_trajectory_clock as clock,audit_idle_s3_feedback as feedback
 q=read(t/'design-formal.json')
 assert (t.name in z['roots'])==archive and q['directory']==t.name and all(q[k]==v for k,v in row.items())
 assert q['passed']and q['submitted']and q['load']=='idle'and q['formal']and not q.get('postflight_error_type')
 rows=q['rounds'];n=row['boxes'];assert design.complete_executions(rows,n)
 assert len({b['workflow']for b in rows})==len({b['conversation']for b in rows})==n
 out=[];bursts=read(Q/'reviews'/(t.name+'-postflight')/'guest-feedback.json')
 if not archive:
  extra=runpy.run_path(str(R/'proofs.py'));env=extra['functions']()
  joined=feedback.audit(t.resolve(),save=True)
 else:joined=read(Q/'reviews'/(t.name+'-postflight')/'joined.json')
 assert joined['consistent']
 for i,b in enumerate(rows,1):
  p=t/('box-%02d'%i);rr=p/'transport/round-01'
  assert b['passed']and b['physical_success']and b['verified']and all(b['formal_checks'].values())
  assert b['terminal']=='completed'and b['completed_prefix']==4
  assert b['model']=='deepseek-flash'and b['live_plan_verified']and b['model_calls']>0
  assert read(rr/'studio-user-input.json')['expected_sha256']==q['prompt_sha256']
  assert design.approval_audit(p,b)and design.motion_audit(t,p,b)['verified']
  assert b['held_s']>=1 and b['settled_s']>=1 and b['max_lift_m']>=.08 and 0<=b['final_xy_mm']<=5 and b['elapsed_s']>0
  assert b['mechanisms_verified']and all(b['counts'][k]>0 for k in ('workers','vision','allowed_gates','periods'))
  source=rr/'s3-trajectory.jsonl';clk=clock.inspect(source)
  assert clk['rate_in_range']and not clk['requires_review']
  samples=[json.loads(l)for l in source.read_text().splitlines() if l.strip()]
  seen=[x for x in samples if x.get('tote_observed')and x.get('tote_pos')]
  dual=[x for x in seen if x['left_contact']and x['right_contact']]
  assert any(x['tote_pos'][2]-seen[0]['tote_pos'][2]>=.08 for x in dual)
  assert any(not x['left_contact']and not x['right_contact'] and x['t_ns']>dual[-1]['t_ns'] for x in seen)
  item={k:b[k]for k in ('workflow','elapsed_s','held_s','settled_s','final_xy_mm','max_lift_m','model_calls','execution_ids','counts')}
  item.update(trajectory_sha=sha(source),clock=clk,dual=len(dual))
  if not archive:
   events=extra['jsonlines'](p/'ability-invocations.jsonl')
   ids={e['invocation_id']:e['ability_task']for e in events if e.get('workflow')==b['workflow'] and e.get('execution')in b['execution_ids']and e['event']=='action.terminal'}
   local=[x for x in bursts if x['invocation'] in ids and x['task']==ids[x['invocation']]]
   put(p/'feedback-window.json',local)
   item.update(entry=env['verify_scope112'](p),pace=env['streamed120'](p),joint=env['joint132'](p))
   assert len(item['joint']['retreat'])==4
  out.append(item)
 if not archive:
  for k,count in [('joint-depth-v132.jsonl',n*14),('pair-send-v120.jsonl',n)]:
   lines=extra['jsonlines'](t/k);assert len(lines)==len(set(x['command']for x in lines))==count
  assert len(extra['jsonlines'](t/'host-command-receipts.jsonl'))==24*n
 return out
def select(stage,n,slot):
 book=read(F/'order.json');assert sha(W/'design-native-idle-series-order.json')==book['origin']
 row,=[r for r in book['runs'] if r['reference_trial']==slot]
 assert row['pair']==n and row['family']==stage and row['kernel']==z['kernel'] and row['qualified_top_sha256']==z['image']
 assert slot==z['stages'][stage]['slots'][n-1]and row['boxes']==(2 if stage=='chain-idle'else 1)
 return row
def execute(ticket):
 stage=ticket['stage'];n=ticket['n'];slot=ticket['slot'];row=select(stage,n,slot)
 with contextlib.ExitStack()as g:
  u,st=base['locked'](g)
  assert stage=='single-idle' and 1<=n<=5
  old,=[a for a in read(R/'language156/order.json')['runs']if a['reference_trial']==slot]
  if n==1:
   assert row['attempt']==2 and row['directory']==row['clock_exclusion_of']+'-a2' and row['clock_exclusion_of']==old['directory']
   assert all(row[k]==v for k,v in old.items() if k not in ('directory','registered','attempt'))
  else:assert old==row and row['attempt']==1
  assert sha(R/'audit161/exclusion.json')==st['language156']['single_evidence']
  ledger=st['language156']
  assert all(sha(k)==v['digest']for k,v in read(F/'manifest.json').items())
  assert sha(A)==sha(F/'order.json')==ledger['single_order_sha']and ledger['phase']in ('ready','reviewed')
  assert n==1+sum(r['stage']==stage for r in ledger['records'])
  t=B/row['directory'];assert not t.exists() and not (Path('/tmp')/('eos-'+t.name[3:])).exists()
  import socket,ssl
  with socket.create_connection(('api.deepseek.com',443),timeout=12) as sock:
   with ssl.create_default_context().wrap_socket(sock,server_hostname='api.deepseek.com')as tls:assert tls.version()
  donor=read(B/read(W/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
  cmd=[sys.executable,'-Bu',str(W/'postcompare_language_v161_clock.py'),str(n),'--attempt='+str(row['attempt']),'--design-'+stage,'--gate','--feedback','--reuse=/tmp/eos-'+donor['joint'][3:],'--combined','--cycles']
  assert u['priority'].inherited_slot()==os.getpid()
  run=dict(directory=t.name,started=stamp(),formal=True,load='idle',owner=os.getpid())
  put(F/(t.name+'.start.json'),run)
  ledger.update(phase='running',owner=os.getpid(),running=t.name,dispatch=ticket['id'])
  st.update(status='language156_running',current_trial=t.name,updated=stamp());u['atomic'](P/'state.json',st)
  with (F/(t.name+'.log')).open('x')as log:rc=u['monitor86'](cmd,log,t,F)
  rel=read(t/'exp_a/scene-release.json')if(t/'exp_a/scene-release.json').exists()else{}
  pid=read(t/'private-runtime.json').get('pid')if(t/'private-runtime.json').exists()else None
  clean=bool(rel.get('guest_released')and rel.get('scene_released')and not list(u['fm'].qemu_pids())and (not pid or not Path('/proc',str(pid)).exists()))
  result=read(t/'design-formal.json')if(t/'design-formal.json').exists()else{}
  end=dict(run,ended=stamp(),released=clean,submitted=result.get('submitted'),passed=bool(rc==0 and result.get('passed')),returncode=rc)
  if t.exists():put(t/'priority-verdict.json',end)
  put(F/(t.name+'.end.json'),end)
  ledger.update(phase='audit_pending' if clean else 'reconcile',running=None if clean else t.name,last=end)
  st.update(status='language156_'+ledger['phase'],current_trial=None if clean else t.name,updated=stamp());u['atomic'](P/'state.json',st)
  assert clean and end['passed']
  assert read(t/'https-mss.json')==read(B/'D2-formal-pilotdrop-v1-v152a-opt12-cycles-r1/https-mss.json')
  a=read(t/'formal-start.json');control=read(B/slot/'formal-start.json')
  assert all(a[k]==control[k] for k in ('resources','gate','load','layout','mechanisms','scene_key','delay_ms','seed','ablation'))
  assert a['kernel']==read(t/'kernel-transition.json')['observed']==z['kernel'] and read(t/'seed-storage.json')['top_sha256']==z['image']
  import bind_fixed_v92
  power=runpy.run_path(str(m['J']/'register.py'))['power110'](t)
  boot=bind_fixed_v92.boot(t);assert boot['verified']
  boxes=check(t,row);ids=[x for b in boxes for x in b['execution_ids']]
  assert not set(ids).intersection(x for h in ledger['records']for x in h['executions'])
  proof=t/'v156a-reviewed.json'
  put(proof,dict(stage=stage,passed=True,boxes=boxes,executions=ids,power=power,boot=boot,terminal=sha(t/'design-formal.json'),kernel=a['kernel'],seed=z['image']))
  ledger['records'].append(dict(stage=stage,index=n,directory=t.name,passed=True,boxes=boxes,executions=ids,review=str(proof),review_sha=sha(proof)))
  ledger.update(phase='reviewed');st.update(status='language156_reviewed',updated=stamp());u['atomic'](P/'state.json',st)
  ix,j,_=z['roots'][slot]['refs'][0]
  assert n==j
  put(R/'accepted'/('%s-%03d.json'%(stage,n)),dict(stage=stage,n=n,dispatch=ticket['id'],slot=slot,kernel=a['kernel'],seed=z['image'],released=True,verified=True,directory=t.name,proof=proof.name,digest=sha(proof),results=[[ix,j,True]],continue_safe=True))
def main(path):
 assert __debug__ and path.parent==R/'pending'
 ticket=read(path);owner=read(R/'owner.json')
 assert os.getppid()==owner['pid']and m['alive'](owner['pid'],owner['ticks'])
 p=R/'ready'/(ticket['stage']+'.json')
 assert ticket['id']==path.stem and ticket['spec']==sha(p) and all(sha(k)==v for k,v in read(p)['files'].items())
 execute(ticket)
if __name__=='__main__':
 os.umask(0o077)
 try:main(Path(sys.argv[1]))
 except BaseException as e:
  put(R/'dispatch'/('error-'+str(time.time_ns())+'.json'),dict(error=type(e).__name__,frames=[(Path(x.filename).name,x.lineno)for x in traceback.extract_tb(e.__traceback__)]));sys.exit(2)