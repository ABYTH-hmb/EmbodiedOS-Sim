"""Compare a registered S2 trial to the three historical cohorts without modifying their records."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import audit_load_preflight
import audit_lift_stream
import audit_jaw_transport
from audit_trajectory_clock import inspect
from audit_carry_windows import persist, periods, fixed_trace_verified

def read(f):
    return json.loads(f.read_text())

def attach_terminals(events, root, raw, scene, path):
    """Only use terminal status observed for this exact generation and action."""
    terminal = read(root/'motion-terminals.json')
    assert terminal['scene']==scene and terminal['generation']==raw['generation']
    actions={(t['execution'],t['action'],t['invocation'],t['task']):t for t in terminal['actions']}
    from collections import Counter
    occurrences=Counter()
    for a in terminal['actions']:
        key=(a['execution'],a['action'],a['invocation'],a['task'])
        occurrences[key]+=1
        # Repeated captures must still have the same observed outcome.
        assert a==actions[key]
        if a['task'] in ('VerifyToolLoad','LiftHeldObject','VerifyGrasp'):
            assert occurrences[key]==1
    def keys(e):
        return (e['execution'],e['action_id'],e['invocation_id'],e['ability_task'])
    for event in ('action.started','action.terminal'):
        rows=[keys(e)for e in events if e['event']==event]
        assert Counter(rows)==occurrences
    assert len(events)==2*len(terminal['actions'])
    with path.open('x') as target:
        for e in events:
            if e['event']!='action.terminal':continue
            a=actions[keys(e)]
            assert a['status'] and a['status']!='running'
            target.write(json.dumps(dict(e,status=a['status'],error_code=a['error_code']))+'\n')

def confirm_observed_tools(root, row, loops, frames):
    """Check remaining load against the actual release order in this execution."""
    from datetime import datetime
    both = {"component://tool/left", "component://tool/right"}
    tools = set(row["last"]["tools"])
    if tools == both:
        return True
    # Single-tool observations can only describe a staged release, never a lift.
    if row["task"] != "VerifyToolLoad" or len(tools) != 1 or not tools < both:
        return False
    timeline = read(root/"placement-timeline.json")
    terminal = read(root/"motion-terminals.json")
    if (not timeline["verified"] or timeline["execution"] != row["execution"]
            or (timeline["scene"], timeline["generation"]) != (terminal["scene"], terminal["generation"])):
        return False
    def ts(s):
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    releases = timeline["release_commands"]
    if len(releases) != 2 or any(r["execution"] != row["execution"] for r in releases):
        return False
    records = []
    for cmd in releases:
        matches = [v for v in terminal["host_commands"] if v["command"] == cmd["command"]
                   and v["status"] == "succeeded" and v["type"] == "gripper_command"]
        if len(matches) != 1:
            return False
        records.append(matches[0])
    order = [v for v in terminal["actions"] if v["execution"] == row["execution"]]
    calls = [a["invocation"] for a in order]
    release_ids = [a["invocation"] for a in order if a["task"] == "Release" and a["status"] == "succeeded"]
    if (len(release_ids) != 2 or calls.count(row["invocation"]) != 1
            or [i+":tool:0" for i in release_ids] != [v["command"] for v in records]
            or not calls.index(release_ids[0]) < calls.index(row["invocation"]) < calls.index(release_ids[1])):
        return False
    loop, = [x for x in loops if x["invocation"] == row["invocation"]]
    if any(set(x["tools"]) != tools for x in loop["load_samples"]):
        return False
    times = list(map(ts,loop["load_state_times"]))
    if not (ts(records[0]["updated_at"]) < times[0] < times[-1] < ts(records[1]["accepted_at"])):
        return False
    observations = [v for v in frames if v["generation"] == terminal["generation"]
                    and times[0] <= ts(v["observed_at"]) <= times[-1]]
    expected = ("component://tool/left" in tools,"component://tool/right" in tools)
    return bool(observations) and all((v["left_contact"],v["right_contact"]) == expected for v in observations)


def audit(root, work, *, qualification=False):
    root=root.resolve()
    final=read(root/'fixed-result.json')
    start=read(root/'formal-start.json')
    rel=read(root/'exp_a/scene-release.json')
    assert rel['guest_released'] and rel['scene_released']
    assert final['submitted'] and final['scenario']=='S2'
    assert final['formal'] is (not qualification) and start['formal'] is (not qualification)
    if qualification:
        # This audit does not credit an extra formal repetition.
        plan=read(work/'s4-fixed-order.json')['runs']
        row,=[z for z in plan if z['directory']==root.name]
        assert not row['formal'] and row['scenario']=='S2' and row['load']==final['load']
        assert all(final[k]==row[k] for k in ('group','attempt','group_round','directory','option'))
        assert not any(r['directory']==root.name for c in read(work/'formal-matrix.json')['formal_cells'] for r in c['trials'])
        verdict=read(root/'priority-verdict.json')
        assert verdict['directory']==root.name
    load=final['load']
    idx=final['group_round']
    raw=read(root/'result.json')['loads'][load]['rounds'][0]
    phys=read(root/'physical-outcome.json')
    reasons=phys['checks']
    ids=[v['execution_id']for v in raw['steps'] if v.get('execution_id')]
    order=[(v['id'],v['skill_name'])for v in raw['steps']]
    rules=('four_steps','lift_at_least_80mm','dual_contact_for_1s','grippers_released','settled_for_1s','final_xy_at_most_5mm')
    controls={}
    for platform in ('L0','D2-fair','D2-opt1'):
        prev=root.parent/(platform+'-formal')/'exp_b'/(load.lower()+'-%02d'%idx)
        ref=read(prev/'physical-outcome.json')
        loads=read(prev/'result.json')['loads']
        key=load.lower()
        background=None
        if key=='s4' and set(loads)=={'idle'}:
            # The historical S4 wrapper runs a foreground idle driver under external load.
            refpath=read(prev.parent.parent/'summary.json')['B']['s4']['trials'][idx-1]['ref']
            if Path(refpath).parts[-4:] != (prev/'result.json').parts[-4:]:
                raise ValueError(f'Wrong historical S4 reference for {prev}')
            matched=[]
            for path in prev.parent.glob(prev.name+'-background*/result.json'):
                receipt=read(path)
                attempt=path.parent.name[len(prev.name+'-background'):].lstrip('-') or '1'
                if (receipt.get('parallel_activity_observed') is True and receipt.get('returncode')==0
                    and attempt.isdigit() and (prev/f'driver-{attempt}.log').is_file()):
                    matched.append(path)
            if len(matched)!=1:
                raise ValueError(f'Expected one verified S4 background receipt for {prev}')
            background=str(matched[0].relative_to(root.parent))
            key='idle'
        rr=loads[key]['rounds'][0]
        prior=[(v['id'],v['skill_name']) for v in rr['steps']]
        same_order=prior==order[:len(prior)] and len(prior)>0
        controls[platform]=dict(foreground_key=key,background_receipt=background,observed_steps=len(prior),order_matches_observed_prefix=same_order,
           same_physical_checks=set(reasons)==set(ref['checks'])==set(rules),
           same_rule_version=ref['signature']['criteria_version']==phys['signature']['criteria_version']==1,
           source=str(prev.relative_to(root.parent)))
    tr,=(root/'trajectories').glob('*.jsonl')
    evidence=inspect(tr)
    frames=[json.loads(x)for x in tr.read_bytes().splitlines()]
    events=[json.loads(x)for x in (root/'ability-invocations.jsonl').read_bytes().splitlines()]
    workflows={r['workflow']for r in events if r.get('execution')in ids}
    assert len(workflows)==1
    fw=read(root/'feedback-during-transport.json')
    state=read(root/'transport-mechanisms.json')
    joint=final['group']=='Opt1+Opt2'
    supplement={}
    state_channel=read(root/'seed-storage.json').get('revision') in ('placement-state-v3','placement-lift-v4','placement-jaw-v5','placement-load-v6','placement-posture-v7','placement-alignment-v8','grasp-stream-v9')
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        window=tmp/'fixed-window'
        window.mkdir()
        for name in ['formal-start.json','clearance-commit-receipts.jsonl','host-command-receipts.jsonl']:
            if (root/name).exists():(tmp/name).symlink_to(root/name)
        for dest,source in [('feedback-window.json','feedback-during-transport.json'),
                            ('gate-window.json','gate-during-transport.json'),
                            ('scheduler-window.json','scheduler-during-transport.json'),
                            ('control-period-verification.json','control-period-verification.json'),
                            ('ability-invocations.jsonl','ability-invocations.jsonl')]:
            if state_channel and dest=='ability-invocations.jsonl':
                attach_terminals(events,root,raw,start['scene'],window/dest)
                continue
            if (root/source).exists():(window/dest).symlink_to(root/source)
        persist(window/'before.json',dict(counters=state['before'],generation=raw['generation'],scene=start['scene']))
        persist(window/'after.json',state['after'])
        persist(window/'design-qualification.json',dict(source='S2 fixed',formal=not qualification,execution_ids=ids,
                    workflow=next(iter(workflows)),scene_ids=[start['scene']],generations=[raw['generation']]))
        if joint:
            receipt=read(window/'control-period-verification.json')
            jobs=read(window/'scheduler-window.json')
            samples=[s for row in fw for s in row["samples"]]
            reg=read(work/("fixed-idle-order.json" if load=="idle" and not qualification else "s4-fixed-order.json"))["runs"]
            registered=any(z["group"]==final["group"] and z["group_round"]==idx and z["formal"] is (not qualification)
                           and z["directory"]==root.name for z in reg)
            if not registered and not qualification:
                recovery=work/"fixed-idle-launch-recovery.json"
                registered=load=="idle" and recovery.exists() and any(z["directory"]==root.name and
                       z["group"]==final["group"] and z["group_round"]==idx and z["formal"]
                       for z in read(recovery)["runs"])
            verified=registered and receipt['verified'] and fixed_trace_verified(
                root,load,receipt,fw,jobs,state['before'],state['after'])
            period=dict(consistent=verified,feedback_count=len(samples),matched_jobs=receipt['matched'])
        else:
            period=periods(window,False,fixed=True)
        def verify(name,fun):
            try:
                result=fun()
                supplement[name]=dict(verified=result.get('verified',result.get('transport_verified')),
                                      observations=len(result.get('observations',[])))
            except (OSError,KeyError,TypeError,ValueError,AssertionError,IndexError) as err:
                supplement[name]=dict(verified=None,missing_or_incompatible=type(err).__name__)
        for task in ('SetOpening','CloseUntilContact','LiftHeldObject','Release'):
            verify(task,lambda: audit_jaw_transport.audit(window,task))
        verify('preflight',lambda:audit_load_preflight.audit(window))
        verify('lift_stream',lambda:audit_lift_stream.audit(window))
        if state_channel:
            sensor=audit_load_preflight.audit(window)['observations']
            verify_reads=[v for v in sensor if v['task']=='VerifyToolLoad']
            passed=[v for v in sensor if v['status']=='succeeded']
            tasks={v['task'] for v in passed}
            valid=(tasks=={'VerifyToolLoad','LiftHeldObject','VerifyGrasp'} and
                   all(v['confirmed_window'] and confirm_observed_tools(root,v,fw,frames) for v in passed) and
                   all(v['safe_admission'] for v in passed if v['task']=='LiftHeldObject') and
                   all(v['verify_transport']['verified'] for v in verify_reads) and
                   supplement['lift_stream']['verified'] is True)
            supplement['preflight']=dict(verified=bool(valid),observations=len(sensor),
                states=sum(v['readings'] for v in sensor),
                verify_gets=sum(v['verify_transport']['reads']for v in verify_reads),
                verify_reused=sum(v['verify_transport']['reused']for v in verify_reads),
                windows=[{k:v[k]for k in ('task','execution','invocation','status','state_span_ms',
                                          'remaining_ms','confirmed_window')}for v in sensor])
    rec=dict(group=final['group'],directory=root.name,load=load,group_round=idx,
             trial_passed=final['passed'],strict_physical=phys['strict_pass'],mechanisms=final['mechanism_pass'],
             rules=reasons,controls=controls,steps=[dict(id=z['execution_id'],skill=z['skill_name'],elapsed_s=z['elapsed_s'],status=z['status'])for z in raw['steps']],
             resources=start['resources'],mechanism_list=start['mechanisms'],seed=start['seed'],trajectory_clock=evidence,
             dual_contact_samples=sum(bool(r['left_contact'] and r['right_contact'])for r in frames),
             measured={k:final.get(k)for k in ('elapsed_s','lift_mm','held_s','settled_s','final_xy_mm','physical_host_commands','worker_jobs','buffer_imports')},
             period=period,detailed_load_samples=sum(len(r.get('load_samples',[]))for r in fw),
             raw_commit_available=(root/'clearance-commit-receipts.jsonl').is_file(),
             supplemental_audits=supplement,thresholds_and_order_match=all(v['same_physical_checks'] and v['same_rule_version'] and v['order_matches_observed_prefix']for v in controls.values()),
             evidence_sha256={i.name:hashlib.sha256(i.read_bytes()).hexdigest()for i in [root/'fixed-result.json',root/'physical-outcome.json',tr]})
    rec['method_verified']=bool(len(set(ids))==len(ids)==4 and rec['thresholds_and_order_match'] and period['consistent']
                  and start['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
                  and start['ablation']==0 and start['seed']==7
                  and joint==('ability-scheduler'in start['mechanisms'])==('periodic-control-accounting'in start['mechanisms'])
                  and not evidence['requires_review'])
    if read(root/'seed-storage.json').get('revision') in ('placement-jaw-v5','placement-load-v6','placement-posture-v7','placement-alignment-v8','grasp-stream-v9'):
        rec['tool_commits_verified']=all(supplement[task].get('verified') is True for task in
            ('SetOpening','CloseUntilContact','LiftHeldObject','Release'))
        rec['method_verified']=bool(rec['method_verified'] and rec['tool_commits_verified'])
    if read(root/'seed-storage.json').get('revision') in ('placement-load-v6','placement-posture-v7','placement-alignment-v8','grasp-stream-v9'):
        phase_rows=[]
        for burst in fw:
            if burst['task'] not in ('VerifyToolLoad','LiftHeldObject'):continue
            reads=burst.get('lift_state_reads',burst.get('verify_state_reads',[]))
            ok=bool(reads and len(reads)==len(burst['samples']) and all(
                0 < x['request_ns'] <= x.get('sent_ns',0) <= x.get('headers_ns',0) <= x.get('body_ns',0) <= x['received_ns']
                and x['status']==200 for x in reads))
            phase_rows.append(dict(invocation=burst['invocation'],task=burst['task'],count=len(reads),verified=ok))
        rec['request_phases']=phase_rows
        rec['method_verified']=bool(rec['method_verified'] and phase_rows and all(z['verified'] for z in phase_rows))
    if (read(root/'seed-storage.json').get('revision') == 'grasp-stream-v9'):
        from audit_grasp_stream import audit as check_grasp
        g = check_grasp(fw,raw['generation'])
        source = root/'grasp-stream-audit.json'
        rec['grasp_stream'] = g
        rec['method_verified'] = bool(rec['method_verified'] and g['verified'] and source.is_file() and read(source)==g)
    if qualification:
        rec.update(formal=False, trial_passed=verdict['passed'], controller_checks=verdict['audits'],
                   fixed_result_passed=final['passed'], registration=row['directory'])
        if row.get('locate_seed') is not None:
            from audit_s2_locate_depth import audit as locate
            proof=locate(root)
            seed=read(root/'seed-storage.json')
            original=read(work/(row['locate_seed']+'-repair')/'lineage.json')
            seal=read(work/(row['locate_seed']+'-repair')/('joint' if joint else 'independent')/'seal.json')
            expected_kernel=seal['kernel']
            if 'fixed_kernel' in row:
                from audit_s2_inode import audit as check_inode
                binding=check_inode(root)
                assert binding==read(root/'s2-inode-audit.json') and binding['verified']
                assert binding['parent']==seal['kernel']
                expected_kernel=binding['observed']
                rec['fixed_kernel']=binding
            matched=bool(seed['revision']==row['locate_seed']==seal['revision'] and
                original['new_sha']==seed['modules']['managed_gate']['after']==seal['modules']['managed_gate']['after']
                and start['kernel']==expected_kernel and seed['top_sha256']==seal['top_sha256']==row['seed_image'])
            saved=root/'locate-depth-audit.json'
            rec.update(seed_matches=matched,locate=proof,locate_receipt_matches=saved.exists() and read(saved)==proof)
            rec['qualification_verified']=bool(rec['method_verified'] and matched and rec['trial_passed'] and
                rec['strict_physical'] and rec['mechanisms'] and rec['locate_receipt_matches'] and proof['verified'] and
                set(row['audits'])==set(verdict['audits']) and all(verdict['audits'].values()))
            if row['locate_seed'] in ('placement-route-v2','placement-state-v3','placement-lift-v4','placement-jaw-v5','placement-load-v6','placement-posture-v7','placement-alignment-v8','grasp-stream-v9'):
                from audit_route_commit import audit as route
                if not verdict['passed'] and not (root/'fixed-dispatch-audit.json').is_file():
                    # A stopped workflow never reaches the four-step dispatch audit.
                    rec['route']=dict(verified=False,routes=[],trial=root.name,missing='fixed-dispatch-audit.json')
                else:
                    rec['route']=route(root)
                route_file=root/'route-commit-audit.json'
                rec['route_matches']=route_file.is_file() and read(route_file)==rec['route']
                rec['qualification_verified']=bool(rec['qualification_verified'] and rec['route_matches']
                    and rec['route']['verified'] and original['transport']==seed['modules']['managed_clearance_transport']['after'])
            if row['locate_seed'] in ('placement-state-v3','placement-lift-v4','placement-jaw-v5','placement-load-v6','placement-posture-v7','placement-alignment-v8','grasp-stream-v9'):
                rec['qualification_verified']=bool(rec['qualification_verified'] and state_channel and
                    supplement['preflight']['verified'] and
                    original['evidence']==seed['modules']['managed_tool_evidence']['after']==seal['modules']['managed_tool_evidence']['after'] and
                    seed['modules']['tool_load']==seal['modules']['tool_load'])
            if row['locate_seed'] in ('placement-lift-v4','placement-jaw-v5','placement-load-v6','placement-posture-v7','placement-alignment-v8','grasp-stream-v9'):
                rec['qualification_verified']=bool(rec['qualification_verified'] and
                    supplement['LiftHeldObject'].get('verified') is True)
    return rec

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trial',type=Path)
    parser.add_argument('--save',action='store_true')
    parser.add_argument('--qualification',action='store_true',help='Only for separately registered S2 qualification records')
    args=parser.parse_args()
    work=args.trial.resolve().parent/'D2-opt2-integration'
    r=audit(args.trial,work,qualification=args.qualification)
    suffix='-qualification-method.json' if args.qualification else '-matched-method.json'
    if args.save:persist(work/'ce-validation/reviews'/(args.trial.name+suffix),r)
    print(json.dumps({k:r[k]for k in ('directory','trial_passed','method_verified','measured','period','supplemental_audits')}))
