"""Read-only completion check for the formal v236 dataset. No controller imports or writes."""
from pathlib import Path
from collections import Counter
import hashlib,json,sys
C=Path(__file__).resolve().parent.parent
D=C/'formal-241'
def read(p):return json.loads(p.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def canonical(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def require(flag):
 if not flag:raise ValueError('inconsistent')
def main():
 st=read(C/'正式状态.json')
 base=(st['directories'],st['reviewed'],st['remaining'])
 require(st['cohort']=='dual236-formal')
 if st['remaining'] and '--audit-current' not in sys.argv:
  print('WAIT',*base)
  return
 require(digest(D/'matrix.json')=='e9f1a9382ce4927296edcc3a2ea1dac6f99795d7fb0618876a12fddccf64c2b5')
 require(digest(C/'已锁版.json')=='2369fce7a3dcc022ebb78de675cc4e4a9fa480dfd68eb41e71e71f9af91fc4d6')
 a=read(D/'matrix.json');seal=read(C/'已锁版.json')
 require(canonical(a)==seal['matrix'] and seal['kernel']==a['kernel'] and seal['resources']==a['resources'])
 slots={t['id']:t for t in a['slots']};target={(c['index'],j)for c in a['cells']for j in range(1,c['target']+1)}
 require(len(a['cells'])==38 and len(slots)==267 and len(target)==705 and Counter((i,j)for t in slots.values()for i,j,_ in t['refs'])==Counter(target))
 checked={};dirs=set();dispatch=set();rev=read(D/'failure-review.json');counts=Counter()
 for p in sorted((D/'accepted').glob('*.json')):
  r=read(p);slot=slots[p.stem];require(r['slot']==p.stem and r['seal']==canonical(seal) and r['kernel']==seal['kernel'] and r['resources']==seal['resources'])
  require(r['formal'] and r['released'] and r['verified'] and r['evidence'])
  require(r['directory']not in dirs and r['dispatch']not in dispatch)
  require([(i,j)for i,j,b in r['results']]==[(i,j)for i,j,_ in slot['refs']])
  if any(not v for i,j,v in r['results']):
   review=rev[p.stem]
   require(review['receipt']==canonical(r) and review['analysis'] and review['safe_to_continue'] is True)
  for i,j,b in r['results']:
   require((i,j)in target and (i,j)not in checked and type(b)is bool)
   checked[i,j]=b;counts[i,b]+=1
  dirs.add(r['directory']);dispatch.add(r['dispatch'])
 cov=read(D/'coverage.json')
 if read(C/'正式状态.json')!=st:
  print('WAIT transition')
  return
 have=len(checked);passed=sum(checked.values())
 require(all(x['directories']==len(dirs)and x['reviewed']==have and x['passed']==passed and x['failed']==have-passed and x['remaining']==705-have for x in (cov,st)))
 require(len(cov['cells'])==38 and all(x['passed']==counts[x['index'],True]and x['failed']==counts[x['index'],False]and x['missing']==x['target']-x['passed']-x['failed']for x in cov['cells']))
 if have<705 or any((D/'pending').glob('*.json')):
  print('WAIT',len(dirs),have,705-have,'passed',passed,'failed',have-passed)
  return
 require(len(dirs)==267 and set(checked)==target)
 print('READY',len(dirs),have,'passed',passed,'failed',have-passed)
if __name__=='__main__':
 try:main()
 except (ValueError,OSError,KeyError,IndexError,TypeError,AttributeError):
  print('CHECK evidence or registration state')
  sys.exit(2)
