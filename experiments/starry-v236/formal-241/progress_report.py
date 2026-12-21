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

import fcntl
D=C/'formal-241'
def busy(f):
 with f.open('rb')as h:
  try:fcntl.flock(h,fcntl.LOCK_SH|fcntl.LOCK_NB);return False
  except BlockingIOError:return True
def alive(pid,ticks):
 f=Path('/proc')/str(pid)/'stat'
 if not f.exists():return False
 vals=f.read_text().rsplit(')',1)[1].split()
 return vals[0]!='Z' and int(vals[19])==int(ticks)
a=read(D/'matrix.json');st=read(C/'正式状态.json');o=read(R/'owner.json');s=read(P/'state.json');seal=read(C/'已锁版.json')
m=runpy.run_path(str(D/'matrix.py'));key=m['canonical'](seal)
assert seal['matrix']==m['canonical'](a) and seal['kernel']==a['kernel']
print(now(),st['phase'],st.get('slot'),st['updated'],s['current_trial'],seal['kernel'][:16])
print('owner',o['role'],o['pid'],alive(o['pid'],o['ticks']),busy(R/'owner.lock'),'status',alive(st['owner'],st['ticks']))
h=read(D/'handoff.json');print('handoff',h['phase'],h['pid'],alive(h['pid'],h['ticks']),busy(D/'handoff.lock'))
receipts={p.stem:read(p)for p in (D/'accepted').glob('*.json')}
for tag,q in receipts.items():
 assert q['slot']==tag and q['seal']==key and q['kernel']==seal['kernel'] and q['formal'] and q['released'] and q['verified']
stats=m['totals'](a,receipts)
print('scored',*(stats[k] for k in ('directories','reviewed','passed','failed','remaining')),'consistent',all(st[k]==stats[k]for k in ('directories','reviewed','passed','failed','remaining')))
for p in (D/'pending').glob('*.json'):
 ticket=read(p);print('ticket',ticket['slot'],ticket['id']==st.get('dispatch'),ticket['owner']==o['pid'],ticket['seal']==key,sha(ticket['runner'])==ticket['runner_sha'])
if s['current_trial']:
 t=B/s['current_trial']
 if (t/'formal-start.json').exists():
  r=read(t/'formal-start.json');print('started',r.get('formal'),r.get('kernel')==seal['kernel'],r.get('resources')==seal['resources'])
 if (t/'qemu-identity.json').exists():
  r=read(t/'qemu-identity.json');print('cores',r.get('vcpu_handles'),r.get('kvm_vm_open'))
 items=[p for p in t.rglob('*')if p.is_file() and 'private'not in p.name and p.suffix in ('.jsonl','.log','.json')]
 print('live',[(p.name,p.stat().st_size,int(time.time()-p.stat().st_mtime))for p in sorted(items,key=lambda p:-p.stat().st_mtime)[:4]])
for p in sorted((D/'accepted').glob('*.json'),key=lambda p:-p.stat().st_mtime)[:4]:
 q=receipts[p.stem];proof=D/'proofs'/(q['dispatch']+'.json')
 print(p.stem,len(q['results']),sum(x[2]for x in q['results']),q.get('execution'))
 if p.stem.startswith('stop-') and proof.exists():
  r=read(proof)['record'];print({k:r[k]for k in ('stop_mm','hold_mm','peak_after_hold_mm','ack_ms','effective_ms','physical_pass','schedule_ok','execution')if k in r})
if not alive(st['owner'],st['ticks']):
 print('last incident',[(p.name,read(p).get('kind'),read(p).get('frames'))for p in sorted(D.glob('incident*.json'))[-1:]])

assert stats==read(D/'coverage.json') and st==read(C/'正式状态.json')
assert len(stats['cells'])==38 and sum(x['target']for x in stats['cells'])==705
lines=['# v236 正式实验进度','',now()+' 更新。只统计已完成审查并归档的正式记录。独立资格测试、失败前的调度尝试和正在运行的试次不计入。缺测包括排队中和未归档的项目。','',
f"已归档 {stats['directories']}/267 个目录，判定 {stats['reviewed']}/705 条，通过 {stats['passed']}，失败 {stats['failed']}，缺测 {stats['remaining']}。",'',
'双核 Opt1+Opt2，内核摘要 '+seal['kernel'][:16]+'。每次提供 2 个虚拟处理器与 4096 MiB 内存，使用 KVM 硬件虚拟化，求解时间预算 3 秒。空闲表示不注入额外负载，S4 表示满载。','',
'|实验|场景|工况|负载|变体|单位|目标|通过|失败|缺测|','|---|---|---|---|---|---|---:|---:|---:|---:|']
for c in stats['cells']:
 lines.append('|'+ '|'.join(str(c[k])for k in ('experiment','scenario','case','load','variant','unit','target','passed','failed','missing'))+'|')
stops=[]
for slot in a['slots']:
 if not slot['stage'].startswith('stop-') or slot['id']not in receipts:continue
 q=receipts[slot['id']];proof=D/'proofs'/(q['dispatch']+'.json')
 assert sha(proof)==q['evidence'][str(proof)]
 y=read(proof);x=y['record'];r=y['reference']
 assert x['execution']==q['execution']!=r['execution'] and x['formal'] and r['formal']
 assert q['results'][0][2]==y['checks_passed']
 stops.append(dict(preparation_failed=x.get('preparation_failed',False),slot=slot['id'],passed=y['checks_passed'],execution=x['execution'],stop_mm=x['stop_mm'],hold_mm=x['hold_mm'],peak_mm=x.get('peak_after_hold_mm'),ack_ms=x['ack_ms'],reference=r['directory'],reference_mm=r['stop_mm'],reference_ack_ms=r['ack_ms'],directory=q['directory']))
if stops:
 lines+=['','## 急停逐轮记录','','参照列使用审查记录中附带的同轮单核试次。停车距离和保持漂移均须严格小于 5 毫米，携物还要核验保持后峰值。确认耗时只代表回执时间。准备失败的轮次计入流程失败，执行号指向中断的抓取，不计为已测急停。','',
 '|试次|通过|停车毫米|参照停车毫米|保持毫米|保持后峰值毫米|确认毫秒|参照确认毫秒|','|---|---|---:|---:|---:|---:|---:|---:|']
 for q in stops:
  if q["preparation_failed"]:
   assert not q["passed"] and q["stop_mm"] is None
   lines.append("|%s|抓取中断，未触发|缺测|%.4f|缺测|缺测|缺测|%.2f|"%(q["slot"],q["reference_mm"],q["reference_ack_ms"]))
   continue
  lines.append('|%s|%s|%.4f|%.4f|%.6f|%s|%.2f|%.2f|'%(q['slot'],'是'if q['passed']else '否',q['stop_mm'],q['reference_mm'],q['hold_mm'],'—'if q['peak_mm']is None else '%.6f'%q['peak_mm'],q['ack_ms'],q['reference_ack_ms']))
 tmp=D/'急停逐轮.csv.new';savecsv(tmp,stops);tmp.replace(D/'急停逐轮.csv')
lines+=['','[资格测试对照](资格对照.md) · [满载首次与重测对照](../s4-242/满载同序对比-5.md) · [正式判定映射](正式判定映射.csv)']
tmp=D/'正式进度.md.new';tmp.write_text('\n'.join(lines)+'\n');tmp.replace(D/'正式进度.md')
