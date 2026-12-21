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
def periods(t,post):
 p,=[v for v in post['streams']['feedback'] if v.get('loop')=='navigation_feedback']
 assert p['interval_ns']==20000000
 rows=[]
 for x in p['samples']:
  a,b,c=x['release_ns'],x['start_ns'],x['finish_ns'];cmd,sto=x['io']
  assert a<=b<=cmd['start_ns']<=cmd['finish_ns']<=sto['start_ns']<=sto['finish_ns']<=c
  rows.append(dict(wake_ms=(b-a)/1e6,cmd_ms=(cmd['finish_ns']-cmd['start_ns'])/1e6,store_ms=(sto['finish_ns']-sto['start_ns'])/1e6,cpu_ms=(x['thread_cpu_ns']+cmd['cpu_ns']+sto['cpu_ns'])/1e6,total_ms=(c-a)/1e6,skipped=x.get('skipped',0),thread=p['tid'],cmd_thread=cmd['tid'],store_thread=sto['tid']))
 return rows
def stats(rr):
 def pct(v):return [st.median(v),sorted(v)[math.ceil(.99*len(v))-1]]
 y=[v for x in rr for v in x['cycles']]
 out=[100*sum(x['passed']for x in rr)/len(rr)]
 for k in ['total_s','ttfm_s','rms_jerk_mps3','nav_error_mm','set_opening_s','move_posture_s']:out+=pct([x['metric'][k]for x in rr])
 out+=pct([x['metric']['sample_interval_ms']['p99']for x in rr])
 for k in ['wake_ms','cmd_ms','store_ms','cpu_ms','total_ms']:out+=pct([r[k]for r in y])
 return out+[100*sum(r['total_ms']>20 for r in y)/len(y),sum(x['jobs']for x in rr),len(y),sum(r['skipped'] for r in y)]
def main():
 orig=[q for q in read(W/'formal-matrix.json')['formal_cells']if q['group']=='Opt1+Opt2']
 base={int(r['行号']):r for r in csvr(Doc/'Opt1+Opt2_五组完整差距表.csv')}
 seen=set()
 for load,ix,start,first,ff in [('S4',31,20,257,398),('idle',15,30,142,356)]:
  samples=[];prior=[]
  for j in range(1,11):
   filename=D/'accepted'/f'motion-{start+j:03}.json'
   if not filename.exists():break
   ar=read(filename);t=B/ar['directory'];z=read(t/'result.json');review=read(t/'v218a-reviewed.json');ev=read(t/'measurement.json');fid=read(t/'motion-identifiers.json');rel=read(t/'exp_a/scene-release.json')
   assert ar['results']==[[ix,j,True]] and ar['released']and ar['formal']and ar['verified']and ar['kernel']==m['kernel']==review['kernel']and ar['resources']==m['resources']==z['resources']
   assert z['passed']and z['formal']and z['verified']and z['load']==load and z['group_round']==j and z['design']=='E'
   assert ev['passed']and all(ev['checks'].values())and rel['guest_released']and rel['scene_released'] and read(t/'qemu-identity.json')['vcpu_handles']==['0','1']
   assert fid['execution_status']=='completed'and z['execution']==fid['execution_id']==review['execution']and z['execution']not in seen
   seen.add(z['execution'])
   for leaf in ['v218a-reviewed.json','measurement.json','result.json','motion-identifiers.json',ev['trace'],'host-command-receipts.jsonl']:
    path=t/leaf;assert path.stat().st_size<5000000 and sha(path)==ar['evidence'][str(path)]
   assert ev['trace']==f'ctrl_{load}_r1.jsonl'
   acts=fid['abilities'];raw=read(t/'motion-raw.json')
   assert raw==ev['metric'] and all(raw[k] for k in ('nav_ok','set_opening_ok','move_posture_ok'))
   assert [i['task']for i in acts]==['SetOpening','MoveToPosture'] and ev['physical_commands']==4
   assert all(i['status']in ('completed','succeeded')and i['invocation']==i['debug_id']and i['framework_task']for i in acts)
   assert fid['wait_end_ns']<=acts[0]['begin_ns']<acts[0]['end_ns']<=acts[1]['begin_ns']<acts[1]['end_ns']<=fid['end_ns']
   commands=[json.loads(x)for x in(t/'host-command-receipts.jsonl').read_text().splitlines()]
   trajectory=[json.loads(x)for x in(t/ev['trace']).read_text().splitlines()]
   assert len(trajectory)==z['sampled']and all(x['generation']==fid['generation']for x in trajectory)
   assert all(b['t_ns']>=a['t_ns']for a,b in zip(trajectory,trajectory[1:]))
   endpoint=1000*math.dist(trajectory[-1]['base_pos'][:2],[0,.5])
   assert abs(endpoint-z['endpoint'])<1e-6 and math.dist(trajectory[0]['base_pos'],trajectory[-1]['base_pos'])>.45
   after=read(t/'motion-after.json');before=read(t/'motion-before.json')['counters'];strm=after['streams']
   physical=[v for v in strm['gate'] if v['boundary']=='motion']
   assert len(commands)==len(physical)==4 and all(g['allowed']and g['buffer_released']and g['runtime_ack']for g in physical)
   cmdset={x['command']for x in commands};l,=[v for v in strm['feedback'] if v.get('loop')=='navigation_feedback']
   assert cmdset=={x['reference']for x in physical}=={l['command'],acts[0]['invocation']+':tool:0',acts[0]['invocation']+':tool:1',acts[1]['invocation']+':command'}
   delta={k:after['counters'][k]-v for k,v in before.items() if k.startswith(('jobs_','sc_pf_','smp_ai_','smp_sensor_'))or k in z['mechanisms']}
   assert all(delta[k]==v for k,v in z['mechanisms'].items())
   per=z['periods'];cycles=periods(t,after)
   assert per['verified']and per['ordered']and per['matched']and per['periodic']and per['io']['verified']and len(cycles)==delta['jobs_completed']==per['jobs']==per['samples']
   assert sum(k['total_ms']>20 for k in cycles)==per['over_20ms']and sum(k['skipped']for k in cycles)==per['skipped']
   assert all(q['mode']=='kernel'for q in strm['gate'])and any(q['allowed']for q in strm['gate'])
   if load=='S4':
    check=read(t/'pressure-check.json');assert check['verified']and all(check['checks'].values())
    assert all(all(w.get(k,0)>0 for k in ('planning','browser','buffer','cpu'))for w in z['pressure']['inside'])
   ex=sum(q['after_cbs_exhaustions']-q['before_cbs_exhaustions']for q in strm['scheduler'] if q['scope']=='control_period')
   samples.append(dict(round=j,execution=z['execution'],directory=t.name,passed=z['passed'],metric=raw,actuators=acts,commands=sorted(cmdset),cycles=cycles,jobs=per['jobs'],delta=delta,control_exhaustions=ex,endpoint_mm=endpoint,frames=len(trajectory),hz=z['hz'],gate=len(strm['gate']),gate_allowed=sum(g['allowed']for g in strm['gate']),pressure=z.get('pressure')))
  if not samples:continue
  for row in orig[ix]['trials']:
   path=B/row['directory'];cycles=periods(path,read(path/'motion-after.json'))
   assert len(cycles)==row['feedback']and sum(r['total_ms']>20 for r in cycles)==row['over_20ms']
   prior.append(dict(passed=row['passed'],metric=read(path/'motion-raw.json'),cycles=cycles,jobs=row['mechanism_counters']['jobs_completed']))
  n=len(samples);nums=list(range(first,first+15))+list(range(ff,ff+14));ref=stats(prior);part=stats(prior[:n]);new=stats(samples);rows=[]
  assert len(ref)==len(new)==len(part)==len(nums)==29
  for i,j in enumerate(nums):
   x=base[j];assert math.isclose(float(x['Opt1+Opt2']),ref[i],rel_tol=1e-8,abs_tol=1e-9),(j,x['Opt1+Opt2'],ref[i])
   z={k:x[k]for k in ['行号','指标','单位','方向']+keyset};z.update({'本版轮数':n,'原联合前同轮':part[i],'双核v236':new[i],'同轮差值':new[i]-part[i]});rows.append(z)
  stem=f'运动控制-{load}-{n}轮';once(D/(stem+'逐项核验.json'),json.dumps(dict(kernel=m['kernel'],resources=m['resources'],load=load,rows=samples),ensure_ascii=False,indent=2))
  table(D/(stem+'对照.csv'),rows)
  print(stem,'paired',[(n0,round(part[n0],3),round(new[n0],3))for n0 in [1,3,5,7,9,11,13,15,17,19,21,23,25,26,27,28]],'max_mm',max(x['endpoint_mm']for x in samples))
if __name__=='__main__':main()