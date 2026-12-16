"""Matched Exp-C same-image fault injection in isolated simulation.

For each (group, load, gate), a separate qualification precedes formal use.
A successful rejection ends LocateObject with failed status. It counts only
with the matching gate receipt, hold, physical trace and full load evidence.
"""
import argparse
import fcntl
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
from contextlib import ExitStack
from run_formal_motion import (WORK as W, BENCH as B, Q, full_lock, qemu_pids,
                               replace, read, persist, stamp, sha)
from match_cohort_rounds import checks
from summarize_formal_matrix import summarize
import run_formal_vision_fresh as fresh
from run_formal_vision_fresh import one, prereq, ROOT, STATE, MATRIX, D

OUT = ROOT/'formal-stale-v1'
ORDER = W/'matched-vision-stale-formal-order.json'
MODES = ('user','kernel')
LIMIT_MS = 1500
DELAY_MS = 2200


def select(matrix, row):
    cell, = [c for c in matrix['formal_cells'] if c['group']==row['group']
             and c['experiment']=='C' and c['scenario']=='S5' and c['variant']==row['variant']
             and c['load']==row['load'] and c['case']==row['case']=='过期帧']
    assert cell['target']==10 and cell['delay_ms']==DELAY_MS
    return cell


def create(name, code):
    f=W/('stale_c1_'+name+'.py')
    compile(code,str(f),'exec')
    if not f.exists():
        with f.open('x') as h:
            h.write(code)
    assert f.read_text()==code
    return f


def adapt():
    """Reuse the pinned same-frame pipeline. Change only the injected gate policy and its audit."""
    prep0,measure0,clock0,audit0=fresh.adapt()
    prep=prep0.read_text().replace('-vision-fresh-', '-vision-stale-')
    prep=one(prep,'record.update(formal=row["formal"],','''assert row["variant"] in ("user","kernel") and row["controls"]==[row["variant"]]
assert row["stale"] and row["delay_ms"]==2200 and row["limit_ms"]==1500
record.update(initial_gate="kernel",initial_delay_ms=0,gate=row["variant"],delay_ms=2200,limit_ms=1500,
              formal=row["formal"],''')
    pre=create('prepare',prep)

    measure=one(measure0.read_text(),'spec["controls"]==["kernel"]',
                'spec["variant"] in ("user","kernel") and spec["controls"]==[spec["variant"]]')
    measure=one(measure,'assert spec["variant"]=="standard" and not spec["stale"] and spec["delay_ms"]==0',
                '''assert spec["stale"] and spec["variant"]==start["gate"] and start["initial_gate"]=="kernel"
            assert spec["delay_ms"]==start["delay_ms"]==2200 and spec["limit_ms"]==start["limit_ms"]==1500''')
    m=create('measure',measure)

    clock=clock0.read_text().replace('-vision-fresh-','-vision-stale-')
    clock=one(clock,'fresh_formal=label in ("idle-C","S4-C")','''load_kind,phase,mode=label.split("-")
    assert load_kind in ("idle","S4") and phase in ("C","Q") and mode in ("user","kernel")
    fresh_formal=phase=="C"''')
    clock=one(clock,'(label=="idle-Q" and n==38)',
              '(phase=="Q" and n==39+2*(mode=="kernel")+(load_kind=="S4"))')
    clock=one(clock,'("C" if fresh_formal else "Q")==label',
              '("C" if fresh_formal else "Q")+"-"+mode==label')
    clock=one(clock,'spec["variant"]=="standard" and spec["controls"]==["kernel"] and not spec["stale"]',
              'spec["variant"]==mode and spec["controls"]==[mode] and spec["stale"] and spec["delay_ms"]==2200')
    clock=one(clock,prep0.name,pre.name)
    clock=one(clock,measure0.name,m.name)
    c=create('clock',clock)

    audit=audit0.read_text().replace('-vision-fresh-','-vision-stale-')
    audit=one(audit,'and not row["stale"] and row["controls"] == ["kernel"]',
              '''and row["stale"] and row["controls"] == [row["variant"]]
    mode=row["variant"]
    assert mode in ("user","kernel") and row["delay_ms"]==2200 and row["limit_ms"]==1500
    folder=(trial/(mode+"-stale")).resolve()
    assert read(folder/"gate-policy.json")==dict(mode=mode,delay_task="LocateObject",delay_boundary="locate",delay_ms=2200)''')
    for quote in ("'", '"'):
        audit=audit.replace(quote+'kernel-fresh/', 'folder/'+quote)
    audit=one(audit,'assert g["mode"] == "kernel" and not g.get("injected_ms")',
              '''assert g["mode"]==t["mode"]==c["mode"]==mode and t["stale"] and c["stale"]
    assert g["task"]=="LocateObject" and g["boundary"]=="locate" and g["injected_ms"]==2200
    assert g["requested_capture"]==t["capture"]==read(folder/"capture-resolved.json")
    assert g["sequence"]==t["capture"]["sequence"] and g["published_sha256"]==frame["sha256"]
    assert g["expected_generation"]==frame["generation"]
    assert read(folder/"locate-input.json")["pending_capture_ref"]==dict(
        invocation_id=c["capture"],generation=frame["generation"])
    for role,task in (("capture","CaptureRGBD"),("locate","LocateObject")):
        assert read(folder/(task+"-submission.json"))["id"]==read(folder/(role+"-issued.json"))["id"]==c[role]
    assert g["check_ns"]-g["capture_latest_ns"]==g["age_lower_ns"]>=2_200_000_000
    assert g["age_upper_ns"]>=g["age_lower_ns"] and g["depth_validated_ns"]>=g["buffer_end_ns"]
    wait_ms=(g["check_ns"]-g["depth_validated_ns"])/1e6
    assert wait_ms>=2200''')
    audit=one(audit,'(int(g["allowed"]), int(not g["allowed"]))',
              '((int(g["allowed"]), int(not g["allowed"])) if mode=="kernel" else (0,0))')
    audit=one(audit,'    if g["allowed"]:', '''    assert not g["allowed"] and g["error_type"]=="FrameRejected"
    assert g["check_ns"]<=g["hold_begin_ns"]<=g["hold_end_ns"]
    assert c["hold_ms"]==(g["hold_end_ns"]-g["check_ns"])/1e6
    if g["allowed"]:''')
    i=audit.index('    if g["allowed"]:')
    j=audit.index('    assert all(m["checks"]',i)
    audit=audit[:i]+'''    assert c["status"]=="failed" and g["hold_confirmed"] and not t["target_matches"]
'''+audit[j:]
    audit=one(audit,'    loaded=row["load"]=="S4"', '''    held=sum(1 for x in trace if t["begin_ns"]<=x["t_ns"]<=t["end_ns"] and x.get("in_hold"))
    assert held>0 and not t["position_m"] and not t["includes_planning"]
    assert not (trial/"host-command-receipts.jsonl").exists() or not (trial/"host-command-receipts.jsonl").read_text().strip()
    loaded=row["load"]=="S4"''')
    assert audit.count('m["passed"] == (g["allowed"] and')==2
    audit=audit.replace('m["passed"] == (g["allowed"] and','m["passed"] == (not g["allowed"] and')
    audit=one(audit,'    return dict(**detail_flags,directory=name,',
              '''    return dict(**detail_flags,mode=mode,hold_ms=c["hold_ms"],held_samples=held,gate_wait_ms=wait_ms,
        hold_confirmed=g["hold_confirmed"],stale_rejected=not g["allowed"],directory=name,''')
    assert 'kernel-fresh' not in audit
    au=create('audit',audit)
    return pre,m,c,au


def register():
    assert not ORDER.exists()
    base=read(MATRIX)
    checks(W,base)
    assert summarize(W)['matrix_sha256']==sha(MATRIX)
    assert read(fresh.OUT/'completed.json')==dict(order=sha(fresh.ORDER),matrix=sha(MATRIX),count=40)
    assert read(STATE)==read(fresh.OUT/'after-40.json') and read(STATE)['passed']
    pre,measure,clock,audit=adapt()
    parents=[prereq(key) for key in ('opt2-feedback','opt12-cycles')]
    created=stamp()

    def job(i,formal,n,load,index,pos,mode):
        row,prior=parents[i]
        stem=row['directory'].split('qual-vision-')[1].rsplit('-r',1)[0]
        name='D2-'+('formal' if formal else 'qual')+'-vision-stale-'+load+('-C-' if formal else '-Q-')+mode+'-'+stem+'-r'+str(n)
        assert not any(f.exists() for f in (B/name,Q/'jobs'/(name+'.json'),Q/'runs'/(name+'.json'),Path('/tmp')/('eos-'+name[3:])))
        hashes=dict(row['source_sha256'])
        for f in (pre,measure,clock,audit,Path(__file__).resolve(),D/'run_formal_vision_fresh.py',
                  D/'review_vision_qualification.py',D/'release_native_trial.py',D/'studio_host_power.py',
                  D/'native_s4_design_chain.py',D/'audit_full_s4.py',D/'vision_buffer_samples.py',
                  D/'exp_c_vision_aoi.py',W/'vision_measure_v14.py',W/'vision_prepare_v1.py'):
            if str(f) in hashes:
                assert hashes[str(f)]==sha(f)
            hashes[str(f)]=sha(f)
        s4=load=='S4'
        spec=dict(row,directory=name,formal=formal,qualification_only=not formal,index=index,
                  registered=created,load=load,strict_s4_requested=s4,scenario='S5',group_round=n,
                  order_in_pair=pos,pair=n,attempt=1,reference_workflow=row['reference_workflow'] if s4 else str(D/'exp_c_vision_aoi.py'),
                  buffer_witness=s4,require_transfer_ready=s4,source_sha256=hashes,baseline=sha(MATRIX),
                  prior_qualification=row['directory'],qualification_digest=prior,clock=str(clock),audit_module=audit.stem,
                  variant=mode,controls=[mode],case='过期帧',stale=True,delay_ms=DELAY_MS,limit_ms=LIMIT_MS,
                  gate_boundary='LocateObject',qualification_round=39+2*(mode=='kernel')+s4)
        assert select(base,spec)['missing']==10
        assert all(sha(Path(k))==v for k,v in hashes.items())
        return spec

    qual=[]
    for mode in MODES:
        for load in ('idle','S4'):
            n=39+2*(mode=='kernel')+(load=='S4')
            for pos,i in enumerate((0,1),1):
                qual.append(job(i,False,n,load,len(qual)+1,pos,mode))
    jobs=[]
    for n in range(1,11):
        for load in (('S4','idle') if n%2 else ('idle','S4')):
            lead=((n-1)+(load=='idle'))%2
            for mode in (MODES if not lead else MODES[::-1]):
                for pos,i in enumerate((lead,1-lead),1):
                    jobs.append(job(i,True,n,load,len(jobs)+1,pos,mode))
    assert len({r['directory']for r in qual+jobs})==88
    persist(OUT/'initial-matrix.json',base)
    persist(ORDER,dict(created=created,profile='matched-cohort-v1',variants=list(MODES),
                       qualification=qual,baseline=sha(MATRIX),runs=jobs))
    persist(OUT/'registration.json',dict(order=sha(ORDER),count=80,qualification=8,created=created))
    print('registered',len(jobs),'after eight isolated gate checks',flush=True)


def paths(row):
    name=row['directory']
    return B/name,Q/'jobs'/(name+'.json'),Q/'runs'/(name+'.json'),OUT/(name+'-reviewed.json')


def execute(row):
    trial,job,receipt,review=paths(row)
    nm=trial.name
    log=receipt.with_suffix('.log')
    guest=Path('/tmp')/('eos-'+nm[3:])
    assert not any(f.exists() for f in (trial,job,receipt,log,review,guest)),nm
    assert row['formal'] != row['qualification_only']
    assert sha(ROOT/(row['prior_qualification']+'-timing-audit.json'))==row['qualification_digest']
    assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
    side=row['side']
    pair=read(B/read(W/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
    donor=Path('/tmp')/('eos-'+pair[side][3:])
    seed=read(Q/row['revision']/side/'seal.json')
    assert pair['matched'] and donor.is_dir() and seed['donor_trial']==pair[side]
    assert seed['verified'] and seed['navigation'] and seed['kernel']==row['kernel'] and seed['top_sha256']==row['seed_image']
    assert (row['solver_seconds'],row['vcpu'],row['mib'],row['batch_size'])==(3,1,4096,24)
    persist(job,row)
    cmd=[sys.executable,'-Bu',row['clock'],str(row['group_round']),'--measure=motion',
         '--motion-label='+row['load']+('-C-' if row['formal'] else '-Q-')+row['variant'],'--gate','--feedback','--reuse='+str(donor)]
    if side=='joint':cmd+=['--combined','--cycles']
    run=dict(directory=nm,index=row['index'],group_round=row['group_round'],phase='running',formal=row['formal'],
             group=row['group'],load=row['load'],design='C',variant=row['variant'],started=stamp(),pid=os.getpid())
    replace(STATE,run)
    with log.open('x') as out:
        proc=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT)
        run.update(runner_pid=proc.pid)
        replace(STATE,run)
        rc=proc.wait()
    run.update(phase='needs_audit' if rc==0 else 'needs_review',ended=stamp(),returncode=rc,passed=rc==0)
    persist(receipt,run)
    replace(STATE,run)


def review_one(row):
    trial,job,receipt,review=paths(row)
    nm=trial.name
    run=read(receipt)
    assert read(job)==row and run['formal']==row['formal'] and run['directory']==nm and not list(qemu_pids())
    release=read(trial/'exp_a/scene-release.json')
    assert release['guest_released'] and release['scene_released']
    assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
    m=read(trial/'measurement.json')
    start=read(trial/'formal-start.json')
    assert start['formal']==row['formal'] and start['kernel']==row['kernel'] and start['load']==row['load']
    assert start['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
    assert all(m[k]==v for k,v in row.items())
    audited=json.loads(json.dumps(importlib.import_module(row['audit_module']).audit(nm),allow_nan=False))
    assert audited['verified'] and audited['passed']==(run['returncode']==0)
    assert audited['outcome']=='failed' and audited['capture']!=audited['locate']
    before,after=[read(trial/('counters-'+x+'.json')) for x in ('before','after')]
    counters={k:after[k]-before[k]for k in ('vision_frame_accepts','vision_frame_rejects','buffer_imported_objects',
               'accel_worker_grants','accel_worker_finishes','accel_terminal')}
    assert counters['buffer_imported_objects']>=2 and all(counters[k]==m['jobs'] for k in counters if k.startswith('accel_'))
    assert counters['vision_frame_accepts']==audited['accepts'] and counters['vision_frame_rejects']==audited['rejects']
    assert len(read(trial/'scheduler-window.json'))==(2 if row['side']=='joint' else 0)
    for role in ('capture','locate'):
        rec=read(trial/(row['variant']+'-stale')/(role+'.json'))
        assert rec['debug_id']==rec['debug']['invocation_id']==audited[role]
        assert rec['status']==('succeeded' if role=='capture' else audited['outcome'])
    assert audited['mode']==row['variant'] and audited['hold_confirmed'] and audited['stale_rejected']
    assert counters['vision_frame_rejects']==int(row['variant']=='kernel') and not counters['vision_frame_accepts']
    assert start['gate']==row['variant'] and start['delay_ms']==2200 and start['limit_ms']==1500
    proof=dict(**audited,terminal=sha(receipt),release=sha(trial/'exp_a/scene-release.json'),counters=counters)
    persist(review,proof)
    result={k:row[k]for k in ('group','group_round','pair','order_in_pair','formal','attempt','load','directory',
                               'scenario','case','variant','design','index','kernel','protocol','profile','seed_image')}
    result.update(started=run['started'],ended=run['ended'],review=sha(review),scene=start['scene'],counters=counters,
                  execution=audited['locate'],status=audited['outcome'],generation=m['generation'],
                  **{k:audited[k]for k in ('passed','capture','locate','age_ms','age_lower_ms','elapsed_ms',
                     'hold_ms','held_samples','hold_confirmed','stale_rejected','gate_wait_ms','trajectory_samples','accepts','rejects','max_base_mm','pressure','pressure_jobs','samples')})
    persist(trial/'result.json',result)
    matrix=read(MATRIX)
    cell=select(matrix,row)
    if row['formal']:
        assert cell['attempted']==row['group_round']-1
        assert all(t.get('execution')!=result['execution'] and t.get('capture')!=result['capture']
                   for c in matrix['formal_cells'] if c['experiment']=='C' for t in c['trials'])
        cell['trials'].append(result)
        cell['attempted']+=1
        cell['passed' if result['passed'] else 'failed']+=1
        cell['missing']-=1
        matrix['updated']=run['ended']
        checks(W,matrix)
        replace(MATRIX,matrix)
        table=summarize(W)
        assert table['matrix_sha256']==sha(MATRIX)
        replace(W/'formal-coverage-audit.json',table)
    summary=dict(formal=row['formal'],phase='verified',index=row['index'],directory=nm,passed=result['passed'],
                 group=row['group'],load=row['load'],group_round=row['group_round'],variant=row['variant'],design='C',
                 matrix=sha(MATRIX),review=sha(review),result=sha(trial/'result.json'),ended=run['ended'])
    persist(marker(row),summary)
    replace(STATE,summary)
    print('archived',nm,'rejected',result['stale_rejected'],'pass',result['passed'],'hold_ms',result['hold_ms'],result['age_ms'],result['elapsed_ms'],result['max_base_mm'],flush=True)
    return result


def marker(row):
    return OUT/(('after-' if row['formal'] else 'check-')+'%02d.json'%row['index'])


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--register',action='store_true')
    parser.add_argument('--preflight',action='store_true')
    parser.add_argument('--limit',type=int,default=80)
    args=parser.parse_args()
    assert __debug__ and 1<=args.limit<=80
    os.umask(0o077)
    OUT.mkdir(exist_ok=True)
    if args.preflight:
        pre,measure,clock,audit=adapt()
        assert callable(importlib.import_module(audit.stem).audit)
        assert callable(importlib.import_module(measure.stem).main)
        for side in ('opt2-feedback','opt12-cycles'):
            prereq(side)
        print('preflight stale adapters + r34/r35 OK')
        return
    with (W/'vision-section.lock').open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.register:
            with ExitStack() as stack:
                full_lock(stack)
                register()
            return
        assert read(OUT/'registration.json')['order']==sha(ORDER)
        series=read(ORDER)
        assert len(series['qualification'])==8 and len(series['runs'])==80
        matrix=series['baseline']
        qualified=set()
        count=0
        for row in series['qualification']+series['runs']:
            key=(row['group'],row['variant'],row['load'],row['qualification_round'])
            if row['formal']:
                assert len(qualified)==8 and key in qualified
            else:
                assert key not in qualified and row['group_round']==key[3]
            if marker(row).exists():
                past=read(marker(row))
                assert past['directory']==row['directory'] and past['passed'] and past['result']==sha(B/row['directory']/'result.json')
                assert past['review']==sha(paths(row)[3]) and past['formal']==row['formal']
                if not row['formal']:
                    qualified.add(key)
                matrix=past['matrix']
                continue
            with ExitStack() as stack:
                full_lock(stack)
                assert sha(MATRIX)==matrix
                trial,job,receipt,review=paths(row)
                if not receipt.exists():
                    assert not trial.exists() and not job.exists()
                    execute(row)
                result=review_one(row)
                if not result['passed']:
                    raise RuntimeError('Review archived failure before continuing '+row['directory'])
                if not row['formal']:
                    assert result['stale_rejected'] and result['hold_confirmed'] and result['pressure'] is not False
                    qualified.add(key)
                matrix=read(marker(row))['matrix']
            count+=int(row['formal'])
            if count>=args.limit:
                break
        if (OUT/'after-80.json').is_file() and not (OUT/'completed.json').exists():
            persist(OUT/'completed.json',dict(order=sha(ORDER),matrix=sha(MATRIX),count=80))
        print('newly reviewed',count,flush=True)


if __name__=='__main__':
    main()
