"""Advance only unsubmitted matched S4 fixed rounds after both paired, same-seed qualification checks."""
import argparse, datetime, fcntl, hashlib, json, sys
from pathlib import Path
from audit_carry_windows import persist
from audit_matched_s2 import audit
from match_cohort_rounds import checks, save
from stage_s2_locate_seed import FAILED, read
from stage_s2_load_seed import VARIANT

def require(value, msg):
    if not value:
        raise ValueError(msg)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def preflight(w):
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
        require((cell['attempted'],cell['target'],cell['passed'])==(3,10,2),'Already advanced or unexpected formal tally')
        require(sorted(r['group_round']for r in cell['trials'])==[1,2,3],'Unexpected trial identifiers')
    keys=[r for r in fixed['runs']if r['formal'] and r.get('option')=='--s4-full' and r['group_round']>=4]
    require(len(keys)==14 and {(r['group'],r['group_round'])for r in keys}=={(g,i)for g in groups for i in range(4,11)},'Incorrect remaining schedule')
    for r in keys:
        name=r['directory']
        require(r in prior['runs'] and r['clearance_repair']=='placement-commit' and 'locate_seed' not in r,'Order mismatch')
        require(not any(f.exists()for f in (parent/name,Path('/tmp')/('eos-'+name[3:]),w/(name+'.priority.log'))),'Existing trial '+name)
    stamps={}
    waiting=[]
    verified={}
    for row in reg:
        name=row['directory']
        trial=parent/name
        file=reviews/(name+'-qualification-method.json')
        require(not row['formal'] and row in fixed['runs'] and row in prior['runs'] and row['locate_seed']==VARIANT,'Inconsistent registration')
        if not file.is_file():
            waiting.append(name)
            continue
        evidence=read(file)
        require(evidence.get('qualification_verified') is True and evidence.get('formal') is False,'Qualification incomplete '+name)
        require(evidence==audit(trial,w,qualification=True),'Saved audit mismatch '+name)
        if row['load']=='S4':
            overlap=read(trial/'s4-overlap.json')
            require(all(overlap[k]for k in ('verified','strict_s4_verified','same_settings','same_disk','same_virtualization','same_runtime','physical_pass')),'Unmatched S4 or interference '+name)
            require(row['baseline']==next(t['directory']for t in reg if t['group']==row['group'] and t['load']=='idle'),'Wrong idle control')
        stamps[name]=sha(file)
        verified[(row['group'],row['load'])]=row
    if waiting:return dict(ready=False,waiting=waiting,checked=list(stamps)),None
    prereqs=[]
    for row in reg:
        name=row['directory']
        prereqs.extend([[name+'/priority-verdict.json','passed',True],
                         [name+'/exp_a/scene-release.json','guest_released',True],
                         ['D2-opt2-integration/ce-validation/reviews/'+name+'-qualification-method.json','qualification_verified',True]])
    change={}
    for r in keys:
        g=r['group']
        idle,loaded=verified[g,'idle'],verified[g,'S4']
        require(loaded['seed_image']==idle['seed_image'] and loaded['batch_size']==r['batch_size'] and loaded['strict_s4_requested']==r['strict_s4_requested'],'Resources changed')
        require(set(loaded['audits'])==set(r['audits']+['audit_s2_locate_depth','audit_route_commit']),'Audit set mismatch')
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
    return dict(ready=True,review_sha256=stamps,changes=list(change),retained_formal_rounds=[1,2,3]),[fixed,prior]

def apply(w, *, wait_for_scene=False):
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
        result,values=preflight(w)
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
    a=parser.parse_args()
    if a.wait_for_scene and not a.apply:
        parser.error('--wait-for-scene requires --apply')
    w=Path('build/bench/D2-opt2-integration').resolve()
    if a.wait_for_scene:
        require(preflight(w)[0]['ready'], 'Qualification receipts incomplete before wait')
    print(json.dumps(apply(w, wait_for_scene=a.wait_for_scene) if a.apply else preflight(w)[0]))
