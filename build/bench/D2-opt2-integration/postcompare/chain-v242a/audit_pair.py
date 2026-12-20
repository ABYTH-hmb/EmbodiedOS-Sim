import types,sys,os,json,hashlib,datetime,re
from pathlib import Path
B=Path('build/bench');W=B/'D2-opt2-integration';D=W/'postcompare/chain-v242a';S=Path('scripts/bench');Q=W/'ce-validation'
sys.path[:0]=[str(S),str(W),str(B/'D2-hwaccel-verification')]
def read(t):return json.loads(Path(t).read_text())
def dig(t):return hashlib.sha256(Path(t).read_bytes()).hexdigest()
def only(d,keys):return {k:d[k] for k in keys.split() if k in d}
def records(t):return [json.loads(l)for l in Path(t).read_text().splitlines() if l.strip()]
def job93(t):
 state=read(W/'postcompare/state.json')['chain238a']
 assert dig(W/'postcompare-chain-v242a.json')==state['order_sha']==dig(D/'registration.json')
 x,=[r for r in read(D/'registration.json')['runs'] if r['directory']==t.name]
 assert x['formal'] and x['directory'].startswith('D2-postcompare-chain-s4-v242a-') and x['protocol']=='postcompare-chain-v242a'
 assert all(x[k]==read(t/'measurement.json')[k] for k in ('group','revision','pair','controls','prompt_sha256','matched_s4','kind','profile','protocol','kernel','seed_image'))
 return x
def check93(work,j):
 return Path(work).resolve()==W.resolve() and j==job93(B/j['directory']) and read(B/j['directory']/'measurement.json')==read(B/j['directory']/'design-s4-chain.json')
def server93(storage):
  # Keep the original server lineage proof, then verify the exact two descendants.
  import runpy
  base=read(Q/'stream-pair-v120/joint/seal.json')
  assert server_parent(base)
  lang=read(Q/'nl-v172/joint/seal.json')
  actual=runpy.run_path(str(W/'postcompare/serial-v135/image177.py'))['verify'](W)
  assert lang['fixed_parent']==base['top_sha256'] and actual['fixed_parent']==lang['top_sha256']
  assert storage['top_sha256']==actual['top_sha256']
  for k in ('measurement_modules','stop_modules','modules'):
   for key in ('semantic-server','tool_load'):
    if key in actual[k]:assert storage[k][key]==actual[k][key]
  return True
def server_parent(storage):
 # v60 retained the transport settings but later manifests use before/after digests.
 q=Q/'stop-progress-pair-v60';v=read(q/'joint/seal.json')
 source=S/'stage_stop_progress_pair_v60.py'
 assert v['pair_builder']==dig(source) and 'fresh_model_connections=True,early_eof_retry=True' in source.read_text()
 srv=q/'server/bin/semantic-server'
 src=q/'server/semantic-server-src/internal/agent/kernel/factory.go'
 assert dig(src)=='a5e4f91d0f022fb418a330bfcdc49139013a3a009ab71a35804692917c5069e9'
 assert 'transport.DisableKeepAlives = true' in src.read_text() and 'D2_MODEL_PHASE' in src.read_text()
 proof=read(W/'postcompare/chain-v95a/rebuild.json')
 before=read(q/'server/semantic-server-src/overlay.json')['Replace']
 after=read(Q/'plan-scope-v95/server/semantic-server-src/overlay.json')['Replace']
 source=Path('platform/semantic/internal/agent/runtime/workflow_runtime.go').resolve()
 assert proof['before']==dig(source) and proof['after']==dig(after[str(source)])
 assert {k:w for k,w in after.items()if k!=str(source)}==before
 assert proof['rebuilt']==proof['unchanged_binary']==dig(srv)==v['stop_modules']['semantic-server']['after']==storage['measurement_modules']['semantic-server']['before']
 return dig(Q/'plan-scope-v95/server/bin/semantic-server')==proof['candidate']==storage['measurement_modules']['semantic-server']['after']==storage['stop_modules']['semantic-server']['after']
def module(name,edits=(),injected=None,base=None):
 path=base or S/(name+'.py')
 txt=path.read_text()
 for a,b in edits:
  assert a in txt,a
  txt=txt.replace(a,b)
 m=types.ModuleType(name+'_93')
 m.__file__=str(path.resolve())
 m.__dict__.update(globals())
 m.__dict__.update(__name__=name+'_93',__file__=str(path.resolve()))
 if injected:m.__dict__.update(injected)
 exec(compile(txt,str(path),'exec'),m.__dict__)
 return m
prefix=('D2-formal-design-chain-s4-','D2-postcompare-chain-s4-v242a-')
jaw93=module('audit_jaw_transport',[prefix])
trans93=module('audit_s4_box_transition',[prefix])
expiry93=module('audit_expiry_trial',[
 ('read(q/"jobs"/(root.name+".json"))','job93(root)'),
 ('from run_matched_s4_carry import check','check=check93'),
 ('read(q/"runs"/(root.name+".json"))','read(root/"priority-verdict.json")')])
model93=module('audit_model_phases',[prefix,
 ('from run_matched_s4_carry import check','check=check93'),
 ('json.loads((work / "ce-validation/jobs" / (trial.name + ".json")).read_text())','job93(trial)'),
 ('if not server["fresh_connections"]:', 'if not server93(storage):')])
milestones93=module('audit_design_s3_milestones',[('trial.name.startswith("D2-formal-")','trial.name.startswith("D2-postcompare-chain-s4-v242a-")')])
carry93=module('audit_carry_windows',[
 ('read(folder/"jobs"/(root.name+".json"))','job93(root)'),
 ('from run_matched_s4_carry import check','check=check93'),
 ('from audit_jaw_transport import audit as audit_jaw','audit_jaw=jaw93.audit'),
 ('"carry-replan-v1")','"carry-replan-v1","release-reader-v97","stream-pair-v120")'),
 ('    if save:\n','    summary["evidence"]=files\n    if save:\n')])
carry93.motion=expiry93;carry93.stages=milestones93;carry93.transport=model93;carry93.transition=trans93
timing93=module('audit_chain_timing',[('box-result.json','design-box.json'),('records(directory/"host-command-receipts.jsonl")','records(directory.parent/"host-command-receipts.jsonl")'),('box["box_in_chain"]','box["box"]')])
import audit_trajectory_clock, audit_lift_stream, audit_load_preflight, audit_grasp_stream
import stage_invariant_tsc_mc238 as tsc
import bind_fixed_v92
def jsonlines(p):return records(p)
wire_source=(W/'postcompare/s4-v92a-formal/review_one.py').read_text().splitlines()
wire='\n'.join(wire_source[279:340]).replace("read(t/'fixed-result.json')['executions']","read(t/'design-box.json')['execution_ids']").replace("(t/'physics.log')","(t.parent/'physics.log')").replace('gate-during-transport.json','gate-window.json').replace('scheduler-during-transport.json','scheduler-window.json')
# An initial frame pass is not a dispatch. Never credit a missing receipt.
assert wire.count("and g['runtime_ack']")==1
wire=wire.replace("and g['runtime_ack']", "and g.get('runtime_ack') is True, 'strict paired motion requires actual dispatch acknowledgement; check final geometry and hold'")
exec(compile(wire,'archived-wire-92.py','exec'))
def audit_box93(box):
 t=box.parent;rr=box/'transport/round-01'
 row=read(box/'design-box.json')
 a=read(box/'s4-box-audit.json')
 raw=read(rr/'result.json')['s3_live_ai']
 job=read(D/'registration.json')['runs'][row['pair']-1]
 assert all(row[k]==job[k]for k in ('pair','group','revision','kernel','prompt_sha256','seed_image','directory','protocol','load'))
 assert t.name==row['directory'] and row['box']==int(box.name[-2:])
 clk=audit_trajectory_clock.inspect(rr/'s3-trajectory.jsonl')
 phases=timing93.box_timing(box,dict(job,attempt=1))
 ids=row['execution_ids']
 traj=records(rr/'s3-trajectory.jsonl')
 seen=[s for s in traj if s.get('tote_observed') and s.get('tote_pos')]
 z0=seen[0]['tote_pos'][2];dual=[s for s in seen if s['left_contact'] and s['right_contact']]
 above=[s for s in dual if s['tote_pos'][2]-z0>=.08]
 clear=[s for s in seen if not s['left_contact'] and not s['right_contact'] and dual and s['t_ns']>dual[-1]['t_ns']]
 loc=locate92(box);pairs=pair_receipts(box)
 vision=read(box/'vision-window.json');gate=read(box/'gate-window.json');sched=read(box/'scheduler-window.json')
 bound=tsc.ratio_bounds(vision,gate)
 worker=read(box/'accel-window.json')
 obs=audit_load_preflight.audit(box)
 lifts=audit_lift_stream.audit(box)
 grasp=audit_grasp_stream.audit(read(box/'feedback-window.json'),read(box/'before.json')['generation'])
 jaws={task:jaw93.audit(box,task) for task in ('CloseUntilContact','SetOpening','Release','LiftHeldObject')}
 scopes=sorted(rr.glob('scope-check-*.json'))
 approv=read(rr/'s3-approved.json');first=read(rr/'first-ready-proposal.json')
 proof=read(rr/'approved-plan-scope.json') if (rr/'approved-plan-scope.json').is_file() else {}
 accepted=[r for r in obs['preflights'] if r['status']=='succeeded']
 grasps=[r for r in obs['observations'] if r['task']=='VerifyGrasp' and r['status']=='succeeded']
 checks=dict(workflow=row['terminal']==raw['status']=='completed' and len(ids)==len(set(ids))==4 and all(ids),
    physical=row['physical_success'] and bool(above and clear) and not seen[-1]['left_contact'] and not seen[-1]['right_contact'],
    lift_abs=abs(max(r['tote_pos'][2]for r in seen)-z0-row['max_lift_m'])<1e-6,
    same_clock=bound['consistent'] and not clk['requires_review'] and abs(phases['observed_workflow_end_s']-row['elapsed_s'])<.001,
    original=row['passed'] and a['verified'] and all(a['checks'].values()),
    live=raw['model']==approv['model']=='deepseek-flash' and row['live_plan_verified'] and row['model_calls']>0 and read(rr/'studio-user-input.json')['expected_sha256']==job['prompt_sha256'],
    approved=bool(scopes and read(scopes[-1])['model_matches'] and read(scopes[-1])['proposal']==approv['proposal']==raw['proposal_id'] and approv['workflow']==row['workflow']),
    plan=proof.get('classification')=='first_proposal_verified' and proof.get('first_payload_matched') and proof.get('task_resources_match') and proof.get('robot_tasks_assigned') and not first.get('crossed_entity_roles'),
    load_by_id=len(a['windows'])==4 and all(w['verified'] and w['execution']==i for w,i in zip(a['windows'],ids)),
    motion=bool(phases['linked_commands'] and phases['approved_ack_to_first_host_command_s']>=0),
    located=bool(loc and all(r['allowed'] and r['age_ms']<=1500 for r in loc)),
    paired=bool(pairs and all(r['verified'] for r in pairs) and any(r['allowed'] for r in pairs)),
    gate_limit=all(not r['allowed'] or 0<=r['age_upper_ns']<=1500000000 for r in gate),
    accel=bool(worker and all(r.get('terminal')==3 and r.get('reaped') for r in worker)),
    periods=bool(row['counts']['periods'] and row['checks']['scheduler']),
    lift_read=lifts['transport_verified'],both_hook=len(accepted)>=2 and all(r.get('safe_admission')and r['confirmed_ms']>=120 and r['confirmed_window'] and r['execution'] in ids for r in accepted),
    grasp=bool(grasps and all(r['confirmed_window'] and r['confirmed_ms']>=500 for r in grasps) and grasp['verified']),
    jaw=all(x['verified']for x in jaws.values()))
 return dict(directory=t.name,box=box.name,passed=all(checks.values()),checks=checks,details=only(row,'terminal submitted completed_prefix scene_ids generations elapsed_s model_calls tokens workflow execution_ids physical_success max_lift_m held_s settled_s final_xy_mm counts'),by600=bool(row['physical_success']and row['elapsed_s']<=600),timing=phases,
    observables=dict(contact=len(dual),dual_above_80mm=len(above),clear=len(clear),samples=len(seen),xyz=seen[-1]['tote_pos'],peak_mm=1000*(max(r['tote_pos'][2]for r in seen)-z0),confirmed_ms=[r['confirmed_ms'] for r in accepted],grasp_ms=[r['confirmed_ms']for r in grasps],minimum_plan_jobs=min((w.get('background_planning_jobs',0) for w in a['windows']),default=0)),
    audit=a,clock=clk,ratio=bound,locate=loc,paired=pairs,rejections=[only(r,'task boundary hold_confirmed age_upper_ns generation')for r in gate if not r['allowed']],jaws=jaws,load=obs,lift=lifts,grasp=grasp,scope_checks=len(scopes),plan=only(proof,'classification first_payload_matched model_eligible robot_tasks_assigned task_resources_match generation'),timely=bool(all(checks.values()) and row['elapsed_s']<=600))
def audit_pair93(trial,power):
 r=read(trial/'measurement.json')
 assert r==read(trial/'design-s4-chain.json')
 job=job93(trial)
 assert check93(W,job) and all(r[k]==v for k,v in job.items())
 verdict=read(trial/'priority-verdict.json')
 assert verdict==read(D/(trial.name+'.end.json')) and verdict['released']
 assert not (Path('/proc')/str(verdict['owner'])).exists()
 assert read(trial/'exp_a/scene-release.json')['scene_released']
 eg=records(Q/'reviews'/(trial.name+'-egress.jsonl'))
 assert eg[-1].get('sample_end_ns')
 boot=bind_fixed_v92.boot(trial)
 a=read(trial/'formal-start.json')
 q=read(trial/'qemu-identity.json')
 tsc.launch_identity(q)
 assert eg[0]['guest']==q['pid']==a['guest_pid'] and int(eg[0]['ticks'])==int(read(trial/'box-01/identity-before.json')['qemu_start'])
 assert q['seed_drive']['format']=='qcow2' and q['seed_drive']['snapshot']=='on'
 d=read(trial/'seed-storage.json')
 old=B/job['baseline']
 assert all(a[k]==read(old/'formal-start.json')[k] for k in ('model','gate','delay_ms','mechanisms','scene_key','layout','seed','ablation','start_mode','load','prompt_sha256'))
 assert read(old/'formal-start.json')['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
 assert a['resources']==job['resources']==dict(vcpu=2,mib=4096,acceleration='kvm',solver_wall_s=3)
 assert d['top_sha256']==job['seed_image']==dig(d['image']) and d['kernel']==a['kernel']==job['kernel']
 assert d['original_solver_sha256']==read(old/'seed-storage.json')['original_solver_sha256']
 assert read(trial/'runtime-clearance-version.json')==read(B/job['hardware_reference']/'runtime-clearance-version.json')
 assert read(trial/'https-mss.json')['bytes']==1200 and server93(d)
 clocks={k:(verdict[k+'_end']-verdict[k])/1e9 for k in ['wall','boot','mono']}
 def win_stamp(s):return datetime.datetime.fromisoformat(re.sub(r'(\.\d{6})\d(?=[+-]\d\d:\d\d$)',r'\1',s))
 power_time={k:win_stamp(power[k]).isoformat(timespec='microseconds') for k in ('started','checked')}
 assert abs(datetime.datetime.fromisoformat(power_time['started']).timestamp()-datetime.datetime.fromisoformat(verdict['started']).timestamp())<1
 assert datetime.datetime.fromisoformat(power_time['checked']).timestamp()>=datetime.datetime.fromisoformat(verdict['ended']).timestamp()
 boxes=[audit_box93(b) for b in sorted(trial.glob('box-??'))]
 all_data=carry93.combine(trial,False)
 raw=all_data['evidence']
 net=raw['transport']
 calls=sum(b['details']['model_calls'] for b in boxes)
 checks=dict(guest=boot['verified'],original=r['passed'] and verdict['passed'],windows=all_data['verified_with_load_trace'],loads=all(all(w['verified'] for w in b['audit']['windows']) for b in boxes),
    full=len(boxes)==2 and all(b['passed'] for b in boxes),no_sleep=power['count']==0,transport=bool(net['contiguous'] and net['fresh']==net['requests'] and net['header_200']>=calls and calls>0),no_injection=not raw['physical']['injected'],
    exclusive=all_data['unique_executions']==8 and len({b['details']['workflow'] for b in boxes})==2 and all_data['cross_box'])
 files=[p for p in trial.rglob('*') if p.is_file() and not p.is_symlink() and p.suffix in ('.json','.jsonl') and p.name!='v238a-reviewed.json']
 files.extend([D/(trial.name+'.usage.jsonl'),trial/'physics.log',Q/'reviews'/(trial.name+'-egress.jsonl')])
 return dict(directory=trial.name,pair=job['pair'],submitted=r['submitted'],physical=r['physical_successes'],prefix=r['consecutive_subgoals'],original_pass=r['passed'],passed=all(checks.values()),checks=checks,clock=clocks,power=power,virtualization=q,boot=boot,receipt=verdict,counts=r.get('kernel_counts'),foreground=r.get('foreground'),background=r.get('background'),
             model=only(net,'header_200 requests fresh retries transport_errors'),egress=dict(samples=len(eg)-2,first=eg[0],last=eg[-1]),boxes=boxes,joined=all_data,sha256={str(p):dig(p) for p in sorted(files)})
