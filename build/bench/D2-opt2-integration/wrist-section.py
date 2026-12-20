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
        row=prepare(i)
        execute(row)
        result=finish(row)
        f=Path('docs/过程性资料/实验记录/D2_单关节正式结果.md')
        head='# 满载单关节连续定位\n\n各组目标 30 次，顺序号对应正式登记。反馈超时以 20 毫秒为限。\n\n| 序号 | 组别 | 轮次 | 回位秒数 | 终点误差（弧度） | 超时/反馈 | 四路重叠秒数 |\n|---|---|---|---|---|---|---|\n'
        body=f.read_text() if f.exists() else head
        raw=result['raw'];p=result['periods']
        line=f"| {i} | {row['group']} | {row['group_round']} | {raw['elapsed_s']:.3f} | {raw['endpoint_absolute_error_rad']:.7f} | {p['late']}/{p['executed']} | {result['common']:.3f} |\n"
        assert line not in body
        tmp=f.with_suffix('.next')
        with tmp.open('x')as out:out.write(body+line)
        tmp.replace(f)

