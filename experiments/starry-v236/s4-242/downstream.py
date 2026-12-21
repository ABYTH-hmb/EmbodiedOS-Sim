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
Z=C/'s4-242/failure-r2';Y=C/'formal-241';D=C/'stops-239'
m=runpy.run_path(str(R/'relay142.py'))
s=read(P/'state.json')
assert s['chain238a']['continuation']=='v242a' and not(C/'已锁版.json').exists()and not(C/'正式状态.json').exists()
assert not any(k in s for k in ('formal241','stop239','loaded240'))
def replace(x,a,b):
 assert x.count(a)==1,a[:30]
 return x.replace(a,b)
def revise(path,old,new):
 assert old!=new and path.read_text()==old
 compile(new,str(path),'exec')
 q=Z/('before-'+path.name)
 if not q.exists():q.write_text(old)
 assert q.read_text()==old
 tmp=path.with_suffix('.next');tmp.write_text(new);tmp.replace(path)
def reset(path):
 f=Z/(path.parent.name+'-'+path.name);assert sha(path)==sha(f)
 x=read(path);assert x['phase']=='review_required' and not m['alive'](x['pid'],x['ticks'])
 archived=path.with_name(path.stem+'-before242.json')
 assert not archived.exists()
 path.rename(archived)
with (D/'watch.lock').open('a')as h,(Y/'handoff.lock').open('a')as k:
 for x in [h,k]:fcntl.flock(x,fcntl.LOCK_EX|fcntl.LOCK_NB)
 for p in [D/'phase.json',Y/'handoff.json']:assert sha(p)==sha(Z/(p.parent.name+'-'+p.name))
 v=read(C/'s4-238/handoff.json');assert v['phase']=='running'and m['alive'](v['pid'],v['ticks'])
 orig=read(R/'nl238/armed.json')
 prev=s['chain238a_r2_failed'];active=s['chain238a']
 assert prev['sealed']==orig['source'] and prev['order_sha']==orig['order']
 assert active['kernel']==prev['kernel']==read(C/'kernel236/build/seal.json')['kernel']
 assert all(active['sealed'][q]==h for q,h in orig['source'].items())
 old=read(prev['order'])['runs'];new=read(active['order'])['runs']
 for i,(x,y)in enumerate(zip(old,new)):
  assert all(y[k]==v for k,v in x.items() if k not in ('directory','protocol','registered','supplementary'))
  assert y['directory']==(x['directory']if i==0 else x['directory'].replace('v238a','v242a'))
 path=Y/'full.py';x=path.read_text()
 y=replace(x,"  a=read(P/'state.json')['chain238a']".strip()+"\n assert a['phase']", """ s=read(P/'state.json')
 a=s['chain238a']
 assert a['phase']""".lstrip())
 y=replace(y," book=read(a['order']);book.update(version='v209a',registered=now());scripts={}\n for k,h in a['sealed'].items():",""" # Keep the qualification ledger separate from the original five-slot
 # source template. Every retry must retain the resources and input contract.
 original=s['chain238a_r2_failed'];initial=read(R/'nl238/armed.json')
 assert original['phase']=='failed_retained' and a['continuation']=='v242a'
 assert original['kernel']==a['kernel'] and original['seed']==a['seed']
 assert sha(original['order'])==initial['order']==original['order_sha']
 assert initial['source']==original['sealed'] and all(a['sealed'][p]==h for p,h in original['sealed'].items())
 failed=read(original['archive']);assert sha(original['archive'])==original['receipt'] and not failed['strict_pair']
 excluded={eid for box in failed['boxes'] for eid in box['execution_ids']}
 assert len(excluded)==8 and not excluded.intersection(x for r in a['records']for x in r['executions'])
 book=read(original['order']);retry=read(a['order']);assert len(book['runs'])==len(retry['runs'])==5
 for n,(u,v)in enumerate(zip(book['runs'],retry['runs'])):
  assert all(v[k]==w for k,w in u.items() if k not in ('directory','protocol','registered','supplementary'))
  assert v['directory']==a['records'][n]['directory']==(u['directory'] if n==0 else u['directory'].replace('v238a','v242a'))
 book.update(version='v209a',registered=now());scripts={}
 for k,h in original['sealed'].items():""")
 y=replace(y,"   assert src.count(\"'language236','chain209a'\")==1","""   assert src.count("'language236','chain209a'")==1
   assert src.count("  proof['frames']=")==1
   src=src.replace("  proof['frames']=", "  assert not set(ids).intersection(i for b in read(P/'chain-v242a/failure-r2.json')['boxes'] for i in b['execution_ids'])\\n  proof['frames']=")""")
 y=replace(y,"[Path(a['order']),C/'stops-239/preview-run_live_mc239a.py'", "[Path(a['order']),R/'nl238/armed.json',W/'postcompare-chain-v238a.json',P/'chain-v242a/failure-r2.json',C/'stops-239/preview-run_live_mc239a.py'")
 revise(path,x,y)
 p=Y/'relay.py';x=p.read_text()
 y=replace(x,'v238 使用 v236 内核。','v238 使用 v236 内核。第 2 对原始搬运完成，最终几何复核曾拒绝一次过期帧，新增读图与命令导致严格计数不符。表中第 2 对为独立重测，首测失败单列见 ../s4-242/failure-r2/审查.md。')
 revise(p,x,y)
 reset(D/'phase.json');reset(Y/'handoff.json')
 print('prepared, previous failure files retained')
