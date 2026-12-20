"""Project durations into bounds without subtracting timestamps between machines."""
from audit_joint_stop_v1 import *
def boundaries(t):
    p=B/t['directory']
    meta=read(p/'empty-stop/stop-clock.json')
    command=t['commands']['stop'][0]
    h,=[x['At']for x in [json.loads(s) for s in (p/'host-stop-timing.jsonl').read_text().splitlines()]if x['ID']==command]
    a,=[s['At']for s in read(p/'empty-stop/stop-trace-window.json')if s['Part']=='mujoco'and s['ID']==command]
    d=t['ms_from_pilot_entry']
    srv=d['server_httpEnter']
    assert abs((h['effect']-meta['request_ns'])/1e6-t['request_to_effect_ms'])<0.0001
    assert h['entry']<=h['lock']<=h['validated']<=h['physics']<=h['effect']<=h['return']
    guest=d['sdk_post']-srv
    sdk=(a['return']-a['post'])/1e6
    host=(h['effect']-h['entry'])/1e6
    unaccounted=t['request_to_effect_ms']-guest-host
    # Bounds use durations only, and rely on rate stability over milliseconds.
    return dict(effect=t['request_to_effect_ms'],guest_ms=guest,store_ms=d['server_send']-d['server_save'],
                handler_to_wire_ms=d['server_wireWritten']-srv,sdk_rtt_ms=sdk,
                sim_entry_to_effect_ms=host,ingress_lower_ms=max(0,t['request_to_effect_ms']-guest-sdk),
                ingress_upper_ms=unaccounted,
                server_exit_ms=d['server_return']-srv)

