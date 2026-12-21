"""Compare each planned short-prompt trial. Preserve incomplete or failed attempts as such."""
from pathlib import Path
import json
from settling import calculate
base=Path("build/bench");doc=next(Path("experiments/d2-history/实验记录").glob("D2_StarryOS*.md"))
title="## 三组设计原句逐次结果"
next_title="## 按设计稿轮数复核"
rows=[title,"","每个单元格依次给出是否达标、提示发送至终态或持续暂停的秒数，以及成功放置后的水平误差（毫米）。同一行是各组的试次编号，三个平台依次测量，未使用配对随机化。","",
      "| 轮次 | 原生 Linux 0.1.4 | Fair，3 秒求解预算 | Opt1，24 秒求解预算 |","|---:|---|---|---|"]
groups=["L0-design-short","D2-fair-KVM-design-short","D2-opt1-KVM-design-short"]
for i in range(1,6):
    line=[str(i)]
    for name in groups:
        p=base/name/f"round-{i:02}"/"result.json"
        if not p.is_file():line.append("尚无终态文件");continue
        s=json.loads(p.read_text())["s3_live_ai"];phys=s.get("physical") or {};steps=[st["status"] for t in s.get("tasks",[]) for st in t["subtasks"]]
        xy=phys.get("end_place_err_xy_mm");lift=phys.get("max_tote_lift_m")
        good=s["status"]=="completed" and steps==["completed"]*4 and xy is not None and xy<=5 and lift is not None and lift>=.08 and phys.get("end_grippers_released")
        t=s.get("e2e_wct_s");observed=f"{t:.2f} 秒" if t is not None else "缺测"
        e=f"{xy:.3f} 毫米" if s["status"]=="completed" and xy is not None else "未完成放置"
        line.append(f"[{'通过' if good else s['status']}](../../../{p})，{observed}，{e}")
    rows.append("| "+" | ".join(line)+" |")
rows+=["","Opt1 历史五轮按四步终态、抬升、双爪释放和落点判定，未保存每一轮的逐帧稳定窗口。Fair 五轮保留了物理轨迹。Linux 第三轮触发安全暂停并回收了私有仿真场景，跨场景恢复的试次只计为独立重复。",""]
s=doc.read_text();i=s.index(title) if title in s else s.index(next_title);j=s.index(next_title)
doc.write_text(s[:i]+"\n".join(rows)+"\n"+s[j:])
