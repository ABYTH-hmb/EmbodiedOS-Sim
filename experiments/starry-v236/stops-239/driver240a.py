import os,sys,subprocess,json,hashlib,re,datetime,shutil,stat,collections,math,fcntl,contextlib,statistics,csv
from pathlib import Path
B=Path('build/bench'); W=B/'D2-opt2-integration'; pc=W/'postcompare';s=Path('scripts/bench');dc=Path('docs')
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
sys.path[:0]=[str(s),str(W),str(pc)]
import run_formal_motion as fm
def stamp():return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def write_once(p,t):
 data=(t if isinstance(t,str)else json.dumps(t,ensure_ascii=False,indent=2)+'\n').encode()
 if not p.exists():
  with p.open('xb')as f:f.write(data)
 assert p.read_bytes()==data
def atomic(p,t):
 import tempfile
 with tempfile.NamedTemporaryFile(dir=p.parent,mode='w',encoding='utf8',delete=False)as file:
  json.dump(t,file,indent=2,ensure_ascii=False);file.write('\n')
 Path(file.name).replace(p)
def lines(p,begin=0,end=None):
 return '\n'.join(f'{i} {l}'for i,l in enumerate(p.read_text().splitlines(),1)if i>=begin and (not end or i<=end)and not re.search('(?i)token|api_key|auth|sk-|secret|password',l))
seal=read(W/'ce-validation/reviews/matched-pilot-drop-v1/reports-verified-v1.json')
def sel(d,keys):return {k:d[k]for k in keys.split() if k in d}
import run_matched_loaded_stop_v11 as ll
import stage_stream_pair_v120 as pair
import stage_invariant_tsc_mc238 as launch
H=pc/'loaded-v240a'
ll.OUT=H.resolve()
ll.STATE=(H/'trial-state.json').resolve()
ll.ORDER=(W/'postcompare-loaded-v240a-order.json').resolve()
ll.pair_stage=pair
MATRIX=ll.MATRIX
paths=ll.paths
persist=ll.persist
replace=ll.replace
STATE=ll.STATE
stamp=ll.stamp
Q=ll.Q
def execute(row):
    trial,job,receipt,mark=paths(row)
    nm=trial.name
    log=receipt.with_suffix('.log')
    guest=Path('/tmp')/('eos-'+nm[3:])
    assert not any(p.exists() for p in (*paths(row),log,guest))
    assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
    side=row['side']
    pair=read(ll.B/read(ll.W/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
    donor=Path('/tmp')/('eos-'+pair[side][3:])
    seed=read(Q/row['revision']/side/'seal.json')
    assert pair['matched'] and donor.is_dir() and seed['donor_trial']==pair[side]
    assert seed['verified'] and not seed['navigation'] and seed['kernel']==row['parent_kernel'] and seed['top_sha256']==row['parent_image']
    from bind_mc240a import verify
    from measurement_kernel import inode_reader_kernel
    original=inode_reader_kernel(ll.W,side,seed,pair['kernel'])
    v,k=verify(ll.W,row,seed,original)
    assert sha(k)==row['kernel'] and v['top_sha256']==row['seed_image']
    assert (row['solver_seconds'],row['vcpu'],row['mib'])==(3,2,4096)
    persist(job,row)
    cmd=[sys.executable,'-Bu',row['clock'],str(row['group_round']),'--measure=loadedstop',
         '--gate','--feedback','--reuse='+str(donor)]
    if row['formal']:
        cmd+=['--loaded-formal']
    if side=='joint':
        cmd+=['--combined','--cycles']
    run=dict(directory=nm,index=row['index'],group_round=row['group_round'],phase='running',formal=row['formal'],
             group=row['group'],load=row['load'],design='F',started=stamp(),pid=os.getpid())
    replace(STATE,run)
    with log.open('x') as out:
        proc=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT)
        run.update(runner_pid=proc.pid)
        replace(STATE,run)
        rc=proc.wait()
    run.update(phase='needs_audit' if rc==0 else 'needs_review',ended=stamp(),returncode=rc)
    persist(receipt,run)
    replace(STATE,run)


def inspect134(row):
 t=audit_loaded(row)
 d=ll.paths(row)[0];box=d/'loaded-stop'
 launch.launch_identity(read(d/'qemu-identity.json'))
 rate=launch.ratio_bounds(read(box/'vision-window.json'),read(box/'gate-window.json'))
 p=next(z['At']for z in read(d/'guest-stop-timing.json') if z['Part']=='pilot')
 k=['profileRegistered','profileBeforeReadStart','profileBeforeReadEnd','lookupEnter','actions','accountingEnter','profileAfterReadStart','profileAfterReadEnd','accountingDone','releaseStart','releaseDone','profileReleased','profileUnbound','dispatch']
 ok=all(z in p for z in k)and all(p[i]<=p[j]for i,j in zip(k,k[1:]))
 ok=ok and p['profileBeforeExhaust']==p['profileAfterExhaust']and p['oneQuery']==1 and p['queryCPU']>0 and p['skillPinned']==p['actionReturned']
 t.update(rate=rate,clock_cpu='host,+invtsc',mechanism77=ok,budget_delta=p['profileAfterExhaust']-p['profileBeforeExhaust'],budget_cpu_ms=(p['profileAfterCPU']-p['profileBeforeCPU'])/1e6,read_ms=(p['profileAfterReadEnd']-p['profileAfterReadStart'])/1e6,unregister_ms=(p['releaseDone']-p['releaseStart'])/1e6,lookup_cpu_ms=p['queryCPU']/1e6)
 t['accepted134']=bool(t['strict']and ok and t['both']==t['carry_n']and t['min_lift_mm']>0 and rate['consistent'])
 return t
def audit_loaded(row):
 d,job,receipt,mark=ll.paths(row)
 z=read(mark);box=d/'loaded-stop';res=read(d/'result.json');tr=read(d/'guest-stop-timing.json')
 proof=ll.OUT/(d.name+'-reviewed.json')
 assert not list(fm.qemu_pids()) and read(job)==row and z['phase']=='verified' and z['matrix']==seal['matrix']==sha(ll.MATRIX)
 assert sha(proof)==z['review']==res['review']and sha(receipt)==z['receipt'] and z['result']==sha(d/'result.json')
 assert all(sha(d/k)==v for k,v in read(proof)['files'].items())
 m=read(d/'measurement.json'); evidence=ll.inspect_physical(d,m)
 evidence['checks'].update(continuous=True,moving=m['trigger_verified'],accel=evidence['checks']['mechanisms'])
 assert evidence==read(proof)['evidence']
 assert z['execution']==res['execution']==res['executions'][-1] and res['paired']and res['session_verified']and res['atomic_verified']
 assert res['formal']==read(d/'formal-start.json')['formal']==row['formal']
 assert res['seed_image']==row['seed_image'] and res['kernel']==row['kernel']
 assert read(d/'kernel-transition.json')['observed']==row['kernel']==read(d/'formal-start.json')['kernel']
 assert read(d/'seed-storage.json')['top_sha256']==row['seed_image']
 assert read(d/'runtime-clearance-version.json')['joint_frame']=={'app': 'fa40a728c9598cbe15bfd18d3a12f9185ecb5d48ae597e10c834389d747834ad', 'response': '91439c117d79490a6068fffdc52c868ec7ed80e6e0463f64f8788a80c0e33e73'}
 assert read(d/'runtime-clearance-version.json')['stream_submit']=='73c5248fb971406ee9b15d3bf8c427252c9b653024510d0138522929f4faddc5'
 assert read(d/'runtime-clearance-version.json')['runtime_clearance_pair']==sha(s/'runtime_stream_pair_v120.py')
 a={t['Part']:t for t in tr}
 assert len(a)==len(tr)
 w=a['motionWorker']['At'];p=a['pilot']['At'];f=a['afForward']
 assert f['ID']==a['motionWorker']['ID']==a['execution']['ID'] and f['noDelay']==f['attempts']==1 and f['noDelayRC']==f['rc']==0
 assert w['singleSlot']==1 and w['workerTID']==w['takeTid']==a['motionWorker']['tid']!=w['producer']==w['producerEnd']
 assert w['niceBefore']==0 and w['niceAfter']==w['niceEnd']==-5
 assert p['profileTID']==p['profileEndTID'] and p['profileRegisterErr']==p['profileReleaseErr']==0
 assert p['writerMatchedAtEntry']==p['writerChanged']==p['writerMode']==1 and p['writerTID']==p['writerReturnTID']
 assert (p['writerStartNice'],p['writerBoost'],p['writerRestored'])==(0,-5,0)
 assert p['writerCPUStart']<=p['writerCPUEnd']and p['writerStart']<=p['writerEnd']
 def samples(name):return [json.loads(t)for t in (box/(name+'.jsonl')).read_text().splitlines()if t.strip()]
 grasp=samples('approach-grasp');carry=samples('carry');h=read(box/'before.json')['initial_z']
 ct=lambda trace:sum(bool(t['left_contact']and t['right_contact'])for t in trace)
 minlift=min(t['tote_pos'][2]-h for t in carry)*1000
 success=z['passed'] and all(z['checks'].values())and max(z['stop_mm'],z['peak_after_hold_mm'],z['hold_mm'])<5
 return dict(**sel(z,'directory result execution started ended stop_mm peak_after_hold_mm hold_mm ack_ms effect_ms group_round formal paired passed review'),**sel(res,'counts executions final_status final_lift_mm stability_ms trigger_distance_mm'),strict=success,carry_n=len(carry),both=ct(carry),grasp_n=len(grasp),grasp_both=ct(grasp),max_lift_mm=(max(t['tote_pos'][2]for t in grasp)-h)*1000,min_lift_mm=minlift,writer=p['writerTID'],writer_ms=(p['writerEnd']-p['writerStart'])/1e6,writer_cpu_ms=(p['writerCPUEnd']-p['writerCPUStart'])/1e6,lead_ms=(p['entry']-p['writerEnd'])/1e6,worker=w['workerTID'],dispatch_ms=(w['wake']-w['queued'])/1e6,elapsed_s=(datetime.datetime.fromisoformat(z['ended'])-datetime.datetime.fromisoformat(z['started'])).total_seconds())
def review_only(row):
    from run_matched_loaded_stop_v11 import paths,qemu_pids,inspect_physical,pair_stage,OUT,persist,PROTOCOL,CASE,MATRIX,STATE,replace
    root,job,receipt,marker=paths(row)
    run=read(receipt)
    assert not list(qemu_pids()) and run['directory']==root.name and run['formal']==row['formal']
    assert read(job)==row and all(sha(Path(k))==v for k,v in row['source_sha256'].items())
    release=read(root/'exp_a/scene-release.json')
    assert release['guest_released'] and release['scene_released']
    result=read(root/'measurement.json')
    assert result['directory']==root.name and result['formal']==row['formal']
    assert 'error' not in result, 'Audit original receipts only. Incomplete or ambiguous trial.'

    assert all(result.get(k)==v for k,v in row.items() if k!='sample_hz')
    assert result['passed']==(run['returncode']==0)
    power=read(root/'host-power.json')
    assert power['verified'] and power['uninterrupted']
    evidence=inspect_physical(root,result)
    assert release['retired_scene']==evidence['scene']
    result.update(evidence)
    result['checks']['continuous']=True
    result['checks']['moving']=result['trigger_verified']
    result['checks']['accel']=result['checks']['mechanisms']
    seed=read(root/'seed-storage.json')
    assert seed['pair_revision']==row['stop_variant'] and seed['top_sha256']==row['seed_image']
    assert seed['pair_parent']==row['parent_image'] and seed['pair_builder']==sha(Path(pair_stage.__file__))
    traces={v['Part']:v for v in read(root/'guest-stop-timing.json')}
    sv=traces['server']['At']
    keys=('httpEnter','targetLocated','projectAuthorized','entry','admissionStart','admitted','reload','reloaded','identityConfirmed','save','send','return')
    routed=all(k in sv for k in keys) and all(sv[a]<=sv[b] for a,b in zip(keys,keys[1:]))
    pilot=traces['pilot']['At']
    runner=traces['runner']['At']
    assert traces['pilot']['ID']==traces['server']['ID']==result['execution']
    registry=traces['execution']['At']
    sdk=traces['mujoco']['At']
    assert traces['execution']['ID']+':command'==traces['mujoco']['ID']==result['commands']['stop'][0]
    triggers=[k for k in ('stopReply','replyWatchdog','writerWatchdog','joined','transportError','local') if k in pilot]
    bindings=[k for k in ('committedBinding','readBinding') if k in registry]
    receipts=[k for k in read(root/'guest-stop-timing.json')if k['Part']=='motionWorker']
    dispatch=traces.get('motionWorker',{})
    wake=dispatch.get('At',{})
    matched=(len(receipts)==1 and dispatch['ID']==traces['execution']['ID'] and dispatch.get('task')
             and dispatch.get('tid',0)>0 and wake['ready']<=wake['received']<=wake['queued']<=wake['wake']
             <=registry['entry']<=registry['return']<=wake['end'])
    handoff=(all(k in sv for k in ('queued','resumed','writerDequeued','wireWritten','wireAck'))
        and sv['send']<=sv['queued']<=sv['resumed']<=sv['return']
        and sv['send']<=sv['writerDequeued']<=sv['wireWritten']<=sv['wireAck']
        and sv['writerDequeued']<=pilot['entry']<=sv['wireAck'])
    paired=(handoff and bool(matched) and routed and len(bindings)==1 and len(triggers)==1 and triggers[0] in ('stopReply','replyWatchdog') and 'requestWritten' in pilot and 'stopReply' in runner and 'commitStart' in pilot and 'pairCommit'in pilot and 'pairReused'in runner and 'pairPrepared'in pilot and 'prepared'in registry
            and 'privateWALFull' in pilot and 'privateWALFull' in registry
            and pilot['entry']<=pilot['privateWALFull']<=pilot['pairBegin']
            and registry['lock']<=registry['privateWALFull']<=registry[bindings[0]]<=registry['save']
            and all(k in pilot for k in ('pairTx','skillPinned','actionReturned'))
            and pilot['pairBegin']<=pilot['pairTx']<=pilot['skillPinned']<=pilot['actionReturned']<=pilot['pairPrepared']<=pilot['dispatch']<=runner['http']<=registry['entry']
            and pilot['actionReturned']<=pilot[triggers[0]]<=pilot['commitStart']<=pilot['pairCommit']<=runner['return']
            and runner['http']<=pilot['requestWritten']<=runner['stopReply']<=runner['return']
            and pilot['requestWritten']<=pilot[triggers[0]]
            and (triggers[0]!='stopReply' or runner['stopReply']<=pilot['stopReply'])
            and registry['save']<=registry['prepared']<=registry['sdk']<=sdk['post']<=sdk['return']
            <=registry['commit']<=registry['saved']<=registry['snapshot']<=registry['evidence'])
    timing={k: (pilot[k]-pilot['entry'])/1e6 for k in ('lock','locked','decisions','activeCheck','privateWALFull','ownerCheck','pairBegin','pairTx','skillPinned','actionReturned','pairPrepared','pairCommit','dispatch','commitStart','requestWritten','firstResponseByte','stopReply','replyWatchdog','writerWatchdog','joined','transportError','local') if k in pilot}
    timing.update({'runner_'+k:(v-pilot['entry'])/1e6 for k,v in runner.items()})
    timing.update({'ability_'+k:(v-pilot['entry'])/1e6 for k,v in registry.items()})
    timing.update({'server_'+k:(v-pilot['entry'])/1e6 for k,v in sv.items()})
    timing.update({'worker_'+k:(v-pilot['entry'])/1e6 for k,v in wake.items()})
    timing['sdk_post']=(sdk['post']-pilot['entry'])/1e6
    hashes={str(p.relative_to(root)):sha(p) for p in (root/'loaded-stop').iterdir() if p.is_file()}
    for name in ('guest-stop-timing.json','guest-stop-db.json','studio-session.json','formal-start.json'):
        hashes[name]=sha(root/name)
    assert paired, 'Missing paired stop chain. Audit original before continuing'
    assert all(s.get('locking')=='exclusive' and s['journal']=='wal' and s['synchronous']==2 for s in read(root/'guest-stop-db.json'))
    proof=OUT/(root.name+'-reviewed.json')
    persist(proof,dict(stop_variant=row['stop_variant'],paired=paired,binding=bindings,ms_from_pilot_entry=timing,evidence=evidence,files=hashes,release=sha(root/'exp_a/scene-release.json'),
        terminal=sha(receipt),measurement=sha(root/'measurement.json'),stop_clock=sha(root/'host-stop-timing.jsonl'),
        commands=sha(root/'host-command-receipts.jsonl'),power=sha(root/'host-power.json')))
    terminal=dict(result,protocol=PROTOCOL,stop_variant=row['stop_variant'],paired=paired,binding=bindings,ms_from_pilot_entry=timing,profile=row['profile'],case=CASE,load='idle',scenario='S5',variant='standard',
                  group_round=row['group_round'],index=row['index'],kernel=row['kernel'],seed_image=row['seed_image'],
                  review=sha(proof),started=run['started'],ended=run['ended'])
    persist(root/'result.json',terminal)
    if row['formal']:
        assert evidence['checks']['continuous'] and evidence['checks']['moving'] and evidence['checks']['accel']
    record=dict(run,paired=paired,binding=bindings,phase='verified',passed=terminal['passed'],review=sha(proof),receipt=sha(receipt),
                result=sha(root/'result.json'),matrix=sha(MATRIX),execution=terminal['execution'],checks=evidence['checks'],
                stop_mm=terminal['request_to_settle_mm'],hold_mm=terminal['hold_mm'],peak_after_hold_mm=terminal['peak_after_hold_mm'],effect_ms=terminal['request_to_effect_ms'],ack_ms=terminal['ack_ms'])
    persist(marker,record)
    replace(STATE,record)
    print('archived',root.name,record['passed'],record['stop_mm'],record['hold_mm'],record['ack_ms'],flush=True)
    return record

