"""Single isolated wrist round with original instrumentation and four S4 loads."""
from contextlib import ExitStack
import time
from matched_wrist_round import matched_round
from native_matched_motion import enable_pressure,finish_pressure
from native_measurement import read,save
from native_posture_measurement import terminal

def run_round(client,guest,trial,spec):
    from scheduler_receipts import read_receipts
    cfg=read(guest/'continue-run.json')
    start=read(trial/'formal-start.json')
    assert start['scene']==client.instance_id and spec['load']=='S4'
    audit={}
    class Observer:
        def __getattr__(self,key):
            return getattr(client,key)
        def run_ability_debug(self,*args,**kwargs):
            assert 'begin_ns' not in audit
            audit['begin_ns']=time.monotonic_ns()
            try:
                result=client.run_ability_debug(*args,**kwargs)
            finally:
                audit['end_ns']=time.monotonic_ns()
            audit['response']=result
            return result
    with ExitStack()as owners:
        def activate(generation):
            assert generation==client.generation
            audit.update(generation=generation,reset_done_ns=time.monotonic_ns())
            audit['before']=client.get_embodied_status()['counters']
            audit['offsets']={k:len(read_receipts(guest,k))for k in ('accel','gate','scheduler','feedback')}
            save(trial/'wrist-before.json',audit)
            enable_pressure(owners,client,guest,trial,cfg,spec,audit)
        row=matched_round(Observer(),trial,spec['group_round'],activate)
        save(trial/'wrist-raw.json',row)
        if row.get('debug_id'):
            audit['terminal']=terminal(client,row['debug_id']+':command',audit['generation'])
        save(trial/'wrist-events.json',audit)
        if 'end_ns'in audit:
            finish_pressure(trial,audit)
    streams={k:read_receipts(guest,k,skip_lines=n)for k,n in audit['offsets'].items()}
    save(trial/'wrist-after.json',dict(counters=client.get_embodied_status()['counters'],streams=streams))
    return row,audit,streams
