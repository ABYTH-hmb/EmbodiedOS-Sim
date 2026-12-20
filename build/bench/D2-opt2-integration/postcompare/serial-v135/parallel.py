"""Run the task-specific no-motion D disk with the approved common kernel and audit all 180 requests."""
from pathlib import Path
import os,sys,json,contextlib,subprocess,time,traceback,runpy
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135'
base=runpy.run_path(str(R/'pair.py'));m=base['m'];z=m['load']();read=m['read'];sha=m['sha'];put=m['put']
engine=P/'parallel-runner-v106a.py';seed_file=W/'ce-validation/parallel-v106a/joint/seal.json'
reviews=[P/'parallel-review-v103d.py',P/'parallel-review-formal-v98.py']
def loadreview(formal):
 p=reviews[int(formal)];data=p.read_text()
 # Preserve historical continuation notes. Only change the filename date and the scheduler handoff.
 assert data.count("  handoff=V/'continue.md'")==1
 data=data[:data.index("  subprocess.run([sys.executable,'-B',str(V/'report.py')],check=True)")]+"  atomic(pc/'state.json',st)\n"
 data=data.replace("_{tag}_20261218.csv","_{tag}_"+m['now']()[:10].replace('-','')+".csv")
 scope=dict(__name__='dedicated_review',__file__=str(p))
 exec(compile(data,str(p),'exec'),scope)
 return scope
def config():
 u=runpy.run_path(str(engine));a=read(seed_file);b=read(W/'ce-validation/stream-pair-v120/joint/seal.json')
 assert a['kernel']==u['template98']('v135q',False)['kernel']and a['navigation']and a['parallel_tag']=='v106a'
 assert a['original_solver_sha256']==b['original_solver_sha256'] and a['donor_sha256']==b['donor_sha256']
 assert u['kernel98']()==z['kernel'] and b['top_sha256']==z['image']
 prior=next(t for t in u['st']['parallel98']['history']if t['tag']=='v106f')
 assert prior['kernel']==z['kernel'] and prior['seed']==a['top_sha256'] and sha(prior['summary'])==prior['summary_sha']
 assert u['template98']('v135f',True)['directory']==z['stages']['parallel']['slots'][0]
 return u,a
def inspect(entry,formal):
 assert entry['formal']==formal and entry['qualified'] and entry['n']==(30 if formal else 8)
 assert entry['seed']==read(seed_file)['top_sha256'] and entry['kernel']==z['kernel']
 assert all(sha(entry[k])==entry[k+'_sha'] for k in ('summary','report','csv'))
 t=B/entry['directory'];p=Path(entry['summary']);assert p.parent==t and sha(t/'priority-verdict.json')==entry['verdict']
 assert read(t/'priority-verdict.json')['released']and read(t/'exp_a/scene-release.json')['scene_released']and read(t/'exp_a/scene-release.json')['guest_released']
 assert read(t/'seed-storage.json')['top_sha256']==entry['seed'] and read(t/'kernel-transition.json')['observed']==entry['kernel']
 q=read(p);results=[]
 for mode,ix in (('idle',14),('s4',30)):
  l=q['loads'][mode];assert len(l['rounds'])==l['n']==entry['n']
  ids=set()
  for i,r in enumerate(l['rounds'],1):
   assert r['index']==i and len(r['requests'])==3
   assert all(x['ok']and x['business_status']=='succeeded'for x in r['requests'])
   assert r['hit']==sum(not x['deadline_miss']for x in r['requests'])
   ids.update(x['invocation'] for x in r['requests']);results.append([ix,i,r['hit']==3])
  assert len(ids)==3*entry['n'] and l['good']==entry[mode]
 return results
def once(tag,formal):
 u,a=config()
 assert not (P/('parallel-'+tag)).exists() and not u['st']['current_trial']
 desc='Exp-D 独立复验，使用并发专用 v106a 盘 '+a['top_sha256'][:16]+' 和联合组统一内核 '+z['kernel'][:16]+'。专用盘与搬运盘不同。原三路请求期限依次为 1000、1000、500 毫秒。'
 u['register98'](tag,formal,seed_file,desc)
 runpy.run_path(str(engine))['launch98'](tag)
 v=read(P/'state.json')['parallel98'];assert v['tag']==tag and v['phase']=='audit_pending'and v['last']['released']and v['last']['passed']
 rev=loadreview(formal);rev['make98'](tag,'使用独立并发试次，超时如实计失败。','由 serial-v135 接续。')
 h=read(P/'state.json')['parallel98'];assert h['phase']=='reviewed' and h['history'][-1]['tag']==tag
 e=h['history'][-1];ver=inspect(e,formal)
 put(R/'dispatch'/(tag+'-receipt.json'),dict(archive=e,results=ver,formal=formal))
 return e,ver
def run(path):
 assert __debug__ and path.parent==R/'pending'
 ticket=read(path);assert ticket['stage']=='parallel' and ticket['slot']==z['stages']['parallel']['slots'][0] and ticket['n']==1
 assert ticket['spec']==sha(R/'ready/parallel.json') and ticket['id']==path.stem
 owner=read(R/'owner.json')
 assert os.getppid()==owner['pid'] and m['alive'](owner['pid'],owner['ticks'])
 assert all(sha(k)==v for k,v in read(R/'ready/parallel.json')['files'].items())
 with contextlib.ExitStack()as g:base['locked'](g)
 q,seen=once('v135q',False)
 assert len(seen)==16 and q['qualified']
 e,v=once('v135f',True)
 assert len(v)==60 and e['seed']==q['seed']and e['kernel']==q['kernel']
 results=read(e['summary'])['loads']
 lines=['# 并发独立复验与五组对照','','本项沿用并发专用系统盘，和搬运共用内核及原版求解器。独立记录，不作为搬运盘上同一镜像的证据。',f"实际盘为 \`{e['seed']}\`，实际内核为 \`{e['kernel']}\`。资格阶段与正式阶段均核对无运动、作业归还、调度和同帧定位。",'','|负载|三路全部按期轮数|按期请求数|超时请求数|','|---|---:|---:|---:|']
 for k,h in results.items():lines.append('|%s|%s/30|%s/90|%s|'%(k,h['good'],h['hits'],90-h['hits']))
 lines+=['',f"[34 项五组对照与差值]({Path(e['csv']).name})。规划、定位和状态查询期限分别为 1000、1000、500 毫秒。超期请求保留在原始分母，不重抽。"]
 with Path('docs/StarryOS_并发独立复验_v135f.md').open('x')as f:f.write('\n'.join(lines)+'\n')
 # seed is the registration cohort anchor. actual_image and the audited raw summary identify the specialized D image.
 receipt=dict(stage='parallel',n=1,dispatch=ticket['id'],slot=ticket['slot'],kernel=e['kernel'],seed=z['image'],seed_role='carry_reference_only',actual_image=e['seed'],image_seal=str(seed_file),image_seal_sha=sha(seed_file),released=True,verified=True,directory=e['directory'],proof=Path(e['summary']).name,digest=e['summary_sha'],results=v,continue_safe=True)
 put(R/'accepted/parallel-001.json',receipt)
if __name__=='__main__':
 os.umask(0o077)
 try:run(Path(sys.argv[1]))
 except BaseException as e:
  put(R/'dispatch'/('error-'+str(time.time_ns())+'.json'),dict(error=type(e).__name__,frames=[(Path(x.filename).name,x.lineno)for x in traceback.extract_tb(e.__traceback__)]));sys.exit(2)