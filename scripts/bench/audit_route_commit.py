"""Cross-check native base plan uploads against the exact post-request frame and one host commit."""
import argparse,json
from pathlib import Path

def audit(trial):
    read=lambda p:json.loads((trial/p).read_text())
    lines=lambda p:[json.loads(x)for x in (trial/p).read_text().splitlines()] if (trial/p).is_file()else []
    dispatch=read('fixed-dispatch-audit.json')
    gates=read('gate-during-transport.json')
    receipts=lines('clearance-commit-receipts.jsonl')
    host=lines('host-command-receipts.jsonl')
    expected=[x['execution'] for x in dispatch['steps'] if x['skill']=='semantic-navigation']
    rows=[]
    for e in (z for z in dispatch['commands'] if z['task']=='FollowRoute'):
        cmd=e['command']
        gs=[x for x in gates if x['boundary']=='motion' and x['reference']==cmd and x['task']=='FollowRoute']
        commits=[x for x in receipts if x['command']==cmd]
        physical=[x for x in host if x['command']==cmd and x['scene']==dispatch['scene'] and x['generation']==dispatch['generation']]
        ok=False
        if len(gs)==len(physical)==len(commits)==1:
            g,c,m=gs[0],commits[0],physical[0]
            ok=bool(e['matched'] and c['accepted'] and c['reused_tcp'] and
                    c['scene']==m['scene']==g['scene'] and g['generation']==c['generation']==m['generation'] and
                    c['capture_ns']==[g['host_capture_ns']] and g.get('post_request_motion') and g.get('single_staged') and
                    g.get('runtime_ack') and g['mode']=='kernel' and g['allowed'] and g['buffer_released'] and
                    g['upload_begin_ns']<=g['upload_ack_ns']<=g['guest_request_ns']<=g['guest_receive_ns']<=g['check_ns']<=g['commit_begin_ns']<=g['commit_replied_ns'] and
                    0<=g['age_upper_ns']<=1500000000 and 0<g['host_request_ns']<=g['host_capture_ns']<=g['host_serve_ns']<=c['arrival_ns']<=m['received_ns'] and
                    0<=m['received_ns']-g['host_capture_ns']==e['host_age_ns']<=1500000000)
        rows.append(dict(execution=e['execution'],command=cmd,sequence=e['frame'],age_at_host_ns=e['host_age_ns'],commits=len(commits),
                         physical=len(physical),verified=ok,guest_upper_ns=gs[0].get('age_upper_ns') if gs else None))
    return dict(verified=len(rows)==2 and len(set(expected))==2 and expected==[r['execution']for r in rows]
                and all(r['verified']for r in rows),routes=rows,trial=trial.name)
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('trial',type=Path)
    a.add_argument('--save',action='store_true')
    args=a.parse_args()
    value=audit(args.trial)
    if args.save:
        with (args.trial/'route-commit-audit.json').open('x') as stream:json.dump(value,stream,indent=2)
    print(json.dumps(value))
    raise SystemExit(0 if value['verified'] else 1)
