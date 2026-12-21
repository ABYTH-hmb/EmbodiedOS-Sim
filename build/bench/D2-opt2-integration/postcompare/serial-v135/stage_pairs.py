"""Produce sealed copies only. Installation under the original lock is deferred."""
from pathlib import Path
import datetime as dt,sys,runpy,json,os,subprocess,hashlib
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';S=Path('scripts/bench');R=P/'serial-v135'
D=P/'chain-v135a';F=R/'pairs';Q=W/'ce-validation'
read=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def once(p,data):
 p.parent.mkdir(exist_ok=True,parents=True)
 if p.exists():assert p.read_text()==data
 else:
  with p.open('x')as f:f.write(data)
def stage():
 assert __debug__
 os.umask(0o077)
 st=read(P/'state.json');a=st['core132a'];orig=st['chain97f']
 assert orig['phase']=='complete_reviewed' and len(orig['records'])==5
 assert a['kernel']==orig['kernel'] and sha(a['order'])==a['order_sha256']
 assert sha(orig['order'])==orig['order_sha']
 src=read(orig['order']);hw=read(a['order'])['runs'][2:]
 img=read(Q/'stream-pair-v120/joint/seal.json')
 assert img['top_sha256']==a['seed'] and img['pair_revision']=='stream-pair-v120'
 assert read(Q/'verify-entry-v112/joint/seal.json')['fixed_parent']==orig['seed']
 assert a['records'][1]['passed'] and not a['records'][1]['formal']
 t=(F/'time.txt')
 if not t.exists():once(t,dt.datetime.now().astimezone().isoformat(timespec='seconds'))
 tag=t.read_text()
 src.update(version='v135a',registered=tag)
 assert len(src['runs'])==5 and len(hw)==10
 for i,row in enumerate(src['runs']):
  h=hw[0]
  assert h['formal'] and h['seed_image']==a['seed'] and h['load']=='S4'
  assert all(row[k]==h[k] for k in ('group','control_kernel','kernel','controller_sha256','runtime_patch_sha','kernel_audit','parent_kernel','kernel_candidate','interference_probe_sha256'))
  assert row['pair']==i+1 and row['directory']==orig['records'][i]['directory']
  row.update(directory=row['directory'].replace('v97f','v135a'),protocol='postcompare-chain-v135a',
   registered=tag,seed_image=a['seed'],revision='stream-pair-v120',hardware_reference=h['directory'],
   image_parent=img['fixed_parent'],hardware_parent=a['seed'],predecessor=orig['records'][i]['directory'],
   qualification=a['records'][1]['directory'],qualification_scope='S4 fixed workload, not language',control=orig['records'][i]['directory'])
  assert row['baseline']==read(R/'plan.json')['stages']['chain-s4']['slots'][i]
  assert not (B/row['directory']).exists()
  assert all(read(B/r)['passed'] for r in row['prerequisites'])
 staged={};files={}
 for name,v in orig['sealed'].items():
  if '97f'not in name:continue
  p=Path(name);assert sha(p)==v
  raw=p.read_text();dst=Path(name.replace('v97f','v135a'))
  assert dst!=p and not dst.exists()
  if p.name=='run.py':
   left,right=raw.split('def main(j):')
   left=left[:left.index('D97F=')]
   raw=left+"D135=pc/'chain-v135a'; M135=W/'postcompare-chain-v135a.json'\ndef main(j):"+right.replace('M97F','M135').replace('D97F','D135').replace("  lease97f(g)", """  runpy.run_path(str(pc/'parallel-runner-v98.py'))['lease98'](g)
  assert read(pc/'state.json')==st and not st['current_trial']
  z=st['chain135a']
  assert all(sha(k)==h for k,h in z['sealed'].items())
  assert sha(M135)==sha(D135/'registration.json')==z['order_sha']
  for prev in z['records']:
   assert prev['passed'] and sha(B/prev['directory']/'v135a-reviewed.json')==prev['review_sha']
   assert sha(B/prev['directory']/'design-s4-chain.json')==prev['result']""")
   assert 'lease98' in raw and 'D97F'not in raw
  if p.name.endswith('97f_clock.py'):
   lines=raw.splitlines(True);new=(W/'postcompare_fixed_v132a_formal_clock.py').read_text().splitlines(True)
   assert 'stage_release_reader' in lines[202] and 'versioned=dict(candidate' in lines[212]
   assert 'postcompare_indices' in lines[495] and 'receipt==read' in lines[504] and 'stage_joint(overlay)'in new[528]
   lines[495:504]=[''.join(new[516:529]).replace('reaction(w,overlay,spec)','reaction(w,overlay,hardware)')]
   lines[202:213]=["    versioned=parent\n    assert parent['top_sha256']==spec['seed_image']==spec['hardware_parent'] and parent['fixed_parent']==spec['image_parent']\n"]
   raw=''.join(lines).replace('from bind_fixed_v92 import validate','from bind_core_v132a import validate')
   raw=raw.replace("    env['EMBODIED_V84_JOINT_TRACE']", """    env['EMBODIED_PAIR_TIMING']=str(out.resolve()/'pair-send-v120.jsonl')
    env["EMBODIED_JOINT_FRAME_TIMING"]=str(out.resolve()/"joint-depth-v132.jsonl")
    env['EMBODIED_V84_JOINT_TRACE']""")
   assert all(x in raw for x in ('bind_core_v132a','JOINT_FRAME_TIMING','reaction(w,overlay,hardware)','stage_stream(overlay)'))
  if p.name.endswith('97f_check.py'):
   raw=raw.replace('postcompare-fixed-v92a-formal.json','postcompare-fixed-v132a-formal.json').replace('"fixed92"','"core132a"')
  if p.name=='audit_pair.py':
   raw=raw.replace('"carry-replan-v1","release-reader-v97")','"carry-replan-v1","release-reader-v97","stream-pair-v120")')
   assert 'stream-pair-v120'in raw
  raw=raw.replace('v97f','v135a').replace('chain97f','chain135a')
  if p.suffix=='.py':compile(raw,str(dst),'exec')
  else:assert p.suffix=='.sh'
  tmp=F/'tree'/dst;once(tmp,raw)
  if p.suffix=='.sh':subprocess.run(['bash','-n',str(tmp)],check=True)
  staged[str(dst)]=str(tmp);files[str(tmp)]=sha(tmp)
 assert len(staged)==10
 once(F/'order.json',json.dumps(src,ensure_ascii=False,indent=2))
 files[str(F/'order.json')]=sha(F/'order.json')
 for p in [Q/'stream-pair-v120/joint/seal.json',S/'bind_core_v132a.py',W/'postcompare_fixed_v132a_formal_clock.py',P/'s4-v132a-formal/review.py',J135(),P/'parallel-runner-v98.py',P/'s4-v92a-formal/review_one.py']:
  files[str(p)]=sha(p)
 once(F/'inventory.json',json.dumps(dict(files=files,install=staged),indent=2))
 runpy.run_path(str(F/'tree'/D/'audit_pair.py'))
 print('candidate',len(staged),len(src['runs']))
def J135():return P/'deadline-v132a/register.py'
if __name__=='__main__':stage()