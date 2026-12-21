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


d=C/'formal-241';pairs=[];events=[]
for n in range(1,6):
 f=d/'accepted'/('chain-s4-%03d.json'%n)
 if not f.exists():break
 q=read(f);assert q['verified'] and q['formal'] and q['released'] and q['results'][0][:2]==[25,n]
 t=B/q['directory'];p=t/'v209a-reviewed.json'
 if not p.exists():
  print(n,'缺少专项复核，请检查单独归档');continue
 a=read(p);assert a['pair']==n
 if not q['results'][0][2] and 'tools' not in a:
  pairs.append(dict(pair=n,strict=False,checks='缺测',bad='缺测',intervals='缺测',minimum=None,max_age=None,count_ok='缺测',directory=t.name))
  continue
 xs=a['tools']
 for j,e in enumerate(xs,1):
  events.append(dict(pair=n,record=j,**{k:e[k] for k in ['box','task','sequence','age_ms','body_ms','parts','send_ms','observed_min_gap_ms','below_3_9_ms','original_gap_test']}))
 bad=sum(not e['original_gap_test'] for e in xs)
 assert (bad==0)==a['extra_diagnostic_3_9ms']
 pairs.append(dict(pair=n,strict=q['results'][0][2],checks=len(xs),bad=bad,intervals=sum(x['below_3_9_ms']for x in xs),minimum=min(x['observed_min_gap_ms'] for x in xs),max_age=max(x['age_ms']for x in xs),count_ok=a['extra_diagnostic_28_observations'],directory=t.name))
if pairs:
 n=len(pairs)
 savecsv(d/f'满载分块事件-{n}.csv',events)
 lines=['# 满载双箱分块传输补充诊断','',now()+'。来自每对 v209a-reviewed.json 中的工具传输记录。按审查记录逐条统计。同一箱同一序号可能有多条记录，不能视作独立执行。此处的 3.9 毫秒是额外的分块间隔检查下限，不能替代正式门控或整对判定。','', '| 对 | 正式通过 | 记录数 | 间隔未通过记录 | 低于下限的间隔数 | 最短间隔 ms | 记录最大帧龄 ms | 28 次观测诊断通过 |','|---|---|---:|---:|---:|---:|---:|---|']
 for r in pairs:
  if r['minimum'] is None:
   lines.append(f"| {r['pair']} | False | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 | 缺测 |")
   continue
  lines.append('| {pair} | {strict} | {checks} | {bad} | {intervals} | {minimum:.3f} | {max_age:.3f} | {count_ok} |'.format(**r))
 (d/f'满载分块诊断-{n}.md').write_text('\n'.join(lines)+'\n')
 print('\n'.join(lines[6:]))
