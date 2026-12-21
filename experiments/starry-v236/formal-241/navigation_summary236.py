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

import statistics as st
D=C/'formal-241'
def main(load):
 assert load in ('idle','S4')
 prefix='单段导航-'+load+'-10轮';js=D/(prefix+'逐项核验.json');csvpath=D/(prefix+'对照.csv')
 u=read(js);r=u['rows'];tab=csvr(csvpath);v=read(C/'已锁版.json')
 assert u['kernel']==v['kernel']and u['resources']==v['resources'] and len(r)==10 and len(tab)==19
 assert len({x['execution']for x in r})==10 and all(x['passed']for x in r)
 orig=next(x['trials']for x in read(W/'formal-matrix.json')['formal_cells']if x['group']=='Opt1+Opt2'and x['case']=='单段导航'and x['load']==load)
 assert len(orig)==10 and all(o['passed']for o in orig)
 for i,x in enumerate(r,1):
  a=read(D/'accepted'/('motion-%03d.json'%(i+(0 if load=='S4'else 10))))
  assert a['released']and a['verified']and a['results']==[[23 if load=='S4' else 7,i,True]]and a['directory']==x['directory']and i==x['round']==orig[i-1]['round']
  assert x['execution']==read(B/x['directory']/'motion-identifiers.json')['execution_id']
  if load=='S4':assert x['pressure']['inside'] and all(all(w[k]>0 for k in ('cpu','planning','buffer','browser'))for w in x['pressure']['inside'])
 z=[c for x in r for c in x['cycles']]
 assert all(x['jobs']==len(x['cycles'])==x['delta']['jobs_completed']for x in r)
 def d(k):return sum(x['delta'][k]for x in r)
 def total(k):return sum(x[k]for x in r)
 def frac(k):return sum(c[k]for c in z)/sum(c['total_ms']for c in z)*100
 def vs(k):return sum(x['metric'][k]<y['measured'][k]for x,y in zip(r,orig))
 def val(i,k='双核v236'):return float(tab[i][k])
 def change(i,k='Opt1+Opt2'):
  a=val(i,k);b=val(i)
  return f"{a:.3f} 秒变为 {b:.3f} 秒，"+('缩短'if a>b else '增加')+f"{abs(1-b/a)*100:.1f}%"
 hdr='满载' if load=='S4'else '空闲'
 cols=['Linux','Fair','Opt1','Opt2','Opt1+Opt2','双核v236']
 report=[f'# 单段导航正式对照 · {hdr}','','**10 轮全部到达，执行号互不重复。** '+('干扰在每轮导航中均有重叠记录，涵盖处理器争用、后台规划、内存缓冲和原生网页。'if load=='S4'else'运行期间没有额外注入四类后台负载。')+f"以原联合为基准，本地耗时中位数由 {change(1)}。首动中位数由 {change(3)}。对照相同轮次，有 {vs('t_local_s')} 轮完成更快、{vs('ttfm_s')} 轮首动更快。",'',
 '本次使用双核 v236，原联合为单核，两版均为 4096 MiB 内存和 3 秒求解上限。原始差异包含版本和资源变化。首动从提交起算，本地耗时不包含客机启动与回收。本实验是底盘单段导航，终点误差只对应底盘，不能代替搬运落点误差。','',
 '## 实测比较','',
 '|指标|Linux|基础 StarryOS|Opt1|Opt2|原联合|双核 v236|','|---|---:|---:|---:|---:|---:|---:|']
 for row in tab:report.append('|'+row['指标']+'（'+row['单位']+'）|'+'|'.join(('%.3f'%float(row[k])if row['单位']!='次'else str(int(float(row[k]))))if row[k]else '缺测'for k in cols)+'|')
 share=sum(c['total_ms']>20 for c in z)
 report+=['','P50 指中位数，P99 按历史算法取排序后第 99 百分位向上取整。每个试次等权汇总导航时间，每个实测反馈周期等权汇总反馈时延。早期三组没有同口径逐周期数据。','',
 f"**完成导航与按时反馈分开判定。** 共 {len(z)} 个已完成反馈周期，{share} 个超过 20 毫秒，另有 {sum(c['skipped'] for c in z)} 个计划时隙被跳过。反馈从计划释放至完成的中位数为 {val(13):.3f} 毫秒，原联合 {val(13,'Opt1+Opt2'):.3f} 毫秒。跳过的时隙不进入已完成周期的响应时间分母。",'',
 f"按各段实测时长求和，命令读取占反馈总时长的 {frac('cmd_ms'):.2f}%，状态持久化占 {frac('store_ms'):.2f}%，等待线程从计划释放到开跑占 {frac('wake_ms'):.2f}%。分段时间包含等待，仅凭这组时长无法确定具体由网络、存储或锁中的哪一项引起。历史表的“三线程处理器用量”沿用原名，按反馈线程、读取操作和持久化操作的处理器时间相加。本次 {sum(c['cmd_thread']==c['store_thread']for c in z)} 个周期的后两项共享线程编号，三个分量不等于三个独立线程。",'',
 f"核验 {total('frames')} 帧，最大终点位置误差 {max(x['endpoint_mm']for x in r):.6f} 毫米。内核门控放行 {total('gate_allowed')}/{total('gate')}，反馈处理器时间计费 {d('jobs_cpu_caliber')}/{d('jobs_completed')}，回退墙钟 {d('jobs_wall_fallback')} 次，超处理器预算 {d('jobs_over_budget')} 次，控制期耗尽 {total('control_exhaustions')} 次。时间预算按实际占用处理器的时长计费，可以在没有超预算的情况下超过反馈期限。",'',
 f"计算线程迁移和恢复各为 {d('smp_ai_moved')}、{d('smp_ai_restored')} 次。传感器线程迁移、恢复分别为 {d('smp_sensor_relocated')}、{d('smp_sensor_restored')} 次。两类迁移失败合计 {d('smp_ai_failed')+d('smp_sensor_failures')} 次，批量缺页映射 {d('sc_pf_pages')} 页，出错 {d('sc_pf_errors')} 次。",'',
 '|轮次|本地秒|首动秒|终点误差毫米|采样帧|完成周期|超过20毫秒|跳过时隙|','|---:|---:|---:|---:|---:|---:|---:|---:|']
 for x in r:report.append(f"|{x['round']}|{x['metric']['t_local_s']:.3f}|{x['metric']['ttfm_s']:.3f}|{x['endpoint_mm']:.6f}|{x['frames']}|{x['jobs']}|{sum(c['total_ms']>20 for c in x['cycles'])}|{sum(c['skipped']for c in x['cycles'])}|")
 report+=['',f'[19 项指标原始对照]({csvpath.name}) · [执行号、内核计数和逐周期时间]({js.name})']
 final=D/(prefix+'正式对照.md');data='\n'.join(report)+'\n'
 if final.exists():assert final.read_text()==data
 else:
  with final.open('x')as h:h.write(data)
 print(final.name,report[2],len(z),share,round(frac('cmd_ms')+frac('store_ms'),2))
if __name__=='__main__':
 for load in ('S4','idle'):
  if (D/('单段导航-'+load+'-10轮逐项核验.json')).exists():main(load)
