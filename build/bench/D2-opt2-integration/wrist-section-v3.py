import os,sys,fcntl
from contextlib import ExitStack
from formal_wrist_finish import *
if not __debug__:raise RuntimeError()
os.umask(0o077)
lock=(WORK/'wrist-section.lock').open('a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
assert sha(WORK/'formal_wrist_finish.py')==read(ROOT/'finish-v2.json')['sha']
assert sha(WORK/'formal_wrist_runner.py')==read(ROOT/'runner.json')['source']
for i in range(int(sys.argv[1]),61):
    with ExitStack() as stack:
        full_lock(stack)
        if i==35:
            row=read(ORDER)['runs'][34]
            assert sha(ORDER)==read(ROOT/'registration.json')['order'] and sha(MATRIX)==read(ROOT/'after-34.json')['matrix']
            assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
        else:
            row=prepare(i)
            execute(row)
        rec=read(Q/'runs'/(row['directory']+'.json'))
        assert rec==read(STATE) and rec['index']==i
        if rec['phase']=='needs_audit':
            result=finish(row)
        else:
            assert rec['phase']=='needs_review'
            m=read(BENCH/row['directory']/'measurement.json')
            assert m['original']['submitted'] and m['original']['ability_status']=='succeeded'
            assert m['calls'][0]['terminal']['command_id']==m['original']['debug_id']+':command'
            assert m['calls'][0]['terminal']['status']=='succeeded'
            which='02' if 'common_host_ns' in m['common'] else '34'
            script=ROOT/('failure-review-'+which+'.py')
            assert sha(script)==read(ROOT/'failure-scripts.json')[which]
            ns={}
            exec(compile(script.read_text(),str(script),'exec'),ns)
            result=ns['finish'](row)
            assert not result['passed']
            print(i,result['reason'],result['inside'],flush=True)
        f=Path('docs/过程性资料/实验记录/D2_单关节正式结果.md')
        head='# 满载单关节连续定位\n\n各组目标 30 次，顺序号对应正式登记。反馈超时以 20 毫秒为限。\n\n| 序号 | 组别 | 轮次 | 回位秒数 | 终点误差（弧度） | 超时/反馈 | 四路重叠秒数 |\n|---|---|---|---|---|---|---|\n'
        body=f.read_text() if f.exists() else head
        raw=result['raw'];p=result['periods']
        window=f"{result['common']:.3f}" if result['common'] is not None else '未形成'
        if not result['passed']:
            limit=3 if result['common'] is not None else 4
            window+=f"（失败，缓冲样本 {result['inside']['buffer']}/{limit}，物理到位）"
        line=f"| {i} | {row['group']} | {row['group_round']} | {raw['elapsed_s']:.3f} | {raw['endpoint_absolute_error_rad']:.7f} | {p['late']}/{p['executed']} | {window} |\n"
        assert line not in body
        tmp=f.with_suffix('.next')
        with tmp.open('x')as out:out.write(body+line)
        tmp.replace(f)
