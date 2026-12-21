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

D=C/'formal-241'
rows=[]
for p in sorted((D/'accepted').glob('stop-empty-*.json')):
 q=read(p);proof=D/'proofs'/(q['dispatch']+'.json');assert sha(proof)==q['evidence'][str(proof)]
 a=read(proof);x=a['record'];y=a['reference'];t=B/q['directory']
 assert q['formal'] and q['released'] and q['verified'] and x['execution']==q['execution'] and x['accepted133']==q['results'][0][2]
 g=read(t/'exp_a/scene-release.json');assert g['guest_released'] and g['scene_released']
 e=t/'empty-stop';j,=[l['At']for l in read(e/'stop-trace-window.json')if l['Part']=='pilot' and l['ID']==x['execution']]
 b=read(e/'counters-before.json');c=read(e/'counters-after.json')
 diff=lambda k:c[k]-b[k]
 rows.append(dict(n=x['group_round'],passed=x['accepted133'],physical=x['physical_pass'],schedule=x['schedule_ok'],policy=x['policy_ok'],stop_mm=x['stop_mm'],hold_mm=x['hold_mm'],ack_ms=x['ack_ms'],effective_ms=x['durations']['effect'],registration_ms=(j['profileRegistered']-j['entry'])/1e6,pair_to_action_ms=(j['actionReturned']-j['pairTx'])/1e6,read_cpu_ms=x['paired_read_cpu_ns']/1e6,charged_ms=(j['profileAfterCPU']-j['profileBeforeCPU'])/1e6,exhaust=j['profileAfterExhaust']-j['profileBeforeExhaust'],tid=j['profileTID'],ai_moved=diff('smp_ai_moved'),ai_restored=diff('smp_ai_restored'),pf_errors=diff('sc_pf_errors'),reference_mm=y['stop_mm'],reference_ok=y['accepted133'],execution=q['execution'],directory=q['directory']))
n=len(rows);assert 5<=n<=10 and len(set(r['execution']for r in rows))==n
savecsv(D/f'空载时序-{n}.csv',rows)
avg=lambda k:statistics.mean(r[k]for r in rows)
lines=['# 空载急停的距离与调度复核','',f"前 {n} 轮中，严格通过 {sum(r['passed']for r in rows)} 轮，物理通过 {sum(r['physical']for r in rows)} 轮，平均停车 {avg('stop_mm'):.3f} 毫米。同序单核严格通过 {sum(r['reference_ok']for r in rows)} 轮，平均停车 {avg('reference_mm'):.3f} 毫米。均包含失败轮。",'',
'|轮|严格通过|物理通过|调度通过|停车毫米|生效毫秒|成对读取经过毫秒|读取处理器毫秒|预约计费毫秒|耗尽增量|','|---|---|---|---|---:|---:|---:|---:|---:|---:|']
for r in rows:
 lines.append('|%d|%s|%s|%s|%.4f|%.2f|%.3f|%.3f|%.3f|%d|'%(r['n'],*['是'if r[k]else '否'for k in ('passed','physical','schedule')],*[r[k] for k in ('stop_mm','effective_ms','pair_to_action_ms','read_cpu_ms','charged_ms','exhaust')]))
lines+=['','[第 2 轮](空载急停第2轮复核.md)停车距离超限。第 5 轮停车和保持通过，调度检查失败。线程 352 的预算耗尽计数从 0 变为 1，严格要求前后相同。注册、读取、释放无接口错误，四次采样均为同一线程。加速任务迁移与恢复各 2 次。','','第 5 轮从成对读取事务开始至动作返回经过 20.779 毫秒，第 4 轮为 1.517 毫秒。读取本身消耗的处理器时间从 0.482 增至 3.256 毫秒。计费与经过时间范围不同，不能把差额全归因于调度或存储。现有证据足以确认预算耗尽，无法分离等待与耗尽后的延迟。','','[逐轮证据](空载时序-%d.csv)包含执行号、同序对照、迁移与恢复次数。'%n]
(D/f'空载时序-{n}.md').write_text('\n'.join(lines)+'\n');print(lines[2]);print(lines[5+n])
