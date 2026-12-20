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

D=C/'formal-241';rows=[];data=[]
def lines(f):return [json.loads(l)for l in f.read_text().splitlines() if l.strip()]
for file in sorted((D/'accepted').glob('stop-loaded-*.json')):
 q=read(file);t=B/q['directory'];e=t/'loaded-stop';r=read(t/'measurement.json');n=r['group_round']
 assert q['verified'] and q['released'] and q['formal'] and r['formal']
 tr=read(t/'guest-stop-timing.json');acts=lines(e/'ability-invocations.jsonl')
 obs=[o for o in read(e/'load-evidence.json')['observations']if o['task']=='VerifyToolLoad']
 traces=[u for u in tr if u['Part']=='mujoco']
 st=[u for u in lines(t/'host-stop-timing.jsonl')if u['Part']=='stop_command']
 issued=read(e/'stop-response.json')['request_ns']if r['injected']else None
 got=lines(t/'host-command-receipts.jsonl');stage=[]
 for u in st:
  v,=[y for y in acts if y['event']=='action.started'and (y.get('invocation_id')or '')+':command'==u['ID']]
  h,=[y for y in got if y['command']==u['ID']]
  guest,=[y for y in traces if y['ID']==u['ID']]
  assert v['execution'] in r['executions'] and h['generation']==r['generation'] and h['scene']==read(t/'formal-start.json')['scene']
  phase=r['executions'].index(v['execution'])+1;stage.append(phase)
  data.append(dict(n=n,step=phase,task=v['ability_task'],action=v['sequence'],execution=v['execution'],command=u['ID'],entry_from_stop_ms=(u['At']['entry']-issued)/1e6 if issued else None,guest_bound='bound' in guest['At'],host_validated='validated'in u['At'],generation=u['generation'],receipt_generation=h['generation'],formal_pass=q['results'][0][2]))
 rows.append(dict(n=n,first_ms=obs[0]['confirmed_ms'],second_ms=obs[1]['confirmed_ms'],first_ok=obs[0]['stable_at_end'],first_reasons=obs[0]['rejection_reasons'],prestop=stage.count(2),carry_stop=stage.count(3),triggered=r['injected'],atomic=r['atomic_verified'],passed=q['results'][0][2],over=r['counts']['jobs_over_budget']))
n=len(rows);savecsv(D/f'停止命令归属-{n}.csv',data);savecsv(D/f'抓取复核-{n}.csv',rows)
doc=['# 抓取复核与停止命令的关联','',f"前 {n} 轮。按每条命令的调用号关联动作开始记录和执行号，再与宿主接收记录、客机计时及场景代次核对。表中毫秒数是负载检查确认的连续稳定时长，0 表示没有形成有效窗口。按原判定保留全部失败。",'',
'|轮|首次稳定毫秒|第二次稳定毫秒|抓取阶段停止数|携物导航停止数|是否注入|严格通过|','|---|---:|---:|---:|---:|---|---|']
for x in rows:
 doc.append('|%d|%d|%d|%d|%d|%s|%s|'%(x['n'],x['first_ms'],x['second_ms'],x['prestop'],x['carry_stop'],'是'if x['triggered']else'否','是'if x['passed']else'否'))
doc+=['','原子停止检查要求整个试次的客机和宿主各只有一条匹配的停止记录，还要核对命令与场景绑定。第 4 轮未进入携物导航，不能把抓取调整时的停止当作急停。第 7 和第 9 轮各有两条记录，第一条属于抓取调整，第二条属于携物导航。后者都通过了宿主的场景与代次校验。两轮均保留严格失败。','']
for r in data:
 if r['step']==2 and r['entry_from_stop_ms'] is not None:doc.append(f"- 第 {r['n']} 轮抓取调整的停止记录比急停请求早 {-r['entry_from_stop_ms']/1000:.3f} 秒，动作序号 {r['action']}。")
bad=[x for x in rows if not x['first_ok']];good=[x for x in rows if x['first_ok']]
doc+=['',f"首次负载检查未稳定的 {len(bad)} 轮中，{sum(x['prestop']>0 for x in bad)} 轮出现抓取阶段停止。首次稳定的 {len(good)} 轮中，{sum(x['prestop']>0 for x in good)} 轮出现抓取阶段停止。此关联不能确定接触不稳的底层原因。后续独立验证可在保留全程计数的同时按执行号报告正式急停是否只发一次；本批不更改计分。".replace('；','，'),'',f'[按命令查执行号](停止命令归属-{n}.csv) · [按轮查负载](抓取复核-{n}.csv)']
(D/f'抓取与停止-{n}.md').write_text('\n'.join(doc)+'\n')
print('\n'.join(doc[-6:]))
