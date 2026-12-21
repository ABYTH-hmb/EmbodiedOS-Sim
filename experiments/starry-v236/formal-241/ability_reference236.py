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


refpath=C.parent/'EmbodiedOS-Sim_五组实验与优化复验全指标_A-F_20261219_数据.csv'
names=['GetRobotState','CaptureRGBD','LocateObject','PlanRoute','SetOpening','GenerateCandidates','MoveToPosture']
def summarize(a):
 assert len(a)==30 and sorted(a)==list(range(1,31))
 h=list(a.values());assert all(v[1]>0 and math.isfinite(v[1])for v in h)
 return {'各自验收':100*sum(v[0]for v in h)/30,'返回 P50':st.median(v[1]for v in h),'返回 P99':max(v[1]for v in h),'功能成功':100*sum(v[2] for v in h)/30}
def reference():
 ref=[v for v in csvr(refpath)if v['章节'].startswith('A1')and v['负载']=='idle']
 assert [int(x['行号'])for x in ref]==list(range(42,65))
 data={};sources={}
 for g,fold in zip(keyset[:3],['L0-formal','D2-fair-formal','D2-opt1-formal']):
  p=Doc/'evidence/d2-first-three'/fold;first=p/'exp_a/result.json';second=p/'exp_a_supplement/result.json'
  q=read(first)['s1_abilities']['idle']['cases']
  for k,z in q.items():
   c=k.split('.')[-1];assert z['iters']==len(z['samples'])==30
   data[g,c]={x['iter']:(x['ok'],x['elapsed_s'],x['status']=='succeeded',None)for x in z['samples']}
   sources[g,c]=str(first)
  r=read(second)['loads']['idle']
  for c in names[4:]:
   data[g,c]={x['round']:(x['status']=='succeeded',x['elapsed_s'],x['status']=='succeeded',x['debug_id'])for x in r if x['task']==c}
   sources[g,c]=str(second)
 for x in read(W/'formal-matrix.json')['formal_cells']:
  c=x['case'];g=x['group']
  if x['load']!='idle' or c not in names or g not in keyset[3:]:continue
  assert (g,c) not in data and len(x['trials'])==30
  data[g,c]={v['group_round']:(v['passed'],v['elapsed_s'],v['status']=='succeeded' and v.get('observation_ok',True),v['invocation']) for v in x['trials']}
  sources[g,c]=str(W/'formal-matrix.json')
 assert len(data)==35
 for g in keyset:
  for row in ref:
   if row['行号']=='64':value=sum(summarize(data[g,c])['各自验收'] for c in names)/7
   else:
    c,k=row['指标'].split(' ',1);value=summarize(data[g,c])[k]
   assert math.isclose(value,float(row[g]),rel_tol=1e-8,abs_tol=1e-9),(g,row['行号'],value,row[g])
 return ref,data,sources
def main(n):
 ref,data,sources=reference()
 assert 6<=n<=36
 p=D/f'空闲能力-前{n}目录逐项复核.csv';rows=csvr(p)
 avail=[]
 for c in names:
  q=[v for v in rows if v['case']==c]
  if len(q)<30:continue
  assert len(q)==30
  a={}
  for x in q:
   i=int(x['ordinal']);r=read(x['source']);old=data['Opt1+Opt2',c][i]
   assert sha(x['source'])==x['sha256'] and old[3]==x['prior_invocation'] and math.isclose(old[1],float(x['prior_elapsed_s']),abs_tol=1e-10)
   a[i]=(r['passed'],r['elapsed_s'],r['status']=='succeeded'and r.get('observation_ok',True),r['invocation'])
  data['v236',c]=a;avail.append(c);sources['v236',c]=str(p)
 out=[];pairs=[];labels=keyset+['v236']
 for row in ref:
  wide=row['行号']=='64'
  if wide:
   if len(avail)<7:continue
   c='全部';k='各自验收'
  else:
   c,k=row['指标'].split(' ',1)
   if c not in avail:continue
  vals={g:(sum(summarize(data[g,a])['各自验收']for a in names)/7 if wide else summarize(data[g,c])[k])for g in labels}
  y={s:row[s] for s in ('行号','指标','单位','方向')};y.update(vals)
  for g in keyset:
   delta=vals['v236']-vals[g];y['双核减'+g]=delta
   y['对'+g]='各自口径' if (wide or k=='各自验收')and g in keyset[:3] else '持平' if delta==0 else '领先' if (delta<0)==(row['方向']=='低优') else '落后'
  out.append(y)
 for c in avail:
  for g in labels:
   for i,x in sorted(data[g,c].items()):
    pairs.append(dict(group=g,case=c,ordinal=i,own_pass=x[0],elapsed_s=x[1],status_ok=x[2],invocation=x[3] or '',source=sources[g,c]))
 title=D/f'空闲能力-前{n}目录已满30轮项目对照'
 table(title.with_suffix('.csv'),out);sample=title.with_name(title.name+'-逐轮.csv');table(sample,pairs)
 lines=[f'# 空闲单能力正式对照（前 {n} 个目录）','',
 '仅展示当前双核组已有 30 轮正式归档的能力。每项均回查历史五组的 30 轮原始记录，并核对五组全指标表第 42 至 64 行。历史 StarryOS 版本均为单核，Linux 仅作参考。原联合指历史 Opt1+Opt2，当前双核为 v236。','',
 '返回时间来自各次调用的 elapsed_s，单位为秒，越低越好。P50 取中位数。P99 采用向上取整的秩次，在 30 轮中取最长一次，保留极端值。百分比越高越好。各自验收含各版本原有的要求，前三组没有同规格的内核参与检查。采集功能成功检查接口成功和该组已有的观测条件。','',
 '| 原行号 | 指标 | 单位 | Linux | Fair | Opt1 | Opt2 | 原联合 | 当前双核 | 相对原联合 |',
 '|---|---|---|---:|---:|---:|---:|---:|---:|---|']
 for x in out:
  values=' | '.join(f'{x[g]:.6f}'.rstrip('0').rstrip('.')for g in labels)
  lines.append(f"| {x['行号']} | {x['指标']} | {x['单位']} | {values} | {x['对Opt1+Opt2']} |")
 lines+=['',f"[全精度数值与差值]({title.name}.csv) · [原始来源与各轮时间]({sample.name}) · [本轮目录清单]({p.name})",'','逐轮清单的执行号只填写原始记录中可核实的值。早期记录没有执行号的地方留空。不同版本独立运行，按同一轮号列出仅便于核查。']
 once(title.with_suffix('.md'),'\n'.join(lines)+'\n');print(len(out),len(pairs));print('\n'.join(lines[9:-4]))
if __name__=='__main__':main(int(sys.argv[1]))
