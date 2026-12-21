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
 ref=[v for v in csvr(refpath)if v['章节'].startswith('A2')and v['负载']=='S4']
 assert [int(x['行号'])for x in ref]==list(range(157,180))
 data={};sources={}
 for g,fold in zip(keyset[:3],['L0-formal','D2-fair-formal','D2-opt1-formal']):
  p=Doc/'evidence/d2-first-three'/fold;first=p/'exp_a_resident/result.json';second=p/'exp_a_supplement_resident/result.json'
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
  if x['load']!='S4' or c not in names or g not in keyset[3:]:continue
  assert (g,c) not in data and len(x['trials'])==30
  data[g,c]={v['group_round']:(v['passed'],v['elapsed_s'],v['api_status']=='succeeded' and v['functional_verified'],v['invocation']) for v in x['trials']}
  sources[g,c]=str(W/'formal-matrix.json')
 assert len(data)==35
 for g in keyset:
  for row in ref:
   if row['行号']=='179':value=sum(summarize(data[g,c])['各自验收'] for c in names)/7
   else:
    c,k=row['指标'].split(' ',1);value=summarize(data[g,c])[k]
   assert math.isclose(value,float(row[g]),rel_tol=1e-8,abs_tol=1e-9),(g,row['行号'],value,row[g])
 return ref,data,sources
def main(n):
 assert 0<=n<=5
 ref,data,sources=reference();labels=keyset+['v236'];avail=names[:n]if n<=4 else names
 print('history',len(ref),len(data),sum(len(r)for r in data.values()))
 idle=csvr(D/'空闲能力-前36目录已满30轮项目对照.csv')
 oldref=[r for r in csvr(refpath)if r['章节'].startswith('A3')]
 assert len(oldref)==7
 for x in oldref:
  c=x['指标'].split()[0]
  for g in keyset:
   baseline,=[float(y[g])for y in idle if y['指标']==c+' 返回 P99']
   assert math.isclose(summarize(data[g,c])['返回 P99']/baseline,float(x[g]),rel_tol=1e-8)
 if not n:return
 p=D/f'满载能力-前{min(4,n)}目录逐调用核验.csv';rows=csvr(p)
 q=D/'满载能力-补充三项与辅助定位逐调用核验.csv'
 if n==5:
  supplement=csvr(q);assert len(supplement)==240 and sum(r['case']=='LocateObject' and r['auxiliary']=='True'for r in supplement)==60
  rows+=[r for r in supplement if r['case'] in names[4:]]
 for c in avail:
  extra=c in names[4:]
  control=data['Opt1+Opt2',c]
  for g in ['原联合','v236']:
   selected=[r for r in rows if r['case']==c and r['group']==g];assert len(selected)==30
   a={}
   for x in selected:
    i=int(x['ordinal'])
    y=float(x['api_s'if extra else 'host_s']);ok=x['passed'if extra else 'window_verified']=='True'
    assert x['invocation'] and y>0
    a[i]=(ok,y,True,x['invocation'])
    if g=='原联合':
     assert x['invocation']==control[i][3] and math.isclose(y,control[i][1],abs_tol=1e-10) and ok==control[i][0]
   if g=='v236':
    data[g,c]=a;sources[g,c]=str(q if extra else p)
 out=[];pairs=[]
 for x in ref+oldref:
  wide=x['行号']=='179'
  if wide:
   if n!=5:continue
   vals={g:sum(summarize(data[g,c])['各自验收']for c in names)/7 for g in labels}
  else:
   c,k=x['指标'].split(' ',1)
   if c not in avail:continue
   if k.endswith('退化比'):
    base,=[y for y in idle if y['指标']==c+' 返回 P99']
    vals={g:summarize(data[g,c])['返回 P99']/float(base[g]) for g in labels}
   else:vals={g:summarize(data[g,c])[k]for g in labels}
  y={s:x[s]for s in ('行号','指标','单位','方向')};y.update(vals)
  for g in keyset:
   delta=vals['v236']-vals[g];y['双核减'+g]=delta
   y['对'+g]='各自口径' if (wide or k=='各自验收')and g in keyset[:3] else '持平' if delta==0 else '领先' if (delta<0)==(x['方向']=='低优') else '落后'
  out.append(y)
 for c in avail:
  for g in labels:
   for i,x in sorted(data[g,c].items()):
    pairs.append(dict(group=g,case=c,ordinal=i,own_pass=x[0],elapsed_s=x[1],functional=x[2],invocation=x[3]or '',source=sources[g,c]))
 title=D/f'满载能力-前{n}目录正式对照'
 table(title.with_suffix('.csv'),out);sample=title.with_name(title.name+'-逐轮.csv');table(sample,pairs)
 lines=[f'# 满载单能力正式对照（前 {n} 个目录）','',
 '每项 30 次，包含原始失败。前四项用主机发起至观察到返回的时间。夹爪、候选和姿态按原补充协议使用接口报告的 elapsed_s，辅助定位不重复计数。P50 为中位数，P99 在 30 次中取最长一次。退化比等于同组满载 P99 除以空闲 P99，数值低只代表相对放大较少。比较绝对性能应同时查看两项原始用时。','',
 '当前双核 v236 对四个单核 StarryOS 对照，Linux 只作参考。前三组读取常驻负载的 resident 目录，其内部键名仍为 idle。四路压力包括处理器争用、图像缓冲占用、后台规划和原生网页。各自验收保留历史判据，前三组缺少相同的内核及逐调用负载检查。功能成功与严格验收分开报告。','',
 '| 原行号 | 指标 | 单位 | Linux | Fair | Opt1 | Opt2 | 原联合 | v236 | 相对原联合 |',
 '|---|---|---|---:|---:|---:|---:|---:|---:|---|']
 for x in out:
  values=' | '.join(f'{x[g]:.6f}'.rstrip('0').rstrip('.')for g in labels)
  lines.append(f"| {x['行号']} | {x['指标']} | {x['单位']} | {values} | {x['对Opt1+Opt2']} |")
 links=f"[全精度数值与差值]({title.name}.csv) · [各轮来源]({sample.name}) · [逐调用核查]({p.name}) · [空闲对照](空闲能力-前36目录已满30轮项目对照.md)"
 if n==5:links+=f" · [补充三项与辅助定位]({q.name})"
 lines+=['',links,'','独立试次按序号并列，未记录的历史执行编号留空。']
 once(title.with_suffix('.md'),chr(10).join(lines)+chr(10));print(len(out),len(pairs));print(chr(10).join(lines[9:-4]))
if __name__=='__main__':main(int(sys.argv[1]))
