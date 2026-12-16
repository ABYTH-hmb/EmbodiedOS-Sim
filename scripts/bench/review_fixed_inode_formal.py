"""Verify the archived S4 fixed trial between scene release and the next dispatch."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

from audit_carry_windows import persist
from audit_matched_s2 import audit as audit_matched
from audit_s2_inode import audit as audit_kernel
from audit_trajectory_clock import inspect as trajectory_clock

VERSION = 'fixed-inode-reader-v1'


def read(path):
    return json.loads(path.read_bytes())


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def pressure(data, end_ns):
    records = [json.loads(v)['host_received_ns'] for v in data.read_bytes().splitlines()]
    ending = read(data.parent/'end.json')
    require(ending.get('released', ending.get('ok')), 'Background load has not been released')
    return dict(samples=len(records),
                max_gap_s=max((v-u)/1e9 for u, v in zip(records, records[1:])),
                last_to_end_s=(end_ns-records[-1])/1e9)


def audit_archived(work, row, *, replay=False):
    """Compare receipts without sending further commands. Replay cannot enter the formal ledger."""
    name = row['directory']
    t = work.parent/name
    reviews = work/'ce-validation/reviews'
    priority = read(t/'priority-verdict.json')
    released = read(t/'exp_a/scene-release.json')
    require(priority['passed'] and released['guest_released'] and released['scene_released'], 'No verified release')
    fixed = read(t/'fixed-result.json')
    require(row['scenario']=='S2' and row['load']=='S4' and row['locate_seed']=='grasp-stream-v9', 'Wrong scenario')
    require(all(fixed[k]==row[k] for k in ('directory','group','formal','group_round','seed_image','load')), 'Registered identity differs')
    if not replay:
        require(row['formal'] and row.get('fixed_kernel')==VERSION, 'Not a registered fixed kernel trial')
        transition = read(work/VERSION/'formal-transition.json')
        require(transition['ready'] and name in transition['changes'], 'Not in approved transition')
    if row['formal']:
        terminal = read(t/'s4-formal-terminal.json')
        matrix = read(work/'formal-matrix.json')
        cell, = [c for c in matrix['formal_cells'] if c['case']=='固定四步' and c['group']==row['group'] and c['load']=='S4']
        require([v for v in cell['trials'] if v['group_round']==row['group_round']]==[terminal] and
                terminal['directory']==name and terminal['passed'], 'Formal terminal is missing or ambiguous')
    if row.get('fixed_kernel')==VERSION:
        kernel = audit_kernel(t)
        require(kernel==read(t/'s2-inode-audit.json') and kernel['verified'], 'Kernel mismatch')
    else:
        require(replay, 'Unregistered kernel')
        kernel = None
    suffix = '-matched-method.json' if row['formal'] else '-qualification-method.json'
    method = audit_matched(t, work, qualification=not row['formal'])
    require(method==read(reviews/(name+suffix)) and method['method_verified'], 'Method audit mismatch')
    a = read(reviews/(name+'-detailed-transport.json'))
    alignment = read(reviews/(name+'-alignment-readback.json'))
    require(alignment['verified'] and alignment['measured_group'] and a['strict_evidence'] and a['posture_verified'],
            'Incomplete transport evidence')
    require(method['steps']==a['steps'] and len({s['id'] for s in a['steps']})==4 and
            all(s['status']=='completed' for s in a['steps']), 'Incomplete execution')
    require(a['tool_counts']['Release']==2 and method['strict_physical'] and a['physical']==method['measured'], 'Transport not confirmed')
    clock = trajectory_clock(next((t/'trajectories').glob('*.jsonl')))
    require(not clock['requires_review'] and not a['terminal_clock']['requires_review'], 'Discontinuous clock')
    stream = method['grasp_stream']
    require(stream['verified'] and stream==read(t/'grasp-stream-audit.json'), 'Missing fresh feedback')
    feedback = [dict(task=f['task'], stable_ms=f['confirmed_ms'], remaining_ms=f['remaining_ms'])
                for f in a['feedback'] if f['task'] in ('LiftHeldObject','VerifyGrasp')]
    for task, threshold in (('LiftHeldObject',120), ('VerifyGrasp',500)):
        selected = [f for f in feedback if f['task']==task]
        require(len(selected)>=2 and all(f['stable_ms']>=threshold and f['remaining_ms']>=0 for f in selected),
                'Invalid stability interval: '+task)
    timing = a['timing']
    expected = timing['samples'] if row['group']=='Opt1+Opt2' else 0
    require(timing['samples']>0 and timing['period']['consistent'] and timing['period']['matched_jobs']==expected,
            'Control accounting differs')
    overlap = read(t/'s4-overlap.json')
    require(all(overlap[k] for k in ('verified','strict_s4_verified','same_settings','same_disk','same_virtualization','same_runtime','physical_pass'))
            and len(a['overlap'])==4 and all(v['verified'] for v in a['overlap']), 'S4 overlap not verified')
    end = read(t/'result.json')['loads']['S4']['rounds'][0]['steps'][-1]['terminal_observed_monotonic_ns']
    gaps = {p.parent.name:pressure(p,end) for p in t.glob('background-*/samples.jsonl')}
    require(set(gaps)=={'background-planning','background-buffer','background-cpu','background-browser'}, 'Missing load')
    return dict(trial=name, formal=row['formal'], replay=replay, group=row['group'], round=row['group_round'],
                version=row.get('fixed_kernel'), verified=True, kernel=kernel, execution=a['steps'], physical=a['physical'],
                dual_contact_samples=a['dual'], load_windows=feedback, force=a['force_extrema'], stream=stream,
                clock=clock, periods=timing, pressure_gaps=gaps, overlap=a['overlap'],
                terminal_sha256=hashlib.sha256((t/'priority-verdict.json').read_bytes()).hexdigest())


def review_registered(work, name):
    """Existing controller stops on failures. Recheck all reported successes before continuing."""
    row, = [v for v in read(work/'s4-priority-order.json')['runs'] if v['directory']==name]
    if not row['formal'] or row.get('fixed_kernel')!=VERSION:
        return
    verdict = work.parent/name/'priority-verdict.json'
    if not verdict.is_file() or not read(verdict)['passed']:
        return
    reviews = work/'ce-validation/reviews'
    reader = reviews/'grasp-stream-v9-change/read_fixed_grasp.py'
    repo = work.resolve().parents[2]
    proc = subprocess.run([sys.executable, '-B', str(reader.resolve()), name], cwd=repo,
                          stdin=subprocess.DEVNULL, capture_output=True)
    require(proc.returncode==0, 'Run read_fixed_grasp.py on '+name+' for details')
    result = audit_archived(work, row)
    persist(reviews/VERSION/(name+'-review.json'), result)
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trial', type=Path)
    args = parser.parse_args()
    path = args.trial.resolve()
    result = review_registered(path.parent/'D2-opt2-integration', path.name)
    require(result, 'Not a successful formal trial of this kernel')
    print(result['trial'], result['verified'], result['physical'])
