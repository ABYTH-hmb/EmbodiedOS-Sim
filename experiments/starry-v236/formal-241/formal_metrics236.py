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
G=refpath
def compute():
 d=C/'formal-241'
 import csv
 old={int(x['行号']):x for x in csvr(G)}
 series=['StarryOS_并发正式_五组对照_v237f_formal.csv','断线重连正式-10轮九项对照.csv','正式单箱五组对照.csv','正式满载双箱五组对照.csv','正式空载双箱原联合对照.csv','腕关节-S4-30轮原指标对照.csv','语义澄清正式-10轮五组对照.csv','空闲能力-前36目录已满30轮项目对照.csv']
 series+=sorted(x.name for x in d.glob('*-10轮对照.csv')if x.name.startswith(('运动控制-','单段导航-','视觉-')))+sorted(x.name for x in d.glob('固定四步-*-10轮五组对照.csv'))
 series+=['满载能力-前5目录正式对照.csv'if (d/'满载能力-前5目录正式对照.csv').exists()else '满载能力-前4目录正式对照.csv']
 nowdata={}
 for fname in series:
  for v in csvr(d/fname):
   i=int(v['行号'])
   if i in nowdata:assert v['指标']==nowdata[i][0]['指标']
   nowdata[i]=[v,fname]
 actual={};sources={}
 for i,(x,f)in nowdata.items():
  assert old[i]['指标']==x['指标'] and old[i]['单位']==x['单位'],(i,old[i]['单位'],x['单位'])
  k,=[s for s in ('实测','双核v236','正式双核v236','v236正式','v236') if s in x]
  val=float(x[k]);assert math.isfinite(val)
  actual[i]=val;sources[i]=f
  for g in keyset:
   prev=x.get(g,x.get('历史原联合')if g=='Opt1+Opt2'else None)
   if prev not in (None,'','—')and old[i][g]:
    assert math.isclose(float(prev),float(old[i][g]),abs_tol=1e-8,rel_tol=1e-8),(i,g,prev,old[i][g])
 empty=[];held=[];allheld=[]
 for i in range(1,11):
  a=read(d/f'accepted/stop-empty-{i:03}.json')
  r=read(B/a['directory']/'measurement.json')
  assert r['checks']['duplicate'] and r['checks']['invalid']and r['invalid_mm']==0 and r['execution']
  timing=csvr(d/'空载时序-10.csv')[i-1];assert int(timing['n'])==i and timing['directory']==a['directory']
  assert r['passed']==(timing['physical']=='True') and a['results']==[[33,i,r['passed']and timing['schedule']=='True']]
  r['archive_file']=str(B/a['directory']/'measurement.json');r['schedule_ok']=timing['schedule']=='True';r['strict']=a['results'][0][2]
  empty.append(r)
  z=read(d/f'accepted/stop-loaded-{i:03}.json')
  assert z['results'][0][:2]==[34,i];allheld.append(z['results'][0][2])
 for x in csvr(d/'携物时序-10.csv'):
  i=int(x['n']);assert (x['passed']=='True')==allheld[i-1]
  q=read(d/f'accepted/stop-loaded-{i:03}.json')
  assert q['directory']==x['directory']
  held.append(float(x['stop_mm']))
 assert len(held)==9 and sum(allheld)==7 and len(empty)==10
 for i,key in [(1,'request_to_settle_mm'),(307,'ack_ms'),(412,'request_to_effect_ms'),(414,'request_to_hold_ms'),(416,'peak_after_hold_mm')]:
  vals=[x[key]for x in empty];actual[i]=st.median(vals);actual[i+1]=max(vals)
 actual.update({3:100*sum(x['request_to_settle_mm']<5 for x in empty)/10,4:st.median(held),5:max(held),6:100*sum(x<5 for x in held)/9,7:100*sum(allheld)/10,
 304:100*sum(x['checks']['duplicate'] for x in empty)/10,305:100*sum(x['checks']['invalid'] for x in empty)/10,306:100*sum(500<=x['invalid_http']<600 for x in empty)/10})
 for i in actual:
  if i not in sources:sources[i]='携物时序-10.csv'if i in [4,5,6]else '急停逐轮.csv'if i==7 else '空载急停-原始测量十轮.csv'
 for i,j in enumerate([67,69,75,77,79,81,93,95,98,100,102,104,132,134,144,146,152,154],426):
  assert old[i]['指标']==old[j]['指标']+' 退化比' and old[j]['指标']==old[j+115]['指标']
  for g in keyset:
   if old[i][g]:assert math.isclose(float(old[i][g]),float(old[j+115][g])/float(old[j][g]),rel_tol=1e-8,abs_tol=1e-9),(i,g)
  actual[i]=actual[j+115]/actual[j];sources[i]=f'第 {j+115} 行除以第 {j} 行'
 assert all(math.isfinite(x)for x in actual.values())
 stoprows=[]
 for i,x in enumerate(empty,1):
  keep={k:x[k]for k in ('execution','request_to_settle_mm','request_to_effect_ms','request_to_hold_ms','peak_after_hold_mm','ack_ms','invalid_http','invalid_mm','passed','schedule_ok','strict','archive_file')}
  stoprows.append(dict(ordinal=i,duplicate_ok=x['checks']['duplicate'],invalid_blocked=x['checks']['invalid'],**keep))
 table(d/'空载急停-原始测量十轮.csv',stoprows)
 for i,f in sources.items():assert f.startswith('第 ')or (d/f).is_file(),(i,f)
 print('total',len(actual),'missing',sorted(set(old)-set(actual)));print('F1',[(k,round(actual[k],6))for k in [1,2,3,4,5,6,7,304,305,306,307,308,412,413,414,415,416,417]])
 return old,actual,sources
def main(publish=False):
 old,v,src=compute()
 if not publish:return
 assert len(old)==len(v)==443 and set(old)==set(v)==set(range(1,444))
 assert read(C/'正式状态.json')['remaining']==0 and not list((D/'pending').glob('*.json'))and not read(P/'state.json')['current_trial']
 out=[]
 for i,x in old.items():
  y={k:x[k]for k in ('行号','章节','负载','指标','单位','方向','Fair','Opt1','Opt2','Opt1+Opt2','Linux')};y.update(v236=v[i])
  for g in keyset:
   delta=v[i]-float(x[g]) if x[g]else None
   y['双核减'+g]=delta
   y['相对'+g]='无数据'if delta is None else '仅记数'if x['方向']=='记录'else '预算不同' if g==x['排除排名']else '相同' if delta==0 else '数值更优'if (delta<0)==(x['方向']=='低优')else '数值较差'
  y['可比性说明']=x['可比性'];y['历史口径']=x['口径'];y['本轮明细']=src[i]
  out.append(y)
 table(D/'正式实验-443项指标六组明细.csv',out)
 for g in keyset:print(g,collections.Counter(row['相对'+g]for row in out))
if __name__=='__main__':main(sys.argv[1:]==['--publish'])
