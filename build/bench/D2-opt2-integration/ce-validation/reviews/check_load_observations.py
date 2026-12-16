"""Read-only check of scheduler accounting, sensor rechecks and background recovery."""
import json, sys
from collections import Counter
from pathlib import Path

def read(path):
    return json.loads(path.read_text())

def audit(box):
    verify = read(box/'control-period-verification.json')
    windows = read(box/'s4-box-audit.json')['windows']
    kernel = [x for x in read(box/'scheduler-window.json') if x['scope']=='control_period']
    data = verify["data"]
    rows = []
    for group in read(box/'feedback-window.json'):
        if group["task"] != 'VerifyToolLoad':
            continue
        for sample in group['samples']:
            left, right = sample['start_ns'], sample['finish_ns']
            def same(z):
                return all(z[k] == group[k] for k in ('task','invocation','tid'))
            jobs = [z for z in kernel if same(z) and z['pid']==group['pid'] and
                    z['start_ns'] <= left < right <= z['end_ns'] and z['begun'] and z['ended']]
            captured = [z for z in data if same(z) and z['start_ns']==left and z['finish_ns']==right
                        and z["cpu_ns"]==sample["thread_cpu_ns"]]
            row = dict(tid=group['tid'],invocation=group['invocation'],**sample,
                       matched=len(jobs)==len(captured)==1,
                       execution=captured[0]['execution'] if len(captured)==1 else None,
                       kernel_end_ns=jobs[0]['end_ns'] if len(jobs)==1 else None)
            rows.append(row)
    rows.sort(key=lambda x:x['start_ns'])
    modes = [r.get('mode_after_job') for r in rows]
    extras = [r for r in rows if r.get('recovery_observation')]
    complete = bool(rows) and all(all(k in r for k in ('mode_after_job','load_accepted',
        'recovery_observation','remaining_ns')) and r['mode_after_job'] in (0,1,2) for r in rows)
    recovery = []
    for i, row in enumerate(rows):
        if row.get('mode_after_job') == 0 and i and modes[i-1] in (1,2) and row['kernel_end_ns']:
            recovery.append(row['kernel_end_ns'])
    workers, denies, placement = Counter(),Counter(),Counter()
    last = windows[-1] if windows and windows[-1]['skill']=='place-object' else None
    with (box.parent/'background-planning/samples.jsonl').open() as stream:
        for line in stream:
            if not line.endswith('\n'):
                continue
            msg = json.loads(line)
            in_place = last and last['common_host_ns'][0]<=msg['host_received_ns']<=last['common_host_ns'][1]
            if in_place:
                denies.update(x['tid'] for x in msg.get('admission_rejections',[]) if x['admission_errno']==122)
            for event in msg.get('events',[]):
                if event.get("terminal")!=3 or not event.get('reaped') or event.get('paths',0)<=0:
                    continue
                if in_place:
                    placement[event['tid']]+=1
                if (recovery and event['submitted_ns']>recovery[-1] and windows
                        and msg['host_received_ns']<=windows[-1]['common_host_ns'][1]):
                    workers[event['tid']]+=1
    return dict(trial=box.parent.name,box=box.name,verified_periods=verify['verified'],
                feedback_joins=bool(rows) and all(r['matched'] and r['execution'] for r in rows),
                initial_mode=verify['initial_mode'],final_mode=verify['final_mode'],
                kernel_overruns=verify['counters']['jobs_over_budget'],
                mode_fields_present=complete,modes=modes,extra_reads=len(extras),
                extra_checks_ok=all(x['load_accepted'] and x['remaining_ns']>0 for x in extras) if extras else None,
                sampled_returns_to_lo_ns=recovery,workers_after_last_return=workers,
                placement_completed=placement,placement_denied=denies,windows=[z['verified'] for z in windows],
                rows=rows)

if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
