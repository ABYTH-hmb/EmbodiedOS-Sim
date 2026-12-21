"""Loaded-stop timing diagnostics. Common-clock intervals only."""
from pathlib import Path
import json,math,statistics
def detail(u,tested):
 if len(tested)<5:return []
 B=u['B'];read=u['read'];sha=u['sha']
 lines=['','## 逐段定位携物急停的延迟','','下表单位为毫秒。宿主从发出停止请求开始计时，入口指 MuJoCo 仿真器开始处理制动请求，生效指物理线程实际执行停止。回执指请求方收到响应。表内使用同一台宿主的时钟。','',
 '|正式轮次|请求至回执|请求至仿真器入口|仿真器入口至生效|请求至生效|首次观察到保持|生效前采样帧数|','|---|---:|---:|---:|---:|---:|---:|']
 guest=[];samples=[];hosts=[]
 for n,row in enumerate(tested,1):
  d=B/row['directory'];box=d/'loaded-stop';rsp=read(box/'stop-response.json');start=rsp['request_ns']
  parts={i['Part']:i for i in read(d/'guest-stop-timing.json')}
  a=parts['server']['At'];b=parts['pilot']['At'];c=parts['mujoco']['At']
  host,=[json.loads(x)for x in (d/'host-stop-timing.jsonl').read_text().splitlines()if x.strip()and json.loads(x)['Part']=='stop_command']
  assert host['ID']==parts['mujoco']['ID']and rsp['execution']==row['execution']==parts['server']['ID']
  h=host['At'];entry=(h['entry']-start)/1e6;effect=(h['effect']-start)/1e6
  assert abs(effect-row['effect_ms'])<1e-5 and entry<=effect
  trail=[json.loads(x)for x in (box/'carry.jsonl').read_text().splitlines()if x.strip()]
  frames=[v for v in trail if start<=v['t_ns']<h['effect']]
  hold=next((v['t_ns']-start)/1e6 for v in trail if v['in_hold']and v['t_ns']>=start)
  lines.append('|%d|%.3f|%.3f|%.3f|%.3f|%.3f|%d|'%(n,row['ack_ms'],entry,effect-entry,effect,hold,len(frames)))
  hosts.append((entry,effect-entry,effect,hold))
  samples.append(frames)
  guest.append([(y-x)/1e6 for y,x in [(a['projectAuthorized'],a['httpEnter']),(a['snapshotQueried'],a['snapshotGot']),(a['dbWriteEnd'],a['dbWriteBegin']),(a['wireWritten'],a['httpEnter']),(b['entry'],a['wireWritten']),(c['post'],a['httpEnter'])]])
 lines+=['','下面各段来自 StarryOS 客机内同一时钟。服务入口至发出消息已包含定位与授权、读取快照和更新数据库。最后一列覆盖前面的区间，不重复加总。客机和宿主未共用同一个时间原点。','',
 '|正式轮次|定位与授权|读取快照中的查询|更新数据库|服务入口至发出消息|发出至执行代理收到|服务入口至调用仿真接口|','|---|---:|---:|---:|---:|---:|---:|']
 for n,v in enumerate(guest,1):lines.append('|%d|%.3f|%.3f|%.3f|%.3f|%.3f|%.3f|'%tuple([n]+v))
 f=tested[4];h=hosts[4];g=guest[4];v=samples[4]
 assert f['execution']=='rex-83b9d358-bfbe-4ee1-8687-11a062d3f7ee' and not f['accepted134'] and f['stop_mm']>5
 assert len(v)>1 and all(t['left_contact']and t['right_contact']and not t['in_hold']for t in v)
 dist=math.dist(v[0]['base_pos'][:2],v[-1]['base_pos'][:2])*1000
 lines+=['','### 第 5 轮超限发生在哪里','',
 f"距离 {f['stop_mm']:.6f} 毫米，超过 5 毫米上限 {f['stop_mm']-5:.6f} 毫米。发出请求后，制动命令用 {h[0]:.3f} 毫秒才到达仿真器，占生效总延迟的 {100*h[0]/h[2]:.2f}%。进入仿真器后只用了 {h[1]:.3f} 毫秒就生效。前四轮到达仿真器最慢为 {max(x[0]for x in hosts[:4]):.3f} 毫秒。",'',
 f"客机内服务入口至调用仿真接口耗时 {g[5]:.3f} 毫秒。其中服务入口至发出消息 {g[3]:.3f} 毫秒，前四轮该段最大 {max(x[3]for x in guest[:4]):.3f} 毫秒。定位和权限检查、快照查询、写入以及发出后的传递均明显变慢。只有分段时间，没有足够证据把全部耗时归因于数据库、网络或线程抢占。",'',
 f"从请求到生效之间记录 {len(v)} 帧，首末观测之间底盘移动 {dist:.3f} 毫米。该区间略短于从请求至静止的判定区间。整个搬运阶段 {f['both']}/{f['carry_n']} 帧同时保持两侧接触，保持峰值 {f['peak_after_hold_mm']:.6f} 毫米，终态为停止。以请求至静止距离不达标记入本版正式分母。",'',
 '本次只修复了失败记录无法归档接续的问题。正式组按原版本运行，逐个核验停止状态和现场释放后接下一轮。后续改版应记录服务入口之前的接收时间、各查询的线程运行时间与等待时间，独立复测，保持所有权限、物理和安全限制。']
 return lines
