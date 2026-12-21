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


import fcntl,subprocess as sp,traceback
D=C/'formal-241';m=runpy.run_path(str(R/'relay142.py'))
def phase(status,**extra):
 v=dict(pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),updated=now(),phase=status,**extra)
 save(D/'handoff.json',v)
 with (D/'handoff.jsonl').open('a')as f:f.write(json.dumps(v,ensure_ascii=False)+'\n')
def guard():
 assert __debug__ and dt.datetime.now()<dt.datetime(2026,12,20,16,30)
 assert not any(p.exists()for p in (C/'已锁版.json',C/'正式状态.json',C/'PAUSE',D/'PAUSE',C/'kernel236/PAUSE',C/'stops-239/PAUSE',C/'s4-238/PAUSE'))
def released():
 guard()
 with (R/'owner.lock').open('a')as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  o=read(R/'owner.json')
  assert not m['alive'](o['pid'],o['ticks']) and not read(P/'state.json')['current_trial']
  assert not list(R.glob('nl*/pending.json')) and not list((R/'pending').glob('*.json')) and not list((C/'stops-239').glob('*.pending.json'))
  assert not any(p.read_text().strip().startswith('qemu-system')for p in Path('/proc').glob('[0-9]*/comm')if p.exists())
def invoke(name,*args):
 released()
 log=D/('step-%d-%s.log'%(time.time_ns(),name))
 phase('select_and_start'if '--select-and-start'in args else 'preflight',step=name,log=log.name)
 with log.open('xb') as h:sp.run([sys.executable,'-Bu',str(D/(name+'.py')),*args],stdout=h,stderr=sp.STDOUT,check=True)
def summary():
 s=read(P/'state.json')
 k=read(C/'kernel236/build/seal.json')['kernel'];assert k==read(D/'matrix.json')['kernel']
 lines=['# 双核资格实测对照','',now()+'。同版并发须两次独立开机各通过 16 轮。空闲为真实原句，满载为四项干扰下同轮双箱。下表耗时和落点按箱平均，首帧校验是首次定位的深度校验中位数。均为筛选试次。','','|组别|空闲完成|整箱秒|首次方案秒|首次动作秒|首帧通过|校验毫秒|落点毫米|','|---|---:|---:|---:|---:|---:|---:|---:|']
 for v,x in read(C/'kernel236/metrics-5.json').items():
  lines.append('|v%s|%d|%.2f|%.2f|%.2f|%d|%.2f|%.4f|'%(v,x['count'],x['elapsed']['mean'],x['plan']['mean'],x['first']['mean'],x['first_depth_ok']['total'],x['first_depth_ms']['med'],x['mm']['mean']))
 lines+=['','|满载组别|严格通过对数|箱数|整箱秒|落点毫米|附加传输诊断通过对数|','|---|---:|---:|---:|---:|---:|']
 for v in ['202','203','238']:
  r=s['chain'+v+'a']['records'];b=[x for p in r for x in p['boxes']]
  assert len(r)==5 and len(b)==10
  lines.append('|v%s|%d|%d|%.2f|%.4f|%d|'%(v,sum(p['strict']==2 and p['passed']for p in r),len(b),statistics.mean(x['elapsed_s']for x in b),statistics.mean(x['final_xy_mm']for x in b),sum(bool(p['clean_wire'])for p in r)))
 lines+=['','v202 使用 v200 内核。v203 是原双核，含两对失败后的独立重测，首次为 3/5 对。v238 使用 v236 内核。第 2 对原始搬运完成，最终几何复核曾拒绝一次过期帧，新增读图与命令导致严格计数不符。表中第 2 对为独立重测，首测失败单列见 ../s4-242/failure-r2/审查.md。附加传输诊断与严格物理验收分开。','',
 '[三路并发](../kernel236/三路对照.md) · [急停](../stops-239/急停资格.md) · [五轮空闲逐箱数据](../kernel236/rounds-5.csv)']
 (D/'资格对照.md').write_text('\n'.join(lines)+'\n')
def main():
 guard();phase('waiting_for_stops')
 while True:
  guard()
  o=read(C/'stops-239/phase.json')
  if o['phase']=='qualification_reviewed' and not m['alive'](o['pid'],o['ticks']):break
  assert o['phase'] not in ['review_required','failed_retained'] and m['alive'](o['pid'],o['ticks'])
  time.sleep(12)
 released()
 for f in ('kernel236/handoff.json','kernel236/pipeline.json','s4-238/handoff.json'):
  a=read(C/f);assert not m['alive'](a['pid'],a['ticks'])
 for item in ['matrix','parallel','single','full','idle','fixed','pilot','grouped','motion','vision','wrist','abilities']:
  invoke(item,'--prepare')
 invoke('check')
 invoke('inventory')
 summary()
 invoke('start','--check')
 c=runpy.run_path(str(D/'start.py'))
 assert all(c['preconditions']().values())
 invoke('start','--select-and-start')
 a=read(C/'正式状态.json')
 phase('returned',formal_phase=a['phase'])
with (D/'handoff.lock').open('a')as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert not (D/'handoff.json').exists()
 try:main()
 except Exception as e:
  phase('review_required',kind=type(e).__name__,previous=read(D/'handoff.json')if (D/'handoff.json').exists()else {},frames=[(Path(f.filename).name,f.lineno)for f in traceback.extract_tb(e.__traceback__)[-6:]])
  sys.exit(1)
