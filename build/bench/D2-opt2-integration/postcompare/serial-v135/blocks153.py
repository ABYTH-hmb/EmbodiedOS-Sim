from pathlib import Path
import os,sys,runpy,traceback,time,contextlib
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';F=R/'blocks';Q=W/'ce-validation';S=Path('scripts/bench')
base=runpy.run_path(str(R/'pair.py'));m=base['m'];read=m['read'];sha=m['sha'];put=m['put'];z=m['load']();stamp=m['now']
blocks=read(F/'serial-v136e-block-order.json')['runs'];entries=read(F/'serial-v136e-f4-order.json')['runs'];job=read(F/'supplement.json')
kinds={'GetRobotState':'state','CaptureRGBD':'capture','LocateObject':'locate','PlanRoute':'route','GenerateCandidates':'candidates'}
stages=['ambiguity','abilities-s4']
def install():
 inv=read(F/'manifest.json')
 inv[str(W/'serial_v136e_supplement.py')]=dict(path=str(F/'serial_v136e_supplement.py'),digest=job['clock_sha'])
 return inv
def activate(first):
 for path,v in install().items():
  p=Path(path);assert sha(v['path'])==v['digest']
  assert not p.is_symlink()
  if first and not p.exists():
   with p.open('xb')as f:f.write(Path(v['path']).read_bytes())
  assert sha(p)==v['digest']
def select(stage,n):
 slot=z['stages'][stage]['slots'][n-1]
 if stage=='ambiguity':
  e=entries[n-1];assert e['group_round']==n and e['directory']==slot.replace('-opt12-','-v136e-opt12-')
  b,=[r for r in blocks if r['parent']==e['parent']];assert not b['formal']
  return slot,b,e
 if n==5:
  assert slot==job['reference_trial']
  return slot,None,job
 b,=[r for r in blocks if r['original_directory']==slot];assert b['formal']
 return slot,b,b
def blockcheck(b,archived=False):
 kind=kinds[b['ability']];t=B/b['original_parent'if archived else'parent'];d=B/b['original_directory'if archived else'directory']
 u=t/(kind+'-only-result.json');x=read(u);f=d/(kind+'-block.json');h=read(f)
 assert x['passed'] and x['submitted'] and not x.get('error') and x['block_directory']==d.name
 assert h['formal']==b['formal'] and h['ability']==b['ability'] and h['group']==b['group']=='Opt1+Opt2'
 assert all(h[k]for k in ('passed','stable_physical_trace','api_verified','queue_balanced','drained','browser_closed'))
 assert h['common_block_overlap']['verified']and h['host_motion']==0 and h['max_base_displacement_mm']<=1 and h['background_jobs']>0
 assert x['calls']==len(h['calls'])==len(h['call_pressure_windows'])==b['calls']
 rows=[]
 for n,(r,w)in enumerate(zip(h['calls'],h['call_pressure_windows']),1):
  sub=d/('submission-%02d.json'%n);raw=d/('call-%02d.json'%n);s=read(sub);c=read(raw)
  assert r['index']==s['index']==n and s['scene']==h['scene']and s['generation']==h['generation']
  assert r['status']==c['response']['status']=='succeeded' and w['verified'] and w['invocation']==r['invocation']==c['response']['debug_id']
  assert r['framework_task']and r['invocation']and r['begin_ns']<r['end_ns']and r['latency_s']>=0
  rows.append(dict(ordinal=n,case=h['ability'],invocation=r['invocation'],framework=r['framework_task'],elapsed_s=r['latency_s'],passed=True,submission=sha(sub),terminal=sha(raw)))
 assert len({r['invocation']for r in rows})==len(rows)
 return dict(source=str(f),digest=sha(f),parent_verdict=sha(u),generation=h['generation'],scene=h['scene'],rows=rows)
def f4check(e,archived=False):
 d=B/e['directory'];f=d/'f4-formal-terminal.json';q=read(f)
 assert all(q[k]==e[k]for k in ('parent','directory','group','group_round','order','formal'))and q['group']=='Opt1+Opt2'and q['formal']
 if not archived:
  assert q['kernel']==z['kernel']and read(d/'registration.json')==e
  assert q in read(B/e['parent']/'f4-ledger.json')['formal_cells'][0]['trials']
 out=dict(ordinal=q['group_round'],submitted=q['submitted'],terminal=sha(f),generation=q.get('generation'),scene=q['scene'],passed=False)
 if not q['passed']:return out
 assert q['submitted'] and list(q['conditions'])==e['order']
 c=q['conditions'];i=c['invalid'];a=c['ambiguous']
 for k,v in c.items():
  assert v['generation']==q['generation']and v['passed'] and v['submitted'] and not v['new_execution_ids']and not v['host_commands']
  path=d/k/'result.json';raw=read(path)
  assert raw['passed']and raw['submitted']and raw['generation']==q['generation']and raw['scene']==q['scene'] and not raw['host_commands']
  out[k]=sha(path)
 assert i['validation']['typed_field_rejection']and not i['calls'] and a['calls']>0
 h=read(d/'ambiguous/result.json')
 assert h['trace_aligned']and not h['new_robot_execution_ids']and h['clarification_questions']
 out.update(passed=True,calls=a['calls'],questions=len(h['clarification_questions']),elapsed_s=sum(x['elapsed_s']for x in c.values()))
 return out
def audit_supp(archived=False):
 sys.path[:0]=[str(S.resolve()),str(W.resolve())]
 import run_s4_matched_supplement as supp
 slot=job['reference_trial'];spec=read(Q/'jobs'/(slot+'.json'))if archived else job
 t=B/spec['directory']
 hist=supp.historical(W.resolve(),(Q/'reviews'/supp.PROTOCOL).resolve())
 report,rows=supp.replay(W.resolve(),t.resolve(),spec,hist)
 assert len(rows)==len({r['invocation']for r in rows})==90 and report['clean_clock']
 index={(r['case'],r['group_round']):r for r in rows};cases={r['index']:r['case']for r in z['cells']}
 assert len(index)==90
 out=[]
 for i,n,_ in z['roots'][slot]['refs']:
  r=index[cases[i],n];assert r['framework_task']and r['submitted']and r['api_status']=='succeeded'
  out.append(dict(index=i,ordinal=n,case=r['case'],invocation=r['invocation'],framework=r['framework_task'],passed=r['passed'],elapsed_s=r['elapsed_s'],terminal=sha(t/r['terminal_file']),submission=sha(t/r['submission_file']),functional=r['functional_verified'],pressure=r['all_four_sampled_inside'],block=r['block_verified']))
 return dict(report=report,rows=out)
def command(b):
 if b:
  kind=kinds[b['ability']];name=b['parent'];flags=['--s4-'+kind+'-block']
  if b['formal']:flags.append('--formal-s4-'+kind)
  if name.endswith('-a2'):flags.append('--attempt=2')
  clock=W/'serial_v136e_clock.py'
 else:
  name=job['directory'];flags=['--measure=arm','--formal-s4-supplement'];clock=W/'serial_v136e_supplement.py'
 donor=read(B/read(W/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
 return name,[sys.executable,'-Bu',str(clock),'1',*flags,'--gate','--feedback','--reuse=/tmp/eos-'+donor['joint'][3:],'--combined','--cycles']
def runparent(u,state,ledger,ticket,b,e):
 name,cmd=command(b);t=B/name;guest=Path('/tmp')/('eos-'+name[3:]);siblings=[v for v in entries if v['parent']==name]
 assert not t.exists() and not guest.exists() and not(B/e['directory']).exists()
 if b:
  assert not (B/b['directory']).exists()and all(not(B/v['directory']).exists()for v in siblings)
  if siblings:assert siblings[0]==e
 else:put(Q/'jobs'/(job['directory']+'.json'),job)
 ledger.update(phase='running',owner=os.getpid(),running=name,dispatch=ticket['id'])
 state.update(status='blocks136_running',updated=stamp(),current_trial=name);u['atomic'](P/'state.json',state)
 start=stamp()
 with (F/(name+'.log')).open('x')as log:rc=u['monitor86'](cmd,log,t,F)
 rel=read(t/'exp_a/scene-release.json')if(t/'exp_a/scene-release.json').exists()else{}
 pid=read(t/'private-runtime.json').get('pid')if(t/'private-runtime.json').exists()else None
 clean=bool(rel.get('guest_released')and rel.get('scene_released')and not list(u['fm'].qemu_pids())and(not pid or not Path('/proc',str(pid)).exists()))
 end=dict(directory=name,started=start,ended=stamp(),returncode=rc,released=clean)
 put(F/(name+'.end.json'),end)
 if t.is_dir():put(t/'priority-verdict.json',end)
 ledger.update(phase='audit_pending'if clean else'reconcile',running=None if clean else name,last=end)
 state.update(status='blocks136_'+ledger['phase'],updated=stamp(),current_trial=None if clean else name);u['atomic'](P/'state.json',state)
 assert clean and rc==0 and sha(guest/'starryos.elf')==z['kernel']
 import bind_fixed_v92
 boot=bind_fixed_v92.boot(t);power=runpy.run_path(str(m['J']/'register.py'))['power110'](t)
 start=read(t/'formal-start.json');image=read(t/'seed-storage.json')['top_sha256']
 assert start['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)and start['load']=='S4'
 assert start['kernel']==read(t/'kernel-transition.json')['observed']==z['kernel']and image==(z['image']if b else job['seed_image'])
 assert boot['verified']and not power['count']and start['formal']==(b or job)['formal']
 data=blockcheck(b)if b else audit_supp()
 if b:assert start['ability']==b['ability']
 proof=t/'parent-v136e.json'
 put(proof,dict(parent=name,boot=boot,kernel=z['kernel'],image=image,release=sha(t/'exp_a/scene-release.json'),power=power,verdict=end,data=data))
 ledger['parents'][name]=sha(proof)
 state.update(updated=stamp());u['atomic'](P/'state.json',state)
def execute(ticket):
 stage=ticket['stage'];n=ticket['n'];slot,b,e=select(stage,n);name=command(b)[0]
 assert slot==ticket['slot']
 with contextlib.ExitStack()as g:
  u,state=base['locked'](g);ledger=state.setdefault('blocks136',dict(records=[],phase='ready',parents={}))
  assert sum(x['stage']==stage for x in ledger['records'])==n-1 and ledger['phase']in ('ready','reviewed')
  activate(not ledger['parents'])
  if name not in ledger['parents']:runparent(u,state,ledger,ticket,b,e)
  else:assert stage=='ambiguity'and entries[n-2]['parent']==name and n>1
  p=B/name/'parent-v136e.json';assert sha(p)==ledger['parents'][name]
  parent=read(p);data=parent['data'];refs=z['roots'][slot]['refs'];assert parent['verdict']['released']and not state['current_trial']
  if stage=='ambiguity':
   row=f4check(e);siblings=[v for v in entries if v['parent']==name]
   assert row['generation']==data['generation']+siblings.index(e)+1 and row['scene']==data['scene']
   rows=[row]
  else:rows=data['rows']
  assert len(rows)==len(refs)
  results=[]
  for (i,j,_),row in zip(refs,rows):
   assert row['ordinal']==j and row.get('index',i)==i
   results.append([i,j,row['passed']])
  ids=[r['invocation']for r in rows if 'invocation'in r];assert not set(ids).intersection(x for rr in ledger['records']for x in rr['invocations'])
  assert sha(W/'formal-matrix.json')==z['matrix']
  d=B/e['directory'];proof=d/'v136e-reviewed.json'
  put(proof,dict(directory=d.name,slot=slot,parent=name,parent_proof=sha(p),rows=rows,kernel=z['kernel'],actual_image=parent['image'],passed=all(r[2]for r in results)))
  ledger['records'].append(dict(stage=stage,n=n,slot=slot,directory=d.name,invocations=ids,digest=sha(proof),results=results))
  safe=all(r[2]for r in results)
  ledger['phase']='reviewed'if safe else'failed_retained'
  state.update(status='blocks136_'+ledger['phase'],updated=stamp());u['atomic'](P/'state.json',state)
  put(R/'accepted'/('%s-%03d.json'%(stage,n)),dict(stage=stage,n=n,slot=slot,dispatch=ticket['id'],directory=d.name,seed=z['image'],seed_role='carry_reference_only'if not b else'actual',actual_image=parent['image'],kernel=z['kernel'],verified=True,released=True,proof=proof.name,digest=sha(proof),results=results,continue_safe=safe))
def main(path):
 assert __debug__ and path.parent==R/'pending'
 ticket=read(path);owner=read(R/'owner.json');stage=ticket['stage'];assert stage in stages
 assert os.getppid()==owner['pid']and m['alive'](owner['pid'],owner['ticks'])
 p=R/'ready'/(stage+'.json');assert ticket['id']==path.stem and ticket['spec']==sha(p)and all(sha(k)==v for k,v in read(p)['files'].items())
 execute(ticket)
if __name__=='__main__':
 os.umask(0o077)
 try:main(Path(sys.argv[1]))
 except BaseException as e:
  put(R/'dispatch'/('error-'+str(time.time_ns())+'.json'),dict(error=type(e).__name__,frames=[(Path(x.filename).name,x.lineno)for x in traceback.extract_tb(e.__traceback__)]));sys.exit(2)