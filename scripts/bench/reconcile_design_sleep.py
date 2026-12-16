"""Reconcile a released, interrupted original-prompt run without repeating a valid formal slot."""
import argparse,datetime,fcntl,os,sys
from pathlib import Path
from audit_carry_windows import persist
from audit_trajectory_clock import inspect
from match_cohort_rounds import read, save, checks, PROFILE, SINGLE
from read_design_s3_progress import measure
from dispatch_design_s3_idle import dispatch

def qualify(work, name):
    root=work.parent/name
    reviews=work/'ce-validation/reviews'
    proof=read(reviews/(name+'-sleep-review.json'))
    release=read(root/'exp_a/scene-release.json')
    verdict=read(root/'design-formal.json')
    assert proof['directory']==name and proof['diagnostic_only'] and proof['no_resend']
    assert proof['submitted'] and [v['event'] for v in proof['observed_power_events']]==[42,1]
    assert release['guest_released'] and release['scene_released']
    assert verdict['submitted'] and verdict['formal'] and not verdict['passed']
    assert verdict['mode']=='single' and verdict['load']=='idle' and verdict['input_condition']=='design-verbatim'
    row,=verdict['rounds']
    assert row['terminal']=='failed' and row['workflow']==proof['workflow']
    folder=root/'box-01/transport/round-01'
    raw=read(folder/'result.json')['s3_live_ai']
    assert raw['workflow_id']==row['workflow'] and raw['status']=='failed'
    assert raw['prompt']==read(work/'s3-prompt-provenance.json')['design'] and raw['model']=='deepseek-flash'
    assert row['checks']['hardware_released'] and row['checks']['exact_input']
    clock=inspect(folder/'s3-trajectory.jsonl')
    assert clock['requires_review'] and proof['jump'] in clock['clock_anomalies']
    assert proof['jump']['difference_s']>1
    assert read(reviews/(name+'-matched-s3.json'))['boxes'][0]['clock']==clock
    return verdict,clock

def prepare(work,name,apply):
    prev,clock=qualify(work,name)
    order=read(work/'design-native-idle-series-order.json')
    table=read(work/'formal-matrix.json')
    assert table['profile']==order['profile']==PROFILE and not table['diagnostic_in_formal_denominator']
    assert read(work/'design-native-idle-series-state.json')['phase']=='needs_trial_review'
    assert read(work/'design-native-idle-series-state.json')['directory']==name
    checks(work,table)
    spec,=[s for s in order['runs']if s['directory']==name]
    assert all(prev.get(k)==v for k,v in spec.items())
    cell,=[c for c in table['formal_cells'] if c['group']==spec['group'] and c['case']==SINGLE and c['load']=='idle']
    assert cell['target']==5 and len(cell['trials'])==cell['attempted']==spec['pair']
    old,=[r for r in cell['trials'] if r['directory']==name]
    assert not old['passed'] and old['group_round']==spec['pair']
    idx=order['runs'].index(spec)
    assert all(not (work.parent/r['directory']).exists()for r in order['runs'][idx+1:])
    new=name+'-a2'
    assert not any(t.exists() for t in [work.parent/new,Path('/tmp')/('eos-'+new[3:]),work/(new+'.series.log')])
    assert not spec.get('attempt') and not any(x['directory']==new for x in order['runs'])
    if not apply:
        print('verified interruption',name,'replacement in same slot',new,flush=True)
        return
    archive=work/'ce-validation/reviews'/(name+'-clock-retirement')
    archive.mkdir()
    for path in ('formal-matrix.json','design-native-idle-series-order.json','design-s3-coverage.json','design-native-idle-series-state.json'):
        persist(archive/path,read(work/path))
    stamp=datetime.datetime.now().astimezone().isoformat()
    reason=dict(observed=stamp,trial=old,registration=spec,clock=clock,
                reason='host_sleep_during_workflow',receipt=name+'/design-formal.json',
                replacement=new,submitted=True,failed=True,formal_metrics=False)
    persist(archive/'retirement.json',reason)
    table.setdefault('diagnostic_trials',[]).append(reason)
    cell['trials'].remove(old)
    cell['attempted']=len(cell['trials'])
    cell['failed']=cell['attempted']-cell['passed']
    cell['missing']=cell['target']-cell['attempted']
    table['updated']=stamp
    order['runs'][idx]=dict(spec,directory=new,attempt=2,clock_exclusion_of=name)
    checks(work,table)
    assert cell['failed']>=0 and cell['passed']==sum(x['passed'] for x in cell['trials'])
    save(work/'design-native-idle-series-order.json',order)
    save(work/'formal-matrix.json',table)
    save(work/'design-s3-coverage.json',measure(work))
    assert read(work/'formal-matrix.json')==table and read(work/'design-native-idle-series-order.json')==order
    print('archived original and registered same slot',new,flush=True)

if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory')
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    work=Path('build/bench/D2-opt2-integration').resolve()
    if not args.apply:
        prepare(work,args.directory,False)
    else:
        sys.path.insert(0,str(work.parent/'D2-hwaccel-verification'))
        from run_live import qemu_pids
        with (work/'design-native-idle-series.lock').open('a')as owner, (work/'formal-live-series.lock').open('a')as series, (work/'formal-live.lock').open('a')as scene:
            fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
            fcntl.flock(series,fcntl.LOCK_EX)
            fcntl.flock(scene,fcntl.LOCK_EX)
            assert not list(qemu_pids())
            prepare(work,args.directory,True)
        dispatch(work)
