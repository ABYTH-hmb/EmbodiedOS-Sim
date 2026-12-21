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
 assert n in (24,30)
 shown=[];missing=[];notes=[];mark={}
 for i in range(1,n+1):
  a=read(D/'accepted'/f'wrist-{i:03}.json')
  assert a['slot']==f'wrist-{i:03}' and a['results'][0][:2]==[32,i] and a['released']
  p=D/f'wrist{i:03}-exit-timing.json'
  if not p.exists():
   if a.get('host_exclusivity'):missing.append(i)
   continue
  t=B/a['directory'];q=read(p);rcp=Q/'runs'/(t.name+'.json');guest=read(t/'formal-start.json')['guest_pid']
  assert a['dispatch']==q['dispatch'] and q['roles']['qemu']==guest and q['roles']['runtime']==read(t/'private-runtime.json')['pid']
  assert read(rcp)['runner_pid']==q['roles']['runner']and read(rcp)['pid']==q['roles']['controller']
  assert q['receipt_ns']==rcp.stat().st_mtime_ns
  v=[((t0-q['receipt_ns'])/1e6,x) for t0,x in q['events']]
  assert all(not x['runtime'] or x['runtime'][2]==q['original']['runtime'][2]for ms,x in v)
  z=next((ms for ms,x in v if x['runtime']and x['runtime'][0]),None)
  gone=next((ms for ms,x in v if not x['runtime']),None)
  seen,nextrow=next((ms,x)for ms,x in v if x['receipt'])
  assert gone is not None and (z is None or gone>z)
  ztxt='未采到' if z is None else f'{z:+.3f}'
  mark[i]=bool(nextrow['runtime'])
  rec='补归档' if a.get('host_exclusivity') else '正常归档'
  verdict='通过' if a['results'][0][2]else '失败'
  state='待回收'if nextrow['runtime'] and nextrow['runtime'][0] else '仍在' if nextrow['runtime']else '已消失'
  shown.append(f"| [{i}]({p.name}) | {verdict} | {rec} | {ztxt} | {gone:+.3f} | {seen:+.3f} | {state} |")
 assert mark[24] and not mark[23]
 body=f"""# 满载腕关节前 {n} 轮中的 {len(shown)} 次退出观测

**第 24 轮给出了清理检查可能早于系统回收的直接时序证据。** 物理任务和负载采样都已结束。私有仿真服务进程 240885 已退出，操作系统仍保存它的进程号和退出信息，直到父进程收取。执行器退出后，该进程的父进程号从 240853 变成 240843。回执第一次可见时，仍可读到相同进程号和启动时钟 20671875。此时客机已退出。详见[第 24 轮复核](failure-wrist024/满载腕关节第24轮复核.md)。

| 轮次及原记录 | 严格验收 | 归档 | 首见待回收 | 首见进程消失 | 首见回执 | 首见回执时私有服务状态 |
|---|---|---|---:|---:|---:|---|
"""+'\n'.join(shown)+f"""

时间单位均为毫秒。以回执文件最后修改时间为零点，负值表示更早。约每 10 毫秒轮询一次，表中记录第一次看到某状态的时刻，实际切换可能更早。未采到表示未观察到待回收状态，不能推定该状态持续时间为零。仅在测量完成且场景释放文件出现后记录退出过程。观测轮次并非随机抽样，不用此表估计发生率。

[归档程序](wrist219/engine.py)第 45 行检查私有服务的进程号是否还在进程表中，第 47 行落回执，第 50 行检查之前保存的布尔值。第 24 轮的回执已经落盘时仍看到同一启动时钟的进程，足以解释之前的检查为何中断。第 23 轮在前后两次观测之间消失，无法直接确定检查的瞬间。另有第 {'、'.join(map(str,missing))} 轮清理中断，没有同类快照。所有补归档轮次保留宿主独占存疑标记，并在敏感性分析中对各组同序剔除。

这项检查与四类干扰能否覆盖动作窗口是两次独立判定。第 24 轮第 4 条缓冲样本晚于终态约 78 毫秒，清理时多等待一段时间也不会把它计入动作窗口。后续维护可参考[退出路径复核](腕关节-退出检查中断分析.md)。本轮次未更改任何正式执行或清理逻辑。
"""
 assert all((D/link).exists()for link in __import__('re').findall(r'\]\(([^)]+)\)',body))
 p=D/f'腕关节-前{n}轮私有服务退出观测.md';once(p,body);print(p.name,len(shown),missing)
if __name__=='__main__':main(int(sys.argv[1]))
