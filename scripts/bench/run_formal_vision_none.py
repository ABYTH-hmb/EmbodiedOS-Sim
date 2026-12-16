"""Register, run and audit Exp-C S5 none one matched round at a time.

Each invocation owns the scene through guest release. A partially issued trial
must be reconciled from the original receipts, never resubmitted.
"""
import os
import sys
import json
import fcntl
import importlib
import subprocess
from contextlib import ExitStack
from pathlib import Path

from run_formal_motion import (WORK as W, BENCH as B, Q, full_lock, qemu_pids,
                               replace, read, persist, stamp, sha)
from match_cohort_rounds import checks
from summarize_formal_matrix import summarize

D=Path('scripts/bench')
ROOT=Q/'reviews/matched-vision-v1'
OUT=ROOT/'formal-none-v1'
ORDER=W/'matched-vision-none-formal-order.json'
STATE=W/'matched-vision-state.json'
MATRIX=W/'formal-matrix.json'
sys.path.insert(0,str(W.resolve()))


def select(matrix, row):
    cell,=[c for c in matrix['formal_cells'] if c['group']==row['group'] and c['experiment']=='C'
           and c['scenario']=='S5' and c['variant']=='none' and c['load']==row['load']]
    assert cell['target']==10 and cell['case']==row['case']
    return cell


def sub(src, old, new):
    assert src.count(old)==1,old[:80]
    return src.replace(old,new)


def create(p, code):
    compile(code,str(p),'exec')
    if not p.exists():
        with p.open('x') as h:h.write(code)
    assert p.read_text()==code
    return p


def adapters(load):
    """Change registration only. Use the measured no-gate workflow and private camera."""
    label=load.lower()
    prefix='formal_none_'+label+'_v1'
    prep=(W/'vision_prepare_v1.py').read_text()
    prep=sub(prep,'D2-qual-vision-','D2-formal-vision-none-')
    prep=sub(prep,'and not row["formal"]','and row["formal"]')
    prep=sub(prep,'record.update(formal=False,','record.update(formal=True,')
    prepfile=create(W/'formal_vision_prepare_none_v1.py',prep)
    orig='native_vision_stale_none'+('_s4' if load=='S4' else '')
    mod=sub((D/(orig+'.py')).read_text(),"assert not spec['formal']","assert spec['formal'] and not spec['qualification_only']")
    module=create(W/(prefix+'.py'),mod)
    oldmeasure=W/('vision_measure_none_'+label+'_v1.py')
    measure=sub(oldmeasure.read_text(),'from '+orig+' import measure','from '+prefix+' import measure')
    measure=sub(measure,'        assert start["kernel"]', '        assert start["formal"] and spec["formal"] and spec["group_round"] in range(1,11)\n        assert start["kernel"]')
    measurefile=create(W/(prefix+'_measure.py'),measure)
    clock=(W/('vision-none-'+label+'-v1-clock.py')).read_text()
    clock=sub(clock,'    trial_name="qual-vision-"+trial_name','''    label,=[v.split("=",1)[1] for v in sys.argv[2:] if v.startswith("--motion-label=")]
    assert label in ("idle-C","S4-C") and 1<=n<=10
    trial_name="formal-vision-none-"+label+"-"+trial_name''')
    clock=sub(clock,'spec["kind"]=="vision" and not spec["formal"]','''spec["kind"]=="vision" and spec["formal"]
        assert spec["group_round"]==n and spec["load"]+"-C"==label and spec["variant"]=="none"
        assert spec==read(w/"matched-vision-none-formal-order.json")["runs"][spec["index"]-1]''')
    for term in ['spec.get("bounded_publication")',"spec.get('snapshot_encoding')","spec['pending_observation']"]:
        clock=sub(clock,'assert '+term+' and not spec','assert '+term+' and spec')
    clock=sub(clock,'vision_prepare_v1.py',prepfile.name)
    clock=sub(clock,oldmeasure.name,measurefile.name)
    clockfile=create(W/(prefix+'_clock.py'),clock)
    return module,prepfile,measurefile,clockfile


def review_prerequisite(row):
    trial=B/row['directory']
    certificate=ROOT/(trial.name+'-reviewed.json')
    proof=read(certificate)
    assert not proof['formal'] and proof['passed'] and proof['measurement']==sha(trial/'measurement.json')
    assert all(read(trial/'exp_a/scene-release.json')[s+'_released'] for s in ('guest','scene'))
    assert read(Q/'jobs'/(trial.name+'.json'))==row and read(Q/'runs'/(trial.name+'.json'))['passed']
    assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
    original=importlib.import_module('native_vision_stale_none'+('_s4' if row['load']=='S4' else ''))
    audited=json.loads(json.dumps(original.review(trial,row),allow_nan=False))
    assert audited['passed'] and all(proof[k]==v for k,v in audited.items())
    return sha(certificate)

def register(s4name):
    assert not ORDER.exists()
    assert read(ROOT/(s4name+'.audit.json'))['both_passed']
    base=read(MATRIX)
    checks(W,base)
    assert summarize(W)['matrix_sha256']==sha(MATRIX)
    cases={'idle':[read(ROOT/('vision-none-idle-v1'+suffix+'.json'))['runs'][0] for suffix in ('','-joint')],
           'S4':read(ROOT/(s4name+'.json'))['runs']}
    receipts={}
    for load,pair in cases.items():
        assert [x['group'] for x in pair]==['Opt2','Opt1+Opt2']
        for row in pair:
            assert row['load']==load and row['delay_ms']==2200 and row['variant']=='none' and row['stale']
            assert select(base,row)['missing']==10
            receipts[row['directory']]=review_prerequisite(row)
    sources={load:adapters(load) for load in cases}
    jobs=[]
    created=stamp()
    # Alternate the leading group between paired rounds, and counterbalance load.
    for n in range(1,11):
        for load in (('S4','idle') if n%2 else ('idle','S4')):
            lead=((n-1)+(load=='idle'))%2
            for pos,i in enumerate((lead,1-lead),1):
                parent=cases[load][i]
                name='D2-formal-vision-none-'+load+'-C-'+parent['directory'].split('qual-vision-')[1].rsplit('-r',1)[0]+'-r'+str(n)
                assert not any(p.exists() for p in (B/name,Q/'jobs'/(name+'.json'),Q/'runs'/(name+'.json'),Path('/tmp')/('eos-'+name[3:])))
                module,prep,measurement,clock=sources[load]
                hashes=dict(parent['source_sha256'])
                for p in [module,prep,measurement,clock,Path(__file__).resolve(),D/'release_native_trial.py']:
                    hashes[str(p)]=sha(p)
                jobs.append(dict(parent,formal=True,qualification_only=False,registered=created,directory=name,
                          index=len(jobs)+1,pair=n,group_round=n,order_in_pair=pos,attempt=1,
                          source_sha256=hashes,prior_qualification=parent['directory'],
                          qualification_digest=receipts[parent['directory']],clock=str(clock),audit_module=module.stem))
    assert len(jobs)==len({j['directory'] for j in jobs})==40
    persist(OUT/'initial-matrix.json',base)
    persist(ORDER,dict(created=created,formal=True,profile='matched-cohort-v1',variant='none',
                       qualification_receipts=receipts,baseline=sha(MATRIX),runs=jobs))
    persist(OUT/'registration.json',dict(order=sha(ORDER),count=40,created=created))
    print('registered',len(jobs),flush=True)


def paths(row):
    nm=row['directory']
    return B/nm,Q/'jobs'/(nm+'.json'),Q/'runs'/(nm+'.json'),OUT/(nm+'-reviewed.json')


def execute(row):
    trial,job,receipt,review=paths(row)
    nm=trial.name
    log=receipt.with_suffix('.log')
    guest=Path('/tmp')/('eos-'+nm[3:])
    assert not any(f.exists() for f in (trial,job,receipt,log,review,guest)),nm
    assert row['formal'] and not row['qualification_only']
    assert sha(ROOT/(row['prior_qualification']+'-reviewed.json'))==row['qualification_digest']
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
         '--motion-label='+row['load']+'-C','--gate','--feedback','--reuse='+str(donor)]
    if side=='joint':cmd+=['--combined','--cycles']
    run=dict(directory=nm,index=row['index'],group_round=row['group_round'],phase='running',formal=True,group=row['group'],
             load=row['load'],design='C',variant='none',started=stamp(),pid=os.getpid())
    replace(STATE,run)
    with log.open('x') as out:
        process=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT)
        run.update(runner_pid=process.pid)
        replace(STATE,run)
        rc=process.wait()
    run.update(phase='needs_audit' if rc==0 else 'needs_review',ended=stamp(),returncode=rc)
    persist(receipt,run)
    replace(STATE,run)

def audit_record(row):
    trial,job,receipt,review=paths(row)
    nm=trial.name
    run=read(receipt)
    assert read(job)==row and run['formal'] and run['directory']==nm and not list(qemu_pids())
    release=read(trial/'exp_a/scene-release.json')
    assert release['guest_released'] and release['scene_released']
    assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
    m=read(trial/'measurement.json')
    start=read(trial/'formal-start.json')
    assert start['formal'] and start['kernel']==row['kernel'] and start['load']==row['load']
    assert start['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
    assert all(m[k]==v for k,v in row.items())
    module=importlib.import_module(row['audit_module'])
    audited=json.loads(json.dumps(module.review(trial,row),allow_nan=False))
    assert all(m[k]==v for k,v in audited.items())
    assert audited['status'] in ('completed','failed','stopped','interrupted') and audited['execution']
    assert audited['passed']==(run['returncode']==0)
    assert audited['checks']['continuous'] and audited['checks']['capture'] and audited['checks']['stall']
    if row['load']=='S4':
        assert audited['checks']['no_sleep'] and audited['checks']['original_load_shape']
    proof=dict(directory=nm,measurement=sha(trial/'measurement.json'),terminal=sha(receipt),
               trace=sha(trial/'trajectory.jsonl'),command_trace=sha(trial/'host-command-receipts.jsonl'),
               release=sha(trial/'exp_a/scene-release.json'),group=row['group'],**audited)
    persist(review,proof)
    result={k:row[k] for k in ['group','group_round','pair','order_in_pair','formal','attempt','load','directory',
                              'scenario','case','variant','design','index','kernel','protocol','profile','seed_image']}
    result.update(started=run['started'],ended=run['ended'],review=sha(review),
                  scene=start['scene'],**{k:audited[k] for k in ('passed','execution','capture','status','drift_mm',
                  'arrival_error_mm','navigation_s','stall_ms','age_at_submission_ms','commands','samples','counters','sar')})
    persist(trial/'result.json',result)
    matrix=read(MATRIX)
    cell=select(matrix,row)
    if cell['attempted']==row['group_round']-1:
        assert all(t.get('execution')!=result['execution'] and t.get('capture')!=result['capture']
                   for c in matrix['formal_cells'] if c['experiment']=='C' for t in c['trials'])
        cell['trials'].append(result)
        cell['attempted']+=1
        cell['passed' if result['passed'] else 'failed']+=1
        cell['missing']-=1
        matrix['updated']=run['ended']
        checks(W,matrix)
        replace(MATRIX,matrix)
    assert cell['attempted']==row['group_round'] and cell['trials'][-1]==result
    table=summarize(W)
    assert table['matrix_sha256']==sha(MATRIX)
    replace(W/'formal-coverage-audit.json',table)
    summary=dict(formal=True,phase='verified',index=row['index'],directory=nm,passed=result['passed'],
                 group=row['group'],load=row['load'],group_round=row['group_round'],variant='none',design='C',
                 matrix=sha(MATRIX),review=sha(review),result=sha(trial/'result.json'),ended=run['ended'])
    persist(OUT/('after-%02d.json'%row['index']),summary)
    replace(STATE,summary)
    print('archived',nm,result['status'],result['passed'],result['stall_ms'],result['drift_mm'],flush=True)
    return result


def run_one(row):
    matrix=read(MATRIX)
    prev=ORDER if row['index']==1 else OUT/('after-%02d.json'%(row['index']-1))
    assert sha(MATRIX)==read(prev)['baseline' if row['index']==1 else 'matrix']
    cell=select(matrix,row)
    trial,job,receipt,review=paths(row)
    if not receipt.exists():
        assert cell['attempted']==row['group_round']-1
        execute(row)
    result=audit_record(row)
    if not result['passed']:
        raise RuntimeError('Review archived failure before continuing '+row['directory'])

def main():
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--register-from')
    p.add_argument('--limit',type=int,default=1)
    p.add_argument('--preflight',action='store_true')
    args=p.parse_args()
    assert __debug__ and 1<=args.limit<=40
    os.umask(0o077)
    OUT.mkdir(exist_ok=True)
    if args.preflight:
        for load in ('idle','S4'):
            module,prep,measure,clock=adapters(load)
            assert callable(importlib.import_module(module.stem).review)
            assert callable(importlib.import_module(measure.stem).main)
            print(load,module.name,clock.name)
        print('matrix',summarize(W)['matrix_sha256'][:12])
        return
    with (W/'vision-section.lock').open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.register_from:
            with ExitStack() as stack:
                full_lock(stack)
                register(args.register_from)
        assert read(OUT/'registration.json')['order']==sha(ORDER)
        series=read(ORDER)['runs']
        count=0
        for row in series:
            marker=OUT/('after-%02d.json'%row['index'])
            if marker.exists():
                past=read(marker)
                assert past['directory']==row['directory'] and past['passed'] and past['result']==sha(B/row['directory']/'result.json')
                continue
            with ExitStack() as stack:
                full_lock(stack)
                run_one(row)
            count+=1
            if count>=args.limit:
                break
        if (OUT/'after-40.json').is_file():
            persist(OUT/'completed.json',dict(order=sha(ORDER),matrix=sha(MATRIX),count=40))
        print('newly reviewed',count,flush=True)


if __name__=='__main__':
    main()
