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
def write_once(p,value):
 if p.exists():assert p.read_text()==value
 else:
  with p.open('x')as fp:fp.write(value)
def main():
 ref=D/'固定四步-idle-10轮五组对照.csv'
 rows=csvr(ref)
 raw=D/'固定四步-idle-10轮逐项核验.json'
 tests=read(raw)['rows']
 assert [r['round'] for r in tests]==list(range(1,11))
 assert len(rows)==35 and [int(r['行号'])for r in rows]==list(range(70,105))
 assert all(x['本版轮数']==x['历史轮数']=='10'for x in rows)
 assert len({ex for r in tests for ex in r['ids']})==40
 assert all(x['gate']==x['gate_allowed']and x['jobs_completed']==x['jobs_cpu_caliber'] for x in tests)
 for i,x in enumerate(tests,1):
  ar=read(D/'accepted'/f'fixed-idle-{i:03}.json')
  assert ar['results']==[[8,i,True]] and ar['verified']and ar['released'] and ar['formal']
  t=B/ar['directory'];assert read(t/'fixed-result.json')['executions']==x['ids']
  assert read(t/'physical-outcome.json')['strict_pass'] and read(t/'result.json')['loads']['idle']['rounds'][0]['steps']
  assert ar['kernel']==read(raw)['kernel']and ar['resources']==read(raw)['resources']
 v='双核v236';orig='Opt1+Opt2'
 labels=['Linux','Fair','Opt1','Opt2',orig,v]
 def val(i,k=v):return float(rows[i-70][k])
 def pct(i):return 100*(1-val(i)/val(i,orig))
 def fmt(i,k):return f"{val(i,k):.6f}"if i in (84,85)else f"{val(i,k):.3f}"
 def total(k):return sum(r[k]for r in tests)
 def judge(i,targets):
  r=rows[i-70]
  if r['方向']=='记录':return '记录'
  assert r['方向']in ['高优','低优']
  sign=1 if r['方向']=='高优'else -1
  gap=sign*val(i)-max(sign*val(i,k)for k in targets)
  return '持平'if abs(gap)<1e-9 else '领先'if gap>0 else '落后'
 hist=labels[1:-1]
 scores=collections.Counter(judge(i,hist) for i in range(70,105))
 a=['# 双核 v236 固定四步空闲正式结果','',
 '本组在没有额外干扰负载的条件下执行空载导航、抓取、携物导航和放置。只统计正式矩阵中已归档的 10 轮，不含资格试验，也不计入自然语言搬运。','',
 f"**严格通过 10/10，原联合 10/10。** 所有提交轮次的中位耗时从 {val(74,orig):.3f} 秒降至 {val(74):.3f} 秒，缩短 {pct(74):.1f}%。首动中位数缩短 {pct(76):.1f}%。严格通过样本的位置误差中位数下降 {pct(82):.1f}%。",'',
 '本版使用 2 个虚拟处理器，原联合使用 1 个，二者均使用 KVM 硬件虚拟化、4096 MiB 内存和原 3 秒求解上限。差值是整个版本和资源配置的合计效果，无法据此分离双核、内核策略和控制程序各自的贡献。','',
 '## 重点指标','',
 '各组各提交 10 轮。误差、单步耗时、导航与平滑度只在严格通过轮次上汇总。各组有效箱数依次为 8、10、10、9、10、10。首动从提交开始计时，直到首次观察到底盘移动超过 1 毫米，或偏航或关节变化超过 0.005 弧度。P50 为中位数，P99 为第 99 百分位，在这批小样本中按历史算法取最大值。','',
 '|指标|Linux|基础 StarryOS|Opt1|Opt2|原联合|双核 v236|对四组 StarryOS 最佳值|','|---|---:|---:|---:|---:|---:|---:|---|']
 for i in [70,71,74,75,76,77,82,83,84,85,86,87,88,97,99,101,103]:
  r=rows[i-70]
  a.append('|'+r['指标']+'（'+r['单位']+'）|'+'|'.join(fmt(i,k)for k in labels)+'|'+judge(i,hist)+'|')
 a+=['','## 哪些指标仍落后','',
 f"取四个历史 StarryOS 组中各指标的最佳值比较，35 项中有 {scores['领先']} 项领先、{scores['持平']} 项持平、{scores['落后']} 项落后，另有 {scores['记录']} 项仅记录。若干指标共享相同试次，不能视为独立的统计检验。Linux 单独作为参考。",'']
 for i in range(70,105):
  if judge(i,hist)=='落后':
   r=rows[i-70]
   refk=(min if r['方向']=='低优' else max)(hist,key=lambda k:val(i,k))
   a.append(f"- {r['指标']}为 {fmt(i,v)} {r['单位']}，历史最佳 {refk} 为 {fmt(i,refk)} {r['单位']}。")
 a+=['',
 '导航误差取两次导航结束时底盘与导航目标之间较大的平面距离，箱子与放置槽之间的最终误差另算。导航结果都在约 10 毫米附近，排名差异很小。平滑度采用底盘平面位置相对于时间的三阶差分，再求均方根。它对加减速变化与采样间隔均敏感，现有数据不能把差距归因于单一调度策略。','',
 f"严格通过样本中，抓取中位耗时减少 {val(99,orig)-val(99):.3f} 秒，放置减少 {val(103,orig)-val(103):.3f} 秒。单步的中位数不相加推算总时间。对照 Linux，本版所有提交轮次耗时中位数多 {val(74)-val(74,'Linux'):.3f} 秒，首动多 {val(76)-val(76,'Linux'):.3f} 秒。",'',
 '## 逐轮实测','',
 '|轮次|动作秒|首动秒|抬升毫米|双侧持物秒|释放后稳定秒|落点误差毫米|计费周期|超预算|控制期耗尽|','|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
 for r in tests:
  a.append('|'+str(r['round'])+'|'+'|'.join(f"{r[k]:.3f}" for k in ('elapsed_s','ttfm_s','lift_mm','held_s','settled_s','final_xy_mm'))+f"|{r['jobs_cpu_caliber']}|{r['jobs_over_budget']}|{r['ex'][0]}|")
 wall=(dt.datetime.fromisoformat(tests[-1]['end'])-dt.datetime.fromisoformat(tests[0]['start'])).total_seconds()
 a+=['',
 f"10 轮从首轮准备至末轮完成审计经过 {wall/60:.1f} 分钟，包含客机启动、预热与回收。表中动作耗时只覆盖四步工作流。每轮 14 项审计通过，共有 40 个独立执行号和 240 条成功的物理命令。{total('gate_allowed')}/{total('gate')} 次内核动作门控放行。",'',
 f"内核记录有 {total('jobs_completed')} 个反馈周期，{total('jobs_cpu_caliber')} 个按处理器时间计费，{total('jobs_wall_fallback')} 个回退墙钟，{total('jobs_over_budget')} 次超预算，另有 {total('jobs_over_suppressed')} 次超限抑制计数。控制期耗尽共 {sum(r['ex'][0]for r in tests)} 次。计费超预算与控制期耗尽统计口径不同，两种计数都不代表整轮失败。预留时段的耗尽计数保存在逐轮文件的 ex 第二项，区间可能重叠，不能视作独立任务失败数。",'',
 f"内核批量缺页处理映射 {total('sc_pf_pages')} 页，错误 {total('sc_pf_errors')} 次。计算线程迁移和恢复分别为 {total('smp_ai_moved')}、{total('smp_ai_restored')} 次，传感器线程为 {total('smp_sensor_relocated')}、{total('smp_sensor_restored')} 次，两类迁移失败合计 {total('smp_ai_failed')+total('smp_sensor_failures')} 次。",'',
 f"详见[完整 35 项历史对照]({ref.name})和[每轮执行号、时间和轨迹摘要及内核增量]({raw.name})。历史原联合的 35 项指标已从原始记录复算，两版均未发生严格失败。"]
 d=D
 cells=[r for r in read(W/'formal-matrix.json')['formal_cells'] if r['group']=='Opt1+Opt2']
 assert cells[8]['case']=='固定四步'and cells[8]['load']=='idle'
 import statistics as st
 pairs=[]
 for old in cells[8]['trials']:
  if not old['passed']:continue
  j=old['group_round'];ar=read(d/'accepted'/f'fixed-idle-{j:03}.json')
  new=read(B/ar['directory']/'fixed-result.json')
  assert new['group_round']==j and new['passed'] and ar['results']==[[8,j,True]]
  x={'轮次':j}
  for k,h in [('elapsed_s','整箱秒'),('ttfm_s','首动秒'),('final_xy_mm','落点毫米')]:
   x['原联合'+h]=old[k];x['双核'+h]=new[k]
  for m0,j0 in zip((old,new),('原联合','双核')):
   z=read(B/m0['directory']/'result.json')['loads']['idle']['rounds'][0]
   x[j0+'轨迹加加速度均方根']=z['rms_jerk_mps3']
   for step,tag in zip(z['steps'],('空载导航','抓取','携物导航','放置')):x[j0+tag+'秒']=step['elapsed_s']
  pairs.append(x)
 assert len(pairs)==10
 def wins(k):return sum(x['双核'+k]<x['原联合'+k] for x in pairs)
 def saving(k):return st.mean(x['原联合'+k]-x['双核'+k] for x in pairs)
 assert [wins(k)for k in ['整箱秒','首动秒','落点毫米','轨迹加加速度均方根']]==[8,7,7,5]
 assert [x['轮次']for x in pairs if x['原联合落点毫米']<x['双核落点毫米']]==[3,5,9]
 import io
 buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=list(pairs[0]),lineterminator=chr(10));w.writeheader();w.writerows(pairs)
 write_once(D/'固定四步空闲双方成功配对.csv',chr(0xfeff)+buf.getvalue())
 a+=['','## 对照原联合的相同十轮','',
 f"双核组有 8 轮整箱更快，7 轮首动更快。按同轮差值计算，每轮平均节省 {saving('整箱秒'):.3f} 秒，携物导航和放置分别节省 {saving('携物导航秒'):.3f} 和 {saving('放置秒'):.3f} 秒。该平均值与前文的中位数之差口径不同。",'',
 f"有 7 轮的落点误差更小，第 3、5、9 轮变大。轨迹加加速度均方根有 5 轮下降，但中位数从 {val(86,orig):.3f} 增至 {val(86):.3f} 米每三次方秒，未能稳定提升平滑度。空闲工况不能说明满载干扰下也会出现相同变化。",'',
 '[查看配对指标](固定四步空闲双方成功配对.csv)']
 write_once(D/'固定四步空闲正式对照.md','\n'.join(a)+'\n')
 print(scores,round(wall/60,2),[i for i in range(70,105) if judge(i,hist)=='落后'])
if __name__=='__main__':main()