from pathlib import Path
import os,sys,runpy,time,json,csv,hashlib,collections,math,statistics,datetime as dt
C=Path(__file__).resolve().parent.parent;B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';Q=W/'ce-validation';S=Path('scripts/bench');Doc=Path('docs');K=P/'kernel-ack-v89a';A=K/'tgoskits'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
def csvr(f):
 with f.open(encoding='utf-8-sig')as h:return list(csv.DictReader(h))
def savecsv(f,rows):
 with f.open("w",encoding="utf-8-sig",newline='')as fp:
  writer=csv.DictWriter(fp,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def save(f,obj):
 tmp=f.with_suffix(f.suffix+'.new');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2));tmp.replace(f)
def now():return dt.datetime.now().astimezone().isoformat(timespec='seconds')

import contextlib,fcntl,difflib
D=C/'formal-241'
ctl=runpy.run_path(str(D/'start.py'));seal=read(C/'已锁版.json');key=ctl['canonical'](seal)
a=read(D/'matrix.json');st=read(C/'正式状态.json')
assert __debug__ and st['phase']=='failure_retained' and st['slot']=='stop-empty-005'
assert not ctl['M']['alive'](st['owner'],st['ticks'])
assert all(sha(k)==v for k,v in seal['evidence'].items())
ctl['guard']()
with (R/'owner.lock').open('a') as owner,contextlib.ExitStack()as g:
 fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
 u,s=runpy.run_path(str(R/'pair.py'))['locked'](g)
 assert not list(u['fm'].qemu_pids()) and not s['current_trial'] and not s['formal241']['running']
 stats,done=ctl['coverage'](a,key)
 assert stats['reviewed']==5 and stats['failed']==2 and stats['passed']==3
 name=st['slot'];q=done[name];t=B/q['directory'];r=read(t/'result.json')
 proof=read(D/'proofs'/(q['dispatch']+'.json'));x=proof['record']
 tr=P/'stop-v239a'/Path(x['audit']).name;v=read(tr)
 assert r['execution']==q['execution']==v['execution']==x['execution']
 assert v['release'] and v['duplicate'] and v['invalid'] and v['delta_mm']==x['stop_mm']<5
 assert not q['results'][0][2] and not proof['checks_passed'] and v['passed']
 assert not x['schedule_ok'] and x['physical_pass'] and x['paired'] and r['hold'] and r['status']=='stopped'
 assert all(x['checks'].values()) and x['input_ok'] and x['pinned_once']
 assert r['peak_after_hold_mm']<5 and r['invalid_mm']==0
 assert read(t/'exp_a/scene-release.json')['guest_released'] and read(t/'exp_a/scene-release.json')['scene_released']
 p,=[l['At'] for l in read(t/'empty-stop/stop-trace-window.json') if l['Part']=='pilot' and l['ID']==q['execution']]
 assert p['profileAfterExhaust']-p['profileBeforeExhaust']==1
 assert p['profileTID']==p['profileEndTID']==352 and x['tids']==[352]*4
 keys='entry profileRegistered lookupEnter lookupUncontended lookupExit lock uncontendedStop locked s0Ts s3Ts profileReleased dispatch'.split()
 assert all(p[a]<=p[b] for a,b in zip(keys,keys[1:]))
 assert all(p[j]==0 for j in ('profileRegisterErr','profileBeforeErr','profileAfterErr','profileReleaseErr'))
 manifest=read(D/'dispatch-review-01/manifest.json')
 assert all(sha(k)==v for k,v in manifest['changes'].items())
 f=D/'failure-review.json';review=read(f);assert set(review)=={'stop-empty-002'} and review['stop-empty-002']['receipt']==ctl['canonical'](done['stop-empty-002'])
 ctl['exclusive'](D/'dispatch-review-01/before-empty005.json',review)
 msg='空载第5轮物理停止3.854毫米、保持峰值0.000027毫米，调度预算耗尽从0增加至1，保留严格失败。线程352始终一致，无锁竞争标记、计费与注册释放均可验证。快照20.95毫秒，配对读取CPU 3.256毫秒，较第4轮1.66和0.482明显增加。未能确定底层等待来源。已停稳，非法和重复请求验证通过，场景及虚拟机释放。下一轮独立仿真实例按原预算执行。'
 review[name]=dict(receipt=ctl['canonical'](q),safe_to_continue=True,analysis=msg,time=now(),execution=q['execution'],trace=str(tr),trace_sha=sha(tr),proof_sha=sha(D/'proofs'/(q['dispatch']+'.json')))
 save(f,review)
 print('failure retained',name,len(read(f)),p['profileAfterCPU']-p['profileBeforeCPU'])
