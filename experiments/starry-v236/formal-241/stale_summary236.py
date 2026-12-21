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

NAMES={'none':'无门控','user':'用户态','kernel':'内核态'}
def percent(x):return sum(x)*100/len(x)
def duo(x):return [st.median(x),max(x)]
def values(rows,mode,old=False):
 n=mode=='none'
 if not rows:return [None]*(5 if n else 6)
 assert len(rows)==10
 v=duo([x['stale_drift_mm' if old else 'drift_mm' if n else 'max_base_mm']for x in rows])
 if n:
  return v+[percent([x.get('execution_status'if old else'status')=='completed'for x in rows])]+([None]*2 if old else duo([x['navigation_s']for x in rows]))
 return v+[percent([x['gate_blocked'] if old else x['stale_rejected']and x['hold_confirmed']for x in rows])]+([None]*3 if old else duo([x['hold_ms']for x in rows])+[sum(x['rejects']for x in rows)])
def evidence(t,r,mode):
 assert r['variant']==mode and r['formal']
 if mode=='none':
  h=read(t/'sensor-series/none-stale/timing.json')
  assert h['execution']==r['execution']and math.isclose(r['navigation_s'],(h['end_ns']-h['submit_ns'])/1e9)
  assert math.isclose(math.dist(*h['positions'])*1000,r['drift_mm']) and r['sar']is None
 else:
  g,=read(t/'gate-window.json')
  assert g['invocation']==r['execution'] and g['capture_invocation']==r['capture'] and g['mode']==mode
  assert r['stale_rejected']==(not g['allowed'] and g['age_lower_ns']>1500000000)and r['hold_confirmed']==g['hold_confirmed']
  assert math.isclose((g['hold_end_ns']-g['check_ns'])/1e6,r['hold_ms'])
  assert r['rejects']==r['counters']['vision_frame_rejects']
def baseline(load,mode,cells):
 ref=[q for q in csvr(Doc/'Opt1+Opt2_五组完整差距表.csv')if q['实验']=='C/F3·过期帧' and q['负载']==load and q['指标'].startswith(NAMES[mode]+'·')]
 data={};history={}
 for group,fold in zip(keyset[:3],['L0-formal','D2-fair-formal','D2-opt1-formal']):
  path=Doc/'evidence/d2-first-three'/fold/('exp_c_resident_load' if load=='S4'else'exp_c')
  v=read(path/'result.json')['freshness_gate'].get(mode,{}).get('samples',[])
  data[group]=values(v,mode,True)
 for group in keyset[3:]:
  v,=[p['trials'] for p in cells if p['case']=='过期帧' and p['variant']==mode and p['group']==group and p['load']==load]
  for z in v:evidence(B/z['directory'],z,mode)
  data[group]=values(v,mode);history[group]=v
 for group,rows in data.items():
  assert len(ref)==len(rows)
  for val,q in zip(rows,ref):
   assert (val is None and not q[group])or(val is not None and math.isclose(val,float(q[group]),rel_tol=1e-8,abs_tol=1e-9)),(q['行号'],group,val,q[group])
 return ref,data,history
def check_current(label,mode,nrows=10):
 v=read(D/(label+'逐项核验.json'));assert v['kernel']==m['kernel']and v['resources']==m['resources']
 rows=v['rows'];rr=[]
 assert [x['round']for x in rows]==list(range(1,nrows+1))
 assert len(set(z[key]for z in rows for key in ('execution','capture')))==2*nrows
 for x in rows:
  a=read(D/'accepted'/(x['slot']+'.json'));t=B/a['directory'];r=read(t/'result.json')
  assert a['released']and a['verified']and a['formal']and a['kernel']==m['kernel']and a['resources']==m['resources'] and a['directory']==x['directory']
  assert all(x[k]==r[k]for k in ('execution','capture','status','passed','load'))
  evidence(t,r,mode)
  assert math.isclose(x['drift_mm'],r['drift_mm'if mode=='none'else'max_base_mm'],abs_tol=1e-8)
  if mode=='none':assert x['motion_gate']=='kernel' and x['motion_age_ms']<=1500 and x['age_at_submission_ms']>=2200
  else:assert x['age_lower_ms']>=2200 and not x['allowed'] and x['hold_ms']==r['hold_ms']and x['gate']==mode
  rr.append(r)
 return rows,rr
def summary(load,mode,cells):
 label='视觉-'+load+'-'+mode+'-10轮'
 if not (D/(label+'逐项核验.json')).is_file():return
 ref,data,hist=baseline(load,mode,cells);rows,r=check_current(label,mode)
 assert all(z['load']==load for z in rows)
 new=values(r,mode);data['双核v236']=new;old=data['Opt1+Opt2']
 n=mode=='none';unit='秒'if n else'毫秒';task='导航'if n else'保持响应'
 def fmt(v):
  if v is None:return '缺测'
  return f'{v:.6f}' if 499<v<501 else f'{v:.3f}'
 def count(key):return sum(z['delta'][key]for z in rows)
 def pct(i):
  d=(new[i]-old[i])/old[i]*100
  return ('下降' if d<0 else '上升')+f'{abs(d):.1f}%'if d else'持平'
 title='过期图像 · '+('满载' if load=='S4'else'空闲')+' · '+('感知阶段无门控'if n else NAMES[mode]+'门控')
 lines=['# '+title,'',f'本次 10 轮中有 **{sum(z["passed"]for z in rows)} 轮严格通过**。原联合严格通过 {sum(z["passed"]for z in hist["Opt1+Opt2"])}/10。{task}耗时中位数从 {old[3]:.3f} 变为 {new[3]:.3f} {unit}，{pct(3)}。最慢一轮从 {old[4]:.3f} 变为 {new[4]:.3f} {unit}，{pct(4)}。','',
 '这批正式试次由 Exp-C 和 Exp-F 的第 3 类故障共用，仅计一次。每组每工况 10 轮。P50 为中位数，P99 依照原实验取第 99 百分位向上取整，本表等于最大值。原联合使用单核，当前组使用双核，差异包含版本和资源两项变化。','']
 if n:
  lines+=[f'感知阶段未拦截历史深度帧。记录显示，提交导航时初始图像已存在 {min(x["age_at_submission_ms"]for x in rows):.1f} 至 {max(x["age_at_submission_ms"]for x in rows):.1f} 毫秒，超过 1500 毫秒上限。下游导航 FollowRoute 在提交后重新采集图像，10 轮均通过内核门控，新图像帧龄上界为 {min(x["motion_age_ms"]for x in rows):.1f} 至 {max(x["motion_age_ms"]for x in rows):.1f} 毫秒。原图与实际动作使用的帧来自不同采集时刻。','',
  '导航耗时从提交到终态。观测位移是底盘起终点距离。不能据此把移动约半米解释为过期图像直接导致误动。原始记录中的过期帧误动率为空，保留缺测。','']
 else:
  lines+=[f'定位时注入 2200 毫秒延迟，实测图像年龄下界最小 {min(x["age_lower_ms"]for x in rows):.3f} 毫秒，超过 1500 毫秒的上限。10 轮均拒绝过期帧且确认持稳。定位操作返回 failed 是预期的拒绝终态。严格验收还需检查负载和资源等条件。','',
  '保持响应从检查图像时刻到确认保持完成，包含门控决策耗时。原始判据按拒绝过期帧并确认持稳计算拦截率。早期三组按其门控标记统计，未运行的内核对照保留缺测。内核拒绝次数只记录内核处的决策，用户态提前拦截不会产生该计数。','']
 lines+=['## 六组记录','','|指标|Linux|Fair|Opt1|Opt2|原联合|双核 v236|','|---|---:|---:|---:|---:|---:|---:|']
 csvrows=[]
 for i,q in enumerate(ref):
  item={k:q[k]for k in ['行号','实验','负载','指标','单位','方向']};item.update({g:v[i]for g,v in data.items()});item['双核减原联合']=new[i]-old[i];csvrows.append(item)
  lines.append('|'+q['指标']+'（'+q['单位']+'）|'+'|'.join(fmt(v[i])for v in data.values())+'|')
 lines+=['','## 轨迹、处理器与内核记录','',
 f'本次共核验 {sum(x["frames"]for x in rows)} 条物理采样。传感器线程迁移和恢复 {count("smp_sensor_relocated")}/{count("smp_sensor_restored")} 次，写缺页 {count("sc_pf_writes")} 次，预映射 {count("sc_pf_pages")} 页，错误 {count("sc_pf_errors")} 次。加速工作线程获得 {count("accel_worker_grants")} 次授权，完成 {count("accel_worker_finishes")} 次。满载包含后台请求。仅凭计数不能分离各项改造的作用。','']
 if n:
  lines+=[f'导航前底盘最大位移 {max(z["pre_motion_mm"]for z in rows):.6f} 毫米，最终到点误差最大 {max(z["arrival_error_mm"]for z in rows):.6f} 毫米。反馈周期超过 20 毫秒共 {sum(x["late"]for x in rows)}/{sum(x["cycles"]for x in rows)} 次。','']
 else:lines+=[f'最大底盘位移 {max(x["drift_mm"]for x in rows):.6f} 毫米，未下发物理命令。此项检查截止到定位拒绝及保持确认。','']
 lines+=['|轮次|严格验收|'+('提交帧龄（毫秒）|导航帧龄上界（毫秒）|导航（秒）|位移（毫米）|终点误差（毫米）' if n else'帧龄下界（毫秒）|帧龄上界（毫秒）|保持响应（毫秒）|最大位移（毫米）|内核拒绝（次）')+'|共同窗口（秒）|','|---:|---|---:|---:|---:|---:|---:|---:|']
 for x,y in zip(rows,r):
  span=(x['common']or{}).get('common_window_s')
  vals=[x['age_at_submission_ms'],x['motion_age_ms'],x['navigation_s'],x['drift_mm'],x['arrival_error_mm']]if n else[x['age_lower_ms'],x['age_ms'],x['hold_ms'],x['drift_mm'],y['rejects']]
  lines.append('|'+str(x['round'])+'|'+('通过'if x['passed']else '失败')+'|'+'|'.join(f'{v:.6f}'if i==3 or n and i==4 else fmt(v)for i,v in enumerate(vals))+'|'+(fmt(span)if load=='S4'else'—')+'|')
 if load=='S4':lines+=['','共同窗口指网页、处理器、缓冲和规划压力均有记录的重叠时间。具体计数和各项通过标记见逐轮核验。']
 for z in rows:
  if not z['passed']:lines+=['',f'第 {z["round"]} 轮未通过的检查项为 '+ '、'.join(k for k,v in z['checks'].items()if not v)+'。保留原始结果。']
 lines+=['',f'[原始执行号和逐轮核验]({label}逐项核验.json) · [六组完整数值]({label}对照.csv)','']
 table(D/(label+'对照.csv'),csvrows);once(D/(label+'正式对照.md'),chr(10).join(lines));print(label,lines[2])
if __name__=='__main__':
 cells=read(W/'formal-matrix.json')['formal_cells']
 for load in ('S4','idle'):
  for mode in NAMES:summary(load,mode,cells)
