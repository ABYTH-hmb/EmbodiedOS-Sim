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


def main(n):
 path=D/f'空闲能力-前{n}目录传感器与规划原始计数.csv'
 rows=csvr(path)
 pairs=D/f'空闲能力-前{n}目录跨调用图像来源.csv'
 cross=csvr(pairs)
 assert len(rows)==2*len(set((r['case'],r['ordinal']) for r in rows))
 assert len({r['execution'] for r in rows})==len(rows)
 lines=[f'# 空闲能力前 {n} 个目录的传感器与路线规划复核','',
 '只计已归档的正式调用，与原联合版相同能力、同轮号配对。当前版 2 个虚拟处理器，原联合版 1 个，内存均为 4096 MiB（兆二进制字节），求解预算均为 3 秒。核数、版本及运行时段不同，比较结果不能隔离单个机制的因果贡献。','',
 '## 执行耗时','',
 '取各组调用返回的执行时间中位数，毫秒越低越好。差值为双核减原联合。最后一列是同轮配对后双核较快的次数，不表示统计显著性。','',
 '| 能力 | 每组次数 | 原联合（毫秒） | 双核（毫秒） | 差值（毫秒） | 双核更快 |',
 '|---|---:|---:|---:|---:|---:|']
 med=lambda a,k:st.median(float(x[k])for x in a)
 su=lambda a,k:sum(int(x[k])for x in a)
 def subset(kind,arm):return sorted([r for r in rows if r['arm']==arm and r['case']==kind],key=lambda x:int(x['ordinal']))
 sched=[]
 for c,label in [('GetRobotState','读取机器人状态'),('CaptureRGBD','采集彩色和深度图'),('LocateObject','定位目标'),('PlanRoute','规划路线')]:
  u=subset(c,'原联合');v=subset(c,'v236')
  assert u and [x['ordinal']for x in u]==[x['ordinal']for x in v]
  a=med(u,'elapsed_ms');b=med(v,'elapsed_ms');win=sum(float(y['elapsed_ms'])<float(x['elapsed_ms'])for x,y in zip(u,v))
  lines.append(f'| {label} | {len(u)} | {a:.3f} | {b:.3f} | {b-a:+.3f} | {win}/{len(u)} |')
  if c in ('CaptureRGBD','LocateObject'):
   for g,x in [('原联合',u),('双核',v)]:
    for item in x:
     j,=read(item['native_path'])['receipts']['scheduler']
     assert (j['low_ns'],j['high_ns'],j['period_ns'])==(2000000,3000000,33000000)
    sched.append(f"| {label} | {g} | {med(x,'scheduler_cpu_ms'):.3f} | {su(x,'scheduler_exhausted')} | {su(x,'buffer_imported_objects')} |")
 curr=[r for r in rows if r['arm']=='v236'];frames=su(curr,'trajectory_samples');maxmm=max(float(x['base_mm'])for x in curr)
 lines+=['',f"当前组 {len(curr)} 次调用全部成功，共 {frames} 帧轨迹，底盘最大位移 {maxmm:.4f} 毫米。未发出主机运动命令。这些调用不涉及抓取、释放和落点。",'',
 '## 调度与图像缓冲','',
 '两版均按 33 毫秒周期记录 2 毫秒低档、3 毫秒高档预算。处理器用时取调度登记到注销的线程处理器时间差中位数。耗尽次数统计各次调度记录中预算耗尽计数增量之和，一个调用可跨多个周期。缓冲导入计数是导入对象数。','',
 '| 能力 | 版本 | 处理器用时（毫秒） | 预算耗尽次数 | 导入对象数 |','|---|---|---:|---:|---:|',*sched,'',
 f"双核路线规划触发 {su(curr,'smp_ai_moved')} 次加速线程迁移，恢复 {su(curr,'smp_ai_restored')} 次。传感器任务有 {su(curr,'smp_sensor_eligible')} 次满足分核条件，其中 {su(curr,'smp_sensor_already')} 次已在目标核，迁移 {su(curr,'smp_sensor_relocated')} 次，恢复 {su(curr,'smp_sensor_restored')} 次。预映射页数增加 {su(curr,'sc_pf_pages')} 页，写缺页增加 {su(curr,'sc_pf_writes')} 次。原联合缺少上述双核专属计数，不能按零计算。调用窗口存在预算耗尽与时间回退时，不能仅从计数推算等待时长。",'',
 '## 图像来源与门控','']
 for g,label in [('原联合','原联合'),('v236','双核')]:
  a=subset('LocateObject',g);v=[r for r in cross if r['arm']==g];assert len(a)==len(v)
  matches=lambda k:sum(r[k]=='True' for r in v)
  lines.append(f"- {label}在 {len(a)} 次定位中均由内核校验深度图并释放缓冲。帧龄上界中位数为 {med(a,'gate_ms'):.3f} 毫秒。对照同轮的独立采集调用，深度内容摘要相同 {matches('same_content')} 次、序号相同 {matches('same_sequence')} 次、宿主采集时间相同 {matches('same_host_time')} 次。")
 lines+=['','定位核验采用该调用自己的深度图、场景、代次、位置修订号及缓冲句柄。独立能力的先后顺序可能不同，静态场景下内容相同无法证明两个调用共用了同一次曝光。这里不据此判断其他实验的同帧校验是否成立。','',
 f'[原始计数、执行号与证据摘要]({path.name}) · [逐次深度图对照]({pairs.name}) · [全部能力同序清单](空闲能力-前{n}目录逐项复核.csv)']
 dest=D/f'空闲能力-前{n}目录传感器与规划复核.md'
 once(dest,'\n'.join(lines)+'\n')
 print(dest.name);print('\n'.join(lines[10:15]+sched+lines[-9:-4]))
if __name__=='__main__':main(int(sys.argv[1]))
