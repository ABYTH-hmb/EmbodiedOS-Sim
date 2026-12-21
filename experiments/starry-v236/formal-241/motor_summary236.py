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

module=runpy.run_path(str(D/'motor_report236.py'));periods=module['periods'];stats=module['stats']
current='双核v236';keys=keyset+[current]
def metrics(xs):
 if xs[0]['cycles']:return stats(xs)
 def pct(v):return [st.median(v),sorted(v)[math.ceil(.99*len(v))-1]]
 out=[100*sum(x['passed']for x in xs)/len(xs)]
 for k in ['total_s','ttfm_s','rms_jerk_mps3','nav_error_mm','set_opening_s','move_posture_s']:out+=pct([x['metric'][k]for x in xs])
 out+=pct([x['metric']['sample_interval_ms']['p99']for x in xs])
 return out+[None]*14
def prior(load):
 res={};manifest=read(W/'formal-matrix.json')['formal_cells']
 for key,link in zip(keys[:3],['L0-formal','D2-fair-formal','D2-opt1-formal']):
  root=Doc/'evidence/d2-first-three'/link
  branch='exp_e_resident'if load=='S4'else'exp_e'
  if load=='S4':
   meta=read(root/'exp_e_resident-background/result.json')
   assert meta['returncode']==0 and meta['parallel_activity_observed']and meta['workers_alive_at_foreground_end']
   assert [meta[k]for k in ['cpu_workers','mem_limit_mib','http_glb_clients','background_plan_calls_parallel_with_foreground']]==[4,128,1,1]
  a=read(root/branch/'result.json')['loads'];assert len(a)==1
  rows=next(iter(a.values()))['rounds'];assert [q['round']for q in rows]==list(range(1,11))
  res[key]=[dict(round=q['round'],metric=q,passed=all(q[v]for v in ['nav_ok','set_opening_ok','move_posture_ok']),cycles=[])for q in rows]
 for key in keys[3:5]:
  cell,=[q for q in manifest if q['group']==key and q['load']==load and q['case']=='运动控制']
  res[key]=[]
  for i,row in enumerate(cell['trials'],1):
   t=B/row['directory'];raw=read(t/'motion-raw.json')
   assert row['formal']and row['group_round']==i and raw['load']==load
   cy=periods(t,read(t/'motion-after.json'))
   assert len(cy)==row['feedback']and sum(z['total_ms']>20 for z in cy)==row['over_20ms']
   res[key].append(dict(round=i,metric=raw,passed=row['passed'],cycles=cy,jobs=row['mechanism_counters'].get('jobs_completed',0)))
 return res
def fmt(v,i):
 if v is None:return '缺测'
 if i in (26,27,28):return str(int(v))
 return ('%.6f' if i in (7,8)else '%.3f')%v
def verdict(x,y,direction):
 if direction=='记录':return direction
 if x is None or y is None:return '缺测'
 if math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-12):return '持平'
 return '领先' if (x<y)==(direction=='低优')else '落后'
def evaluate(load,n=10):
 base=f'运动控制-{load}-{n}轮'
 x=read(D/(base+'逐项核验.json'));rr=x['rows'];mapped=csvr(D/(base+'对照.csv'))
 assert len(rr)==n and len(mapped)==29 and x['kernel']==m['kernel']and x['resources']==m['resources']
 assert len({q['execution']for q in rr})==n and all(r['round']==i and r['passed']and len(r['commands'])==r['gate_allowed']==4 for i,r in enumerate(rr,1))
 allrows=prior(load);allrows[current]=rr
 results={k:metrics(v) for k,v in allrows.items()}
 for key,values in results.items():
  assert len(values)==29 and len(allrows[key])==(n if key==current else 10)
  for i,(v,r)in enumerate(zip(values,mapped)):
   assert (v is None and not r[key])or (v is not None and math.isclose(v,float(r[key]),abs_tol=1e-9,rel_tol=1e-8)),(key,i,v,r[key])
 subset={k:metrics([q for q in a[:n]if q['round']!=4])for k,a in allrows.items()}if load=='S4'else None
 return base,allrows,results,subset,mapped

def main(load):
 title='满载'if load=='S4'else'空闲'
 base,full,values,reduced,ref=evaluate(load)
 rr=full[current];new=values[current];orig=values['Opt1+Opt2']
 def cnt(k):return sum(r['delta'].get(k,0)for r in rr)
 def change(i):
  return ('缩短' if new[i]<orig[i]else'增加')+f'{abs(new[i]/orig[i]-1)*100:.1f}%' if orig[i]!=new[i]else'持平'
 better=sum(x['metric']['total_s']<y['metric']['total_s'] for x,y in zip(rr,full['Opt1+Opt2']))
 rows=[];ranks=collections.Counter();cross=collections.Counter()
 lines=[f'# 底盘运动控制正式对照 · {title}','',
 f'**10 轮全部通过。** 对比原联合组，流程耗时中位数从 {orig[1]:.3f} 秒变为 {new[1]:.3f} 秒，{change(1)}。10 对同编号试次中有 {better} 对用时更短。首动中位数从 {orig[3]:.3f} 秒变为 {new[3]:.3f} 秒，{change(3)}。','',
 '每轮通过导航到达指定位置，再控制两个夹爪开合并调整姿态。核对到 10 个唯一导航执行号与 40 条物理命令，每条命令都有对应的内核门控放行、运行时确认和缓冲区释放记录。底盘终点误差只衡量底盘位置。这个实验没有搬箱步骤。','',
 '本版使用双核 v236。原联合为单核，均使用 4096 MiB 内存和原有 3 秒求解上限。版本与处理器数量同时变化，不能把差异全部归因于某项内核机制。','']
 if load=='S4':
  lines+=['本版 10 轮的处理器负载、后台规划、缓冲区和网页干扰均由负载检查验证。早期三组由外部程序加载干扰，结果内部的 idle 字段只表示前台没有自行加载干扰。已核对各组 exp_e_resident-background/result.json 的并行活动、进程存活和返回码。历史网页干扰采用一个场景模型请求客户端，与本版原生网页负载实现不同。','',
   '第 4 轮归档时遇到独占检查中断，原实跑已由原审核器验收，主表保留。另列全部组同时移除各自第 4 轮的复算，详见[中断复核](reconcile-motion024/中断复核.md)。','']
 lines+=['## 各组实测','',
 'P50 是中位数。P99 按历史算法对排序后第 99 百分位位置向上取整，10 轮时为最大值。首动和总时长按轮次统计。P99 和中位数均按历史口径汇总，反馈时延按实际完成周期统计。轨迹加加速度是加速度对时间的变化率，数值越低通常越平滑。轨迹采样间隔与控制反馈周期分别记录。早期三组没有同口径逐周期记录。','',
 '|指标|Linux|Fair|Opt1|Opt2|原联合|双核 v236|对原联合|','|---|---:|---:|---:|---:|---:|---:|---|']
 for i,r in enumerate(ref):
  label=r['指标']+'（'+r['单位']+'）';direction=r['方向'];tag=verdict(new[i],orig[i],direction)
  ranks[tag]+=1
  earlier=[values[k][i]for k in keys[1:5]]
  if direction=='记录':other='记录'
  elif any(v is None for v in earlier):other='部分缺测'
  else:other=verdict(new[i],min(earlier) if direction=='低优'else max(earlier),direction)
  cross[other]+=1
  lines.append('|'+label+'|'+'|'.join(fmt(values[k][i],i)for k in keys)+'|'+tag+'|')
  if reduced:
   row={k:r[k]for k in ['行号','指标','单位','方向']}
   row.update({k:reduced[k][i]for k in keys});row.update(全样本对原联合=tag,去第4轮对原联合=verdict(reduced[current][i],reduced['Opt1+Opt2'][i],direction))
   rows.append(row)
 lines+=['',f'与原联合相比，{ranks["领先"]} 项领先、{ranks["持平"]} 项持平、{ranks["落后"]} 项落后、{ranks["记录"]} 项仅记录。与四个历史 StarryOS 组均可比较的有方向指标中，较各项最佳值有 {cross["领先"]} 项领先、{cross["持平"]} 项持平、{cross["落后"]} 项落后。另有 {cross["部分缺测"]} 项缺少部分对照。','']
 if reduced:
  table(D/(base+'去第4轮敏感性.csv'),rows)
  flip=[x['指标']for x in rows if x['全样本对原联合']!=x['去第4轮对原联合']]
  lines+=['## 同时去掉第 4 轮的敏感性检查','',
   f'保留相同的 9 个轮次后，原联合与双核 v236 的流程耗时中位数分别为 {reduced["Opt1+Opt2"][1]:.3f} 和 {reduced[current][1]:.3f} 秒。以下差值均为双核减原联合。','',
   '|指标|完整 10 轮差值|剩余 9 轮差值|','|---|---:|---:|']
  for i in [1,2,3,4,5,7,9,11,23,24]:
   lines.append('|'+ref[i]['指标']+'（'+ref[i]['单位']+'）|'+fmt(new[i]-orig[i],i)+'|'+fmt(reduced[current][i]-reduced['Opt1+Opt2'][i],i)+'|')
  lines+=['',('去掉第 4 轮后，以下指标的比较方向发生变化。'+'、'.join(flip)+'。' if flip else '各项指标与原联合的比较方向均未改变。')+'这项检查说明结论对样本选择的敏感程度，不能据此确定第 4 轮是否受到了干扰。见[六组 29 项重算](%s去第4轮敏感性.csv)。'%base,'']
 cycles=[q for x in rr for q in x['cycles']];total=sum(x['total_ms']for x in cycles)
 def share(k):return 100*sum(x[k]for x in cycles)/total
 assert len(cycles)==cnt('jobs_completed')==new[27] and cnt('accel_worker_grants')==cnt('accel_worker_finishes')
 lines+=['## 时序与内核记录','',
 f'在 {len(cycles)} 个实测反馈周期中，有 {sum(q["total_ms"]>20 for q in cycles)} 个超过 20 毫秒，另跳过 {int(new[28])} 个计划时隙。响应时间中位数由 {orig[23]:.3f} 变为 {new[23]:.3f} 毫秒。流程通过并不意味着反馈满足实时期限。','',
 f'按全部反馈时长求和，命令读取占 {share("cmd_ms"):.2f}%，状态持久化占 {share("store_ms"):.2f}%，从释放到开跑占 {share("wake_ms"):.2f}%。分段时长包含等待。三线程处理器用量沿用历史列名，表示反馈、读取与持久化三部分处理器时间之和，执行线程编号可能重合。','',
 f'累计 {sum(r["frames"]for r in rr)} 帧，处理器计费 {cnt("jobs_cpu_caliber")} 次，回退墙钟 {cnt("jobs_wall_fallback")} 次，处理器超预算 {cnt("jobs_over_budget")} 次，控制期耗尽 {sum(x["control_exhaustions"]for x in rr)} 次。计算线程迁移与恢复 {cnt("smp_ai_moved")}/{cnt("smp_ai_restored")} 次，传感器线程迁移与恢复 {cnt("smp_sensor_relocated")}/{cnt("smp_sensor_restored")} 次。传感器写缺页 {cnt("sc_pf_writes")} 次、预映射页数 {cnt("sc_pf_pages")}、节流 {cnt("sc_pf_throttles")} 次、错误 {cnt("sc_pf_errors")} 次。写缺页计数与图像帧数含义不同。加速工作授权与完成各 {cnt("accel_worker_grants")} 次，满载时包括后台请求。','',
 '|轮次|流程秒|首动秒|夹爪秒|姿态秒|底盘误差毫米|采样帧|完成反馈|超过20毫秒|','|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
 for v in rr:
  x=v['metric'];lines.append(f'|{v["round"]}|{x["total_s"]:.3f}|{x["ttfm_s"]:.3f}|{x["set_opening_s"]:.3f}|{x["move_posture_s"]:.3f}|{v["endpoint_mm"]:.6f}|{v["frames"]}|{v["jobs"]}|{sum(y["total_ms"]>20 for y in v["cycles"])}|')
 lines+=['',f'[六组完整对照]({base}对照.csv) · [执行号、命令与逐周期记录]({base}逐项核验.json)','']
 once(D/(base+'正式对照.md'),chr(10).join(lines))
 print(base,lines[2],dict(ranks),dict(cross),new[23],new[25:29])
if __name__=='__main__':
 for load in ['S4','idle']:
  if (D/f'运动控制-{load}-10轮逐项核验.json').is_file():main(load)
