"""Audit the latest completed formal trial and write a matched feedback timing summary.

Requires the same full scene lock and original per-round evidence as the main reviewer.
Never launches another guest or changes the experiment matrix.
"""
from pathlib import Path
import argparse
import sys
import os
import json
import statistics as stat
import collections
from contextlib import ExitStack
from review_matched_motion_v1 import fm,report,w,b,q,reviews,read,persist,digest

def timing(nr):
 dest=reviews/'matched-motion-v1/formal-v1'
 order=w/'matched-motion-formal-order.json'
 assert digest(order)==read(dest/'registered.json')['order']
 rows=read(order)['runs']
 assert rows[nr-1]['index']==nr
 state=w/'matched-motion-state.json'
 after=dest/('after-%02d.json'%nr)

 def check_delay(item):
  root=b/item['directory']
  data=read(root/'motion-after.json')
  loop,=[x for x in data['streams']['feedback']if x.get('loop')=='navigation_feedback']
  m=read(root/'measurement.json')
  assert loop['interval_ns']==20000000 and loop['invocation']==m['periods']['invocation']
  records=[]
  for sample in loop['samples']:
   r,s,e=[sample[k]for k in ('release_ns','start_ns','finish_ns')]
   load,storage=sample['io']
   assert load['kind']=='command' and storage['kind']=='persist'
   assert r<=s<=load['start_ns']<=load['finish_ns']<=storage['start_ns']<=storage['finish_ns']<=e
   t1=load['finish_ns']-load['start_ns'];t2=storage['finish_ns']-storage['start_ns']
   records.append(dict(wakeup=s-r,command=t1,persist=t2,other=e-s-t1-t2,total=e-r,cpu=sample['thread_cpu_ns']+load['cpu_ns']+storage['cpu_ns']))
  n=len(records);total=sum(i['total']for i in records)
  return dict(trial=root.name,n=n,**{k:round(stat.median(i[k]for i in records)/1e6,2)for k in records[0]},
    late=sum(i['total']>20000000 for i in records),
    io_gt20=sum(i['command']+i['persist']>20000000 for i in records),
    io_pct=round(100*sum(i['command']+i['persist']for i in records)/total,2),
    cpu_gt20=sum(i['cpu']>20000000 for i in records),
    wake_pct=round(100*sum(i['wakeup']for i in records)/total,2))


 assert read(state)==read(after) and read(after)['index']==nr
 assert read(dest/('review-status-%02d.json'%nr))['latest']==read(after)
 all_stats=collections.defaultdict(list)
 for spec in rows[:nr]:
  td=spec['directory']
  r=b/td
  proof=read(dest/(td+'-reviewed.json'))
  source=r/'motion-after.json'
  assert proof['formal'] and proof['verified'] and proof['execution']==read(r/'motion-identifiers.json')['execution_id']
  assert digest(source)==next(v for k,v in proof['sources'].items()if Path(k).resolve()==source.resolve())
  file=dest/('delay-%02d.json'%spec['index'])
  if not file.exists():
   vals=check_delay(spec)
   assert vals['late']==proof['periods']['over_20ms']and vals['n']==proof['periods']['samples']
   persist(file,dict(**vals,group=spec['group'],load=spec['load'],design=spec['design'],execution=proof['execution'],index=spec['index'],sha=digest(source),method='Within-trial medians in ms. Percent of sum of feedback intervals using command and persist operation elapsed times, or start lag.'))
  record=read(file)
  assert record['trial']==td and record['sha']==digest(source)and record['execution']==proof['execution']
  all_stats[(record['design'],record['load'],record['group'])].append(record)
 tf=next(Path('experiments/d2-history/实验记录').glob('D2_Opt2*.md'))
 t=tf.read_text()
 head='#### 正式导航线程的反馈时序'
 last='#### 首对空闲导航与满载资格的反馈耗时'
 assert t.count(last)==1
 if head in t:
  assert t.count(head)==1 and t.index(head)<t.index(last)
  t=t[:t.index(head)]+t[t.index(last):]
 docs=[head,'','下面汇总已核验的正式轮次。A 为独立计时的单段导航，E 只提取运动控制中的导航线程。每轮按计划唤醒到反馈完成的时间检查 20 毫秒期限。读写耗时包括命令读取和持久化两段调用的全部等待。开始延迟指计划唤醒到线程实际开始工作的间隔。各时间先求轮内中位数，再对各轮取中位数。读写占比按各轮读写总时间除以反馈总时间后取轮间中位数。反馈次数按实测相加，不作试验轮数。','',
 '| 项目 | 负载 | 组别 | 轮数 | 反馈超时/总数 | 单靠读写已超时的次数 | 开始延迟（毫秒） | 反馈总耗时（毫秒） | 读写占比 | 该组最新逐轮统计 |',
 '|---|---|---|---:|---:|---:|---:|---:|---:|---|']
 for (kind,cond,g),xx in sorted(all_stats.items(),key=lambda x:(x[0][0],x[0][1]=='S4',x[0][2]!='Opt2')):
  def med(field):return stat.median(x[field]for x in xx)
  def count(field):return sum(x[field]for x in xx)
  k=xx[-1]['index']
  docs.append(f"| {kind} | {'空闲' if cond=='idle' else 'S4'} | {g} | {len(xx)} | {count('late')}/{count('n')} | {count('io_gt20')} | {med('wakeup'):.2f} | {med('total'):.2f} | {med('io_pct'):.2f}% | [第 {k} 项](../../../{dest}/delay-{k:02d}.json) |")
 docs+=['','各轮原始数据来自试次目录的 `motion-after.json`。统计目录中的 `delay-NN.json` 按两位顺序号 NN 保存，带执行编号和原文件摘要。读写时间含等待，不能直接推断处理器算力或磁盘带宽。','']
 t=t.replace(last,'\n'.join(docs)+'\n'+last,1)
 tmp=tf.with_suffix('.delay-audit')
 with tmp.open("x")as out:out.write(t)
 tmp.chmod(tf.stat().st_mode&0o777);tmp.replace(tf)
 assert tf.read_text()==t
 return record

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Safety checks require Python assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('index',type=int,choices=range(1,81))
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    os.umask(0o077)
    with ExitStack() as stack:
        fm.full_lock(stack)
        assert digest(w/'review_matched_motion_v1.py')=='7a6a2f4a4fb68ff968df108a95e275a7ca2dbb014e61a32d74def227dc1a6c88'
        report(args.index,not args.write)
        if args.write:
            print(json.dumps(timing(args.index)))
