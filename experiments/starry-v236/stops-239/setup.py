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


D=C/'stops-239';F=C/'stops-205';O=C/'kernel236';A=C/'s4-238'
def put(n,t):
 compile(t,n,'exec');p=D/n
 if p.exists():assert t==p.read_text()
 else:p.write_text(t)
def src(n):
 x=(F/n).read_text()
 return x.replace('205','239').replace('206','240').replace('sha200','sha236').replace('multicore-200','multicore-236').replace('chain202a','chain238a').replace('tsc_mc202','tsc_mc238').replace('parallel-204/PAUSE','parallel-237/PAUSE')
digest=read(O/'build/seal.json')['kernel']
assert digest.startswith('5541b1886edefa4f')
import re
prep=src('prepare.py')
prep=re.sub("sha236='[0-9a-f]{64}'","sha236='"+digest+"'",prep)
assert "sha236='"+digest+"'"in prep
put('prepare.py',prep)
a=src('after.py')
a=a[:a.index('def wait():')]+"""def wait():
 state('waiting_for_238')
 while True:
  guard()
  o=read(C/'s4-238/handoff.json')
  if o['phase']=='reviewed' and not m['alive'](o['pid'],o['ticks']):break
  assert o['phase']!='review_required' and m['alive'](o['pid'],o['ticks'])
  time.sleep(10)
 state('checking_qualifications')
 s=read(P/'state.json');g=s['chain238a']
 assert not s['current_trial'] and not g['running'] and g['released']
 assert g['phase']=='complete_reviewed' and len(g['records'])==5
 assert g['kernel']==mc['sha236']==read(C/'kernel236/build/seal.json')['kernel']
 assert g['seed']==s['chain202a']['seed'] and sha(g['order'])==g['order_sha']
 assert s['language236']['phase']=='reviewed' and len(s['language236']['records'])==5
 assert read(C/'kernel236/metrics-5.json')['236']['first_depth_ok']['total']==5
 assert len({q for r in g['records'] for q in r['executions']})==40
 for i,r in enumerate(g['records'],1):
  t=B/r['directory']
  assert r['passed'] and r['strict']==r['physical']==2 and r['prefix']==8 and len(r['boxes'])==2
  assert sha(t/'v238a-reviewed.json')==r['review_sha'] and sha(t/'design-s4-chain.json')==r['result']
  assert all(b['max_lift_m']>=.08 and b['held_s']>=1 and b['settled_s']>=1 and b['final_xy_mm']<=5 and b['model_calls']>0 for b in r['boxes'])
  h=read(t/'exp_a/scene-release.json');assert h['scene_released'] and h['guest_released']
  assert read(C/'s4-238'/('S4-pair-%02d.json'%i))==r
 z=s['parallel98'];assert z['phase']=='reviewed'
 for n,e in zip([236,237],z['history'][-2:]):
  folder=C/('parallel-%d'%n)
  a=read(folder/'accepted.json')
  assert e==a['review'] and e['tag']=='v%dq'%n and e['qualified'] and e['kernel']==mc['sha236']
  assert sha(e['summary'])==e['summary_sha'] and e['seed']==read(Q/'parallel-v106a/joint/seal.json')['top_sha256']
  assert e['idle']==e['s4']==8 and len(a['results'])==16 and all(x[2]for x in a['results'])
  assert read(folder/'result.json')['released'] and read(folder/'faults.json')['sc_pf_large']>0
 for mode in [False,True]:
  guard();mc['check'](mode)
"""+a[a.index('def check_release'):]
a=a.replace('--after-204','--after-238').replace("   assert ok\n","   assert ok\n")
a=a.replace("  one(False);one(True)","  one(False);runpy.run_path(str(D/'report.py'));one(True);runpy.run_path(str(D/'report.py'))")
put('after.py',a)
x=src('report.py').replace('额外增加','相对单核变化').replace('增至','变为').replace('停车距上限仅余','停车距离距上限余量为').replace('新双核','v236 双核')
x=x.replace(" for ver,r in [('单核',a),('v236 双核',b)]:",""" prior='stop205' if key=='stop239' else 'loaded206'
 past=read(C/'stops-205'/(prior+'.review.json'))
 assert past['measured']==s[prior]['records'][0] and past['released']
 for ver,r in [('单核',a),('v200 双核',past['measured']),('v236 双核',b)]:""").replace("key if ver=='v236 双核'else base","key if ver=='v236 双核'else (prior if ver=='v200 双核' else base)")
put('report.py',x)
print('compiled',D.name)
