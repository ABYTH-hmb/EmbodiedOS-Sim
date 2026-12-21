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


def main():
 a=read(D/'matrix.json')
 assert a['kernel']==m['kernel']and a['resources']==m['resources']
 allrefs=set();grid=[];check=[]
 for k in ('abilities-idle','abilities-s4'):
  t=[v for v in a['slots']if v['stage']==k];spec=read(D/'ready'/(k+'.json'))
  assert spec['through']==len(t)and spec['stage']==k and spec['kernel']==m['kernel'] and spec['resources']==m['resources']
  assert sha(D/spec['runner'])==spec['sha']
  for q,h in spec['files'].items():
   assert Path(q).stat().st_size<1000000 and sha(Path(q))==h,q
  c={b['index']:b for b in a['cells']if b['stage']==k}
  exp={(i,j)for i,b in c.items()for j in range(1,b['target']+1)}
  refs=[(i,j)for x in t for i,j,_ in x['refs']]
  assert len(exp)==len(refs)==210 and len(c)==7 and set(refs)==exp and not exp&allrefs
  allrefs.update(exp)
  check.append((k,len(t),spec['runner'],len(spec['files']),len(refs)))
  for x in t:
   for i,j,src in x['refs']:
    grid.append(dict(slot=x['id'],index=i,round=j,case=c[i]['case'],load=c[i]['load'],scenario=c[i]['scenario'],reference=src,runner=spec['runner']))
 assert len(allrefs)==420
 table(D/'能力实验-正式目录与轮次映射.csv',grid)
 print(check,grid[0],grid[-1])
if __name__=='__main__':main()
