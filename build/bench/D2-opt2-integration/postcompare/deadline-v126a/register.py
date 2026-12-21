import runpy
from pathlib import Path
P=Path('build/bench/D2-opt2-integration/postcompare')
mod=runpy.run_path(str(P/'s4-v92a-formal/review_one.py'))
globals().update({k:v for k,v in mod.items()if not k.startswith('_')})
import runpy
from pathlib import Path
mod=runpy.run_path('build/bench/D2-opt2-integration/postcompare/chain-v97f/run.py')
globals().update({k:v for k,v in mod.items()if not k.startswith('_')})
def live93(j):return B/read(M93)['runs'][j-1]['directory']
nd=pc/'snapshot_dashboard_v97f.py'
Dold=B/'D2-formal-parallel-v2-opt12-cycles-r1';pp=s/'run_formal_parallel.py';np=s/'native_parallel_measure.py'; probe=W/'parallel_q2_probe.py'
def par94(load='S4',group='Opt1+Opt2'):
 return next(c['trials']for c in read(W/'formal-matrix.json')['formal_cells']if c['group']==group and c['case']=='三路并发' and c['load']==load)

def lines(p,a=1,b=5000,rx='.'):
 for i,v in enumerate(p.read_text().splitlines(),1):
  if a<=i<=b and re.search(rx,v)and v.strip()and not re.search(r'(?i)sk-[a-zA-Z0-9]{8}|Bearer |API_KEY|password=|auth.*token|env.*deepseek|secret=',v):print(i,v[:236])
def part(p,a,b):return '\n'.join(p.read_text().splitlines()[a-1:b])+'\n'
def change(txt,frm,to):
 assert txt.count(frm)==1,frm[:78]
 return txt.replace(frm,to)
def script98(path,txt):
 compile(txt,str(path),'exec'); write_once(path,txt)
qq=s/'run_matched_parallel_distinct.py';pq=s/'run_matched_parallel_qualification.py';cw=W/'parallel_formal_v1_clock.py';cdq=W/'parallel_q2_clock.py'; prep=W/'parallel_q2_prepare.py';R97=read(U97/'seal.json');f97=st['chain97f'];qo=read(Dold/'seed-storage.json');mo=read(W/'matched-parallel-formal-order.json')

runner=pc/'parallel-runner-v98.py'
m98=runpy.run_path(str(runner));z98=st['parallel98'];tag98=z98['tag']
d98,o98,clock98=m98['versions98'](tag98);row98=read(o98)['runs'][0];t98=B/row98['directory'];g98=Path('/tmp')/('eos-'+t98.name[3:]);log98=d98/(t98.name+'.log')
def state98():
 print(stamp(),tag98,z98['phase'],list(fm.qemu_pids()))
 print('stages',[k for k in ['kernel-transition','private-runtime','qemu-identity','clock-smoke','formal-start','probe-start','probe-end','measurement','priority-verdict']if (t98/(k+'.json')).exists()])
 if (t98/'kernel-transition.json').exists():print('kernel',read(t98/'kernel-transition.json')['observed'][:16])
 if (t98/'measurement.json').exists():print(sel(read(t98/'measurement.json'),'passed checks counters stream_sizes'))
def fail98():
 for l in log98.read_text(errors='replace').splitlines()[-16:]:
  if re.search(r'(?i)password|key|passwd|secret|login|token|bearer|http.?://|auth|env|sk-|headers|cookie|.env|CalledProcessError|subprocess.run',l) or len(l)>290:continue
  print(l[:169])
a=st['core110'];J=pc/'deadline-v110a';F=pc/'s4-v110a-formal';r2=B/a['last']['directory'];r1=B/a['records'][2]['directory'];q1=B/a['records'][1]['directory'];res=read(r2/'fixed-result.json')
def slim110(x):
 if isinstance(x,dict):return {k:slim110(v) for k,v in x.items() if not re.search('(?i)password|token|api.?key|authorization|secret|cookie|^env|headers|prompt|text|request_body',k)}
 if isinstance(x,list):return [slim110(v)for v in x[:16]]
 if isinstance(x,str) and re.search(r'(?i)sk-[a-z0-9]{15,}|bearer |password|secret|https?://',x):return 'REDACTED'
 return x
def jlines110(x):return [json.loads(l)for l in x.read_text().splitlines()if l.strip()]
raw=read(r2/'result.json')['loads']['S4']['rounds'][0];mt=read(r2/'motion-terminals.json'); gate=read(r2/'gate-during-transport.json');fb=read(r2/'feedback-during-transport.json'); inv=jlines110(r2/'ability-invocations.jsonl'); traj=Path(raw['trajectory_file'])
H=pc/'v110a-grasp-diagnosis'
def diag110(t):
 rp=read(t/'scheduler-during-transport.json');rr=[x for x in read(t/'feedback-during-transport.json')if x.get('task')=='VerifyGrasp']
 rows=[]
 for v in rr:
  row,=[x for x in rp if x.get('scope')=='reservation'and x.get('invocation')==v['invocation']]
  cutoff=v['load_deadline_ns']
  start=cutoff-1500000000
  rs=v['grasp_state_reads']
  rows.append(dict(t=t.name,task=v['task'],tid=v['tid'],before=(row['start_ns']-start)/1e6,setup=(rs[0]['request_ns']-row['start_ns'])/1e6,first=(rs[0]['received_ns']-rs[0]['request_ns'])/1e6,margin=(cutoff-v['last_load_read_ns'])/1e6,cpu=(row['after_cpu_ns']-row['before_cpu_ns'])/1e6,ok=v['load_confirmed_ms'],n=len(rs)))
 return rows
import runpy
stage112=s/'stage_stream_pair_v120.py'
D112=pc/'s4-v120a';J112=pc/'deadline-v126a';F112=pc/'s4-v126a-formal'
O112=W/'postcompare-fixed-v120a.json';OF112=W/'postcompare-fixed-v126a-formal.json'
U112=Q/'stream-pair-v120/joint'
b112=s/'bind_core_v126a.py'
orig110=pc/'s4-v110a'
def checks112():
 assert not st.get('current_trial')and not list(fm.qemu_pids())
 assert a['phase']=='failed_retained' and a['last']==read(r2/'priority-verdict.json') and a['last']['released']
 assert all(read(r2/'exp_a/scene-release.json')[k] for k in ['guest_released','scene_released'])
 assert read(J/'inputs.json')['runner']==sha(J/'run.py')
 assert sha(W/'formal-matrix.json')==sha(pc/'baseline-ed50f4d/formal-matrix.json')
 assert all(sha(p)==v for p,v in a['sealed'].items())
 assert not Path('/proc',str(a['last']['owner'])).exists()
R112=read(U112/'seal.json')
def src112(formal=False):
 assert formal
 info=read(J112/'inputs.json')['sources']
 res={}
 for dest,name in info.items():
  p=J112/'formal-templates'/name
  assert sha(p)==st['core126a']['sealed'][str(p)]
  target=Path(dest)
  res[target]=p.read_text()
  compile(res[target],str(target),'exec')
 assert len(res)==8
 return res
def power110(t):
    import datetime
    mark=read(t/'priority-verdict.json')
    assert mark['released'] and mark['directory']==t.name
    start=datetime.datetime.fromisoformat(mark['started']).isoformat()
    end=datetime.datetime.fromisoformat(mark['ended']).isoformat()
    ps="""$ErrorActionPreference='Stop'
$start=[DateTimeOffset]::Parse('START_TIME').LocalDateTime
$to=[DateTimeOffset]::Parse('END_TIME').LocalDateTime.AddSeconds(1)
$events=Get-WinEvent -FilterHashtable @{LogName='System';StartTime=$start;EndTime=$to;Id=42,107,506,507,1} -ErrorAction SilentlyContinue -ErrorVariable queryErrors | Where-Object { $_.ProviderName -in @('Microsoft-Windows-Kernel-Power','Microsoft-Windows-Power-Troubleshooter') }
if (@($queryErrors | Where-Object { $_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound*' }).Count) { throw 'System log read failed' }
$latest=Get-WinEvent -LogName System -MaxEvents 1 -ErrorAction Stop
if ($latest) { [pscustomobject]@{started=$start.ToString('o');checked=$to.ToString('o');count=@($events).Count;latestSystemEvent=$latest.RecordId} | ConvertTo-Json -Compress }
""".replace('START_TIME',start).replace('END_TIME',end)
    val=json.loads(subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',ps],capture_output=True,check=True,timeout=45).stdout)
    assert val['count']==0 and val['started'][:19]==start[:19] and val['latestSystemEvent']
    return val

def qualify_record110():
 r=read(D112/'registration.json');q=st['core126a'];f=pc/'s4-v126a-formal';power={}
 assert q['phase']=='qualification_reviewed' and len(q['records'])==2 and q['pending']=='formal_candidate'
 assert q['order_sha256']==sha(O112)==sha(D112/'registration.json')
 assert all(sha(Path(p))==h for p,h in q['sealed'].items())
 historical=set(v for rec in st['fixed92']['records'] for v in rec['executions'])
 for i,v in enumerate(q['records']):
  current=B/v['directory'];power[v['load']]=power110(current)
  assert sha(current/'v120-reviewed.json')==v['review_sha256'] and sha(current/'fixed-result.json')==v['result']
  x=read(current/'v120-reviewed.json')
  assert x['passed']and all(x['checks'].values())and x['verdict']==read(current/'priority-verdict.json')
  assert x['verdict']['released'] and x['verdict']['index']==i and all(x['verdict']['audits'].values())
  assert read(current/'formal-start.json')['kernel']==q['kernel']and read(current/'seed-storage.json')['top_sha256']==q['seed']
  assert v['physical_pass'] and v['mechanism_pass'] and v['physical_host_commands']==24 and v['lift_mm']>0
  assert x['raw']['carry_hold_stable']and x['raw']['end_grippers_released'] and all(x['physical']['checks'].values())
  assert x['matched']==x['counts']['jobs_completed']==len(x['timing'])and not x['clock']['requires_review']
  assert x['checks']['paced_pair'] and x['pace']['verified'] and x['pace']['sha']==sha(current/'pair-send-v120.jsonl')
  assert x['checks']['observer'] and x['observer']['verified'] and sha(next((current/'trajectories').glob('*.jsonl')))==x['observer']['trace_sha']
  assert x['checks']['verification_entry'] and len([i for i in x['entry_scope'] if i['task']=='VerifyGrasp'])>=2
  assert all(k['stable_ms']>=500 and k['margin_ms']>0 for k in x['entry_scope'] if k['task']=='VerifyGrasp')
  assert len(set(v['executions']))==4 and not historical.intersection(v['executions'])
  historical.update(v['executions'])
 assert v['load']=='S4' and len(x['verdict']['audits'])==19 and read(current/'s4-overlap.json')['verified']
 b=Path(read(current/'private-runtime.json')['package']).parents[3]/'bin/python'
 cp=subprocess.run([str(b),'-B',str(V/'joint-contribution-v84.py'),str(current)],capture_output=True,text=True,env=dict(os.environ,MUJOCO_GL="disable",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1"),check=True)
 fk=json.loads(cp.stdout)
 assert fk['rows'][0]['samples'][-1]['valid']
 return dict(fk=fk,power=power,review=[v['review_sha256']for v in q['records']],kernel=q['kernel'],seed=q['seed'])
def register_formal110():
 with contextlib.ExitStack()as guard:
  m98['lease98'](guard)
  q=st['core126a'];f=pc/'s4-v126a-formal'
  form=W/'postcompare-fixed-v126a-formal.json'
  assert not f.exists()and not form.exists()
  proof=qualify_record110()
  src=W/'postcompare-fixed-v92a-formal.json'
  assert sha(src)==st['fixed92']['order_sha256']
  a=read(src)
  a.update(registered=stamp(),qualification_sha=sha(D112/'registration.json'),source_formal=sha(src),diagnostic='v126a independent repeat after audited WLAN loss on formal 1. Original v120a qualifications, image and controller. v120a two-part stream: original independent depth frames and unchanged 1.5 s gates. Original host sampler at 25 Hz. Full original S4 ten ordinals and qualification precedents.')
  a['runs'][:2]=read(O112)['runs']
  assert len(a['runs'])==12
  for j,r in enumerate(a['runs'][2:],2):
   ref=read(src)['runs'][j]
   for k in ['locate_seed','software_cohort','fixed_implementation']:r[k]=R112['pair_revision']
   for k in ['directory','protocol','predecessor','baseline']:r[k]=r[k].replace('v92a','v120a' if k=='protocol' or r[k].startswith('D2-qual-') else 'v126a')
   r.update(seed_image=q['seed'],registered=a['registered'])
   assert r['predecessor']==a['runs'][j-1]['directory'] and r['baseline']==a['runs'][0]['directory']
   assert r['group_round']==j-1 and r['formal'] and r['load']=='S4' and len(r['audits'])==19
   assert r['kernel']==q['kernel']==ref['kernel'] and not (B/r['directory']).exists()
   assert not (Path('/tmp')/('eos-'+r['directory'][3:])).exists()
  sys.path.insert(0,str(s.resolve()))
  validate=runpy.run_path(str(b112))['validate']
  trial,k=validate(W,a['runs'][2]);assert trial['top_sha256']==q['seed']and sha(k)==q['kernel']
  sources=src112(True)
  assert all(not p.exists()for p in sources)
  f.mkdir();write_once(f/'validation.lock','')
  for p,txt in sources.items():script98(p,txt)
  write_once(form,a);write_once(f/'registration.json',a);write_once(f/'qualification-extra.json',proof)
  sign=[*sources,f/'registration.json',O112,f/'qualification-extra.json']
  q.update(reviewer=str(f/'review.py'),resume=str(J112/'run.py'),sealed={**q['sealed'],**{str(p):sha(p)for p in sign}},qual_order=q['order'],qual_order_sha=q['order_sha256'],formal_root=str(f),order=str(form),order_sha256=sha(form),phase='reviewed',pending='formal_1')
  st.update(status='core126a_formal_ready',updated=stamp(),next_step='原盘满载固定四步正式10箱，每轮核验通过后接续。')
  atomic(pc/'state.json',st)
  print('registered',stamp(),q['pending'],a['runs'][2]['directory'])

if __name__=='__main__':register_formal110()
