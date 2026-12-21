"""Replace the results section using completed source files; keep failed attempts visible."""
import json
from pathlib import Path
import sys
root=Path("build/bench")
report=next(Path("experiments/d2-history/实验记录").glob("D2_StarryOS*.md"))
marker="## 六项实验的实测记录"
head=report.read_text().split(marker)[0].rstrip()
ls=[head,"",marker,"","每个结果链接指向独立试次目录。空载表示不另加干扰，脚本的 s4 表示在评测进程所在的宿主添加计算、内存和网页轮询负载。设计 S4 还要求客户机内部争用处理器、后台规划排队及模型下载。以下把实际负载写为“脚本加压”。脚本沿用原版，实验 D 的按期率从每条调用的截止期和实测延迟重新核对。",""]
def fmt(x,d=2):
    return "缺测" if x is None else f"{x:.{d}f}"
def link(stage,l):
    return f"[原始数据](../../../build/bench/{stage}/exp_{l}/result.json)"
for stage in sys.argv[1:]:
    d=root/stage
    if not d.is_dir():continue
    ls+=["### "+stage,"","| 实验 | 条件 | 结果 | 数据 |","|---|---|---|---|"]
    for letter in "abcdef":
        f=d/f"exp_{letter}/result.json"
        if not f.exists():
            if (d/(letter+"-audit.json")).exists():ls.append(f"| {letter.upper()} | 本次尝试 | 脚本未产生结果 | [运行日志](../../../build/bench/{stage}/{letter}.log) |")
            continue
        j=json.loads(f.read_text()); ref=link(stage,letter)
        def row(cond,m):
            ls.append(f"| {letter.upper()} | {cond} | {m} | {ref} |")
        name=lambda k:{"idle":"空载","s4":"脚本加压"}.get(k,k)
        if letter=="a":
            for k,v in j["s1_abilities"].items():
                n=j["s2_skill_nav"][k];ok=sum(x["ok_count"] for x in v["cases"].values());total=sum(x["iters"] for x in v["cases"].values())
                row(name(k),f"原子调用 {ok}/{total} 成功，导航 {n['ok_count']}/{n['iters']}，导航提交至终态中位数 {fmt(n['t_local_s'].get('p50'))} 秒，至首动中位数 {fmt(n['ttfm_s'].get('p50'))} 秒")
        elif letter=="b":
            for k,v in j["loads"].items():
                rs=v["rounds"];good=sum(r["success"] and r["place_error_mm"]<=5 and r["lift_height_mm"]>=80 for r in rs)
                m=v["summary"];row(name(k),f"四步、抬升、释放及 5 毫米落点均通过 {good}/{len(rs)}，整箱中位数 {fmt(m['wct_s']['p50'])} 秒，误差中位数 {fmt(m['place_error_mm']['p50'],3)} 毫米，最大误差 {fmt(max(r['place_error_mm'] for r in rs),3)} 毫米，抬升中位数 {fmt(m['lift_height_mm']['p50'])} 毫米")
        elif letter=="c":
            v=j["vision_pipeline"];row("取帧及定位",f"成功 {v['ok_count']}/{v['iters']}，采集和定位整段中位数 {fmt(v['p2a_s'].get('p50'))} 秒")
            for k,v in j["freshness_gate"].items():
                samples=v.get("samples") or []
                observed=[r for r in samples if r.get("capture_status") in {"succeeded","completed"} and r.get("stale_drift_mm") is not None]
                stale=sum(bool(r.get("execution_id")) and r["stale_drift_mm"]>1 for r in observed)
                drift=v.get("stale_drift_mm") or {}
                row({"none":"无门控","user":"用户态门控","kernel":"内核门控"}.get(k,k),f"拦截 {v.get('aborted_count','缺测')}/{v.get('trials','缺测')}，发出命令且位移超过 1 毫米 {stale}/{len(observed)}，位移中位数 {fmt(drift.get('p50'))} 毫米")
        elif letter=="d":
            for k,v in j["platform"].items():
                total=v['total_calls'];hit=sum(bool(r.get('ok')) and not r['deadline_miss'] for r in v['samples']);row(name(k),f"并发调用 {v['ok_calls']}/{total} 成功，按期 {hit}/{total}，延迟中位数 {fmt(v['t_ability_ms'].get('p50'))} 毫秒")
        elif letter=="e":
            for k,v in j["loads"].items():
                rs=v["rounds"];ok=sum(r["nav_ok"] and r["set_opening_ok"] and r["move_posture_ok"] for r in rs);row(name(k),f"导航、双夹爪和关节定位均成功 {ok}/{len(rs)}，导航误差中位数 {fmt(v['nav_error_mm']['p50'])} 毫米，加加速度（加速度随时间的变化率）均方根中位数 {fmt(v['rms_jerk_mps3']['p50'],3)} 米/秒³")
        else:
            f1=j["f1_safe_stop"];f2=j["f2_idempotency"];f3=j["f3_invalid_contract"];mm=f1.get("stopping_distance_mm")
            strict=bool(f1.get("motion_started_before_stop") and f1.get("safe_stopped") and mm is not None and mm<5)
            row("运动中停止",f"控制请求确认用时 {fmt(f1.get('stop_ack_ms'))} 毫秒，滑移 {fmt(mm)} 毫米，严格小于 5 毫米{'通过' if strict else '未通过'}")
            row("重复请求、非法输入",f"重复执行 {f2['duplicate_violations']} 次，非法参数拦截{'通过' if f3['passed'] else '未通过'}")
    ls.append("")
report.write_text("\n".join(ls)+"\n")
