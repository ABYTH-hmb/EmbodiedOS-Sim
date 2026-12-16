"""Matched fresh CaptureRGBD -> LocateObject. One registered series, fail closed.

Two idle checks use the exact r35 pending-capture pipeline with no background
workers. Only the following 40 independent trials can modify the matrix.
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
from textwrap import indent

from run_formal_motion import (WORK as W, BENCH as B, Q, full_lock, qemu_pids,
                               replace, read, persist, stamp, sha)
from match_cohort_rounds import checks
from summarize_formal_matrix import summarize
import review_vision_qualification as qualification

D = Path('scripts/bench')
ROOT = Q/'reviews/matched-vision-v1'
OUT = ROOT/'formal-fresh-v1'
ORDER = W/'matched-vision-fresh-formal-order.json'
STATE = W/'matched-vision-state.json'
MATRIX = W/'formal-matrix.json'
sys.path.insert(0,str(W.resolve()))


def select(matrix, row):
    cell, = [c for c in matrix['formal_cells'] if c['group']==row['group']
             and c['experiment']=='C' and c['scenario']=='S1' and c['variant']=='standard'
             and c['load']==row['load'] and c['case']==row['case']]
    assert cell['target']==10
    return cell


def one(src, old, new):
    assert src.count(old)==1,old[:70]
    return src.replace(old,new)


def create(name, code):
    f=W/('fresh_c1_'+name+'.py')
    compile(code,str(f),'exec')
    if not f.exists():
        with f.open('x') as h:
            h.write(code)
    assert f.read_text()==code
    return f


def adapt():
    """Pin the r35 implementation, with an explicit no-pressure path for idle."""
    prep=(W/'vision_prepare_v1.py').read_text()
    prep=one(prep,'assert out.name.startswith("D2-qual-vision-")',
             'assert out.name.startswith(("D2-qual-vision-fresh-", "D2-formal-vision-fresh-"))')
    prep=one(prep,'and not row["formal"]','and row["formal"] == out.name.startswith("D2-formal-")')
    prep=one(prep,'record.update(formal=False,','record.update(formal=row["formal"],')
    pre=create('prepare',prep)

    measure=(W/'vision_measure_v14.py').read_text()
    measure=one(measure,'assert not spec[\'formal\'] and spec[\'protocol\']==\'matched-vision-v1\'',
                '''assert start["formal"] == spec["formal"] and spec["protocol"]=="matched-vision-v1"
            assert spec["variant"]=="standard" and not spec["stale"] and spec["delay_ms"]==0''')
    measure=one(measure,"assert spec['load']=='S4' and spec['strict_s4_requested'] and spec['controls'] in (['kernel'],['user'])",
                '''loaded=spec["load"]=="S4"
    assert spec["load"] in ("idle","S4") and spec["controls"]==["kernel"]
    assert loaded == spec["strict_s4_requested"] == spec["require_transfer_ready"]
    wall_begin=time.time_ns()''')
    measure=one(measure,'        enable_pressure(owners,','        if loaded: enable_pressure(owners,')
    measure=one(measure,'        finish_pressure(trial,audit)','        if loaded: finish_pressure(trial,audit)')
    measure=one(measure,'*, planner=None):','*, planner=None, loaded):')
    measure=one(measure,"spec['stale'],generation))","spec['stale'],generation,loaded=loaded))")
    measure=one(measure,'        wait_for_browser_transfer(root)','        if loaded: wait_for_browser_transfer(root)')
    i=measure.index('    live=pressure_streams(trial)')
    j=measure.index('    audits=[audit_case',i)
    measure=measure[:i]+'    if loaded:\n'+indent(measure[i:j],'    ')+'''        continuity=read(trial/"background-browser/host-power-event.json")["uninterrupted"]
        coverage=common["verified"]
    else:
        from studio_host_power import collect
        power=collect(wall_begin,time.time_ns())
        save(trial/"host-power.json",power)
        continuity=power["verified"] and power["uninterrupted"]
        live={}
        jobs=0
        original_common=common=None
        drained=not any(trial.glob("background-*"))
        workers=all(after[k]==before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal"))
        coverage=drained and workers
'''+measure[j:]
    measure=one(measure,'common=common["verified"],continuous=read(trial/"background-browser/host-power-event.json")["uninterrupted"]',
                'common=coverage,continuous=continuity')
    m=create('measure',measure)

    clock=(W/'vision-pending-v1-clock.py').read_text()
    clock=one(clock,'    trial_name="qual-vision-"+trial_name','''    label,=[v.split("=",1)[1] for v in sys.argv[2:] if v.startswith("--motion-label=")]
    fresh_formal=label in ("idle-C","S4-C")
    assert (fresh_formal and 1<=n<=10) or (label=="idle-Q" and n==38)
    trial_name=("formal" if fresh_formal else "qual")+"-vision-fresh-"+label+"-"+trial_name''')
    clock=one(clock,'spec["kind"]=="vision" and not spec["formal"]','''spec["kind"]=="vision" and spec["formal"]==fresh_formal
        assert spec["group_round"]==n and spec["load"]+"-"+("C" if fresh_formal else "Q")==label
        assert spec["variant"]=="standard" and spec["controls"]==["kernel"] and not spec["stale"]
        assert spec==read(w/"matched-vision-fresh-formal-order.json")["runs" if fresh_formal else "qualification"][spec["index"]-1]''')
    for term in ['spec.get("bounded_publication")',"spec.get('snapshot_encoding')","spec['pending_observation']"]:
        clock=one(clock,'assert '+term+' and not spec','assert '+term+' and fresh_formal==spec')
    clock=one(clock,'vision_prepare_v1.py',pre.name)
    clock=one(clock,'vision_measure_v14.py',m.name)
    c=create('clock',clock)

    audit=(D/'review_vision_qualification.py').read_text()
    audit=audit[:audit.index('if __name__')]
    audit=one(audit,'name.startswith("D2-qual-vision-")','name.startswith(("D2-qual-vision-fresh-","D2-formal-vision-fresh-"))')
    audit=one(audit,'and not r["formal"]','and r["formal"]==name.startswith("D2-formal-")')
    audit=one(audit,'assert row["load"] == "S4" and not row','assert row["load"] in ("S4","idle") and not row')
    i=audit.index('    actual = common_activity(')
    j=audit.index('    pilot = ',i)
    audit=audit[:i]+'''    loaded=row["load"]=="S4"
    assert loaded == row["strict_s4_requested"] == row["buffer_witness"] == row["require_transfer_ready"]
    if loaded:
'''+indent(audit[i:j],'    ')+'''    else:
        power=read(trial/"host-power.json")
        assert power["verified"] and power["uninterrupted"] and not any(trial.glob("background-*"))
        assert m["common"] is None and m["original_common"] is None and not m["jobs"]
        assert m["passed"] == (g["allowed"] and c["verified"])
'''+audit[j:]
    audit=one(audit,'        detail_flags["original_samples"]','        if loaded: detail_flags["original_samples"]')
    audit=one(audit,'        detail_flags["original_pressure"]','        if loaded: detail_flags["original_pressure"]')
    audit=one(audit,'        detail_flags["browser_progress"]','        if loaded: detail_flags["browser_progress"]')
    audit=one(audit,'formal=False, passed=m','formal=row["formal"], passed=m')
    audit=one(audit,'pressure=actual["verified"],samples=actual["samples"]',
              'pressure=actual["verified"] if loaded else None,samples=actual["samples"] if loaded else None')
    au=create('audit',audit)
    return pre,m,c,au

def prereq(side):
    for number in (34,35):
        name='D2-qual-vision-'+side+'-r'+str(number)
        evidence=ROOT/(name+'-timing-audit.json')
        verified=json.loads(json.dumps(qualification.audit(name),allow_nan=False))
        assert verified==read(evidence) and verified['passed'] and verified['pressure']
        assert verified['accepts']==1 and not verified['rejects'] and verified['age_ms']<=1500
    return read(Q/'jobs'/(name+'.json')),sha(evidence)


def register():
    assert not ORDER.exists()
    base=read(MATRIX)
    checks(W,base)
    assert summarize(W)['matrix_sha256']==sha(MATRIX)
    assert read(ROOT/'formal-none-v1/completed.json')['matrix']==sha(MATRIX)
    assert read(STATE)['phase']=='verified' and read(STATE)['passed']
    pre,measure,clock,audit=adapt()
    parents=[prereq(key) for key in ('opt2-feedback','opt12-cycles')]
    created=stamp()
    def job(i,formal,n,load,index,pos):
        row,prior=parents[i]
        stem=row['directory'].split('qual-vision-')[1].rsplit('-r',1)[0]
        name='D2-'+('formal' if formal else 'qual')+'-vision-fresh-'+load+('-C-' if formal else '-Q-')+stem+'-r'+str(n)
        assert not any(f.exists() for f in (B/name,Q/'jobs'/(name+'.json'),Q/'runs'/(name+'.json'),Path('/tmp')/('eos-'+name[3:])))
        hashes=dict(row['source_sha256'])
        for f in (pre,measure,clock,audit,Path(__file__).resolve(),D/'review_vision_qualification.py',
                  D/'release_native_trial.py',D/'studio_host_power.py',D/'native_s4_design_chain.py'):
            hashes[str(f)]=sha(f)
        s4=load=='S4'
        spec=dict(row,directory=name,formal=formal,qualification_only=not formal,index=index,
                  registered=created,load=load,strict_s4_requested=s4,scenario='S1',group_round=n,
                  order_in_pair=pos,pair=n,attempt=1,reference_workflow=row['reference_workflow'] if s4 else str(D/'exp_c_vision_aoi.py'),
                  buffer_witness=s4,require_transfer_ready=s4,source_sha256=hashes,baseline=sha(MATRIX),
                  prior_qualification=row['directory'],qualification_digest=prior,clock=str(clock),audit_module=audit.stem)
        assert select(base,spec)['missing']==10 and spec['controls']==['kernel'] and spec['delay_ms']==0
        return spec

    qual=[job(i,False,38,'idle',i+1,i+1) for i in range(2)]
    jobs=[]
    for n in range(1,11):
        for load in (('S4','idle') if n%2 else ('idle','S4')):
            lead=((n-1)+(load=='idle'))%2
            for pos,i in enumerate((lead,1-lead),1):
                jobs.append(job(i,True,n,load,len(jobs)+1,pos))
    assert len({r['directory']for r in qual+jobs})==42
    persist(OUT/'initial-matrix.json',base)
    persist(ORDER,dict(created=created,profile='matched-cohort-v1',variant='standard',
                       qualification=qual,baseline=sha(MATRIX),runs=jobs))
    persist(OUT/'registration.json',dict(order=sha(ORDER),count=40,qualification=2,created=created))
    print('registered',len(jobs),'after two isolated idle checks',flush=True)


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
         '--motion-label='+row['load']+('-C' if row['formal'] else '-Q'),'--gate','--feedback','--reuse='+str(donor)]
    if side=='joint':cmd+=['--combined','--cycles']
    run=dict(directory=nm,index=row['index'],group_round=row['group_round'],phase='running',formal=row['formal'],
             group=row['group'],load=row['load'],design='C',variant='standard',started=stamp(),pid=os.getpid())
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
    assert audited['outcome'] in ('succeeded','failed') and audited['capture']!=audited['locate']
    before,after=[read(trial/('counters-'+x+'.json')) for x in ('before','after')]
    counters={k:after[k]-before[k]for k in ('vision_frame_accepts','vision_frame_rejects','buffer_imported_objects',
               'accel_worker_grants','accel_worker_finishes','accel_terminal')}
    assert counters['buffer_imported_objects']>=2 and all(counters[k]==m['jobs'] for k in counters if k.startswith('accel_'))
    assert counters['vision_frame_accepts']==audited['accepts'] and counters['vision_frame_rejects']==audited['rejects']
    assert len(read(trial/'scheduler-window.json'))==(2 if row['side']=='joint' else 0)
    for role in ('capture','locate'):
        rec=read(trial/'kernel-fresh'/(role+'.json'))
        assert rec['debug_id']==rec['debug']['invocation_id']==audited[role]
        assert rec['status']==('succeeded' if role=='capture' else audited['outcome'])
    proof=dict(**audited,terminal=sha(receipt),release=sha(trial/'exp_a/scene-release.json'),counters=counters)
    persist(review,proof)
    result={k:row[k]for k in ('group','group_round','pair','order_in_pair','formal','attempt','load','directory',
                               'scenario','case','variant','design','index','kernel','protocol','profile','seed_image')}
    result.update(started=run['started'],ended=run['ended'],review=sha(review),scene=start['scene'],counters=counters,
                  execution=audited['locate'],status=audited['outcome'],generation=m['generation'],
                  **{k:audited[k]for k in ('passed','capture','locate','age_ms','age_lower_ms','elapsed_ms',
                     'trajectory_samples','accepts','rejects','max_base_mm','pressure','pressure_jobs','samples')})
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
                 group=row['group'],load=row['load'],group_round=row['group_round'],variant='standard',design='C',
                 matrix=sha(MATRIX),review=sha(review),result=sha(trial/'result.json'),ended=run['ended'])
    persist(marker(row),summary)
    replace(STATE,summary)
    print('archived',nm,result['status'],result['passed'],result['age_ms'],result['elapsed_ms'],result['max_base_mm'],flush=True)
    return result


def marker(row):
    return OUT/(('after-' if row['formal'] else 'check-')+'%02d.json'%row['index'])


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--register',action='store_true')
    parser.add_argument('--preflight',action='store_true')
    parser.add_argument('--limit',type=int,default=40)
    args=parser.parse_args()
    assert __debug__ and 1<=args.limit<=40
    os.umask(0o077)
    OUT.mkdir(exist_ok=True)
    if args.preflight:
        pre,measure,clock,audit=adapt()
        assert callable(importlib.import_module(audit.stem).audit)
        assert callable(importlib.import_module(measure.stem).main)
        for side in ('opt2-feedback','opt12-cycles'):
            prereq(side)
        print('preflight r34/r35 OK')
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
        matrix=series['baseline']
        count=0
        for row in series['qualification']+series['runs']:
            if marker(row).exists():
                past=read(marker(row))
                assert past['directory']==row['directory'] and past['passed'] and past['result']==sha(B/row['directory']/'result.json')
                assert past['review']==sha(paths(row)[3]) and past['formal']==row['formal']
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
                matrix=read(marker(row))['matrix']
            count+=int(row['formal'])
            if count>=args.limit:
                break
        if (OUT/'after-40.json').is_file():
            persist(OUT/'completed.json',dict(order=sha(ORDER),matrix=sha(MATRIX),count=40))
        print('newly reviewed',count,flush=True)


if __name__=='__main__':
    main()
