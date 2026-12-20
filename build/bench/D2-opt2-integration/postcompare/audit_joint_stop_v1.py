"""Verify stop trials against the untouched original baseline. Does not launch anything."""
import json,sys,csv,hashlib,math,statistics
from pathlib import Path
P=Path(__file__).resolve().parent
B=P.parents[1]
W=P.parent
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert __debug__ and sha(W/'formal-matrix.json')==sha(P/'baseline-ed50f4d/formal-matrix.json')
joint='Opt1+Opt2'
base,=[c['trials'] for c in read(W/'formal-matrix.json')['formal_cells'] if c['group']==joint and c['case'].startswith('空载停止')]
assert len(base)==10 and sum(t['passed']for t in base)==6

def dxy(s,t):return math.hypot(s['base_pos'][0]-t['base_pos'][0],s['base_pos'][1]-t['base_pos'][1])*1000
def stoptrace(t,carried=False):
 x=B/t['directory']/('loaded-stop' if carried else 'empty-stop')
 path=x/('carry.jsonl' if carried else 'stop.jsonl')
 start=t['motion']['before_ns']+round(t['motion']['prior_gap_ms']*1e6) if carried else read(x/'stop-clock.json')['request_ns']
 seq=[json.loads(p)for p in path.read_text().splitlines()]
 before=[s for s in seq if s['t_ns']<=start]
 prev=before[-1]
 motion=next(s for s in seq if s['t_ns']>=start and s['in_hold'])
 eff=t['request_to_effect_ms']
 last=next(s for s in reversed(seq)if s['t_ns']<=start+eff*1e6)
 origin=prev if carried else dict(base_pos=read(x/'stop.json')['pos_at_stop_cmd'])
 endpoint=seq[-1]if carried else dict(base_pos=read(x/'stop.json')['pos_after_settle'])
 delta=dxy(endpoint,origin)
 hold=dxy(motion,seq[-1])
 v=dxy(prev,before[-2])*1e6/(prev['t_ns']-before[-2]['t_ns'])
 assert abs(delta-t['request_to_settle_mm'])<1e-4,(delta,t['request_to_settle_mm'])
 return dict(r=t['group_round'],passed=t['passed'],prev_ms=(start-prev['t_ns'])/1e6,speed_approx_mps=v,command_ms=eff,last_before_effect_ms=(last['t_ns']-start)/1e6,last_before_effect_mm=dxy(last,origin),delta_mm=delta,after_hold_mm=hold)

def extract(t):
    x=B/t['directory']
    tr=stoptrace(t)
    a=t['ms_from_pilot_entry']
    trace=read(x/'empty-stop/stop-trace-window.json')
    workers=[r for r in trace if r['Part']=='motionWorker']
    assert len(workers)==1 and workers[0]['ID']+':command'==t['commands']['stop'][0]
    assert t['paired'] and t['checks']['continuous'] and t['checks']['scheduling'] and t['checks']['accel'] and t['checks']['sensor']
    assert read(x/'exp_a/scene-release.json')['scene_released']
    assert t['passed']==(all(t['checks'].values()) and tr['delta_mm']<5 and t['peak_after_hold_mm']<5)
    tr.update(execution=t['execution'],name=t['directory'],phase_hold_peak_mm=t['peak_after_hold_mm'],
              pilot_pre_ms=a['dispatch'],write_to_receive_ms=a['worker_received']-a['requestWritten'],
              runner_to_receive_ms=a['worker_received']-a['runner_entry'],
              queue_to_wake_ms=a['worker_wake']-a['worker_queued'],receive_to_sdk_ms=a['sdk_post']-a['worker_received'],
              server_to_wire_ms=a['server_wireWritten']-a['server_httpEnter'],wire_to_pilot_ms=-a['server_wireWritten'],
              duplicate=t['checks']['duplicate'],invalid=t['checks']['invalid'],invalid_http=t['invalid_http'],
              jobs=t['counters']['jobs_completed'],grants=t['counters']['accel_worker_grants'],imports=t['counters']['buffer_imported_objects'],
              release=read(x/'exp_a/scene-release.json')['guest_released'])
    return tr
def stats(rows):
    keys='queue_to_wake_ms write_to_receive_ms runner_to_receive_ms receive_to_sdk_ms server_to_wire_ms wire_to_pilot_ms pilot_pre_ms speed_approx_mps command_ms delta_mm'.split()
    return dict(n=len(rows),passed=sum(z['passed']for z in rows),worst=max(z['delta_mm']for z in rows),**{k:round(statistics.median(z[k]for z in rows),5) for k in keys})
def analyze():
    control=[extract(t)for t in base]
    print('base',stats(control))
    for val in (True,False):print('baseline pass='+str(val),stats([t for t in control if t['passed']==val]))
    for trial in read(P/'state.json')['trials']:
        x=B/trial['directory']
        assert sha(x/'result.json')==trial['sha256']
        t=read(x/'result.json')
        assert t['group']==joint and t['execution']==trial['execution'] and not t['formal']
        item=extract(t)
        out=P/(trial['directory']+'-trace.json')
        if not out.exists():
            with out.open('x')as p:json.dump(item,p,ensure_ascii=False,indent=2)
        assert read(out)==item
        print(item)
if __name__=='__main__':analyze()
