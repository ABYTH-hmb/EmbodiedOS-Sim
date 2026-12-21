from pathlib import Path
import sys,runpy,math,re,fcntl,shutil,collections,contextlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from s4_failure_coverage import *
ctl=runpy.run_path(str(D/'resume_s4_reviewed.py'))
main='StarryOS双核v236_正式实验与六组对比报告.md'
files=[main,'正式实验-38工况六组对照.md','正式实验-38工况六组对照.csv','正式实验-705项判定索引.csv','正式实验-443项指标分章对照.md','正式实验-443项指标六组明细.csv','满载补充能力-90项正式结论.md','满载四项能力-120次正式结论.md','满载状态读取-30轮结论.md','满载目标定位-30轮结论.md','满载图像采集-30轮结论.md','空闲能力-210项正式结论.md','满载能力-前5目录正式对照.md']
def final():
 assert __debug__ and sys.argv[1:]==['--verify-and-close']
 with (R/'owner.lock').open('a')as lk,contextlib.ExitStack()as scope:
  fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
  u,state=runpy.run_path(str(R/'pair.py'))['locked'](scope)
  ctl['guard']();assert not list(u['fm'].qemu_pids())and not state['current_trial']and not(Q/'priority.active').exists()
  st=C/'正式状态.json';pf=C/'progress.json';f=read(st);pr=read(pf);o=read(R/'owner.json')
  assert f['phase']=='matrix_review_pending'and not M['alive'](o['pid'],o['ticks'])and not M['alive'](f['owner'],f['ticks'])and not M['alive'](*M['load']()['prior'])
  assert state['blocks217']['phase']=='reviewed' and len(state['blocks217']['records'])==len(state['blocks217']['parents'])==5
  a=matrix();seal=read(C/'已锁版.json');key=canonical(seal);assert a==read(D/'matrix.json')and canonical(a)==seal['matrix']
  assert sha(ELF)==seal['kernel']==K2 and seal['resources']==RES and all(sha(k)==v for k,v in seal['evidence'].items())
  counts,accepted=retained_coverage(a,key)
  assert counts==read(D/'coverage.json') and ctl['choose'](a,accepted)==(None,None)
  fields=['directories','reviewed','passed','failed','remaining']
  assert [counts[k]for k in fields]==[f[k]for k in fields]==[267,705,649,56,0]
  reviews=read(D/'failure-review.json');assert len(reviews)==46 and set(reviews)=={s for s,r in accepted.items()if any(not x[2]for x in r['results'])}
  assert all(v['receipt']==canonical(accepted[k])and v['safe_to_continue']is True and v['analysis']for k,v in reviews.items())
  index=csvr(D/files[3]);cells=csvr(D/files[2]);metrics=csvr(D/files[5])
  assert len(index)==705 and len(cells)==38 and len(metrics)==443 and {int(r['行号'])for r in metrics}==set(range(1,444))
  expect={(i,j):v for q in accepted.values()for i,j,v in q['results']}
  assert len(expect)==705 and set(expect)=={(x['index'],j+1)for x in a['cells']for j in range(x['target'])}
  assert {(int(r['cell']),int(r['ordinal'])):r['passed']=='True'for r in index}==expect
  assert all(r['digest']==canonical(accepted[r['slot']])and (D/r['receipt']).is_file()for r in index)
  assert all(int(r['v236'])==x['passed'] and int(r['failed'])==x['failed']and int(r['target'])==x['target']and not x['missing']for r,x in zip(cells,counts['cells']))
  assert all(sum(int(x[k])for x in cells)==v for k,v in [('Opt2',664),('Opt1+Opt2',653),('v236',649)])
  raw={int(v['行号']):v for v in csvr(C.parent/'EmbodiedOS-Sim_五组实验与优化复验全指标_A-F_20261219_数据.csv')}
  for x in metrics:
   i=int(x['行号']);assert all(x[k]==raw[i][k]for k in ['指标','章节','负载','方向','单位','Fair','Opt1','Opt2','Opt1+Opt2','Linux'])
   assert math.isfinite(float(x['v236']))
   if not x['本轮明细'].startswith('第 '):assert (D/x['本轮明细']).is_file()
   for g in ['Fair','Opt1','Opt2','Opt1+Opt2','Linux']:
    if x[g]:assert float(x['双核减'+g])==float(x['v236'])-float(x[g])
    else:assert x['相对'+g]=='无数据'
  values={int(x['行号']):float(x['v236'])for x in metrics}
  assert math.isclose(values[179],19600/210) and values[64]==100 and values[220]==60 and values[221]==70 and values[222]==90
  assert len([x for x in metrics if 157<=int(x['行号'])<=179 and x['单位']=='s' and all(x['相对'+g]=='数值更优'for g in ['Fair','Opt1','Opt2','Opt1+Opt2'])])==11
  refs=[]
  for filename in files:
   txt=(D/filename).read_text(encoding='utf-8-sig')
   assert not any(x in txt for x in ['{{','}}',chr(0xfffd)])
   assert not re.search(r'sk-[a-zA-Z0-9]{16,}|Bearer +[a-zA-Z0-9]+',txt)
   if not filename.endswith('.md'):continue
   for link in re.findall(r'\]\(([^)]+)\)',txt):
    assert (D/link).is_file(),(filename,link)
    refs.append(link)
   rowsize=None
   for line in txt.splitlines():
    if not line.startswith('|'):rowsize=None;continue
    if not rowsize:rowsize=line.count('|')
    assert line.count('|')==rowsize,(filename,line[:45])
  print('rows',len(metrics),len(cells),len(expect),'reviews',len(reviews),'links',len(refs),flush=True)
  nowtime=now();saved=D/'final-verification';assert not saved.exists()
  result=dict(updated=nowtime,verified=True,kernel=K2,resources=RES,counts={k:f[k]for k in fields},artifacts={k:sha(D/k)for k in files},links=len(refs),metrics=443,cells=38,reviews=len(reviews),raw_snapshots={p.name:sha(p)for p in [D/'coverage.json',D/'failure-review.json',D/'matrix.json',C/'已锁版.json']})
  ctl['guard']();assert f==read(st)and pr==read(pf)and read(P/'state.json')==state and not list(u['fm'].qemu_pids())
  saved.mkdir(mode=0o700);shutil.copy2(st,saved/'正式状态-报告前.json');shutil.copy2(pf,saved/'progress-before.json');exclusive(saved/'checked.json',result)
  pr.update(updated=nowtime,phase='formal241_complete_reviewed',formal_dispatch=None,formal_slot=None,formal_owner=None,formal_last_owner=o,formal_reviewed=705,formal_remaining=0,formal_passed=649,formal_failed=56,formal_target=dict(planned=705,reviewed=705,selected=True),formal_report='formal-241/'+main,formal_verification='formal-241/final-verification/checked.json',next='正式实验与六组报告完成，保留原始失败。Fair 专题按独立任务处理，无待启试次。')
  pr['abilities']=dict(phase='complete_reviewed',current=None,updated=nowtime,official=420,passed=406,failed=14,reviewed=420,planned=420,idle=210,S4=210,directories=41)
  f.update(phase='complete_reviewed',updated=nowtime,report='formal-241/'+main,verification='formal-241/final-verification/checked.json',last_dispatch='abilities-s4-005-1797801673298415039')
  save(pf,pr);save(st,f);assert read(pf)==pr and read(st)==f
  print(now(),'complete',result['counts'])
if __name__=='__main__':final()
