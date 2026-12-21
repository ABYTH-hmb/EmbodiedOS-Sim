"""Rebuild legacy loaded-stop comparisons from the pinned source documents."""
from pathlib import Path
import runpy,json,csv,statistics,math,os
R=Path(__file__).parent;u=runpy.run_path(str(R/'empty_raw140.py'))
read=u['read'];sha=u['sha'];X=u['X'];Y=u['Y'];P=u['P'];md=statistics.median
def history():
 dig={v['snapshot']:v['sha256']for v in read(X/'manifest.json')['sources'].values()}
 for k in ['cohort-coverage.json','first-three-SHA256SUMS','formal-matrix.json']:assert sha(X/k)==dig[k]
 assert u['z']['matrix']==dig['formal-matrix.json']and sha(Y/'SHA256SUMS')==dig['first-three-SHA256SUMS']
 sums={k:h for h,k in (l.split('  ',1)for l in (Y/'SHA256SUMS').read_text().splitlines())}
 cohorts=read(X/'cohort-coverage.json')['cohorts'];cells=read(X/'formal-matrix.json')['formal_cells']
 csvpath=Path('docs/Opt1+Opt2_五组完整差距表.csv')
 assert sha(csvpath)==read(P/'baseline-gap-report-v1.json')['files'][str(csvpath)]
 with csvpath.open(encoding='utf-8-sig')as f:base={row['行号']:row for row in csv.DictReader(f)}
 out={}
 for i,g in enumerate(['Linux','Fair','Opt1','Opt2','Opt1+Opt2']):
  if i<3:
   p=Y/cohorts[i]['formal_directory']/'exp_f/loaded-stop/result.json'
   assert sha(p)==sums[str(p.relative_to(Y))]
   trials=read(p)['rounds']
   values=[t['stopping_distance_mm']for t in trials if t['motion_started_before_stop']and t['clock']['request_ns']]
   flags=[t['design_pass']for t in trials]
   if not i:assert not any(t['hold_confirmed']for t in trials)
  else:
   c,=[v for v in cells if v['group']==g and v['case'].startswith('F1')and v['load']=='idle']
   trials=c['trials'];assert len(trials)==c['target']==c['attempted']==10
   values=[t['request_to_settle_mm']for t in trials if t['injected']]
   flags=[t['passed']for t in trials]
   if i==4:assert [t['group_round']for t in trials if not t['injected']]==[1]
  assert len(flags)==10 and len(values)==(9 if i==4 else 10)
  assert all(math.isfinite(x)and x>=0 for x in values)
  measured=sum(v<5 for v in values)
  for k,n,j in [(4,md(values),len(values)),(5,max(values),len(values)),(6,100*measured/len(values),len(values)),(7,10*sum(flags),len(flags))]:
   assert math.isclose(float(base[str(k)][g]),n,abs_tol=1e-8)and int(base[str(k)][g+' 样本数'])==j
  out[g]=dict(n=len(values),strict=sum(flags),limit=measured,median=md(values),maximum=max(values))
 return out
if __name__=='__main__':
 for g,b in history().items():print(g,b)
