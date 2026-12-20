from pathlib import Path
import runpy,json,re,os
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';S=Path('scripts/bench');R=P/'serial-v135';Q=W/'ce-validation';F=R/'typed'
m=runpy.run_path(str(R/'relay.py'));z=m['load']();read=m['read'];sha=m['sha'];once=runpy.run_path(str(R/'stage_pairs.py'))['once']
def derive(p):
 txt=p.read_text()
 def change(a,b):
  nonlocal txt
  assert txt.count(a)==1,(p.name,a[:70],txt.count(a));txt=txt.replace(a,b)
 change("tag='D2-'+trial_name;", """assert measurement=='motion' and combined and cycles and '-opt12-cycles-' in trial_name
trial_name=trial_name.replace('-opt12-cycles-','-v136a-opt12-cycles-')
tag='D2-'+trial_name;""")
 order,=[line for line in txt.splitlines()if 'assert spec' in line and 'read(w/"matched-' in line and 'order.json' in line and 'runs'in line and 'matches' not in line]
 oldname=re.search(r'read\(w/"(matched-.*?order.json)"\)',order)[1]
 old=order.replace('assert spec in read','assert original in read').replace('assert spec==read','assert original==read').replace('and spec==read','and original==read')
 assert 'original'in old
 change(order,"""        assert spec["group_round"]==n and spec["formal"]
        reg=w/"postcompare/serial-v135/typed"/(spec["family"]+".json")
        state=read(w/"postcompare/state.json")
        assert state["current_trial"]==tag and state["serial136"]["phase"]=="running"
        assert state["serial136"]["owner"]==inherited_slot()
        assert sha(reg)==state["serial136"]["order_sha"] and read(reg)["runs"][spec["ordinal"]-1]==spec
        original=read(w/"ce-validation/jobs"/(spec["reference_trial"]+".json"))
        assert original["directory"]==spec["reference_trial"] and original["kernel"]==spec["control_kernel"]==pair["kernel"]
        assert all(original[k]==spec[k] for k in original.keys()-{"registered","directory","kernel","source_sha256","clock"})
        assert all(sha(Path(k))==v for k,v in spec["source_sha256"].items())
        assert sha(Path(__file__))==spec["clock_sha"] and Path(__file__).resolve()==Path(spec["clock"])
"""+old)
 change('        assert versioned["verified"] and versioned["kernel"]==spec["kernel"] and versioned["donor_trial"]==source.name',
 """        assert versioned["verified"] and versioned["kernel"]==spec["control_kernel"] and versioned["donor_trial"]==source.name
        assert versioned["top_sha256"]==spec["seed_image"] and versioned["original_solver_sha256"]==spec["solver_digest"]
        assert sha(w/"ce-validation"/spec["revision"]/"joint/seal.json")==spec["seed_seal"]
        measurement_kernel=w/"postcompare/kernel-ack-v89a/starryos.elf"
        assert sha(measurement_kernel)==spec["kernel"]==state["core132a"]["kernel"]
        assert state["core132a"]["phase"]=="complete_reviewed" and spec["revision"] in ("vision-poll-v1","wrist-v1","nav-v5")""")
 change('        storage=versioned\n    if full_s4 or hold_idle',"""        storage=dict(versioned,control_kernel=versioned["kernel"],kernel=spec["kernel"],role=spec["family"])
    if full_s4 or hold_idle""")
 compile(txt,str(p),'exec')
 return txt,oldname
def stage():
 assert __debug__
 os.umask(0o077);assert m['alive'](*z['prior'])
 if not (F/'created.txt').exists():once(F/'created.txt',m['now']())
 stamp=(F/'created.txt').read_text();cohort=read(Q/'stream-pair-v120/joint/seal.json')
 assert cohort['top_sha256']==z['image']
 for stage in ('motion','vision','wrist'):
  clocks={};reg=[];refs={}
  for n,slot in enumerate(z['stages'][stage]['slots'],1):
   src=Q/'jobs'/(slot+'.json');row=read(src);idx,j,orig=z['roots'][slot]['refs'][0]
   assert row['formal'] and row['directory']==slot==orig and row['group_round']==j
   assert row['group']=='Opt1+Opt2'and row['kind']==stage and row['side']=='joint'
   assert (row['solver_seconds'],row['vcpu'],row['mib'],row['batch_size'])==(3,1,4096,24)
   assert row.get('attempt',1)==1
   p={'motion':W/'formal_motion_clock_v1.py','wrist':W/'formal_wrist_clock_v1.py'}.get(stage,Path(row.get('clock','')));p=W/p.name
   target=W/('serial_v136a_'+p.name)
   if p.name not in clocks:
    data,name=derive(p);tmp=F/target.name;once(tmp,data)
    assert not target.exists()
    clocks[p.name]=dict(template=sha(p),tmp=str(tmp),spec=name,path=str(target),digest=sha(tmp))
   item=clocks[p.name];order=W/item['spec']
   if order not in refs:refs[order]=read(order)['runs']
   assert row==refs[order][row['index']-1]
   f=Q/row['revision']/'joint/seal.json';seed=read(f)
   assert seed['kernel']==row['kernel'] and seed['top_sha256']==row['seed_image'] and seed['navigation']and seed['verified']
   assert seed['original_solver_sha256']==cohort['original_solver_sha256'] and seed['donor_sha256']==cohort['donor_sha256']
   nm=slot.replace('-opt12-cycles-','-v136a-opt12-cycles-')
   assert nm!=slot and not (B/nm).exists()and not (Q/'jobs'/(nm+'.json')).exists()
   assert all(sha(k)==v for k,v in row['source_sha256'].items())
   ref=row['source_sha256'].copy();ref.update({str(src.resolve()):sha(src),str(target.resolve()):item['digest'],str(p.resolve()):sha(p)})
   reg.append(dict(row,registered=stamp,kernel=z['kernel'],control_kernel=row['kernel'],reference_trial=slot,seed_seal=sha(f),solver_digest=seed['original_solver_sha256'],ordinal=n,directory=nm,family=stage,clock=str(target.resolve()),clock_sha=item['digest'],source_sha256=ref))
  once(F/(stage+'.json'),json.dumps(dict(stage=stage,runs=reg,clocks=clocks,registered=stamp),ensure_ascii=False,indent=1))
  print(stage,len(reg),len(clocks),reg[0]['seed_image'][:16])
if __name__=='__main__':stage()