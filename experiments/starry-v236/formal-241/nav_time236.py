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
def inspect_one(t,j,load,cohort):
 a=read(t/'motion-identifiers.json');z=read(t/'motion-raw.json')['samples'][0];stream=read(t/'motion-after.json')['streams']
 h,=[json.loads(v)for v in (t/'host-command-receipts.jsonl').read_text().splitlines()]
 plan,=[v for v in stream['accel'] if v['task']=='PlanRoute']
 gate,=[v for v in stream['gate']if v['allowed'] and v['reference']==h['command']]
 assert a['execution_id']==z['execution_id'] and z['ok'] and a['execution_status']=='completed'
 assert a['nav_submit_ns']<=a['wait_begin_ns']<=h['received_ns']<=a['wait_end_ns']
 assert plan['callback_status']=='succeeded' and plan['reaped'] and gate['mode']=='kernel'
 return dict(load=load,round=j,cohort=cohort,directory=t.name,execution=a['execution_id'],
  submit_return_s=(a['wait_begin_ns']-a['nav_submit_ns'])/1e9,
  submit_command_s=(h['received_ns']-a['nav_submit_ns'])/1e9,
  first_move_s=z['ttfm_s'],total_s=z['t_local_s'],
  plan_wait_ms=(plan['callback_start_ns']-plan['submitted_ns'])/1e6,
  plan_run_ms=(plan['callback_end_ns']-plan['callback_start_ns'])/1e6,
  plan_cpu_ms=plan['callback_cpu_ns']/1e6,
  gate_get_ms=(gate['guest_receive_ns']-gate['guest_request_ns'])/1e6,
  gate_write_ms=(gate['buffer_end_ns']-gate['buffer_begin_ns'])/1e6,
  gate_after_write_ms=(gate['depth_validated_ns']-gate['buffer_end_ns'])/1e6,
  gate_to_check_ms=(gate['check_ns']-gate['guest_request_ns'])/1e6)
def main():
 rows=[];out=['# 单段导航首动时序复核','',
 '本版为双核 v236，原联合为单核。两种负载各按轮次对照 10 对正式导航。下表均为中位数，右列统计双核数值更大的配对数。','',
 '提交至回执、提交至收到物理指令使用宿主单调时钟，以进入提交函数的时间为起点。首动从调用提交前的采样基准起算。路径规划、图像门控各用客机内部计时。这些时间窗可能重叠，不能相加或将不同时钟的绝对时间直接相减。','']
 for load,start in [('idle',10),('S4',0)]:
  pair=[]
  for j in range(1,11):
   c=read(D/'accepted'/f'motion-{start+j:03}.json');assert c['verified']and c['released']and c['results'][0][2] and c['kernel']==m['kernel']
   old=inspect_one(B/f'D2-formal-motion-{load}-A-opt12-cycles-r{j}',j,load,'原联合')
   new=inspect_one(B/c['directory'],j,load,'双核v236')
   rows.extend([old,new]);pair.append((old,new))
  out+=['## '+('空闲' if load=='idle' else '满载'),'','|测量段|原联合|双核 v236|双核较慢轮数|','|---|---:|---:|---:|']
  for key,name in zip(list(pair[0][0])[5:],['提交至返回执行号（秒）','提交至宿主收到物理指令（秒）','首动（秒）','到达并返回（秒）','规划回调等待（毫秒）','规划回调执行（毫秒）','规划回调占用处理器（毫秒）','请求图像至收齐（毫秒）','图像写入（毫秒）','写入完成至深度校验结束（毫秒）','请求图像至门控检查（毫秒）']):
   out.append(f'|{name}|{st.median(x[key] for x,y in pair):.3f}|{st.median(y[key] for x,y in pair):.3f}|{sum(y[key]>x[key]for x,y in pair)}/10|')
  out.append('')
 assert len({r['execution']for r in rows})==40
 out+=['## 结论与边界','',
 '空闲时，提交至宿主收到指令的中位时长增加了 3.623 秒，首动中位时长增加了 3.652 秒。10 对试次都在宿主收到物理指令之前出现延迟。提交返回、规划回调和门控检查均变慢。写入完成到深度校验结束增加约 27 毫秒，单靠此项无法解释首动回退。规划等待中位数仍低于 1 毫秒。缺少覆盖整段的跨服务追踪，不能将剩余时间归给某一种机制。','',
 '满载时，收到指令和首动分别提前约 1 秒。规划等待和门控检查中位数均缩短，但规划回调执行中位数变长。这个差异支持按负载单独报告，无法从两版对照分离版本变化与核数变化的贡献。','',
 '数据来自各目录的 motion-identifiers.json、motion-raw.json、host-command-receipts.jsonl 与 motion-after.json。见[逐轮执行号和时间](单段导航首动时序复核.csv)、[空闲正式对照](单段导航-idle-10轮正式对照.md)、[满载正式对照](单段导航-S4-10轮正式对照.md)。','']
 table(D/'单段导航首动时序复核.csv',rows);once(D/'单段导航首动时序复核.md',chr(10).join(out))
 return rows,out
if __name__=='__main__':main()
