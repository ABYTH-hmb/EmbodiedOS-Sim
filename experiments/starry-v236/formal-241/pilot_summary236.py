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
D=C/'formal-241'
def once(p,data):
 if p.exists():assert p.read_text()==data
 else:
  with p.open('x')as f:f.write(data)
def main():
 n=len(list((D/'accepted').glob('pilot-drop-*.json')))
 assert 8<=n<=10
 stem=f'断线重连正式-{n}轮'
 a=read(D/(stem+'逐项核验.json'));r=a['rows'];v=read(C/'已锁版.json')
 assert a['kernel']==v['kernel']and a['resources']==v['resources'] and len(r)==n
 assert len({k for x in r for k in x['ids']})==n*4
 h=csvr(D/(stem+'九项对照.csv'));assert len(h)==9
 older=csvr(Doc/'Opt1+Opt2_五组完整差距表.csv')
 hist={x['行号']:x for x in older if x['行号']in {str(i)for i in range(309,318)}}
 cols=['Linux','Fair','Opt1','Opt2','Opt1+Opt2'];cur='双核v236'
 prior=next(x['trials']for x in read(W/'formal-matrix.json')['formal_cells']if x['group']==cols[-1]and x['case']=='F2 运行中断线重连')
 prior=sorted(prior,key=lambda x:x['group_round'])[:n]
 assert len(prior)==n and all(x['passed']for x in prior)
 assert [x['round']for x in r if not x['passed']]==[7]
 assert all(x['injected']and x['original_grasp']and x['duplicate_violations']==0 and x['physical_trace']['released']and x['physical_trace']['bilateral_raised']>0 for x in r)
 for i,x in enumerate(r,1):
  ack=read(D/'accepted'/f'pilot-drop-{i:03}.json')
  assert x['round']==i==prior[i-1]['group_round']and ack['results']==[[36,i,x['passed']]] and ack['verified']and ack['released'] and ack['kernel']==v['kernel'] and ack['resources']==v['resources']
  assert read(B/ack['directory']/'measurement.json')['executions']==x['ids']
 def med(k,rr=r):return statistics.median(x[k] for x in rr)
 def tot(k):return sum(x[k]for x in r)
 def ph(k):return sum(x['physical_trace'][k]for x in r)
 def cmp(x,k):return float(x[k])
 def fmt(x,k):return ('%.6f'if int(x['行号'])in (314,315)else '%.3f')%cmp(x,k)
 for i,x in enumerate(h,309):
  assert int(x['行号'])==i and all(math.isclose(cmp(x,k),cmp(hist[str(i)],k),rel_tol=1e-8)for k in cols)
  assert int(x['本版统计样本数'])==(n if i<316 else n-1)
  assert int(x['本版严格通过'])==n-1
  if i<312:assert cmp(x,cur)==100
  else:
   key='reconnect_s'if i<314 else 'map_error_mm'if i<316 else 'final_xy_mm'
   vals=[p[key] for p in r if i<316 or p['passed']]
   assert (statistics.median(vals)if i%2==0 else max(vals))==cmp(x,cur)
 scores=collections.Counter(x['对四组最佳']for x in h)
 pairs=[{'轮次':i,'本版严格通过':int(x['passed']),'本版物理完成':1,'原联合整箱秒':p['duration_s'],'本版整箱秒':x['elapsed_s'],'原联合重连秒':p['reconnect_s'],'本版重连秒':x['reconnect_s'],'原联合落点毫米':p['final_xy_mm'],'本版实测落点毫米':x['final_xy_mm'],'本版抓取执行号':x['grasp']}for i,(p,x)in enumerate(zip(prior,r),1)]
 buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=list(pairs[0]),lineterminator=chr(10));w.writeheader();w.writerows(pairs)
 once(D/(stem+'原联合逐轮.csv'),chr(0xfeff)+buf.getvalue())
 paired=sum(p['本版整箱秒']<p['原联合整箱秒']for p in pairs)
 both=[i for i,x in enumerate(r)if x['passed']]
 succ=[r[i]for i in both];prev=[prior[i]for i in both]
 lines=[f"# F2 断线重连实验 · 双核 v236 已归档 {n}/10 轮",'',
 f"**严格通过 {n-1}/{n}，物理完成 {n}/{n}。** 全部 {n} 轮在抓取执行中实际断线并重连，均由原抓取继续完成。共 {4*n} 个不同的动作执行号。第 7 轮夹爪张开命令不完整，两条离线采集事件各在历史记录中匹配两次，严格失败。没有重复执行整次抓取。详见[第七轮复核](断线重连第七轮失败复核.md)。",'',
 '本实验使用空闲负载、真实 DeepSeek Flash 规划、StarryOS 双核、4096 MiB 内存、KVM 硬件虚拟化与原 3 秒求解上限。原联合为单核，差值不能单独归因于内核优化。第 5 轮有一次在联网预检阶段退出，未登记正式作业，未执行模型调用与物理动作，已[单独留档](preflight-pilot005-01/recovery.json)。','',
 '## 同轮对照','',
 f"取双方已执行的前 {n} 轮，双核有 {paired} 轮整箱耗时更短。整箱中位数由 {med('duration_s',prior):.3f} 秒变为 {med('elapsed_s'):.3f} 秒。双核首次方案与首次动作的中位时间分别为 {med('ttfp_s'):.3f}、{med('ttfm_s'):.3f} 秒。该组有主动故障注入，不能替代无故障自然语言结果。",'',
 f"仅取双方均严格成功的 {len(succ)} 轮，原联合与双核的落点误差中位数分别为 {med('final_xy_mm',prev):.3f} 和 {med('final_xy_mm',succ):.3f} 毫米。若保留第 7 轮的实际落点，双核全部物理完成箱中位误差为 {med('final_xy_mm'):.3f} 毫米。",'',
 '## 历史九项指标','',
 ('逐项与四个历史 StarryOS 组的最佳值比较，'+str(scores['领先'])+' 项领先，'+str(scores['持平'])+' 项持平，'+str(scores['落后'])+' 项落后。Linux 仅作参考。'if n==10 else '双核组还有未完成轮次，历史各组展示完整记录，暂不判定总排名。'),'',
 '|指标|Linux|基础 StarryOS|Opt1|Opt2|原联合|双核 v236|本版样本数|对四组最佳|','|---|---:|---:|---:|---:|---:|---:|---:|---|']
 for x in h:lines.append('|'+x['指标']+'（'+x['单位']+'）|'+'|'.join(fmt(x,k)for k in cols+[cur])+'|'+x['本版统计样本数']+'|'+x['对四组最佳']+'|')
 lines+=['','P50 为中位数，P99 是按历史算法向上取整的第 99 百分位，本批等于最大值。登记数包括历史补轮。基础 StarryOS 与 Opt1 各登记 11 次，Opt2 登记 10 次但实际注入 9 次。地图误差取检查点记录，历史版本的时间对齐方式有差异。原联合与双核落点统计只含严格通过样本。原执行完成只检查断线前的抓取是否完成，整轮严格通过还要求夹爪、回报等审计全部合格。','',
 '## 逐轮观测','',
 '|轮次|严格|重连秒|首案秒|首动秒|整箱秒|抬升毫米|双侧持物秒|释放后稳定秒|落点毫米|计费周期|超预算|控制期耗尽|','|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
 for x in r:
  lines.append('|'+str(x['round'])+'|'+('通过'if x['passed']else '失败')+'|'+'|'.join('%.3f'%x[k]for k in ['reconnect_s','ttfp_s','ttfm_s','elapsed_s','lift_mm','held_s','released_s','final_xy_mm'])+'|'+'|'.join(str(x[k])for k in ['jobs_cpu_caliber','jobs_over_budget','control_exhaustions'])+'|')
 lines+=['',f"共复核 {ph('samples')} 帧，其中 {ph('bilateral_raised')} 帧同时满足双侧接触并抬升至少 80 毫米。内核动作门控放行 {tot('gate_allowed')}/{tot('gate')}。反馈完成 {tot('jobs_completed')} 周期，按处理器时间计费 {tot('jobs_cpu_caliber')}，墙钟回退 {tot('jobs_wall_fallback')}。超预算 {tot('jobs_over_budget')} 次、控制周期耗尽 {tot('control_exhaustions')} 次，两项计数可能重叠。",'',
 f"批量缺页处理映射 {tot('sc_pf_pages')} 页，出错 {tot('sc_pf_errors')} 次。计算线程迁移和恢复分别为 {tot('smp_ai_moved')} 与 {tot('smp_ai_restored')} 次，传感器线程为 {tot('smp_sensor_relocated')} 与 {tot('smp_sensor_restored')} 次，迁移失败共 {tot('smp_ai_failed')+tot('smp_sensor_failures')} 次。视觉帧拒绝 {tot('vision_frame_rejects')} 次。",'',
 f"[逐轮物理与内核证据]({stem}逐项核验.json) · [同轮配对]({stem}原联合逐轮.csv) · [九项对照原值]({stem}九项对照.csv)"]
 once(D/(stem+'对照.md'),'\n'.join(lines)+'\n')
 print(stem, scores,paired,med('final_xy_mm',prev),med('final_xy_mm',succ))
if __name__=='__main__':main()
