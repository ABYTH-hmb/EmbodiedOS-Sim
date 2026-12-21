from pathlib import Path
import runpy,os,hashlib,datetime as dt,collections,json
R=Path(__file__).resolve().parent
m=runpy.run_path(str(R/'relay.py'));z=m['load']();P=m['P'];W=m['W'];read=m['read'];st=read(P/'state.json')
hist=P/'baseline-ed50f4d';matrix=read(W/'formal-matrix.json');hs=[c for c in matrix['formal_cells'] if c['group']=='Opt1+Opt2']
groups=collections.defaultdict(list);counts=collections.defaultdict(list);records=[];seen=set()
def add(i,j,passed):
 assert (i,j) not in seen and 1<=j<=hs[i]['target']
 seen.add((i,j));counts[i].append(passed)
for i,k,skip,proof in [(24,'core132a',2,'review_sha256'),(33,'stop133',1,'accepted133'),(34,'loaded134',1,'accepted134')]:
 v=st.get(k,{})
 for j,r in enumerate(v.get('records',[])[skip:],1):
  assert r['formal'] and r['group_round']==j
  if not r.get(proof):
   if r.get('passed') is not False:continue
   if k=='stop133':runpy.run_path(str(R/'failed_stop.py'))['failure'](j,r,st['core132a'])
   elif k=='loaded134':
    if not (R/'loaded142'/('loss-%02d.json'%j)).exists():continue
    assert runpy.run_path(str(R/'record_loaded142.py'))['closed'](j,r)
   else:continue
  add(i,j,bool(r['passed']));records.append((i,r))
for r in m['tickets'](z).values():
 for i,j,p in r['results']:add(i,j,p)
now=dt.datetime.now().astimezone()
status=read(R/'status.json') if (R/'status.json').exists() else {}
def v(x):return '—'if x is None else ('%.3f'%x if isinstance(x,(float,int))else str(x))
def fmt(idx):
 a=[x for i in idx for x in counts[i]];total=sum(hs[i]['target']for i in idx)
 return ('%s/%s（已审 %s/%s）'%(sum(a),len(a),len(a),total)) if a else '待测'
def out(p,text):
 f=p.with_name('.'+p.name+'.'+str(os.getpid()));f.write_text(text);os.replace(f,p)
historic=next(hist.glob('D2_*.md')).read_text().splitlines()[40:68]
index=[list(range(7)),[7],[8],[9],[10],[11],[12],[13],[14],[15],list(range(16,23)),[23],[24],[25],[26],[27],[28],[29],[30],[31],[32],[33],[34],[36],[35],[37]]
assert len(historic)==len(index)+2
lines=['# StarryOS 联合优化组正式复验与原五组对照','',f'更新于 {now:%Y-%m-%d %H:%M:%S %z}。截止目标为北京时间 12 月 20 日零时。','',
 f'已审核 {len(seen)}/705 条，其中通过 {sum(sum(c)for c in counts.values())} 条，失败 {sum(len(c)-sum(c)for c in counts.values())} 条。已收齐 {sum(len(counts[i])==h["target"]for i,h in enumerate(hs))}/38 个工况。资格试验单列，共享客机的能力调用分别计数。不同单位不汇总为成功率。','',
 'Opt1 表示关键线程调度与周期计账，Opt2 表示图像缓冲、能力任务排队、加速仲裁与视觉新鲜度门控。S4 表示四类干扰同时运行。Linux 是参考组。复验按原有物理和安全口径，1 个虚拟处理器、4096 MiB 内存，3 秒求解预算。','',
 '## 五组原始结果与复验进度','', '原五组取自 ed50f4d 封存汇总。最右栏为本次通过数与已审核数。过期帧按对应对照的流程判定。并发栏各组均按请求数对照，新版另列三路同时按期的轮数。断线以实际注入数另核算。分母不同的行暂不计算差值或名次。待测不计为零。','',
 historic[0]+'新版联合组|',historic[1]+'---|']
for row,ix in zip(historic[2:],index):
 tail=fmt(ix)
 if ix[0] in (14,30) and counts[ix[0]]:
  specD,=[p for p in m['tickets'](z).values()if p['stage']=='parallel']
  loadD=read(m['B']/specD['directory']/specD['proof'])['loads'][{14:'idle',30:'s4'}[ix[0]]]
  reqD=[r for y in loadD['rounds']for r in y['requests']]
  assert len(reqD)==90 and sum(not q['deadline_miss'] for q in reqD)==loadD['hits'] and sum(counts[ix[0]])==loadD['good']
  tail='%s/%s 请求，%s/%s 轮'%(loadD['hits'],len(reqD),loadD['good'],len(loadD['rounds']))
 lines.append(row+tail+'|')
lines+=['','## 逐工况复验','','|编号|任务|负载|方式|已审|通过|失败|待审或缺测|范围|','|---:|---|---|---|---:|---:|---:|---:|---|']
for x in sorted(z['cells'],key=lambda x:x['index']):
 i=x['index'];u=counts[i];stage=x['stage'];h=z['stages'][stage]
 state='已收齐'if len(u)==x['target']else ('已接入'if h['entry']or (R/'ready'/(stage+'.json')).exists()else '待核验入口')
 lines.append(f"|{i}|{x['experiment']} · {x['case']}|{x['load']}|{x['variant']}|{len(u)}|{sum(u)}|{len(u)-sum(u)}|{x['target']-len(u)}|{state}|")
lines+=['','## 已核验的固定搬运与急停','','急停按请求至静止距离和保持阶段最大偏移分别核验，均须严格小于 5 毫米。整箱用时与启动、归档时间分开。','',
 '|工况|轮|通过|整箱秒|落点毫米|制动毫米|保持峰值毫米|记录目录|','|---|---:|---|---:|---:|---:|---:|---|']
for i,r in records:
 lines.append('|%s|%s|%s|%s|%s|%s|%s|%s|'%(hs[i]['case'],r['group_round'],'是'if r['passed']else '否',v(r.get('elapsed_s')if i==24 else None),v(r.get('final_xy_mm')),v(r.get('stop_mm')),v(r.get('peak_after_hold_mm',r.get('hold_mm'))),r['directory']))
lines+=['','满载自然语言双箱 v135a 首次提交两箱均物理完成，缺少客机网络独立采样，整对审核未通过。原提交保留并单列，详见 [满载双箱首次提交及缺失项](StarryOS_满载双箱首次提交复核_v144.md)。']
lines+=['','v144a 首对物理完成 2/2，严格通过 1/2 箱、0/1 对，余四对未测。一条查询耗时 121.312 秒，第二箱携物导航缺少运行态回执。v146a 独立复测，不覆盖前版失败。详见[原始负载审核、轨迹与修复](StarryOS_满载连续双箱漏采复核_v146.md)。']
lines+=['','v146a 首对归档为失败。第二箱的路径规划两次被内核拒绝，恢复后放置完成，但原顺序中断。详见[满载双箱规划准入与恢复](StarryOS_满载双箱规划准入复核_v147.md)。']
lines+=['','v146a 第 2 对按失败归档。第二箱试抬后的最后一次状态读取超出 1500 毫秒期限，持物保持后停止。详见[抓取停止与接续复核](StarryOS_满载双箱抓取停止复核_v148.md)。']
lines+=['','v146a 第 3 对按失败归档。第二箱闭夹视觉门控拒绝，末帧只有左侧接触。已退役原场景，未重放。详见[闭夹与单侧接触复核](StarryOS_满载双箱闭夹门控复核_v149.md)。']
lines+=['','满载双箱五对完成审核，整对 1/5，原逐箱 5/10，9 箱提交，成功箱均在十分钟以内。详见[五对时序与机制复核](StarryOS_满载双箱五对时序与机制复核_v151.md)。','',
 'Exp-D 三路并发空闲 30/30、满载 28/30 轮按期。所有请求均返回成功，满载有 3 次超期。详见[并发超期逐段分析](StarryOS_并发超期逐段分析_v151.md)。']
if st.get('chain135a',{}).get('tag')=='v146a':
 n146=len(list((R/'accepted').glob('chain-s4-*.json')))
 if n146:
  sheet146=Path('docs')/('StarryOS_满载自然语言双箱_第%d对后_v149.md'%n146)
  if not sheet146.exists():
   try:runpy.run_path(str(R/'chain_table151.py'))['render']()
   except Exception as exc:
    import traceback
    trail=[(Path(fr.filename).name,fr.lineno)for fr in traceback.extract_tb(exc.__traceback__)]
    with (R/'report-errors.log').open('a')as log:log.write(json.dumps([now.isoformat(),'chain_table151',type(exc).__name__,trail])+'\n')
  if sheet146.exists():lines+=['',f'[满载自然语言双箱对照与 24 项差值]({sheet146.name})']
if st.get('idle135b',{}).get('phase')=='complete_reviewed':
 lines+=['','空闲固定搬运 10/10。中位耗时 168.244 秒，落点误差中位数 1.586 毫米。详见[35 项五组对照与逐轮分析](StarryOS_空闲固定四步逐组分析_v152.md)。']
if (R/'accepted/pilot-drop-001.json').exists():
 try:
  runpy.run_path(str(R/'pilot_table152.py'))['render']()
  lines+=['','[抓取时断线重连逐轮结果、启动修复与九项对照](StarryOS_断线重连复验_v152.md)']
 except Exception as exc:
  import traceback
  trail=[(Path(q.filename).name,q.lineno) for q in traceback.extract_tb(exc.__traceback__)]
  with (R/'report-errors.log').open('a')as log:log.write(json.dumps([now.isoformat(),'pilot_table152',type(exc).__name__,trail])+'\n')
  lines+=['','断线重连专项表等待复核，当前以已审核票据和总表为准。']
lines+=['','[抓取断线十轮复核](StarryOS_断线重连十轮复核_v153.md)。F4 原试验 v136e 第 1 轮含糊指令等待 181.700 秒未澄清，0/1 通过、9 轮未测，已单独归档。当前矩阵采用独立重测的 v154a，原失败不混入新版本。']
if (R/'audit154/original-failure.json').exists():
 try:
  runpy.run_path(str(R/'ambiguity_table154.py'))['render']()
  lines+=['','[澄清超时、传输调整、逐轮结果与五组差值](StarryOS_澄清与拦截复验_v154.md)']
 except Exception as exc:
  import traceback
  trail=[(Path(q.filename).name,q.lineno) for q in traceback.extract_tb(exc.__traceback__)]
  with (R/'report-errors.log').open('a')as log:log.write(json.dumps([now.isoformat(),'ambiguity_table154',type(exc).__name__,trail])+'\n')
  lines+=['','澄清专项表等待复核，当前以已审核票据和总表为准。']
lines+=['','F4 独立复验十轮全部正确澄清并拦截非法参数。澄清成功率比原联合高 20 个百分点，中位耗时多 0.092 秒。','',
 '空闲自然语言双箱原版 v136b 已提交 1 对，两箱中完成 1 箱。第二箱持物时模型请求发生 300 秒传输超时，整对 0/1，另 4 对未测。旧场景与客机已释放。v155a 未启动客机，不计为提交。独立复测 v156a 按新登记另列。详见[持物阶段网络与轨迹取样](StarryOS_空闲双箱网络等待_v155.md)和[原始终态及启动修复](StarryOS_空闲双箱首对失败与启动修复_v156.md)。']
if (R/'idle_language157.py').exists():
 try:
  runpy.run_path(str(R/'idle_language157.py'))['render']()
  lines+=['','[空闲自然语言双箱与单箱的 44 项五组对照及逐箱证据](StarryOS_空闲自然语言对照_v157.md)']
 except Exception as exc:
  import traceback
  trail=[(Path(q.filename).name,q.lineno) for q in traceback.extract_tb(exc.__traceback__)]
  with (R/'report-errors.log').open('a')as log:log.write(json.dumps([now.isoformat(),'idle_language157',type(exc).__name__,trail])+'\n')
  lines+=['','空闲自然语言专项表等待复核，当前以已审核票据和总表为准。']
for k in ('core132a','chain135a'):
 h=st.get(k,{})
 if h.get('report')and m['sha'](h['report'])==h['report_sha']:lines+=['',f"[{k} 详细指标对照]({Path(h['report']).name})"]
lines+=['','[逐工况五组差值](StarryOS_联合组逐工况五组差值_v135.md) · [已审记录](StarryOS_复验逐条凭据_v135.csv)','','[空载急停分段复核](StarryOS_空载急停逐轮复核_v138.md) · [空载急停六组原始对照](StarryOS_空载急停原始对照_v140.md) · [携物急停逐轮复核](StarryOS_携物急停逐轮复核_v140.md)','','## 追溯与限制','',f"基准矩阵摘要为 \`{z['matrix']}\`。本轮内核摘要前缀为 \`{z['kernel'][:16]}\`。各工况查阅 \`{m['R']}/plan.json\`，调度记录见同目录 events.jsonl。未核验、停止待查与运行中的试次均不参与排名。",'']
out(Path('docs/StarryOS_联合组正式复验与五组对照_滚动版_v135.md'),'\n'.join(lines))
m['put'](R/'coverage.json',dict(time=now.isoformat(),reviewed=len(seen),passed=sum(sum(c)for c in counts.values()),remaining=705-len(seen),per_cell={i:dict(reviewed=len(counts[i]),target=h['target']) for i,h in enumerate(hs)}),True)
runpy.run_path(str(R/'comparison.py'))['render'](globals())

runpy.run_path(str(R/'stop_report.py'))['render'](globals())

if st.get('loaded134',{}).get('records'):
 import hashlib
 fp=hashlib.sha256(json.dumps(st['loaded134']['records'],sort_keys=True).encode()).hexdigest()
 proof=R/'loaded140/last-render.json';page=Path('docs/StarryOS_携物急停逐轮复核_v140.md')
 if not proof.exists()or not page.exists()or m['read'](proof)!=[fp,m['sha'](page)]:
  runpy.run_path(str(R/'loaded_report140.py'))['render']()
  m['put'](proof,[fp,m['sha'](page)],True)
