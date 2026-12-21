"""Render exact proportions for the formal experiment matrix from accepted evidence."""
from pathlib import Path
import csv,io,statistics
from fractions import Fraction
refs=[42,45,49,52,55,58,61,65,70,105,130,138,141,324,8,142,157,160,164,167,170,173,176,180,185,220,245,253,256,327,25,257,273,3,7,318,310,284]
labels=['Linux','Fair','Opt1','Opt2','Opt1+Opt2']
colnames=['Linux','Fair','Opt1','Opt2','原联合']
def ratio(a,b):return f'{a}/{b}'if b else '—'
def render(h):
 m=h['m'];z=h['z'];read=h['read'];R=m['R'];P=m['P'];B=m['B'];st=h['st'];hs=h['hs'];out=h['out'];counts=h['counts'];now=h['now'];seen=h['seen']
 base=Path('docs/Opt1+Opt2_五组完整差距表.csv')
 assert m['sha'](base)==read(P/'baseline-gap-report-v1.json')['files'][str(base)]
 with base.open(encoding='utf-8-sig')as f:src={int(r['行号']):r for r in csv.DictReader(f)}
 assert len(set(refs))==len(hs)==38
 acc=m['tickets'](z);detail=[];pilot=0;d={};boxes={};ids={};pending=list((R/'pending').glob('*.json'))
 for i,r in h['records']:
  if i==34:
   digest=r['result']
   assert digest==m['sha'](B/r['directory']/'result.json')
  else:digest=r.get('review_sha256')or r['sha256']
  ids[i,r['group_round']]=(r['directory'],r['passed'],digest)
  if i==24 and r['passed']:boxes.setdefault(i,[]).append(r)
 for v in acc.values():
  t=B/v['directory'];q=read(t/v['proof']);k=v['stage']
  for i,j,p in v['results']:
   ids[i,j]=(v['directory'],p,v['digest'])
  if k=='parallel':
   for load,ix in [('idle',14),('s4',30)]:
    b=q['loads'][load];requests=[r for y in b['rounds']for r in y['requests']]
    assert len(requests)==90 and sum(not r['deadline_miss']for r in requests)==b['hits']
    assert sum(counts[ix])==b['good']
    d[ix]=(b['hits'],len(requests))
  elif k=='pilot-drop':
   assert read(t/'measurement.json')['injected'];pilot+=1
  elif k=='fixed-idle':
   r,=[r for r in st['idle135b']['records']if r['directory']==t.name]
   if r['passed']:boxes.setdefault(8,[]).append(r)
  elif k in ('chain-s4','chain-idle','single-idle'):
   ix={'chain-s4':25,'chain-idle':9,'single-idle':37}[k]
   for box in q['boxes']:
    b=box['details']if k=='chain-s4'else box
    if all(p for _,_,p in v['results']):boxes.setdefault(ix,[]).append(b)
 assert set(ids)==seen and pilot==len(counts[36])
 def csvfile(head,rows):
  buf=io.StringIO();w=csv.writer(buf);w.writerow(head);w.writerows(rows);return '\ufeff'+buf.getvalue()
 rows=[]
 for (i,j),(directory,passed,digest)in sorted(ids.items()):
  c=hs[i];rows.append([i,c['experiment'],c['load'],c['case'],c['variant'],j,int(passed),directory,digest])
 out(Path('docs/StarryOS_复验逐条凭据_v135.csv'),csvfile(['工况号','实验','负载','任务','方式','序号','通过','证据目录','审核摘要或记录摘要'],rows))
 labels_new={14:'三路均按期的轮数',30:'三路均按期的轮数',11:'无门控下完成导航',27:'无门控下完成导航',12:'用户态拦截',28:'用户态拦截',13:'内核态拦截',29:'内核态拦截',36:'断线注入后原任务完成'}
 lines=['# 联合优化组与原五组的逐工况对照','',f'截至北京时间 {now:%Y-%m-%d %H:%M:%S}，已核验 {len(seen)}/705 条，{sum(len(counts[i])==c["target"]for i,c in enumerate(hs))}/38 个工况收齐。'+('数据已收齐，等待交叉复核。'if len(seen)==705 and not pending else'以下为阶段结果。'),'',
 '## 搬运核心结果','','固定四步按箱，连续搬运按两箱均完成的一对计数。下表耗时与误差只统计已审通过批次中的箱，排除启动和归档。中位数表示从小到大排列后的中心值。末列只表示这些箱中用时不超过 600 秒的数量。','',
 '|任务|通过/已审|原定轮数|计时箱数|整箱中位秒|落点中位毫米|十分钟内完成箱数|','|---|---:|---:|---:|---:|---:|---:|']
 for i,title in [(24,'满载固定四步'),(25,'满载自然语言双箱'),(8,'空闲固定四步'),(9,'空闲自然语言双箱'),(37,'空闲自然语言单箱')]:
  a=boxes.get(i,[]);t=[x['elapsed_s']for x in a];xy=[x['final_xy_mm']for x in a]
  tail='%.3f|%.3f|%d'%(statistics.median(t),statistics.median(xy),sum(v<=600 for v in t))if t else'—|—|—'
  lines.append(f"|{title}|{ratio(sum(counts[i]),len(counts[i]))}|{hs[i]['target']}|{len(a)}|{tail}|")
 lines+=['','## 正式结果与差值','','基准为 ed50f4d 封存的五组结果。Fair 为 StarryOS 基础调度组，Opt1 启用关键线程调度与周期计账，Opt2 启用缓冲、排队、加速仲裁与视觉新鲜度门控。原联合同时启用两项。Linux 只作参考。S4 表示四类干扰同时运行，idle 表示空闲。','',
 '差值为新版通过率减去各原组通过率，单位为百分点。只在指定轮数收齐后按原始分子、分母计算，显示时才舍入。未完成不排名。口径不同的项目单列为观察值。过期帧无门控时记录完成导航的比例，不能解释成拦截成功率。','',
 '|编号与工况|Linux|Fair|Opt1|Opt2|原联合|新版通过/已审|差值，按左侧五组顺序|说明|','|---|---:|---:|---:|---:|---:|---:|---|---|']
 worse=[];better=[];ties=[];notes=[];left=[];neg=[]
 def display(i,idx,title,new,target,request=False):
  c=hs[i];old=src[idx];vals=[];dv=[];behind=[];ahead=[];eq=[];a,b=new
  if not request:assert int(old['Opt1+Opt2 分子'])==c['passed']and int(old['Opt1+Opt2 样本数'])==target
  assert 0<=a<=b<=target
  observe=i in (9,10,11,12,13,14,25,26,27,28,29,30,32,36)or request
  for group,label in zip(labels,colnames):
   num,den=old[group+' 分子'],old[group+' 样本数'];v=ratio(int(num),int(den))if den and num else'—';vals.append(v)
   if v=='—'or b<target or group in old['排除排名'].split('、'):dv.append('—');continue
   delta=Fraction(a,b)-Fraction(int(num),int(den))
   dv.append(('%+.2f'%float(100*delta))if delta else'0')
   if group!='Linux':(ahead if delta>0 else behind if delta<0 else eq).append(label)
  desc='待补 '+str(target-b)if b<target else ('仅观察'if observe else '已收齐')
  if b<target and not request:left.append(str(i))
  if b==target:
   if observe:notes.append(title)
   elif behind:worse.append(title+' 低于'+'、'.join(behind))
   elif ahead and not eq:better.append(title)
   else:ties.append(title)
  if b>a:neg.append(title+f' 有 {b-a} 项未通过')
  lines.append('|'+title+'|'+'|'.join(vals+[ratio(a,b),' / '.join(dv)if b==target else'—',desc])+'|')
  detail.append([i,idx,title,*vals,a,b,target,*dv,desc,old['可比性'],old['排除排名']])
 for i,idx in enumerate(refs):
  c=hs[i];title=str(i)+' · '+c['load']+' · '+labels_new.get(i,c['case'])
  display(i,idx,title,(sum(counts[i]),len(counts[i])),c['target'])
  if i in (14,30):display(i,10 if i==14 else 27,str(i)+' · '+c['load']+' · 按期请求',d.get(i,(0,0)),90,True)
 lines+=['','## 仍需处理的项目','',
 '与可比的 StarryOS 原组相比，已收齐项目中严格领先所有可比组 '+str(len(better))+' 项，最高值并列或有持平 '+str(len(ties))+' 项，落后至少一组 '+str(len(worse))+' 项。样本少时不据此断言显著性。','',
 '已收齐且落后的工况为 '+'，'.join(worse)+'。'if worse else '已收齐且可排名的工况中暂未发现落后项。'if ties or better else '尚无收齐且可排名的工况。','',
 '有未通过记录的项目为 '+'，'.join(neg)+'。'if neg else '已审核记录中暂未出现失败。未审失败和未提交项需另查调度记录。','',
 '待补齐的工况编号为 '+'、'.join(left)+'。'if left else '全部工况已达到登记轮数。','',
 '历史双箱续测、取帧与定位的时钟、并发请求编号、腕部周期验收、过期帧流程以及断线的注入分母存在差异，只列观察值。历史 Opt1 单箱求解预算不同，排除该列差值。空载、携物急停按原判据核对停止位移及保持峰值，两者都须小于 5 毫米。','',
 '并发按三路均在期限内的轮数和各自按期的请求数分别计算。每轮 3 个请求，30 轮合计 90 个请求，不增加正式矩阵条目。各工况使用的专用镜像见登记文件和试次凭据。','',
 '[逐条记录](StarryOS_复验逐条凭据_v135.csv) · [差值明细](StarryOS_复验五组差值_v135.csv) · [滚动汇总](StarryOS_联合组正式复验与五组对照_滚动版_v135.md)','']
 for k in ('core132a','chain135a','idle135b'):
  rec=st.get(k,{})
  if rec.get('report') and m['sha'](rec['report'])==rec['report_sha']:lines.append(f"[{k} 分项对比]({Path(rec['report']).name})")
 if d:lines.append('[并发请求对比](StarryOS_并发独立复验_v135f.md)')
 out(Path('docs/StarryOS_复验五组差值_v135.csv'),csvfile(['工况号','原对照行号','工况',*colnames,'新版通过','已审','目标',*['新版减'+v+'百分点'for v in colnames],'状态','可比性','原排除组'],detail))
 out(Path('docs/StarryOS_联合组逐工况五组差值_v135.md'),'\n'.join(lines)+'\n')
if __name__=='__main__':
 import runpy
 render(runpy.run_path(str(Path(__file__).with_name('report.py'))))
