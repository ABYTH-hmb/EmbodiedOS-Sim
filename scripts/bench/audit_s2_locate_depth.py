"""Prove every S2 location used a real post-request frame and the original kernel age bound."""
import argparse,json
from pathlib import Path

def read(p):
    return json.loads(p.read_text())

def audit(root):
    gates=read(root/'gate-during-transport.json')
    original=read(root/'formal-start.json')
    terminal=read(root/'fixed-result.json')
    steps=terminal['executions']
    events=[json.loads(x)for x in (root/'ability-invocations.jsonl').read_text().splitlines()]
    sources={v['invocation_id']:v['execution'] for v in events if v.get('ability_task')=='LocateObject' and v['execution'] in steps}
    rows=[]
    for g in gates:
        if g['task']!='LocateObject':continue
        inv=g['invocation']
        h=g.get('host_request_ns',0)
        dt=g['host_serve_ns']-g['host_capture_ns']
        elapsed=g['guest_receive_ns']-g['guest_request_ns']
        proof=bool(g['boundary']=='locate' and g.get('post_request_motion') and g.get('post_request_locate')
            and g.get('locate_depth_request')==inv+':locate' and inv in sources
            and 0<h<=g['host_capture_ns']<=g['host_serve_ns']
            and g['scene']==original['scene'] and g['generation']==g['expected_generation']==terminal['generation']
            and g['guest_request_ns']<=g['capture_earliest_ns']<=g['capture_latest_ns']<=g['guest_receive_ns']<=g['check_ns']
            and 0<=g['age_upper_ns']==g['check_ns']-g['capture_earliest_ns']<=1500000000
            and g['mode']=='kernel' and g['allowed'] and g['buffer_released'] and g['size']>0)
        rows.append(dict(invocation=inv,execution=sources.get(inv),verified=proof,
            sequence=g['sequence'],age_upper_ns=g['age_upper_ns'],age_lower_ns=g['age_lower_ns'],
            sensor_to_serve_ns=dt,request_duration_ns=elapsed,receive_to_gate_ns=g['check_ns']-g['guest_receive_ns']))
    matched=set(z['invocation'] for z in rows)==set(sources) and len(rows)==len(sources)
    return dict(trial=root.name,verified=bool(len(steps)==4 and matched and rows and all(z['verified']for z in rows)
                and any(z['execution']==steps[-1]for z in rows)),invocations=len(sources),observations=rows)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trial',type=Path)
    parser.add_argument('--save',action='store_true')
    args=parser.parse_args()
    r=audit(args.trial)
    if args.save:
        with (args.trial/'locate-depth-audit.json').open('x')as f:json.dump(r,f,indent=2)
    print(json.dumps(r))
