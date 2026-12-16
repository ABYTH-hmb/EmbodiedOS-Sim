"""Re-read validated reports and physical measurements without scheduling any trial. Run from the repository root."""
from pathlib import Path
import sys, json,hashlib
from collections import Counter
W=Path(__file__).resolve().parent
sys.path[:0]=[str(W.parents[2]/'scripts/bench'),str(W),str(W.parent/'D2-hwaccel-verification')]
import run_matched_pilot_drop_v1 as c,verify_matched_pilot_boot as guard,audit_pilotdrop_fail_13 as bad,cohort_coverage
from run_formal_motion import read,sha,persist

def check():
    assert __debug__ and W==c.W.resolve() and W.parents[2]==Path.cwd().resolve()
    mx=read(c.MATRIX)
    series=guard.schedule()['runs']
    done=read(c.OUT/'completed.json')
    assert done==dict(order=guard.INITIAL,supplement=guard.FIRST,sleep04=guard.SLEEP04,matrix=sha(c.MATRIX),rounds=20,failed=[13],injected=19)
    assert read(c.STATE)==read(c.OUT/'after-20.json') and read(c.STATE)['matrix']==done['matrix']
    assert len(series)==len(list(c.OUT.glob('after-*.json')))==20
    assert not mx['diagnostic_in_formal_denominator'] and mx['profile']=='matched-cohort-v1'
    names=['Opt2','Opt1+Opt2']
    current=c.checks(W,mx)
    fixed=read(W/'formal-coverage-audit.json')
    summary=c.summarize(W)
    assert {k:v for k,v in summary.items() if k!='observed'}=={k:v for k,v in fixed.items() if k!='observed'}
    assert summary['matrix_sha256']==sha(c.MATRIX)
    for g in names:
        cells=[v for v in mx['formal_cells']if v['group']==g]
        assert len(cells)==38 and all(t['missing']==0 for t in cells)
        stats={k:sum(t[k]for t in cells)for k in ('target','attempted','passed','failed','missing')}
        assert stats['attempted']==stats['target']==705 and stats['attempted']==stats['passed']+stats['failed']
        current[g].update(stats)
    path=c.H/'cohort-coverage.json'
    history=read(path)
    assert history['all_requested_trials_recorded'] and len(history['cohorts'])==3
    new=cohort_coverage.collect()
    assert new==history['cohorts'],'Reconcile historical coverage before proceeding'
    for hist in new:
        assert hist['complete_cells']==hist['planned_cells'] and all(v['planned']==v['observed']for v in hist['cells'].values())
    hcounts={r['group']:dict(conditions=r['complete_cells'],recorded=sum(v['observed']for v in r['cells'].values()))for r in new}
    print('verified matrix and historical coverage',current,hcounts,flush=True)
    ids=[]; workflows=[]; scenes=[]; evidence=[]; n=0; samples=0
    for i,row in enumerate(series,1):
        assert i==row['index'] and row['formal'] and row['group_round']==(i+1)//2
        root,job,receipt,marker=c.paths(row)
        assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
        if i==13:
            ann=bad.archived(row,mx)
            ev=bad.audit(row)
            assert ev['executions']==[] and ev['reconnect_s'] is None
            samples+=ev['clock_audit']['samples']
        else:
            ann=c.archived(row,mx)
            ev=c.verify(row,root)
            assert len(ev['executions'])==4 and ev['duplicate_violations']==0
            assert ev['grasp']==ev['executions'][1] and all(ev['checks'].values())
            n+=1
            samples+=ev['clock']['samples']
        review=read(c.OUT/(root.name+'-reviewed.json'))
        assert ev==review['evidence'] and sha(receipt)==review['terminal'] and sha(job)==review['job']
        terminal=read(root/'result.json')
        assert all(terminal[k]==v for k,v in ev.items())
        assert ann['passed']==terminal['passed']==terminal['injected']==(i!=13)
        assert ann['workflow']==ev['workflow']
        ids+=ev['executions']
        workflows.append(ev['workflow'])
        scenes.append(ev['scene'])
        evidence.append(dict(index=i,directory=root.name,marker=sha(marker),terminal=sha(root/'result.json'),proof=ann['review'],passed=ann['passed']))
        print('ok',i,row['group'],row['group_round'],ann['passed'],flush=True)
    assert len(set(ids))==len(ids)==76 and len(set(workflows))==len(set(scenes))==20 and n==19
    return dict(order=done,matrix=sha(c.MATRIX),coverage_audit=sha(W/'formal-coverage-audit.json'),cohort=sha(path),
                history=hcounts,current=current,F2=dict(formal=len(series),injected=n,workflows=len(workflows),
                unique_executions=len(ids),unique_scenes=len(set(scenes)),trajectory_samples=samples,records=evidence))
if __name__=='__main__':
    assert sys.argv[1:] in ([],['--seal'])
    v=check()
    if '--seal' in sys.argv:persist(c.OUT/'final-audit-v1.json',v)
    print('verified',v['matrix'],v['F2']['trajectory_samples'])
