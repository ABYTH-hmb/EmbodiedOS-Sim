"""Refresh the lead table from the observed, comparable task windows only."""
from pathlib import Path
import datetime,json,statistics
bench=Path("build/bench")
doc=next(Path("experiments/d2-history/实验记录").glob("D2_StarryOS*.md"))
s=doc.read_text()
top,rest=s.split("## 实验问题和判据",1)
title=top.splitlines()[0]
lines=[title,"","## 搬运结果一览","","三组均调用 DeepSeek Flash 处理自然语言指令。Linux 原生组直接运行官方软件。StarryOS 是被测客户机操作系统，Fair 关闭其具身内核设备，Opt1 启用该设备，Opt2 进一步要求图像缓冲和推理仲裁接入真实工作流。求解预算是每次根据目标位姿计算关节角所允许的最长时间。编号提示显式给出机器人、箱体和目标槽，设计原句使用物体描述。更详细的时延分解、实验偏差与异常试次见后文。表中时间是发送提示至工作流终态，预热单独计时。位置误差取箱体中心与目标槽的水平距离。达标要求四步完成、抬升至少 80 毫米、双爪释放且误差不超过 5 毫米。","","| 操作系统与配置 | 指令 | 达标 / 已出结果 | 耗时中位数（秒） | 落点误差中位数（毫米） | 全部已完成试次的误差范围（毫米） | 原始数据 |","|---|---|---:|---:|---:|---:|---|"]
def group(label,wording,pattern):
    paths=sorted(bench.glob(pattern))
    if not paths:return
    goods=0;times=[];errors=[]
    for p in paths:
        row=json.loads(p.read_text()).get("s3_live_ai") or {};phys=row.get("physical") or {}
        steps=[x.get("status") for task in row.get("tasks",[]) for x in task.get("subtasks",[])]
        xy=phys.get("end_place_err_xy_mm");lift=phys.get("max_tote_lift_m");elapsed=row.get("e2e_wct_s")
        good=row.get("status")=="completed" and steps==["completed"]*4 and xy is not None and xy<=5 and lift is not None and lift>=.08 and phys.get("end_grippers_released")
        goods+=bool(good)
        if row.get("status")=="completed" and elapsed is not None and xy is not None:
            times.append(elapsed);errors.append(xy)
    ref=paths[0] if len(paths)==1 else paths[0].parent.parent
    t=f"{statistics.median(times):.2f}" if times else "缺测";e=f"{statistics.median(errors):.3f}" if errors else "缺测"
    span=f"{min(errors):.3f}–{max(errors):.3f}" if errors else "缺测"
    refs=" · ".join(f"[{p.parent.parent.name.split('-')[-1]}](../../../{p})" for p in paths) if len(paths)>1 and all(p.parent.name=="exp_a" for p in paths) else f"[记录](../../../{ref})"
    lines.append(f"| {label} | {wording} | {goods}/{len(paths)} | {t} | {e} | {span} | {refs} |")
group("Opt1，硬件加速，原求解器，24 秒预算","编号提示","D2-opt1-KVM-S3-r1/exp_a/result.json")
group("Opt1，硬件加速，路点补丁，24 秒预算","编号提示","D2-opt1-KVM-waypoint24-r1/exp_a/result.json")
group("Opt1，同上","设计原句","D2-opt1-KVM-design-short/round-*/result.json")
group("Fair，硬件加速，路点补丁，原版 3 秒预算","编号提示","D2-fair-KVM-waypoint3-r[123]/exp_a/result.json")
group("Fair，同上","设计原句","D2-fair-KVM-design-short/round-*/result.json")
group("Linux 原生，官方 0.1.4","编号提示","L0-KVM-comparison-S3/exp_a/result.json")
group("Linux 原生，官方 0.1.4","设计原句","L0-design-short/round-*/result.json")
group("Linux 客户机，官方 0.1.4，同核同内存","编号提示","D2-Board-Linux-stock014-r*/exp_a/result.json")
group("Opt1，硬件加速，路点补丁，原版 3 秒预算","编号提示","D2-opt1-KVM-waypoint3-r[14]/exp_a/result.json")
lines.extend(["","失败或暂停的尝试进入分母。表中的耗时和误差仅汇总完成放置的试次。","","## 实验问题和判据"+rest])
doc.write_text("\n".join(lines))
