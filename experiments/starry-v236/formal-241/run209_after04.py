import runpy
from pathlib import Path
pc=Path('build/bench/D2-opt2-integration/postcompare')
mod=runpy.run_path(str(pc/'s4-v92a-formal/run.py'))
globals().update({k:v for k,v in mod.items() if not k.startswith('_')})
D93=pc/'chain-v93a'; M93=W/'postcompare-chain-v93a.json'
def lease93(g):
 lease92(g)
 for z in ('board-design','board-matched','chain-series','design-native-idle-series','fixed-idle-series','parallel-section','pilot-drop-section','empty-stop-section','vision-section','motion-section'):
  path=W/(z+'.lock')
  if path.exists():fcntl.flock(g.enter_context(path.open('r')),fcntl.LOCK_EX|fcntl.LOCK_NB)
 f=st['fixed92']
 assert f['phase']=='complete_reviewed' and len(f['records'])==12 and not f.get('pending')
 assert sha(W/'postcompare-fixed-v92a-formal.json')==f['order_sha256']==sha(D92/'registration.json')
 assert all(sha(Path(p))==d for p,d in f['sealed'].items())
 for k in ['report','summary','comparison']:assert sha(Path(f[k]))==f[k+'_sha']
 for r in f['records']:
  t=B/r['directory']
  assert read(t/'priority-verdict.json')['released'] and r['passed'] and sha(t/'v92-reviewed.json')==r['review_sha256']
  assert sha(t/'fixed-result.json')==r['result'] and sha(t/'loaded-joint-reference.jsonl')==r['joint_raw']
 assert not (Q/'priority.active').exists()
 if 'chain93' in st:
  z=st['chain93']
  assert sha(M93)==z['order_sha']==sha(D93/'registration.json')
  assert all(sha(k)==v for k,v in z['sealed'].items())
  for r in z['records']:
   t=B/r['directory']
   assert read(t/'priority-verdict.json')['released'] and sha(t/'v93-reviewed.json')==r['review_sha']
   assert sha(t/'design-s4-chain.json')==r['result']

D94=pc/'chain-v94a'; T94=s/'stage_verify_wait_v94.py'; U94=Q/'verify-wait-v94/joint';M94=W/'postcompare-chain-v94a.json'
def lease94(g):
 lease93(g)
 f=st['chain93']
 assert f['phase']=='complete_with_failures' and len(f['records'])==5 and [v['passed']for v in f['records']]==[True,True,True,False,True]
 assert sha(f['report'])==f['report_sha'] and sha(f['summary'])==f['summary_sha']
 assert all(sha(dc/v['csv'])==v['csv_sha']for v in f['records'])
 assert read(D93/'pair4-cause.json')['confirmed']==0
 if 'chain94'in st:
  dd=st['chain94']
  assert all(sha(k)==h for k,h in dd['sealed'].items())
  if dd.get('order_sha'):assert sha(M94)==sha(D94/'registration.json')==dd['order_sha']
D95=pc/'chain-v95a'; U95=Q/'plan-scope-v95/joint';S95=U95.parent/'server'; M95=W/'postcompare-chain-v95a.json'
patch95=Path('platform/guest/patches/server/plan-device-scope.opt-in.patch')
go95=Path.home()/'.local/opt/go-1.25.4/bin';cc95=Path.home()/'local/bin'
def lease95(g):
 lease94(g)
 f=st['chain94']
 assert f['phase']=='diagnostic_reviewed' and not f['promoted'] and len(f['records'])==1 and sha(f['report'])==f['report_sha'] and sha(f['summary'])==f['summary_sha']
 for r in f['records']:
  t=B/r['directory']
  assert read(t/'priority-verdict.json')['released'] and sha(t/'v94-reviewed.json')==r['review_sha'] and r['passed']
 if 'chain95'in st:
  z=st['chain95']
  assert all(sha(k)==h for k,h in z['sealed'].items())
  if z.get('order_sha'):assert sha(M95)==sha(D95/'registration.json')==z['order_sha']

D95F=pc/'chain-v95f'; M95F=W/'postcompare-chain-v95f.json'
def lease95f(g):
 lease95(g)
 f=st['chain95']
 assert f['phase']=='diagnostic_reviewed' and len(f['records'])==1 and sha(f['report'])==f['report_sha'] and sha(f['summary'])==f['summary_sha']
 for r in f['records']:
  t=B/r['directory']
  assert read(t/'priority-verdict.json')['released'] and sha(t/'v95-reviewed.json')==r['review_sha'] and r['passed']
 if 'chain95f'in st:
  z=st['chain95f']
  assert all(sha(k)==h for k,h in z['sealed'].items())
  assert sha(M95F)==sha(D95F/'registration.json')==z['order_sha']
  for r in z['records']:
   t=B/r['directory']
   assert read(t/'priority-verdict.json')['released'] and sha(t/'v95f-reviewed.json')==r['review_sha'] and sha(t/'design-s4-chain.json')==r['result']
   assert sha(Path('docs')/r['csv'])==r['csv_sha']
 assert read(pc/'state.json')==st and not list(fm.qemu_pids()) and st['current_trial'] is None
def trial95f(j):return B/read(M95F)['runs'][j-1]['directory']

D96=pc/'chain-v96a'; M96=W/'postcompare-chain-v96a.json';U96=Q/'placement-entry-v96/joint'
F96=s/'stage_placement_entry_v96.py';patch96=Path('platform/guest/patches/ability/placement-entry-age.opt-in.patch')
gt96=Q/'fixed-depth-wire-v81/joint/managed_gate.py'
def lease96(g):
 lease95f(g)
 f=st['chain95f']
 assert f['phase']=='stopped_failure_reviewed' and len(f['records'])==1 and not f['records'][0]['passed']
 for k in ['report','summary','cause']:assert sha(f[k])==f[k+'_sha']
 assert read(f['cause'])['no_submission'] and read(f['cause'])['gate']['hold_confirmed']
 if 'chain96'in st:
  z=st['chain96']
  assert all(sha(k)==h for k,h in z['sealed'].items())
  if z.get('order_sha'):assert sha(M96)==sha(D96/'registration.json')==z['order_sha']

D97=pc/'chain-v97a'; M97=W/'postcompare-chain-v97a.json';U97=Q/'release-reader-v97/joint'
F97=s/'stage_release_reader_v97.py';patch97=Path('platform/guest/patches/ability/release-reader.opt-in.patch')
def lease97(g):
 lease96(g)
 f=st['chain96']
 assert f['phase']=='diagnostic_failure_reviewed' and len(f['records'])==1 and not f['records'][0]['passed']
 for k in ['report','summary','cause']:assert sha(f[k])==f[k+'_sha']
 r=f['records'][0];t=B/r['directory']
 assert sha(t/'v96-reviewed.json')==r['review_sha'] and read(t/'priority-verdict.json')['released']
 assert read(f['cause'])['one_side_released'] and not read(f['cause'])['can_replay']
 if 'chain97'in st:
  z=st['chain97']
  assert all(sha(k)==h for k,h in z['sealed'].items())
  if z.get('order_sha'):assert sha(M97)==sha(D97/'registration.json')==z['order_sha']

D135=pc/'chain-v209a'; M135=W/'postcompare-chain-v209a.json'
def main(j):
 os.umask(0o077)
 with contextlib.ExitStack() as g:
  runpy.run_path(str(pc/'serial-v135/pair149.py'))['locked'](g)
  assert read(pc/'state.json')==st and not st['current_trial']
  z=st['chain209a']
  assert all(sha(k)==h for k,h in z['sealed'].items())
  assert sha(M135)==sha(D135/'registration.json')==z['order_sha']
  for prev in z['records']:
   if prev['pair']==4:
     receipt=Path(__file__).resolve().parent
     prior=read(receipt/'failure-review.json')['chain-s4-004']
     assert j==5 and not prev['passed'] and prev['review_authorized_next'] and prev['review_sha']=='299dff60e34cf8beeee5a66ebe0218eca6e2f75b13205838a1ce49182bd818d8'
     assert sha(receipt/'accepted/chain-s4-004.json')=='85e626a94fccc9003cf004b1744f8febdf31ba6b7649fb3104b0c721478b0be0'
     assert prior['safe_to_continue'] is True and prior['receipt']=='64bcd39061fc8458bff638dd830373f0491bdd668121aec0ebdf6fbbac9c96a8'
     assert prev==read(receipt/'proofs'/(prev['dispatch']+'.json'))['review']
   elif not prev['passed']:
     receipt=Path(__file__).resolve().parent
     prior=read(receipt/'failure-review.json')['chain-s4-003']
     assert sha(receipt/'accepted/chain-s4-003.json')=='b3c301a0a5977b9bffcf58c64c5405f58cb51685d88f248033a69522ba61097f'
     assert prior['safe_to_continue'] is True and prior['receipt']=='2384d25177f54388d275d117497a9dae01ad44478d0ed9882bc81c05abad9597'
     assert prev['pair']==3 and j==5 and prev['review_authorized_next'] and prev['review_sha']=='39871e78e6e7ba7af90c48969d23ebc38892616b6ecdfbebd52975c03091d724'
     assert prev==read(receipt/'proofs'/(prev['dispatch']+'.json'))['review']
   assert sha(B/prev['directory']/'v209a-reviewed.json')==prev['review_sha']
   assert sha(B/prev['directory']/'design-s4-chain.json')==prev['result']
  import socket,ssl
  cred=Path(os.environ.get('DEEPSEEK_API_KEY_FILE') or (Path.home()/'.config/embodied-sim/deepseek-key'))
  assert cred.is_file() and cred.stat().st_size>10
  os.environ.pop('DEEPSEEK_API_KEY',None)
  with socket.create_connection(('api.deepseek.com',443),timeout=12) as sock:
   with ssl.create_default_context().wrap_socket(sock,server_hostname='api.deepseek.com')as tls:assert tls.version()
  z=st['chain209a']
  assert z['phase'] in ('ready','reviewed') and 1<=j==len(z['records'])+1<=5 and all(r['passed'] or r.get('review_authorized_next')for r in z['records'])
  r=read(M135)['runs'][j-1]
  t=B/r['directory']
  assert r['pair']==j and not t.exists() and not (Path('/tmp')/('eos-'+t.name[3:])).exists()
  assert priority.inherited_slot()==os.getpid()
  donor=read(B/read(W/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
  cmd=[sys.executable,'-Bu',str(W/'postcompare_chain_v209a_clock.py'),str(j),'--formal-s4-carry','--measure=carry','--gate','--feedback','--reuse=/tmp/eos-'+donor['joint'][3:],'--combined','--cycles']
  rec=dict(index=j,started=stamp(),directory=t.name,formal=True,load='S4',owner=os.getpid(),wall=time.time_ns(),mono=time.monotonic_ns(),boot=time.clock_gettime_ns(time.CLOCK_BOOTTIME))
  write_once(D135/(t.name+'.start.json'),rec)
  st.update(status='chain_running',current_trial=t.name,updated=stamp())
  z.update(phase='running',running=rec)
  atomic(pc/'state.json',st)
  print(stamp(),t.name,flush=True)
  with (D135/(t.name+'.log')).open('x')as log:
   rc=monitor86(cmd,log,t,D135)
  raw=read(t/'design-s4-chain.json') if (t/'design-s4-chain.json').exists()else {}
  rel=read(t/'exp_a/scene-release.json') if (t/'exp_a/scene-release.json').exists()else {}
  pid=read(t/'private-runtime.json')['pid'] if(t/'private-runtime.json').is_file()else None
  nohost=not pid or not Path('/proc',str(pid)).exists()
  clean=bool(not list(fm.qemu_pids()) and nohost and rel.get('guest_released') and rel.get('scene_released'))
  verdict=dict(rec,ended=stamp(),passed=bool(rc==0 and raw.get('passed')),returncode=rc,submitted=raw.get('submitted'),completed=raw.get('completed_workflows'),physical=raw.get('physical_successes'),released=clean,wall_end=time.time_ns(),mono_end=time.monotonic_ns(),boot_end=time.clock_gettime_ns(time.CLOCK_BOOTTIME))
  if t.is_dir():write_once(t/'priority-verdict.json',verdict)
  write_once(D135/(t.name+'.end.json'),verdict)
  phase='audit_pending' if clean else 'release_review'
  z.update(phase=phase,running=None,last=verdict)
  st.update(status='chain_'+phase,current_trial=None if clean else t.name,updated=stamp())
  atomic(pc/'state.json',st)
  print(stamp(),sel(verdict,'returncode submitted completed physical passed released'),flush=True)
if __name__=='__main__':main(int(sys.argv[1]))
