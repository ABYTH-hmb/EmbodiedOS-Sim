from pathlib import Path
import sys,runpy,contextlib,fcntl,shutil
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from s4_failure_coverage import *
def review(n,expected,ids,hashes,msg):
 assert __debug__ and sha(D/'resume_s4_reviewed.py')=='44cdd595022624cb13deef2df98cbb3dff3a0055ff5320be7659c247690a28b5'
 ctl=runpy.run_path(str(D/'resume_s4_reviewed.py'))
 with (R/'owner.lock').open('a')as lock,contextlib.ExitStack()as scope:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  u,state=runpy.run_path(str(R/'pair.py'))['locked'](scope)
  ctl['guard']();assert not list(u['fm'].qemu_pids())and not state['current_trial']and not (Q/'priority.active').exists()
  sid='abilities-s4-%03d'%n;status=P/'state.json';ledger=state['blocks217'];h=D/('reconcile-'+sid);doc=h/'offline.json';rv=D/'failure-review.json';q=read(D/'accepted'/(sid+'.json'));f=read(C/'正式状态.json')
  assert [canonical(q),sha(status),sha(doc),sha(rv)]==hashes and f['phase']=='failure_retained'and f['slot']==sid
  owner=read(R/'owner.json');assert not any(M['alive'](x['pid'],x['ticks'])for x in [owner,dict(pid=f['owner'],ticks=f['ticks'])])and not M['alive'](*M['load']()['prior'])
  assert ledger['phase']=='failed_retained' and not ledger['running']and len(ledger['records'])==n and ledger['records'][-1]['results']==q['results']
  assert sha(B/q['directory']/'v217a-reviewed.json')==ledger['records'][-1]['digest']and ledger['parents'][q['parent']]==sha(B/q['parent']/'parent-v217a.json')
  detail=read(doc);fails=[x for x in detail['calls']if not x['passed']]
  assert expected==[x['ordinal']for x in fails]and [x['invocation']for x in fails]==ids
  assert all(r['buffer_inside']==0 and r['buffer_stable']and r['buffer_bracketed']and all(r[k+'_inside']>0 for k in ('browser','cpu','planning'))for r in fails)
  assert all(x['functional']and x['block']for x in detail['calls'])
  a=matrix();key=canonical(read(C/'已锁版.json'));assert a==read(D/'matrix.json')
  summary,done=retained_coverage(a,key);assert summary==read(D/'coverage.json') and summary['reviewed']==f['reviewed']==495+30*n and summary['failed']==f['failed'] and q==done[sid]
  nxt,path=ctl['choose'](a,done);assert nxt['id']=='abilities-s4-%03d'%(n+1)and path==D/'grouped.py'
  child=nxt['control'].replace('-opt12-','-v217a-opt12-')
  parent=next(x['parent']for x in read(D/'blocks217/serial-v217a-block-order.json')['runs']if x['directory']==child)if n<4 else child
  assert not any(p.exists()for p in (B/parent,B/child,Path('/tmp')/('eos-'+parent[3:]),Q/'jobs'/(parent+'.json'),Q/'runs'/(parent+'.json')))
  old=read(rv);assert old==read(h/rv.name)and set(old)=={k for k,row in done.items()if any(not x[2]for x in row['results'])}-{sid}
  assert all(x['receipt']==canonical(done[k])and x['safe_to_continue']and x['analysis']for k,x in old.items())
  ctl['guard']();assert not list(u['fm'].qemu_pids()) and state==read(status)and old==read(rv)
  note=dict(receipt=canonical(q),analysis=msg,safe_to_continue=True,time=now(),executions=ids,ordinals=expected,trace=str(doc),trace_sha=sha(doc),parent_returncode=1,block_passed=False,proof_sha=ledger['records'][-1]['digest'])
  exclusive(h/'review.json',note);shutil.copy2(status,h/'state-before-review.json')
  old[sid]=note;save(rv,old)
  ledger['phase']='reviewed';ledger['records'][-1]['failure_review']=sha(h/'review.json')
  state.update(status='blocks217_reviewed',updated=now());u['atomic'](status,state)
  assert read(rv)==old and read(status)==state and read(D/'accepted'/(sid+'.json'))==q
  print('verified',now(),sid,expected,nxt['id'],summary['remaining'])
if __name__=='__main__':
 assert __debug__ and sys.argv[1:]==['--record-reviewed-state-001']
 review(1,[6,17,23,28],['debug-ebdebfc9-7a19-451a-a282-630e852cf40f','debug-b92f326c-53b7-4aba-8b77-5bab86adf391','debug-228953e8-0d56-4f96-b6be-5c16acfb7138','debug-0698bc3b-0fa0-4119-91c2-1ed8e789ad8e'],['5c981abece5ef2a1d0b6e08257a75f00e28725344e3e767bb880df849d9827d4','e28193000e53054a15ef023cf6c7861f1a34fa1c78370435b2d1304cd118505d','30993c3c5d9c6e4a78bef9c818f987a3c1db3b758d6e827eab92c0120af3ab65','00ba56ab99faadb1c2f62ea0e13b42cfd8d8f97483dc52b4e61424d1602a6b24'],'满载状态读取原始30次均提交并返回成功，20个关节与物理记录通过。第6、17、23、28次分别737.225、733.194、845.699、766.392毫秒，落在相邻两次缓冲采样之间；下一个样本晚150.08、154.92、178.46、250.32毫秒。四次均有前后包围且持有者稳定，调用内缓冲采样为零，不满足四路门槛，按原register_s4_route.rows_for判26通过4失败。父进程返回1，整块失败保留。公共窗口29.922秒，795帧无底盘位移，主机无运动指令，1914次后台授权完成回收，双核启动和版本核对通过，无电源中断，浏览器关闭且客机、场景、私有物理进程均退出。后续独立采集目录未启动，保留本轮不重跑。')
