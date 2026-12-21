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

host=['begin_to_image','image_to_serve','serve_to_terminal']
guest=['capture_to_serve','request_to_receive','receive_to_publish','publish','clock','to_commit','commit','commit_to_buffer','buffer','validate','gate']
sub=['after_commit','snapshot_request','snapshot_read','snapshot_decode','model','verify']
def collect():
 cells=read(W/'formal-matrix.json')['formal_cells'];out=[];seen=set()
 for load in ['idle','S4']:
  groups={g:next(x['trials']for x in cells if x['case']=='取帧与定位' and x['load']==load and x['group']==g)for g in ['Opt2','Opt1+Opt2']}
  groups['双核v236']=read(D/f'视觉-{load}-standard-10轮逐项核验.json')['rows']
  for group,rr in groups.items():
   for i,x in enumerate(rr,1):
    t=B/x['directory'];h=read(t/'kernel-fresh/timing.json');g,=read(t/'gate-window.json');z,=read(t/'vision-cost-window.json')
    assert x['execution']==g['invocation']==h['invocation']and x['capture']==g['capture_invocation']==z['invocation']
    assert not seen.intersection([x['capture'],x['execution']]);seen.update([x['execution'],x['capture']])
    assert g['mode']=='kernel' and g['sha256']==g['published_sha256']and z['journal']['mode']=='wal' and z['journal']['synchronous']==2
    a=[h['capture_begin_ns'],g['host_capture_ns'],g['host_serve_ns'],h['end_ns']]
    b=[g['capture_earliest_ns'],g['guest_request_ns'],g['guest_receive_ns'],z['publish_begin'],z['publish_end'],z['clock_end'],z['commit_begin'],z['commit_end'],g['buffer_begin_ns'],g['buffer_end_ns'],g['depth_validated_ns'],g['check_ns']]
    assert sorted(a)==a and sorted(b)==b,(group,load,i,[round((d-c)/1e6,3)for c,d in zip(b,b[1:])])
    assert b[1]-b[0]==a[2]-a[1] and math.isclose((a[-1]-a[0])/1e6,x['elapsed_ms'])and math.isclose((b[-1]-b[0])/1e6,x['age_ms'])
    r=dict(load=load,group=group,round=i,directory=t.name,capture=x['capture'],execution=x['execution'],passed=x['passed'],status=x['status'],total=x['elapsed_ms'],age=x['age_ms'],age_lower=x['age_lower_ms'])
    for keys,stamps in ((host,a),(guest,b)):
     r.update({key:(end-start)/1e6 for key,start,end in zip(keys,stamps,stamps[1:])})
    r['publication_cpu']=(z['cpu_end']-z['cpu_begin'])/1e6;r['buffer_cpu']=g['buffer_cpu_ns']/1e6
    sn=g['snapshot_cost']
    w=[z['commit_end'],sn['snapshot_begin'],sn['request_begin'],sn['snapshot_received'],sn['snapshot_decoded'],sn['snapshot_end'],g['buffer_begin_ns']]
    assert sorted(w)==w and g['snapshot_cost']['dispatch']['invocation']==x['execution']
    r.update({key:(end-start)/1e6 for key,start,end in zip(sub,w,w[1:])})
    assert math.isclose(sum(r[k]for k in sub),r['commit_to_buffer'])
    out.append(r)
 assert len(out)==60
 return out
def means(rows,load,k):
 return [st.mean(r[k]for r in rows if r['group']==g and r['load']==load)for g in ['Opt2','Opt1+Opt2','双核v236']]
def main():
 rows=collect()
 title='视觉-新鲜帧空闲与满载时序复核'
 lines=['# 为什么空闲时变慢，满载时变快','',
 '双核版空闲和满载均完成 10 次同帧定位。与原联合版相比，定位耗时中位数空闲增加 28.0%，满载减少 21.6%。两种负载下差异最大的主机端区间都是深度图像发出到定位终态。','',
 '每个负载下取 Opt2、原联合单核、双核 v236 各 10 轮。所有 60 轮均保留。满载 Opt2 中 4 轮定位失败，原联合和双核分别有 2 轮及 3 轮定位成功但负载验收失败。同一行的计时终点为该轮终态，包含拒绝。','',
 '## 宿主机上的定位全程','',
 '从开始采集到定位终态，使用宿主机同一个单调时钟。下表使用各 10 轮的算术平均以便加总，单位均为毫秒。差值为双核减去原联合，正值表示耗时增加。中位数另见原对照表。','']
 def render(keys,labels):
  lines.extend(['|阶段|空闲 Opt2|空闲原联合|空闲双核|空闲差值|满载 Opt2|满载原联合|满载双核|满载差值|','|---|---:|---:|---:|---:|---:|---:|---:|---:|'])
  for key,label in zip(keys,labels):
   v=[]
   for load in ('idle','S4'):
    m=means(rows,load,key);v.extend(m+[m[-1]-m[-2]])
   lines.append('|'+label+'|'+'|'.join(f'{x:.3f}'for x in v)+'|')
  lines.append('')
 render(host+['total'],['开始采集至深度帧产生','深度帧产生至宿主发送','宿主发送至定位终态','定位全程'])
 lines+=['空闲每轮平均增加 486.365 毫秒，其中宿主发图后增加 360.835 毫秒。满载每轮平均减少 662.043 毫秒，其中发图后减少 326.441 毫秒。发图后包含图像接收、定位执行和终态回传。','',
 '## 帧龄上界由哪些时间组成','',
 '从客体系统推定的最早采集时间，到内核记录的帧龄检查时刻。由时间区间计算保守上界，不能把上界视为精确帧龄。这里采用 StarryOS 内单调时钟，首段等于宿主端从采集到发送的时长。下表和宿主表覆盖的时间有重叠，不能相加。','']
 render(guest+['age'],['最早采集估计至发起请求','请求至接收','接收至发布开始','发布图像','发布结束至时钟记录结束','提交前间隔','提交','提交结束至缓冲读取开始','缓冲读取','计算摘要并验证深度','深度验证结束至门控检查','帧龄上界'])
 lines+=['- 空闲时帧龄上界均值增加 189.111 毫秒。摘要及深度验证增加 90.873 毫秒，发布图像增加 59.116 毫秒，发布结束至时钟记录结束增加 56.496 毫秒。第 9、10 轮的深度验证段均超过 260 毫秒。缓冲读取反而缩短 7.209 毫秒。','- 满载时帧龄上界均值减少 224.120 毫秒。较大的缩短出现在提交结束至缓冲读取开始，以及宿主图像采集至发送。图像发布和深度验证仍分别增加 39.157 和 38.175 毫秒。','',
 '## 提交结束至缓冲读取的细分','',
 '以下六段合计为上表的“提交结束至缓冲读取开始”。','']
 render(sub,['提交结束至场景快照开始','准备快照请求','请求至快照接收','快照解码','构造场景模型','核验图像及读取前准备'])
 lines+=['满载时，提交结束至场景快照开始缩短 127.247 毫秒，快照请求至接收缩短 90.927 毫秒。空闲时前者也缩短，但核验图像及读取前准备增加 38.842 毫秒。','',
 '## 解释范围','',
 '记录使用 kernel-fresh/timing.json、gate-window.json 与 vision-cost-window.json。逐轮核对采集、定位和场景快照的执行编号，以及帧摘要、数据库预写日志模式和同步级别。按原时刻相减，逐轮核验分段之和与正式记录一致。','',
 '两档各预映射 2600 页，说明内核确实参与。观测到的时长还包括线程等待和调度，无法单独归因于预映射、增加一个虚拟处理器或某次内核调用。S4 表示处理器、缓冲、规划、网页四类干扰同时施加。','',
 f'[60 轮时序与执行号]({title}.csv) · [空闲六组对照](视觉-idle-standard-10轮正式对照.md) · [满载六组对照](视觉-S4-standard-10轮正式对照.md)','']
 table(D/(title+'.csv'),rows);once(D/(title+'.md'),chr(10).join(lines));print(lines[2])
if __name__=='__main__':main()
