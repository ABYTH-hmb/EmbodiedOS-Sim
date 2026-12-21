from pathlib import Path
import runpy,os,json
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';Q=W/'ce-validation';F=R/'pilot'
m=runpy.run_path(str(R/'relay.py'));z=m['load']();read=m['read'];sha=m['sha'];once=runpy.run_path(str(R/'stage_pairs.py'))['once']
def stage():
 assert __debug__
 os.umask(0o077)
 if not (F/'created.txt').exists():once(F/'created.txt',m['now']())
 p=W/'pilot_drop_v1_clock.py';dest=W/'serial_v136c_pilot_drop_v1_clock.py'
 raw=p.read_text()
 def change(old,new):
  nonlocal raw
  assert raw.count(old)==1
  raw=raw.replace(old,new)
 change('trial_name="formal-pilotdrop-v1-"+trial_name','trial_name="formal-pilotdrop-v1-v136c-"+trial_name')
 change('        assert spec==read(w/"matched-pilot-drop-order-v1.json")["runs"][spec["index"]-1]',"""        orig=read(w/"matched-pilot-drop-order-v1.json")["runs"][spec["index"]-1]
        assert orig==read(w/"ce-validation/jobs"/(spec['reference_trial']+'.json'))
        assert all(orig[k]==spec[k]for k in orig.keys()-{'kernel','registered','directory','source_sha256','clock'})
        reg=w/'postcompare/serial-v135/pilot/pilot-drop.json';owner=read(w/'postcompare/state.json')
        assert owner['current_trial']==tag and owner['pilot136']['phase']=='running' and owner['pilot136']['owner']==inherited_slot()
        assert sha(reg)==owner['pilot136']['order_sha'] and read(reg)['runs'][n-1]==spec
        assert sha(Path(__file__))==spec['clock_sha'] and spec['kernel']==owner['core132a']['kernel']""")
 change('versioned["verified"] and versioned["kernel"]==spec["kernel"] and versioned["donor_trial"]==source.name','versioned["verified"] and versioned["kernel"]==orig["kernel"]==spec["parent_kernel"] and versioned["donor_trial"]==source.name')
 change('            measurement_kernel=inode_reader_kernel(w,"joint" if combined else "independent",versioned,pair["kernel"])',"""            parent_kernel=inode_reader_kernel(w,"joint" if combined else "independent",versioned,pair["kernel"])
            assert sha(parent_kernel)==versioned["kernel"]==spec["parent_kernel"] and combined and cycles
            measurement_kernel=w/"postcompare/kernel-ack-v89a/starryos.elf"
            assert sha(measurement_kernel)==spec["kernel"]
            versioned=dict(versioned,parent_kernel=versioned["kernel"],kernel=spec["kernel"])""")
 compile(raw,str(dest),'exec');tmp=F/dest.name;once(tmp,raw)
 seedfile=Q/'pilot-drop-v2/joint/seal.json';seed=read(seedfile);ref=read(Q/'stream-pair-v120/joint/seal.json')
 assert seed['verified'] and seed['measurement_revision']=='pilot-drop-v2'
 assert ref['original_solver_sha256']==seed['original_solver_sha256']and ref['donor_sha256']==seed['donor_sha256']
 order=read(W/'matched-pilot-drop-order-v1.json')['runs'];rows=[]
 for n,name in enumerate(z['stages']['pilot-drop']['slots'],1):
  f=Q/'jobs'/(name+'.json');old=read(f);assert old==order[old['index']-1]
  assert old['seed_image']==seed['top_sha256'] and old['kernel']==seed['kernel'] and old['side']=='joint'
  assert old['group_round']==n and old['relay']==seed['pilot_drop']['relay']and old['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
  assert old['formal']and old['experiment']=='F2'and old['kind']=='pilotdrop'
  nm=name.replace('-opt12-cycles-','-v136c-opt12-cycles-')
  assert nm!=name and not (B/nm).exists()and not (Q/'jobs'/(nm+'.json')).exists()
  refs=old['source_sha256'].copy();assert all(sha(k)==v for k,v in refs.items())
  refs.update({str(f.resolve()):sha(f),str(dest.resolve()):sha(tmp),str(p.resolve()):sha(p)})
  rows.append(dict(old,kernel=z['kernel'],parent_kernel=seed['kernel'],directory=nm,reference_trial=name,source_sha256=refs,clock=str(dest.resolve()),clock_sha=sha(tmp),registered=(F/'created.txt').read_text(),ordinal=n,family='pilot-drop',solver_digest=seed['original_solver_sha256'],seed_seal=sha(seedfile)))
 once(F/'pilot-drop.json',json.dumps(dict(runs=rows,stage='pilot-drop',clocks={p.name:dict(template=sha(p),tmp=str(tmp),path=str(dest),digest=sha(tmp))}),ensure_ascii=False,indent=1))
 print('pilot-drop',len(rows),seed['top_sha256'][:13])
if __name__=='__main__':stage()