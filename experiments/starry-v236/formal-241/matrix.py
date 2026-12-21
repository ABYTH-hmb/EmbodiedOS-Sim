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

D=Path(__file__).resolve().parent
M=runpy.run_path(str(R/'relay142.py'))
K2='5541b1886edefa4faf0baaf437831e661e27640f7b9364f91bd050d1f39bab96'
ELF=W/'multicore-236/starryos-2.elf'
RES=dict(vcpu=2,mib=4096,acceleration='kvm',solver_wall_s=3)
def canonical(x):
 return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def exclusive(p,obj):
 with p.open('x')as f:json.dump(obj,f,ensure_ascii=False,indent=2)
def matrix():
 assert __debug__
 z=M['load']()
 refs=[a for a in read(W/'formal-matrix.json')['formal_cells']if a['group']=='Opt1+Opt2']
 assert len(refs)==len(z['cells'])==38 and len(z['roots'])==267
 slots=[];seen=set();cells=sorted(z['cells'],key=lambda a:a['index'])
 for i,c in enumerate(cells):
  assert c['index']==i and all(refs[i][k]==c[k] for k in ['experiment','case','target','unit','scenario','variant','load'])
  assert c['target']==len(refs[i]['trials'])
 priority=['stop-empty','stop-loaded','parallel','single-idle','chain-s4','chain-idle','fixed-s4','fixed-idle','pilot-drop','ambiguity','motion','vision','wrist','abilities-idle','abilities-s4']
 assert set(priority)==set(z['stages'])
 for stage in priority:
  item=z['stages'][stage]
  for n,source in enumerate(item['slots'],1):
   meta=z['roots'][source]
   assert meta['stage']==stage and meta['refs']
   for i,j,k in meta['refs']:
    assert i in item['indices'] and cells[i]['stage']==stage and (i,j)not in seen
    assert k.split('/')[0]==source
    t,=[v for v in refs[i]['trials']if v['group_round']==j and v['directory']==k and v['formal']]
    seen.add((i,j))
   slots.append(dict(stage=stage,n=n,id='%s-%03d'%(stage,n),control=source,refs=meta['refs']))
 assert len(seen)==705 and seen=={(i,j+1)for i,c in enumerate(cells)for j in range(c['target'])}
 assert len(slots)==len({a['control']for a in slots})==267
 return dict(group='Opt1+Opt2',cohort='dual236-formal',kernel=K2,resources=RES,source_plan=sha(R/'plan.json'),source_matrix=z['matrix'],cells=cells,slots=slots)
def generate():
 a=matrix()
 plan=D/'matrix.json'
 if not plan.exists():exclusive(plan,a)
 assert read(plan)==a
 rows=[dict(id=t['id'],stage=t['stage'],control=t['control'],case_index=i,case=a['cells'][i]['case'],load=a['cells'][i]['load'],round=j,source=k)for t in a['slots'] for i,j,k in t['refs']]
 savecsv(D/'正式判定映射.csv',rows)
 print(len(a['cells']),len(a['slots']),len(rows),canonical(a))
def parent_trial(t,q):
 child=B/q['directory']
 grouped=t['stage']=='ambiguity' or (t['stage']=='abilities-s4' and t['n']<=4)
 if not grouped:
  assert 'parent' not in q
  return child,True
 f4=t['stage']=='ambiguity'
 version='v216a' if f4 else 'v217a'
 assert child.name==t['control'].replace('-opt12-','-'+version+'-opt12-')
 root=B/q['parent']
 assert root.name==q['parent'] and root.name.startswith('D2-qual-s4-' if f4 else 'D2-formal-s4-')
 order=W/('serial-'+version+('-f4-order.json' if f4 else '-block-order.json'))
 spec,=[x for x in read(order)['runs']if x['directory']==child.name]
 assert spec['parent']==root.name and spec['formal'] is True and spec['group']=='Opt1+Opt2'
 required=[order,root/'formal-start.json',root/'qemu-identity.json',root/'exp_a/scene-release.json',root/'exp_a/measured-vcpus.json',root/'exp_a/boot-evidence.json',root/'priority-verdict.json']
 begin=read(root/'formal-start.json');boot=read(required[-2]);measured=read(required[-3]);actual=read(required[2])
 assert begin['load']=='S4'and begin['gate']=='kernel'and begin['delay_ms']==0
 assert boot['guest_cpu']==2 and boot['guest_pid']==begin['guest_pid']==measured['pid']==actual['pid']
 assert all(measured[k]==actual[k]for k in ('launch_flags','vcpu_handles','seed_drive','boot_id','kvm_device_open','kvm_vm_open'))
 assert read(required[-1])['released']and read(required[-1])['returncode']==0
 if f4:
  terminal=child/'f4-formal-terminal.json';ledger=root/'f4-ledger.json';registration=child/'registration.json'
  row=read(terminal)
  assert row in read(ledger)['formal_cells'][0]['trials'] and spec==read(registration)
  assert all(row[k]==v for k,v in spec.items())
  assert row['formal'] is True and row['submitted'] and row['kernel']==K2 and row['resources']==RES
  assert row['scene']==begin['scene']and row['group_round']==t['n']
  assert q['results']==[[35,t['n'],row['passed']]]
  if row['passed']:
   assert list(row['conditions'])==spec['order'] and set(spec['order'])=={'invalid','ambiguous'}
   for name in spec['order']:
    f=child/name/'result.json';a=read(f)
    assert a['scene']==row['scene'] and a['generation']==row['generation'] and a['passed'] and a['submitted'] and not a['host_commands']
    required.extend([f,child/name/'trajectory.jsonl',child/name/'submission.json'])
  required.extend([terminal,ledger,registration])
 else:
  assert spec==read(child/'registered.json') and begin['ability']==spec['ability'] and spec['calls']==len(q['results'])==30
  required.append(child/'registered.json')
 assert all(q['evidence'][str(p)]==sha(p)for p in required)
 return root,not f4
def reviewed(a,t,q,seal):
 assert q['seal']==seal and q['slot']==t['id'] and q['kernel']==K2 and q['resources']==RES
 assert q['formal'] is True and q['released'] is True and q['verified'] is True
 assert t['control']!=q['directory'] and Path(q['directory']).name==q['directory']
 if t['stage']=='chain-s4':
  order=W/'postcompare-chain-v209a.json'
  row=read(order)['runs'][t['n']-1]
  assert row['formal'] and row['supplementary']=='dual236-formal-v209a' and row['baseline']==t['control']
  assert row['directory']==q['directory']=='D2-postcompare-chain-s4-v209a-opt12-cycles-r%d'%t['n']
  assert row['kernel']==K2 and q['evidence'][str(order)]==sha(order)
 else:assert q['directory'].startswith('D2-formal-')
 assert [v[:2]for v in q['results']]==[ref[:2]for ref in t['refs']]
 assert all(len(v)==3 and type(v[2])is bool for v in q['results'])
 assert q['evidence'] and all(sha(k)==v for k,v in q['evidence'].items())
 path,parent_formal=parent_trial(t,q);start=read(path/'formal-start.json')
 assert start['kernel']==K2 and start['resources']==RES and start['formal'] is parent_formal
 hw=read(path/'qemu-identity.json')
 assert hw['launch_flags']['-smp']=='2' and hw['vcpu_handles']==['0','1'] and hw['kvm_device_open'] and hw['kvm_vm_open']
 rel=read(path/'exp_a/scene-release.json')
 assert rel['guest_released'] and rel['scene_released']
def totals(a,accepted):
 counts=[[0,0]for c in a['cells']];dirs=set();valid=set()
 for slot in a['slots']:
  if slot['id'] not in accepted:continue
  r=accepted[slot['id']]
  assert r['directory'] not in dirs and slot['id'] not in valid
  dirs.add(r['directory']);valid.add(slot['id'])
  for i,j,ok in r['results']:counts[i][int(ok)]+=1
 assert valid==set(accepted)
 cells=[dict(c,passed=p,failed=f,missing=c['target']-f-p)for c,(f,p)in zip(a['cells'],counts)]
 assert all(c['missing']>=0 for c in cells)
 passed=sum(p for f,p in counts);failed=sum(f for f,p in counts)
 return dict(directories=len(dirs),reviewed=passed+failed,passed=passed,failed=failed,remaining=705-passed-failed,cells=cells)
def coverage(a,seal):
 valid={}
 d=D/'accepted'
 for t in a['slots']:
  p=d/(t['id']+'.json')
  if p.exists():
   q=read(p);reviewed(a,t,q,seal);valid[t['id']]=q
 assert len(valid)==len(list(d.glob('*.json')))
 return totals(a,valid),valid
def test():
 a=matrix();assert totals(a,{})['remaining']==705
 # Boundary tests use only in-memory slot indices. No results are persisted.
 mixed={t['id']:dict(directory=t['id'],results=[[i,j,j%2==0]for i,j,k in t['refs']])for t in a['slots']}
 b=totals(a,mixed);assert b['remaining']==0 and b['reviewed']==705 and b['directories']==267
 assert b['passed']==sum(c['target']//2 for c in a['cells'])
 assert read(D/'matrix.json')==a
 print('indices, grouped folders and denominators verified')
if __name__=='__main__':
 assert sys.argv[1:]==['--prepare'];generate();test()
