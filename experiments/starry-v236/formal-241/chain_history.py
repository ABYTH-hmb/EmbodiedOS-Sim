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


d=C/'formal-241';s=read(P/'state.json')
src=next(C.parent.glob('*五组实验与优化复验全指标*数据.csv'));hist=[x for x in csvr(src)if 220<=int(x['行号'])<=243]
def full(k):
 rs=s['chain%da'%k]['records'];assert [r['pair']for r in rs]==list(range(1,6))
 rows=[];ids=set()
 for r in rs:
  t=B/r['directory'];f=t/('v%da-reviewed.json'%k);q=read(f)
  if k==209:
   z=read(d/'accepted'/('chain-s4-%03d.json'%r['pair']))
   assert z['results']==[[25,r['pair'],r['passed']]] and z['released'] and z['formal'] and z['verified'] and z['kernel'].startswith('5541b1886edefa4f') and t.name==z['directory']
  assert sha(f)==r['review_sha'] and len(q['boxes'])==len(r['boxes']) and sum(x['passed'] for x in q['boxes'])==r['strict']
  for i,x in enumerate(q['boxes'],1):
   if not x['passed']:continue
   b=r['boxes'][i-1];v=read(t/('box-%02d'%i)/'transport/round-01/result.json')['s3_live_ai']
   assert v['metering']['calls']==b['model_calls'] and b['model_calls']>0 and not ids.intersection(b['execution_ids'])
   ids.update(b['execution_ids'])
   rows.append([b['elapsed_s'],v['ttfm_s'],v['ttfp_s'],b['final_xy_mm'],b['model_calls'],v['metering']['total_tokens'],1000*b['max_lift_m'],b['held_s'],b['settled_s']])
 assert len(ids)==4*len(rows)
 return [20*sum(r['strict']==2 for r in rs),10*len(rows),10*sum(r['physical'] for r in rs),10*sum(len(r['boxes']) for r in rs),statistics.mean(r['prefix']for r in rs),100*sum(x[0]>600 for x in rows)/len(rows)]+[z for col in zip(*rows)for z in (statistics.median(col),max(col))]
def report():
 heads=['Linux','Fair','Opt1','Opt2','Opt1+Opt2'];single,dual,formal=[full(k) for k in (190,203,209)]
 assert all(len(a)==24 for a in (hist,single,dual,formal))
 score=collections.Counter();out=[];lines=[]
 for h,p,q,v in zip(hist,single,dual,formal):
  flag='记录'
  if h['方向']!='记录':
   xs=[float(h[k]) for k in heads];m=1 if h['方向']=='高优' else -1;y=m*v-max(m*x for x in xs[1:])
   flag='持平' if abs(y)<1e-8 else '领先' if y>0 else '落后';score[flag]+=1
   lines.append('|'+h['指标'].replace('严格通过箱 ','')+' '+h['单位']+'|'+'|'.join('%.3f'%x for x in xs+[p,q,v])+'|'+flag+'|')
  out.append({**{k:h[k]for k in ['行号','指标','单位','方向']+heads},'单核v190a':p,'原双核v203a':q,'正式双核v236':v,'相对四组最佳':flag})
 savecsv(d/'正式满载双箱五组对照.csv',out)
 md=['# 正式满载双箱与五组历史对照','',now()+f'。共 5 对 10 个箱位。按历史 220 至 243 行口径，整对通过率 {formal[0]:.0f}%，严格通过箱位 {formal[1]:.0f}%，物理完成 {formal[2]:.0f}%。时间和误差仅统计严格通过箱，P50 为中位数，P99 在本样本量取最大观测值。连续完成前缀按每对从起点依次完成的动作数取平均。','',f"相对四个历史 StarryOS 组逐项最佳，领先 {score['领先']} 项，持平 {score['持平']} 项，落后 {score['落后']} 项。另有 10 个记录项见 CSV。Linux 仅参考，Fair 为基础组。历史 Opt1 求解预算有差异，单核、双核资源不同。各组成功箱数不同，本表与仅对比同序整对通过的数据口径不同。",'','|指标|Linux|Fair|Opt1|Opt2|原联合|单核 v190a|原双核 v203a|双核 v236 正式|对四组最佳|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---|',*lines,'','历史来源 '+src.name+'。详见 [完整 24 项](正式满载双箱五组对照.csv)。']
 (d/'正式满载双箱五组对照.md').write_text('\n'.join(md)+'\n')
 print(score)
if __name__=='__main__':report()
