from pathlib import Path
import runpy,os,json,re
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';F=R/'s1'
m=runpy.run_path(str(R/'relay.py'));z=m['load']();sha=m['sha'];read=m['read'];once=runpy.run_path(str(R/'stage_pairs.py'))['once']
def routed(label):return re.sub(r'-a\d+$','',label).replace('-opt12-cycles-','-v136d-opt12-cycles-')
def stage():
 os.umask(0o077);assert __debug__
 files={};slots=z['stages']['abilities-idle']['slots']
 for key,field in [('route','runs'),('workers','blocks')]:
  p=W/('s1-'+key+'-order.json');q=read(p)
  rows=[]
  for x in q[field]:
   if x['group']!='Opt1+Opt2':continue
   assert x['attempt']==1
   rows.append(dict(x,directory=routed(x['directory'])))
  q[field]=rows;files[W/('serial-v136d-'+key+'.json')]=json.dumps(q,ensure_ascii=False,indent=1)
  assert {r['directory']for r in rows}=={routed(s)for s in slots if '-'+key+'-'in s}
 for key in ('route','sensors','gripper','workers'):
  p=W/('formal_s1_'+key+'.py');v=p.read_text()
  v=v.replace('s1-route-order.json','serial-v136d-route.json').replace('s1-workers-order.json','serial-v136d-workers.json')
  v=v.replace('formal_s1_sensors.py','serial_v136d_sensors.py').replace('formal_s1_gripper.py','serial_v136d_gripper.py')
  v=v.replace('w/"formal-matrix.json"','trial/"ability-ledger.json"').replace('w / "formal-matrix.json"','trial / "ability-ledger.json"')
  assert 'formal-matrix.json'not in v
  files[W/('serial_v136d_'+key+'.py')]=v
 p=W/'run_camera_clock.py';src=p.read_text()
 def edit(old,new):
  nonlocal src
  assert src.count(old)==1,(src.count(old),old[:75]);src=src.replace(old,new)
 edit('    run("run_s4_priority.py")','    from run_s4_priority import inherited_slot\n    assert (workers or s1_route) and inherited_slot() and not (w/"ce-validation/priority.active").exists()')
 edit("tag='D2-'+trial_name;", """assert (s1_route ^ workers) and combined and cycles and gated and trace_feedback and attempt==1
trial_name=trial_name.replace('-opt12-cycles-','-v136d-opt12-cycles-')
tag='D2-'+trial_name;""")
 edit("guest.mkdir(mode=0o700);out.mkdir()", """from run_s4_priority import inherited_slot
owner=read(w/'postcompare/state.json')
assert owner['current_trial']==tag and owner['ability136']['owner']==inherited_slot() and owner['ability136']['phase']=='running'
assert owner['core132a']['kernel']==sha(w/'postcompare/kernel-ack-v89a/starryos.elf')
guest.mkdir(mode=0o700);out.mkdir()
snapshot=read(w/'formal-matrix.json')
ledger=dict(formal_cells=[dict(group=c['group'],case=c['case'],load=c['load'],target=c['target'],attempted=0,passed=0,failed=0,missing=c['target'],trials=[])for c in snapshot['formal_cells'] if c['group']=='Opt1+Opt2'and c['load']=='idle'and c['experiment']=='A/S1'])
assert len(ledger['formal_cells'])==7
save(out/'ability-ledger.json',ledger)""")
 edit('            source=w/"accounting-reclaim-kernel-r1"/name','            source=w/"postcompare/kernel-ack-v89a"/name')
 edit('        expected=metadata["sha256"]',"""        assert metadata["sha256"]==sha(fixed/'starryos.elf')
        expected=owner['core132a']['kernel']
        save(out/'kernel-transition.json',dict(control=metadata["sha256"],observed=expected,donor=previous["stage"]))""")
 edit('    if measurement_kernel is not None:\n        assert sha(guest/"starryos.elf")==spec["kernel"]',"""    if workers:
        assert sha(guest/'starryos.elf')==owner['core132a']['kernel']
        cfg.update(kernel_path=str((guest/'starryos.elf').resolve()),kernel_sha256=owner['core132a']['kernel'])
        save(out/'kernel-transition.json',dict(control=pair['kernel'],observed=cfg['kernel_sha256'],donor=source.name))
    if not workers and measurement_kernel is not None:
        assert sha(guest/"starryos.elf")==spec["kernel"]""")
 edit('        if name=="starryos.elf" and measurement_kernel is not None:',"""        if workers and name=='starryos.elf':
            item=w/'postcompare/kernel-ack-v89a/starryos.elf'
        if name=="starryos.elf" and measurement_kernel is not None:""")
 edit("run('formal_s1_route.py',guest)","run('serial_v136d_route.py',guest)");edit("run('formal_s1_workers.py',guest)","run('serial_v136d_workers.py',guest)")
 files[W/'serial_v136d_s1_clock.py']=src
 inv={}
 for dst,txt in files.items():
  assert not dst.exists()
  if dst.suffix=='.py':compile(txt,str(dst),'exec')
  t=F/dst.name;once(t,txt);inv[str(dst)]=dict(path=str(t),digest=sha(t))
 once(F/'manifest.json',json.dumps(inv,indent=1))
 print('idle S1 guests',len(slots),'modules',len(files))
if __name__=='__main__':stage()