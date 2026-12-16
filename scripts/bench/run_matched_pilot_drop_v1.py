"""Formal F2. Each registered fault belongs to one live grasp. No retries."""
from pathlib import Path
from contextlib import ExitStack
import sys, os, fcntl, hashlib, subprocess, json, socket
from run_formal_motion import WORK as W, BENCH as B, Q, full_lock, qemu_pids, replace, read, persist, stamp, sha
from run_formal_vision_fresh import D
from match_cohort_rounds import checks
from summarize_formal_matrix import summarize
from audit_trajectory_clock import inspect
from native_design_prompt_idle import box_result
from formal_design_s3_idle import approval_audit, motion_audit, same_guest, complete_executions

H=B/'D2-hwaccel-verification'
sys.path[:0]=[str(W),str(H)]
OUT=Q/'reviews/matched-pilot-drop-v1'
STATE=W/'matched-pilot-drop-state.json'
ORDER=W/'matched-pilot-drop-order-v1.json'
MATRIX=W/'formal-matrix.json'
CASE='F2 运行中断线重连'
BASE=Q/'reviews/matched-loaded-stop-v11'
PROTOCOL='matched-pilot-drop-v1'
DONORS=['D2-qual-pilotdrop-opt2-feedback-r2','D2-qual-pilotdrop-opt12-cycles-r1']

def select(matrix,group):
    cell,=[v for v in matrix['formal_cells']if v['experiment']=='F' and v['case']==CASE and v['group']==group]
    assert cell['target']==10 and cell['load']=='idle' and cell['scenario']=='S5'
    return cell

def paths(row):
    name=row['directory']
    return B/name,Q/'jobs'/(name+'.json'),Q/'runs'/(name+'.json'),OUT/('after-%02d.json'%row['index'])

def lines(path):
    return [json.loads(l) for l in path.read_text().splitlines()if l.strip()]

def verify(row,root):
    from checkpoint_map import verify_checkpoint_trace
    from audit_load_preflight import audit as loads
    from audit_lift_stream import audit as lifts
    from pilot_drop_v1_jaw import audit as jaw
    m=read(root/'measurement.json')
    assert all(m[k]==v for k,v in row.items())
    assert m['passed'] and m['injected'] and all(m['checks'].values()) and all(m['jaws'].values())
    start=read(root/'formal-start.json')
    assert start['formal']==row['formal'] and start['experiment']=='F2' and start['scenario']=='S5' and start['load']=='idle'
    assert start['model']=='deepseek-flash' and start['seed']==7 and start['gate']=='kernel' and start['delay_ms']==start['ablation']==0
    assert start['kernel']==row['kernel'] and start['resources']==row['resources']
    scene=start['scene']
    assert read(root/'seed-storage.json')['top_sha256']==row['seed_image']
    assert read(root/'https-mss.json')['source']==row['https_mss_source_sha256'] and read(root/'https-mss.json')['bytes']==1200
    release=read(root/'exp_a/scene-release.json')
    assert release['guest_released'] and release['scene_released'] and release['retired_scene']==scene
    relay=read(root/'relay-start.json')
    assert relay['loopback'] and relay['port']==row['relay'] and relay['direct']!=relay['port']
    if row['formal']:
        power=read(root/'host-power.json')
        assert power['verified'] and power['uninterrupted'] and not power['events']
    box=root/'box-01'
    result=read(box/('design-box.json' if row['formal'] else 'design-qualification.json'))
    rr=box/'transport/round-01'
    raw=read(rr/'result.json')['s3_live_ai']
    assert raw['model']==start['model'] and raw['initial_user_message']['verified']
    assert hashlib.sha256(raw['prompt'].encode()).hexdigest()==row['prompt_sha256']
    assert result['submitted'] and result['passed'] and result['live_plan_verified'] and result['model_calls']>0
    assert result['mechanisms_verified'] and all(result['checks'].values()) and result['physical_success']
    assert complete_executions([result],1) and approval_audit(box,result)
    assert result['execution_ids']==m['executions'] and result['steps']==['completed']*4
    assert result['terminal']==raw['status']=='completed' and m['workflow']==raw['workflow_id']==result['workflow']
    assert same_guest(read(box/'identity-before.json'),read(box/'identity-after.json'))
    audited=box_result(box)
    for k in ('terminal','execution_ids','physical_success','terminal_distance_to_slot_mm','held_s','settled_s','max_lift_m','scene_ids','generations','workflow'):
        assert result[k]==audited[k]
    assert result['held_s']>=1 and result['settled_s']>=1 and result['max_lift_m']>=.08 and result['terminal_distance_to_slot_mm']<=5
    motion=motion_audit(root,box,result)
    assert motion==read(box/'motion-check.json') and motion['verified']
    path=rr/'s3-trajectory.jsonl'
    clock=inspect(path)
    assert clock==read(box/'clock-audit.json') and not clock['requires_review'] and not clock['clock_anomalies'] and clock['rate_in_range']
    samples=lines(path)
    gen=read(box/'before.json')['generation']
    assert gen==read(box/'before-reset.json')['generation']+1 and result['generations']==[gen] and result['scene_ids']==[scene]
    assert all(v['generation']==gen and v['instance_id']==scene for v in samples)
    assert not samples[-1]['left_contact'] and not samples[-1]['right_contact']
    assert all(jaw(box,k)['verified']for k in ('SetOpening','CloseUntilContact','LiftHeldObject','Release'))
    assert lifts(box)['transport_verified']
    pre=loads(box)
    assert pre['preflights'] and all(v['safe_admission']and v['state_window']and v['confirmed_window'] for v in pre['preflights'])
    obs=pre['observations']
    assert sum(v['readings']for v in obs)==m['cycles']>0
    assert sum(v['matched_jobs']for v in obs)==m['jobs']==m['cycles']*int(row['group']=='Opt1+Opt2')
    stable=[v['state_span_ms']for v in obs if v['task']=='VerifyGrasp']
    assert stable and min(stable)>=500
    assert all(v['budget_s']==3 for v in read(box/'ik-stop-window.json'))
    trace=read(root/'pilot-reconnect.json')
    orig=m['executions'][1]
    assert trace['execution_id']==orig and trace['before_status']=='running' and trace['disconnected'] and trace['reconnected']
    assert trace['same_execution_completed'] and trace['terminal_verified'] and trace['final_status']=='completed'
    assert trace['execution_rows']==[orig] and trace['duplicate_violations']==0 and trace['workflow_id']==m['workflow']
    assert trace['generation']==gen==trace['physics_generation'] and trace['scene_instance_id']==scene
    assert trace['previous_connection']+1==trace['next_connection']==trace['final_connection']
    for file in ('disconnect-intent','disconnected','reconnected','grasp-observation'):
        view=read(root/(file+'.json'))
        assert view['execution_id']==orig and view['request_digest']==trace['request_digest'] and view['workflow_id']==m['workflow']
    assert read(root/'execution-rows-after.json')==dict(ids=[orig],violations=0)
    proof=dict(trace)
    verify_checkpoint_trace(proof,path)
    assert proof['map_revision_advanced'] and proof['grasp_checkpoint_correlated'] and proof['lifted_dual_contact_at_checkpoint']
    assert proof['map_tote_within_5mm'] and proof['checkpoint_xyz_errors_mm']==trace['checkpoint_xyz_errors_mm']
    events=read(box/'offline-events-window.json')
    check=read(root/'offline-event-check.json')
    assert check['unique'] and check['count']==len(events)
    actions=lines(box/'ability-invocations.jsonl')
    refs=[(r['execution'],r['invocation_id'],r['action_id'],r['event'])for r in actions]
    assert all(e['execution']==orig and e['written']and refs.count((orig,e['invocation'],e['action'],e['event']))==1 for e in events)
    pre=read(box/'before.json')['counters']
    post=read(box/'after.json')
    delta={k:post[k]-pre[k] for k in ('jobs_completed','jobs_over_budget','accel_worker_grants','accel_worker_finishes','buffer_imported_objects','vision_frame_accepts','vision_frame_rejects')}
    assert delta['accel_worker_grants']==delta['accel_worker_finishes']>=4 and delta['buffer_imported_objects']>0 and delta['vision_frame_accepts']>0
    joint=row['group']=='Opt1+Opt2'
    assert joint==('periodic-control-accounting'in start['mechanisms'])==('ability-scheduler'in start['mechanisms'])
    assert joint==(delta['jobs_completed']>0)==(m['measurements']['periods']>0)
    return dict(grasp=orig,workflow=m['workflow'],executions=m['executions'],scene=scene,generation=gen,reconnect_s=trace['reconnect_s'],
        duplicate_violations=trace['duplicate_violations'],map_error_mm=max(proof['checkpoint_xyz_errors_mm']),offline_count=len(events),
        final_xy_mm=result['terminal_distance_to_slot_mm'],max_lift_m=result['max_lift_m'],held_s=result['held_s'],released_s=result['settled_s'],
        duration_s=result['elapsed_s'],model_calls=result['model_calls'],clock=clock,counters=delta,workers=m['measurements']['workers'],
        periods=m['measurements']['periods'],cycles=m['cycles'],jobs=m['jobs'],checks=m['checks'],command_count=motion['count'])

def parent(i):
    side=('independent','joint')[i]
    name=DONORS[i]
    job=read(Q/'jobs'/(name+'.json'))
    assert read(Q/'runs'/(name+'.json'))['passed'] and job['revision']=='pilot-drop-v2' and job['kind']=='pilotdrop' and not job['formal']
    assert job['design']=='F' and job['experiment']=='F2' and job['boxes']==1 and not job['test_delay_ms'] and job['input_condition']=='design-verbatim'
    assert job['controls']==['running_grasp_disconnect'] and job['load']=='idle'
    assert job['prompt_sha256']==hashlib.sha256(read(W/'s3-prompt-provenance.json')['design'].encode()).hexdigest()
    assert job['https_mss']==1200 and job['https_mss_source_sha256']==sha(D/'qemu_https_mss.c')
    assert job['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
    seed=read(Q/job['revision']/side/'seal.json')
    assert seed['verified'] and seed['measurement_revision']==job['revision'] and seed['top_sha256']==job['seed_image']==sha(Path(seed['image']))
    assert (seed['kernel'],seed['pilot_drop']['relay'],seed['runtime_patch_sha'])==(job['kernel'],job['relay'],job['runtime_patch_sha'])
    pair=read(B/read(W/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
    assert pair['matched'] and pair[side]==seed['donor_trial'] and (Path('/tmp')/('eos-'+pair[side][3:])).is_dir()
    return job,side,verify(job,B/name)

def register():
    assert not ORDER.exists() and not STATE.exists() and not list(qemu_pids())
    prior=read(BASE/'completed.json')
    assert prior['matrix']==sha(MATRIX) and prior['rounds']==20 and prior['supplement']==sha(BASE/'sleep-08/registration.json')
    assert prior['order']==sha(W/'matched-loaded-stop-order-v11.json')
    assert read(W/'matched-loaded-stop-state.json')==read(BASE/'after-20.json')
    assert read(W/'formal-coverage-audit.json')['matrix_sha256']==sha(MATRIX)
    base=read(MATRIX)
    checks(W,base)
    assert summarize(W)['matrix_sha256']==sha(MATRIX)
    assert sum(v['missing'] for v in base['formal_cells'])==20
    quals=[parent(i)for i in (0,1)]
    assert all(select(base,job['group'])['missing']==10 for job,side,ev in quals)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',quals[0][0]['relay']))
    files=[Path(__file__).resolve(),BASE/'completed.json',W/'scheduler_receipts.py',W/'run_camera_clock.py',
        W/'prepare_formal_live.py',W/'s3-prompt-provenance.json',H/'chain.py',H/'pilot_fault_relay.py',H/'reconnect_workflow.py',
        H/'pair_identity.py',H/'checkpoint_map.py',H/'release.py',D/'qemu_https_mss.c']
    files.extend(W/('pilot_drop_v1_'+s+'.py')for s in ['clock','prepare','native','jaw','entry','release'])
    files.extend(D/(s+'.py')for s in ['stage_pilot_drop','stage_pilot_reports','native_pilot_drop','native_measurement','native_design_prompt_idle',
        'formal_design_s3_idle','common','native_s4_live','read_chain_box','plan_scope_evidence','measurement_kernel','release_native_trial',
        'audit_load_preflight','audit_lift_stream','audit_jaw_transport','audit_trajectory_clock','studio_host_power','match_cohort_rounds','summarize_formal_matrix'])
    files.extend(Q/'pilot-drop-v2'/side/'seal.json' for side in ('independent','joint'))
    hashes={str(p):sha(p)for p in files}
    created=stamp()
    def make(i,n,idx):
        job,side,ev=quals[i]
        name='D2-formal-pilotdrop-v1-'+('opt2-feedback','opt12-cycles')[i]+'-r'+str(n)
        row=dict(job,directory=name,formal=True,index=idx,group_round=n,registered=created,prior=job['directory'],
            side=side,protocol=PROTOCOL,profile='matched-cohort-v1',case=CASE,variant='standard',attempt=1,
            clock=str(W/'pilot_drop_v1_clock.py'),baseline=sha(MATRIX),source_sha256=hashes)
        assert not any(p.exists()for p in (*paths(row),Path('/tmp')/('eos-'+name[3:]),paths(row)[2].with_suffix('.log')))
        return row
    runs=[make(i,n,2*n-1+j)for n in range(1,11)for j,i in enumerate((0,1)if n%2 else (1,0))]
    assert len({v['directory']for v in runs})==20
    persist(OUT/'initial-matrix.json',base)
    for i,(job,side,ev)in enumerate(quals,1):
        root=B/job['directory']
        persist(OUT/('qualification-%02d.json'%i),dict(original_directory=root.name,evidence=ev,
            measurement=sha(root/'measurement.json'),reconnect=sha(root/'pilot-reconnect.json'),release=sha(root/'exp_a/scene-release.json')))
    persist(ORDER,dict(created=created,baseline=sha(MATRIX),profile='matched-cohort-v1',runs=runs,prior_qualification=DONORS))
    persist(OUT/'registration.json',dict(created=created,order=sha(ORDER),formal=20,prior_qualification=2))
    print('Registered',sha(ORDER),[(q[0]['group'],q[2]['reconnect_s'],q[2]['final_xy_mm'])for q in quals],flush=True)

def execute(row):
    trial,job,receipt,mark=paths(row)
    nm=trial.name
    log=receipt.with_suffix('.log')
    guest=Path('/tmp')/('eos-'+nm[3:])
    assert not any(p.exists() for p in (*paths(row),log,guest))
    assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
    side=row['side']
    pair=read(B/read(W/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
    donor=Path('/tmp')/('eos-'+pair[side][3:])
    seed=read(Q/row['revision']/side/'seal.json')
    assert pair['matched'] and donor.is_dir() and seed['donor_trial']==pair[side]
    assert seed['verified'] and not seed['navigation'] and seed['kernel']==row['kernel'] and seed['top_sha256']==row['seed_image']
    assert seed['measurement_revision']==row['revision'] and seed['pilot_drop']['relay']==row['relay']
    assert (row['solver_seconds'],row['vcpu'],row['mib'])==(3,1,4096)
    persist(job,row)
    cmd=[sys.executable,'-Bu',row['clock'],str(row['group_round']),'--measure=pilotdrop',
         '--gate','--feedback','--reuse='+str(donor)]
    assert row['formal'] and row['experiment']=='F2'
    if side=='joint':
        cmd+=['--combined','--cycles']
    run=dict(directory=nm,index=row['index'],group_round=row['group_round'],phase='running',formal=row['formal'],
             group=row['group'],load=row['load'],design='F',started=stamp(),pid=os.getpid())
    replace(STATE,run)
    with log.open('x') as out:
        proc=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT)
        run.update(runner_pid=proc.pid)
        replace(STATE,run)
        rc=proc.wait()
    run.update(phase='needs_audit' if rc==0 else 'needs_review',ended=stamp(),returncode=rc)
    persist(receipt,run)
    replace(STATE,run)



def review(row):
    root,job,receipt,marker=paths(row)
    run=read(receipt)
    assert read(job)==row and read(STATE)==run and run['directory']==root.name and run['formal'] and not list(qemu_pids())
    assert all(sha(Path(p))==v for p,v in row['source_sha256'].items())
    assert not marker.exists() and not (root/'result.json').exists()
    release=read(root/'exp_a/scene-release.json')
    assert release['guest_released'] and release['scene_released']
    measurement=read(root/'measurement.json')
    assert not measurement.get('error') and measurement['directory']==root.name
    assert run['returncode']==0 and measurement['passed'], 'Review failure and injected state before any further scheduling'
    evidence=verify(row,root)
    rr=root/'box-01/transport/round-01'
    files=[p for p in (root/'box-01').iterdir() if p.is_file()]
    files.extend([rr/'s3-trajectory.jsonl',rr/'result.json',rr/'s3-approved.json',root/'exp_a/scene-release.json'])
    files.extend(root/k for k in ('measurement.json','formal-start.json','host-power.json','host-command-receipts.jsonl','pilot-reconnect.json',
          'disconnect-intent.json','disconnected.json','reconnected.json','execution-rows-after.json','offline-event-check.json','grasp-observation.json','relay-start.json'))
    hashes={str(p.relative_to(root)):sha(p)for p in files}
    mat=read(MATRIX)
    cell=select(mat,row['group'])
    assert cell['attempted']==row['group_round']-1 and cell['missing']>0
    assert all(not set(x['executions']).intersection(evidence['executions']) and x['workflow']!=evidence['workflow']
        for col in mat['formal_cells']if col['case']==CASE for x in col['trials'])
    proof=OUT/(root.name+'-reviewed.json')
    persist(proof,dict(files=hashes,evidence=evidence,terminal=sha(receipt),job=sha(job)))
    result=dict(measurement,**evidence)
    result.update(started=run['started'],ended=run['ended'],review=sha(proof))
    persist(root/'result.json',result)
    cell['trials'].append(result)
    cell['attempted']+=1
    cell['passed']+=1
    cell['missing']-=1
    mat['updated']=run['ended']
    checks(W,mat)
    replace(MATRIX,mat)
    summary=summarize(W)
    assert summary['matrix_sha256']==sha(MATRIX)
    replace(W/'formal-coverage-audit.json',summary)
    record=dict(run,phase='verified',passed=True,review=sha(proof),receipt=sha(receipt),result=sha(root/'result.json'),
        matrix=sha(MATRIX),injected=True,grasp=result['grasp'],workflow=result['workflow'],reconnect_s=result['reconnect_s'],
        final_xy_mm=result['final_xy_mm'],map_error_mm=result['map_error_mm'],duplicate_violations=0,checks=result['checks'])
    persist(marker,record)
    replace(STATE,record)
    print('archived',root.name,record['passed'],record['reconnect_s'],record['map_error_mm'],record['final_xy_mm'],flush=True)
    return record

def archived(row,mat):
    root,job,receipt,marker=paths(row)
    ann=read(marker)
    assert read(job)==row and ann['phase']=='verified' and ann['directory']==root.name and ann['formal']
    assert ann['receipt']==sha(receipt) and ann['result']==sha(root/'result.json')
    r=read(root/'result.json')
    assert r==select(mat,row['group'])['trials'][row['group_round']-1]
    proof=OUT/(root.name+'-reviewed.json')
    assert ann['review']==r['review']==sha(proof)
    assert all(sha(root/p)==h for p,h in read(proof)['files'].items())
    assert ann['passed'] and ann['injected'] and r['passed']
    return ann

def main():
    assert __debug__
    os.umask(0o077)
    OUT.mkdir(exist_ok=True,parents=True)
    with (W/'pilot-drop-section.lock').open('a')as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if sys.argv[1:]==['--register']:
            with ExitStack()as lock:
                full_lock(lock)
                register()
            return
        assert len(sys.argv)==1 and not (OUT/'completed.json').exists()
        seal=sha(ORDER)
        assert seal==read(OUT/'registration.json')['order']
        series=read(ORDER)
        assert len(series['runs'])==20 and series['prior_qualification']==DONORS
        previous=series['baseline']
        last=None
        for i,row in enumerate(series['runs'],1):
            assert row['index']==i and row['formal'] and sha(ORDER)==seal
            root,job,receipt,marker=paths(row)
            if marker.exists():
                last=archived(row,read(MATRIX))
            else:
                with ExitStack()as lock:
                    full_lock(lock)
                    assert sha(MATRIX)==previous and not list(qemu_pids())
                    assert (not STATE.exists() if last is None else read(STATE)==last)
                    assert not any(p.exists()for p in paths(row))
                    assert select(read(MATRIX),row['group'])['attempted']==row['group_round']-1
                    execute(row)
                    last=review(row)
                    assert last==archived(row,read(MATRIX))
            previous=last['matrix']
        assert sha(MATRIX)==previous
        persist(OUT/'completed.json',dict(order=seal,matrix=previous,rounds=20))
if __name__=='__main__':
    main()
