from pathlib import Path
import sys,statistics,subprocess,fcntl
from audit_joint_stop_v1 import P,W,B,read,sha,base,extract
from stop_bounds import boundaries
sys.path.insert(0,str(B.parents[1]/'scripts/bench'))
from run_formal_motion import replace,stamp
def expand(record):
    p=B/record['directory'];t=read(p/'result.json')
    assert t['execution']==record['execution'] and sha(p/'result.json')==record['sha256']
    pt,=[x for x in read(p/'empty-stop/stop-trace-window.json')if x['Part']=='pilot'and x['ID']==record['execution']]
    a=pt['At']
    info=extract(t)
    assert info['release'] and t['route_reservations']>=2 and t['plan_jobs']>=2
    z={'pilot_dispatch_ms':(a['dispatch']-a['entry'])/1e6,'pilot_transaction_wait_ms':(a['pairTx']-a['pairBegin'])/1e6,'pilot_snapshot_ms':(a['pairPrepared']-a['pairTx'])/1e6,'durations':boundaries(t),'route_reservations':t['route_reservations'],'plan_jobs':t['plan_jobs'],'audit':str(P/(p.name+'-trace.json'))}
    if 's0Ts' in a:
        segments=[]
        for i in range(3):
            l,r=f's{i}',f's{i+1}'
            def ms(k):return (a[r+k]-a[l+k])/1e6
            same=a[l+'Tid']==a[r+'Tid'] and a[r+'CPU']>=a[l+'CPU']>=0
            segments.append(dict(wall=ms('Ts'),cpu=ms('CPU')if same else None,wait=ms('WaitNs'),n=a[r+'NWait']-a[l+'NWait'],busy=a[l+'InUse'],writers=a[l+'Writes'],other=[[key,(a[r+key]-a['entry'])/1e6] for key in ('ActionIn','ActionOut','SkillIn','SkillOut') if a[r+key]!=a[l+key]]))
        z['sampled']=segments;z['tids']=[a['s'+str(i)+'Tid']for i in range(4)]
        z['cpu_values']=[a['s'+str(i)+'CPU']for i in range(4)]
        z['last_writes_ms_from_entry']={key:(a['s0'+key]-a['entry'])/1e6 if a['s0'+key]else None for key in ('ActionIn','ActionOut','SkillIn','SkillOut')}
    print('trace',info);print('additional',z)
    return z
if __name__=='__main__':
    with (P/'postcompare.lock').open('r')as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        st=read(P/'state.json')
        assert not st['current_trial']
        rec=st['trials'][-1]
        z=expand(rec)
        for code in ['audit_joint_stop_v1.py','verify_stop_bounds_v1.py','render_stop.py']:
            subprocess.run([sys.executable,'-B',str(P/code)],check=True,stdout=subprocess.DEVNULL)
        rec.update(z);st['candidate']['reviewed']=rec['directory'];st['candidate']['stage']='diagnosed'
        st['updated']=stamp();st['status']='diagnosing';st['next_step']='按实测等待、线程耗时与生效前轨迹选择下一项优化。'
        replace(P/'state.json',st)
