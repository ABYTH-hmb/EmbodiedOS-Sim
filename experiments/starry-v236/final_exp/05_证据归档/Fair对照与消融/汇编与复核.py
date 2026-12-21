"""只读正式归档，向本脚本所在目录写入离线报告及核验清单。Ubuntu-20.04-D，从仓库根运行。"""
from pathlib import Path
from collections import Counter,defaultdict
from statistics import median
import csv, json, re, math, hashlib, datetime, io, ast, os
F=Path(__file__).resolve().parent
C=F.parent
d=C/'formal-241'
B=Path('build/bench')
P=B/'D2-opt2-integration/postcompare'
base=P/'baseline-ed50f4d/formal-matrix.json'
hcsv=Path('docs/Opt1+Opt2_五组完整差距表.csv')
vfull=d/'正式实验-443项指标六组明细.csv'
def read(p):return json.loads(p.read_bytes())
def csvr(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def canonical(a):return hashlib.sha256(json.dumps(a,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def save(file,content):
 p=F/file
 if p.exists() and p.read_text()==content:return
 tmp=p.with_suffix(p.suffix+'.writing');tmp.write_text(content);os.replace(tmp,p)
def dump(file,a):save(file,json.dumps(a,ensure_ascii=False,indent=1)+'\n')
def putcsv(name,rows):
 out=io.StringIO();w=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows);save(name,'\ufeff'+out.getvalue())
def eq(a,b):return math.isclose(float(a),float(b),rel_tol=1e-9,abs_tol=1e-12)
def series(rows,key):return [float(x[key]) for x in rows]
def checkpair(rows,key,i,group='v236'):
 xs=series(rows,key)
 assert eq(median(xs),vals[i][group])and eq(sorted(xs)[math.ceil(len(xs)*.99)-1],vals[i+1][group]),(i,group,key)
def subset(g,xx):return [x for x in xx if x.get('group',x.get('arm'))==g]
def total(xx,k):return sum(int(x[k])for x in xx)
H={int(r['行号']):r for r in csvr(hcsv)}
V={int(r['行号']):r for r in csvr(vfull)}
CC=csvr(d/'正式实验-38工况六组对照.csv')
T=csvr(d/'正式实验-705项判定索引.csv')
rev=read(d/'failure-review.json');cov=read(d/'coverage.json')
ca=read(d/'matrix.json')['cells'];ref=read(base)['formal_cells'][:38]
config=read(C/'已锁版.json')
verify=read(d/'final-verification/checked.json')
mapping=read(F/'口径映射.json')
assert verify['verified'] and sha(F/'00_创新点与实测工况对应表.md')=='af6bc1d7585ac4a378b08ede85913cdf1299a3f7430fcf44477d03f8bb8d8976'
for k in ('artifacts','raw_snapshots'):
 for path,digest in verify[k].items():assert sha((C if path=='已锁版.json'else d)/path)==digest,path
assert len(CC)==len(ca)==len(ref)==38 and len(T)==len({(x['cell'],x['ordinal']) for x in T})==705
assert len({x['directory']for x in T})==267 and len(rev)==46
assert set(rev)=={t['slot'] for t in T if t['passed']=='False'}
assert {k:cov[k]for k in verify['counts']}==verify['counts']
groups=('Fair','Opt1','Opt2','v236')
assert set(H)==set(V)==set(range(1,444))
assert sum(not x['Fair'] for x in H.values())==99 and sum(x['排除排名']=='Opt1' for x in H.values())==20
rec={};cells=defaultdict(list);sigs=Counter();proofs=set();locks=[]
for t in T:
 i=int(t['cell']);cells[i].append(t);slot=t['slot']
 if slot not in rec:
  a=read(d/t['receipt']);rec[slot]=a
  assert a['released'] and a['formal'] and a['verified'] and a['kernel']==config['kernel'] and a['resources']==verify['resources']
  p=B/(a.get('parent')or a['directory'])
  rel=read(p/'exp_a/scene-release.json')
  assert rel['scene_released'] and rel['guest_released'],slot
  st=read(p/'formal-start.json')
  assert st['resources']==a['resources'] and (st['formal'] or i==35 and 'f4-formal-terminal.json' in [Path(z).name for z in a['evidence']]),slot
  if i==35:
   results=[read(Path(z)) for z in a['evidence'] if Path(z).name=='result.json']
   assert len(results)==2 and all(z['formal'] and z['submitted'] and z['passed'] and not z['host_commands']for z in results),slot
  sigs[tuple(st['mechanisms'])]+=1
  for path,digest in a['evidence'].items():
   fp=Path(path)
   if fp.parent==d/'proofs':
    assert sha(fp)==digest
    proofs.add(fp.name)
  if slot in rev:assert rev[slot]['receipt']==canonical(a) and rev[slot]['analysis'] and rev[slot]['safe_to_continue']
  locks.append(dict(目录=a['directory'],启动父目录=p.name,回执=t['receipt'],执行批号=t['dispatch'],归档摘要=t['digest'],启动摘要=sha(p/'formal-start.json'),场景释放摘要=sha(p/'exp_a/scene-release.json'),机制=','.join(st['mechanisms']),判定数=len(a['results']),失败复核=slot if slot in rev else ''))
 a=rec[slot];assert a['dispatch']==t['dispatch']and a['directory']==t['directory'] and canonical(a)==t['digest']
 assert [i,int(t['ordinal']),t['passed']=='True'] in a['results']
def trial(i,j=1):
 a=rec[next(t['slot']for t in cells[i] if int(t['ordinal'])==j)]
 return B/(a.get('parent')or a['directory'])
for i,x in enumerate(CC):
 assert int(x['cell'])==i and int(x['target'])==len(cells[i])==ca[i]['target']==len(ref[i]['trials']) and ref[i]['group']=='Opt2'
 assert sorted(int(t['ordinal'])for t in cells[i])==list(range(1,len(cells[i])+1))
 assert int(x['v236'])==sum(t['passed']=='True'for t in cells[i])
 assert int(x['failed'])==sum(t['passed']=='False'for t in cells[i])
 assert ref[i]['load']==x['load'] and (not x['Opt2'] or int(x['Opt2'])==ref[i]['passed']),(i,ref[i]['load'],x['load'])
print('receipts',len(rec),len(proofs),len(sigs))
putcsv('归档核查.csv',locks)
def oldsrc(path):
 out=[]
 for s in path.split(' | '):
  first=None
  for k in s.split(' + '):
   p=Path(k)
   if not k.startswith('docs/') and first:p=first.parent/k
   if first is None:first=p
   files=list(p.parent.glob(p.name))if '*' in p.name else [p]
   assert files and all(x.exists()for x in files),k
   out.extend(files)
 return out
rawhist=set()
for g in groups[:2]:
 for path in set(x[g+' 来源'] for x in H.values() if x[g]):rawhist.update(oldsrc(path))
print('historic paths',len(rawhist))
vals={};Ns={};nums={};stats={};flags={};source_cache={}
ratio={419+j:i for j,i in enumerate([44,47,51,54,57,60,63,67,69,75,77,79,81,93,95,98,100,102,104,132,134,144,146,152,154])}
def samples(i):
 if i in ratio:return samples(ratio[i]+115)+' / '+samples(ratio[i])
 for j,m in [(328,448),(356,553),(370,114),(398,105)]:
  if j<=i<=j+10:return str(m)
 if i in [4,5,6,316,317]:return '9'
 if 8<=i<=41:return '90' if (i-8)%17 in [1,2,3,4] else '30'
 if i in [64,179]:return '210'
 if 42<=i<=63 or 157<=i<=178 or 272<=i<=283:return '30'
 if i in (105,109,220,224)or 284<=i<=303:return '5'
 if 225<=i<=243:return '7'
 return '10'
for i in sorted(H):
 r=H[i];v=V[i]
 assert all(r[k]==v[k] for k in ['指标','单位','方向','负载',*groups[:3]]),(i,'row')
 assert r['实验'][0]==v['章节'][0]
 vals[i]={g:r[g]for g in groups[:3]};vals[i]['v236']=v['v236']
 Ns[i]={g:r[g+' 样本数'] for g in groups[:3]};Ns[i]['v236']=samples(i)
 nums[i]={g:r[g+' 分子']for g in groups[:3]};nums[i]['v236']=''
 if r['单位']=='%':nums[i]['v236']=str(round(float(v['v236'])*int(samples(i))/100))
 for g in groups:
  z=vals[i][g];n=Ns[i][g];u=nums[i][g]
  if not z:assert not n and not u;continue
  assert n and math.isfinite(float(z)) and (g=='v236' or r[g+' 来源']),(i,g,n)
  if r['单位']=='%':assert u and 0<=int(u)<=int(n) and eq(z,100*int(u)/int(n)),(i,g,n,u,z)
  if i in ratio:
   j=ratio[i];assert eq(z,float(vals[j+115][g])/float(vals[j][g])) and n.replace(' ','')==Ns[j+115][g]+'/'+Ns[j][g],(i,g,n)
 name=v['本轮明细']
 if not name.startswith('第 '):
  if name not in source_cache:source_cache[name]=csvr(d/name)
  rows=source_cache[name]
  if '行号'in rows[0]:
   x,=[w for w in rows if int(w['行号'])==i]
   k,=[s for s in ('实测','双核v236','正式双核v236','v236正式','v236') if s in x]
   assert eq(x[k],v['v236'])and x['单位']==v['单位'] and x['指标']==r['指标']
   for field in ['本版统计样本数','双核样本数']:
    if field in x:assert x[field]==samples(i),(i,field)
print('aligned',len(vals))

# 交叉复核所有用于创新点的原始观测和计数，按真实工况重算。
dreq=[x for x in csvr(d/'并发正式逐请求.csv')if x['version']=='v237f']
for j,load in [(8,'idle'),(25,'s4')]:
 for g in groups:
  if g=='v236':rr=[dict(label=x['task'],elapsed_ms=x['elapsed_ms'],round=int(x['round']),ok=True,deadline_miss=x['hit']!='True') for x in dreq if x['load']==load]
  elif g=='Opt2':rr=[q for a in ref[14 if j==8 else 30]['trials']for q in a['requests']]
  else:rr=read(Path(H[j][g+' 来源']))['platform'][load]['samples']
  assert len(rr)==90
  hits=Counter(x['round']for x in rr if x['ok'] and not x['deadline_miss'])
  assert sum(u==3 for u in hits.values())==int(nums[j][g])
  for l,task in enumerate(['','PlanRoute','LocateObject','GetRobotState']):
   xx=[x for x in rr if x['label'].endswith(task)]
   p=j+1+4*l
   assert len(xx)==int(Ns[p][g]) and sum(x['ok']for x in xx)==int(nums[p][g])
   assert sum(x['ok']and not x['deadline_miss']for x in xx)==int(nums[p+1][g])
   checkpair(xx,'elapsed_ms',p+2,g)
for load,nm in [(0,'空闲能力-前36目录已满30轮项目对照-逐轮.csv'),(115,'满载能力-前5目录正式对照-逐轮.csv')]:
 xx=csvr(d/nm)
 for g in groups:
  for i,j in enumerate([43,46,50,53,56,59,62]):
   ys=[x for x in subset(g,xx)if x['case']==CC[i]['case']]
   assert len(ys)==30
   checkpair(ys,'elapsed_s',j+load,g)
def oldnorm(y):
 if 'idle' in y:return y['idle']
 return y['s4'] if 's4' in y else y
for g in groups[:2]:
 for delta,suf in [(0,''),(115,'_resident')]:
  branch=Path(H[42+delta][g+' 来源'].split(' + ')[0]).parent
  z=read(branch/('exp_a'+suf)/'result.json')
  for name,t in oldnorm(z['s1_abilities'])['cases'].items():
   task=name.split('.')[-1];j=next(i for i in [43,46,50,53,56,59,62] if H[i]['指标'].startswith(task+' '))
   checkpair(t['samples'],'elapsed_s',j+delta,g)
  for col,k in [('t_local_s',66),('ttfm_s',68)]:checkpair(oldnorm(z['s2_skill_nav'])['samples'],col,k+delta,g)
  c=read(branch/('exp_c'+('_resident_load' if delta else ''))/'result.json')
  assert ('kernel'in c['freshness_gate'])==(g=='Opt1')
  assert len(c['vision_pipeline']['samples'])==10
  assert all(len(c['freshness_gate'][mode]['samples'])==10 for mode in ['none','user'])
flags2=read(B/read(B/ref[17]['trials'][0]['directory']/'registered.json')['parent']/'formal-start.json')
flagsv=read(trial(17)/'formal-start.json')
assert set(flagsv['mechanisms'])-set(flags2['mechanisms'])=={'ability-scheduler','periodic-control-accounting'}
for i,n,mid in [(7,448,328),(23,114,370),(15,553,356),(31,105,398)]:
 x=[read(trial(i,j)/'motion-after.json')['streams']for j in range(1,11)]
 z=[v for y in x for t in y['feedback'] for v in t['samples']]
 assert len(z)==n and all(r['finish_ns']-r['release_ns']>20_000_000 for r in z)
 for a,b,j in [('start_ns','release_ns',mid),('finish_ns','release_ns',mid+8)]:checkpair([{'v':(r[a]-r[b])/1e6}for r in z],'v',j)
 raw=[read(trial(i,j)/'motion-raw.json')for j in range(1,11)]
 if i in (7,23):
  r=[t for k in raw for t in k['samples']]
  assert len(set(t['execution_id']for t in r))==10
  for k,j in [('t_local_s',66),('ttfm_s',68)]:checkpair(r,k,j+(115 if i==23 else 0))
 else:
  for k,j in [('total_s',143),('move_posture_s',153),('nav_error_mm',149),('set_opening_s',151)]:checkpair(raw,k,j+(115 if i==31 else 0))
 if i==23:assert sum(r.get('task')=='FollowRoute'and r.get('registered',False) and r.get('unregistered',False) for z in x for r in z['scheduler'])==20
for load,j in [('idle',0),('S4',115)]:
 a=read(d/('固定四步-'+load+'-10轮逐项核验.json'))['rows']
 assert len({u for x in a for u in x['ids']})==40
 for k,h in [('elapsed_s',74),('ttfm_s',76),('final_xy_mm',82),('lift_mm',90),('held_s',92),('settled_s',94)]:
  checkpair([read(trial(8 if j==0 else 24,l)/'fixed-result.json')for l in range(1,11)],k,j+h)
 for step in range(4):
  checkpair([read(trial(8 if j==0 else 24,l)/'result.json')['loads'][load]['rounds'][0]['steps'][step]for l in range(1,11)],'elapsed_s',j+97+step*2)
 if j:
  assert total(a,'jobs_completed')==511 and total(a,'sc_pf_pages')==1728
  assert total(a,'smp_sensor_relocated')==total(a,'smp_sensor_restored')==139 and total(a,'smp_ai_moved')==total(a,'smp_ai_restored')==13
single=csvr(d/'正式单箱-5.csv')
assert len({e for v in single for e in ast.literal_eval(v['executions'])})==20
for k,i in [('plan',290),('first',288),('elapsed',286),('mm',292),('calls',294)]:checkpair(single,k,i)
checkpair(csvr(d/'断线重连正式-10轮原联合逐轮.csv'),'本版重连秒',312)
stop=csvr(d/'携物时序-10.csv')
assert len(stop)==9 and total(stop,'carry_n')==2396
checkpair(stop,'stop_mm',4)
for k,i in [('request_to_settle_mm',1),('ack_ms',307),('request_to_effect_ms',412),('request_to_hold_ms',414),('peak_after_hold_mm',416)]:checkpair(csvr(d/'空载急停-原始测量十轮.csv'),k,i)
blocks={r['case']:r for r in subset('v236',csvr(d/'满载能力-前4目录分块核验.csv'))}
x=blocks['PlanRoute'];assert int(x['background'])==1685 and all(int(x[k])==1715 for k in ('accel_worker_grants','accel_worker_finishes','accel_terminal'))
assert int(x['smp_ai_moved'])==int(x['smp_ai_restored'])==17
assert int(blocks['LocateObject']['sc_pf_pages'])==198 and int(blocks['CaptureRGBD']['sc_pf_pages'])==0
a=read(trial(30)/'counters-after.json');b=read(trial(30)/'counters-before.json')
assert a['mode_switches']==b['mode_switches'] and a['admission_denied']==b['admission_denied']
assert len(read(trial(30)/'scheduler-window.json'))==60
for j in [10,26]:
 for k,h in [('buffer_imported_objects',343),('accel_worker_grants',344),('accel_worker_finishes',345),('vision_frame_accepts',346),('vision_frame_rejects',347)]:
  value=sum(read(trial(j,l)/'counters-after.json')[k]-read(trial(j,l)/'counters-before.json')[k]for l in range(1,11))
  assert eq(vals[h+(42 if j==26 else 0)]['v236'],value),(j,k,value)
print('raw checks passed')

boxes=[b for k in range(1,6)for b in read(trial(25,k)/'v209a-reviewed.json')['boxes']]
assert len(boxes)==9 and all(b['details']['physical_success']and b['observables']['dual_above_80mm']>0 and b['observables']['clear']>0 for b in boxes)
assert len({u for b in boxes for u in b['details']['execution_ids']})==36
good=[b['details']for b in boxes if b['passed']]
assert len(good)==7
for k,h in [('elapsed_s',226),('final_xy_mm',232),('model_calls',234),('held_s',240),('settled_s',242)]:checkpair(good,k,h)
# 每个量单独判定。接口输出只支持版本比较。
nocomp={}
def ban(ids,why):
 for i in ids:nocomp[i]=why
ban([42,45,49,52,55,58,61,64,157,160,164,167,170,173,176,179],'返回成功与机制、窗口联合验收不同')
ban([107,222],'旧记录用严格成功近似物理完成')
ban([130,245],'历史返回与同帧机制验收不同')
ban([131,132,246,247,438],'起算点及同帧审计终点不同')
ban([133,134,135,248,249,250,439],'旧管线帧龄与源时钟上界不同')
ban([139,140,254,255],'轨迹漂移与保持期最大位移不同')
ban([141,256],'历史拦截与拒绝后再确认保持不同')
ban([273],'旧到位与当前叠加负载、周期检查不同')
ban([309],'历史含补轮，登记规则不同')
ban([314,315],'地图与物理检查点对齐方式不同')
ban([316,317],'流程完成与严格通过筛箱不同')
missing_na={322,323,324,325,326,327,353,354,355,395,396,397}
def judgment(i):
 a,b=vals[i]['Fair'],vals[i]['v236']
 if not a:
  if i in missing_na:return '不适用','原版无内核门控分支'
  if i in (300,301):return '缺测','未留单箱持物起止'
  if i in (412,413,414,415,416,417):return '缺测','无同起点分段或保持峰值'
  if i==418:return '缺测','无同项附加请求分母'
  if i in range(328,342)or i in range(356,384)or i in range(398,412):return '缺测','无逐周期追踪'
  if i in (342,384):return '缺测','无帧龄下界'
  if i in [348,349,350,351,390,391,392,393]:return '缺测','无同段响应时间'
  return '缺测','无对应内核计数'
 if H[i]['方向']=='记录':return '仅记录','未规定优劣'
 if i in nocomp:return '不可比',nocomp[i]
 label='持平'if eq(a,b)else ('领先' if (float(b)>float(a))==(H[i]['方向']=='高优')else '落后')
 note='同一外部观察量'
 if 8<=i<=41:note='接口级，历史执行号不全'
 if i in [4,5,6]:note='仅实际注入'
 if i in [7,70,185,105,106,220,221,284]:note='各版正式任务成败，审核强度不同'
 if i in [65,66,67,68,69,180,181,182,183,184]:note='按各自驱动提交'
 if i in range(78,105)or i in range(193,220)or 110<=i<=128 or 225<=i<=243 or 285<=i<=303:note='仅各版严格通过箱'
 if i in (280,281):note='差值低于0.000000006弧度'
 if i in ratio:note='满载尾值除空闲尾值'
 return label,note
def better(i,a,b):
 u,w=vals[i][a],vals[i][b]
 return bool(u and w and not eq(u,w) and ((float(u)>float(w))==(H[i]['方向']=='高优')))
def four(i):
 return stats[i]=='领先' and H[i]['排除排名']=='—' and all(better(i,x,y)for x,y in [('Opt1','Fair'),('Opt2','Fair'),('v236','Fair'),('v236','Opt1'),('v236','Opt2')])
order=['A1','A2','A3','A4','A5','A6','A7','B1','B2','B3','B4','B5','C1','C2','C3','C4','C5','D1','D2','E1','E2','E3','E4','F1a','F1b','F2','F4']
sec={i:v['章节'].split()[0] for i,v in V.items()}
sections={s:sorted(i for i in sec if sec[i]==s)for s in order}
allids=sum(sections.values(),[])
assert len(allids)==443
for i in allids:stats[i],flags[i]=judgment(i)
wins=[i for i in allids if stats[i]=='领先']
eligible=[i for i in wins if four(i)]
print(Counter(stats.values()),'eligible',eligible)
def fmt(n):
 if n is None or n=='':return '—'
 x=float(n)
 return '0' if not x else f'{x:.7g}'.replace('e-0','e-')
def delta(i,a='v236',b='Fair'):
 x,y=vals[i][a],vals[i][b]
 if not(x and y):return None,None
 z=float(x)-float(y)
 if eq(x,y):z=0.
 if stats[i] in ('仅记录','不可比')or not float(y)or H[i]['单位']=='%':return z,None
 return z,100*z*(1 if H[i]['方向']=='高优'else -1)/abs(float(y))
def signed(x):return ('+' if x and x>0 else '')+fmt(x)
def change(i,a='v236',b='Fair'):
 z,p=delta(i,a,b)
 return signed(z)+(' 点'if H[i]['单位']=='%'and z is not None else '')+(' · '+signed(p)+'%'if p is not None else '')
def data(i,g):
 x=vals[i][g];n=Ns[i][g];u=nums[i][g]
 if not x:return '—'
 return fmt(x)+(' ('+u+'/'+n+')'if u else ' ('+n.replace(' ','')+')')
def summary(i):
 if i in ratio:return f'{ratio[i]+115} ÷ {ratio[i]}'
 return H[i]['指标']
def aslinks(i):
 return f'[#{i}](01_当前组与Fair完整对比.md#m{i})'
def tab(h,rows):
 def line(xs):return '| '+' | '.join(str(s).replace('|','／').replace('\n',' ') for s in xs)+' |'
 items=[line(h),line(['---']*len(h))]
 for r in rows:
  assert len(h)==len(r),r
  items.append(line(r))
 return '\n'.join(items)
def link(target,label):return '['+label+']('+target+')'
def evidence(name,label):
 if name.startswith('B2_'):return link(name,label)
 if name=='断线重连正式-10轮原联合逐轮.csv':return link('F2_重连逐轮.csv',label)
 if name=='正式空载双箱原联合对照.csv':return link('B4_空闲双箱原值.csv','空闲双箱两组原值')
 return link('../formal-241/'+name,label)
def anc(tag):return '<a id="'+str(tag)+'"></a>'
def nlist(xs):return '、'.join(str(i) for i in xs)or '无'
headcount=Counter(stats.values())

# 方法按实验排列，单位、输入、执行顺序、各自原始分母与结果分开。
common="""**读取方法**　P50 是中位数，偶数个样本取中间两项平均。P99 为第 99 百分位，按升序取第 ⌈0.99 × 样本数⌉ 项。本表每组最多 90 条的分位数恰为最大值。逐周期反馈汇总除外。最大值容易受单次卡顿影响，不表示有把握推断总体尾部。各版独立运行，相同序号不表示同一次随机事件。文中“领先”仅表示本次观测严格更优。

**单位和符号**　s 为秒，ms 为毫秒，m 为米，mm 为毫米，rad 为弧度，m/s³ 是加速度随时间的变化率。% 为百分率，点为百分点。比例以 1 为满分，倍为同名量之商。步/8 表示最多连续执行八个动作。次为事件数量，词元为模型处理文本的计量单位。数值后的括号给样本数，百分率后为分子/分母，退化比后为满载样本数/空闲样本数。— 表示无数值或不计算。

**平台**　Fair 指原始 D2-Fair。当前组是封版双核 v236，内核摘要前 16 位为 5541b1886edefa4f。虚拟机使用 KVM，即由宿主借助硬件运行客机。核对到的 Fair 对照启动为 1 个虚拟处理器，当前 267 份回执均为 2 个虚拟处理器、4096 MiB 内存、3 秒运动求解墙钟上限。MiB 为 1,048,576 字节，墙钟按真实经过时间计，3 秒是求解预算，整箱可以持续数分钟。StarryOS 客机运行语义服务、网页网关、执行代理、机器人技能与能力工作线程。宿主运行 MuJoCo 物理仿真、相机和部分关节控制。浏览器在外部加载原生网页。真实 DeepSeek Flash 的联网推理运行在云端。

**负载**　idle 表示不主动施加四路干扰。S4 为处理器争用、缓冲占用、后台规划和网页访问同时运行。历史常驻负载使用后台内存与网页资源请求，当前使用客机受管图像缓冲和真实浏览器访问。历史负载样例为 4 路计算、128 MiB 内存、1 路规划和网页模型请求。当前 B2 的 10 箱均可复核 4 路计算、2 MiB 受管缓冲持有、背景规划和浏览器实际请求。2 MiB 表示同时持有量，设计描述的单次申请单位与该数含义不同。各版压力源、内存路径和采样密度不同。下表比较同一任务输出，不能把处理器数量、控制器版本、网页压力和云端波动合并解释为某一个内核补丁的贡献。"""
terms={
'A1':'S1 单项能力。经机器人调试入口逐次发起 GetRobotState 读取状态、CaptureRGBD 同采彩色和深度、LocateObject 定位、PlanRoute 规划路线、SetOpening 设置夹爪开度、GenerateCandidates 生成抓取候选、MoveToPosture 切换姿态。每项 30 次，共 210 次。以接口发起到终态为一条，记录所有返回时间，保留验收失败。辅助定位不扩充分母。功能成功看任务结果，各自验收还可能包括调度、来源及轨迹证据。',
'A2':'S1 七项在 S4 下各 30 次。调试请求依次提交，检查后台规划、网页、处理器和缓冲是否在调用窗口内均有样本，再回查终态和场景释放。前四项计宿主提交至终态的外部用时，后三项用原接口返回用时，负载检查另用宿主窗口。仅在同名能力上比较相应驱动的返回时间，不把它当作纯算法耗时。候选任务还要核实输入定位。严格失败仍进入时延统计。',
'A3':'每项沿用 A2 与 A1 全部各 30 次。用满载返回时间 P99 除以空闲 P99。量越小，按各版本驱动记录计算的相对放大越小。分母较大也会压低比值，必须对照绝对值。每组先分别取分位数，再作商。',
'A4':'S1 单段导航，每组 10 次。提交相同导航任务，观察底盘首次运动及终态。首动从提交前的采样基准起算，本地时间至导航完成，不含开机和回收。反馈线程以 20 ms 为目标周期，控制命令读写、状态持久化和实际处理器用时可能交叠。释放为预定唤醒时刻，开跑为实际开始，结束为完成。统计所有完成的反馈，跳过的定时位置另计。',
'A5':'在 S4 持续期间提交 10 次独立导航。核对唯一执行号、干扰重叠和终点。提交至首个物理运动与提交至终态按轮统计。反馈从释放、开跑、读命令、写状态到结束逐条统计。三线程处理器用量是实际运行时间，墙钟还含等待。超过 20 ms 记违约，跳过时隙另计。合计计数按 10 个试次汇总。',
'A6':'沿用 A5 与 A4 各 10 次。满载与空闲的本地时间、首动时间各自取 P99 后作商。原表目标均小于 1.25 倍。没有新的导航轮。',
'A7':'S3 自然语言原句为“把 A 托盘上的蓝色大周转箱搬到 B 托盘第一行第一列空槽，按步骤执行并报告结果”。真实 DeepSeek Flash 生成方案，审批后导航、抓取、携物导航、放置。空闲 5 箱。首案看可见方案，首动看首个物理运动，整箱看终态，均从提交起算。成功箱统计耗时和落点。超过 600 秒单列。调用数与词元数只描述模型使用量。没有以首案替代首个输出词元时间。',
'B1':'S2 固定四步。跳过自然语言，按顺序提交空载导航、抓取、携物导航、放置，每组 10 箱。核对四条执行终态及真实物理轨迹。固定流程要求抬升至少 80 mm、双侧接触至少 1 秒、夹爪释放、放稳至少 1 秒及水平落点误差不超过 5 mm。每箱严格通过还须满足该版运行证据。GC 是完成步骤数除以 4 再取平均，SPL 是成功标志乘最短路径与实际路径较大值归一化的路径效率，失败取零。',
'B2':'在 S4 持续压力下重放 S2 空载导航、抓取、携物导航、放置，每组提交 10 箱。按四条动作终态、抬升至少 80 mm 后双侧接触至少 1 秒、释放并稳定至少 1 秒、最终水平误差不超过 5 mm 验收。全部提交箱时间保留失败，成功箱分布按各版严格通过筛选。步骤时间来自各自的动作起止，不能把四个中位数相加当整箱中位数。导航误差取箱内最大值，落点为最终箱心到目标的水平距离。轨迹加加速度均方根反映运动变化，受采样间隔影响。',
'B3':'沿用 B2 与 B1，按各版本的相同指标分别计算满载 P99 除以空闲 P99。所有提交箱与严格通过箱分开，持物、放稳的时长本身是记录量，只有原表已指定低优的退化比可以排序。成功率不一会改变两端样本池。',
'B4':'S3 连续双箱。沿用单箱原句，在同一客机内按计划连续完成两次四步搬运，执行 5 对共 10 个箱位。依次核对审批、执行号、双侧接触、抬升、释放和落点。中断后的补测可计逐箱，不能补成整对成功。前缀是第一次中断前实际完成的连续步数，最多 8 步。时间和距离仅按严格成功箱统计。',
'B5':'S4 条件下运行同一真实原句双箱链，5 对、10 个计划箱位。以实际连续性判断整对，已启动和严格成功箱另列。未提交的箱位仍在计划分母中。历史重置续测不算同一对连续成功。时延和误差只取各自严格通过箱，失败箱保留在整对和全箱判定。提交至方案、首动和终态的三个时钟都含实际网络等待，落点看放稳后水平误差。按原判据检查首案目标槽证据及视觉保护。',
'C1':'S1 空闲取帧与定位 10 次。当前用同场景、同代次和序号的图像核验定位，检查源时钟、缓冲导入和内核接受。帧龄为使用时相对采集时的时间差，跨系统时钟估计给出上下界。历史管线记录不具备相同采集与验收边界，不能用上界相减声称实际帧龄改变。',
'C2':'S4 重复 10 次。每轮同时检查四种干扰、图像身份与定位终态。累计导入、授予、完成和接受是试次内核计数增量之和，含后台活动。授予表示队列许可，不能将后台规划次数写成前台定位次数。1500 ms 是帧龄门槛。',
'C3':'分别对 C2 和 C1 的感知到终态、记录帧龄取 P99 后作商。由于计时起止和时钟误差边界已变化，商也只展示观测值。',
'C4':'S5 过期图像故障。额外等待 2200 ms 超过 1500 ms 门槛，分别按不在入口拦截、用户态拦截、内核拦截各 10 轮测试。无入口门控仍可能在动作前取得新帧。拦截后检查拒图、保持回执及轨迹。保持响应排除注入等待。F3 沿用本批。',
'C5':'在 S4 叠加同一注入和三种入口设置，各 10 轮。门控即在提交动作前检查图像是否仍有效。内核拒绝次数是实际计数增量。漂移、保持期间最大位移及后续安全重采的导航不是相同测量。F3 不另计。',
'D1':'S1 由三路同时发起路线规划、视觉定位和状态查询，30 轮、每类 30 请求、混合 90 请求。提交到响应的时限分别为 1000、1000、500 ms。执行成功还需未超时才记按期，三路全部按期才记该轮通过。历史执行号链不全，只比较接口表现。',
'D2':'S4 干扰中同步提交 PlanRoute、LocateObject、GetRobotState，按相同的 1000、1000、500 ms 检查。每类 30 项，混合 90 项，整轮 30 组。时延包括所有请求。历史请求身份核验有限，按接口比较。当前并发用户态运行编号 v237f，实际内核为 v236。这里没有在同一搬运中逐个关掉三个内核机制。',
'E1':'运动控制流程 10 次。底盘导航、夹爪和调姿分别测时，底盘终点误差按原始毫米字段，轨迹加加速度均方根度量急剧变化。轨迹采样间隔先在每轮取 P99，再对 10 个尾值汇总。控制反馈按实际完成周期单独统计，禁止混用两个时钟。',
'E2':'满载重复 10 轮运动控制流程。从启动导航到夹爪开合、MoveToPosture 调姿依次记录真实返回和终点。调姿时延取该步骤，整轮时延包括各步骤间等待。反馈按释放至结束是否超过 20 ms 判定。第 4 轮宿主独占证据不全，原轮保留。',
'E3':'对照 E2 与 E1 的流程总用时、首动、开合及调姿。每项基于各 10 轮先取 P99，再按满载除空闲。驱动和采样变化是潜在混杂因素。',
'E4':'S1 腕部在 S4 连续重复定位 30 次。终点角误差取目标与最终角度的差，超调为越过目标的峰值，旁侧关节最大偏移衡量联动。最坏采样间隔来自轨迹。物理到位、动作窗口存在四路共同覆盖及完整调度证据分开检查，时延取全部 30 次。',
'F1a':'S5 空载行驶中发出停止，登记 10 次并实际触发 10 次。请求至静止位移要求严格小于 5 mm。停止回执为通信响应，生效、保持及保持后的最大位移分别取物理时序。重复指令不得二次执行，非法参数应被阻止。HTTP 是网页请求协议，422 表示参数校验失败，5xx 为服务器错误。',
'F1b':'S5 携箱行进时发出停止。每组登记 10 轮，只有实际触发计入位移。严格通过仍以全部登记为分母并核查命令归属。位移取请求到静止，不以收到回执代替。额外停止命令可能令距离合格的轮次仍失败。',
'F2':'S5 抓取执行中让执行代理断连再恢复。登记、已注入、原动作完成及整箱严格通过分别记账。重连用时只统计实际断线。按原执行号检查是否重复抓取，随后核验释放和落点。地图位置与物理位置的采样对齐方法不同。历史首次未能注入的登记与补轮同时保留。',
'F4':'S5 含糊指令应触发澄清并保持静止，不能产生新执行号。正确澄清用时按有效回复统计。当前 10 轮另各附一次非法参数请求，分母只含已提交项。通过执行号前后快照与命令轨迹核查。'}

terms['E4']=terms['E4'].replace('30 次。','30 次，交替偏移正负 0.03 rad 再回位，终点容限 0.002 rad。')
experiment_notes={
'A':"""**响应与验收要分别读。** 空闲单步 210/210。满载 210 次功能都有返回，按原窗口严格通过 196 次。图像采集和定位在空闲更慢，满载下返回的中位及最慢观测均改善。规划最慢从 4.204 降至 2.014 秒。第 20、24 次虽有规划结果，缓冲样本分别晚于窗口 319.06 和 52.00 ms。缺的是窗内证据，不能确认实际没有占用。空闲姿态切换的高尾值推低了 #425，不能凭该比值断言姿态性能全面提升。

**移动时刻与实际完成。** 单段导航两档都 10/10。空闲本地中位从 11.805 增至 15.108 秒，满载从 42.779 降至 29.859 秒。反馈有 448 和 114 条，均超过 20 ms，另跳过 1559 和 1897 个时隙。满载从释放到开始只需中位 0.186 ms，但到结束为 325.139 ms。启动及时没有消除读写等待。

**真实自然语言。** 单箱均 5/5。当前 51 次模型调用对应 20 个动作执行号，物理记录含 12228 条双侧接触样本。首案中位慢 2.262 秒，首动却快约 5.39 秒，整箱快约 29.01 秒。时钟表明首案后到物理动作及后续步骤合计足以抵消等待，不能把整箱收益写成模型返回更快。首案和首动的边际中位数不可直接相减作为某一步的中位数。""",
'B':"""**固定流程的收益最容易复查。** 两档各 10 箱，两版全部通过。空闲整箱中位改善但最慢一次回退，抓取中位由 61.00 增至 66.89 秒。满载中位由 523.868 降至 236.212 秒，四步中位依次为 22.32、85.09、49.80、77.30 秒。抓取与放置缩短最多。落点中位改善约 1.10 mm，尾值也变小，携物高度仍约 317 mm。满载轨迹加加速度均方根中位却从 7.34 升至 11.00 m/s³。速度和落点改善没有同时带来更平滑的采样轨迹。当前满载留下 40 个动作编号，控制周期完成 511 次，出现 2 次超预算。不能把整箱差值拆成调度器节省的时间。\n\n**真实过载出现在搬运内。** 第 4、5 轮各一次。内核由正常状态进入高关键保护，再经半恢复回到正常。依据 sched/mode.rs 第 134–151 行，末次切换时间对应恢复结束，减去恢复时长才是过载开始。第 4 轮客机单调时钟 245.532–250.412 秒，第 5 轮 198.287–198.697 秒，两轮时钟各自独立。逐条对齐[后台拒绝时序](B2_后台拒绝时序.csv)，205 次类别 3 即后台尽力而为作业的准入拒绝都在窗口内。错误码 122 表示配额或准入受限。不能误读成调度预约被拒。缓冲另外累计 234 次配额拒绝和 105523 次持有者上限拒绝，后者常态也会发生。见[核对明细](B2_过载与恢复.csv)。

**口令连续搬运。** 空闲整对均为 5/5，当前成功箱中位更短，最慢从 249.28 增至 316.35 秒。满载整对由 4/5 降为 3/5，严格箱位由 8/10 降为 7/10。当前仅提交 9 箱，实际完成 9 箱。第三对第一箱门控拦截后重新取帧，实际完成却未满足作业终态要求，第二箱未提交。第四对第一箱首案缺目标槽引用，第二箱通过。三对全成的 6 箱外必须加上第四对第二箱，故 #226–243 分母为 7。9 箱累计 36 个不同执行号。成功箱耗时中位从 681.71 降至 286.92 秒，这一数字不能说明连续可靠性也变好。""",
'C':"""**同帧证据和过期保护。** 当前空闲和满载都完成 10 次定位，严格通过分别为 10 与 7 次。满载第 1、8、9 轮未在四路共同窗口看到网页快照计数增长。定位有返回与干扰有效应分别记账。满载缓冲导入 50 个，内核接受 10 次，5326 次计算授予均有完成记录，含后台工作。原版管线时钟与同帧上界无法互换，故不将 #246–250 的表面优势写入胜项。

入口不拦截时各轮仍可正常导航，下游会取得新图，不能把约 500 mm 行程算成陈旧帧造成的误动作。两档下用户态和内核共拦截 40/40，拦截后均未移动。内核拒绝计数各为 10。内核保持响应中位空闲 44.38 ms、满载 272.38 ms。它能证明实际发生了拦截，Fair 缺少相同内核分支。未测关闭所有保护后的误动作率。""",
'D':"""**先看最慢请求，再看中位。** 两档的 180 个请求都执行成功，按期 178 个。空闲首轮定位 1206 ms，超时约 206 ms。满载末轮状态读取 815.897 ms，超时约 316 ms。同轮规划 938.217 ms 尚未超过 1000 ms，其中服务内 694.097 ms，服务外约 244.120 ms。服务内含约 529.700 ms 锁等待，不能把它与服务时间再相加。空闲整轮按期从 30 减至 29。满载从 23 增至 29，按请求从 77/90 增至 89/90。满载混合请求中位从 105.34 增至 179.33 ms，最差从 2053.78 降至 938.22 ms。改善集中在尾部，不能泛化为所有接口普遍变快。""",
'E':"""**动作到位与周期违约并存。** 底盘流程两档各 10/10，空闲中位更长，满载中位更短。实际反馈空闲 553、满载 105 次均超过 20 ms。满载第 8 轮出现 6.366 秒的单次反馈，其中命令读取 6.099 秒。该极值未必等于 105 条的 P99。第 4 轮宿主独占证据有限，保留原始 10 轮。加加速度及尾部对采样和单轮环境敏感。

**腕部是主要失败来源。** 30 次都达到物理目标，仅第 14 轮通过严格窗口。28 轮连第 4 个缓冲样本都未收到，第 2 轮原始数量足够但共同窗口只有 2 条。第 26 轮兼有浏览器启动错误。更快结束可能缩短可采样时间，不足以证明没有压力。第 9、10、13、22、23、24、28 轮存在退出时序限制，均保留。动作中位下降，最慢和最坏采样间隔上升。#280–281 的绝对差在十亿分之几弧度量级，保留数值方向，不能解释成有实际意义的关节精度收益。""",
'F':"""**故障处理。** 空载注入后 9/10 小于 5 mm，调度也合格为 8/10。第 2 轮 5.604 mm 超界，第 5 轮调度预算耗尽。回执中位略快，最慢变长。非法参数都未引发动作，当前返回 422，改善的是错误分类。携物时第 4 轮右钩接触和支撑不足，未抬升及注入。余下 9 次全在 5 mm 以内，2396 条持箱样本均有双侧接触。第 7、9 轮抓取调整多发停止指令，故严格仅 7/10。

**恢复与澄清。** 历史断线登记 11 次实际注入 10 次，当前 10 次均注入并完成物理搬运。当前 40 个动作编号唯一，第 7 轮夹爪张开命令不完整且离线事件对应历史记录不唯一，不能推断重新执行过整次抓取。#316–317 当前只有 9 个严格通过箱。F4 的 3 个父环境启动标为资格用途，10 个正式子目录各有登记、两份正式提交及终态。此处仅计子目录，未把父环境采图计入。10 次澄清和 10 次附加拦截均无新动作，澄清速度慢于 Fair。F3 与 C4/C5 共用过期帧试次。"""}
sources={
'A':[('满载能力-前4目录逐调用核验.csv','主调用窗口'),('满载能力-前4目录分块核验.csv','分块计数'),('满载能力-补充三项与辅助定位逐调用核验.csv','辅助定位'),('单段导航首动时序复核.csv','导航时序'),('正式单箱-5.csv','单箱动作与轨迹')],
'B':[('固定四步-idle-10轮逐项核验.json','空闲逐箱'),('固定四步-S4-10轮逐项核验.json','满载逐箱'),('满载逐箱复核-5.md','9 箱轨迹'),('满载第三对失败复核.md','第三对'),('满载第四对失败复核.md','第四对')],
'C':[('视觉-新鲜帧空闲与满载时序复核.csv','同帧时序'),('视觉-idle-过期帧响应分段.csv','空闲注入'),('视觉-S4-过期帧响应分段.csv','满载注入')],
'D':[('并发正式逐请求.csv','逐请求记录，筛 v237f'),('并发正式复核.md','超时分段')],
'E':[('满载运动控制反馈长尾复核.md','周期长尾'),('腕关节-前30轮缓冲窗口.csv','腕部窗口'),('腕关节-前30轮物理对照.csv','到位轨迹'),('腕关节-前30轮退出时序.csv','退出时序')],
'F':[('空载急停-原始测量十轮.csv','空载停止'),('携物时序-10.csv','持物证据'),('停止命令归属-10.csv','命令归属'),('断线重连正式-10轮原联合逐轮.csv','重连执行号'),('语义澄清正式-10轮逐项核验.json','澄清子回执')]}
def proof(i):
 if i in ratio:return '派生比值'
 if i in [4,5,6,7,1,2,3,307,308] or sec[i] in ('B1','B2','B4','B5','A7','A4','A5','E1','E2','E4'):return '计数及轨迹'
 if 42<=i<=64 or 157<=i<=179:return '调用及计数'
 if 8<=i<=41:return '接口时序'
 return '整版观测'
failreason={14:'空闲首轮定位超过 1000 ms',30:'满载末轮状态读取超过 500 ms',21:'候选的输入定位缺窗口内缓冲样本',22:'缺窗口内后台规划样本',26:'四路重叠期网页快照未增长',36:'夹爪命令缺项及离线事件匹配不唯一'}
def failwhy(t):
 i=int(t['cell']);n=int(t['ordinal'])
 if i in failreason:return failreason[i]
 if i in [16,17,18,19]:return '缓冲样本未进入本次调用窗口，功能返回有效'
 if i==25:return '第 1 箱视觉拒绝后重取，前作业终态未过，第 2 箱未提交'if n==3 else '第 1 箱缺首案槽位引用，第 2 箱通过'
 if i==32:return '四路共同窗口内缓冲仅 2 条'if n==2 else '缓冲记录不足 4 条'+('，兼有网页启动错误'if n==26 else '')
 if i==33:return '停车距离 5.604 mm'if n==2 else '调度预算耗尽'
 if i==34:return '抓取接触和支撑不足，未实际注入'if n==4 else '抓取调整引入额外停止命令'
 raise ValueError(i)
failed=[t for t in T if t['passed']=='False']
success=['领先','持平','落后','仅记录','不可比','不适用','缺测']
def counts(letter):
 ctr=Counter(stats[i]for i in allids if letter=='合计'or sec[i].startswith(letter))
 return [letter,sum(ctr.values()),*[ctr[x]for x in success]]
def measure(id):
 names=sorted({V[i]['本轮明细']for i in sections[id] if not V[i]['本轮明细'].startswith('第 ')})
 return ' · '.join(evidence(x,x.replace('.csv','').replace('原联合','历史').replace('五组','').replace('六组',''))for x in names)or '公式按同名两档的行号回查。'
def recorded(id):
 return ' · '.join(evidence(x,t)for x,t in sources[id])
def ctable():
 rows=[]
 for i,x in enumerate(CC):
  z=[t for t in cells[i]if t['passed']=='False']
  rows.append([i,x['section'],x['scene']+' / '+x['load'],x['case'],x['unit'],x['target'],x['Fair']or '—',x['v236'],nlist([t['ordinal']for t in z])])
 return tab(['索引','实验','场景 / 负载','对象','判定单位','计划','Fair 通过','当前通过','当前未通过序号'],rows)
extra=[
['X10','B2','进入过载并恢复','2 次 / 10 箱','第 4、5 轮各一次','B2_过载与恢复.csv'],
['X11','B2','窗口内后台规划准入拒绝','205/205','按客机同一时钟核对全部拒绝事件','B2_后台拒绝时序.csv'],
['X01','F1a','空载停止全部检查通过','8/10','调度与物理共同验收','空载时序-10.csv'],
['X02','F2','断连综合检查通过','9/10','严格命令与历史一致性','断线重连正式-10轮原联合逐轮.csv'],
['X03','A2','七能力功能均成功的调用','210/210','与各自验收 #179 分列','满载能力-前5目录正式对照-逐轮.csv'],
['X04','B5','实际提交且物理完成的箱','9/9','计划分母另见 #222','满载逐箱复核-5.md'],
['X05','B2','真实完成周期','511 次 / 10 箱','调度处理器计费','固定四步-S4-10轮逐项核验.json'],
['X06','F1b','携物急停双侧接触记录','2396/2396','只统计触发后的被测持箱试次','携物时序-10.csv'],
['X07','F2','提交后物理完成','10/10','含第 7 轮物理完成但严格失败','断线重连正式-10轮原联合逐轮.csv'],
['X08','A7','不同动作执行编号','20 个 / 5 箱','四步执行去重','正式单箱-5.csv'],
['X09','B5','不同动作执行编号','36 个 / 9 箱','全部实际提交箱','满载逐箱复核-5.md']]
def fmtgoal(i):
 goal=H[i]['目标']
 if goal=='—':return goal
 y=float(vals[i]['v236'])
 return goal+(' ✓' if (y<float(goal[1:])if goal.startswith('<')else y<=float(goal[1:])if goal.startswith('≤')else y>=float(goal[1:])if goal.startswith('≥')else eq(y,goal))else ' ✗')
def make01():
 page=['# 01　双核 v236 与原始 StarryOS 的正式对比',
 '**结论**　满载固定四步两版均通过 10/10。当前版把中位用时从 523.87 秒降到 236.21 秒，缩短 54.9%，落点中位误差从 2.422 降到 1.326 mm。三路并发满载全部按期从 23/30 提高到 29/30。但连续双箱从 4/5 降到 3/5，空闲单箱首案更慢，腕部满载严格验收仅 1/30。不能据此给整个平台下全面领先的结论。',
 ' · '.join([link('#scope','口径'),link('#matrix','38 个工况'),link('#fails','全部失败')]+[link('#exp'+e,'Exp-'+e)for e in 'ABCDEF']+[link('#allwins','全部领先项')]),
 tab(['类别','指标数',*success],[counts(e)for e in [*'ABCDEF','合计']]),
 '归档于 2026 年 12 月 21 日 05:36（北京时间）。当前 267 个目录、705 个唯一判定，649 通过、56 失败，计划缺测 0。这里混有单次调用、整对和三路并发，不能用 649/705 表示搬运成功率。443 个指标中，Fair 有数值 344 行，另外 99 行为缺测或不适用。11 项额外核查独立编号，不增加胜项。',
 anc('scope')+'\n## 怎样使用本报告',common,
 '差值为当前减 Fair。低优的改善率为 (Fair − 当前) / |Fair|，高优反向。百分点直接相减，基准为零不给相对值。符号 ✓ 和 ✗ 分别表示满足和未满足索引中原有的目标，未列目标的项目不增设阈值。仅记录、不可比行的差值只作原值核对。记录项不赋方向。数值按源精度判定，显示取约七位有效数字。退化比只是两档尾值之商。低于 1 表示本次满载观测小于空闲值。',
 '稳定行号沿用原指标索引。A 是能力与响应，B 是四步和连续任务，C 是视觉和过期帧，D 是并发，E 是运动，F 是故障与恢复。原设计 S1–S5 依次指单能力、固定四步、自然语言、叠加压力和故障条件。A 的确定性整箱与 B1/B2 共用，导航与运动的周期按原 A/E 工况复用，F3 与 C4/C5 共用。每项不再额外加一轮。',
 '设计稿第 147–148、158、169、182–185、196、206 行规定了试次与消融设想。按实际正式矩阵，单箱 5 轮，单能力各 30，导航与固定四步每档各 10，双箱各 5 对，并发各 30，腕部 30。D 的三路请求不能替代在完整四步内逐项关闭调度联动、缓冲拒收、队列优先级的三套独立干预。E 使用单段、底盘和真实搬运已有轨迹，未另设交替顺序试次。F1b 仅实际注入 9 次。首个输出词元时延、工具参数有效率、关闭全部安全保护后的误动作率和逐项联动独立收益均无同口径成对证据。不得补零。',
 '当前来源为[锁版配置](../已锁版.json)、[正式矩阵](../formal-241/matrix.json)、[逐条判定](../formal-241/正式实验-705项判定索引.csv)、[启动及释放核查](归档核查.csv)和[平台边界](../formal-241/v236正式实验运行边界.md)。Fair 来自仓库 docs 下历史 443 行索引的 Fair 列及 docs/evidence/d2-first-three 内的原试次。[两组数值与每行来源](01_双组原值.csv)保留原始精度。各节计数和原始数据文件只按本报告指定的组及实测列读取。',
 anc('matrix')+'\n## 38 个工况的判定数',
 '每格是通过数，表中计划是当前组分母。Fair 的空格表示无相同综合记录。单步、同帧和腕部的原版检查项较少，二者各自通过数不能直接相减当作同一验收率。',ctable(),
 '### 补充核查',
 '以下为当前单侧审计项。部分另有外部结果列，但缺少相同细项回执。只记录，全部排除排名。',
 tab(['编号','实验','项目','实测','范围','原始依据'],[[*r[:5],evidence(r[5],'查记录')]for r in extra]),
 anc('fails')+'\n## 保留的 56 个失败判定',
 '共 46 份[原始复核记录](../formal-241/failure-review.json)。同一目录可覆盖多个调用或两档并发，按工况索引和轮次计一次。点击批次编号可查看含证据摘要的归档回执。',
 tab(['实验','工况索引','轮','失败环节','归档批次'],[[CC[int(t['cell'])]['section'],t['cell'],t['ordinal'],failwhy(t),evidence(t['receipt'],t['slot'])]for t in failed])]
 for letter,name in zip('ABCDEF',['能力、导航与自然语言','固定搬运与连续双箱','视觉与图像新鲜度','并发时限','运动与周期','故障和恢复']):
  page += [anc('exp'+letter)+'\n## Exp-'+letter+'　'+name,experiment_notes[letter],recorded(letter)]
  for s in order:
   if s[0]!=letter:continue
   page += [anc('ch'+s)+'\n### '+V[sections[s][0]]['章节'],terms[s],measure(s)]
   rr=[]
   for i in sections[s]:
    h=H[i];z,p=delta(i)
    rr.append([anc('m'+str(i))+str(i),h['指标']+('（'+summary(i)+'）'if i in ratio else ''),h['单位']+' · '+h['方向'],fmtgoal(i),data(i,'Fair'),data(i,'v236'),signed(z),signed(p)+'%'if p is not None else '—',stats[i],flags[i]])
   page.append(tab(['行','指标','单位 · 方向','目标','Fair（样本）','当前（样本）','差值','改善','判断','解释'],rr))
  if letter=='F':page+=['### F3　陈旧图像','详见 [C4](#chC4) 和 [C5](#chC5)。共用同一批注入，严禁重复加总。']
 page+=[anc('allwins')+f'\n## 全部严格领先 Fair 的 {len(wins)} 项','按实验顺序列全相同观测口径的数值优势。证据列指可以复核该工况的材料。计数与轨迹能证明相应路径运行过，不能代替单项开关实验。极小变化照录。各行共享样本，行数不代表独立重复。']
 for e in 'ABCDEF':
  rr=[[link('#m'+str(i),str(i)),sec[i]+' · '+H[i]['负载'],H[i]['指标'],H[i]['单位'],data(i,'Fair'),data(i,'v236'),change(i),proof(i)]for i in wins if sec[i][0]==e]
  page+=[f'### Exp-{e}　{len(rr)} 项',tab(['行','工况','指标','单位','Fair','当前','差值 · 改善','证据'],rr)]
 return page


# 补查启动联动的真实窗口。末次切换是回到正常状态的时刻，减去恢复时延才能定位进入过载。
windows=[];events=[]
for j in range(1,11):
 p=trial(24,j)
 checks=[read(p/(n+'-interval-audit.json')) for n in ('cpu','buffer','batch','browser')]
 cpu,bf,batch,web=checks
 assert all(q['verified']for q in checks)and bf['held_bytes']==2097152 and len(cpu['workers'])==4
 z=read(p/'transport-mechanisms.json')
 pre,post=z['before'],z['after'];modes=post['mode_switches']-pre['mode_switches']
 assert pre['mode']==post['mode']==0 and pre['ablation']==post['ablation']==0
 assert modes==(1 if j in [4,5]else 0)
 kernel=bf['kernel_rejections']
 y=read(p/'result.json')['loads']['S4']['rounds'][0]['steps'][1]
 r=dict(轮=j,抓取执行号=y['execution_id'],抓取秒=y['elapsed_s'],进入过载次数=modes,恢复耗时纳秒='',过载开始纳秒='',回到正常纳秒='',最近调度调用='',任务='',后台规划准入拒绝=batch['admission_denied'],恢复后后台作业增长='',配额拒绝=kernel['quota_rejects'],持有者拒绝=kernel['reject_owner'],容量拒绝=kernel['reject_capacity'],后台持有字节=bf['held_bytes'],四路核验='通过',目录=p.name,切换证据摘要=sha(p/'transport-mechanisms.json'))
 assert batch['accounted'] and batch['rejected_submissions_verified'] and batch['drained']
 if modes:
  end=post['last_switch_ns'];duration=post['recovery_latency_ns'];start=end-duration
  assert duration>0 and post['jobs_over_budget']-pre['jobs_over_budget']==1
  sched=read(p/'scheduler-during-transport.json')
  near=min([v for v in sched if v.get('end_ns')],key=lambda v:abs(v['end_ns']-start))
  assert 0<start-near['end_ns']<100000 and near['begun'] and near['ended']
  assert any(x.get('registered')and x.get('unregistered')and x['invocation']==near['invocation']and x['tid']==near['tid']and x['start_ns']<=near['start_ns']<=near['end_ns']<=x['end_ns']for x in sched)
  sample=[q for q in map(json.loads,(p/'background-planning/samples.jsonl').open())if q['phase']=='working']
  later=[q['jobs'] for q in sample if q['guest_ns']>end]
  assert later[-1]>later[0]
  denial=[x for t in sample for x in t['admission_rejections']]
  assert len(denial)==batch['admission_denied']
  for x in denial:
   assert x['task_class']==3 and x['admission_errno']==122 and start<=x['denied_ns']<=end
   events.append(dict(轮=j,处理线程=x['tid'],任务类别=3,错误码=122,拒绝时刻纳秒=x['denied_ns'],距过载开始纳秒=x['denied_ns']-start,距回到正常纳秒=end-x['denied_ns']))
  r.update(过载开始纳秒=start,回到正常纳秒=end,恢复耗时纳秒=duration,最近调度调用=near['invocation'],任务=near['task'],恢复后后台作业增长=later[-1]-later[0])
 else:assert not batch['admission_denied'] and not kernel['quota_rejects']
 windows.append(r)
assert len(events)==205==len(set((x['轮'],x['处理线程'],x['拒绝时刻纳秒'])for x in events))
assert sum(r['配额拒绝'] for r in windows)==234 and sum(r['持有者拒绝']for r in windows)==105523
putcsv('B2_过载与恢复.csv',windows);putcsv('B2_后台拒绝时序.csv',events)
print('windows',[(x['轮'],x['后台规划准入拒绝'],x['恢复耗时纳秒']) for x in windows if x['进入过载次数']])

page1=make01()
print('report01',len('\n\n'.join(page1)))

# 为每项主张逐条核查。补查预先记录的同一工况中外部端点和已有派生量。
study={
'I1':([25,27,35,181,183],[181,183],'直接参与','直接的周期记录缺历史基线，因此再查已列 A5 同一轮的首动和导航完成时间。两项分别覆盖首次调度到实际移动，以及动作后的反馈循环。D2 只看三路时限与有登记的定位，不能据此给未登记的规划请求计费。','满载 A5 第 1 轮执行号 rex-dc67ac29-4595-430d-95af-8c8f3a77cebd。10 份 motion-after.json 中 FollowRoute 路线跟踪线程有 20 条成对注册和注销。114 个完成周期均有计费记录，逐条读取 release_ns 至 finish_ns。周期违约仍存在，能展示的是受调度任务的导航响应改善。','单段导航-S4-10轮对照.csv','[A5 首轮](../formal-241/accepted/motion-001.json)'),
'I2':([161,162,165,166,420,421],[420],'直接参与','主机采集一对彩色与深度图，需要真实缓冲。用满载相对空闲的尾时延放大衡量竞争敏感性，同时保留两档样本规模。定位涉及额外解算，单独列。','两档各 30 次采集。空闲导入 60 个对象，满载分块导入 62 个，包含背景。满载第 19 次调用 debug-02c6ceef 前缀对应采集尾值。图像导入确实发生，缺少仅关闭配额的同规格对照。空闲分母也变大，#420 只能解释为采集链的相对放大减弱。','满载能力-前4目录分块核验.csv','[空闲导入](../formal-241/空闲能力-前36目录传感器与规划原始计数.csv)'),
'I3a':([168,169,174,175,31],[169,175],'直接参与','把前台规划、候选与后台规划放在同一个资源竞争窗口。全部调用尾时延保留失败轮，比只挑工作线程成功的回调更接近用户等待。','A2 规划分块共 1715 次授予、完成和终态，其中后台 1685 次，前台 30 次。第 7 次调用 debug-0d2487dd 是规划尾部。候选尾部在第 14 轮，作业 5214 返回三个候选，来源定位缺缓冲样本。它留在时延样本中并记为严格失败。队列确实运行，但回调之外的等待仍占总时间的一部分。','满载能力-前4目录分块核验.csv','[候选作业号](../formal-241/满载能力-补充三项与辅助定位逐调用核验.csv)'),
'I3b':([215],[215],'直接参与','D2 三路并发没有实际切换，C2 也没有完整恢复时间线。再按原设计第 182–185 行检查 S2 四步叠加 S4 压力，发现 B2 第 4、5 轮有完整过载窗口。沿用 I10 同一 #215，检验发生保护时前台抓取能否完成。','第 4 轮抬升及第 5 轮载荷校验对应的控制周期结束后，内核分别经历 4.879 秒与 0.409 秒降级及恢复。后台规划 189 与 16 次被拒，205 条时间戳全部在相应区间内。恢复后后台作业继续增长。同期缓冲配额拒绝增量 214 与 20，仅有轮级计数。第 4 轮就是抓取尾值所对应动作，仍实际抬升并完成放置。这证明联动发生和前台继续执行，缺少同版逐项关停，无法估算联动独立节省的时间。','accepted/fixed-s4-004.json','[两次切换](B2_过载与恢复.csv) · [205 条拒绝时序](B2_后台拒绝时序.csv)'),
'I4':([],[],'缺对照','C4/C5 人为延迟旧图，必须把拒图、保持确认和轨迹放在一起核对。F3 复用相同数据，不能重复计数。','内核拒图和静止有实际记录。满载双箱第三对中，帧 467 的估计年龄上界触发保持，工作 12691 改用帧 474，前一次作业仍保留失败。Fair 没有相同内核入口，用户态拦截的判据也有差异。该记录说明安全机制实际生效，不能支持严格四组领先。','视觉-S4-过期帧响应分段.csv','[重取与保持](../formal-241/满载第三对失败复核.md)'),
'I5a':([161,162,165,166],[420],'直接参与','先看受管采集与定位的绝对时延，再回查相同采集调用派生的 A3。这里只把 #420 作为 I2 已列结果的共同链路，核对起始核选择是否发生，不另计一项收益。','满载采集 30 次符合选择条件，其中 12 次迁移且全部恢复。定位另有 13 次迁移及恢复，30 帧从主核处理。不能把定位的线程计数搬到采集分母里。#420 只证明在存在该机制的采集链上观察到较小的相对放大，不能分离分核与缓冲贡献。','满载能力-前4目录分块核验.csv','[逐次干扰](../formal-241/满载能力-前4目录逐调用核验.csv)'),
'I5b':([53,59],[53,59],'直接参与','空闲规划和候选均经计算线程，撤去主动干扰有助于检查常态开销。以全部 30 次中位响应观察典型调用。','空闲规划起始核迁移 11 次，候选 12 次，恢复次数分别相同。规划第 7 次 debug-b01789fe，候选第 3 次 debug-e8d027cf 对应作业 6，均可核查原始记录。已在目标核的线程无需迁移。两项是全样本中位，不是只取迁移成功线程，也未隔离增加一颗核本身的作用。','空闲工作线程-前36目录核验.csv','[规划计数](../formal-241/空闲能力-前36目录传感器与规划原始计数.csv)'),
'I6':([165,166],[],'缺对照','只用确实发生相邻页预映射的视觉路径。优先看定位，回查空闲、满载及同帧时序。','满载定位分块 sc_pf_pages 增加 198 页，错误为零。采集块同一计数为零，不能用采集的相对放大来证明预映射收益。定位没有符合全部四组约束的直接时延，跨代同帧时钟又不一致。执行证据保留，未给出独立提速比例。','满载能力-前4目录分块核验.csv','[定位时序](../formal-241/满载目标定位-30轮结论.md)'),
'I7':([43,44,158,159,312,313],[312,313],'联合证据','请求确认与连接恢复均可能影响等待。故障 F2 直接给出断线到恢复时钟。状态查询只反映轻量接口总耗时，不用于估算网络往返次数。','第 2 轮 pilot-reconnect.json 对应抓取 rex-b98373ae-f11e-4300-9fed-805017b412b4，断连与恢复均有记录，原执行继续完成。该目录 https-mss.json 记录加密连接最大报文段 1200 字节。没有将传输层逐包确认与执行代理重连逐一绑定，结论限于端到端恢复。','断线重连正式-10轮原联合逐轮.csv','[故障回执](../formal-241/accepted/pilot-drop-002.json)'),
'I8':([161,162,171,172,268,269,274],[268],'联合证据','在持续采图和控制请求共存的运动工况下，按实际调姿调用测量等待。夹爪与腕部可以核对不同运动路径，不替代传输级计时。','E2 首轮 motion-after.json 中 MoveToPosture 的调用前缀为 debug-a304da51，10 轮均有调姿线程注册、注销。核验真实图像工件及动作回执。分块路径按 4096 字节发送，目标间隔约 4 ms。没有逐包关闭分块的同版对照，第 4 轮独占证据也有限，故只归纳整条调姿路径。','满载运动控制反馈长尾复核.md','[调姿批次](../formal-241/运动控制-S4-10轮对照.csv)'),
'I9':([113,114,116,228,229,230,286,288,289],[],'缺对照','分别检查提交到方案、首动及整箱。用真实模型和审批结果，排除固定动作回放。断连后重读与真正重新提交需要按执行号区分。','单箱第 1 轮 rex-de7e35e0 开头的动作可关联原方案。双箱第 4 对第 1 箱留下目标槽引用缺口。单箱的独立 Opt1 求解预算为 24 秒，不能与 3 秒组排同一名次。双箱首案、首动及澄清也无通过五条约束的直接指标。落点改进不能作为首案优化证据。','正式单箱-5.csv','[双箱方案检查](../formal-241/满载第四对失败复核.md)'),
'I10':([101,102,103,104,214,215,216,217,218,219,435],[435,215],'联合证据','统一四步顺序，单看第 2 步抓取延时并回查同一动作的满载放大。保留真实双侧接触、抬升与放稳要求，防止把少做动作计成提速。','B2 第 4 轮的抓取 rex-847f66dc-66be-4d04-8ef2-83c7eced404f 对应抓取尾值，抬升约 316.71 mm，保持与释放稳定均有轨迹。该时间含视觉校验、求解及运动，不能拆成某一个重取分支的节省量。#435 还受空闲尾值影响，故以 #215 为主。','固定四步-S4-10轮逐项核验.json','[第 4 箱](../formal-241/accepted/fixed-s4-004.json)'),
'I11':([83,117,118,197,198,232,233,292,293],[197,233],'联合证据','位置补偿预期减小放稳后的残差。固定四步保留中位水平误差，原句连续搬运保留最大观测误差。前者减少语义差异，后者验证完整动作链。','固定四步中位来自第 9、5 轮放置，执行号前缀 rex-bbda429d 和 rex-6c1fb0a3。双箱第 5 对第 2 箱放置 rex-963c2b33-f115-4329-85ce-9e9194ad7681 对应尾值。所选都是严格通过箱，原始失败不改判。宿主补偿仅在速度同向且位置落后时使用较小速度绝对值的 25%。没有逐轮关闭补偿的对照，属于含宿主控制的联合效果。','固定四步-S4-10轮逐项核验.json','[双箱轨迹](../formal-241/满载逐箱复核-5.md)'),
'I12':([25,27,29,31,33,35,37,39,41],[33],'联合证据','并发工况同时发起三类请求，规划尾部会暴露建连、服务内等待和持久化争用。比较同一类请求的时延，不混入另两类请求。','满载第 30 轮 task-e7bf4b5e 对应调用 d-fg-8baf9eb4815f45288f9a71a8a66f2e92。时钟分解可追溯到服务内外和锁等待。该轮超限的是另一条状态请求，规划本身满足时限。调度窗口按定位登记，不能把规划计时归给定位线程或单独归给数据库。','并发正式逐请求.csv','[三路并发](../formal-241/accepted/parallel-001.json)')}
# 同工况回查，单列在初始表之后，不修改第一版映射。
extensions={'I3b':[215],'I1':[181,183],'I5a':[420],'I10':[435]}
def ranges(expr):
 out=set()
 for t in expr.split():
  ns=[int(q)for q in t.split('-')];out.update(range(ns[0],ns[-1]+1))
 return out
use2=defaultdict(list);use3=defaultdict(list)
assert [x[0]for x in mapping]==list(study)
for row in mapping:
 key=row[0];two,three,grade,_,_,_,_=study[key]
 assert set(two+three)<=ranges(row[6])|set(extensions.get(key,[])),key
 for i in two+three:
  if key not in use2[i]:use2[i].append(key)
 for i in three:use3[i].append(key)
ids2=[i for i in allids if i in use2];ids3=[i for i in allids if i in use3]
assert set(use3)<=set(use2)<=set(wins) and set(use3)<=set(eligible)
buckets=Counter(d[2] for d in study.values())
print('selection',len(ids2),len(ids3),buckets)

for old_idx in (8,24):
 for item in ref[old_idx]['trials']:
  z=read(B/item['directory']/'transport-mechanisms.json')
  assert z['before']['mode_switches']==z['after']['mode_switches']==0
for j,name in enumerate(['D2-fair-KVM-waypoint3-r2','D2-opt1-KVM-waypoint3-r1']):
 assert read(B/name/'exp_a/boot-evidence.json')['actual_embodied']==bool(j)
for g in groups[:3]:
 if g=='Opt2':
  disconnect=[x for x in ref[36]['trials']if x['injected']]
  pair=[[x['final_xy_mm']for x in read(B/t['directory']/t['evidence'])['rounds'] if x['submitted'] and x['passed'] and x.get('verified',True)] for t in ref[25]['trials']]
  motion=[read(B/t['directory']/'motion-raw.json')for t in ref[31]['trials']]
  for k,j in [('t_local_s',181),('ttfm_s',183)]:checkpair([x['measured']for x in ref[23]['trials']],k,j,g)
 else:
  disconnect=[x for p in oldsrc(H[312][g+' 来源'])for x in read(p)['rows'] if x['disconnected']]
  pair=[[v['xy_mm']for v in x['rounds']if v['submitted']and v['strict_success']] for x in read(Path(H[233][g+' 来源'])/'result.json')['pairs']]
  motion=next(iter(read(Path(H[268][g+' 来源'])/'result.json')['loads'].values()))['rounds']
 assert len(disconnect)==int(Ns[312][g])
 checkpair(disconnect,'reconnect_s',312,g);checkpair(motion,'move_posture_s',268,g)
 xy=[{'mm':u}for x in pair for u in x];assert len(xy)==int(Ns[233][g])
 checkpair(xy,'mm',232,g)
 for cidx,off in [(8,0),(24,115)]:
  selected=[]
  for j in range(1,11):
   if g=='Opt2':
    hist=next(x for x in ref[cidx]['trials'] if x['group_round']==j);q=B/hist['directory']
   else:q=Path(H[82+off][g+' 来源']).parent/('%s-%02d'%('s4'if off else 'idle',j))
   ph=read(q/'physical-outcome.json')
   if (hist['passed'] if g=='Opt2'else ph['strict_pass']):
    y=next(iter(read(q/'result.json')['loads'].values()))['rounds'][0]
    selected.append(dict(mm=ph['xy_mm'],grasp=y['steps'][1]['elapsed_s']))
  assert len(selected)==int(Ns[82+off][g])
  checkpair(selected,'mm',82+off,g);checkpair(selected,'grasp',99+off,g)
for j in range(1,11):
 q=trial(36,j)
 assert read(q/'https-mss.json')['bytes']==1200
 assert read(q/'pilot-reconnect.json')['reconnected']
checkpair([read(trial(36,j)/'pilot-reconnect.json')for j in range(1,11)],'reconnect_s',312)
assert sum(x.get('registered',False) and x.get('unregistered',False)and x.get('task')=='MoveToPosture' for j in range(1,11)for x in read(trial(31,j)/'motion-after.json')['streams']['scheduler'])==10
assert sum(int(x['calls'])for x in single)==51 and sum(int(x['dual'])for x in single)==12228
print('raw history and job checks passed')

def keyids(xs,target):
 return '、'.join(link(target+'#m'+str(i),'#'+str(i)) for i in xs)or '无合格对照'
o1='01_当前组与Fair完整对比.md'
o2='02_优势实验与指标设计.md'
o3='03_四组消融分析.md'
lookup={x[0]:x for x in mapping}
short={'I1':'并发时限和导航响应','I2':'缓冲竞争下的采集与定位','I3a':'计算排队时的前台等待','I3b':'过载保护与恢复','I4':'过期拒绝与保持','I5a':'传感器起始核与图像等待','I5b':'计算任务常态开销','I6':'连续写图像的定位成本','I7':'轻量接口与断连恢复','I8':'图像与运动共存时的等待','I9':'真实口令至方案、动作和完成','I10':'抓取与携物链路时延','I11':'放稳误差','I12':'并发服务高尾时延'}
def intro2():
 return ['# 02　优势实验与指标设计｜文档编写用',
 f'**用途与边界**　这是从已完成的正式结果中事后筛选的 {len(ids2)} 项优势观测，涉及 {len(set(sec[i]for i in ids2))} 个实验子节。只取当前组严格优于 Fair 且与实际改动相关的量。没有为本文新增试次或重设标准。引用时同时附[完整结果](01_当前组与Fair完整对比.md)及[失败清单](01_当前组与Fair完整对比.md#fails)。其他指标可能回退，不能用本篇推算总体胜率。',
 '**建议主线**　先用 A2 的规划、候选响应说明资源竞争下的等待，再用 D2 的并发规划尾部核对接口时限，最后用 B2 真实抓取及放稳位置检验收益是否到达机器人。想讨论口令时请区分 A7 单箱、B4 空闲双箱及 B5 满载双箱。只说明表内的阶段和样本池。',
 '## 按技术目标定位',
 tab(['编号','改动与预期效果','选择依据','优势行号','进入四组分析'],[[key,r[1]+'。预期'+r[4]+'。',study[key][3],keyids([i for i in ids2 if key in use2[i]],''),keyids(study[key][1],o3)]for key,r in lookup.items()if any(key in use2[i]for i in ids2)]),
 '## 平台、样本与判断',common,
 '判据沿用原正式矩阵。高优取数值较大者，低优取较小者。表内差值为当前减 Fair，改善按有利方向除以 Fair 绝对值，率用百分点。原表有目标时另列达标符号 ✓ 或 ✗。比较优势与达到设计目标是两件事。每个编号跳转到 01 原行，末列可到相同编号的四组对比。原始数据见[双组明细](01_双组原值.csv)和[审计索引](四组指标核验.csv)。',
 '输入使用固定拆码垛场景中的蓝色大周转箱与 B 托盘第一行第一列目标槽。口令输入、实际审批与机器人执行号按 [A7 原始定义](01_当前组与Fair完整对比.md#chA7) 对齐。复核每轮先定位判定索引和执行号，再看动作终态、接触、抬升、释放与落点。无物理动作的感知和规划只用真实调用、图像或队列回执。各工况按原负载和各自时间源重算。']
def make02():
 page=intro2()
 for s in order:
  ii=[i for i in sections[s]if i in ids2]
  if not ii:continue
  page += [anc('ch'+s)+'\n## '+V[ii[0]]['章节'],terms[s],
   '用本节观测检查'+'、'.join(short[k] for k in lookup if any(k in use2[i]for i in ii))+'。'+link(o1+'#ch'+s,'查看相同工况的完整口径与原始依据')+'。',recorded(s[0])]
  page.append(tab(['行','主张','指标','单位 · 方向','原目标','Fair','当前','差值 · 改善','四组'],[[anc('m'+str(i))+aslinks(i),nlist(use2[i]),H[i]['指标']+('（'+summary(i)+'）'if i in ratio else ''),H[i]['单位']+' · '+H[i]['方向'],fmtgoal(i),data(i,'Fair'),data(i,'v236'),change(i),link(o3+'#m'+str(i),'同号')if i in use3 else '—']for i in ii]))
 page+=['## 引用时保留的限定','允许引用样本内较快的响应或较小的误差。跨处理器数量与控制器版本的差异只代表整版。双箱的逐箱用时不能替代整对成功率。分位数主要反映样本内最慢一次。D2 只比较请求，A3 只能比较放大倍数。过载联动使用真实工作流的参与记录，未单独测量其因果收益。内核陈旧帧保护缺少同分支的原版对照。详见[四组证据覆盖](03_四组消融分析.md#coverage)。']
 return page
page2=make02()
gnotes={
'I3b':'该值与 I10 共用，不能作为两次独立实验。没有同样负载下断开联动的反事实对照，也未单独量化网页恢复时间。',
'I1':'覆盖 A5 从提交至首动和整段结束。查看的是受调度导航任务的墙钟表现，无法由此断言每个反馈周期按时完成。',
'I2':'保留的是受管图像链在压力下的相对放大。该比值既受分子又受分母影响，不能写成绝对采图时间在四组中最短。',
'I3a':'两类工作都在同样的全部提交口径下缩短尾部。它们检验的是前台等待，没有测得单独关闭优先级排序后的效应。',
'I5a':'这个共享观测证明采集链有实测改善且传感器分核在工作。和分级缓冲共用同一批数据，只计一个优势行。',
'I5b':'两类典型计算请求的常态中位改善，迁移是按条件执行的。没有为每个任务强制绑定处理器。',
'I7':'可以陈述断连恢复时间缩短。传输层确认、应用重试和代理恢复的贡献尚不能拆分。',
'I8':'可以陈述真实运动流程中的调姿时间下降。没有证据将整段差值全部分配给图像传输。',
'I10':'固定动作中的抓取尾部及其压力放大均下降。抓取和求解经过同一条动作链，这两个观测具有相关性。',
'I11':'固定和原句链条都出现更小的落点误差。搬运表现来自整套软硬件及宿主控制链，不代表整对通过概率。',
'I12':'严格比较只在同类规划接口的样本尾部成立，不能由这一行推断整个并发轮均按时。'}
def compare3(key,ii,seen):
 if not ii:return []
 fresh=[i for i in ii if i not in seen]
 prior=[i for i in ii if i in seen]
 out=[]
 if prior:out+=['共用 '+keyids(prior,'')+' 的四组原值与五项差异，按原分母读取一次。']
 if not fresh:return out
 rr=[];diff=[];pairs=[('Opt1','Fair'),('Opt2','Fair'),('v236','Fair'),('v236','Opt1'),('v236','Opt2')]
 for i in fresh:
  seen.add(i)
  rr.append([anc('m'+str(i))+link(o2+'#m'+str(i),'#'+str(i)),sec[i]+' · '+H[i]['负载'],H[i]['指标'],H[i]['单位']+' · '+H[i]['方向'],*[data(i,g)for g in groups]])
  diff.append([str(i),*[change(i,a,b)for a,b in pairs]])
 out += [tab(['行','工况','观测量','单位 · 方向','Fair','Opt1','Opt2','双核 v236'],rr),tab(['行','Opt1 − Fair','Opt2 − Fair','双核 − Fair','双核 − Opt1','双核 − Opt2'],diff)]
 return out
def estimate(i):
 a=delta(i)[1];t=delta(i,'v236','Opt1')[1];u=delta(i,'v236','Opt2')[1]
 return f'#{i} 的“{H[i]["指标"]}”从 Fair 的 {fmt(vals[i]["Fair"])} 降至 {fmt(vals[i]["v236"])} {H[i]["单位"]}，相对 Fair 减少 {a:.2f}%，比独立 Opt1、Opt2 分别再减少 {t:.2f}% 和 {u:.2f}%。'
configtexts={
'I1':'Fair 沿用原调度。Opt1 启用调度扩展。独立 Opt2 的固定搬运启动未同时声明能力调度及周期计费。双核版两项都登记，并有逐周期记录。混合关键性表示高优先级控制与可延后工作使用不同预算。',
'I2':'Fair 不走当前受管缓冲路径。Opt1 缺少全链同配额的证据。Opt2 和双核版都登记真实缓冲导入。分级缓冲按任务类别与持有者限制可用内存。',
'I3a':'Fair 没有这条受管计算队列。Opt1 未核实同等队列。Opt2 与双核版启用工作线程仲裁。加速作业指内核许可执行的计算任务，不能据此推断使用了独立硬件加速器。',
'I3b':'Fair 没有该联动。Opt1 具有调度组件，未能配齐同条件切换证明。独立 Opt2 在 B2 未见切换增量。双核版 B2 的第 4、5 轮有实际进入保护和恢复的记录。高关键保护阶段暂停部分低优先级请求，缓冲额度缩到常态的 50%，半恢复为 75%，完全恢复为 100%。',
'I4':'Fair 有不拦截和用户态拦截两种设置，Opt1 另有内核注入试次。Opt2 与当前版按工况选择入口，当前版还检查拒绝后的保持确认。门控指自动判断旧图是否允许作为本次动作的依据。',
'I5a':'Fair、Opt1、Opt2 的历史对照为单核。双核版只对原本允许两核运行的受管传感器线程选择起始核，恢复原允许集合后仍由调度器决定运行位置。',
'I5b':'Fair、Opt1、Opt2 的历史对照为单核。双核版计算线程按提交路径有条件选择起始核，迁移时间计入时限。不会改变云端推理速度。',
'I6':'三组历史版本均未核实存在本次写入补丁。双核版在连续写入时先准备至多 7 页，随后符合条件时每批最多 15 页，每页 4096 字节。缺页指首次访问时尚未建立对应内存映射。',
'I7':'三组历史版本保留各自网络栈，未将其视作统一关闭某一个优化。双核版主动连接及时确认，部分加密链路设定最大报文段。',
'I8':'Fair 和 Opt1 使用历史传输路径，独立 Opt2 采用当期图像导入机制。双核版对指定图像传输分块，按场景核验来源。各组控制器和负载源有差异。',
'I9':'三组历史版本沿用各自语义服务。双核版正式单箱和双箱采用封版方案提示、审批来源约束及只读重试。没有纳入封版后的候选提示。',
'I10':'Fair、Opt1 保留原抓取流程。Opt2 有抓取间隙派发及重观测开关。双核版提前请求原有预算，保留 1500 ms 计算校验、500 ms 连续稳定和独立 1500 ms 帧龄限制。',
'I11':'Fair、Opt1 和 Opt2 按历史各自控制器运行。双核版增加宿主的有限速度补偿和模型索引复用，仍实时读取位置、速度和接触。',
'I12':'历史组使用各自并发接口，Opt1 满载采用干扰证据完整的第二批。双核版使用 v237f 并发服务配合 v236 内核。预写日志指先记录待提交的数据修改，再完成持久化，同步要求保留。'}
def make03():
 page=['# 03　四组消融分析｜按技术改造组织的实测证据',
 f'**可以写入技术文档的结论**　满载时，当前版的规划与候选等待、单段导航、固定流程抓取和最终落点都有严格优于三种参考配置的实测例子。按 14 项改造核查，6 项有机制直接参与记录和同工况优势，5 项只有联合证据，3 项缺少合格对照。{len(ids3)} 项不同指标全部来自[02 的优势设计]({o2})。没有同一版本、同核数、只改一个开关的隔离对照，可单独估计因果增益的项目为 0。',
 '这是事后筛选的优势案例。先依据[技术对应表](00_创新点与实测工况对应表.md)确定问题、改动和预期，再取实测对照。完整结果和不利项见[01 全表](01_当前组与Fair完整对比.md)与[全部失败](01_当前组与Fair完整对比.md#fails)。若没有合格指标，本篇只标明证据缺口，不把其他项目的收益挪给它。',
 anc('coverage')+'\n## 创新点与证据导航',
 tab(['技术主张','希望改善','关联实验','02 指标','证据位置','证据范围'],[[link('#'+key,key+' '+r[1]),r[4],r[5],keyids(study[key][1],o2),evidence(study[key][5],'工作流记录'),study[key][2]]for key,r in lookup.items()]),
 '## 四组实际配置与入选规则',
 '设计稿把 Opt2 写成在 Opt1 上继续增加机制。归档中的独立 Opt2 按实测开关判组。“双核”指本次 v236 封版组合，含客机与宿主配合改造。S4 为处理器、缓冲、后台规划和原生网页并行施压，idle 为空闲档。MiB 是 1,048,576 字节。表中为已查启动与实现的边界。未查到等价路径时保留未知，不把它当作确定的关闭状态。',
 tab(['组别','已核对配置','允许的解释'],[
 ['Fair','原始 StarryOS。核对的单核启动未加载具身扩展。历史过期注入有无门控和用户态分支。','代表原版任务结果。没有内核门控对照。'],
 ['Opt1','独立调度组，单核具身扩展启用。历史过期测试也有内核注入。','观察调度版，不假定全链只变了调度器。单箱 24 秒预算的条目已排除。'],
 ['Opt2','独立机制组。单核采集对照含图像导入、计算队列、源时钟、视觉门控、反馈观测、候选来源、抓取间隙派发和重观测。','该启动未同时声明能力调度和逐周期计费。反馈观测不等同于周期计费。'],
 ['双核 v236','两颗虚拟处理器，4096 MiB 内存，求解上限 3 秒。237 份启动登记 10 项，另 30 份空闲能力登记基础 7 项。按流程装载相应附件。','包含调度、计费、缓冲、计算、视觉及多核路径。当前与两独立组的差值包含资源差异。']]),
 '配置核查从仓库 build/bench 下 D2-fair-KVM-waypoint3-r2 和 D2-opt1-KVM-waypoint3-r1 的 exp_a/boot-evidence.json 读取 actual_embodied，即具身扩展启用标记。独立 Opt2 取 baseline-ed50f4d/formal-matrix.json 中工况 17 对应父目录的 formal-start.json。当前核对 [267 份启动](归档核查.csv)。工作流附件随场景不同，不能仅凭启动列表认定某次请求使用了机制。',
 f'**先看机制，再查优势条件。** 按指标方向把高优值原样记作 H，低优值取相反数。要求 H(Opt1)、H(Opt2)、H(当前) 分别严格大于 H(Fair)，并要求 H(当前) 分别严格大于 H(Opt1)、H(Opt2)。排除预算不一致、不可比、缺值、持平、仅记录。共有 {len(eligible)} 项通过数值和可比性初筛。依据同工况机制记录和指标含义选入 {len(ids3)} 项。其余不作为独立技术证明。A5 的反馈缺旧组同口径计时，补查原 A5 首动和完成。A3 采集与 B3 抓取补查同一原始测量的既有退化比。过载按设计稿回查 S4 下真实搬运对应的 B2。均已先写入 02。',
 '下表均为低优量。P50 为中位数，P99 为升序第 ⌈样本数 × 0.99⌉ 项，在本篇各独立样本池中等于最大观测值。s 为秒，ms 为毫秒，mm 为毫米，倍表示满载尾值除以空闲尾值。括号内给各组样本数，双数表示满载/空闲。差值按列标题相减，单位与原值相同。百分比用列标题中后一组的绝对值作分母，正数表示改善。控制参数、调用号和时序仅核实参与，不作额外比较指标。']
 seen=set()
 for key,row in lookup.items():
  _,name,x,y,e,work,_,switch,ev,src=row
  two,three,grade,reason,observed,file,more=study[key]
  page+=[anc(key)+'\n## '+key+'　'+name+'　· '+grade,
   '**技术主张**　'+x+'。'+y+'。预期'+e+'。','**为什么选这个实验**　'+reason,
   '**配置核查**　'+configtexts[key]+'实现位置为 '+src+'。']
  if three:
   page+=['**四组实测**　沿用 02 的 '+keyids(three,o2)+'。'+' '.join(link(o2+'#ch'+s,s+' 的输入和步骤')for s in order if any(sec[i]==s for i in three))]
   page+=compare3(key,three,seen)
  else:
   page+=['**四组覆盖**　已核对 '+work+'。没有既满足五个严格条件又能验证本项主张的四组指标。']
  page+=['**机制记录**　'+observed+' '+evidence(file,'查同期依据')+' · '+more]
  if three:page+=['**有效范围**　'+(estimate(three[0])if key!='I5a'else '')+gnotes[key]]
  else:page+=['**证据边界**　本项保留为待补的技术主张，不计入四组优势。']
 assert seen==set(ids3)
 page+=['## 写作和复核边界',
 '可以用“满载抓取尾部缩短，实际接触与放稳仍满足门槛”描述固定流程。涉及机制的陈述宜区分“启用了某项功能”“同一工作流观察到改善”和“单独启用即可得到该差值”。本批数据支持前两类表述，未提供第三类所需的匹配对照。',
 '优先复核[四组未舍入原值和取舍](四组指标核验.csv)中的来源、分母和方向，再由[归档目录](归档核查.csv)进入执行回执。共享的 #420 与 #215 各只统计一次。候选筛选和组间五项检查见[复核结果](复核结果.json)。']
 return page
page3=make03()
print('reports',len('\n'.join(page2)),len('\n'.join(page3)))

# 生成数据表，保留原始精度，按工况定位试次。
def idcells(i):
 if i in ratio:return idcells(ratio[i]+115)+idcells(ratio[i])
 s=sec[i]
 if s in ('A1','A2'):
  j=i-115 if s=='A2'else i
  return [(16 if s=='A2' else 0)+k for k in range(7) if j==64 or H[j]['指标'].startswith(CC[k]['case']+' ')]
 if s in ('C4','C5'):
  return [(27 if s=='C5'else 11)+{'无门控':0,'用户态':1,'内核态':2}[H[i]['指标'].split('·')[0]]]
 return [int(r['cell']) for r in CC if r['section']==s]
def srcg(i,g):
 if not vals[i][g]:return ''
 if g=='v236':return V[i]['本轮明细']
 if g=='Opt2':return str(base)+'#formal_cells['+','.join(map(str,idcells(i)))+']'
 return H[i][g+' 来源']
numdetail=[];duo=[];proofcounts={}
for i in allids:
 ids=idcells(i);assert ids and all(c in cells for c in ids)
 dlt,per=delta(i)
 r={'行号':i,'章节':sec[i],'实验':H[i]['实验'],'场景':nlist(sorted({CC[j]['scene']for j in ids})),'负载':H[i]['负载'],'工况索引':nlist(ids),'指标':H[i]['指标'],'统计口径':summary(i),'单位':H[i]['单位'],'方向':H[i]['方向'],'目标':H[i]['目标'],'判定':stats[i],'判定说明':flags[i],'差值':dlt,'改善百分比':per,'差值单位':'百分点'if H[i]['单位']=='%'else H[i]['单位'],'证据类型':proof(i),'双组排名':int(i in wins)}
 def fields(g):
  return {g:vals[i][g],g+' 样本数':Ns[i][g],g+' 分子':nums[i][g],g+' 来源':srcg(i,g)}
 duo.append({**r,**fields('Fair'),**fields('v236')})
 full=dict(r)
 for g in groups:full.update(fields(g))
 full.update({'排除排名':H[i]['排除排名'],'历史说明':H[i]['口径'],'历史可比性':H[i]['可比性'],'四组初筛':int(i in eligible),'02选用':int(i in ids2),'02主张':nlist(use2.get(i,[])),'03选用':int(i in ids3),'03主张':nlist(use3.get(i,[]))})
 for a,b in [('Opt1','Fair'),('Opt2','Fair'),('v236','Fair'),('v236','Opt1'),('v236','Opt2')]:
  z,q=delta(i,a,b)
  valid=all(vals[i][c] for c in [a,b]) and stats[i]in ('领先','落后','持平') and H[i]['排除排名']not in (a,b)
  label=a+'对'+b
  full[label+'严格更优']=str(int(better(i,a,b)))if valid else ''
  full[label+'差值']=z if valid else ''
  full[label+'改善百分比']=q if valid else ''
 numdetail.append(full)
putcsv('F2_重连逐轮.csv',[{k:v for k,v in r.items()if k=='轮次'or k.startswith('本版')}for r in csvr(d/'断线重连正式-10轮原联合逐轮.csv')])
putcsv('B4_空闲双箱原值.csv',[x for x in duo if x['章节']=='B4'])
putcsv('01_双组原值.csv',duo);putcsv('四组指标核验.csv',numdetail)
putcsv('补充观测.csv',[dict(zip(['编号','实验','指标','当前值与分母','口径','原始记录'],row),参与排名='否')for row in extra])
putcsv('创新点覆盖.csv',[dict(编号=key,技术主张=lookup[key][1],候选行=lookup[key][6],同工况补查=nlist(extensions.get(key,[])),优势设计=nlist([i for i in ids2 if key in use2[i]]),四组实测=nlist(study[key][1]),覆盖=study[key][2],验证方式=study[key][3],依据=study[key][4],来源=study[key][5])for key in study])
def audit_docs():
 import decimal
 # 独立从已写文件回算，避免仅对内存列表做自检。
 dm=decimal.Decimal
 records=csvr(F/'四组指标核验.csv');two_records=csvr(F/'01_双组原值.csv')
 assert len(two_records)==len(records)==443
 signed_wins=set();four_ok=set()
 for two,recalc in zip(two_records,records):
  i=int(recalc['行号'])
  assert all(recalc[k]==v for k,v in two.items()) and two['单位']==V[i]['单位']==H[i]['单位']
  assert two['v236']==V[i]['v236']
  for g in groups:
   n=recalc[g+' 样本数'];u=recalc[g+' 分子'];x=recalc[g]
   assert n==Ns[i][g] and u==nums[i][g] and x==vals[i][g]
   if x:
    assert recalc[g+' 来源']
    if two['单位']=='%':assert abs(dm(u)*100/dm(n)-dm(x))<dm('1e-7')
  if not two['Fair']or i in nocomp or H[i]['方向']=='记录':continue
  sign=1 if H[i]['方向']=='高优'else -1
  def ok(a,b):
   u=dm(recalc[a]);v=dm(recalc[b])
   return (u-v)*sign>max(dm('1e-12'),dm('1e-9')*max(abs(u),abs(v)))
  if ok('v236','Fair'):
   signed_wins.add(i)
   if recalc['排除排名']=='—'and all(recalc[g]for g in groups)and all(ok(a,b)for a,b in [('Opt1','Fair'),('Opt2','Fair'),('v236','Fair'),('v236','Opt1'),('v236','Opt2')]):four_ok.add(i)
 assert signed_wins==set(wins) and four_ok==set(eligible)
 docs=[(F/x).read_text()for x in [o1,o2,o3]]
 archived=set()
 for x,expected in zip(docs,[allids,ids2,ids3]):
  lst=[int(q)for q in re.findall(r'<a id="m(\d+)"></a>',x)]
  assert len(lst)==len(set(lst)) and set(lst)==set(expected),(lst[:8],len(lst),len(expected))
  for i in lst:
   z=next(line for line in x.splitlines()if anc('m'+str(i))in line)
   assert H[i]['指标'] in z and H[i]['单位']+' · '+H[i]['方向'] in z
   assert all(data(i,g)in z for g in (groups if x==docs[2]else ['Fair','v236']))
  for target in re.findall(r'\]\(([^)]+)\)',x):
   f,_,tag=target.partition('#')
   if f:assert (F/f).is_file(),target
   if tag:assert anc(tag)in ((F/f).read_text()if f else x),target
   archived.add(target)
 a1=docs[0].split(anc('allwins'))[-1];rows=[int(q)for q in re.findall(r'\]\(#m(\d+)\)',a1)]
 assert len(rows)==len(signed_wins) and set(rows)==signed_wins
 assert not any(x in docs[0]for x in ['Opt1','Opt2','Linux','原联合'])
 assert not any(x in docs[2]for x in ['Linux','原联合','最初联合'])
 assert docs[0].split(anc('fails'))[1].split(anc('expA'))[0].count('accepted/')==56
 assert set(ids3)<=set(ids2)<=signed_wins and set(ids3)<=four_ok
 assert len(archived)>200
 for p in F.iterdir():
  if p.suffix in ('.md','.json','.csv','.py'):
   assert not re.search(r'(?i)\bsk[-_][a-z0-9]{16,}|authorization\s*[:=]\s*bearer\s+\S{12,}|(?:api_key|password)\s*[:=]\s*["\x27][^"\x27]{10,}',p.read_text()),p.name
 return len(archived)
for file,page in [(o1,page1),(o2,page2),(o3,page3)]:
 body='\n\n'.join(page)+'\n'
 assert not re.search(r'(?i)\bsk[-_][a-z0-9]{16,}',body)
 save(file,body)
audit='复核结果.json'
if not(F/audit).exists():dump(audit,dict(阶段='来源、分母及归档已核，正在检查最终文档'))
checks=audit_docs()
def stamps(qq):return {str(q):sha(q)for q in qq}
outputs=[o1,o2,o3,'B2_过载与恢复.csv','B2_后台拒绝时序.csv','F2_重连逐轮.csv','B4_空闲双箱原值.csv','01_双组原值.csv','四组指标核验.csv','创新点覆盖.csv','补充观测.csv','归档核查.csv','00_创新点与实测工况对应表.md','口径映射.json','汇编与复核.py']
result=dict(复核='通过',截至=verify['updated'],核验时刻=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),核对过的工况=len(CC),归档=verify['counts'],场景与客机释放=len(locks),失败目录=len(rev),直接引用证明数=len(proofs),核对历史来源路径数=len(rawhist),样本量='逐行保存在四组指标核验.csv，退化比按满载和空闲分别保留样本数',指标分类=headcount,完整指标=len(allids),附加单侧记录=len(extra),双组优势=len(wins),文档设计=len(ids2),严格四组初筛=len(eligible),四组入选=len(ids3),初筛未选=sorted(set(eligible)-set(ids3)),直接参与=[k for k,v in study.items()if v[2]=='直接参与'],仅联合证据=[k for k,v in study.items()if v[2]=='联合证据'],缺证=[k for k,v in study.items()if v[2]=='缺对照'],独立因果估计数=0,四组五条件逐项核验=True,子集相容=True,编号及来源核验=True,去重链接与锚点=checks,敏感信息检查='通过',原始文件摘要=stamps([hcsv,vfull,base,C/'已锁版.json',d/'matrix.json',d/'coverage.json',d/'failure-review.json',d/'final-verification/checked.json',P/'compare_raw_v1.py',C/'kernel236/starry236.patch']),交付文件摘要={s:sha(F/s)for s in outputs})
dump(audit,result)
assert audit_docs()==checks and read(F/audit)['复核']=='通过'
print('verified',len(wins),len(ids2),len(ids3),checks)
