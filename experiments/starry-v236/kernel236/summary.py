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


D=C/'kernel236'
n=max(i for i in range(1,6) if (D/('metrics-%d.json'%i)).exists())
rows=csvr(D/('rounds-%d.csv'%n))
lines=['# 双核原句空闲搬运逐轮回归','', '统计到第 %d 轮。仅纳入每个版本前 %d 个对应轮次。单核为 v172，原双核为 v195，第一核视觉版本为 v200，新增分核和批量映射版本为 v236。首次方案、首次物理动作和整箱耗时从提交计时，均为秒。深度校验为首次定位取得图像缓冲后到校验结束。帧龄取门控时的上界。以下均为均值，首帧通过为计数。'%(n,n),'','|组别|首帧通过|深度校验毫秒|帧龄毫秒|首次定位毫秒|首次方案秒|首次动作秒|整箱秒|落点毫米|','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
for v in [172,195,200,236]:
 r=[x for x in rows if int(x['group'])==v and int(x['run'])<=n]
 assert len(r)==n and all(len(x['executions'])>0 for x in r)
 lines.append('|v%d|%d/%d|'%(v,sum(int(x['first_depth_ok'])for x in r),n)+'|'.join('%.3f'%statistics.mean(float(x[k])for x in r) for k in ['first_depth_ms','first_age_ms','locate_ms','plan','first','elapsed','mm'])+'|')
lines+=['','## 物理验收和内核参与','','|轮|模型调用|轨迹点|双侧接触样本|抬升毫米|保持秒|稳定秒|释放场景|大批次映射|视觉迁移及恢复|计算迁移及恢复|内核拒绝计数|','|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|']
seen=set()
for x in r:
 i=int(x['run']);q=read(D/('trial-%02d.json'%i));t=B/q['directory']
 b=read(t/'box-01/design-box.json');proof=read(t/'exp_a/scene-release.json')
 assert b['physical_success'] and b['robot_transport_complete'] and b['mechanisms_verified'] and b['submitted'] and b['passed'] and all(b['checks'].values())
 assert proof['guest_released'] and proof['scene_released'] and q['calls']>0 and q['dual']>0 and q['lift_mm']>=80 and q['held']>=1 and q['settled']>=1
 assert q['mm']<=5 and q['within600']and x['kernel']==q['kernel']==read(D/'build/seal.json')['kernel']
 assert x['smp_sensor_relocated']==x['smp_sensor_restored'] and x['smp_ai_moved']==x['smp_ai_restored']
 assert len(set(q['executions']))==4 and not seen.intersection(q['executions']);seen.update(q['executions'])
 lines.append('|%d|%d|%d|%d|%.2f|%.2f|%.2f|已释放|%s|%s|%s|%s|'%(i,q['calls'],b['trajectory_samples'],q['dual'],q['lift_mm'],q['held'],q['settled'],x['sc_pf_large'],x['smp_sensor_relocated'],x['smp_ai_moved'],x['frame_fail']))
lines+=['','大批次指一次成功准备超过 7 页的批量映射。内核拒绝是整箱计数器增量，与首次定位是否被放行分别统计。按执行号、物理终态和记录的门控结果验收。完整实验需独立运行。','',
'[逐次执行号及分段读数](rounds-%d.csv)'%n]
p=D/('空闲回归-%d.md'%n)
if p.exists():assert p.read_text()=='\n'.join(lines)+'\n'
else:p.write_text('\n'.join(lines)+'\n')
print(p.name)
print('\n'.join(lines[6:10]+lines[15:15+n]))
