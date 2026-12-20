"""Single-use full-load natural language pair. No runtime changes to prior groups."""
import json,os,time,runpy,sys,contextlib,subprocess,traceback,hashlib,statistics
from pathlib import Path
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135'
F=R/'pairs146a';D=P/'chain-v146a';A=W/'postcompare-chain-v146a.json'
m=runpy.run_path(str(R/'relay.py'));z=m['load']()
read=m['read'];sha=m['sha'];put=m['put'];now=m['now']
def validate():
 spec=read(R/'ready/chain-s4.json')
 assert spec['plan']==sha(R/'plan.json') and spec['stage']=='chain-s4' and str(R/'pair149.py')==spec['runner']
 assert all(sha(k)==v for k,v in spec['files'].items())
 inv=read(F/'inventory.json');assert all(sha(k)==v for k,v in inv['files'].items())
 st=read(P/'state.json');a=st['core132a']
 assert a['seed']==z['image'] and a['kernel']==z['kernel'] and a['order_sha256']==z['order']
 assert sha(a['order'])==a['order_sha256']
 src=read(F/'order.json');assert len(src['runs'])==5 and src['formal']
 for i,r in enumerate(src['runs'],1):
  assert r['pair']==i and r['baseline']==z['stages']['chain-s4']['slots'][i-1] and r['seed_image']==z['image'] and r['kernel']==z['kernel']
  assert r['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3) and r['load']=='S4' and r['boxes']==2
 return spec,inv
def locked(g):
 u=runpy.run_path(str(P/'parallel-runner-v98.py'));u['lease98'](g)
 assert not u['st']['current_trial']
 v=runpy.run_path(str(m['L']/'one.py'))
 for p in (m['J']/'owner.lock',m['E']/'owner.lock',m['E']/'pipeline.lock',m['L']/'owner.lock'):v['locked'](g,p)
 st=u['st'];assert st==read(P/'state.json')
 for k,h in read(R/'prior.json').items():assert hashlib.sha256(json.dumps(st[k]['records'],sort_keys=True).encode()).hexdigest()==h
 assert all(sha(k)==v for k,v in st['core132a']['sealed'].items())
 return u,st
def start(n):
 with contextlib.ExitStack()as g:
  u,st=locked(g);spec,inv=validate()
  if 'chain135a' not in st:
   assert n==1 and not D.exists() and not A.exists() and not any(Path(p).exists()for p in inv['install'])
   D.mkdir(mode=0o700);(D/'validation.lock').touch(mode=0o600)
   seals={}
   for k,p in inv['install'].items():
    with Path(k).open('xb')as h:h.write(Path(p).read_bytes())
    if k.endswith('.sh'):os.chmod(k,0o700)
    seals[k]=sha(k);assert seals[k]==inv['files'][p]
   for k in (A,D/'registration.json'):u['write_once'](k,(F/'order.json').read_text())
   assert sha(A)==sha(D/'registration.json')==sha(F/'order.json')
   row=read(A)['runs'][0]
   st['chain135a']=dict(tag='v146a',phase='ready',seed=z['image'],kernel=z['kernel'],parent=row['image_parent'],hardware=row['hardware_parent'],sealed=seals,order=str(A),order_sha=sha(A),records=[],running=None)
   st.update(updated=now(),status='chain135a_ready')
   u['atomic'](P/'state.json',st)
  q=st['chain135a'];assert q['phase']in ('ready','reviewed') and len(q['records'])==n-1 and not q['running']
  assert sha(A)==sha(F/'order.json')==sha(D/'registration.json')==q['order_sha']
  for r in q['records']:
   assert (r['passed'] or (n>=4 and r['pair']==3 and r.get('review_authorized_next') and r['review_sha']=='4cc1b89b51ad14b430edc06f30462bba6bc3dfd34a03e941ba5cdfba98c3b867') or (n>=3 and r['pair']==2 and r.get('review_authorized_next') and r['review_sha']=='18e38ae5964cc375971bcda09a361c6010ba9e168f9119ac3430a8e8aa452a51') or (n>=2 and r['pair']==1 and r.get('review_authorized_next') and r['review_sha']=='bb66e9ea5ecedb614b29867369535a3a6cb376c2e5585233fbd3d1274e4b8e60')) and sha(B/r['directory']/'v146a-reviewed.json')==r['review_sha']
  t=B/read(A)['runs'][n-1]['directory'];assert not t.exists()
  return t
def summary(records):
 assert records[0]['passed']==False and len({x for r in records for x in r['executions']})==sum(len(r['executions']) for r in records)
 path=Path('docs/StarryOS_满载自然语言双箱复验_v146a.md')
 k=sum(int(r['passed']) for r in records)
 lines=['# 满载自然语言连续双箱复验 v146a','',f'正式已测 {len(records)}/5 对，整对通过 {k}/{len(records)}。前三对保留为失败，余下各对按原登记顺序续测。','',
 '首对第一箱原四步检查通过，附加抬升审计发现过期拒绝后重试。第二箱携物导航两次规划未获内核准入，工作流改计划后放置完成。首对记录两个工作流结束、原口径物理通过一箱、原顺序连续完成六步。第二箱缺失独立满载审核文件，整对未通过。','',
 '第 2 对第二箱在抓取中停止，仍双侧接触，未到达落点，原场景与客机均已释放。第 3 对第二箱闭夹门控过期，最终单侧接触，箱体留在原处，场景和客机完全退役。下表列出全部已测箱，含失败及重规划后的实际落点。整箱耗时从输入开始，执行编号包括失败和恢复。','',
 '|对|箱|原箱判定|整箱秒|误差毫米|抬升毫米|控制周期|视觉次数|执行编号|',
 '|---:|---:|---|---:|---:|---:|---:|---:|---|']
 for r in records:
  for j,b in enumerate(r['boxes'],1):
   mark='通过' if r['passed'] else ('通过，附加审计未过' if j==1 else '失败后重规划')
   if r['pair']==2:mark='通过' if j==1 else '持物停止'
   if r['pair']==3:mark='通过' if j==1 else '单侧接触停止'
   lines.append('|%d|%d|%s|%.3f|%s|%.3f|%d|%d|%s|'%(r['pair'],j,mark,b['elapsed_s'],('%.3f'%b['final_xy_mm'] if b['final_xy_mm'] is not None else '缺测'),b['max_lift_m']*1000,b['counts']['periods'],b['counts']['vision'],'、'.join(b['execution_ids'])))
 lines+=['','[首对失败与复核](StarryOS_满载双箱规划准入复核_v147.md)','']
 tmp=path.with_suffix('.tmp147')
 with tmp.open('x') as f:f.write('\n'.join(lines))
 os.replace(tmp,path)
 return path
def finish(t,ticket):
 n=ticket['n']
 with contextlib.ExitStack()as g:
  u,st=locked(g);validate();a=st['chain135a']
  assert a['phase']=='audit_pending' and not a['running'] and a['last']['directory']==t.name and a['last']['released']
  assert len(a['records'])==n-1 and sha(A)==a['order_sha']
  assert all(sha(k)==v for k,v in a['sealed'].items())
  rev=runpy.run_path(str(D/'audit_pair.py'));extra=runpy.run_path(str(R/'proofs.py'))
  power=runpy.run_path(str(m['J']/'register.py'))['power110'](t)
  put(D/(t.name+'.power.json'),power)
  proof=rev['audit_pair93'](t,power);put(D/(t.name+'.precheck.json'),proof)
  ids=extra['checked'](t,proof)
  assert not set(ids).intersection(i for r in a['records']for i in r['executions'])
  proof['frames']=extra['frameproof'](t)
  assert all(sha(p)==v for p,v in proof['sha256'].items())
  path=t/'v146a-reviewed.json';put(path,proof)
  boxes=[{k:b['details'][k]for k in ('elapsed_s','final_xy_mm','execution_ids','counts','max_lift_m','held_s','settled_s','model_calls')} for b in proof['boxes']]
  rec=dict(directory=t.name,passed=True,pair=n,boxes=boxes,executions=ids,review_sha=sha(path),result=sha(t/'design-s4-chain.json'),wall=proof['clock']['wall'],physical=2,prefix=8,strict=2,timely=sum(x['elapsed_s']<=600 for x in boxes))
  a['records'].append(rec);p=summary(a['records'])
  a.update(phase='complete_reviewed' if n==5 else 'reviewed',report=str(p),report_sha=sha(p),released=True)
  st.update(updated=now(),status='chain135a_'+a['phase']);u['atomic'](P/'state.json',st)
  receipt=dict(stage='chain-s4',n=n,dispatch=ticket['id'],slot=ticket['slot'],kernel=z['kernel'],seed=z['image'],released=True,verified=True,directory=t.name,proof=path.name,digest=sha(path),results=[[25,n,True]],continue_safe=True)
  put(R/'accepted'/('chain-s4-%03d.json'%n),receipt)
def run(path):
 assert __debug__ and path.parent==R/'pending'
 ticket=read(path);n=ticket['n'];assert 1<=n<=5 and ticket['stage']=='chain-s4' and ticket['slot']==z['stages']['chain-s4']['slots'][n-1]
 assert ticket['spec']==sha(R/'ready/chain-s4.json') and ticket['id']==path.stem
 owner=read(R/'owner.json')
 assert os.getppid()==owner['pid'] and m['alive'](owner['pid'],owner['ticks'])
 assert m['tickets'](z).get(ticket['slot']) is None
 t=start(n)
 runpy.run_path(str(R/'observer146.py'))['run_with_observer'](t,[sys.executable,'-Bu',str(R/'run149.py'),str(n)])
 finish(t,ticket)
if __name__=='__main__':
 os.umask(0o077)
 try:run(Path(sys.argv[1]))
 except BaseException as e:
  put(R/'dispatch'/('error-'+str(time.time_ns())+'.json'),dict(error=type(e).__name__,frames=[(Path(x.filename).name,x.lineno)for x in traceback.extract_tb(e.__traceback__)]));sys.exit(2)