"""Advance only unsubmitted matched S4 fixed rounds after both paired, same-seed qualification checks."""
import argparse, datetime, fcntl, hashlib, json, sys
from pathlib import Path
from audit_carry_windows import persist
from audit_matched_s2 import audit
from match_cohort_rounds import checks, save
import stage_s2_posture_seed as posture
import stage_s2_alignment_seed as alignment
import stage_s2_grasp_seed as grasp_stream
from stage_s2_posture_seed import read

def require(value, msg):
    if not value:
        raise ValueError(msg)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verified_retest(folder, reg, fixed, prior, reviews, parent):
    """Accept only the registered same-image retry before any lift or grasp verification."""
    path=folder/'registered-retry.json'
    evidence=reviews/'grasp-stream-v9-change/qualification-02-a29-failed.json'
    manifest=read(path)
    idle,failed,other,full=reg
    name=failed['directory']
    require(name=='D2-qual-s4-fixed-opt2-feedback-r1-a29' and failed['attempt']==29 and
            failed['group']=='Opt2' and not failed['formal'] and failed['load']=='S4'
            and failed['retry_of']==manifest['retained_formal']==grasp_stream.FAILED
            and manifest['retained_qualification']==failed and manifest['original_sha']==sha(folder/'registered.json')
            and manifest['failure_sha']==sha(evidence), 'Changed qualification history')
    review=read(evidence)
    trial=parent/name
    require(review['directory']==name and review['terminal_hold'] and not review['passed'] and
            not review['formal'] and not review['admitted'] and not review['grasp_stream_exercised']
            and not read(trial/'priority-verdict.json')['passed'] and
            all(sha(trial/key)==value for key,value in review['evidence'].items()),'Missing failure evidence')
    events=read(trial/'motion-terminals.json')['actions']
    require([x['task'] for x in events[-3:]]==['VerifyToolLoad','HoldObject','HoldObject'] and
            not any(x['task'] in ('LiftHeldObject','VerifyGrasp','Release') for x in events),
            'First qualification already reached lift or verification')
    target=name[:-2]+'30'
    extra=[[name+'/exp_a/scene-release.json',k,True] for k in ('guest_released','scene_released')]
    extra.append([name+'/priority-verdict.json','passed',False])
    item=manifest['runs'][1]
    expected=dict(failed,directory=target,attempt=30,registered=item['registered'],retry_of=name,
                  prerequisites=failed['prerequisites']+extra)
    next_row=dict(other,prerequisites=[[k.replace(name+'/',target+'/'),x,y] for k,x,y in other['prerequisites']])
    expected_order=[idle,failed,expected,next_row,full]
    start=prior['runs'].index(idle)
    require(manifest['runs']==[idle,expected,next_row,full] and prior['runs'][start:start+5]==expected_order
            and all(fixed['runs'].count(z)==prior['runs'].count(z)==1 for z in expected_order)
            and all(read(parent/f).get(k)==v for f,k,v in expected['prerequisites']),
            'Non-equivalent retry, changed order or incomplete release')
    return manifest['runs'], target


def preflight(w, *, stage=posture):
    require(stage in (posture,alignment,grasp_stream), "Unknown qualification series")
    FAILED,VARIANT,CONTROL=stage.FAILED,stage.VARIANT,stage.CONTROL
    if stage is grasp_stream:
        completed, attempt, failed_group = 6, 29, 'Opt2'
        pass_counts = {'Opt2':3, 'Opt1+Opt2':4}
        first_pending = 'D2-formal-s4-fixed-opt2-feedback-r7'
        build_receipt = 'grasp-stream-v9-change/build-verified.json'
    elif stage is alignment:
        completed, attempt, failed_group = 5, 28, 'Opt1+Opt2'
        pass_counts = {'Opt2':3, 'Opt1+Opt2':3}
        first_pending = 'D2-formal-s4-fixed-opt12-cycles-r6'
        build_receipt = 'placement-alignment-v8-change/build-verified.json'
    else:
        completed, attempt, failed_group = 4, 27, 'Opt2'
        pass_counts = {'Opt2':2, 'Opt1+Opt2':3}
        first_pending = 'D2-formal-s4-fixed-opt2-feedback-r5'
        build_receipt = 'placement-posture-v7-change/build2-verified.json'
    retained = list(range(1,completed+1))
    parent=w.parent
    folder=w/(VARIANT+'-repair')
    reviews=w/'ce-validation/reviews'
    m=read(w/'formal-matrix.json')
    require(m['profile']=='matched-cohort-v1','Cohort changed')
    checks(w,m)
    fixed=read(w/'s4-fixed-order.json')
    prior=read(w/'s4-priority-order.json')
    require(prior['profile']==m['profile'],'Unmatched priority order')
    reg=read(folder/'registered.json')['runs']
    groups=('Opt1+Opt2','Opt2')
    require(len(reg)==4 and {(z['group'],z['load']) for z in reg}=={(g,l)for g in groups for l in ['idle','S4']},'Missing paired registration')
    require(not read(parent/FAILED/'priority-verdict.json')['passed'] and read(parent/FAILED/'exp_a/scene-release.json')['guest_released'],'Original failed round not archived')
    for g in groups:
        cell,=[x for x in m['formal_cells'] if x['load']=='S4' and x['case']=='固定四步' and x['group']==g]
        require((cell['attempted'],cell['target'],cell['passed'])==(completed,10,pass_counts[g]),'Already advanced or unexpected formal tally')
        require(sorted(r['group_round']for r in cell['trials'])==retained,'Unexpected trial identifiers')
        original,=[r for r in cell['trials'] if r['group_round']==completed]
        require(original['locate_seed']==CONTROL and original['passed']==(g!=failed_group)
            and (original['directory']==FAILED)==(g==failed_group),'Last formal trial differs from the registered control')
    keys=[r for r in fixed['runs']if r['formal'] and r.get('option')=='--s4-full' and r['group_round']>completed]
    require(len(keys)==2*(10-completed) and {(r['group'],r['group_round'])for r in keys}=={(g,i)for g in groups for i in range(completed+1,11)},'Incorrect remaining schedule')
    for r in keys:
        name=r['directory']
        require(r in prior['runs'] and r['clearance_repair']=='placement-commit' and r['locate_seed']==r['software_cohort']==CONTROL,'Order mismatch')
        require(not any(f.exists()for f in (parent/name,Path('/tmp')/('eos-'+name[3:]),w/(name+'.priority.log'))),'Existing trial '+name)
    require(keys[0]['directory']==first_pending,'Unexpected remaining order')
    build = read(reviews/build_receipt)
    if stage is grasp_stream:
        require(build['version']==VARIANT and build['old_registration_unchanged'] and
                build['targets']==[z['directory'] for z in reg], 'Different qualification set')
        for z in reg:
            side = 'joint' if z['group']=='Opt1+Opt2' else 'independent'
            proof = build['seals'][side]
            seal = read(folder/side/'seal.json')
            require(seal['verified'] and seal['top_sha256']==proof['new_sha']==z['seed_image']
                    and seal['kernel']==proof['kernel'] and proof['changed']==['tool_load']
                    and sha(folder/side/'tool_load.py')==proof['tool_load']==seal['modules']['tool_load']['after']
                    and seal['original_solver_sha256']==proof['solver'], 'Different grasp image or solver')
    else:
        require(build['added']==reg and build['verified'],'Different qualification set')
    retry_name=None
    if stage is grasp_stream and (folder/'registered-retry.json').is_file():
        reg,retry_name=verified_retest(folder,reg,fixed,prior,reviews,parent)
    stamps={}
    waiting=[]
    verified={}
    for row in reg:
        name=row['directory']
        trial=parent/name
        file=reviews/(name+'-qualification-method.json')
        require(not row['formal'] and row in fixed['runs'] and row in prior['runs'] and row['locate_seed']==VARIANT,'Inconsistent registration')
        detail=reviews/(name+'-detailed-transport.json')
        if not (file.is_file() and detail.is_file()):
            waiting.append(name)
            continue
        evidence=read(file)
        require(evidence.get('qualification_verified') is True and evidence.get('formal') is False,'Qualification incomplete '+name)
        require(evidence==audit(trial,w,qualification=True),'Saved audit mismatch '+name)
        rich=read(detail)
        require(row['attempt']==(30 if name==retry_name else attempt) and rich['directory']==name and not rich['formal'] and rich['seed']==VARIANT and
            rich['strict_evidence'] and rich['posture_verified'] and not rich['terminal_clock']['requires_review'],
            'Unverified motion, clock or force evidence '+name)
        dispatch=read(trial/'fixed-dispatch-audit.json')
        motion,=[r for r in dispatch['commands'] if r['task']=='MoveToPosture']
        require(dispatch['verified'] and motion['matched'] and motion['post_request_posture'],'No verified posture '+name)
        gate,=[g for g in read(trial/'gate-during-transport.json') if g['task']=='MoveToPosture' and g['boundary']=='motion']
        require(gate['reference']==gate['posture_depth_request']==motion['command']==gate['invocation']+':command'
            and gate['post_request_motion'] and gate['allowed'] and gate['mode']=='kernel'
            and gate['runtime_ack'] and gate['buffer_released'] and 0<=gate['age_upper_ns']<=1500000000
            and 0<gate['host_request_ns']<=gate['host_capture_ns']<=gate['host_serve_ns']<=motion['host_received_ns']
            <=gate['host_capture_ns']+1500000000,'Posture not bound to a fresh frame '+name)
        require(read(trial/'exp_a/scene-release.json')['scene_released'] and read(trial/'exp_a/scene-release.json')['guest_released'],'Unreleased scene')
        require(sha(folder/('independent' if row['group']=='Opt2' else 'joint')/'seed.img')==row['seed_image'],'Image changed')
        if stage is grasp_stream:
            from audit_grasp_stream import audit as audit_grasp
            reads = audit_grasp(read(trial/'feedback-during-transport.json'),read(trial/'fixed-result.json')['generation'])
            require(reads['verified'] and reads==evidence['grasp_stream']==read(trial/'grasp-stream-audit.json'),
                    'Missing VerifyGrasp state reads '+name)
        if stage in (alignment,grasp_stream):
            from audit_placement_feedback import audit as placement_audit
            binding=placement_audit(trial)
            require(binding['verified'] and binding==read(trial/'placement-feedback-audit.json'),
                    'Missing paired HTTP reads or fresh depth binding '+name)
            seed=read(trial/'seed-storage.json')
            require(seed['revision']==VARIANT and seed['top_sha256']==row['seed_image'],
                    'Incorrect guest image '+name)
            changed=read(folder/'lineage.json')['alignment']
            require(set(changed)=={'managed_placement','mujoco'} and
                    all(seed['modules'][key]['after']==value for key,value in changed.items()),
                    'Unverified placement client '+name)
            joint=row['group']=='Opt1+Opt2'
            active=set(read(trial/'formal-start.json')['mechanisms'])
            require(('ability-scheduler' in active)==joint and ('periodic-control-accounting' in active)==joint,
                    'Scheduler mode mismatch '+name)
            if joint:
                timing=rich['timing']
                require(timing['period']['consistent'] and timing['period']['matched_jobs']==timing['samples']>0,
                        'Scheduler receipts do not match feedback '+name)
        if row['load']=='S4':
            overlap=read(trial/'s4-overlap.json')
            require(all(overlap[k]for k in ('verified','strict_s4_verified','same_settings','same_disk','same_virtualization','same_runtime','physical_pass')),'Unmatched S4 or interference '+name)
            require(row['baseline']==next(t['directory']for t in reg if t['group']==row['group'] and t['load']=='idle'),'Wrong idle control')
        stamps[name]={'method':sha(file),'detail':sha(detail)}
        verified[(row['group'],row['load'])]=row
    if waiting:return dict(ready=False,waiting=waiting,checked=list(stamps)),None
    prereqs=[]
    for row in reg:
        name=row['directory']
        prereqs.extend([[name+'/priority-verdict.json','passed',True],
                         [name+'/exp_a/scene-release.json','guest_released',True],
                         [name+'/exp_a/scene-release.json','scene_released',True],
                         ['D2-opt2-integration/ce-validation/reviews/'+name+'-detailed-transport.json','posture_verified',True],
                         ['D2-opt2-integration/ce-validation/reviews/'+name+'-qualification-method.json','qualification_verified',True]])
    change={}
    for r in keys:
        g=r['group']
        idle,loaded=verified[g,'idle'],verified[g,'S4']
        require(loaded['seed_image']==idle['seed_image'] and loaded['batch_size']==r['batch_size'] and loaded['strict_s4_requested']==r['strict_s4_requested'],'Resources changed')
        extra = {'audit_grasp_stream'} if stage is grasp_stream else set()
        require(set(loaded['audits'])==set(r['audits']) | extra,'Audit set mismatch')
        req=[list(t)for t in r['prerequisites']]
        for x in req:
            if x==[FAILED+'/priority-verdict.json','passed',True]:
                # The original failure stays a failure. The new paired qualification is mandatory.
                x[2]=False
        change[r['directory']]=dict(r,baseline=idle['directory'],locate_seed=VARIANT,
            software_cohort=VARIANT,seed_image=loaded['seed_image'],audits=loaded['audits'],prerequisites=req+prereqs)
    require(sum([FAILED+'/priority-verdict.json','passed',False] in f['prerequisites']for f in change.values())==1,'Bad transition from original failure')
    require(all(read(parent/f).get(key)==val for f,key,val in change[keys[0]['directory']]['prerequisites']),'First formal prerequisite incomplete')
    for obj in (fixed,prior):
        obj['runs']=[change.get(row['directory'],row) for row in obj['runs']]
    return dict(ready=True,review_sha256=stamps,changes=list(change),retained_formal_rounds=retained,retained_failure=FAILED,revision=VARIANT),[fixed,prior]

def apply(w, *, wait_for_scene=False, stage=posture):
    VARIANT=stage.VARIANT
    from contextlib import ExitStack
    sys.path.insert(0,str(w.parent/'D2-hwaccel-verification'))
    from run_live import qemu_pids
    with ExitStack() as stack:
        for name in ('formal-live-series.lock','formal-live.lock','s4-priority.lock'):
            handle=stack.enter_context((w/name).open('a'))
            # Queue behind a running session without preempting either dispatcher.
            # Once the series is ours, both remaining locks must already be free.
            blocking = wait_for_scene and name == 'formal-live-series.lock'
            fcntl.flock(handle, fcntl.LOCK_EX if blocking else fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(not list(qemu_pids()),'Another guest is active')
        require(not (w/(VARIANT+'-repair')/'formal-transition.json').exists(),'Already activated')
        result,values=preflight(w,stage=stage)
        if values is None:return result
        folder=w/(VARIANT+'-repair')
        files=[w/'s4-fixed-order.json',w/'s4-priority-order.json']
        for path in files:persist(folder/(path.name+'.before-formal.json'),read(path))
        try:
            for path,obj in zip(files,values):save(path,obj)
            require([read(x) for x in files]==values,'Order readback mismatch')
        except BaseException:
            for path in files:save(path,read(folder/(path.name+'.before-formal.json')))
            raise
        result['applied']=datetime.datetime.now().astimezone().isoformat()
        persist(folder/'formal-transition.json',result)
        return result
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--wait-for-scene',action='store_true',
                        help='Wait for a trial boundary before locking and rechecking all four qualification receipts.')
    parser.add_argument('--alignment',action='store_true',
                        help='Check the v8 paired-read qualification for formal rounds 6 through 10.')
    parser.add_argument('--grasp-stream', action='store_true',
                        help='Verify per-read evidence for the remaining fixed rounds 7 through 10.')
    a=parser.parse_args()
    if a.grasp_stream and a.alignment:
        parser.error('Choose one qualification series')
    stage=grasp_stream if a.grasp_stream else alignment if a.alignment else posture
    if a.wait_for_scene and not a.apply:
        parser.error('--wait-for-scene requires --apply')
    w=Path('build/bench/D2-opt2-integration').resolve()
    if a.wait_for_scene:
        require(preflight(w,stage=stage)[0]['ready'], 'Qualification receipts incomplete before wait')
    result=apply(w, wait_for_scene=a.wait_for_scene,stage=stage) if a.apply else preflight(w,stage=stage)[0]
    print(json.dumps(result),flush=True)
    if a.apply and result['ready']:
        from run_native_s4_queue import run
        run(w)
