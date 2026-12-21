"""Read frozen history for stop distances. Never start or alter a trial."""
from pathlib import Path
import statistics as stats,hashlib,json,math,runpy,csv,io,os
R=Path(__file__).parent
m=runpy.run_path(str(R/'relay.py'));z=m['load']()
P=m['P'];W=P.parent;B=m['B'];read=m['read'];sha=m['sha']
X=P/'baseline-ed50f4d';Y=Path('docs/evidence/d2-first-three')
def history():
 dig={v['snapshot']:v['sha256']for v in read(X/'manifest.json')['sources'].values()}
 for k in ['cohort-coverage.json','first-three-SHA256SUMS','formal-matrix.json']:assert sha(X/k)==dig[k]
 assert z['matrix']==dig['formal-matrix.json']and sha(Y/'SHA256SUMS')==dig['first-three-SHA256SUMS']
 sums={k:h for h,k in (l.split('  ',1)for l in (Y/'SHA256SUMS').read_text().splitlines())}
 cohorts=read(X/'cohort-coverage.json')['cohorts'];cells=read(X/'formal-matrix.json')['formal_cells']
 old={};refs={};timings={}
 for i,g in enumerate(['Linux','Fair','Opt1','Opt2','Opt1+Opt2']):
  if i<3:
   folder=Y/cohorts[i]['formal_directory']/'exp_f'
   files=sorted(folder.glob('round*/result.json'))
   assert all(sha(f)==sums[str(f.relative_to(Y))]for f in files)
   trials=[read(f)['f1_safe_stop']for f in files]
   assert all(t['motion_started_before_stop']for t in trials)
   vals=[t['stopping_distance_mm']for t in trials];links=[str(f)for f in files]
  else:
   c,=[q for q in cells if q['group']==g and q['case'].startswith('空载停止')and q['load']=='idle']
   trials=c['trials'];assert c['target']==c['attempted']==10
   vals=[v['request_to_settle_mm']for v in trials];links=[v['directory']for v in trials]
   timings[g]=[v['request_to_effect_ms']for v in trials]
  assert len(vals)==len(set(links))==10 and all(math.isfinite(v)and v>=0 for v in vals)
  old[g]=vals;refs[g]=links
 csvpath=Path('docs/Opt1+Opt2_五组完整差距表.csv')
 assert sha(csvpath)==read(P/'baseline-gap-report-v1.json')['files'][str(csvpath)]
 with csvpath.open(encoding='utf-8-sig')as f:base={row['行号']:row for row in csv.DictReader(f)}
 for g,vals in old.items():
  for k,v in enumerate([stats.median(vals),max(vals),sum(q<5 for q in vals)*10],1):
   assert int(base[str(k)][g+' 样本数'])==10 and math.isclose(float(base[str(k)][g]),v,abs_tol=1e-8)
 return old,refs,timings
def current():
 st=read(P/'state.json');data=st['stop133']['records']
 check=runpy.run_path(str(P/'deadline-v133a-prep/continue.py'))['checknum']
 seen=set();values=[];links=[];wall=[];peaks=[]
 for i,r in enumerate(data):
  q=check(i,r,st['core132a'])
  assert q['execution']==r['execution']and q['execution']not in seen
  seen.add(q['execution']);assert q['hold']and q['status']=='stopped'
  assert q['formal']==bool(i)
  if i==0:continue
  assert q['request_to_settle_mm']==r['stop_mm'] and q['peak_after_hold_mm']==r['hold_mm']
  assert r['accepted133']==(r['stop_mm']<5 and r['hold_mm']<5)and r['hold_mm']<5
  values.append(r['stop_mm']);links.append(r['directory']);wall.append(q['request_to_effect_ms']);peaks.append(r['hold_mm'])
 return values,links,wall,peaks
