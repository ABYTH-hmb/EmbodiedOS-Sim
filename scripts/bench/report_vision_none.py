"""Read reviewed stale-none evidence. Regenerate the dated qualification and formal summary."""
from pathlib import Path
import json
import hashlib
import os
import tempfile
from datetime import datetime

W=Path("build/bench/D2-opt2-integration")
B=W.parent
OUT=W/"ce-validation/reviews/matched-vision-v1"
F=OUT/"formal-none-v1"
DOC=Path("experiments/d2-history/实验记录/专项测试/StarryOS_Exp-C_过期帧无门控对照_20261215.md")
def read(f):
    return json.loads(f.read_text())
def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def report():
    names=['D2-qual-vision-'+tag+'-r'+str(ix) for ix in (36,37) for tag in ('opt2-feedback','opt12-cycles')]
    order=read(W/'matched-vision-none-formal-order.json')['runs']
    groups=['Opt2','Opt1+Opt2']
    assert len(order)==40
    total={g:{k:[] for k in ['idle','S4']} for g in groups}
    details=[];loads=[];ids=[]
    for row in order:
        key=row['directory']
        f=F/('after-%02d.json'%row['index'])
        if not f.is_file():
            continue
        marker=read(f)
        assert marker['directory']==key and digest(F/(key+'-reviewed.json'))==marker['review']
        assert digest(B/key/'result.json')==marker['result']
        names.append(key)
        total[row['group']][row['load']].append(marker['passed'])
    for name in names:
        formal=name.startswith('D2-formal')
        p=B/name
        v=read((F if formal else OUT)/(name+'-reviewed.json'))
        assert v['measurement']==digest(p/'measurement.json')
        m=read(p/'measurement.json')
        assert m['formal']==formal and m['passed']==v['passed']
        assert all(read(p/'exp_a/scene-release.json')[k+'_released'] for k in ('guest','scene'))
        g,=read(p/'gate-window.json')
        assert g['task']=='FollowRoute' and g['mode']=='kernel'
        key=('正式 '+str(m['group_round']) if formal else '资格 '+str(m['index']))+' · '+m['group']+' · '+m['load']
        status='通过' if v['passed'] else '失败'
        details.append(f"|{key}|{v['stall_ms']:.1f}|{v['age_at_submission_ms']:.1f}|{g['age_upper_ns']/1e6:.1f}|{v['navigation_s']:.2f}|{v['drift_mm']:.3f}|{v['arrival_error_mm']:.4f}|{v['samples']}|{status}|")
        ids.append(f"|{name}|{v['capture']}|{v['execution']}|")
        if m['load']=='S4':
            win=v['original_navigation_window']
            summary='是' if win['verified'] else '否'
            common=v['navigation_window']
            loads.append(f"|{key}|{summary}|{common['common_window_s']:.2f}|{common['buffer_new_rejections']}|{common['browser']['streamBytes']}|{len(v['foreground_jobs'])}|{v['background_jobs']}|{v['full_counters']['accel_terminal']}|")
    title='# StarryOS Exp-C 过期帧无门控对照'
    doc=[title,'','本表统计第 36、37 批资格对照和已复核归档的正式试次。每轮在独立客机中运行。资格结果单列，正在运行或尚未复核的试次不进入正式计数。','',
         '## 正式进度','',f"截至 {datetime.now().astimezone().isoformat(timespec='seconds')}，下表仅包含过期帧无门控这一项。每个组合计划 10 轮。",'',
         '|组|负载|已复核|通过|失败|待复核或未运行|','|---|---|---:|---:|---:|---:|']
    for group in groups:
        for load,samples in total[group].items():
            doc.append(f"|{group}|{load}|{len(samples)}|{sum(samples)}|{len(samples)-sum(samples)}|{10-len(samples)}|")
    doc+=['','## 方法与判读','',
          '在独立 MuJoCo 仿真中调用原始 run_stall_gate_trials。取帧成功后等待 2.2 秒，省略技能提交前的年龄判断，按原始参数只提交一次导航。底盘目标距起点约 500 毫米。表中的位移是起终点之间的直线距离，到达误差是终点到目标的距离。','',
          '技能内部 FollowRoute（沿规划路径移动）仍必须通过内核的 1500 毫秒门槛。原帧龄按宿主机的真实深度图采样时刻算到导航提交，运动帧龄为内核检查时另一次采样的年龄上界。原图用执行编号、候选编号、图像摘要、缓冲租约及释放回执核对。原图没有逐指令绑定证据，不能由导航执行或底盘位移计算陈旧感知误动率。','',
          '两组均保留一个虚拟处理器、4096 MiB 内存、硬件虚拟化、3 秒原版求解预算及每秒 25 次的轨迹采样设置。联合组另核对感知线程调度的注册与注销。','',
          '## 逐轮结果','',
          '|试次与负载|停顿 ms|原帧龄 ms|运动帧龄 ms|导航秒数|位移 mm|到达误差 mm|轨迹点|验收|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']+details
    doc+=['','## 满载证据','',
          'S4 满载包含四个处理器竞争进程、2 MiB 缓冲占用、每批 24 条后台路径规划及原生 Studio 浏览器。共同窗口统计实际导航期间的四路交集，缓冲拒绝指配额拒绝。前后台规划任务按编号去重并检查互斥，任务总数按整个负载周期与内核计数核对。原始列单列仅使用原心跳的结果。','',
          '|试次|原始四路通过|共同窗口 s|缓冲新增拒绝|网页模型增量 B|前台任务|后台任务|内核终态数|','|---|---|---:|---:|---:|---:|---:|---:|']+loads
    doc+=['','第 37 批 Opt2 首次复核发现处理器编号在内存中是整数，写入 JSON 后成为字符串。复核按相同序列化格式逐项比较，原始结果一致。保留首次错误记录，没有重发导航。','',
          '## 证据位置','',
          '试次位于 build/bench/试次名。measurement.json 记录汇总，sensor-series/none-stale 记录取帧、提交及终态，trajectory.jsonl 保存轨迹，gate-window.json 保存内核检查。正式登记顺序见 build/bench/D2-opt2-integration/matched-vision-none-formal-order.json。仓库根目录下运行下列命令可从归档重新生成此表。','',
          '```bash','python3 -B scripts/bench/report_vision_none.py','```','',
          '|试次目录|取帧调用编号|导航执行编号|','|---|---|---|']+ids
    assert not DOC.is_file() or DOC.read_text().startswith(title)
    with tempfile.NamedTemporaryFile('w',dir=DOC.parent,delete=False) as h:
        h.write('\n'.join(doc)+'\n')
    os.replace(h.name,DOC)
    print(DOC,'qualified',4,'formal',len(names)-4)


if __name__=='__main__':
    report()
