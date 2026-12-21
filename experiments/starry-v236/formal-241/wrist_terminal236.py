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
 rr=read(D/f'腕关节-S4-{n}轮逐项核验.json')['rows'];rows=[]
 for j,x in enumerate(rr,1):
  t=B/x['directory'];evt=read(t/'wrist-events.json');b=evt['begin_ns'];e=evt['end_ns'];seq=[json.loads(l)for l in(t/f'round-{j:02}.jsonl').read_text().splitlines()]
  assert len(seq)==x['raw']['measured_samples']and x['raw']['physical_success']
  pos=[abs(q['joints']['left_arm_joint7'])for q in seq];i=max(k for k,p in enumerate(pos)if p>.002)+1
  assert i<len(seq)
  ts=seq[i]['t_ns'];cmd=x['execution']+':command'
  c,=[q for q in map(json.loads,(t/'host-command-receipts.jsonl').read_text().splitlines())if q['command']==cmd]
  assert b<c['received_ns']<ts and evt['terminal']['command_id']==cmd
  fb,=read(t/'wrist-after.json')['streams']['feedback']
  assert fb['command']==cmd and len(fb['samples'])==x['periods']['executed']
  p=max(fb['samples'],key=lambda q:q['finish_ns']-q['release_ns'])
  io={v['kind']:v for v in p['io']}
  assert len(io)==len(p['io'])==2 and p['release_ns']<=io['command']['start_ns']<io['command']['finish_ns']<=io['persist']['start_ns']<=io['persist']['finish_ns']<=p['finish_ns']
  rows.append(dict(round=j,execution=x['execution'],strict=x['passed'],host_target_ms=(ts-b)/1e6,host_terminal_ms=(e-b)/1e6,host_terminal_minus_target_ms=(e-ts)/1e6,first_frame_in_final_band=i+1,frames_remaining=len(seq)-i,host_command_received_ms=(c['received_ns']-b)/1e6,guest_slowest_feedback_ms=(p['finish_ns']-p['release_ns'])/1e6,guest_command_read_ms=(io['command']['finish_ns']-io['command']['start_ns'])/1e6,guest_command_cpu_ms=io['command']['cpu_ns']/1e6,guest_persist_ms=(io['persist']['finish_ns']-io['persist']['start_ns'])/1e6,buffer_before_target=sum(0<=v['request_ms']<=v['received_ms']<=(ts-b)/1e6 for v in x['load_times']['buffer']),buffer_whole=x['common']['samples']['buffer']))
 assert len(rows)==n
 table(D/f'腕关节-前{n}轮回位与终态时序.csv',rows)
 print(rows[-1]);print('prior 13 median',st.median(q['host_terminal_minus_target_ms']for q in rows[:13]),'max',max(q['host_terminal_minus_target_ms']for q in rows[:13]))
if __name__=='__main__':main(int(sys.argv[1]))