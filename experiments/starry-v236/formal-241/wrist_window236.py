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

def windows(n):
 cells=read(W/'formal-matrix.json')['formal_cells'];cases={c['group']:c['trials'][:n] for c in cells if c['case']=='MoveToPosture 连续定位'and c['load']=='S4'and c['group']in ['Opt2','Opt1+Opt2']}
 cases['v236']=read(D/f'腕关节-S4-{n}轮逐项核验.json')['rows']
 for name,rr in cases.items():
  assert len(rr)==n and len(set(r['raw']['debug_id']for r in rr))==n
  for i,r in enumerate(rr,1):
   x=r['raw'];t=B/r['directory'];v=read(t/'measurement.json');u=v['common'];lo,hi=u['step_ns']
   assert v['original']==x and v['passed']==r['passed'] and x['round']==i and x['requested_offset_rad']==(.03 if i%2 else -.03)and x['physical_success']
   b=[json.loads(l)for l in(t/'background-buffer/samples.jsonl').read_text().splitlines()]
   times=[(s['host_received_ns']-lo)/1e6 for s in b if s['host_received_ns']>=lo];span=(hi-lo)/1e6
   assert len(times)>=4 and len([t for t in times if t<=span])==u['samples']['buffer']
   yield dict(group=name,round=i,directory=t.name,execution=x['debug_id'],passed=r['passed'],elapsed_s=x['elapsed_s'],error_rad=x['endpoint_absolute_error_rad'],window_ms=span,buffer_count=u['samples']['buffer'],first_ms=times[0],fourth_ms=times[3],margin_ms=span-times[3],common=u['verified'],issue=','.join(k for k,vv in v['checks'].items()if not vv))

def main(n):
 rr=list(windows(n))
 assert len(rr)==3*n
 assert len({r['execution'] for r in rr})==len(rr)
 out=D/f'腕关节-前{n}轮缓冲窗口'
 md=[f'# 满载腕关节前 {n} 轮同序对照','',
 '按正式轮次顺序对齐，包含严格失败。各组物理均到位。动作耗时按原始 elapsed_s 统计，第四条上报相对于提交的时间以宿主单调时钟计算。余量为终态时刻减第四条上报时刻，负值表示这条样本已越过动作窗口。表中连续量均为中位数。','',
 '|版本|严格通过|动作耗时（秒）|第四条上报（毫秒）|余量（毫秒）|动作窗口不足4条（轮）|满足4条但负载失败（轮）|',
 '|---|---:|---:|---:|---:|---:|---:|']
 data={}
 for name in ('Opt2','Opt1+Opt2','v236'):
  rows=[r for r in rr if r['group']==name];med=lambda k:st.median(r[k]for r in rows)
  data[name]=rows
  md.append(f"|{name}|{sum(r['passed'] for r in rows)}/{n}|{med('elapsed_s'):.3f}|{med('fourth_ms'):.3f}|{med('margin_ms'):.3f}|{sum(r['margin_ms']<0 for r in rows)}|{sum(r['margin_ms']>=0 and not r['common'] for r in rows)}|")
 md+=['','同一轮次的配对差值以下均用当前双核 v236 减历史单核。']
 for name in ('Opt2','Opt1+Opt2'):
  pairs=list(zip(data['v236'],data[name]))
  def diff(k):return [a[k]-b[k]for a,b in pairs]
  md+=['',f"相对 {name}，动作窗口有 {sum(d<0 for d in diff('window_ms'))}/{n} 轮更短，配对差中位数 {st.median(diff('window_ms')):+.3f} 毫秒。第四条上报有 {sum(d<0 for d in diff('fourth_ms'))}/{n} 轮更早，配对差中位数 {st.median(diff('fourth_ms')):+.3f} 毫秒。"]
 md+=['','实际时序可用于区分动作窗口缩短与缓冲上报变慢。四条样本只是负载初筛条件，通过初筛后还要检查各路共同窗口和负载增长。核数、版本和运行时段均有差异，不能据此单独归因给某一处内核改动。','',f'[逐轮记录及执行号]({out.name}.csv)。历史数据取 formal-matrix.json，当前组取正式回执复核结果。用每轮的 measurement.json 和 background-buffer/samples.jsonl 核对。']
 table(out.with_suffix('.csv'),rr);once(out.with_suffix('.md'),'\n'.join(md)+'\n');print('\n'.join(md[6:14]))
if __name__=='__main__':main(int(sys.argv[1]))
