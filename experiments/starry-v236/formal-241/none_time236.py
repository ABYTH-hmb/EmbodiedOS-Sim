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

def phases(load):
 current=read(D/f'视觉-{load}-none-10轮逐项核验.json')['rows']
 cells=read(W/'formal-matrix.json')['formal_cells']
 groups={g:next(q for q in cells if q['case']=='过期帧'and q['variant']=='none'and q['load']==load and q['group']==g)['trials']for g in ['Opt2','Opt1+Opt2']}
 groups['双核v236']=current;out={};sums=collections.Counter()
 for name,records in groups.items():
  rows=[]
  for i,z in enumerate(records,1):
   t=B/z['directory'];root=t/'sensor-series/none-stale'
   h=read(root/'timing.json');v=read(t/'measurement.json');gate,=read(t/'gate-window.json')
   assert v['vcpu']==(2 if name=='双核v236' else 1)and v['mib']==4096 and v['solver_seconds']==3 and v['delay_ms']==2200
   assert z['execution']==h['execution'] and z['status']==h['status']=='completed'
   cmd,=[json.loads(x)for x in (t/'host-command-receipts.jsonl').read_text().splitlines()]
   assert cmd['command']==gate['reference'] and gate['allowed'] and gate['task']=='FollowRoute'
   b,q,c,e=h['submit_ns'],gate['host_capture_ns'],cmd['received_ns'],h['end_ns']
   assert b<=q<=c<=e and math.isclose((e-b)/1e9,z['navigation_s'])
   row=dict(group=name,round=i,directory=t.name,execution=z['execution'],motion_command=cmd['command'],submit_to_image_s=(q-b)/1e9,image_to_command_s=(c-q)/1e9,command_to_terminal_s=(e-c)/1e9,submit_to_command_s=(c-b)/1e9,total_s=(e-b)/1e9)
   rows.append(row)
   if name=='双核v236' and load=='S4':
    a=read(t/'load-baseline.json');bf=h['before'];af=read(root/'after.json')
    for k in ('accel_worker_grants','accel_worker_finishes'):
     assert af[k]-a[k]==z['full_counters'][k] and af[k]-bf[k]==z['delta'][k]
     sums[k]+=af[k]-a[k];sums['pre_'+k]+=bf[k]-a[k]
    sums['bg']+=v['background_jobs'];sums['fg']+=len(v['foreground_jobs'])
  assert len(rows)==10
  out[name]=rows
 return out,sums
def main():
 load='S4';out,s=phases(load)
 old=out['Opt1+Opt2'];new=out['双核v236']
 def difference(field):return st.mean(o[field]-n[field]for o,n in zip(old,new))
 def better(field):return sum(o[field]>n[field]for o,n in zip(old,new))
 flds=['submit_to_image_s','image_to_command_s','command_to_terminal_s','submit_to_command_s','total_s']
 total=difference('total_s');shares=[difference(z)/total*100 for z in flds]
 assert total>0 and math.isclose(sum(shares[:3]),100) and shares[0]>50
 assert s['accel_worker_grants']==s['accel_worker_finishes']==s['fg']+s['bg']
 assert s['pre_accel_worker_grants']-s['pre_accel_worker_finishes']==10
 title='视觉-S4-none-导航分段'
 lines=['# 满载无门控对照的导航时间与加速任务计数','',
 f'原联合与双核均为 10 轮。按相同序号对照，双核版有 {better("total_s")} 轮导航耗时更短。平均每轮缩短 {total:.3f} 秒，其中 {difference(flds[0]):.3f} 秒发生在提交导航到采集实际动作所用新图像之间，占总缩短时间的 **{shares[0]:.1f}%**。这段时间还包括任务传递和导航准备，不能全部算作视觉校验成本。','',
 '## 哪个阶段缩短了','',
 '使用宿主机同一单调时钟，按导航提交、下游新帧采集、物理命令送达仿真宿主、观察到任务终态四个时刻拆分。各列为 10 轮算术平均，单位秒。使用均值使三个阶段可相加。第四行是前两行的小计。时间占比由未取整的均值计算。','',
 '|阶段|Opt2|原联合|双核 v236|较原联合节省|占比|','|---|---:|---:|---:|---:|---:|']
 for z,label,pct in zip(flds,['提交至新帧采集','新帧采集至物理命令送达','物理命令送达至终态','提交至物理命令送达','全程'],shares):
  lines.append('|'+label+'|'+'|'.join(f'{st.mean(x[z]for x in r):.3f}'for r in out.values())+f'|{difference(z):.3f}|{pct:.1f}%|')
 lines+=['',
 '这三组均注入 2200 毫秒延迟，使用 4096 MiB 内存和 3 秒求解预算。Opt2 和原联合各用 1 个虚拟处理器，v236 使用 2 个。顺序对照仅是描述性统计，未进行同时配对随机试验。前端未拦截过期帧，实际动作仍使用内核通过的新帧。不能据此推断关掉全部安全检查能带来同样的收益。','',
 '## 为什么完成次数比授予次数多 10 次','',
 f'完整满载窗口有 {s["bg"]} 个后台工作和 {s["fg"]} 个前台工作，授予、完成各 {s["accel_worker_finishes"]} 次。到前台计数开始时，累计已授予 {s["pre_accel_worker_grants"]} 次、完成 {s["pre_accel_worker_finishes"]} 次。每轮正好有 1 项已授予且尚未完成。只计算后半段便会得到授予 {s["accel_worker_grants"]-s["pre_accel_worker_grants"]} 次、完成 {s["accel_worker_finishes"]-s["pre_accel_worker_finishes"]} 次。纳入负载开始后的完整窗口，两者数量一致。','',
 '时间来自各目录的 sensor-series/none-stale/timing.json、gate-window.json 和 host-command-receipts.jsonl。用命令编号对应实际消费帧。计数同时核查 load-baseline.json、计时记录的 before 和 sensor-series/none-stale/after.json。','',
 f'[30 轮时序和执行号]({title}.csv) · [六组正式结果](视觉-S4-none-10轮正式对照.md) · [物理轨迹与计数](视觉-S4-none-10轮逐项核验.json)','']
 table(D/(title+'.csv'),[r for rows in out.values()for r in rows]);once(D/(title+'.md'),chr(10).join(lines))
 print(lines[2]);print(lines[8:13])
if __name__=='__main__':main()
