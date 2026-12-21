"""Use the original physical displacement criterion. Keep the official timing value separately."""
from pathlib import Path
import math,statistics,json,hashlib,runpy,os
R=Path(__file__).resolve().parent.relative_to(Path.cwd());P=R.parent;W=P.parent;B=W.parent;DOC=Path('docs')
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def displacement(a,b):
 return math.hypot(b['base_pos'][0]-a['base_pos'][0],b['base_pos'][1]-a['base_pos'][1])>.001 or abs((b['base_yaw']-a['base_yaw']+math.pi)%(2*math.pi)-math.pi)>.005 or any(abs(b['joints'].get(k,0.)-v)>.005 for k,v in a['joints'].items())
def sample(name,i,t):
 if not (t/'design-formal.json').exists() or not read(t/'design-formal.json')['passed']:return
 f=t/'box-01/transport/round-01';approval=f/'s3-approved.json';traj=f/'s3-trajectory.jsonl'
 if not approval.exists() or not traj.exists():return
 event=read(approval);t0=event['monotonic_ns']
 v=read(f/'result.json')['s3_live_ai'];assert event['workflow']==v['workflow_id']
 with traj.open()as h:
  a=json.loads(next(h))
  for line in h:
   b=json.loads(line)
   if displacement(a,b):break
  else:raise ValueError('no movement')
 assert b['t_ns']>=t0
 delay=(b['t_ns']-t0)/1e9;total=v['ttfm_s'];plan=v['ttfp_s']
 assert 0<delay<=total and abs((b['t_ns']-read(f/'s3-submitted.json')['monotonic_ns'])/1e9-total)<3
 return dict(group=name,n=i,plan=plan,total=total,after_approval=delay,proposal_to_approval=total-plan-delay,workflow=event['workflow'],first_frame=b['t_ns'],approval=t0,trajectory_sha=sha(traj),approval_sha=sha(approval))
def report():
 state=read(P/'state.json')
 items=[(r['group'],r['pair'],B/r['directory'])for r in read(W/'design-native-idle-series-order.json')['runs']if r['mode']=='single']
 for key,name in [('language172','v172c'),('language191','v191a'),('language192','v192a'),('language193','v193a')]:
  items.extend((name,r['index'],B/r['directory'])for r in state.get(key,{}).get('records',[])if r['passed'])
 rows=[x for x in (sample(g,i,t)for g,i,t in items) if x]
 cols=['plan','proposal_to_approval','after_approval','total']
 lines=['# 自然语言提交到首动的分段复核','','原单箱报表的首动从提交指令起算。另按设计稿从审批接口返回、记录到工作流编号的时刻起算。两者终点均为原轨迹里第一次底盘平移超过 1 毫米、偏航或任一关节转角超过 5 毫弧度的采样。沿用原采样率。','',
 '仅汇总能核对审批回执、工作流编号与单调时钟轨迹的成功轮。其他历史组如无相同回执则不估填。每列独立取中位数，分段中位数之和可能与总中位数不同。','',
 '|组别|样本|首方案 秒|首方案至批准回执 秒|批准后至首动 秒|提交至首动 秒|','|---|---|---|---|---|---|']
 for name in dict.fromkeys(x['group'] for x in rows):
  sub=[x for x in rows if x['group']==name];vals=[statistics.median(x[k]for x in sub)for k in cols]
  lines.append('|'+name+'|'+str(len(sub))+'|'+'|'.join(f'{q:.4f}'for q in vals)+'|')
  print(name,len(sub),[round(a,4)for a in vals])
 lines+=['','## 逐轮审批后首动','','|组别|序号|首方案 秒|首方案至批准回执 秒|批准后至首动 秒|提交至首动 秒|','|---|---|---|---|---|---|']
 for x in rows:lines.append('|'+x['group']+'|'+str(x['n'])+'|'+'|'.join(f'{x[k]:.4f}'for k in cols)+'|')
 for suffix,raw in [('.md',chr(10).join(lines)+chr(10)),('.json',json.dumps(rows,ensure_ascii=False,indent=2))]:
  dst=DOC/('StarryOS_批准后首动复核_v191'+suffix);tmp=dst.with_suffix('.'+str(os.getpid())+'.writing');tmp.write_text(raw);tmp.replace(dst)
 return rows
if __name__=='__main__':report()
