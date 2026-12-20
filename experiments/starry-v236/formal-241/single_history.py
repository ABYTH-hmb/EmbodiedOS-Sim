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
hist=csvr(C/'v195a五组对照.csv')
heads=['Linux','Fair','Opt1','Opt2','Opt1+Opt2','v172c','v195a']
records=s['language208']['records'];assert len(records)==5
rows=[];ids=set()
for i,r in enumerate(records,1):
 q=read(d/'accepted'/('single-idle-%03d.json'%i));t=B/q['directory']
 assert q['results']==[[37,i,True]] and r['passed'] and q['directory']==r['directory'] and q['released'] and q['verified'] and q['formal']
 assert not ids.intersection(r['executions']);ids.update(r['executions'])
 b,=r['boxes'];v=read(t/'box-01/transport/round-01/result.json')['s3_live_ai'];assert v['metering']['calls']==b['model_calls'] and b['model_calls']>0
 rows.append([b['elapsed_s'],v['ttfm_s'],v['ttfp_s'],b['final_xy_mm'],b['model_calls'],v['metering']['total_tokens'],1000*b['max_lift_m'],b['held_s'],b['settled_s']])
assert len(ids)==20
vals=[100,100*sum(x[0]>600 for x in rows)/len(rows)]+[z for col in zip(*rows)for z in (statistics.median(col),max(col))]
assert len(vals)==len(hist)==20
score=collections.Counter();out=[];lines=[]
for h,v in zip(hist,vals):
 flag='记录'
 if h['方向']!='记录':
  xs=[float(h[k]) for k in heads]
  m=1 if h['方向']=='高优' else -1;best=max(m*x for x in xs[1:5]);y=m*v-best
  flag='持平' if abs(y)<1e-8 else '领先' if y>0 else '落后';score[flag]+=1
  lines.append('|'+h['指标'].replace('严格通过箱 ','')+' '+h['单位']+'|'+'|'.join('%.3f'%x for x in xs+[v])+'|'+flag+'|')
 out.append({**{k:h[k] for k in ['行号','指标','单位','方向']+heads},'正式双核v236':v,'相对四组最佳':flag})
savecsv(d/'正式单箱五组对照.csv',out)
md=['# 正式空闲单箱与五组历史对照','',now()+'。双核 v236 实跑 DeepSeek Flash，5 轮均通过，20 个独立执行号。按历史 284 至 303 行的同一口径，时间与误差仅统计严格通过箱。P50 为中位数，P99 在本样本量取最大观测值。首动和首个方案均从提交指令起计。','',f"相对四个历史 StarryOS 组逐项最佳，领先 {score['领先']} 项，持平 {score['持平']} 项，落后 {score['落后']} 项。另有 10 个记录项见 CSV。Linux 仅作参考。Fair 为基础组，原联合为历史 Opt1+Opt2。历史 Opt1 求解预算有差异，单核与双核资源不同，各组成功箱数也不同，不能据此推断单一内核修改的因果效果。",'','|指标|Linux|Fair|Opt1|Opt2|原联合|单核 v172c|原双核 v195a|双核 v236 正式|对四组最佳|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---|',*lines,'','历史对照来自上级目录 v195a五组对照.csv。正式逐轮核验见 [正式单箱-5.md](正式单箱-5.md)，完整指标见 [正式单箱五组对照.csv](正式单箱五组对照.csv)。']
(d/'正式单箱五组对照.md').write_text('\n'.join(md)+'\n')
print(score)
for h in out[:10]:print(h['指标'],round(h['正式双核v236'],4),h['相对四组最佳'])
