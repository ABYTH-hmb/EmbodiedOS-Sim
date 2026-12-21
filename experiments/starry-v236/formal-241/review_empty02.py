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
assert __debug__ and st['phase']=='failure_retained' and st['slot']=='stop-empty-002'
assert not ctl['M']['alive'](st['owner'],st['ticks'])
assert all(sha(k)==v for k,v in seal['evidence'].items())
ctl['guard']()
with (R/'owner.lock').open('a') as owner,contextlib.ExitStack()as g:
 fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
 u,s=runpy.run_path(str(R/'pair.py'))['locked'](g)
 assert not list(u['fm'].qemu_pids()) and not s['current_trial'] and not s['formal241']['running']
 stats,done=ctl['coverage'](a,key)
 assert stats['reviewed']==2 and stats['failed']==1 and stats['passed']==1
 name=st['slot'];q=done[name];t=B/q['directory'];r=read(t/'result.json')
 proof=read(D/'proofs'/(q['dispatch']+'.json'));x=proof['record']
 tr=P/'stop-v239a'/Path(x['audit']).name;v=read(tr)
 assert r['execution']==q['execution']==v['execution']==x['execution']
 assert v['release'] and v['duplicate'] and v['invalid'] and v['delta_mm']==x['stop_mm']>5
 assert not q['results'][0][2] and not proof['checks_passed'] and not v['passed']
 assert x['policy_ok'] and x['schedule_ok'] and x['paired'] and r['hold'] and r['status']=='stopped'
 assert [k for k,z in x['checks'].items()if not z]==['request_limit']
 assert r['peak_after_hold_mm']<5 and r['invalid_mm']==0
 assert read(t/'exp_a/scene-release.json')['guest_released'] and read(t/'exp_a/scene-release.json')['scene_released']
 assert not (D/'failure-review.json').exists()
 h=D/'dispatch-review-01';h.mkdir()
 for f in (C/'正式状态.json',D/'handoff.json',D/'coverage.json',D/'start.py',D/'stops.py'):
  (h/f.name).write_bytes(f.read_bytes())
 msg='空载第2轮停车5.60418毫米超过5毫米，保留失败。接近停止时估速0.06884米每秒，高于首轮0.05599。生效76.96毫秒，首轮57.25。入口等待下界27.83毫秒，高于首轮上界12.77，处理到发出23.81对11.64毫秒。确认67.36毫秒，保持后峰值0.00001184毫米。仅距离失败，已停止并保持，重复请求及非法输入、调度、场景和虚拟机释放均确认。后续使用全新仿真实例独立测量，不复用运动状态。'
 ctl['exclusive'](D/'failure-review.json',{name:dict(receipt=ctl['canonical'](q),safe_to_continue=True,analysis=msg,time=now(),execution=q['execution'],trace=str(tr),trace_sha=sha(tr),proof_sha=sha(D/'proofs'/(q['dispatch']+'.json')))})
 print('failed receipt retained, no active guest',flush=True)
