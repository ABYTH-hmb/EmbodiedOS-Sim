"""Render a separate incremental research log. No modifications to formal evidence."""
from audit_joint_stop_v1 import *
import os
dc=B.parents[1]/'docs'
control=[extract(t)for t in base]
qa=[read(P/(t['directory']+'-trace.json'))for t in read(P/'state.json')['trials']]
md=['# Opt1+Opt2 的原生空载停止优化记录','',
'本记录只含独立验证。基线是同一联合组的 10 轮正式结果，原件保持不变。使用 StarryOS 客机内的原生 Studio、Pilot（任务执行代理）和能力框架，外部 MuJoCo 仿真保持不变。保留 1 个虚拟处理器、4096 MiB 内存、3 秒求解预算和空闲负载。','',
'## 第一项改动与判定','',
'基线 v11 对停止任务使用预建线程。四次超限的入队到唤醒中位数为 3.847 毫秒，通过轮为 2.293 毫秒。写出至任务管理器收到的中位数分别为 18.886 与 4.660 毫秒。两个区段独立观察，唤醒只占部分差距。','',
'候选 v12 使用[独立镜像构建脚本](../scripts/bench/stage_stop_handoff_v12.py)。原生任务管理器把唯一停止请求交给预建线程后，通过 sched_yield 主动让出一次处理器，让已就绪的线程有机会执行。提示失败时仍返回原任务编号。并发占用时仍走原有兼容路径。保留事务、执行绑定、超时和安全检查。风险包括让其他任务先运行或增加响应抖动。重叠请求、取消、失败、恢复、线程复用和普通导航隔离检查均已通过。','',
'每次用独立场景验证重复请求、非法速度和运动停止。仍以 0.15 米/秒限速，移动超过 5 毫米后触发，约每秒采 30 次。停止请求至静止、首次保持后峰值都须严格小于 5 毫米，并核执行编号、内核计数、时钟与场景释放。目标为同版本连续登记的 10 轮全部合格。单次成功只能说明这次通过。非法速度未驱动物理运动和返回正确的参数错误码分开判断。','',
'## 逐轮证据','',
'时延单位为毫秒，距离单位为毫米。生效前位移取命令实际生效前最后一个采样点。随运动相位和采样间隔变化，该值有离散误差。','',
'|版本与轮次|执行编号|写出到收到|排队到唤醒|请求至生效|生效前位移|请求至静止|保持后峰值|周期数|非法参数响应码|判定|',
'|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
for t in control+qa:
    path=t['name']
    tag=path.split('emptystop-')[1].split('-')[0]
    md.append(f"|[{tag} 第{t['r']}轮](../build/bench/{path}/result.json)|{t['execution']}|{t['write_to_receive_ms']:.3f}|{t['queue_to_wake_ms']:.3f}|{t['command_ms']:.3f}|{t['last_before_effect_mm']:.3f}|{t['delta_mm']:.4f}|{t['phase_hold_peak_mm']:.9f}|{t['jobs']}|{t['invalid_http']}|{'通过'if t['passed']else '失败'}|")
md+=['','## 分版本实测','',
'|版本|通过|排队至唤醒中位数（毫秒）|写出至收到中位数（毫秒）|生效中位数（毫秒）|停车距离中位数（毫米）|最大距离（毫米）|',
'|---|---:|---:|---:|---:|---:|---:|']
for tag in dict.fromkeys(x['name'].split('emptystop-')[1].split('-')[0]for x in control+qa):
    rows=[x for x in control+qa if 'emptystop-'+tag+'-' in x['name']]
    a=stats(rows)
    md.append(f"|{tag}|{a['passed']}/{a['n']}|{a['queue_to_wake_ms']:.3f}|{a['write_to_receive_ms']:.3f}|{a['command_ms']:.3f}|{a['delta_mm']:.4f}|{a['worst']:.4f}|")
md+=['','核验脚本为 [audit_joint_stop_v1.py](../build/bench/D2-opt2-integration/postcompare/audit_joint_stop_v1.py)。每轮可从结果目录返回 empty-stop/stop.jsonl 逐点轨迹、stop-trace-window.json 分段计时和 host-command-receipts.jsonl 仿真端回执。']
for p in sorted(P.glob('stop-analysis-*.md')):md+=['',p.read_text().rstrip()]
out=dc/'Opt1+Opt2_原生空载停止优化记录.md'
tmp=out.with_suffix('.md.new')
with tmp.open('x') as stream:stream.write('\n'.join(md)+'\n')
assert not out.exists() or out.read_text().startswith('# Opt1+Opt2 的原生空载停止优化记录')
tmp.replace(out)
print(out,len(qa),sha(out)[:12])
