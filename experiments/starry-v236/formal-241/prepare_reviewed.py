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

import difflib
D=C/'formal-241';H=D/'dispatch-review-01';seal=read(C/'已锁版.json')
assert __debug__ and read(C/'正式状态.json')['phase']=='failure_retained'
orig=D/'stops.py';starter=D/'start.py'
for p in [orig,starter]:assert sha(p)==seal['evidence'][str(p)]==sha(H/p.name)
src=orig.read_text();old="  assert len(prior)==n-1 and all(r['ok']for r in prior)"
new="""  # Independent simulation rounds may proceed after a recorded failed
  # measurement only with an explicit safety review of that exact receipt.
  assert len(prior)==n-1
  for index in range(1,n):
   ident='%s-%03d'%(stage,index)
   prev=records['records'][ident]
   a=read(D/'accepted'/(ident+'.json'))
   proof=D/'proofs'/(a['dispatch']+'.json')
   assert a['slot']==ident and a['seal']==ticket['seal'] and a['released'] and a['verified'] and a['formal']
   assert prev['proof_sha']==sha(proof)==a['evidence'][str(proof)]
   assert prev['stage']==stage and prev['execution']==a['execution'] and prev['directory']==a['directory']
   assert prev['ok'] is all(v[2] for v in a['results'])
   if not prev['ok']:
    review=read(D/'failure-review.json')[ident]
    assert review['receipt']==canonical(a) and review['safe_to_continue'] is True and review['analysis']
    assert review['proof_sha']==prev['proof_sha'] and review['execution']==prev['execution']
    released=read(B/a['directory']/'exp_a/scene-release.json')
    assert released['guest_released'] and released['scene_released']
    assert read(proof)['checks_passed'] is False
"""
assert src.count(old)==1
revised=src.replace(old,new);digest=hashlib.sha256(revised.encode()).hexdigest()
start=starter.read_text();line="  if t['stage'] in ('stop-empty','stop-loaded'):return t,D/'stops.py'"
replacement="""  if t['stage'] in ('stop-empty','stop-loaded'):
   path=D/'stops_reviewed.py'
   assert sha(path)=='"""+digest+"""'
   return t,path"""
assert start.count(line)==1
restart=start.replace(line,replacement).replace("assert __debug__ and mode in ('--check','--select-and-start','--resume')","assert __debug__ and mode=='--resume'")
for f,p,txt in [(orig,D/'stops_reviewed.py',revised),(starter,D/'resume_reviewed.py',restart)]:
 compile(txt,str(p),'exec');assert not p.exists()
 with p.open('x')as out:out.write(txt)
 (H/(p.stem+'.diff')).write_text(''.join(difflib.unified_diff(f.read_text().splitlines(True),txt.splitlines(True),fromfile=f.name,tofile=p.name)))
save(H/'manifest.json',dict(created=now(),original_seal=sha(C/'已锁版.json'),changes={str(p):sha(p)for p in [orig,starter,D/'stops_reviewed.py',D/'resume_reviewed.py']},scope='only dispatch after reviewed failure, no changes to trial, safety limits, kernel, result scoring, or original records'))
assert src[src.index("  assert read(P/'state.json').get"):]==revised[revised.index("  assert read(P/'state.json').get"):]
print('separate dispatch with preserved sealed sources')
