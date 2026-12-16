"""Run one pre-registered matched motion round or audit its existing receipt."""
import argparse
import datetime as dt
import fcntl
import hashlib
import json
import math
import os
from contextlib import ExitStack
from pathlib import Path
import subprocess
import sys

import run_matched_motion as qualification
from run_matched_motion import WORK, Q, SCRIPT, BENCH, PROTO, PROFILE, DEST, sha, stamp, read
from audit_carry_windows import persist
from match_cohort_rounds import checks,save as replace
from summarize_formal_matrix import summarize

sys.path[:0]=[str(WORK),str(BENCH/'D2-hwaccel-verification')]
from run_s4_priority import inherited_slot
from run_live import qemu_pids

ROOT=DEST/'formal-v1'
ORDER=WORK/'matched-motion-formal-order.json'
MATRIX=WORK/'formal-matrix.json'
STATE=WORK/'matched-motion-state.json'
BASE=Q/'reviews'/'carry-reaction-v1-candidate'/'status-after-10.json'
CLOCK=WORK/'formal_motion_clock_v1.py'
PREP=WORK/'formal_motion_prepare_v1.py'
GROUPS={'independent':('Opt2','opt2-feedback'),'joint':('Opt1+Opt2','opt12-cycles')}
CASES={'A':'单段导航','E':'运动控制'}

def full_lock(scope):
    assert __debug__
    for key in ('design-s4-chain-dispatch','s4-dispatch','formal-live-series','formal-live'):
        fcntl.flock(scope.enter_context((WORK/(key+'.lock')).open('a')),fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert inherited_slot()==os.getpid() and not list(qemu_pids()) and not (Q/'priority.active').exists()

def render():
    """Change only registration, not warmup, call timing or guest configuration."""
    def one(text,left,right):
        assert text.count(left)==1,left
        return text.replace(left,right)
    clock=(WORK/'motion_clock_v1.py').read_text()
    clock=one(clock,'    trial_name="qual-"+measurement+"-"+trial_name','''    label,=[v.split("=",1)[1] for v in sys.argv[2:] if v.startswith("--motion-label=")]
    assert label in ("idle-A","idle-E","S4-A","S4-E") and 1<=n<=10
    trial_name="formal-motion-"+label+"-"+trial_name''')
    clock=one(clock,'spec["kind"]=="motion" and not spec["formal"]','''spec["kind"]=="motion" and spec["formal"]
        assert spec["group_round"]==n and spec["load"]+"-"+spec["design"]==label
        assert spec in read(w/"matched-motion-formal-order.json")["runs"]''')
    clock=one(clock,"run('motion_prepare_v1.py',guest)","run('formal_motion_prepare_v1.py',guest)")
    prep=(WORK/'motion_prepare_v1.py').read_text()
    prep=one(prep,'D2-qual-motion-','D2-formal-motion-')
    prep=one(prep,'and not row["formal"]','and row["formal"]')
    prep=one(prep,'record.update(formal=False,','record.update(formal=True,')
    for p,body in ((CLOCK,clock),(PREP,prep)):
        compile(body,str(p),'exec')
        if not p.exists():
            with p.open('x') as stream:stream.write(body)
        assert p.read_text()==body

def select(matrix,row):
    cell,=[x for x in matrix['formal_cells'] if x['group']==row['group'] and x['case']==row['case'] and x['load']==row['load']]
    assert cell['target']==10 and cell['variant']=='standard' and cell['experiment']==row['design']
    return cell


def register():
    assert sha(MATRIX)==read(BASE)['digest'] and not ORDER.exists()
    matrix=read(MATRIX)
    checks(WORK,matrix)
    archive=read(DEST/'idle-v1/index.json')
    validated={}
    for side,(group,variant) in GROUPS.items():
        for load in ('idle','S4'):
            for case in CASES:
                rows=[]
                for p in DEST.glob('D2-qual-motion-'+variant+'-r*-reviewed.json'):
                    proof=read(p)
                    if (proof['group'],proof['design'],proof['load'])!=(group,case,load):continue
                    assert not proof['formal'] and proof['verified']
                    assert all(sha(Path(k))==h for k,h in proof['sources'].items())
                    assert read(Q/'runs'/(proof['name']+'.json'))['passed']
                    if load=='idle':
                        assert sha(p)==archive['qualification'][proof['name']]
                    else:
                        assert proof['pressure']['duration']>0 and proof['pressure']['planned']>0
                    job=read(Q/'jobs'/(proof['name']+'.json'))
                    assert job['revision']=='nav-v5' and job['protocol']==PROTO and job['profile']==PROFILE
                    assert (job['vcpu'],job['mib'],job['solver_seconds'],job['batch_size'])==(1,4096,3,24)
                    for file,expected in job['source_sha256'].items():
                        if Path(file).name in ('run_matched_motion.py','native_matched_motion.py'):
                            # The two measurement versions are kept alongside their original receipts.
                            path=DEST/('idle-v1' if load=='idle'else 's4-v1')/Path(file).name
                            assert sha(path)==expected
                        else:
                            assert sha(Path(file))==expected
                    rows.append((job,sha(p)))
                assert len(rows)==1,(side,case,load)
                validated[(side,case,load)]=rows[0]
    render()
    hist=read(Q/'reviews'/'matched-navigation-control-history-v1.json')
    assert all(sha(Path(path))==value for path,value in hist['sources'].items())
    assert all(r['n']==10 and sha(BENCH/r['source'])==r['sha256']for r in hist['history'])
    paths=qualification.files()+[CLOCK,PREP,Path(__file__).resolve()]
    sources={str(file.relative_to(Path.cwd())):sha(file)for file in paths}
    runs=[]
    created=stamp()
    for case in ('A','E'):
        for load in ('idle','S4'):
            for n in range(1,11):
                sides=list(GROUPS)
                if (n+(case=='E')+(load=='S4'))%2==0:sides.reverse()
                for ix,side in enumerate(sides):
                    group,variant=GROUPS[side]
                    qualified,proof=validated[(side,case,load)]
                    td='D2-formal-motion-'+load+'-'+case+'-'+variant+'-r'+str(n)
                    row=dict(qualified,formal=True,registered=created,directory=td,index=len(runs)+1,
                             group_round=n,pair=n,side=side,order_in_pair=ix+1,source_sha256=sources,
                             qualification=qualified["directory"],qualification_digest=proof)
                    assert select(matrix,row)['missing']==10 and not (BENCH/td).exists()
                    assert not (Q/'jobs'/(td+'.json')).exists()
                    runs.append(row)
    assert len(set(r['directory'] for r in runs))==len(runs)==80
    ROOT.mkdir(exist_ok=True)
    persist(ROOT/'initial-matrix.json',matrix)
    persist(ORDER,dict(formal=True,profile=PROFILE,protocol=PROTO,baseline=sha(MATRIX),
        scope="10 separately reset rounds each of A navigation and E control per load and group. One isolated guest per round. No additional boxes.",
        runs=runs))
    persist(ROOT/'registered.json',dict(order=sha(ORDER),profile=PROFILE,baseline=sha(MATRIX),count=len(runs)))



def recs(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

def verify(row):
    q,w,digest=Q,WORK,sha
    name=row['directory']
    root=BENCH/name
    status=read(q/'runs'/(name+'.json'));m=read(root/'measurement.json');a=read(root/'motion-identifiers.json')
    before=read(root/'motion-before.json');after=read(root/'motion-after.json');st=read(root/'formal-start.json');raw=read(root/'motion-raw.json')
    release=read(root/'exp_a/scene-release.json')
    
    from audit_trajectory_clock import inspect
    import math
    from run_live import qemu_pids
    assert not list(qemu_pids()) and not (q/'priority.active').exists()
    spec=read(q/'jobs'/(name+'.json'))
    assert spec['profile']=='matched-cohort-v1' and spec['formal'] and spec['revision']=='nav-v5' and spec['calls']==1
    assert m['passed'] and all(m['checks'].values())and status['passed'] and status['returncode']==0
    assert all(m[k]==v for k,v in spec.items()) and all(digest(Path(k))==v for k,v in spec['source_sha256'].items())
    assert release['scene_released'] and release['guest_released'] and st['formal'] is True
    assert st['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
    trace=root/m["trace"];tr=recs(trace)
    assert inspect(trace)==m['clock'] and not m['clock']['requires_review'] and len(tr)==m['clock']['samples']
    assert all(e['instance_id']==st['scene'] and e['generation']==a['generation']for e in tr)
    assert a['execution_status']=='completed' and len(recs(root/'host-command-receipts.jsonl'))==m['physical_commands']
    assert math.isclose(math.dist(tr[-1]['base_pos'][:2],[0,.5])*1000,m['endpoint_mm'],abs_tol=1e-8)
    periods=m['periods']
    p=after['streams']
    loop,=[x for x in p['feedback'] if x.get('loop')=='navigation_feedback']
    assert periods['verified'] and periods['samples']==len(loop['samples']) and periods['io']['verified']
    assert sum(1 for x in loop['samples'] if x['finish_ns']-x['release_ns']>20000000)==periods['over_20ms']
    assert (spec['group']=='Opt1+Opt2')==(periods['jobs']==periods['samples'] and periods['reservations']>0)
    assert m['counter_delta']['jobs_completed']==len([x for x in p['scheduler'] if x.get('scope')=='control_period'])
    assert all(x['registered'] and x['unregistered'] for x in p['scheduler'] if x.get('scope')=='reservation')
    assert all(x['reaped'] for x in p['accel'])
    matrix=read(w/'formal-matrix.json')
    assert spec==row and status['formal'] and status['directory']==name
    cell,=[v for v in matrix['formal_cells']if v['group']==spec['group']and v['case']==spec['case']and v['load']==spec['load']]
    assert cell['attempted'] in (row['group_round']-1,row['group_round'])
    metrics=m['metric']
    if spec['design']=='A':
     assert raw['samples'][0]==metrics and metrics['execution_id']==a['execution_id'] and m['physical_commands']==1
    else:
     assert raw==metrics and m['physical_commands']==4 and len(a['abilities'])==2 and math.isfinite(metrics['rms_jerk_mps3'])
    paths=[root/f for f in ('formal-start.json','motion-raw.json','motion-identifiers.json','motion-events.json','motion-before.json','motion-after.json','host-command-receipts.jsonl','measurement.json','exp_a/scene-release.json')]
    paths.extend([trace,q/'runs'/(name+'.json'),q/'jobs'/(name+'.json')])
    out=dict(name=name,formal=True,verified=True,group=spec['group'],design=spec['design'],load=spec['load'],revision=spec['revision'],resources=st['resources'],execution=a['execution_id'],sampled=len(tr),hz=m['clock']['actual_hz'],endpoint=m['endpoint_mm'],metric={k:v for k,v in metrics.items()if k in ('ttfm_s','total_s','t_local_s','rms_jerk_mps3')},periods=periods,mechanisms=m['counter_delta'],elapsed=(dt.datetime.fromisoformat(status['ended'])-dt.datetime.fromisoformat(status['started'])).total_seconds(),debug_ids=[x['debug_id']for x in a['abilities']],sources={str(f):digest(f)for f in paths})
    if spec['design']=='E':
     end=tr[-1]['joints']
     jaw=[end[k+'_tote_clamp_joint'] for k in ('left','right')]
     arm=max(abs(end[k+'_arm_joint'+str(i)])for k in ('left','right')for i in range(1,8))
     out['physical']=dict(jaws_m=jaw,travel_max_rad=arm,confirmed=all(abs(v-.03)<=.003 for v in jaw)and arm<=.005)
     assert out['physical']['confirmed']
    if spec['load']=='S4':
        from native_s4_design_chain import pressure_streams
        from audit_full_s4 import common_activity
        from native_s4_route_block import call_pressure_windows
        assert spec['load']==st['load']=='S4' and spec['strict_s4_requested'] and st['strict_s4_requested']
        pv=read(root/'pressure-check.json')
        assert pv['verified'] and all(pv['checks'].values())
        streams=pressure_streams(root)
        assert set(streams)=={'cpu','planning','browser','buffer'}
        calls=[dict(invocation=a['execution_id'],begin_ns=a['nav_submit_ns'],end_ns=a['wait_end_ns']),*a['abilities']]
        assert pv['brackets']==call_pressure_windows(calls,streams)
        nav=common_activity(dict(execution_id=a['execution_id'],skill_name='semantic-navigation',submit_monotonic_ns=a['nav_submit_ns'],terminal_observed_monotonic_ns=a['wait_end_ns']),streams)
        assert nav['verified'] and json.loads(json.dumps(nav))==pv['navigation']
        assert a['reset_done_ns']<=a['pressure_ready_ns']<=a['begin_ns']<=a['nav_submit_ns']<=a['wait_begin_ns']<a['wait_end_ns']<=a['end_ns']
        assert read(root/'background-browser/host-power-event.json')['uninterrupted']
        assert len(pv['brackets'])==(3 if spec['design']=='E'else 1) and all(call['verified']for call in pv['brackets'])
        assert all(x['tote_observed'] and not x['left_contact'] and not x['right_contact']for x in tr)
        assert pv['foreground_jobs']==len(p['accel'])
        assert m['counter_delta']['accel_worker_grants']==pv['foreground_jobs']+pv['background_jobs']==m['counter_delta']['accel_worker_finishes']
        out['pressure']=dict(duration=nav['common_window_s'],background=pv['background_jobs'],foreground=pv['foreground_jobs'],bytes=nav['held_bytes'],cpu=nav['guest_cpu_s_by_worker'],planned=nav['background_planning_jobs'],edquot=nav['buffer_new_rejections'],browser=nav['browser'],inside=[{k:item['inside']for k,item in v['samplers'].items()} for v in pv['brackets']])
        assert len(nav['guest_cpu_s_by_worker'])==4 and nav['held_bytes']==[2097152]
        for f in [root/'pressure-check.json',root/'pressure-ready.json',root/'background-browser/host-power-event.json']+[root/('background-'+k)/file for k in streams for file in ('samples.jsonl','end.json','start.json')]:
         out['sources'][str(f)]=digest(f)
    else:
        assert st['load']=='idle' and not st['strict_s4_requested']
        assert not (root/'pressure-ready.json').exists()
    out.update(index=row['index'],group_round=row['group_round'],qualification_digest=row['qualification_digest'])
    return out



def finish(row):
    nm=row['directory']
    root=BENCH/nm
    run=read(Q/'runs'/(nm+'.json'))
    assert run['formal'] and read(Q/'jobs'/(nm+'.json'))==row
    assert not list(qemu_pids())
    release=read(root/'exp_a/scene-release.json')
    assert release['guest_released'] and release['scene_released']
    # Exceptions and incomplete records require review before any later round.
    if not run['passed']:
        raise ValueError('Preserve this attempt and diagnose the original terminal before continuing.')
    proof=verify(row)
    st=read(root/'formal-start.json')
    obs=read(root/'motion-identifiers.json')
    m=read(root/'measurement.json')
    result={key:row[key] for key in ('index','group','case','design','load','group_round','formal','directory','revision','pair','profile')}
    result.update(passed=True,experiment=row['design'],seed=st['seed'],boot_cpu_ram_acceleration=st['resources'],
        kernel_digest=row['kernel'],physical_scene=st['scene'],generation=obs['generation'],initial_mode=st['start_mode'],
        round=row['group_round'],box_in_chain=st['box_in_chain'],started=run['started'],ended=run['ended'],
        workflow=None,executions=[obs['execution_id']]+proof['debug_ids'],mechanism_counters=proof['mechanisms'],
        terminal_outcome=obs['execution_status'],trajectory=m['trace'],thresholds=row['controls'],evidence_directory=nm,
        measured=proof['metric'],endpoint_mm=proof['endpoint'],feedback=proof['periods']['samples'],over_20ms=proof['periods']['over_20ms'])
    matrix=read(MATRIX)
    cell=select(matrix,row)
    audit=ROOT/(nm+'-reviewed.json')
    prev=[v for c in matrix['formal_cells'] for v in c['trials'] if v['directory'].startswith('D2-formal-motion-') and v['directory']!=nm]
    assert len(prev)==row['index']-1 and all(set(r['executions']).isdisjoint(result['executions']) for r in prev)
    persist(audit,proof)
    result['review_sha256']=sha(audit)
    persist(root/'result.json',result)
    if cell['attempted']==row['group_round']-1:
        cell['trials'].append(result)
        cell['attempted']+=1
        cell['passed']+=1
        cell['missing']-=1
        matrix['updated']=stamp()
        checks(WORK,matrix)
        replace(MATRIX,matrix)
    assert cell['attempted']==row['group_round'] and cell['trials'][-1]==result
    table=summarize(WORK)
    assert table['matrix_sha256']==sha(MATRIX)
    replace(WORK/'formal-coverage-audit.json',table)
    summary=dict(formal=True,phase='verified',index=row['index'],directory=nm,passed=result['passed'],
        matrix=sha(MATRIX),review=sha(audit),result=sha(root/'result.json'),next_index=row['index']+1 if row['index']<80 else None)
    persist(ROOT/('after-%02d.json'%row['index']),summary)
    replace(STATE,summary)
    return summary

def execute(row):
    nm=row['directory']
    n=row['group_round']
    side=row['side']
    job=Q/'jobs'/(nm+'.json')
    receipt=Q/'runs'/job.name
    log=receipt.with_suffix('.log')
    trial=BENCH/nm
    guest=Path('/tmp')/('eos-'+nm[3:])
    assert not any(f.exists() for f in (trial,guest,job,receipt,log,ROOT/(nm+'-reviewed.json')))
    assert select(read(MATRIX),row)['attempted']==n-1
    pair=read(BENCH/read(WORK/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
    donor=Path('/tmp')/('eos-'+pair[side][3:])
    seed=read(Q/row['revision']/side/'seal.json')
    assert pair['matched'] and donor.is_dir() and seed['donor_trial']==pair[side]
    assert seed['verified'] and seed['navigation'] and seed['kernel']==row['kernel'] and seed['top_sha256']==row['seed_image']
    assert (row['solver_seconds'],row['vcpu'],row['mib'],row['batch_size'])==(3,1,4096,24)
    persist(job,row)
    cmd=[sys.executable,'-Bu',str(CLOCK),str(n),'--measure=motion','--motion-label='+row['load']+'-'+row['design'],
         '--gate','--feedback','--reuse='+str(donor)]
    if side=='joint':cmd+=['--combined','--cycles']
    run=dict(directory=nm,index=row['index'],phase='running',formal=True,group=row['group'],load=row['load'],
             design=row['design'],started=stamp(),pid=os.getpid())
    with log.open('x') as out:
        process=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT)
        run.update(runner_pid=process.pid)
        replace(STATE,run)
        rc=process.wait()
    release=trial/'exp_a/scene-release.json'
    measured=trial/'measurement.json'
    ok=bool(rc==0 and measured.is_file() and read(measured)['passed'] and release.is_file() and
            read(release)['guest_released'] and read(release)['scene_released'] and not list(qemu_pids()))
    run.update(phase='needs_audit' if ok else 'needs_review',passed=ok,returncode=rc,ended=stamp())
    persist(receipt,run)
    replace(STATE,run)


def main():
    if not __debug__:
        raise RuntimeError('Safety checks require Python assertions')
    os.umask(0o077)
    ap=argparse.ArgumentParser()
    action=ap.add_mutually_exclusive_group(required=True)
    action.add_argument('--stage',action='store_true')
    action.add_argument('--run',type=int)
    action.add_argument('--audit',type=int)
    args=ap.parse_args()
    with ExitStack() as scope:
        full_lock(scope)
        if args.stage:
            if not ORDER.exists():register()
            print(read(ROOT/'registered.json'))
            return
        registry=read(ROOT/'registered.json')
        assert sha(ORDER)==registry['order']
        order=read(ORDER)['runs']
        idx=args.run if args.run is not None else args.audit
        assert 1<=idx<=len(order)==80
        row=order[idx-1]
        assert row['index']==idx and row['formal'] and row['group']==GROUPS[row['side']][0]
        assert sha(DEST/(row['qualification']+'-reviewed.json'))==row['qualification_digest']
        assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
        matrix=summarize(WORK)
        if args.run is not None:
            previous=registry['baseline']
            if idx>1:
                last=read(ROOT/('after-%02d.json'%(idx-1)))
                assert last['next_index']==idx and read(STATE)==last and last['phase']=='verified'
                previous=last['matrix']
            else:
                assert not STATE.exists()
            assert matrix['matrix_sha256']==sha(MATRIX)==previous
            assert read(WORK/'formal-coverage-audit.json')['groups']==matrix['groups']
            execute(row)
        print(finish(row))

if __name__=='__main__':
    main()
