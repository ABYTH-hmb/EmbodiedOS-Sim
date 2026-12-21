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
 assert 28<=n<=30
 rr=read(D/f'腕关节-S4-{n}轮逐项核验.json')['rows']
 assert len(rr)==len({r['execution']for r in rr})==n
 rows=[];counters=collections.Counter()
 for i,r in enumerate(rr,1):
  sid=r['slot'];t=B/r['directory'];a=read(D/'accepted'/(sid+'.json'))
  assert a['results']==[[32,i,r['passed']]]and r['round']==i and a['directory']==t.name
  assert r['passed']==all(r['checks'].values()) and r['release']['guest_released']and r['release']['scene_released']
  p=t/'background-browser';m0=read(t/'measurement.json');v,=m0['calls']
  obs=[read(p/'start.json')]+[json.loads(x)for x in(p/'samples.jsonl').read_text().splitlines()]+[read(p/'end.json')]
  b,e=r['common']['step_ns'];inside=[x['sample'] for x in obs[1:-1]if b<=x['host_request_ns']<=x['host_received_ns']<=e]
  assert len(inside)==r['common']['samples']['browser'] and v['invocation']==r['execution'] and v['api_verified']
  assert v['verified']==r['checks']['calls'] and r['common']['verified']==r['checks']['loads']
  sch=[x for x in read(t/'wrist-after.json')['streams']['scheduler']if x['scope']=='control_period']
  assert len(sch)==r['periods']['executed']==r['delta']['jobs_cpu_caliber']
  counters.update(r['delta'])
  c=r['common'];inter=c.get('common_host_ns')
  bt=[json.loads(x) for x in(t/'background-buffer/samples.jsonl').read_text().splitlines()]
  arrival=[x['host_received_ns']for x in bt if x['host_received_ns']>=b]
  assert sum(x<=e for x in arrival)==c['samples']['buffer']
  fails=[k for k,v0 in r['checks'].items() if not v0]
  item=dict(round=i,execution=r['execution'],directory=t.name,physical=r['raw']['physical_success'],strict=r['passed'],failed_checks=','.join(fails),host_caveat=bool(a.get('host_exclusivity')),angle_error_rad=r['raw']['endpoint_absolute_error_rad'],trace_frames=r['raw']['measured_samples'],time_ms=r['window_ms'],gate_ms=r['age_ms'],**c['samples'],common_buffer=sum(inter[0]<=t0<=inter[1]for t0 in arrival)if inter else None,fourth_minus_end_ms=(arrival[3]-e)/1e6 if len(arrival)>3 else None,
   browser_errors_at_start=sum(obs[0]['sample']['errors'].values()),browser_errors_at_end=sum(obs[-1]['sample']['errors'].values()),browser_status_delta=inside[-1]['status']-inside[0]['status'],browser_bytes_delta=inside[-1]['streamBytes']-inside[0]['streamBytes'],browser_snapshot_delta=inside[-1]['snapshot']-inside[0]['snapshot'],feedback=len(sch),late=r['periods']['late'],skipped=r['periods']['skipped'],exhaustion_delta=sum(x['after_cbs_exhaustions']-x['before_cbs_exhaustions']for x in sch),**r['delta'])
  rows.append(item)
 table(D/f'腕关节-前{n}轮调用负载与内核.csv',rows)
 print(n,collections.Counter(q['failed_checks'] for q in rows),[q['round']for q in rows if q['host_caveat']])
 print({k:sum(q[k]for q in rows)for k in ('trace_frames','feedback','late','skipped','exhaustion_delta','browser_errors_at_start','browser_errors_at_end')})
 print({k:v for k,v in counters.items() if v})
 print('below four',sum(q['buffer']<4 for q in rows),'other',[(q['round'],q['common_buffer'])for q in rows if q['buffer']>=4])
if __name__=='__main__':main(int(sys.argv[1]))
