"""Retire one witnessed host sleep in the formal F1 window. Never repeat the old request."""
import os,sys,fcntl,datetime,json
from pathlib import Path
from contextlib import ExitStack
import resume_loaded_stop_v11 as old
from resume_loaded_stop_v11 import c,W,sha,read,persist,stamp,PROTOCOL_SHA
from audit_trajectory_clock import inspect
from native_loaded_stop import stop_metrics,carrying,xy_mm

ROOT=c.OUT/'sleep-08'
MANIFEST=ROOT/'replacement.json'
DIAG=ROOT/'retirement.json'
def lines(p):
    return [json.loads(x)for x in p.read_text().splitlines()if x.strip()]

def audit():
    assert __debug__ and sha(c.ORDER)==read(c.OUT/'registration.json')['order']==PROTOCOL_SHA
    row=read(c.ORDER)['runs'][7]
    assert row['index']==8 and row['group']=='Opt2' and row['group_round']==4 and row['formal']
    root,job,receipt,marker=c.paths(row)
    assert read(job)==row and all(sha(Path(k))==v for k,v in row['source_sha256'].items())
    run=read(receipt)
    assert run['directory']==root.name==row['directory'] and run['returncode']==1 and run['phase']=='needs_review'
    assert sha(root/'measurement.json')=='94f678b30709eb13c67d43aaa2724927f69711c0c29152275b5bab9082fe259b'
    m=read(root/'measurement.json')
    assert m['injected'] and not m['passed'] and m['trigger_verified'] and m['final_status']=='stopped'
    assert m['hold_confirmed'] and m['session_verified'] and m['atomic_verified'] and m['journal_verified'] and all(m['checks'].values())
    assert m['executions'][2]==m['execution_id'] and len(set(m['executions']))==3
    scene=read(root/'formal-start.json')['scene']
    release=read(root/'exp_a/scene-release.json')
    assert release['scene_released'] and release['guest_released'] and release['retired_scene']==scene
    p=read(root/'host-power.json')
    assert p['verified'] and not p['uninterrupted'] and [v['id']for v in p['events']]==[42,1]
    for e in p['events']:
        ts=datetime.datetime.fromisoformat(e['utc'][:26]+'+00:00').timestamp()*1e9
        assert p['begin_unix_ns']<=ts<=p['end_unix_ns']
    box=root/'loaded-stop'
    clock=inspect(box/'carry.jsonl')
    assert clock==read(box/'clock.json') and clock['requires_review'] and not inspect(box/'approach-grasp.jsonl')['requires_review']
    jump,=clock['clock_anomalies']
    assert jump['difference_s']>800
    samples=lines(box/'carry.jsonl')
    assert all(t['generation']==m['generation']and t['instance_id']==scene for t in samples)
    z0=read(box/'before.json')['initial_z']
    ids=[read(box/('step-%d-ack.json'%k))['execution']for k in (1,2,3)]
    assert m['executions']==ids and all(v['status']=='completed'for v in m['preparation'])
    for k in (1,2,3):
        assert read(box/('step-%d-intent.json'%k))['request'].startswith(root.name+'-')
    intent=read(box/'stop-intent.json')
    reply=read(box/'stop-response.json')
    assert ids[2]==intent['execution']==reply['execution'] and intent['moving']
    trigger,=[t for t in samples if t['t_ns']==intent['trigger_ns']]
    assert xy_mm(samples[0],trigger)==intent['distance_mm']>5 and carrying(trigger,z0)
    mo=stop_metrics(samples,reply['request_ns'],z0)
    assert mo==m['motion'] and mo['continuous_hold'] and mo['loaded_final'] and mo['loaded_on_hold']
    assert samples[jump['before_line']-1]['t_ns']>mo['hold_ns'] and samples[-1]['in_hold']
    ack=read(box/'stop-outcomes.json')[-1]
    assert ack['safe'] and ack['state']=='hold' and ack['execution']==ids[2] and not ack['requires_intervention']
    guest={r['Part']:r for r in read(root/'guest-stop-timing.json')}
    assert guest['pilot']['ID']==guest['server']['ID']==ids[2]
    host,=[r for r in lines(root/'host-stop-timing.jsonl')if r['Part']=='stop_command']
    assert host['ID']==guest['mujoco']['ID']==guest['execution']['ID']+':command' and guest['motionWorker']['ID']==guest['execution']['ID']
    src,=[r for r in lines(root/'host-command-receipts.jsonl')if r['command']==host['ID']]
    assert src['scene']==host['scene']==scene and src['generation']==host['generation']==m['generation']
    assert reply['request_ns']<=host['At']['effect']<=mo['hold_ns']
    before=read(box/'before.json')['counters']
    after=read(box/'after.json')
    assert all(after[k]-before[k]==v for k,v in m['counts'].items())
    assert m['counts']['accel_worker_grants']==m['counts']['accel_worker_finishes']>0 and not read(box/'scheduler-window.json')
    assert m['counts']['vision_frame_accepts']>0 and m['counts']['buffer_imported_objects']>0
    assert read(root/'seed-storage.json')['top_sha256']==row['seed_image']
    files=[x for x in box.iterdir() if x.is_file()]+[root/k for k in ('formal-start.json','guest-stop-db.json','guest-stop-timing.json','host-stop-timing.jsonl','host-command-receipts.jsonl','measurement.json','exp_a/scene-release.json','host-power.json','studio-session.json')]
    return dict(registration=row,receipt=root.name+'/measurement.json',trial=dict(directory=root.name,formal=True,group=m['group'],group_round=4,passed=False,executions=ids),submitted=True,failed=True,formal_metrics=False,reason='host_sleep_during_workflow',diagnostic_only=True,no_resend=True,verified=run,
        clock=clock,observed_power_events=p['events'],trigger_mm=intent['distance_mm'],hold_confirmed=True,
        effect_ms=(host['At']['effect']-reply['request_ns'])/1e6,counts=m['counts'],hold_before_jump=True,raw_motion=mo,
        files={str(f.relative_to(root)):sha(f)for f in files},replacement=root.name+'-a2',previous=sha(c.OUT/'after-07.json'))

def register(d):
    assert not ROOT.exists() and read(c.STATE)==d['verified']
    assert sha(c.MATRIX)==read(c.OUT/'after-07.json')['matrix']==read(W/'formal-coverage-audit.json')['matrix_sha256']
    mat=read(c.MATRIX)
    c.checks(W,mat)
    assert not mat['diagnostic_in_formal_denominator'] and c.select(mat,'Opt2')['attempted']==3
    series=read(c.ORDER)
    for row in series['qualification']+series['runs'][:7]:old.archived(row,mat)
    for row in series['runs'][8:]:
        assert not any(p.exists()for p in c.paths(row))
    origin=d['registration']
    assert not c.paths(origin)[3].exists()
    assert not (c.paths(origin)[0]/'result.json').exists()
    replacement=d['replacement']
    assert not any(p.exists()for p in c.paths(dict(origin,directory=replacement)))
    assert not (Path('/tmp')/('eos-'+replacement[3:])).exists()
    py=W/'loaded_stop_v11_clock_08_a2.py'
    base=Path(origin['clock']).read_text()
    assert not py.exists()
    a="    trial_name=(\"formal-\" if is_formal else \"qual-\")+\"loadedstop-v11-\"+trial_name"
    b='        assert spec==read(w/"matched-loaded-stop-order-v11.json")["runs" if is_formal else "qualification"][spec["index"]-1]'
    assert base.count(a)==base.count(b)==1
    source=base.replace(a,a+'''+"-a2"
    assert is_formal and not combined and n==4 and attempt==1''').replace(b,'''        assert spec==read(w/"ce-validation/reviews/matched-loaded-stop-v11/sleep-08/replacement.json")
        assert spec["attempt"]==2 and spec["index"]==8 and spec["directory"]==tag
        orig=read(w/"matched-loaded-stop-order-v11.json")["runs"][7]
        assert tag==orig["directory"]+"-a2" and all(spec[k]==v for k,v in orig.items() if k not in ("directory","clock","source_sha256","attempt","registered"))''')
    compile(source,str(py),'exec')
    ROOT.mkdir()
    with py.open('x') as fp:fp.write(source)
    d['observed']=stamp()
    persist(ROOT/'before.json',mat)
    persist(DIAG,d)
    hashes=dict(origin['source_sha256'])
    hashes.update({str(p):sha(p)for p in [py,DIAG,Path(__file__).resolve()]})
    row=dict(origin,directory=replacement,clock=str(py),registered=d['observed'],attempt=2,source_sha256=hashes,diagnostic=sha(DIAG))
    persist(MANIFEST,row)
    mat['diagnostic_trials'].append(d)
    mat['updated']=d['observed']
    c.checks(W,mat)
    c.replace(c.MATRIX,mat)
    summary=c.summarize(W)
    assert summary['matrix_sha256']==sha(c.MATRIX)
    c.replace(W/'formal-coverage-audit.json',summary)
    persist(ROOT/'registration.json',dict(order=PROTOCOL_SHA,original=origin['directory'],diagnostic=sha(DIAG),manifest=sha(MANIFEST),matrix=sha(c.MATRIX)))
    print('registered',sha(ROOT/'registration.json'),sha(MANIFEST))

if __name__=='__main__':
    os.umask(0o077)
    with ExitStack()as lock:
        lease=lock.enter_context((W/'loaded-stop-section.lock').open('a'))
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        c.full_lock(lock)
        d=audit()
        print(d['trial'],d['effect_ms'],d['clock']['clock_anomalies'],d['counts'])
        if sys.argv[1:]==['--register']:register(d)
