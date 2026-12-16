from pathlib import Path
import sys,os,datetime,subprocess,json,time,hashlib,ast,shutil
w=Path("build/bench/D2-opt2-integration");b=w.parent;q=w/"ce-validation";d=Path("scripts/bench");sys.path[:0]=[str(d),str(b/"D2-hwaccel-verification"),str(w)]
def read(f):return json.loads(f.read_text())if f.is_file()else {}
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
from audit_carry_windows import persist
import run_formal_motion as fm
f=d/'run_matched_empty_stop_v11.py'
out=q/'reviews/matched-empty-stop-v11'
order=w/'matched-empty-stop-order-v11.json'
state=w/'matched-empty-stop-state.json'

st=read(state);nm=st["directory"];td=b/nm;m=read(td/'measurement.json');sub=td/'empty-stop'

import run_matched_empty_stop_v11 as c
assert __debug__ and len(sys.argv)==2 and st['index']==int(sys.argv[1]) and not list(c.qemu_pids())
assert st['phase']=='verified' and st['formal'] and not st['passed'] and st['paired']
assert digest(order)==read(out/'registration.json')['order']=='af1a79a89d60384821dd883b86f0cb6bef82fcbb1269dc6c1b31a54035dc4fca'
idx=st['index']
series=read(order)
r=series['runs'][idx-1]
root,job,receipt,mark=c.paths(r)
mat=read(c.MATRIX)
assert read(job)==r and root.resolve()==td.resolve() and read(mark)==st and st['result']==digest(root/'result.json') and digest(receipt)==st['receipt']
assert st['matrix']==digest(c.MATRIX)==read(w/'formal-coverage-audit.json')['matrix_sha256']
assert read(root/'result.json')==c.select(mat,r['group'])['trials'][r['group_round']-1]
assert all(digest(Path(k))==hs for k,hs in r['source_sha256'].items())
assert not any(p.exists()for nextrow in series['runs'][idx:] for p in c.paths(nextrow))
ev=c.audit(root,r)
assert all(m[k]==v for k,v in ev.items()) and not ev['passed']
release=read(root/'exp_a/scene-release.json')
assert release['guest_released'] and release['scene_released'] and release['retired_scene']==ev['scene']
proof=out/(nm+'-reviewed.json');review=read(proof)
assert digest(proof)==st['review'] and review['paired'] and review['evidence']==ev
for name,rel in [('stop_clock','host-stop-timing.jsonl'),('commands','host-command-receipts.jsonl'),('power','host-power.json'),('release','exp_a/scene-release.json'),('measurement','measurement.json')]:
 assert review[name]==digest(td/rel)
assert all(digest(td/key)==v for key,v in review['files'].items())
assert [k for k,v in ev['checks'].items()if not v]==['request_limit']
tr={v['Part']:v for v in read(sub/'stop-trace-window.json')}
assert tr['pilot']['ID']==tr['server']['ID']==m['execution'] and tr['motionWorker']['ID']==tr['execution']['ID']
assert tr['mujoco']['ID']==m['commands']['stop'][0]==tr['execution']['ID']+':command'
def ms(a,b):
 def ns(x):
  name,at=x.split('.');return tr[name]['At'][at]
 return (ns(b)-ns(a))/1e6
ts='server.httpEnter server.targetLocated server.projectAuthorized server.entry server.admitted server.reloaded server.identityConfirmed server.save server.send server.writerDequeued server.wireWritten pilot.entry pilot.locked pilot.decisions pilot.activeCheck pilot.ownerCheck pilot.pairBegin pilot.pairTx pilot.skillPinned pilot.actionReturned pilot.pairPrepared pilot.dispatch runner.http pilot.requestWritten motionWorker.received motionWorker.queued motionWorker.wake execution.entry execution.save execution.prepared execution.sdk mujoco.post mujoco.return execution.saved execution.snapshot execution.evidence'.split()
spans={a+'..'+b:ms(a,b) for a,b in zip(ts,ts[1:])}
spans['pilot.commitStart..pilot.pairCommit']=ms('pilot.commitStart','pilot.pairCommit')
spans['server.send..pilot.entry']=ms('server.send','pilot.entry')
spans['pilot.requestWritten..motionWorker.received']=ms('pilot.requestWritten','motionWorker.received')
host,=[json.loads(line)for line in (td/'host-stop-timing.jsonl').read_text().splitlines()if json.loads(line)['Part']=='stop_command']
issued=read(sub/'stop-clock.json')['request_ns']
hostms={k:(v-issued)/1e6 for k,v in host['At'].items()}
assert st['stop_mm']>=5 and st['hold_mm']<5 and m['hold'] and m['status']=='stopped'
pos=read(sub/'stop.json')['pos_at_stop_cmd']
import math
points=[dict(t_ms=(v['t_ns']-issued)/1e6,mm=math.dist(v['base_pos'][:2],pos[:2])*1000,hold=v['in_hold']) for v in map(json.loads,(sub/'stop.jsonl').read_text().splitlines())if issued<=v['t_ns']<=issued+int((m['request_to_hold_ms']+1)*1e6)]
assert points and any(pt['mm']>=5 for pt in points)
quals=[]
for row in series['qualification']:
 base,_,rr,mm=c.paths(row);a=read(mm)
 assert a['passed']and a['paired']and not a['formal']and a['result']==digest(base/'result.json') and a['receipt']==digest(rr) and a['review']==digest(out/(base.name+'-reviewed.json'))
 assert read(base/'exp_a/scene-release.json')['guest_released'] and read(base/'exp_a/scene-release.json')['scene_released']
 quals.append(dict(group=row['group'],stop_mm=a['stop_mm'],effect_ms=read(out/(base.name+'-reviewed.json'))['evidence']['request_to_effect_ms'],marker=digest(mm)))
assert {v['group']for v in quals}=={'Opt2','Opt1+Opt2'}
doc=dict(order=digest(order),verified=st,evidence=ev,release=digest(td/'exp_a/scene-release.json'),guest_ms=spans,host_ms_from_request=hostms,trajectory=points,worker=tr['motionWorker'],qualifications=quals,
 classification='valid_formal_distance_failure',preserve_failure=True,reissue=False,continue_from=idx+1,
 finding='完整实测，停止到位但请求至稳定距离超限。重复请求、非法速度、物理保持及内核参与等其他判据通过。原失败计入矩阵，不重跑、不替换，不在正式批次中途变更机制。')
rec=out/('reconciled-formal-%02d.json'%idx)
if not rec.exists():persist(rec,doc)
assert read(rec)==doc
print('archive',rec.name,digest(rec),quals,points,[(k,round(v,3)) for k,v in spans.items() if v>=4])
