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


def main(n):
 p=W/'serial_v219a_formal_wrist_clock_v1.py';m=W/'formal_wrist_measure219.py'
 rows=[]
 assert 'check=True' in p.read_text().splitlines()[670] and 'physics.wait(timeout=20)' in p.read_text().splitlines()[703] and 'raise SystemExit' in m.read_text().splitlines()[322]
 for i in range(1,n+1):
  ar=read(D/f'accepted/wrist-{i:03}.json');t=B/ar['directory'];rc=Q/'runs'/(t.name+'.json');v=read(t/'measurement.json')
  log=R/'typed219'/(t.name+'.log');r=log.read_text(errors='replace')
  assert sha(p)==v['clock_sha'] and read(rc)['passed']==v['passed']==ar['results'][0][2]
  raised=all(s in r for s in ('CalledProcessError:','line 671','non-zero exit status 1','formal_wrist_measure219.py'))
  assert raised==(not v['passed'])
  ph=t/'physics.log';private=read(t/'private-runtime.json')['pid'];rel=t/'exp_a/scene-release.json';assert read(rel)['guest_released']and read(rel)['scene_released']
  assert 'Finished server process ['+str(private)+']' in ph.read_text(errors='replace')
  tm=rc.stat().st_mtime_ns
  rows.append(dict(round=i,execution=v['original']['debug_id'],directory=t.name,passed=v['passed'],raised_at_671=raised,host_caveat=bool(ar.get('host_exclusivity')),receipt_after_release_ms=(tm-rel.stat().st_mtime_ns)/1e6,receipt_after_service_log_ms=(tm-ph.stat().st_mtime_ns)/1e6,log_digest=sha(log),clock_digest=sha(p)))
 out=D/f'腕关节-前{n}轮退出时序.csv';table(out,rows)
 for quarantined in (False,True):
  q=[x['receipt_after_service_log_ms']for x in rows if x['host_caveat']==quarantined]
  if q:print(quarantined,len(q),min(q),st.median(q),max(q))
 print('exception',sum(x['raised_at_671'] for x in rows))
if __name__=='__main__':main(int(sys.argv[1]))
