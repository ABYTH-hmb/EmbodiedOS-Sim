"""Rebuild the S4 natural-language comparison, only from accepted evidence.
No control changes. Run from the repository root. Immutable per completed prefix.
"""
from pathlib import Path
import csv, hashlib, io, json, math, runpy, statistics
from types import SimpleNamespace
R=Path(__file__).parent
P=R.parent
B=P.parent.parent
D=Path('docs')
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
five=['Linux','Fair','Opt1','Opt2','Opt1+Opt2']
previous='v97f'
new='v146a'
snap=P/'baseline-ed50f4d'
orig=P/'compare_raw_v1.py'
prior=P/'round2/chain-complete-v97f.json'
gap=D/'Opt1+Opt2_五组完整差距表.csv'
assert sha(orig)=='21731c933867619e0a4e9fb7b43d33bcd8832b0124a296d978b3eb741d98f4e7'
assert sha(snap/'formal-matrix.json')=='d3c411d79a85c0e12027a4b9bf1a6b58108b2eb7a5ef7e08adc82e1525163944'
assert sha(prior)=='c4b7da4ccfe6049e0951ff25750884594467e89efe00319b5467c7598cc555e9'
assert sha(gap)=='a56447360ef4789c0562bbdb3d9e3ea767a6c5435a7306319dc487677d5a37c9'
q=read(prior)
base=list(csv.DictReader(gap.open(encoding='utf-8-sig')))[219:243]
assert [int(x['行号']) for x in base]==list(range(220,244))
# Use only definitions and the S4 branches of the pinned five-group reducer.
# The original reducer's top-level scans and writes are deliberately omitted.
src=orig.read_text().splitlines()
def lines(lo,hi):return '\n'.join(src[lo-1:hi])+'\n'
spec=[('',a,b) for a,b in [('L0-formal','L0-S3-pairs'),('D2-fair-formal','D2-fair-formal-pairs'),('D2-opt1-formal','D2-opt1-formal-pairs')]]
ns=dict(ROOT=Path('.'),B=B,A=D/'evidence/d2-first-three',R={},read=read,N=five,
 cc=SimpleNamespace(COHORTS=spec),M=read(snap/'formal-matrix.json')['formal_cells'],
 H=read(snap/'cohort-coverage.json')['cohorts'],mean=statistics.mean,median=statistics.median,math=math)
exec(compile(lines(41,44)+lines(112,139)+lines(147,161)+lines(184,184)+lines(220,225)
 +'    for l in ("S4",):\n'+lines(227,227)+lines(257,288),str(orig)+'[S4]', 'exec'),ns)
raw=ns['R']
assert len(raw)==24
for r,v in zip(base,q['metrics']):
 assert int(r['行号'])==v['行号'] and r['指标']==v['指标']
 assert r['方向']==v['方向'] and r['单位']==v['单位']
 for g in five:
  x,n,h,*_=raw[(r['实验'],r['负载'],r['指标'])]['obs'][g]
  assert abs(x-float(r[g]))<=1e-6 and n==int(r[g+' 样本数'])
  assert ('' if h is None else str(h))==r[g+' 分子']
def reviewed(p,i,sig):
 assert sha(p)==sig
 j=read(p)
 if i>=3 and not j['passed']:
  assert p.name==new+'-reviewed.json' and j['pair']==i and j['directory']==p.parent.name
  assert j['submitted'] and not j['original_pass']
  assert read(p.parent/'priority-verdict.json')['released']
  assert read(p.parent/'exp_a/scene-release.json')['scene_released']
  assert sha(p.parent/'design-s4-chain.json')==j['sha256'][str(Path('build/bench')/j['directory']/'design-s4-chain.json')]
  raw0=read(p.parent/'design-s4-chain.json')
  assert not raw0['passed'] and raw0['consecutive_subgoals']==j['prefix']
  assert len(raw0['rounds'])==len(j['boxes'])==(1 if i==5 else 2) and all(b['details']['submitted'] for b in j['boxes'])
  for a,b in zip(raw0['rounds'],j['boxes']):
   assert a['terminal']==b['details']['terminal'] and a['physical_success']==b['details']['physical_success']
   assert bool(a['passed']and a.get('verified',True))==b['passed']
   assert a['execution_ids']==b['details']['execution_ids']
  if i==5:
   assert sig=='b2f583f6e33ac8d6aa41a4a8f709d6a5ce3c1eb58bc9f370045613e97b10f283' and j['prefix']==3
   assert not (p.parent/'box-02').exists() and j['boxes'][0]['details']['terminal']=='running'
   assert (p.parent/'box-01/transport/round-01/scene-recovery.json').exists()
  if i==3:
   assert sig=='4cc1b89b51ad14b430edc06f30462bba6bc3dfd34a03e941ba5cdfba98c3b867' and not j['boxes'][1]['checks']['paired']
  return j
 if sig=='18e38ae5964cc375971bcda09a361c6010ba9e168f9119ac3430a8e8aa452a51':
  assert i==j['pair']==2 and j['submitted'] and not j['passed']and j['physical']==1 and j['prefix']==5
  assert [b['passed'] for b in j['boxes']]==[True,False]
  assert j['boxes'][1]['details']['terminal']=='stopped' and j['boxes'][1]['details']['final_xy_mm']is None
  assert j['boxes'][1]['observables']['clear']==0 and j['boxes'][1]['observables']['dual_above_80mm']==0
  assert sha(p.parent/'design-s4-chain.json')==j['sha256'][str(Path('build/bench')/j['directory']/'design-s4-chain.json')]
  return j
 if sig=='bb66e9ea5ecedb614b29867369535a3a6cb376c2e5585233fbd3d1274e4b8e60':
  assert i==j['pair']==1 and j['submitted'] and not j['passed'] and j['release'] and j['physical']==1 and j['prefix']==6
  assert [b['passed'] for b in j['boxes']]==[True,False] and not j['additional_review_pass']
  assert sha(p.parent/'design-s4-chain.json')==j['sha256'][str(Path('build/bench')/j['directory']/'design-s4-chain.json')]
  return j
 assert j['pair']==i and j['passed'] and j['original_pass'] and j['submitted']
 assert j['prefix']==8 and j['physical']==len(j['boxes'])==2
 for k,b in enumerate(j['boxes'],1):
  a=b['details']
  assert b['passed'] and a['terminal']=='completed' and a['physical_success'] and a['submitted']
  assert len(set(a['execution_ids']))==a['completed_prefix']==4
  assert a['workflow']==b['timing']['workflow']
 return j
old=[reviewed(B/r['directory']/'v97f-reviewed.json',i,r['review_sha']) for i,r in enumerate(q['records'],1)]
def stats(group,js):
 # Keep failures in all planned rates. Apply the original successful-box filter to timing.
 bs=[b for j in js for b in j['boxes']]
 xs=[dict(accepted=b['passed'],tm=a['elapsed_s'],xy=a['final_xy_mm'],lift=1000*a['max_lift_m'],
     first=t['start_to_ready_s'],motion=t['start_to_first_motion_s'],held=a['held_s'],stable=a['settled_s'],
     calls=a['model_calls'],tokens=a['tokens']) for b in bs for a,t in [(b['details'],b['timing'])]]
 ns.update(den=2*len(js),g=group,ref=group,strict=[j['passed'] for j in js],X=xs,
   phys=[b['details']['physical_success'] for b in bs],levels=[j['prefix'] for j in js])
 exec(compile('\n'.join(line[8:] for line in src[282:288]).replace('10-len','den-len'),str(orig)+'[reviewed]','exec'),ns)
stats(previous,old)
for z1,z2 in zip(raw.values(),q['metrics']):
 assert math.isclose(z1['obs'][previous][0],z2['新版'],abs_tol=1e-9,rel_tol=0)
print('Reproduced 120 baseline values and denominators plus 24 previous values.')
def write_once(path,data):
 if not path.exists():
  with path.open('xb') as f:f.write(data)
 assert path.read_bytes()==data
def tabulate(rows):
 buf=io.StringIO()
 w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
 w.writeheader()
 w.writerows(rows)
 return buf.getvalue().encode('utf-8-sig')
def render():
 m=runpy.run_path(str(R/'relay.py'))
 z=m['load']()
 receipts=m['tickets'](z)
 acc=sorted([v for v in receipts.values() if v['stage']=='chain-s4'],key=lambda v:v['n'])
 count=len(acc)
 if not count:
  print('No released pair accepted yet. No formal report written.')
  return
 assert [x['n'] for x in acc]==list(range(1,count+1)) and count<=5
 assert all(x['proof']==new+'-reviewed.json' and x['verified'] and x['released'] for x in acc)
 current=[reviewed(B/x['directory']/x['proof'],x['n'],x['digest']) for x in acc]
 assert all(x['results']==[[25,x['n'],q0['passed']]] for x,q0 in zip(acc,current))
 stats(new,current)
 groups=five+[previous,new]
 bxs=[]
 for ticket,j in zip(acc,current):
  for b in j['boxes']:
   o=b['observables'];a=b['details'];t=b['timing'];c=a['counts']
   if b['passed']:assert o['contact'] and o['dual_above_80mm'] and o['clear']
   bxs.append(dict(对号=j['pair'],箱号=b['box'],整对通过=j['passed'],工作流终态=a['terminal'],原箱通过=b['passed'],原物理通过=a['physical_success'],整对附加审核通过=j.get('additional_review_pass',j['passed']),整箱秒=a['elapsed_s'],首个方案秒=t['start_to_ready_s'],
    首动秒=t['start_to_first_motion_s'],首动后秒=a['elapsed_s']-t['start_to_first_motion_s'],
    误差毫米=a['final_xy_mm'],抬升毫米=1000*a['max_lift_m'],持物秒=a['held_s'],释放稳定秒=a['settled_s'],
    双侧接触帧=o['contact'],双侧抬升超过80毫米帧=o['dual_above_80mm'],脱离帧=o['clear'],轨迹帧=o['samples'],
    工作线程计数=c['workers'],周期计数=c['periods'],视觉计数=c['vision'],门控放行计数=c['allowed_gates'],
    模型调用=a['model_calls'],词元=a['tokens'],工作流=a['workflow'],执行编号=' '.join(x for x in a['execution_ids'] if x),
    已审目录=ticket['directory'],凭证摘要=ticket['digest']))
 assert len(set(x for b in bxs for x in b['执行编号'].split()))==sum(len(b['执行编号'].split()) for b in bxs) and all(b['执行编号'] for b in bxs)
 assert count==5 and len(bxs)==9
 for a in bxs:a['是否提交']=True
 missed=dict.fromkeys(bxs[0],'')
 missed.update(对号=5,箱号=2,整对通过=False,工作流终态='未提交',是否提交=False,已审目录=acc[-1]['directory'],凭证摘要=acc[-1]['digest'])
 result=[]
 for r in base:
  obs=raw[(r['实验'],r['负载'],r['指标'])]['obs']
  row={k:r[k] for k in ['行号','指标','单位','方向','目标','口径']}
  row['本次范围']=f'{count}/5 对'+('，阶段观察' if count<5 else '，全样本')
  for g in groups:
   x,n,h=obs[g][:3]
   row[g]=x
   row[g+' 样本数']=n
   row[g+' 分子']=h
   if g!=new:row[new+' 减 '+g]=obs[new][0]-x
  result.append(row)
 assert [(r[new+' 分子'],r[new+' 样本数']) for r in result[:4]]==[(1,5),(5,10),(5,10),(9,10)]
 assert result[4][new]==5.4 and result[5][new+' 分子']==0 and result[5][new+' 样本数']==5
 name='StarryOS_满载自然语言双箱_第%d对后_v149'%count
 file1=D/(name+'_24项.csv')
 file2=D/(name+'_逐箱.csv')
 report=D/(name+'.md')
 lines=['# 满载自然语言连续双箱实测与五组对照','',
  f'本次采用 v146a，已核对归档并释放 {count}/5 对，共计划 10 箱，已提交 9 箱。连续整对通过 {sum(j["passed"] for j in current)}/{count}。'+
    ('本表只显示截至当前的连续已审样本，未运行箱位仍待测。样本尚未收齐，暂不排名。' if count<5 else '五对已归档，未发起的第十箱没有实测值。'),
  '满载 S4 同时施加浏览器、图像缓冲、处理器和后台规划负载。每对计划在同一台虚拟机内按原句连续搬运两箱，由 DeepSeek Flash 实时生成方案。v135a 首对缺少独立网络采样，另存为证据不全，未并入本次结果。v144a 首对有一箱缺少携物导航运行态观察，整对 0/1、严格通过 1/2 箱，其余四对未测。详见[原失败和修复说明](StarryOS_满载连续双箱漏采复核_v146.md)。','',
  '首对第二箱出现内核规划准入拒绝，重规划后完成放置，原连续四步失败。第一箱原逐箱判定通过，附加抬升审计未通过。表中采用原五组的逐箱口径，首对保留为失败。详情见[规划准入及原始失败复核](StarryOS_满载双箱规划准入复核_v147.md)。','',
  '第 2 对第二箱抓取时停止，工作流记录为 stopped。211.426 秒是停止时间，落点缺测。该箱计入失败，不作为快速完成样本。详见[停止复核](StarryOS_满载双箱抓取停止复核_v148.md)。','',
  '第 3 对第二箱在夹爪闭合时触发视觉门控，重试后停止，末帧只有左侧接触。未达到有效抬升，无落点。详见[逐次闭夹与单侧接触复核](StarryOS_满载双箱闭夹门控复核_v149.md)。','',
  '第 4 对完整通过。第 5 对首箱两次松爪后，第四次撤离的视觉年龄上界超限。观察止于任务暂停、工作流仍为 running。490.253 秒是观察时长，不能作为成功耗时。原场景退役后第二箱没有提交，保留在分母。详见[五对时序与失败分析](StarryOS_满载双箱五对时序与机制复核_v151.md)。','',
  '原五组来自 ed50f4d。Fair 是同规格基础 StarryOS，Opt1 和 Opt2 是各自独立优化，原联合指优化前的 Opt1+Opt2。Linux 仅供参考。v97f 是上次满载自然语言双箱复验。','',
  '|指标|Linux|Fair|Opt1|Opt2|原联合|v97f|本次|','|---|---:|---:|---:|---:|---:|---:|---:|']
 for r in result:
  if int(r['行号'])>233:break
  def cell(g):
   if r[g+' 分子']!=None:return str(r[g+' 分子'])+'/'+str(r[g+' 样本数'])
   return '%.3f'%r[g]
  lines.append('|'+r['指标']+('（'+r['单位']+'）' if r['单位']!='%' else '（箱数比）' if r['行号']!='220' else '（对数比）')+'|'+'|'.join(cell(g)for g in groups)+'|')
 lines+=['','整对和箱位通过率用通过数除以计划数。本次未收齐时仅用已审对数和相应箱数。超过 600 秒的比例以严格通过箱为分母。前缀长度指首次中断前连续完成的动作数，每对最多八步。前三组的物理完成采用严格通过作近似。','',
 'P50 为中位数，P99 为第 99 百分位数。采用向上取整的顺序统计量，各组至多十箱，所以这里 P99 等于实测最大值。s 为秒，mm 为毫米。耗时和落点只比较各自严格通过的箱子，原联合仅五箱。成功样本、控制器和证据要求有差异，不能把差值直接归因于某一项修改。','',
 '## 逐箱耗时与物理证据','',
 '|对/箱|首个方案（秒）|首动（秒）|首动后（秒）|整箱（秒）|落点误差（毫米）|最大抬升（毫米）|双侧接触帧|模型调用|',
 '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
 for b in bxs:
  xy='缺测' if b['误差毫米'] is None else ('%.3f'%b['误差毫米'])
  lines.append('|{对号}/{箱号}|{首个方案秒:.3f}|{首动秒:.3f}|{首动后秒:.3f}|{整箱秒:.3f}|{落点值}|{抬升毫米:.3f}|{双侧接触帧}|{模型调用}|'.format(落点值=xy,**b))
 lines.append('|5/2|未提交|—|—|—|—|—|—|—|')
 def decomp(js):
  times=[(b['details']['elapsed_s'],b['timing']['start_to_first_motion_s'])for j in js for b in j['boxes'] if b['passed']]
  return [statistics.mean(t for t,x in times),statistics.mean(x for t,x in times),statistics.mean(t-x for t,x in times)]
 change=[v-u for u,v in zip(decomp(old),decomp(current))]
 lines+=['','首个方案和首动都从本箱启动计时。首动指首次与该工作流关联的仿真指令。首动后时长按逐箱相减计算，包含后续模型等待和执行。','',
 '相对 v97f 的十箱均值，本次按原逐箱标准通过的样本整箱均值变化 %+.3f 秒，其中首动前 %+.3f 秒，首动后 %+.3f 秒。这里按均值分解，避免相减不同箱的中位数。'%tuple(change),'',
 '逐箱明细保留工作流、执行编号、接触及脱离采样、内核计数和审核文件摘要。逐项表按原始数值计算本次减各组，比例差为百分点。模型调用、词元用量、抬升、持物及稳定时长按设计只记录，不排名。','',
 f'[逐箱明细]({file2.name}) · [24 项原始数值、分母及差值]({file1.name})','']
 write_once(file1,tabulate(result))
 write_once(file2,tabulate(bxs+[missed]))
 write_once(report,'\n'.join(lines).encode())
 print(report.name,len(result),len(bxs),[round(x,3) for x in change])
if __name__=='__main__': render()
