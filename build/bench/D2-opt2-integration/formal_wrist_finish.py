from formal_wrist_runner import *
from match_cohort_rounds import checks
from summarize_formal_matrix import summarize

def finish(row):
    nm=row['directory'];i=row['index'];td=BENCH/nm
    assert not list(qemu_pids()) and read(Q/'jobs'/(nm+'.json'))==row
    run=read(Q/'runs'/(nm+'.json'))
    rel=read(td/'exp_a/scene-release.json')
    assert run['formal'] and run['passed'] and run['returncode']==0 and rel['guest_released'] and rel['scene_released']
    m=read(td/'measurement.json');raw=read(td/'wrist-raw.json')
    assert isinstance(m['calls'],list) and len(m['calls'])==row['calls']==1
    assert all(m[k]==v for k,v in row.items() if k!='calls') and m['passed'] and all(m['checks'].values())
    assert m['original']==raw and raw['round']==row['group_round'] and raw['physical_success']
    assert raw['requested_offset_rad']==row['controls']['offset_rad']
    assert m['common']['verified'] and not m['clock']['requires_review']
    call,=m['calls'];per=call['periods']
    assert call['verified'] and call['invocation']==raw['debug_id'] and per['executed'] and per['verified']
    assert per['native_periods']==m['counts']['jobs_completed']==(per['executed'] if row['side']=='joint' else 0)
    result={k:row[k] for k in ('group','case','directory','index','group_round','load','formal','pair')}
    result.update(passed=True,raw=raw,periods=per,counts=m['counts'],common=m['common']['common_window_s'],source=sha(td/'measurement.json'))
    mat=read(MATRIX);c=select(mat,row)
    persist(td/'result.json',result)
    if c['attempted']==row['group_round']-1:
        assert not any(v['raw']['debug_id']==raw['debug_id'] for v in c['trials'])
        c['trials'].append(result)
        c['attempted']+=1;c['passed']+=1;c['missing']-=1
        mat['updated']=stamp()
        checks(WORK,mat)
        replace(MATRIX,mat)
    assert c['trials'][-1]==result
    replace(WORK/'formal-coverage-audit.json',summarize(WORK))
    state=dict(index=i,directory=nm,formal=True,phase='verified',matrix=sha(MATRIX),next_index=i+1 if i<60 else None,result=sha(td/'result.json'))
    persist(ROOT/('after-%02d.json'%i),state)
    replace(STATE,state)
    return result

