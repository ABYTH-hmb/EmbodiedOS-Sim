"""Finite v77a verification only. No retries, scheduler, resume or replay on failure."""
from pathlib import Path
import fcntl,os,subprocess,sys,json,hashlib,datetime
from audit_joint_stop_v1 import P,W,B,base,read,sha,extract
from stop_bounds import boundaries
sys.path.insert(0,str(B.parents[1]/'scripts/bench'))
from run_formal_motion import replace, stamp
def invoke(filename):
    subprocess.run([sys.executable,'-B',str(P/filename)],check=True,stdout=subprocess.DEVNULL)
def main():
    assert __debug__ and len(sys.argv)==2 and 1<=int(sys.argv[1])<=10
    os.umask(0o077)
    os.chdir(B.parents[1])
    state=P/'state.json'
    guard=(P/'stop-v77a'/'validation.lock').open('a')
    fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    rows=read(W/'postcompare-empty-stop-order-v77a.json')['qualification']
    assert len(rows)==10 and not any(t['formal']for t in rows)
    from stage_invariant_tsc_v74 import launch_identity
    from run_formal_motion import qemu_pids
    assert read(state)['clock_probe']['phase']=='passed_reviewed'
    assert not list(qemu_pids())
    refs={q['execution'] for q in base}
    for idx,row in enumerate(rows,1):
        root=B/row['directory']
        assert row['group_round']==idx and row['group']=='Opt1+Opt2'
        if idx>=int(sys.argv[1]):
            current=read(state)
            assert current['candidate']['tag']=='v77a' and not current['current_trial'] and not list(qemu_pids())
            assert idx==1+sum('-v77a-' in v['directory']for v in current['trials'])
            assert idx==1 or current['candidate']['passed']==idx-1
            assert not root.exists()
            code=subprocess.run([sys.executable,'-Bu','scripts/bench/run_postcompare_stop_v77.py','v77a',str(idx)]).returncode
            assert code==0,('read original receipts before any new run',idx)
        st=read(state)
        assert not st['current_trial'] and st['candidate']['tag']=='v77a'
        rec,=[t for t in st['trials']if t['directory']==root.name]
        assert sha(root/'result.json')==rec['sha256']
        result=read(root/'result.json')
        assert result['execution']==rec['execution'] and rec['execution']not in refs
        refs.add(rec['execution'])
        trace=extract(result)
        timing=boundaries(result)
        assert trace['release'] and trace['duplicate'] and trace['invalid'] and result['route_reservations']>=2
        assert trace['imports']>0 and trace['grants']>0 and result['plan_jobs']>=2 and rec['paired']
        invoke('audit_joint_stop_v1.py')
        invoke('verify_stop_bounds_v1.py')
        rec['audit']=str(P/(root.name+'-trace.json'))
        assert trace==read(Path(rec['audit']))
        rec['durations']=timing
        rec['route_reservations']=result['route_reservations']
        rec['plan_jobs']=result['plan_jobs']
        z=result['ms_from_pilot_entry']
        traces=read(root/'empty-stop/stop-trace-window.json')
        a,=[k['At']for k in traces if k['Part']=='pilot'and k['ID']==result['execution']]
        sv,=[k['At']for k in traces if k['Part']=='server'and k['ID']==result['execution']]
        rec.update(pilot_dispatch_ms=z['dispatch'],server_save_ms=timing['store_ms'],ability_entry_to_lock_ms=z['ability_lock']-z['ability_entry'])
        invalid=read(root/'empty-stop/invalid.json')
        req,=read(root/'empty-stop/invalid-requests.json')
        rec['invalid_input']={k:invalid[k]for k in ('http_status','response_error','rejected','base_displacement_mm')}
        rec['policy_ok']=(invalid['rejected'] and invalid['http_status']==422 and invalid['response_error']=='ROBOT_SKILL_INPUT_INVALID' and req['http']==422 and req['speed']==-5 and not result['commands']['invalid'] and result['invalid_mm']==0 and trace['duplicate'] and result['duplicate_http']==[202,202])
        from observe_pilot import expand
        rec.update(expand(rec))
        a=next(k for k in read(root/'empty-stop/stop-trace-window.json') if k['Part']=='pilot'and k['ID']==result['execution'])['At']
        rec['native_profile']={k:v for k,v in a.items()if k.startswith('profile')}
        rec['schedule_ok']=(all(a.get(k)==0 for k in ('profileRegisterErr','profileBeforeErr','profileAfterErr','profileReleaseErr'))
             and a['profileTID']==a['profileEndTID'] and rec['tids']==[a['profileTID']]*4
             and 'uncontendedStop' in a and 'lookupUncontended'in a and a['entry']<=a['profileRegistered']<=a['lookupEnter']<=a['lookupUncontended']<=a['lookupExit']<=a['lock']<=a['uncontendedStop']<=a['locked']<=a['s0Ts']<=a['s3Ts']<=a['profileReleased']<=a['dispatch']
             and a['profileAfterCPU']>a['profileBeforeCPU'] and a['profileAfterExhaust']==a['profileBeforeExhaust'])
        rec['pinned_once']=('pinnedOnce'in a and 'ordinary'not in a and
              a['locked']<=a['pairBegin']<=a['pairTx']<=a['skillPinned']<=a['actionReturned']
              <=a['pinnedOnce']<=a['pairPrepared']<=a['dispatch']<=a['requestWritten'])

        rec['input_ok']=rec['policy_ok']
        rec['policy_ok']=rec['input_ok'] and rec['schedule_ok'] and rec['pinned_once'] and a['requestWritten']<=a['commitStart']<=a['pairCommit'] and a['s0Ts']<=a['s1Ts']<=a['s2Ts']<=a['s3Ts']
        rec['existing_update_ok']=('existingUpdated' in sv and sv['identityConfirmed']<=sv['save']<=sv['existingUpdated']<=sv['send']<=sv['wireWritten'])
        rec['policy_ok']=rec['policy_ok'] and rec['existing_update_ok']
        rec['early_ms']=dict(before_lookup=(a['lookupEnter']-a['entry'])/1e6,lookup=(a['lookupExit']-a['lookupEnter'])/1e6,entry_to_lock=(a['lock']-a['entry'])/1e6)
        device,=[k for k in traces if k['Part']=='mujoco'and k['ID']==result['commands']['stop'][0]]
        d=device['At']
        keys=['post','openerReady','batchReady','connectStart','connected','batchWrite','batchDone','responseHeaders','return']
        rec['one_write_ok']=('bound'in d and 'reconcile'not in d and d.get('regularCalls',0)==0 and d.get('batchCalls')==1 and all(k in d for k in keys) and all(d[i]<=d[j]for i,j in zip(keys,keys[1:])))
        rec['sdk_marks_ms']={k:(d[k]-d['post'])/1e6 for k in keys if k in d}
        rec['policy_ok']=rec['policy_ok'] and rec['one_write_ok']
        rec['sdk_ready_before']=('openerCreated' in d and d['openerCreated']<d['entry']<=d['post'])
        rec['opener_advance_ms']=(d['post']-d['openerCreated'])/1e6 if 'openerCreated'in d else None
        rec['policy_ok']=rec['policy_ok'] and rec['sdk_ready_before']
        mw,=[k for k in traces if k['Part']=='motionWorker']
        p,=[k for k in traces if k['Part']=='pilot' and k['ID']==result['execution']]
        af=[k for k in traces if k['Part']=='afForward']
        rec.update(pilot_dispatch_ms=z['dispatch'],server_save_ms=timing['store_ms'],ability_entry_to_lock_ms=z['ability_lock']-z['ability_entry'])
        rec['af_receipts']=af
        rec['af_ok']=False
        if len(af)==1:
            f=af[0];q=f['At']; first=mw['At']['received']
            rec['af_segments']={'out_to_proxy':(q['enter']-p['At']['requestWritten'])/1e6,'prepare':(q['forward']-q['enter'])/1e6,
             'proxy_to_worker':(first-q['forward'])/1e6,'proxy_roundtrip':(q['reply']-q['forward'])/1e6}
            rec['af_ok']=(f['ID']==mw['ID'] and f['rc']==0 and f['value']==2 and f['numeric']==1 and f['attempts']==1 and
                    p['At']['dispatch']<=q['enter']<=q['forward']<=q['socketReady']<=first<=q['reply'])

            if rec['af_ok']:
                rec['af_segments'].update(to_socket=(q['socketReady']-q['forward'])/1e6,socket_to_worker=(first-q['socketReady'])/1e6)
        rec['policy_ok']=rec['policy_ok'] and rec['af_ok']
        wh=mw['At']
        rec['handoff_timing']={k:(wh[k]-wh['queued'])/1e6 for k in ('wake','dequeueSignal','dequeueObserved','dequeueTimedOut','end') if k in wh}
        rec['event_ok']=('dequeueSignal'in wh and wh['queued']<=wh['wake']<=wh['dequeueSignal']<=wh['end'] and ('dequeueObserved'in wh)!=('dequeueTimedOut'in wh))
        rec['observed_before_timeout']=('dequeueObserved'in wh)
        rec['policy_ok']=rec['policy_ok'] and rec['event_ok'] and rec['observed_before_timeout'] and wh['wake']<=wh['dequeueObserved']
        rec['reused_profile_fd']=bool('profilePreopened'in a and 0<a['profilePreopened']<a['entry'] and a['profileReleased']<=a.get('profileUnbound',0)<=a['dispatch'])
        rec['unregister_dispatch_ms']=(a['dispatch']-a['profileReleased'])/1e6
        rec['profile_enter_ms']=(a['profileRegistered']-a['entry'])/1e6
        rec['policy_ok']=rec['policy_ok'] and rec['reused_profile_fd']
        reg,=[v['At']for v in traces if v['Part']=='execution'and v['ID']+':command'==result['commands']['stop'][0]]
        rec['refresh']={k:reg.get(k)for k in ('readFeedback','readResult','splitReader','readBegin','readDone','readPending','entry','lock','sdk')}
        rec['policy_ok']=rec['policy_ok'] and (reg.get('splitReader')==1 and 0<reg.get('readBegin',0)<=reg['lock'] and reg['entry']<=reg['lock']<=reg['sdk'] and ((reg.get('readPending')==1 and reg.get('readDone')==0) or (reg.get('readPending')==0 and reg['readBegin']<=reg['readDone']<=reg['lock'])) and result['kernel']==read(W/'matched-empty-stop-order-v11.json')['qualification'][1]['kernel']==read(root/'exp_a/boot-evidence.json')['kernel_sha256'])
        rec['worker_priority']={key:wh.get(key) for key in ('workerTID','niceBefore','niceAfter','niceReady','niceEnd','niceError','readbackError')}
        rec['worker_nice_ok']=bool(wh.get('workerTID')==mw['tid'] and wh.get('niceBefore')==0 and wh.get('niceAfter')==wh.get('niceEnd')==-5 and 0<wh['niceReady']<=wh['ready']<wh['received'])
        rec['policy_ok']=rec['policy_ok'] and rec['worker_nice_ok']
        rec['prepared_action_ok']=(a.get('actionPreparedCount',0)>0 and a.get('actionEncodedBytes',0)>0 and 0<a['actionWriteEnter']<=a['actionMarshalEnd']<=a['actionWriteAck']<=a['s0Ts'])
        rec['policy_ok']=rec['policy_ok'] and rec['prepared_action_ok']
        if rec['prepared_action_ok']:
            rec['last_action_write']={'count':a['actionPreparedCount'],'bytes':a['actionEncodedBytes'],'serialization':(a['actionMarshalEnd']-a['actionWriteEnter'])/1e6,'sql':(a['actionWriteAck']-a['actionMarshalEnd'])/1e6,'start':(a['actionWriteEnter']-sv['httpEnter'])/1e6,'end':(a['actionWriteAck']-sv['httpEnter'])/1e6,'matched':a['actionWriteEnter']==a['s0ActionIn']}
        rec['prepared_skill_ok']=all(a.get(k+'SkillCalls',0)>0 and a.get(k+'SkillSize',0)>0 and 0<a[k+'SkillBegan']<=a[k+'SkillEncoded']<=a[k+'SkillAck']<=a[k+'Ts'] for k in ('s0','s3'))
        rec['policy_ok']=rec['policy_ok'] and rec['prepared_skill_ok']
        if rec['prepared_skill_ok']:
            rec['skill_write']={k:dict(count=a[k+'SkillCalls'],bytes=a[k+'SkillSize'],serialization=(a[k+'SkillEncoded']-a[k+'SkillBegan'])/1e6,sql=(a[k+'SkillAck']-a[k+'SkillEncoded'])/1e6,entry=(a[k+'SkillBegan']-a['entry'])/1e6,ack=(a[k+'SkillAck']-a['entry'])/1e6)for k in ('s0','s3')}
        rec['preconnected_ok']=bool(0<d.get('preconnectStart',0)<d['entry'] and 0<d.get('reservedPort',0)==d.get('checkedPort',-1) and d['connectStart']<=d['connected']<=d['batchWrite'] and rec['one_write_ok'])
        if rec['preconnected_ok']:
            rec['early_socket_ms']=(d['entry']-d['preconnectStart'])/1e6
        rec['policy_ok']=rec['policy_ok'] and rec['preconnected_ok']
        rec['pilot_pages']={key:v for key,v in a.items() if key.startswith('text')}
        rec['prefault_ok']=bool(a.get('textFuncs')==11 and 0<a['textPages']<=176 and a['textAfter']==a['textPages']==a['textApplied'] and a['textProbeErr']==a['textErr']==0 and 0<a['textBegin']<=a['textEnd']<a['entry'])
        rec['policy_ok']=rec['policy_ok'] and rec['prefault_ok']
        rec['server_cas']={k:v for k,v in sv.items()if k.startswith('cas')}
        rec['server_cas_ok']=bool(sv.get('casCount')in (1,2) and sv.get('casTo')==sv.get('casFrom',-3)+1 and (('casMiss'not in sv and sv['casCount']==1) or (sv['casCount']==2 and sv['save']<=sv['casMiss']<=sv['casRefreshed']<=sv['existingUpdated'] and sv['casOld']<sv['casLatest']==sv['casFrom'])))
        rec['policy_ok']=rec['policy_ok'] and rec['server_cas_ok']
        rec['server_pages']={key:v for key,v in sv.items() if key.startswith('text')}
        rec['server_prefault_ok']=bool(sv.get('textFuncs')==11 and 0<sv['textPages']<=176 and sv['textAfter']==sv['textPages']==sv['textApplied'] and sv['textProbeErr']==sv['textErr']==0 and 0<sv['textBegin']<=sv['textEnd']<sv['httpEnter'])
        rec['policy_ok']=rec['policy_ok'] and rec['server_prefault_ok']
        rec['server_write_ok']=bool(0<sv.get('stopPreparedAt',0)<sv['httpEnter']<=sv['save']<=sv['dbWriteBegin']<=sv['dbWriteEnd']<=sv['existingUpdated'] and sv['dbMax']==1 and sv['dbWaitN']>=0 and sv['dbWaitNS']>=0)
        rec['server_write']={k:v for k,v in sv.items()if k.startswith('db') or k=='stopPreparedAt'}
        rec['policy_ok']=rec['policy_ok'] and rec['server_write_ok']
        rec['snapshot']={k:v for k,v in sv.items()if k.startswith('snapshot')}
        rec['single_snapshot_ok']=bool(sv.get('snapshotStatements')==1 and sv['snapshotMaps']>=0 and sv['admitted']<=sv['reload']<=sv['snapshotBegin']<=sv['snapshotGot']<=sv['snapshotQueried']<=sv['snapshotRead']<=sv['reloaded']<=sv['identityConfirmed']<=sv['save'])
        rec['policy_ok']=rec['policy_ok'] and rec['single_snapshot_ok']
        rec['early_options_ok']=bool(d.get('laneOptionStart',0)>=d['preconnectStart'] and d['laneOptionStart']<=d['laneOptionDone']<d['entry'] and d['connectStart']<=d['laneTaken']<=d['laneSelected']<=d['laneClean']<=d['laneBound']<=d['laneChecked']<=d['connected'] and not d.get('laneRetimed',0))
        rec['socket_parts_ms']={k:(d[b]-d[a])/1e6 for k,a,b in [('early','laneOptionStart','laneOptionDone'),('claim','connectStart','laneTaken'),('select','laneTaken','laneSelected'),('error','laneSelected','laneClean'),('bind','laneClean','laneBound'),('confirm','laneBound','laneChecked'),('return','laneChecked','connected')] if a in d and b in d}
        rec['policy_ok']=rec['policy_ok'] and rec['early_options_ok']
        rec['probe_single']=bool(d.get('lanePoll')==1 and rec['early_options_ok'])
        rec['probe_cpu_ns']=d.get('laneCPU')
        rec['policy_ok']=rec['policy_ok'] and rec['probe_single']
        rec['feedback_pairs']={k:x for k,x in sv.items()if k.startswith('feedback')}
        rec['pair_seen']=bool(sv.get('feedbackPairs',0)>0 and 0<sv['feedbackStart']<=sv['feedbackDone']<=sv['save'] and 0<sv['feedbackRevision']<=sv['casFrom'])
        rec['policy_ok']=rec['policy_ok'] and rec['pair_seen']
        rec['progress_counts']={k:x for k,x in sv.items()if k.startswith('progress')}
        rec['progress_ok']=bool(rec['pair_seen'] and sv.get('progressStage',0)+sv.get('progressAction',0)>0 and sum(sv[k]for k in ('progressStage','progressAction','progressFeedback'))==sv['feedbackPairs'])
        rec['policy_ok']=rec['policy_ok'] and rec['progress_ok']
        disk=read(root/'seed-storage.json')
        live=read(root/'qemu-identity.json')
        launch_identity(live)
        assert not list(qemu_pids()) and trace['release']
        rec['clock_cpu']=live['launch_flags']['-cpu']
        rec['image_depth']=len(disk['chain'])
        rec['flat_ok']=bool(disk['flat_compared'] and disk['flat_depth']==32 and len(disk['chain'])==2 and disk['pair_revision']=='stop-budget-read-v77' and live['seed_drive']['snapshot']=='on' and live['seed_drive']['format']=='qcow2' and disk['top_sha256']==st['candidate']['seed'])
        rec['policy_ok']=rec['policy_ok'] and rec['flat_ok']
        rec['af_eager_ok']=bool(rec['af_ok'] and af[0].get('noDelay')==1 and af[0].get('noDelayRC')==0 and af[0]['At']['socketReady']<=af[0]['At']['optionRead']<=mw['At']['received'])
        rec['policy_ok']=rec['policy_ok'] and rec['af_eager_ok']
        rec['handoff_marks']=wh
        rec['handoff_times_ok']=bool(wh.get('singleSlot')==1 and wh.get('producer')==wh.get('producerEnd') and wh.get('takeTid')==mw['tid']!=wh.get('producer') and wh['sleepCPU']<=wh['takeCPU']<=wh['signalCPU'] and wh['putCPU']<=wh['postedCPU']<=wh['observedCPU'] and wh['putBegin']<=wh['putEnd']<=wh['waitBegin']<=wh['waitEnd'] and wh['putBegin']<=wh['takeMono']<=wh['signalBegin']<=wh['signalEnd'])
        rec['policy_ok']=rec['policy_ok'] and rec['handoff_times_ok']
        rec['narrow_update']={k:x for k,x in a.items() if k.startswith('writer')}
        rec['narrow_update_ok']=bool(a.get('writerMatchedAtEntry')==1 and a.get('writerMode')==1 and a.get('writerCount',0)>0 and a['writerBytes']>0 and 0<a['writerStart']<=a['entry'] and a['writerStart']<=a['writerEnd']<=a['return'] and a['writerWaitNS']>=0)
        rec['policy_ok']=rec['policy_ok'] and rec['narrow_update_ok']
        rec['native_writer_ok']=bool(rec['narrow_update_ok'] and a.get('writerChanged')==1 and 0<a['writerTID']==a['writerReturnTID'] and a['writerStartNice']==a['writerRestored']==0 and a['writerBoost']==-5 and 0<=a['writerCPUStart']<=a['writerCPUEnd'])
        rec['policy_ok']=rec['policy_ok'] and rec['native_writer_ok']
        rec['paired_read_cpu_ns']=a.get('queryCPU')
        rec['paired_read_ok']=bool(a.get('oneQuery')==1 and a.get('queryCPU',-1)>0 and a['skillPinned']==a['actionReturned'] and a['pairTx']<=a['skillPinned']<=a['pairPrepared'])
        rec['policy_ok']=rec['policy_ok'] and rec['paired_read_ok']
        keys=['profileRegistered','profileBeforeReadStart','profileBeforeReadEnd','lookupEnter','actions','accountingEnter','profileAfterReadStart','profileAfterReadEnd','accountingDone','releaseStart','releaseDone','profileReleased','profileUnbound','dispatch']
        rec['budget_reads_ok']=all(k in a for k in keys) and all(a[k]<=a[j]for k,j in zip(keys,keys[1:]))
        rec['budget_parts_ms']={k:(a[j]-a[k])/1e6 for k,j in zip(keys,keys[1:])if k in a and j in a}
        rec['policy_ok']=rec['policy_ok'] and rec['budget_reads_ok']
        rec['physical_pass']=bool(trace['passed'] and trace['delta_mm']<5 and trace['phase_hold_peak_mm']<5)
        print('input status proof',rec['policy_ok'],rec['invalid_input'],rec['execution'],flush=True)
        ok=rec['policy_ok'] and rec['passed'] and trace['passed'] and trace['delta_mm']<5 and trace['phase_hold_peak_mm']<5
        st.update(updated=stamp(),status='reviewed' if ok else 'failed_review_pending',
                  next_step=('不足10轮且候选全通过才依序继续，全部通过后分项复核' if ok else 'v77a 未通过或缺少机制证据后已停止该版本，不得继续发剩余轮次；先分析分段及相位，再新版本单项实跑。'))
        st['candidate']['reviewed']=idx
        st['candidate']['passed']=idx if ok else idx-1
        st['candidate']['stage']=('complete' if idx==10 else 'verified')if ok else 'failed'
        replace(state,st)
        invoke('render_stop.py')
        print('checked',idx,'store_ms',round(timing['store_ms'],3),'pilot_dispatch_ms',round(rec['pilot_dispatch_ms'],3),'effect_ms',round(timing['effect'],3),round(trace['delta_mm'],4),ok,flush=True)
        if not ok:return 2
    return 0
if __name__=='__main__':sys.exit(main())
