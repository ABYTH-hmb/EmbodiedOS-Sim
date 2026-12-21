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

import io
D=C/'formal-241';m=read(C/'已锁版.json');keyset=['Linux','Fair','Opt1','Opt2','Opt1+Opt2'];series=[318,319,320,321,418]
def once(p,value):
 if p.exists():assert p.read_text()==value
 else:
  with p.open('x')as h:h.write(value)
def table(p,rows):
 b=io.StringIO();w=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator=chr(10));w.writeheader();w.writerows(rows)
 once(p,chr(0xfeff)+b.getvalue())
import statistics as st


refpath=C.parent/'EmbodiedOS-Sim_五组实验与优化复验全指标_A-F_20261219_数据.csv'
names=['GetRobotState','CaptureRGBD','LocateObject','PlanRoute','SetOpening','GenerateCandidates','MoveToPosture']

from collections import Counter
refs=[42,45,49,52,55,58,61,65,70,105,130,138,141,324,8,142,157,160,164,167,170,173,176,180,185,220,245,253,256,327,25,257,273,None,7,318,None,284]
def canonical(r):return hashlib.sha256(json.dumps(r,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def archive():
 a=read(D/'matrix.json');q=read(C/'已锁版.json');assert q['matrix']==canonical(a) and a['kernel']==q['kernel'] and a['resources']==q['resources']
 p=read(D/'failure-review.json');done={};archive=[];rates={}
 for k in a['slots']:
  sid=k['id'];file=D/'accepted'/(sid+'.json')
  if not file.is_file():continue
  r=read(file);assert sid==r['slot']and r['seal']==canonical(q) and q['kernel']==r['kernel'] and r['resources']==q['resources']
  assert r['verified'] and r['formal']and r['released'] and [z[:2]for z in r['results']]==[z[:2]for z in k['refs']]
  receipt=canonical(r)
  if any(not x[2]for x in r['results']):assert p[sid]['receipt']==receipt and p[sid]['safe_to_continue']and p[sid]['analysis']
  ticket=read(D/'tickets'/(r['dispatch']+'.json'));assert ticket['slot']==sid and ticket['seal']==r['seal']
  for i,j,passed in r['results']:
   assert (i,j) not in done and type(passed)is bool;done[i,j]=passed
   cell=a['cells'][i]
   archive.append(dict(cell=i,experiment=cell['experiment'],condition=cell['case'],load=cell['load'],variant=cell['variant'],ordinal=j,passed=passed,slot=sid,dispatch=r['dispatch'],directory=r['directory'],receipt=str(file.relative_to(D)),digest=receipt,parent=r.get('parent',''),failed_block=r.get('retained_block_failure',False),review=sid if not passed else ''))
 assert len({row['dispatch']for row in archive})==len({row['slot']for row in archive})==len({row['directory']for row in archive})==len(list((D/'accepted').glob('*.json')))
 return a,done,archive
def calculate():
 a,done,index=archive()
 history=read(W/'formal-matrix.json')['formal_cells'];rows={int(x['行号']):x for x in csvr(refpath)}
 groups=['Fair','Opt1','Opt2','Opt1+Opt2','v236','Linux']
 entries=[]
 for i,c in enumerate(a['cells']):
  assert i==c['index']
  n=c['target'];k=refs[i];allvals={}
  for g in groups:
   count=None
   if k and g!='v236' and rows[k][g]:
    ratio=float(rows[k][g])*n/100;count=round(ratio);assert 0<=count<=n and abs(ratio-count)<1e-6
   if g in ('Opt2','Opt1+Opt2'):
    v=history[i+(38 if g=='Opt1+Opt2'else 0)];assert v['group']==g and all(v[key]==c[key]for key in ('experiment','scenario','case','variant','load','target'))
    assert len(v['trials'])==n and {t['group_round']for t in v['trials']}==set(range(1,n+1))
    raw=sum(x['passed']for x in v['trials']);assert raw==count or k is None;count=raw
   if g=='v236':
    actual=[j for j in range(1,n+1)if(i,j)in done];failed=[j for j in actual if not done[i,j]]
    count=len(actual)-len(failed)
   allvals[g]=count
  name=c['case'];alt={'none':'无门控轮的导航','user':'用户态拦截','kernel':'内核态拦截'}
  if c['variant']in alt:name+='·'+alt[c['variant']]
  if i==32:name='腕部重复定位'
  if i==33:name='空载急停综合验收'
  if i==34:name='携物急停'
  if i==35:name='含糊指令澄清与静止'
  if i==36:name='断线重连严格验收'
  if i==37:name='自然语言单箱'
  if i in (9,25):name='自然语言连续双箱（对）'
  entries.append(dict(cell=i,section=rows[k]['章节'].split('　')[0]if k else {33:'F1a',36:'F2'}[i],experiment=c['experiment'],case=name,scene=c['scenario'],load=c['load'],unit=c['unit'],target=n,**allvals,failed=len(failed),missing=n-len(actual),failed_ordinals=' '.join(map(str,failed)),original_row=k or ''))
 return entries,index
def main(publish=False):
 entries,index=calculate();assert len(entries)==38
 print('archive',len(index),sum(r['passed']for r in index),sum(r['failed']for r in entries),sum(r['missing']for r in entries))
 print('raw totals',[(k,sum(r[k]for r in entries))for k in ('Opt2','Opt1+Opt2','v236')])
 if not publish:return
 assert len(index)==705 and not list((D/'pending').glob('*.json'))and read(C/'正式状态.json')['remaining']==0 and not read(P/'state.json')['current_trial']
 assert {r['slot']for r in index if not r['passed']}==set(read(D/'failure-review.json'))
 for row,actual in zip(entries,read(D/'coverage.json')['cells']):
  assert row['v236']==actual['passed']and row['failed']==actual['failed']and row['missing']==actual['missing']==0
 table(D/'正式实验-705项判定索引.csv',sorted(index,key=lambda s:(s['cell'],s['ordinal'])))
 table(D/'正式实验-38工况六组对照.csv',entries)
 lines=['# 双核 v236 正式实验的 38 项工况','',
 '表格为各组按原判据验收通过的数量。分母见每行的轮数。双箱按对计，并发按三项请求都按期完成的一轮计。空闲指没有附加干扰。S4 同时施加处理器争用、图像缓冲占用、后台规划及网页负载。每个数值保留所属版本的检查条件。','',
 '当前组使用两个虚拟处理器。其余 StarryOS 组使用一个。Fair 为基础 StarryOS，原联合为最初的 Opt1+Opt2。Linux 作为参考。横线表示未运行对应机制或缺少相同判据的严格通过数，不能按零计。','',
 '| 实验 | 工况 | 负载 | 轮数 | Fair | Opt1 | Opt2 | 原联合 | 当前双核 | Linux | 当前失败轮号 |',
 '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|']
 for x in sorted(entries,key=lambda r:(r['section'],r['cell'])):
  vals=' | '.join(str(x[k])if x[k]!=None else '—'for k in ('Fair','Opt1','Opt2','Opt1+Opt2','v236','Linux'))
  load={'idle':'空闲','S4':'S4'}.get(x['load'],'故障注入')
  lines.append(f"| {x['section']} | {x['case']} | {load} | {x['target']} | {vals} | {x['failed_ordinals']or '无'} |")
 lines+=['','## 比较时应保留的限制','',
 '- 这是正式矩阵的 705 个判定。单能力占 420 个，连续搬运、急停和并发的分母单位不同。不能把合计通过率解释成搬运成功率。单独的资格、旧版复验与候选验证不并入。固定四步同时服务于 A、B，过期帧同时服务于 C、F3。','- 早期组的单能力、单帧和腕部验收缺少部分内核或逐调用负载证据。无门控过期帧工况只表明导航完成，下游仍可使用新帧保护，无法据此估算无门控误动率。','- 原联合的满载并发为 6/30。另一次单核 v135f 复验为 28/30，另见[三路并发](并发正式复核.md)。空载急停不能用距离合格替代全部判据。断线重连不能用物理完成替代严格验收。','',
 '[逐项判定与凭证](正式实验-705项判定索引.csv) · [原行号与六组对照](正式实验-38工况六组对照.csv) · [各工况计数](coverage.json) · [失败复核](failure-review.json)']
 once(D/'正式实验-38工况六组对照.md',chr(10).join(lines)+chr(10))
if __name__=='__main__':main(sys.argv[1:]==['--publish'])
