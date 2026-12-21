"""Isolated S2 formal tests, same workload and controller as the verified idle preflight."""
from pathlib import Path
import runpy,contextlib,sys,os,subprocess,json,traceback,time,statistics
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';F=R/'idle';D=P/'idle-v135b';A=W/'postcompare-fixed-v135b-idle.json'
base=runpy.run_path(str(R/'pair.py'));m=base['m'];z=m['load']();read=m['read'];sha=m['sha'];put=m['put'];now=m['now']
def idle_steps(t):
 raw=read(t/'fixed-result.json');assert raw['load']=='idle'
 steps=read(t/'result.json')['loads']['idle']['rounds'][0]['steps']
 host=read(t/'motion-terminals.json')['host_commands']
 assert len(steps)==4 and len(host)==24 and all(x['status']=='succeeded'for x in host)
 assert not (t/'s4-overlap.json').exists()
 out=[];seen=set();last=0
 for i,s in enumerate(steps):
  start,end=s['submit_monotonic_ns'],s['terminal_observed_monotonic_ns']
  assert last<=start<end and s['ok']and s['execution_id']==raw['executions'][i]
  jobs=[c['command']for c in host if start<=c['received_ns']<=end]
  assert jobs and not seen.intersection(jobs);seen.update(jobs);last=end
  out.append(dict(execution=s['execution_id'],skill=s['skill_name'],elapsed=(end-start)/1e9,commands=jobs))
 assert len(seen)==len(host)
 return out
def validate():
 spec=read(R/'ready/fixed-idle.json')
 assert spec['plan']==sha(R/'plan.json') and spec['stage']=='fixed-idle' and spec['runner']==str(R/'idle.py')
 assert all(sha(k)==v for k,v in spec['files'].items())
 inv=read(F/'inventory.json');assert all(sha(k)==v for k,v in inv['files'].items())
 rows=read(F/'order.json')['runs'];assert len(rows)==10
 for i,r in enumerate(rows):
  assert r['pair']==r['group_round']==i+1 and r['baseline']==z['stages']['fixed-idle']['slots'][i] and r['seed_image']==z['image'] and r['kernel']==z['kernel']
  assert r['formal'] and r['load']=='idle' and len(r['audits'])==14 and not r['strict_s4_requested']
 return inv
def start(n):
 with contextlib.ExitStack()as g:
  u,st=base['locked'](g);inv=validate()
  if 'idle135b'not in st:
   assert n==1 and not D.exists() and not A.exists() and not any(Path(p).exists()for p in inv['install'])
   D.mkdir(mode=0o700);(D/'validation.lock').touch(mode=0o600)
   seals={}
   for k,p in inv['install'].items():
    with Path(k).open('xb')as h:h.write(Path(p).read_bytes())
    seals[k]=sha(k);assert seals[k]==inv['files'][p]
   for k in (A,D/'registration.json'):u['write_once'](k,(F/'order.json').read_text())
   assert sha(A)==sha(D/'registration.json')==sha(F/'order.json')
   st['idle135b']=dict(tag='v135b',phase='ready',seed=z['image'],kernel=z['kernel'],sealed=seals,order=str(A),order_sha256=sha(A),records=[],running=None)
   st.update(updated=now(),status='idle135b_ready');u['atomic'](P/'state.json',st)
  q=st['idle135b'];assert q['phase']in ('ready','reviewed') and len(q['records'])==n-1 and not q['running']
  assert sha(A)==sha(F/'order.json')==sha(D/'registration.json')==q['order_sha256']
  r=read(A)['runs'][n-1];t=B/r['directory'];assert not t.exists()
  prev=B/r['predecessor']
  assert read(prev/'v132-reviewed.json')['passed'] and read(prev/'priority-verdict.json')['released']
  return t
def finish(t,ticket):
 n=ticket['n']
 with contextlib.ExitStack()as g:
  u,st=base['locked'](g);validate();a=st['idle135b'];v=a['last']
  assert a['phase']=='audit_pending'and v['directory']==t.name and v['released']and v['passed']
  assert len(a['records'])==n-1 and sha(A)==a['order_sha256'] and v['index']==n-1
  assert all(sha(k)==d for k,d in a['sealed'].items()) and len(v['audits'])==14 and all(v['audits'].values())
  rev=runpy.run_path(str(D/'review.py'));q=rev['evaluate'](t);r=q['summary']
  assert q['passed'] and all(q['checks'].values())and q['physical']['strict_pass']and all(q['physical']['checks'].values())
  assert q['controller']==rev['controller110']() and q['raw']['end_grippers_released'] and q['raw']['carry_hold_stable']
  assert r['group_round']==n and r['physical_host_commands']==24 and r['formal'] and r['load']=='idle'
  assert q['matched']==q['counts']['jobs_completed']==len(q['timing']) and not q['clock']['requires_review'] and q['ratio']['consistent']
  assert len(r['executions'])==len(set(r['executions']))==4 and not set(r['executions']).intersection(ex for y in st['core132a']['records']+a['records']+st.get('chain135a',{}).get('records',[])for ex in y['executions'])
  q['power']=rev['power110'](t);q['monitor']=rev['monitor_result'](t,[]);q['phase']=idle_steps(t)
  assert not q['power']['count'] and all(x['span']>=x['elapsed_s']-3 for x in q['monitor']['steps'])
  assert r['executions']==[x['execution']for x in q['phase']]==[x['execution']for x in q['monitor']['steps']]
  assert all(sha(t/k)==v for k,v in q['digests'].items())
  path=t/'v132-reviewed.json';put(path,q)
  a['records'].append(dict(r,directory=t.name,passed=True,review_sha256=sha(path),result=sha(t/'fixed-result.json')))
  a.update(phase='complete_reviewed' if n==10 else 'reviewed',running=None)
  if n==10:
   report=Path('docs/StarryOS_联合组空闲固定四步复验_v135b.md')
   rows=a['records']
   lines=['# 空闲固定四步正式复验','','沿用原版求解预算、物理判据和控制器。每轮包含导航、抓取、携物导航与放置，核验双侧接触、离地、稳定持有、松爪和退场。','',
    '|轮|整箱秒|首动秒|抬升毫米|落点毫米|内核周期|执行编号|','|---:|---:|---:|---:|---:|---:|---|']
   for b in rows:lines.append('|%d|%.3f|%.3f|%.3f|%.3f|%d|%s|'%(b['group_round'],b['elapsed_s'],b['ttfm_s'],b['lift_mm'],b['final_xy_mm'],b['matched_periods'],'、'.join(map(str,b['executions']))))
   lines+=['',f"严格通过 10/10，600 秒内完成 {sum(r['elapsed_s']<=600 for r in rows)}/10。整箱中位数 {statistics.median(r['elapsed_s'] for r in rows):.3f} 秒，落点中位数 {statistics.median(r['final_xy_mm'] for r in rows):.3f} 毫米。"]
   u['write_once'](report,'\n'.join(lines)+'\n');a.update(report=str(report),report_sha=sha(report))
  st.update(updated=now(),status='idle135b_'+a['phase']);u['atomic'](P/'state.json',st)
  receipt=dict(stage='fixed-idle',n=n,dispatch=ticket['id'],slot=ticket['slot'],kernel=z['kernel'],seed=z['image'],released=True,verified=True,directory=t.name,proof=path.name,digest=sha(path),results=[[8,n,True]],continue_safe=True)
  put(R/'accepted'/('fixed-idle-%03d.json'%n),receipt)
def run(path):
 assert __debug__ and path.parent==R/'pending'
 ticket=read(path);n=ticket['n'];assert 1<=n<=10 and ticket['stage']=='fixed-idle' and ticket['slot']==z['stages']['fixed-idle']['slots'][n-1]
 assert ticket['spec']==sha(R/'ready/fixed-idle.json') and ticket['id']==path.stem
 owner=read(R/'owner.json')
 assert os.getppid()==owner['pid']and m['alive'](owner['pid'],owner['ticks'])and ticket['slot']not in m['tickets'](z)
 t=start(n)
 assert subprocess.run([sys.executable,'-Bu',str(D/'run.py'),str(n-1)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
 finish(t,ticket)
if __name__=='__main__':
 os.umask(0o077)
 try:run(Path(sys.argv[1]))
 except BaseException as e:
  put(R/'dispatch'/('error-'+str(time.time_ns())+'.json'),dict(error=type(e).__name__,frames=[(Path(x.filename).name,x.lineno)for x in traceback.extract_tb(e.__traceback__)]));sys.exit(2)