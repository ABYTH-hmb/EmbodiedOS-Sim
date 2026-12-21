from pathlib import Path
import sys,fcntl,contextlib,runpy,shutil
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from s4_failure_coverage import *
ctl=runpy.run_path(str(D/'resume_s4_reviewed.py'))
sid='abilities-s4-005';h=D/('reconcile-'+sid);rev=D/'failure-review.json';pr=P/'state.json';fs=C/'正式状态.json'
msg='满载补充30轮共120次调用全部成功，正式计分90条。第2轮切换姿态耗时1654.877毫秒，窗内后台规划样本0条，下一条迟1273.195毫秒。第14轮辅助定位耗时898.507毫秒，缓冲样本0条，下一条迟37.846毫秒，导致依赖它的候选生成未通过严格验收。其余三路分别有样本，两个缺口前后持有者一致。按原协议严格88/90，原父进程退出1和整块失败保留。物理复核8289帧、90条命令，120次深度门控通过并释放，60个前台工作作业终态完整。无电源中断，双核、预算、镜像、原始轨迹与时钟核对通过。场景、客机和私有服务均已释放。所有目录已完成，不再启动控制器。'
assert __debug__ and sys.argv[1:]==['--record-final-review']
with (R/'owner.lock').open('a')as lk,contextlib.ExitStack()as scope:
 fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
 u,state=runpy.run_path(str(R/'pair.py'))['locked'](scope)
 ctl['guard']();assert not list(u['fm'].qemu_pids())and not state['current_trial']and not(Q/'priority.active').exists()
 f=read(fs);owner=read(R/'owner.json')
 assert not any(M['alive'](*x)for x in ((f['owner'],f['ticks']),(owner['pid'],owner['ticks']),M['load']()['prior']))
 assert f['phase']=='failure_retained'and f['slot']==sid and owner['pid']==252211 and owner['ticks']==21565303
 assert sha(pr)=='6927b50d48a204ec9ec88d18cd541bfecebdb0ac8bb8e4ca550ac786340482ac'
 assert sha(rev)=='d5c19895f64fd0a0f4dab70fc1dfb7cdb15ff194701e4ae82af4e7b2b027bbe4'
 doc=h/'offline.json';assert sha(doc)=='54f22057eb434cc48897e7f7d858bf4430e814fc445bd339a8f76ab98de853af'
 a=matrix();seal=read(C/'已锁版.json');key=canonical(seal);assert canonical(a)==seal['matrix']and a==read(D/'matrix.json')
 summary,done=retained_coverage(a,key);assert summary==read(D/'coverage.json')and ctl['choose'](a,done)==(None,None)
 assert [summary[k] for k in ['directories','reviewed','passed','failed','remaining']]==[267,705,649,56,0]
 q=done[sid];assert canonical(q)=='b4407219a6e9ba8361a5f8595dc0851850d7306851e4c4f56b49ac065e961a04'
 t=B/q['directory'];ledger=state['blocks217'];assert ledger['phase']=='failed_retained'and len(ledger['records'])==5
 assert len(ledger['parents'])==5 and sha(t/'parent-v217a.json')==ledger['parents'][t.name]
 assert read(t/'priority-verdict.json')['returncode']==1 and read(t/'priority-verdict.json')['released']and not Path('/proc',str(read(t/'private-runtime.json')['pid'])).exists()
 assert read(t/'parent-v217a.json')['boot']['verified']and not read(t/'parent-v217a.json')['power']['count']
 assert not Path('/proc/252324').exists() and not Path('/proc/252211').exists()
 rows=[r for r in csvr(D/'满载能力-补充三项与辅助定位逐调用核验.csv')if r['group']=='v236'];assert len(rows)==120
 bad=[r for r in rows if r['passed']=='False'];ids=[x['invocation']for x in bad]
 assert ids==['debug-948d8227-3977-4eb7-8a08-d5bd783e825c','debug-d31675bc-ff4a-476c-a551-b2da773823cc']
 assert bad[0]['planning_inside']=='0' and bad[1]['sampled']=='True' and bad[1]['source']=='debug-87db4306-4e8c-4b9d-86de-545a27130cde'
 aux,=[x for x in rows if x['invocation']==bad[1]['source']];assert aux['buffer_inside']=='0' and aux['auxiliary']=='True'
 assert sum(r['passed']=='True'for r in rows)==88 and sum(r['auxiliary']=='True'for r in rows)==30
 old=read(rev);assert old==read(h/rev.name)and set(old)=={k for k,v in done.items()if any(not x[2] for x in v['results'])}-{sid}
 assert all(v['receipt']==canonical(done[k]) and v['analysis']and v['safe_to_continue']is True for k,v in old.items())
 note=dict(receipt=canonical(q),time=now(),analysis=msg,safe_to_continue=True,executions=ids,auxiliary=aux['invocation'],failed_refs=q['failed_refs'],trace=str(doc),trace_sha=sha(doc),proof_sha=sha(t/'v217a-reviewed.json'),parent_returncode=1,block_passed=False)
 ctl['guard']();assert read(pr)==state and read(rev)==old and read(fs)==f and not list(u['fm'].qemu_pids())
 exclusive(h/'review.json',note);shutil.copy2(pr,h/'state-before-review.json')
 old[sid]=note;save(rev,old)
 ledger['phase']='reviewed';ledger['records'][-1]['failure_review']=sha(h/'review.json')
 state.update(status='blocks217_reviewed',updated=now());u['atomic'](pr,state)
 assert read(rev)==old and read(pr)==state and read(D/'accepted'/(sid+'.json'))==q
 ctl['record']('matrix_review_pending',summary,slot=sid)
 print('reviewed',now(),len(old),len(done),summary['remaining'])
