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


D=C/'formal-241'
K2='5541b1886edefa4faf0baaf437831e661e27640f7b9364f91bd050d1f39bab96'
first_digest='3ab0f6757e6e352988f5991afb8d4bf2d6fe873944abdaa841f668e8bf3bb7fb'
def verify(s,versions=(236,237)):
 assert __debug__ and versions==(236,237)
 seed=read(Q/'parallel-v106a/joint/seal.json')['top_sha256']
 old=C/'parallel-236'
 assert sha(old/'accepted.json')==first_digest
 files=[];seen=set();boots=set();previous=None
 entries=s['parallel98']['history'][-len(versions):]
 assert [e['tag']for e in entries]==['v%dq'%n for n in versions]
 assert s['parallel98']['phase']=='reviewed' and not s['current_trial']
 x=runpy.run_path(str(R/'parallel.py'))
 x['inspect'].__globals__['z']=dict(x['z'],kernel=K2)
 for n,e in zip(versions,entries):
  folder=C/('parallel-%d'%n);tag=e['tag'];t=B/e['directory']
  assert t.name=='D2-qual-parallel-v2-'+tag+'-opt12-cycles-r2'
  a=read(folder/'accepted.json');ph=read(folder/'phase.json');ticket=read(folder/'ticket.json')
  assert ph['phase']=='reviewed' and ph['scores']==a['scores'] and not (folder/'pending.json').exists()
  assert ticket==a['ticket'] and ticket['version']==tag and e==a['review']
  assert ticket['kernel']==e['kernel']==K2 and ticket['image']==e['seed']==seed
  order=W/('postcompare-parallel-'+tag+'.json')
  reg=read(order);r,=reg['runs']
  if previous:assert reg['previous']==previous
  previous=tag
  assert r['directory']==t.name and r['seed_image']==seed and r['kernel']==K2 and r['candidate']==tag
  assert not r['formal'] and r['qualification_only'] and r['iterations']==8 and r['loads']==['idle','s4']
  assert r['batch_size']==3 and r['deadline_ms']==[1000,1000,500] and r['solver_seconds']==3 and r['vcpu']==2 and r['mib']==4096
  assert r['strict_s4_requested'] and len(ticket['files'])==5
  for src,h in ticket['files'].items():
   f=Path(src);preview=folder/('preview-'+f.name)
   assert sha(f)==sha(preview)==h==r['source_sha256'][str(f.resolve())]
   assert f.read_text().replace(str(n),'236')==(old/('preview-'+f.name.replace(str(n),'236'))).read_text()
   files.extend([f,preview])
  observed=t/'qemu-identity.json';initial=t/'exp_a/measured-vcpus.json';start=t/'formal-start.json'
  live=read(start);obs=read(observed);hw=read(initial)
  assert hw['pid']==obs['pid']==live['guest_pid'] and hw['boot_id']==obs['boot_id']
  assert live['kernel']==K2 and live['resources']==dict(vcpu=2,mib=4096,acceleration='kvm',solver_wall_s=3)
  assert not live['formal'] and live['strict_s4_requested']
  for z in [hw,obs]:
   assert z['kvm_vm_open'] and z['kvm_device_open'] and z['vcpu_handles']==['0','1']
   assert z['launch_flags']=={'-machine':'q35','-accel':'kvm','-cpu':'host','-smp':'2','-m':'4G'}
  boot=(obs['boot_id'],obs['pid'],hw['observed']);assert boot not in boots;boots.add(boot)
  verdict=x['inspect'](e,False);assert verdict==a['results'] and len(verdict)==16
  q=read(e['summary']);c=q['counters']
  assert c['buffer_imported_objects']==c['vision_frame_accepts']==16 and c['vision_frame_rejects']==0
  assert c['accel_worker_grants']==c['accel_worker_finishes']==c['accel_terminal']>=16
  for mode in ('idle','s4'):
   for rr in q['loads'][mode]['rounds']:
    assert [y['budget_ms'] for y in rr['requests']]==[1000,1000,500]
    for y in rr['requests']:
     assert y['invocation']==y['observed_invocation'] and y['invocation'] not in seen
     seen.add(y['invocation'])
     assert y['terminal']=='completed' and 0<y['elapsed_ms'] and y['deadline_miss']==(y['elapsed_ms']>y['budget_ms'])
  assert all(v[2] is True for v in verdict) and e['idle']==e['s4']==8
  assert sha(folder/'accepted.json')=={236:first_digest,237:'664e2c5a1e8d9c8a22e63b693a91201bbbd9a2eff6b2e10c9c16e6ba546716d2'}[n]
  assert sha(t/'priority-verdict.json')==e['verdict'] and read(t/'priority-verdict.json')['released']
  assert sha(e['summary'])==e['summary_sha'] and sha(e['csv'])==e['csv_sha']
  measurement=read(t/'measurement.json')
  assert all(measurement['checks'].values()) and measurement['trajectory_samples']>0 and measurement['max_base_mm']==0
  assert read(t/'direct/result.json')['platform']['s4']['interference_receipt']['verified']
  start_c=read(t/'counters-before.json');end_c=read(t/'counters-after.json')
  delta={k:v-start_c[k]for k,v in end_c.items()if k.startswith(('sc_pf_','smp_ai_','smp_sensor_'))}
  assert delta['sc_pf_large']>0 and delta['sc_pf_errors']==delta['smp_ai_failed']==delta['smp_sensor_failures']==0
  assert delta['smp_sensor_primary']==delta['smp_sensor_frames']==16
  assert delta['smp_sensor_restored']==delta['smp_sensor_relocated'] and delta['smp_ai_moved']==delta['smp_ai_restored']
  assert delta['smp_ai_moved']+delta['smp_ai_local']==delta['smp_ai_eligible']>0
  files.extend([t/'counters-before.json',t/'counters-after.json',t/'measurement.json',t/'direct/result.json',folder/'faults.json'])
  files.extend([order,folder/'accepted.json',folder/'ticket.json',folder/'phase.json',initial,observed,start,Path(e['summary']),Path(e['csv']),Path(e['report']),t/'priority-verdict.json',t/'exp_a/scene-release.json'])
 assert len(seen)==48*len(versions)
 return files
