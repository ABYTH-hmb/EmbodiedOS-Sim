"""Recheck the latest archived matched motion trial. No device access or job submission.

Run from the repository root. Without --write this only audits existing evidence.
For missing or failed attempts keep the original evidence and review manually.
"""
import argparse
from contextlib import ExitStack
from pathlib import Path
import datetime
import hashlib
import json
import os
import sys

w=Path("build/bench/D2-opt2-integration")
b=w.parent
q=w/"ce-validation"
reviews=q/"reviews"
sys.path[:0]=[str(Path("scripts/bench").resolve()),str(b/"D2-hwaccel-verification")]
from audit_carry_windows import persist
import run_formal_motion as fm
from run_formal_motion import read,sha as digest

def report(nr,dry):

    from run_live import qemu_pids
    dest=reviews/'matched-motion-v1/formal-v1'
    order=w/'matched-motion-formal-order.json'
    assert digest(order)==read(dest/'registered.json')['order']
    rows=read(order)['runs'];row=rows[nr-1]
    assert row['index']==nr
    name=row['directory'];root=b/name;state=w/'matched-motion-state.json'
    job=q/'jobs'/(name+'.json');receipt=q/'runs'/job.name
    log=dest/(name+'-supervisor.log')
    after=dest/('after-%02d.json'%nr)

    assert not list(qemu_pids())
    assert read(receipt)['passed'] and read(job)==row

    m=read(root/'measurement.json');p=fm.verify(row)
    if row['load']=='S4':
        # JSON object member names are strings. Retain all four worker IDs and exact timings.
        cpu=p['pressure']['cpu']
        assert len(cpu)==4 and set(cpu)==set(range(4))
        assert all(type(k) is int and cpu[k]>0 for k in cpu)
        p['pressure']['cpu']={str(k):v for k,v in cpu.items()}
    assert p==read(dest/(name+'-reviewed.json'))
    assert read(state)==read(after) and read(after)['matrix']==digest(w/'formal-matrix.json')
    assert read(after)['result']==digest(root/'result.json')
    assert all(digest(Path(k))==v for k,v in p['sources'].items())
    assert fm.select(read(w/'formal-matrix.json'),row)['trials'][-1]==read(root/'result.json')
    p.pop("sources")
    p.update(commands=m['physical_commands'],passed=m['passed'],trace=m['trace'])
    print(json.dumps(p))

    import re,statistics
    from summarize_formal_matrix import summarize
    from read_design_s3_progress import measure
    from collections import defaultdict
    from run_formal_motion import select
    mat=read(w/'formal-matrix.json')
    assert mat['profile']=='matched-cohort-v1' and read(after)['matrix']==digest(w/'formal-matrix.json')
    audit=summarize(w)
    assert audit['groups']==read(w/'formal-coverage-audit.json')['groups'] and audit['matrix_sha256']==read(w/'formal-coverage-audit.json')['matrix_sha256']
    assert read(w/'design-s3-coverage.json')==measure(w)
    groups=['Opt2','Opt1+Opt2']
    coverage={}
    for g in groups:
     cells=defaultdict(list)
     for item in mat['formal_cells']:
      if item['group']==g and item['historical_cell']:cells[item['historical_cell']].append(item)
     assert len(cells)==25
     summary=coverage[g]=dict(complete=sum(all(not t['missing']for t in c)for c in cells.values()),unmeasured=sum(not any(t['attempted']for t in c)for c in cells.values()))
     summary['partial']=25-summary['complete']-summary['unmeasured']
     assert summary['complete']==audit['groups'][g]['complete']-13 and summary['partial']==audit['groups'][g]['partial']
     for key in ['A','E']:
      for condition in ('idle','S4'):
       item=select(mat,dict(group=g,load=condition,design=key,case='单段导航' if key=='A' else '运动控制'))
       times=[r['measured']['t_local_s' if key=='A' else 'total_s']for r in item['trials']if r['passed']]
       summary[key+condition]=dict(passed=item['passed'],attempted=item['attempted'],remaining=item['missing'],median=statistics.median(times)if times else None)
    now=read(state);assert now==read(after) and now['index']==nr
    evidence=[]
    for task in rows[:nr]:
     nm=task['directory'];tr=b/nm;result=read(tr/'result.json');pr=dest/(nm+'-reviewed.json')
     assert task['formal'] and task==read(q/'jobs'/(nm+'.json'))
     assert result==select(mat,task)['trials'][task['group_round']-1] and result['review_sha256']==digest(pr)
     assert result['passed'] and read(pr)['verified'] and read(tr/'exp_a/scene-release.json')['guest_released']
     evidence.append(read(pr))
    assert sum(c['attempted']for c in mat['formal_cells']if c['case']in ('单段导航','运动控制'))==nr
    source=dest/('review-status-%02d.json'%nr)
    record=dict(index=nr,profile=mat['profile'],formal=True,coverage=coverage,latest=now,next_trial=rows[nr]['directory']if nr<80 else None,order=digest(order))
    latest=evidence[-1]

    sf=Path('experiments/d2-history/实验记录/D2_五组实验完成情况与效果_20261213.md');tf=next(Path('experiments/d2-history/实验记录').glob('D2_Opt2*.md'))
    s=sf.read_text();t=tf.read_text()
    def repl(body,prefix,line):
     old,=[l for l in body.splitlines()if l.startswith(prefix)]
     return body.replace(old,line,1)
    def tail(body,prefix,suffix):
     old,=[l for l in body.splitlines()if l.startswith(prefix)]
     return repl(body,prefix,old.rsplit(' | ',2)[0]+' | '+' | '.join(suffix)+' |')
    def brief(a):
     if not a['attempted']:return '待测'
     return f"{a['passed']}/{a['attempted']}"+(f"，{a['median']:.2f} 秒" if a['median'] is not None else '')
    def remaining(g,key):
     return '、'.join(str(coverage[g][key+c]['remaining'])for c in ('idle','S4'))
    def total(g,key):return sum(coverage[g][key+c]['attempted']for c in ('idle','S4'))
    for key,label in [('A','A 单段导航'),('E','E 底盘运动控制')]:
     for condition,desc in (('idle','空闲'),('S4','S4')):
      s=tail(s,'| '+label+' | '+desc+' 10 次 |',[brief(coverage[g][key+condition])for g in groups])
    for g,c in coverage.items():
     s=re.sub(r'(?m)^\| '+re.escape(g)+r' \| \d+/25 \|','| '+g+' | '+str(c['complete'])+'/25 |',s,count=1)
    info='，'.join(f"{g} 测满 {r['complete']} 项、部分完成 {r['partial']} 项、未测 {r['unmeasured']} 项"for g,r in coverage.items())

    ref='../../../'+str(source)
    s=repl(s,'[按旧组轮数逐项复算的记录]',f"[按旧组轮数逐项复算的记录]({ref})覆盖 25 个工况。{info}。另列的 5 次原句单箱均已测满，失败计入已测数。")
    s=repl(s,'同一负载下七项单能力','同一负载下七项单能力各达到 30 次才算一个完整工况。空闲与 S4 各有单能力、固定四步、原句双箱三个工况，加上含糊指令共七个工况。另列单箱在 25 项之外。成功率按调用、整箱或整对分别计算。')
    s=repl(s,'| A 单段导航，2 项 |',f"| A 单段导航，2 项 | 按空闲、满载顺序，独立余 {remaining('Opt2','A')} 次，联合余 {remaining('Opt1+Opt2','A')} 次 | [前三组的单段试验](../../../build/bench/D2-opt2-integration/ce-validation/reviews/matched-navigation-control-history-v1.json)要求另行复位，单独计首次运动与到达时间。 |")
    s=repl(s,'| E 运动控制，3 项 |',f"| E 运动控制，3 项 | 按空闲、满载顺序，独立余 {remaining('Opt2','E')} 次，联合余 {remaining('Opt1+Opt2','E')} 次。两组另各余满载关节连续定位 30 次 | 导航、双侧开合及行驶姿态均须有执行和物理证据。反馈超过 20 毫秒单列。 |")
    s=repl(s,'单段导航、视觉、并发、运动控制和三类故障',f"单段导航、视觉、并发、运动控制和三类故障合计 18 个工况。[单段导航与运动控制正式顺序](../../../build/bench/D2-opt2-integration/matched-motion-formal-order.json)中已归档 {nr}/80 次。两组各有四次资格核验通过，均未转成正式轮次。下表新两组的导航和运动控制时间为已通过轮次的中位数。")
    s=repl(s,'独立组已占用 ','独立组已占用 45/45 个计划箱位，联合组也已占用 45/45。各实际发起 43 箱，因首箱停止而未发起的第二箱仍占计划位置。两组正式搬运均已封存，保留原始失败。其余项目的缺口见上表。')
    s=re.sub('北京时间 [0-9 :-]+ 核对。','北京时间 '+datetime.datetime.now().strftime('%Y-%m-%d %H:%M')+' 核对。',s,count=1)
    leader,=[l.split('**　')[0]+'**' for l in t.splitlines()if re.match(r'^\*\*\d+ 月 \d+ 日进度\*\*　',l)]
    date=datetime.datetime.now()
    new_leader=f'**{date.month} 月 {date.day} 日进度**'
    t=repl(t,leader,new_leader+f"　按[同轮次清单](D2_同轮次执行清单_20261213.md)核对，{info}。单段导航与运动控制共登记 80 次，已归档 {nr} 次。两组均已用满 45 个计划箱位，实际各发起 43 箱。两组固定四步均为 16/20，满载原句双箱通过 4/5、2/5 对。保留失败和[分版本统计](../../../build/bench/D2-opt2-integration/ce-validation/reviews/carry-reaction-v1-candidate/status-after-10.json)。")
    begin='### 单段导航与运动控制正式记录'
    end='### 联合组满载抓取的逐次负载复核'
    assert t.count(end)==1
    if begin in t:t=t[:t.index(begin)]+t[t.index(end):]
    lines2=[begin,'',f'[复算清单]({ref})按顺序核实原始动作和轨迹，空闲与四路满载分开。表中动作秒数为原程序的计时区间，总秒数还包括客机准备和回收。底盘误差是终点与导航目标间的平面距离，不代表箱子落点。反馈超时指从计划唤醒到反馈结束超过 20 毫秒。内核周期列为可匹配的调度作业数，独立组未开启这项调度。点击顺序号可核对完整执行编号、动作回执摘要和原始数据位置。','',
    '| 顺序 | 组别 | 负载 | 项目与轮次 | 动作秒数 | 首动秒数 | 总秒数 | 底盘误差（毫米） | 轨迹点 | 超时/反馈 | 内核周期 | 加速授权/完成 | 四路重叠秒数 |','|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for p in evidence:
     metric=p['metric'];tm=metric.get('t_local_s')or metric['total_s'];per=p['periods'];cnt=p['mechanisms']
     overlap=f"{p['pressure']['duration']:.2f}" if 'pressure'in p else '—'
     key='导航' if p['design']=='A' else '运动控制'
     l='空闲' if p['load']=='idle' else 'S4'
     lines2.append(f"| [{p['index']}](../../../{dest}/{p['name']}-reviewed.json) | {p['group']} | {l} | {key} 第 {p['group_round']} 次 | {tm:.2f} | {metric['ttfm_s']:.2f} | {p['elapsed']:.2f} | {p['endpoint']:.4f} | {p['sampled']} | {per['over_20ms']}/{per['samples']} | {per['jobs']} | {cnt['accel_worker_grants']}/{cnt['accel_worker_finishes']} | {overlap} |")
    lines2+=['','当前表中已完成动作、轨迹与内核记录核验。反馈的 20 毫秒时限须单独评价。执行编号见每项记录的 `execution`，运动控制另有两条 `debug_ids`。原始时间在试次目录的 `motion-raw.json`，轨迹文件名见 `measurement.json` 的 `trace` 字段。','']
    t=t.replace(end,'\n'.join(lines2)+'\n'+end,1)
    progress='【已验证】依据 experiments/d2-history/实验记录/D2_同轮次执行清单_20261213.md。'+info+'。两组均占用 45/45 个箱位，实际各发起 43 箱。固定四步 16/20、16/20，空闲单箱 5/5、4/5，双箱空闲 4/5、5/5，满载 4/5、2/5。单能力 418/420、420/420，含糊指令 9/10、8/10。空闲逐次受力、部分首案引用缺测。联合单箱 r2 睡眠与 r2-a2 网络失败分列。'
    short='，'.join(f"{g} A {total(g,'A')}/20、E {total(g,'E')}/20" for g in groups)
    per=latest['periods'];tm=latest['metric'].get('t_local_s')or latest['metric']['total_s']
    issue=f"【当前问题】nav-v5 两组空闲及 S4 的 A 单段导航、E 运动控制 8 项资格通过，未计正式。已核对正式 {nr}/80 次，{short}。最近第 {nr} 项 {latest['group']} {latest['load']} {latest['design']} 第 {latest['group_round']} 次通过，{tm:.2f} 秒，{per['over_20ms']}/{per['samples']} 次反馈超过 20 毫秒，内核周期 {per['jobs']} 条。动作通过不代表实时达标。"
    if not dry:
     persist(source,record)
     for file,content in [(sf,s),(tf,t)]:
      tmp=file.with_suffix('.motion-update')
      with tmp.open('x')as out:out.write(content)
      tmp.chmod(file.stat().st_mode&0o777);tmp.replace(file)
      assert file.read_text()==content
    print(progress)
    print(issue)
    print(record['next_trial'])
    print('docs',not dry,datetime.datetime.now())

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Safety checks require Python assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('index',type=int,choices=range(1,81))
    parser.add_argument('--write',action='store_true')
    opt=parser.parse_args()
    os.umask(0o077)
    with ExitStack() as stack:
        fm.full_lock(stack)
        report(opt.index,not opt.write)
