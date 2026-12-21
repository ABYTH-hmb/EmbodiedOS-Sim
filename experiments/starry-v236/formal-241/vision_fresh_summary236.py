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

def stat(rr,legacy=False):
 assert len(rr)==10
 def pc(v):return 100*sum(v)/len(v)if v else None
 def pct(v):return [st.median(v),max(v)]if v else [None,None]
 if legacy:
  good=[x['ok'] for x in rr];passed=good
  elapsed=[x['p2a_s']*1000 for x in rr if x.get('p2a_s')is not None]
  age=[x['aoi_s']*1000 for x in rr if x.get('aoi_s')is not None]
 else:
  good=[x['status']=='succeeded' for x in rr];passed=[x['passed']for x in rr]
  elapsed=[x['elapsed_ms']for x in rr];age=[x['age_ms']for x in rr]
 a=[pc(good),pc(passed)]+pct(elapsed)+pct(age)+[pc([z>1500 for z in age])]
 if legacy:return a+[None]*6
 return a+[pc([x['age_lower_ms']>1500 for x in rr])]+[sum((x.get('delta')or x.get('counters'))[k]for x in rr)for k in ('buffer_imported_objects','accel_worker_grants','accel_worker_finishes','vision_frame_accepts','vision_frame_rejects')]
def compute(load):
 label='视觉-'+load+'-standard-10轮'
 rr=read(D/(label+'逐项核验.json'))['rows']
 before=[r for r in csvr(Doc/'Opt1+Opt2_五组完整差距表.csv')if r['实验']=='C·正常'and r['负载']==load]
 assert len(before)==13
 data={};c=read(W/'formal-matrix.json')['formal_cells']
 for group,fold in zip(keyset[:3],['L0-formal','D2-fair-formal','D2-opt1-formal']):
  path=Doc/'evidence/d2-first-three'/fold/('exp_c_resident_load' if load=='S4'else 'exp_c')
  data[group]=stat(read(path/'result.json')['vision_pipeline']['samples'],True)
 for group in keyset[3:]:
  p,=[q for q in c if q['case']=='取帧与定位'and q['load']==load and q['group']==group]
  data[group]=stat(p['trials'])
 for group,values in data.items():
  for v,row in zip(values,before):
   assert (v is None and not row[group]) or (v is not None and math.isclose(v,float(row[group]),rel_tol=1e-8,abs_tol=1e-9)),(group,v,row[group],row['指标'])
 new=stat(rr)
 data['双核v236']=new
 assert len({v['execution']for v in rr})==len({v['capture']for v in rr})==len(rr)==10
 return label,rr,before,data,p['trials']

def main(load):
 base,rr,ref,data,prev=compute(load)
 orig=data['Opt1+Opt2'];new=data['双核v236']
 def cnt(k):return sum(r['delta'][k]for r in rr)
 def delta(i):
  n=(new[i]-orig[i])/orig[i]*100
  return ('下降' if n<0 else '上升')+f'{abs(n):.1f}%'if n else '持平'
 def fmt(v):return '缺测' if v is None else f'{v:.3f}'
 rows=[];lines=['# 新鲜视觉帧的同帧定位与严格验收 · '+('满载'if load=='S4'else'空闲'),'',
 f'**10 轮中有 {sum(x["status"]=="succeeded"for x in rr)} 轮定位返回成功，{sum(x["passed"]for x in rr)} 轮通过全部判据。** 相比原联合版，感知至定位终态中位耗时从 {orig[2]:.3f} 变为 {new[2]:.3f} 毫秒，{delta(2)}。帧龄上界中位数从 {orig[4]:.3f} 变为 {new[4]:.3f} 毫秒，{delta(4)}。','',
 '定位返回成功指定位操作的终态。严格验收还核查图像是否来自同一次采集、门控、物理轨迹、资源回收，以及满载时四类干扰是否同时有效。帧龄是门控检查时图像距采集时刻的时间。双核版以保守上界不超过 1500 毫秒作为放行条件，不能把它与完整操作耗时混用。','',
 '## 六组记录','',
 'P50 是中位数，P99 采用历史算法取第 99 百分位向上取整，10 轮时为最大值。三组早期管线 Linux、Fair、Opt1 沿用各自记录的成功标记和图像年龄，缺少新组完整同帧及负载审计，只供观察。Opt2、原联合与双核 v236 均核对采集和定位对应关系。原联合为单核，本版为双核，版本和核数同时改变。','',
 '|指标|Linux|Fair|Opt1|Opt2|原联合|双核 v236|','|---|---:|---:|---:|---:|---:|---:|']
 for i,r in enumerate(ref):
  row={k:r[k]for k in ['行号','实验','负载','指标','单位','方向']};row.update({k:z[i]for k,z in data.items()});row['双核减原联合']=new[i]-orig[i];rows.append(row)
  lines.append('|'+r['指标']+'（'+r['单位']+'）|'+'|'.join(fmt(x[i])for x in data.values())+'|')
 lines+=['','正式统计保留所有失败，时长和帧龄使用全部实测值。满载时内核计数包含后台请求，计数高低不能直接当成速度或质量优劣。','']
 if load=='S4':
  assert [x['round']for x in rr if not x['passed']]==[1,8,9] and all(x['case']['verified']and x['allowed'] and x['status']=='succeeded'for x in rr)
  assert all([k for k,v in x['checks'].items()if not v]==['common']and x['common']['browser']['snapshot']==0 for x in rr if not x['passed'])
  assert [i+1 for i,x in enumerate(prev)if not x['passed']]==[9,10]
  bad=[read(B/prev[i]['directory']/'measurement.json')['common'] for i in (8,9)]
  assert not bad[0]['guest_cpu_s_by_worker']and len(bad[1]['planning_threads'])==1
  lines+=['## 严格验收为何从 8/10 变为 7/10','',
  '原联合第 9 轮缺少处理器工作线程在共同窗口内持续活动的证据，第 10 轮只核到一个后台规划线程。两轮均定位成功。双核第 1、8、9 轮中，网页状态和流量增长，但共同窗口内的场景快照累计数没有增长。三个失败均保留。','',
  '网页每次完成快照请求后再等 1 秒发送下一次请求。宿主每次读取计数后再等 400 毫秒采样。四类压力分别记录，窗口取各类首个应答与最后请求的交集，只有完整位于交集内的读数才计入。在 3 个失败轮次中，首末有效网页读数仅相隔约 1.21 秒。即使任务期有进展，也可能无法在共同区间证明快照新增。这些记录不足以判定网页卡死。','',
  '[第 1 轮](failure-vision001/满载新鲜帧第1轮复核.md) · [第 8 轮](failure-vision008/满载新鲜帧第8轮复核.md) · [第 9 轮](failure-vision009/满载新鲜帧第9轮复核.md)','']
 lines+=['## 同帧、轨迹和内核证据','',
 f'已核对 10 对采集和定位标识、帧序号、所属场景、发布文件及内容摘要。累计 {sum(r["frames"]for r in rr)} 帧物理采样，最大底盘位移 {max(r["drift_mm"]for r in rr):.6f} 毫米。未下发物理命令，测试止于定位。','',
 f'传感器写缺页 {cnt("sc_pf_writes")} 次，预映射 {cnt("sc_pf_maps")} 次、合计 {cnt("sc_pf_pages")} 页，其中大批次 {cnt("sc_pf_large")} 次，节流 {cnt("sc_pf_throttles")} 次，错误 {cnt("sc_pf_errors")} 次。传感器帧计数 {cnt("smp_sensor_frames")}，线程迁移及恢复 {cnt("smp_sensor_relocated")}/{cnt("smp_sensor_restored")} 次。上述计数证实机制参与，不能从版本对比单独估计预映射或多核调度各自节省了多少时间。','',
 '|轮次|终态|严格验收|定位耗时（毫秒）|帧龄上界（毫秒）|共同窗口（秒）|窗内快照增量|预映射页|','|---:|---|---|---:|---:|---:|---:|---:|']
 for x in rr:
  c=x['common']or{};snap=c.get('browser',{}).get('snapshot','—');span=c.get('common_window_s')
  lines.append(f'|{x["round"]}|{x["status"]}|{"通过" if x["passed"]else "失败"}|{x["elapsed_ms"]:.3f}|{x["age_ms"]:.3f}|{fmt(span)if load=="S4"else "—"}|{snap}|{x["delta"]["sc_pf_pages"]}|')
 lines+=['',f'[完整数值]({base}对照.csv) · [原始执行号和逐轮证据]({base}逐项核验.json)','']
 table(D/(base+'对照.csv'),rows)
 once(D/(base+'正式对照.md'),chr(10).join(lines))
 print(base,lines[2],cnt('sc_pf_pages'))
if __name__=='__main__':
 for load in ['S4','idle']:
  if (D/f'视觉-{load}-standard-10轮逐项核验.json').is_file():main(load)
