import runpy
from pathlib import Path
base98=runpy.run_path('build/bench/D2-opt2-integration/postcompare/chain-v97f/run.py')
globals().update({k:v for k,v in base98.items()if not k.startswith('_')})
import statistics,math,collections
S98=Path('scripts/bench')
Q98=W/'matched-parallel-qualification-v2.json'
F98=W/'matched-parallel-formal-order.json'
K98=W/'multicore-236/starryos-2.elf'
def kernel98():
 k=sha(K98)
 assert k=='5541b1886edefa4faf0baaf437831e661e27640f7b9364f91bd050d1f39bab96'!=st['chain202a']['kernel']
 assert sha(pc/'kernel-ack-v89a/starryos.elf')==st['chain97f']['kernel']==read(pc/'kernel-ack-v89a/audit-complete.json')['after']
 return k
def lease98(g):
 lease97f(g)
 f=st['chain97f']
 assert len(f['records'])==5 and f['phase']=='complete_reviewed'
 assert sha(f['report'])==f['report_sha'] and sha(f['summary'])==f['summary_sha']
 assert sha(st['parallel_baseline97']['file'])==st['parallel_baseline97']['sha']
 assert not list(fm.qemu_pids()) and not st['current_trial'] and read(pc/'state.json')==st
 assert priority.inherited_slot()==os.getpid()
 for z in st.get('parallel98',{}).get('history',[]):
  t=B/z['directory']
  assert sha(t/'priority-verdict.json')==z['verdict'] and read(t/'priority-verdict.json')['released']
  assert sha(z['summary'])==z['summary_sha'] and sha(z['report'])==z['report_sha']
def versions98(tag):
 assert re.fullmatch('v[0-9]{2,3}[a-z]{1,2}',tag)
 return pc/('parallel-'+tag),W/('postcompare-parallel-'+tag+'.json'),W/('postcompare_parallel_'+tag+'_clock.py')
def template98(tag,formal):
 orig_file=F98 if formal else Q98
 row=read(orig_file)['runs'][1]
 assert row['side']=='joint' and row['group']=='Opt1+Opt2' and row['formal']==formal
 assert row['iterations']==(30 if formal else 8) and row['deadline_ms']==[1000,1000,500]
 assert row['revision']=='vision-poll-v1' and row['loads']==['idle','s4'] and row['group_round']==(1 if formal else 2)
 assert all(sha(k)==v for k,v in row['source_sha256'].items())
 return row
def derive98(tag,formal,seed_file,expected,origin):
 root,order,clock=versions98(tag)
 base=template98(tag,formal)
 src=Path(base['clock']).read_text()
 def change(a,b):
  nonlocal src
  assert src.count(a)==1,a[:60]
  src=src.replace(a,b)
 header=('formal'if formal else'qual')+'-parallel-v2-'
 change('trial_name="'+header+'"','trial_name="'+header+tag+'-"')
 change('assert spec==read(w/"'+(F98 if formal else Q98).name+'")["runs"][spec["index"]-1]', '''assert spec==read(w/"'''+order.name+'''")["runs"][0] and spec["index"]==1
        owner=read(w/"postcompare/state.json")
        assert owner["current_trial"]==tag==spec["directory"] and owner["parallel98"]["phase"]=="running"
        assert owner["parallel98"]["running"]["owner"]==inherited_slot()
        assert sha(w/"'''+order.name+'''")==owner["parallel98"]["order_sha"]''')
 start=src.index('        versioned=read(w/"ce-validation"/spec["revision"]')
 end=src.index('        assert versioned["navigation"]',start)
 src=src[:start]+'''        sealed=read(w/spec["image_seal"])
        assert sha(w/spec["image_seal"])==spec["image_seal_sha"]
        assert sealed["verified"] and sealed["donor_trial"]==source.name and combined and cycles
        assert sealed["kernel"]==pair["kernel"]==spec["control_kernel"]
        assert sealed["original_solver_sha256"]==spec["solver_digest"] and sealed["top_sha256"]==spec["seed_image"]
        measurement_kernel=w/"multicore-236/starryos-2.elf"
        assert sha(measurement_kernel)==spec["kernel"]=='5541b1886edefa4faf0baaf437831e661e27640f7b9364f91bd050d1f39bab96'
        versioned=dict(sealed,kernel=spec["kernel"],parent_kernel=sealed["kernel"],candidate=spec["candidate"])
'''+src[end:]
 change('scripts/bench/native_parallel_measure.py','scripts/bench/parallel_mc237.py')
 change('update=verified_patch(mod,[("            budget = min(400_000_000, stored-100_000_000, _request_start+10_000_000_000-selected_at) if stored>250_000_000 else 0","""            pending = self._frames.pending_time(key, previous)\n            # Only wait on a real, newer physical sample already being encoded.\n            # Avoid waiting for a future camera tick. The unchanged request\n            # clock includes all encoding, transport and scheduling delays.\n            budget = min(100_000_000, stored-100_000_000, _request_start+10_000_000_000-selected_at) if stored>250_000_000 and pending>previous.captured_mono_ns else 0"""),\n("returned_ns=done, budget_ns=max(0,budget))","returned_ns=done, budget_ns=max(0,budget), pending_ns=pending)")])\n','update=verified_patch(mod,[("            budget = min(400_000_000, stored-100_000_000, _request_start+10_000_000_000-selected_at) if stored>250_000_000 else 0","""            pending = self._frames.pending_time(key, previous)\n            interval_ns = self._frames.publication_interval_ns(key)\n            near_tick = stored >= interval_ns - 50_000_000\n            # Include one regular publication if the frame is within half the\n            # existing 100 ms wait budget of its nominal replacement time.\n            # Do not trigger a render or reset the request clock.\n            budget = min(100_000_000, stored-100_000_000, _request_start+10_000_000_000-selected_at) if stored>250_000_000 and (pending>previous.captured_mono_ns or near_tick) else 0"""),\n("returned_ns=done, budget_ns=max(0,budget))","returned_ns=done, budget_ns=max(0,budget), pending_ns=pending, interval_ns=interval_ns, near_tick=near_tick)")])\n')
 change('    def pending_time(self, key, previous):','    def publication_interval_ns(self, key):\n        with self._lock:\n            return round(self._producers[key].interval * 1_000_000_000)\n\n    def pending_time(self, key, previous):')
 change('    def publication_interval_ns(self, key):\n        with self._lock:\n            return round(self._producers[key].interval * 1_000_000_000)\n\n','    def publication_interval_ns(self, key):\n        with self._lock:\n            active = self._producers[key]\n        with active.condition:\n            spans = getattr(active, "depth_spans", ())\n            return sorted(spans)[2] if len(spans) == 5 else 0\n\n')
 change('near_tick = stored >= interval_ns - 50_000_000','near_tick = interval_ns > 0 and stored >= interval_ns - 50_000_000')
 change('hub_patch=verified_patch(hub,[\n','hub_patch=verified_patch(hub,[\n(\'                    producer.sequence = next_sequence\', \'                    old = producer.frame\\n                    if (getattr(producer, "track_depth", False) and old is not None and getattr(frame, "captured_mono_ns", 0)\\n                            and getattr(old, "captured_mono_ns", 0)\\n                            and getattr(frame.metadata, "generation", None) == getattr(old.metadata, "generation", None)\\n                            and frame.captured_mono_ns > old.captured_mono_ns):\\n                        lag = time.monotonic_ns() - old.captured_mono_ns\\n                        producer.depth_spans = (*getattr(producer, "depth_spans", ())[-4:], lag)\\n                    else:\\n                        producer.depth_spans = ()\\n                    producer.sequence = next_sequence\'),\n(\'            producer.thread = threading.Thread(\', \'            producer.track_depth = key.endswith(":camera.depth")\\n            producer.thread = threading.Thread(\'),\n')
 change('D2-hwaccel-verification/run_live.py','D2-hwaccel-verification/run_live_mc237.py')
 change('parallel_q2_prepare.py','parallel_q2_prepare_mc237.py')
 change('        (guest/name).symlink_to(item.resolve(strict=True))','''        if name=="smp":
            assert spec["vcpu"]==2 and item.read_text().strip()=="1"
            with (guest/name).open("x") as f:f.write("2"+chr(10))
        else:
            (guest/name).symlink_to(item.resolve(strict=True))''')
 compile(src,str(clock),'exec')
 name=base['directory'].replace(header,header+tag+'-')
 assert name!=base['directory'] and origin['top_sha256']==base['seed_image']
 assert expected['original_solver_sha256']==origin['original_solver_sha256']
 assert expected['kernel']==base['kernel'] and expected['donor_trial']==origin['donor_trial']
 assert sha(expected['image'])==expected['top_sha256']
 assert (base['solver_seconds'],base['vcpu'],base['mib'],base['batch_size'])==(3,1,4096,3)
 return src,dict(base,vcpu=2,directory=name,clock=str(clock.resolve()),index=1,seed_image=expected['top_sha256'],kernel=kernel98(),control_kernel=base['kernel'],candidate=tag,registered=stamp(),reference_trial=base['directory'],reference_order=sha(F98 if formal else Q98),solver_digest=expected['original_solver_sha256'],image_seal=str(seed_file.relative_to(W)),image_seal_sha=sha(seed_file))
def register98(tag,formal,seed_file,description):
 with contextlib.ExitStack() as g:
  lease98(g)
  root,order,clock=versions98(tag)
  prior=st.get('parallel98',{})
  assert not prior or prior['phase']=='reviewed'
  if formal:
   assert prior['history'][-1]['qualified'] and prior['history'][-1]['seed']==read(seed_file)['top_sha256'] and prior['history'][-1]['kernel']==kernel98()
  orig=read(Q/'vision-poll-v1/joint/seal.json')
  src,row=derive98(tag,formal,seed_file,read(seed_file),orig)
  paths=[root,order,clock,B/row['directory'],Q/'jobs'/(row['directory']+'.json'),Path('/tmp')/('eos-'+row['directory'][3:])]
  assert not any(t.exists()for t in paths)
  root.mkdir();write_once(root/'validation.lock','');write_once(clock,src)
  row['source_sha256'].update({str(p.resolve()):sha(p)for p in (clock,Path(__file__),seed_file,S98/'postcompare_native_parallel_v98c.py',S98/'stage_postcompare_parallel_v98.py',W/'postcompare_parallel_receipts_v98c.py',pc/'kernel-ack-v89a/audit-complete.json',Q/'parallel-v106a/joint/serving.py',Q/'parallel-v106a/joint/drain-check.json',K98,S98/'parallel_mc237.py',W/'parallel_q2_prepare_mc237.py',B/'D2-hwaccel-verification/run_live_mc237.py',Path(__file__).with_name('review.py'),Path(__file__).with_name('prepare.py'))})
  reg=dict(runs=[row],description=description,registered=stamp(),base='ed50f4d',previous=prior.get('tag'))
  write_once(root/'registration.json',reg);write_once(order,reg)
  assert sha(order)==sha(root/'registration.json')
  st.update(parallel98=dict(tag=tag,history=prior.get('history',[]),phase='ready',formal=formal,order=str(order),order_sha=sha(order),runner=str(Path(__file__))),updated=stamp(),status='parallel_'+tag+'_ready',next_step=description)
  atomic(pc/'state.json',st)
  print(stamp(),tag,row['directory'],row['iterations'],row['seed_image'][:16],row['kernel'][:16])

def launch98(tag):
 os.umask(0o077)
 with contextlib.ExitStack() as g:
  lease98(g)
  root,order,clock=versions98(tag);z=st['parallel98']
  assert z['phase']=='ready'and tag==z['tag'] and sha(order)==sha(root/'registration.json')==z['order_sha']
  row,=read(order)['runs'];name=row['directory'];t=B/name
  assert all(sha(k)==v for k,v in row['source_sha256'].items())
  seed=read(W/row['image_seal'])
  donor=Path('/tmp')/('eos-'+seed['donor_trial'][3:])
  assert sha(seed['image'])==row['seed_image']and sha(donor/'starryos.elf')==row['control_kernel']and kernel98()==row['kernel']
  job=Q/'jobs'/(name+'.json')
  assert not any(p.exists()for p in [t,job,Path('/tmp')/('eos-'+name[3:]),root/(name+'.start.json')])
  cmd=[sys.executable,'-Bu',str(clock),str(row['group_round']),'--measure=motion','--motion-label=parallel-'+('D' if row['formal']else'Q'),'--gate','--feedback','--reuse='+str(donor),'--combined','--cycles']
  write_once(job,row)
  rec=dict(started=stamp(),directory=name,formal=row['formal'],owner=os.getpid(),wall=time.time_ns(),mono=time.monotonic_ns(),boot=time.clock_gettime_ns(time.CLOCK_BOOTTIME))
  write_once(root/(name+'.start.json'),rec)
  st.update(status='parallel_'+tag+'_running',current_trial=name,updated=stamp())
  z.update(phase='running',running=rec)
  atomic(pc/'state.json',st);print(stamp(),name,flush=True)
  with (root/(name+'.log')).open('x')as log:rc=monitor86(cmd,log,t,root)
  raw=read(t/'measurement.json') if (t/'measurement.json').exists()else {}
  rel=read(t/'exp_a/scene-release.json') if (t/'exp_a/scene-release.json').exists()else {}
  pid=read(t/'private-runtime.json')['pid'] if (t/'private-runtime.json').exists()else None
  clean=bool(not list(fm.qemu_pids())and (not pid or not Path('/proc',str(pid)).exists())and rel.get('guest_released')and rel.get('scene_released'))
  end=dict(rec,ended=stamp(),returncode=rc,passed=bool(rc==0 and raw.get('passed')),released=clean,wall_end=time.time_ns(),mono_end=time.monotonic_ns(),boot_end=time.clock_gettime_ns(time.CLOCK_BOOTTIME))
  if t.is_dir():write_once(t/'priority-verdict.json',end)
  write_once(root/(name+'.end.json'),end)
  z.update(phase='audit_pending' if clean else 'release_review',running=None,last=end)
  st.update(status='parallel_'+tag+'_'+z['phase'],current_trial=None if clean else name,updated=stamp())
  atomic(pc/'state.json',st);print(stamp(),sel(end,'returncode passed released'),flush=True)
if __name__=='__main__':launch98(sys.argv[1])
