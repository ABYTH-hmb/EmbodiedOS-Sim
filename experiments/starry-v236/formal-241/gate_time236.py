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

def batches(load,n):
 src=read(W/'formal-matrix.json')['formal_cells']
 seen=set();audit=runpy.run_path(str(D/'stale_summary236.py'));out=[]
 for mode in ('user','kernel'):
  cur=read(D/f'视觉-{load}-{mode}-{n if mode=="kernel"else 10}轮逐项核验.json')['rows']
  groups={name:next(x['trials']for x in src if x['group']==name and x['load']==load and x['case']=='过期帧'and x['variant']==mode)for name in ('Opt2','Opt1+Opt2')}
  groups['双核v236']=[read(B/x['directory']/'result.json')for x in cur]
  for group,rr in groups.items():
   for i,r in enumerate(rr,1):
    t=B/r['directory'];g,=read(t/'gate-window.json')
    audit['evidence'](t,r,mode)
    assert g['check_ns']<=g['hold_begin_ns']<=g['hold_end_ns']and g['task']=='LocateObject'and g['hold_confirmed'] and not g['allowed']and g['error_type']=='FrameRejected'
    assert g['injected_ms']==2200 and g['check_ns']-g['depth_validated_ns']>=2200000000 and g['age_lower_ns']>=2200000000
    assert r['execution']not in seen and r['capture']not in seen and r['execution']!=r['capture']
    seen.update([r['execution'],r['capture']])
    assert r['rejects']==int(mode=='kernel') and not r['accepts']and r['held_samples']>0 and r['max_base_mm']==0
    x=(g['hold_begin_ns']-g['check_ns'])/1e6;y=(g['hold_end_ns']-g['hold_begin_ns'])/1e6
    assert math.isclose(x+y,r['hold_ms'])
    out.append(dict(load=load,mode=mode,group=group,round=i,directory=t.name,capture=r['capture'],execution=r['execution'],passed=r['passed'],wait_including_injection_ms=(g['check_ns']-g['depth_validated_ns'])/1e6,check_to_hold_ms=x,hold_to_confirmation_ms=y,response_ms=r['hold_ms'],in_hold_samples=r['held_samples'],kernel_rejects=r['rejects']))
 return out
def main(load):
 stem=f'视觉-{load}-过期帧响应分段';rows=batches(load,10);assert len(rows)==60
 lines=['# 拒绝过期帧后，时间花在了哪里 · '+('满载'if load=='S4'else'空闲'),'',
 '同一批 Exp-C 和 Exp-F3 结果按访客系统单调时钟拆分，三个版本每种门控各 10 轮。2200 毫秒故障注入在帧龄检查之前，排除在保持响应之外。原联合和 Opt2 为单核，当前 v236 为双核。各版本的变化同时包括软件与处理器配置。','',
 '第一段从记录帧龄检查时间到准备调用保持接口，包含拒绝返回、异常处理和可能的调度等待。第二段从调用保持接口前到读取机器人状态并确认持稳。第二段包含通信与状态读取，不能解释为纯制动时间。本实验开始时机器人已静止。','',
 '## 按执行记录拆分','',
 '前三个时间列均为算术平均，未取整数值可相加。最后两列分别给出完整响应的中位数和最大值。单位均为毫秒。','',
 '|门控|组别|检查至开始保持|开始保持至确认|全程均值|全程中位数|最慢一轮|','|---|---|---:|---:|---:|---:|---:|']
 conclusions=[]
 for mode,label in [('user','用户态'),('kernel','内核态')]:
  vals={}
  for group in ['Opt2','Opt1+Opt2','双核v236']:
   rr=[x for x in rows if x['group']==group and x['mode']==mode];assert len(rr)==10
   ms=[x['response_ms']for x in rr]
   vals[group]=[st.mean(x[k]for x in rr)for k in ('check_to_hold_ms','hold_to_confirmation_ms','response_ms')]
   lines.append('|'+label+'|'+('原联合'if group=='Opt1+Opt2'else group)+'|'+'|'.join(f'{z:.3f}'for z in vals[group]+[st.median(ms),max(ms)])+'|')
  a,b,c=[x-y for x,y in zip(vals['Opt1+Opt2'],vals['双核v236'])]
  def delta(y):return ('缩短'if y>0 else '增加')+f' {abs(y):.3f} 毫秒' if y else '持平'
  conclusions.append(f'- {label}对照中，较原联合，双核版平均保持响应{delta(c)}。检查至开始保持{delta(a)}，保持至确认{delta(b)}。')
 lines+=['','## 结果能支持哪些判断','']+conclusions
 nowrows=[x for x in rows if x['group']=='双核v236']
 lines+=['',f'双核版实测 20 轮均拒绝过期定位并确认持稳，{sum(x["passed"]for x in nowrows)} 轮通过全部验收。内核门控产生 10 次内核拒绝，用户态门控产生 0 次内核拒绝。所有轮次的最大底盘位移均为零。内核参与可以由拒绝计数核验，响应变化仍需分段解释。','',
 '原始时刻来自各试次 gate-window.json 的 check_ns、hold_begin_ns 与 hold_end_ns。核对了采集、定位执行号、拒绝原因、持稳样本及帧龄下界。接口含义见仓库内 platform/guest/managed_gate.py，正式响应定义见 scripts/bench/run_formal_vision_stale.py。','',
 f'[60 轮时序]({stem}.csv) · [用户态对照](视觉-{load}-user-10轮正式对照.md) · [内核态对照](视觉-{load}-kernel-10轮正式对照.md)','']
 table(D/(stem+'.csv'),rows);once(D/(stem+'.md'),chr(10).join(lines));print(stem,conclusions)
if __name__=='__main__':
 for load in ('S4','idle'):
  if (D/f'视觉-{load}-kernel-10轮正式对照.md').exists():main(load)
