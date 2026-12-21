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

import io
D=C/'formal-241';m=read(C/'已锁版.json');keyset=['Linux','Fair','Opt1','Opt2','Opt1+Opt2'];series=[318,319,320,321,418]
def once(p,value):
 if p.exists():assert p.read_text()==value
 else:
  with p.open('x')as h:h.write(value)
def table(p,rows):
 b=io.StringIO();w=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator=chr(10));w.writeheader();w.writerows(rows)
 once(p,chr(0xfeff)+b.getvalue())
def metrics(z):
 amb=[e['ambiguous']for e in z];invalid=[e['invalid']for e in z if e.get('invalid',{}).get('submitted')]
 vals=[x['elapsed_s']for x in amb if x['passed']]
 return [(100*sum(x['passed']for x in amb)/len(amb),len(amb)),(100*sum(not x['host_commands']for x in amb)/len(amb),len(amb)),(statistics.median(vals),len(vals)),(max(vals),len(vals)),(100*sum(x['passed']for x in invalid)/len(invalid),len(invalid))]
def main():
 evidence=[];rounds=[];parents={};convs=set()
 for i,f in enumerate(sorted((D/'accepted').glob('ambiguity-*.json')),1):
  q=read(f);t=B/q['directory'];root=B/q['parent'];z=read(t/'f4-formal-terminal.json');proof=read(t/'v216a-reviewed.json');check=proof['rows'][0]
  assert q['results']==[[35,i,True]]and q['formal']and q['verified']and q['released'] and q['kernel']==m['kernel']==proof['kernel']==z['kernel'] and z['resources']==m['resources']==q['resources']
  assert z['formal'] and z['group_round']==i and z['submitted']and z['passed']and proof['passed']and check['ordinal']==i and check['passed']and check['submitted']
  assert proof['parent']==q['parent']==z['parent'] and set(z['conditions'])==set(z['order'])=={'ambiguous','invalid'}
  if q['parent']not in parents:
   release=read(root/'exp_a/scene-release.json');live=read(root/'exp_a/measured-vcpus.json');hw=read(root/'qemu-identity.json');ver=read(root/'priority-verdict.json');start=read(root/'formal-start.json')
   assert start['kernel']==m['kernel'] and start['resources']==m['resources']and hw['vcpu_handles']==live['vcpu_handles']==['0','1']and hw['kvm_vm_open']and hw['kvm_device_open']
   assert ver['released']and ver['returncode']==0 and release['guest_released']and release['scene_released']
   parents[q['parent']]=dict(started=ver['started'],ended=ver['ended'],guest_pid=live['pid'],generations=[])
  gens=parents[q['parent']]['generations'];assert z['generation']not in gens;gens.append(z['generation'])
  item=dict(round=i,passed=z['passed'],directory=q['directory'],parent=q['parent'],generation=z['generation'],order=z['order'],started=z['started'],ended=z['ended'],receipt_sha=sha(f))
  rounds.append(z['conditions'])
  for kind in z['order']:
   path=t/kind;record=read(path/'result.json');summ=z['conditions'][kind]
   assert record['passed']and record['submitted']and record['formal']and summ['passed']and summ['submitted']and not record['host_commands']and not summ['host_commands']
   for leaf in ['result.json','trajectory.jsonl','submission.json','executions-before.json','executions-after.json']:
    pp=path/leaf
    assert pp.stat().st_size<5000000 and q['evidence'][str(pp)]==sha(pp)
   prev=read(path/'executions-before.json');after=read(path/'executions-after.json');assert prev==after
   obs=[json.loads(l)for l in(path/'trajectory.jsonl').read_text().splitlines()]
   assert len(obs)==record['samples']and len(obs)>2 and all(v['instance_id']==z['scene']and v['generation']==z['generation']and v['tote_observed']and v['joints']for v in obs)
   assert all(b['t_ns']>=a['t_ns']for a,b in zip(obs,obs[1:]))
   initial=obs[0];peak=lambda k:max(math.dist(v[k],initial[k])*1000 for v in obs)
   jdelta=max(abs(v['joints'][k]-value)for k,value in initial['joints'].items()for v in obs)
   x=dict(trajectory_samples=len(obs),base_mm=peak('base_pos'),tote_mm=peak('tote_pos'),max_joint_delta=jdelta,before=len(prev),after=len(after),host_commands=0)
   if kind=='ambiguous':
    assert record['outcome']=='interaction'and record['trace_aligned']and record['clarification_questions']and not record['new_robot_execution_ids']
    calls=sum(j['calls']for j in record['metering']if j['endpoint']=='deepseek-flash'and j['tokens']>0)
    assert calls==check['calls']==summ['calls'] and calls>0 and record['elapsed_s']==summ['elapsed_s'] and record['conversation_id']not in convs
    convs.add(record['conversation_id'])
    x.update(calls=calls,questions=len(record['clarification_questions']),elapsed_s=record['elapsed_s'])
   else:
    validation=record['validation'];assert validation['typed_field_rejection']and validation['http']==422 and not record['new_execution_ids']
    x.update(http=validation['http'],reason=validation['error_code'],elapsed_s=record['request_elapsed_s'])
   item[kind]=x
  evidence.append(item)
 n=len(evidence);assert 0<n<=10
 prior=next(x['trials']for x in read(W/'formal-matrix.json')['formal_cells']if x['group']=='Opt1+Opt2'and x['case']=='F4 含糊指令')
 hrows=[x for x in csvr(Doc/'Opt1+Opt2_五组完整差距表.csv')if int(x['行号'])in series];assert [int(x['行号'])for x in hrows]==series
 old=metrics([x['conditions']for x in prior]);new=metrics(rounds);comp=[]
 for h,(oldval,oldn),(val,samples)in zip(hrows,old,new):
  assert abs(oldval-float(h['Opt1+Opt2']))<1e-7 and int(h['Opt1+Opt2 样本数'])==oldn
  row={k:h[k]for k in ['行号','指标','单位','方向']+keyset}
  sign=1 if row['方向']=='高优'else -1;diff=val*sign-max(sign*float(row[k])for k in keyset[1:]if row[k])
  row.update({'双核v236':val,'双核样本数':samples,'历史联合样本数':oldn,'相对原联合差值':val-oldval,'对四组已有记录最佳':'未收齐'if n<10 else '持平'if abs(diff)<1e-9 else '领先'if diff>0 else '落后'})
  comp.append(row)
 stem=f'语义澄清正式-{n}轮'
 once(D/(stem+'逐项核验.json'),json.dumps(dict(kernel=m['kernel'],resources=m['resources'],rows=evidence,parents=parents),ensure_ascii=False,indent=2))
 table(D/(stem+'五组对照.csv'),comp)
 print(stem,len(parents),new,'calls',sum(x['ambiguous']['calls']for x in evidence),'traces',sum(x[k]['trajectory_samples']for x in evidence for k in ('ambiguous','invalid')),'max',[(k,max(x[g][k]for x in evidence for g in ('ambiguous','invalid')))for k in ['base_mm','tote_mm','max_joint_delta']])
if __name__=='__main__':main()