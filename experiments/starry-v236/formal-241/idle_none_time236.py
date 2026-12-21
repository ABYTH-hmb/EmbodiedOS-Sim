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

def calc():
 phases=runpy.run_path(str(D/'none_time236.py'))['phases']
 periods=runpy.run_path(str(D/'motor_report236.py'))['periods']
 out,_=phases('idle')
 for gp,rr in out.items():
  for x in rr:
   t=B/x['directory'];fb=read(t/'feedback-window.json')
   q,=[a for a in fb if a['loop']=='navigation_feedback'];assert q['command']==x['motion_command']
   cycles=periods(t,{'streams':{'feedback':fb}})
   x.update(samples=len(cycles),late=sum(y['total_ms']>20 for y in cycles),feedback_ms=sum(y['total_ms']for y in cycles),command_io_ms=sum(y['cmd_ms']for y in cycles),store_ms=sum(y['store_ms']for y in cycles),longest_ms=max(y['total_ms']for y in cycles))
 return out
def main():
 title='视觉-idle-none-导航分段'
 out=calc();old=out['Opt1+Opt2'];new=out['双核v236']
 fields=['submit_to_image_s','image_to_command_s','command_to_terminal_s','submit_to_command_s','total_s']
 def delta(k):return st.mean(x[k]-y[k]for x,y in zip(new,old))
 assert all(a[k]>b[k]for a,b in zip(new,old)for k in ('submit_to_image_s','total_s'))
 dif=delta('total_s');part=delta('submit_to_image_s')
 assert math.isclose(dif,sum(delta(k)for k in fields[:3]))
 lines=['# 空闲无门控对照的导航时间为何增加','',
 f'原联合单核和当前双核均完成 10 次导航。双核的导航中位耗时增加 20.2%。对照相同序号的试次，10 次均比原联合耗时长。按均值分解，每轮多用 {dif:.3f} 秒，提交导航到下游采集新帧之间多用 {part:.3f} 秒，占增加量的 **{100*part/dif:.1f}%**。','',
 '## 从提交导航到任务终态','',
 '使用仿真宿主的单调时钟，按导航提交、实际动作使用的新深度帧采集、物理命令送达、观察到导航终态四个时刻划分。各组均为 10 轮算术平均，单位秒。第四行是前两行之和。','',
 '|阶段|Opt2|原联合|双核 v236|双核减原联合|','|---|---:|---:|---:|---:|']
 for k,label in zip(fields,['提交至新帧采集','新帧采集至物理命令送达','物理命令送达至终态','提交至物理命令送达','导航全程']):
  lines.append('|'+label+'|'+'|'.join(f'{st.mean(x[k]for x in rr):.3f}'for rr in out.values())+f'|{delta(k):+.3f}|')
 lines+=['',
 '第 8 轮两版本相差最大，但在其他 9 轮，双核版从提交至新帧采集和导航全程也均有回退。这段时间包含指令传递、导航准备和图像采集。核验所用的深度帧还未产生，不能把这段延迟归因于后续对这张图像的深度校验。','',
 '## 已到达终点，反馈周期仍超时','',
 '单个反馈周期从预定释放到本次处理结束，目标为 20 毫秒。表中均值为所有已记录的周期用时之和除以实际样本数。末列为读取命令与持久化耗时合计占全部反馈时间的比例。','',
 '|组别|周期样本|超过目标|平均毫秒|最慢毫秒|读取与持久化占比|','|---|---:|---:|---:|---:|---:|']
 for gp,rows in out.items():
  n=sum(x['samples']for x in rows);ts=sum(x['feedback_ms']for x in rows)
  lines.append('|'+('原联合'if gp=='Opt1+Opt2'else gp)+f'|{n}|{sum(x["late"]for x in rows)}|{ts/n:.3f}|{max(x["longest_ms"]for x in rows):.3f}|{100*sum(x["command_io_ms"]+x["store_ms"]for x in rows)/ts:.2f}%|')
 lines+=['',
 '三组实际周期数不同，单次最慢用时下降不足以证明控制实时性改善。按相同负载对照，空闲时和满载时的变化方向相反。原联合为单核，当前版本为双核，软件和处理器配置共同变化，无法单独估计某个内核机制的贡献。','',
 '核对每轮 sensor-series/none-stale/timing.json、gate-window.json、host-command-receipts.jsonl 与 feedback-window.json 的时刻和命令编号。无门控只涉及前端过期帧拦截，导航动作仍由新帧通过内核检查后执行。','',
 f'[30 轮明细]({title}.csv) · [空闲六组对照](视觉-idle-none-10轮正式对照.md) · [满载导航分段](视觉-S4-none-导航分段.md)','']
 table(D/(title+'.csv'),[x for rows in out.values()for x in rows]);once(D/(title+'.md'),chr(10).join(lines))
 print(lines[2]);print([v for v in lines if v.startswith('|双核')])
if __name__=='__main__':main()
