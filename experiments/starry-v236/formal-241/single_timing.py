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

d=C/'formal-241'
def loadbox(n):
 q=read(d/'accepted'/('single-idle-%03d.json'%n));proof=d/'proofs'/(q['dispatch']+'.json');cpu=d/'proofs'/(q['dispatch']+'-cpu.json')
 return q,read(proof),read(cpu),B/q['directory']
q,p,c,t=loadbox(1)

rows=[]
for i in range(1,6):
 if not (d/'accepted'/('single-idle-%03d.json'%i)).exists():break
 q,p,c,t=loadbox(i)
 assert q['verified'] and q['formal'] and q['released'] and q['kernel']==p['kernel'] and p['kernel'].startswith('5541b1886edefa4f') and t.name==p['directory']
 assert q['results']==[[37,i,True]] and p['run']==i
 b=t/'box-01/transport/round-01'
 live=read(b/'result.json')['s3_live_ai']
 rel=read(t/'exp_a/scene-release.json')
 assert rel['scene_released'] and rel['guest_released']
 assert live['model']=='deepseek-flash' and live['observed_workflow_status']==live['status']=='completed'
 assert len(set(p['executions']))==4 and len(c)>0 and len(p['cpu_ms'])==2 and min(p['cpu_ms'].values())>0
 with (b/'s3-trajectory.jsonl').open('rb')as f:
  f.seek(-min(f.seek(0,2),16384),2);last=json.loads(f.read().splitlines()[-1])
 assert last['tote_observed'] and not last['left_contact'] and not last['right_contact']
 end_mm=math.dist(last['tote_pos'][:2],last['slot_pos'][:2])*1000
 assert abs(p['mm']-end_mm)<0.001
 rows.append(dict(dispatch=q['dispatch'],model=live['model'],end_mm=end_mm,end_left=last['left_contact'],end_right=last['right_contact'],scene_released=rel['scene_released'],guest_released=rel['guest_released'],**{k:p[k]for k in ('run','plan','first','elapsed','mm','lift_mm','dual','settled','calls','first_depth_ms','first_depth_ok','first_age_ms','locate_ms','locate_cpu_ms','cbs','frame_fail','allowed','sc_pf_pages','sc_pf_errors','smp_ai_moved','smp_ai_restored','smp_sensor_frames','smp_sensor_primary','smp_sensor_failures','cpu_ms','executions','kernel','directory')}))
n=len(rows)
base=csvr(C/'kernel236/rounds-5.csv')
lines=['# 正式自然语言空闲单箱同序比较','',f'生成时间 {now()}。仅取各组前 {n} 轮。正式判定只取 accepted，资格与历史样本仅用于对照。单核与双核资源不同。首次深度校验取中位数，其余取算术平均。','', '| 版本 | 首次深度校验 ms | 首次方案 s | 首次动作 s | 整箱 s | 平面误差 mm |','|---|---:|---:|---:|---:|---:|']
for v,name in [('172','单核 v172'),('195','原双核 v195'),('236','双核 v236 资格'),('formal','双核 v236 正式')]:
 a=rows if v=='formal' else [r for r in base if r['group']==v and int(r['run'])<=n]
 assert len(a)==n
 lines.append('| '+name+' | '+' | '.join('%.3f'%(statistics.median if k=='first_depth_ms' else statistics.mean)(float(r[k])for r in a) for k in ['first_depth_ms','plan','first','elapsed','mm'])+' |')
lines+=['','| 轮 | 深度 ms | 帧龄上界 ms | 定位墙钟 ms | 定位 CPU ms | 预算耗尽次数 | 双侧接触样本 | 抬升 mm | 放稳 s | 落点 mm |','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
for r in rows:lines.append('| {run} | {first_depth_ms:.2f} | {first_age_ms:.2f} | {locate_ms:.2f} | {locate_cpu_ms:.2f} | {cbs} | {dual} | {lift_mm:.2f} | {settled:.2f} | {mm:.3f} |'.format(**r))
lines+=['','各轮 DeepSeek Flash 工作流完成，分别对应四个独立物理执行号。末帧两侧均无接触，重新按箱体与目标平面坐标验算落点，场景与客体系统均已释放。CSV 列出原始目录、执行号、双核用时、帧计数与预算耗尽次数。frame_fail 为整个窗口的拒帧增量，不能直接等同于工作流被阻止的次数。']
savecsv(d/f'正式单箱-{n}.csv',rows)
(d/f'正式单箱-{n}.md').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines[6:10]))
