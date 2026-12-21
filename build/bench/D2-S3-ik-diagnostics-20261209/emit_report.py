import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re

parser = argparse.ArgumentParser()
parser.add_argument("--write", action="store_true")
parser.add_argument("--output", type=Path)
args = parser.parse_args()
root = Path("build/bench")
work = root / "D2-S3-ik-diagnostics-20261209"
stage_data = [
    ("L0", "L0-S3-20261209-fresh-r1", "官方直连"),
    ("Opt1", "D2-Opt1-S3-prereg-r4", "官方直连／型号不匹配"),
    ("Fair", "D2-Fair-S3-20261209-r4-userland-r2", "官方直连"),
    ("Fair", "D2-Fair-S3-20261209-relay-r3", "宿主中继／3 s"),
    ("Opt1", "D2-Opt1-S3-20261209-iktrace-r4", "宿主中继／3 s"),
    ("Opt1", "D2-Opt1-S3-20261209-iktrace-r5", "宿主中继／3 s"),
    ("Opt1", "D2-Opt1-S3-20261209-iktrace-direct-r6", "官方直连／3 s"),
    ("Opt1", "D2-Opt1-S3-20261209-ik24", "官方直连 / 24 s 候选"),
    ("Fair", "D2-Fair-S3-20261209-ik24", "宿主中继 / 24 s 候选"),
]
need = ["semantic-navigation", "grasp-object", "semantic-navigation", "place-object"]
prompt_sha = "3ea8071ee892525be10c9358e168814264a8926017d75fc4294444830d9a2dc9"

def matched(rows):
    valid = [s.get("skill_name") for s in rows if s.get("status") == "completed"]
    n = 0
    for item in valid:
        if n < 4 and item == need[n]:
            n += 1
    return n

def scalar(value, scale=1):
    return f"{value * scale:.2f}" if isinstance(value, (int, float)) else "—"

def datum(group, tag, profile):
    p = root / tag / "exp_a" / "result.json"
    if not p.is_file():
        return None
    j = json.loads(p.read_bytes()).get("s3_live_ai") or {}
    h, metering = j.get("physical") or {}, j.get("metering") or {}
    steps = [s for t in j.get("tasks") or [] for s in t.get("subtasks") or []]
    end = h.get("end_tote_pos_m") or []
    count = matched(steps)
    physical = h.get("sample_count", 0) > 0 and (h.get("max_tote_lift_m") or 0) >= 0.08
    physical = physical and len(end) == 3 and end[2] >= 0.16
    xy = h.get("end_place_err_xy_mm")
    physical = physical and isinstance(xy, (int, float)) and xy <= 180
    physical = physical and h.get("end_grippers_released") is True
    prompt = j.get("prompt", "")
    original = hashlib.sha256(prompt.encode("utf-8")).hexdigest() == prompt_sha
    passed = (j.get("status") == "completed" and count == 4 and physical and original
              and j.get("model") == "deepseek-flash" and metering.get("calls", 0) > 0)
    return {"group": group, "tag": tag, "profile": profile, "file": p.as_posix(),
            "data": j, "physical": h, "metering": metering, "passed": passed,
            "matched": count, "original": original}

known = {tag for _, tag, _ in stage_data}
for p in sorted(root.glob("D2-*-S3-20261209-ik24-*/exp_a/result.json")):
    tag = p.parent.parent.name
    group = "Fair" if tag.startswith("D2-Fair") else "Opt1"
    if tag not in known:
        stage_data.append((group, tag, "24 s warm repeat"))

seen = [x for x in (datum(*entry) for entry in stage_data) if x]
complete = {x["group"] for x in seen if x["passed"]}

def check_supplement(x):
    if x["passed"] or not x["original"] or x["data"].get("model") != "deepseek-flash":
        return None
    if x["metering"].get("calls", 0) < 1:
        return None
    folder = Path(x["file"]).parent
    for name in ("supplemental-followup-observation.json", "supplemental-observation.json"):
        p = folder / name
        if not p.is_file():
            continue
        r = json.loads(p.read_bytes())
        if r.get("workflow") != x["data"].get("workflow_id"):
            continue
        if r.get("outcome") != "terminal_workflow":
            continue
        wf = r["authoritative_workflow"]
        end = r["metrics"].get("end_tote_pos_m") or []
        m = r["metrics"]
        count = matched([{"skill_name": sk, "status": st} for sk, st in r["completed_phases"]])
        gate = (m.get("sample_count", 0) > 0 and (m.get("max_tote_lift_m") or 0) >= 0.08
                and len(end) == 3 and end[2] >= 0.16 and isinstance(m.get("end_place_err_xy_mm"), (int,float))
                and m["end_place_err_xy_mm"] <= 180
                and m.get("end_grippers_released") is True)
        accepted = r["workflow_status"] == "completed" and wf["status"] == "completed" and count == 4 and gate
        duration = None
        if wf.get("created_at") and wf.get("ended_at"):
            def iso(raw):
                value = re.sub(r"\.(\d+)", lambda m: "." + m.group(1)[:6].ljust(6,"0"), raw)
                return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
            duration = (iso(wf["ended_at"]) - iso(wf["created_at"])).total_seconds()
        return {"path": p.as_posix(), "data": r, "duration": duration, "count": count,
                "passed": accepted, "trial": x}
    return None

supplements = [s for s in map(check_supplement, seen) if s]
expanded = complete | {s["trial"]["group"] for s in supplements if s["passed"]}
print("Physically accepted in original window:", ", ".join(sorted(complete)))
print("Physically accepted including extended observations:", ", ".join(sorted(expanded)))
for x in seen:
    print(x["tag"], x["data"].get("status"), x["matched"], x["physical"].get("max_tote_lift_m"), x["passed"])
if not args.write and args.output is None:
    raise SystemExit(0)
now = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
lines = [
    "# DeepSeek Flash 自然语言搬运三组复验报告",
    "",
    f"记录时间为 {now}。原脚本观察窗内完整验收 {len(complete)}/3 组，计入扩展观察后完整验收 {len(expanded)}/3 组。",
    "",
    "## 各组原始结果",
    "",
    "| 组与配置 | Workflow | 达成阶段 | 提案 s | 首动 s | 观测 s | 抬升 mm | 落点误差 mm | 模型调用／Token | 物理验收 |",
    "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |",
]
for x in seen:
    j,h,m = x["data"],x["physical"],x["metering"]
    text = str(j.get("status", "缺失")).replace("|","")
    duration = j.get("e2e_wct_s")
    if duration is None:
        duration = j.get("elapsed_s")
    match = str(x["matched"]) + "/4" if j.get("tasks") else "—"
    calls = f"{m['calls']} / {m.get('total_tokens', '—')}" if "calls" in m else "—"
    lines.append(f"| [{x['group']} {x['profile']}](../../../{x['file']}) | {text} | {match} | "
                 f"{scalar(j.get('ttfp_s'))} | {scalar(j.get('ttfm_s'))} | {scalar(duration)} | "
                 f"{scalar(h.get('max_tote_lift_m'),1000)} | {scalar(h.get('end_place_err_xy_mm'))} | "
                 f"{calls} | {'通过' if x['passed'] else '未通过'} |")
lines += ["", "「观测」对成功行表示完成时间。失败行可能止于提案超时、人工结束或运行观察窗。",
          "型号不匹配或模型请求失败时，机器人执行未启动。空物理字段在表中记为「—」。", ""]
if supplements:
    lines += ["## 同一工作流的扩展观察", "",
              "| 组 | Workflow 终态 | 已完成阶段 | 运行时长 s | 抬升 mm | 落点误差 mm | 物理验收 |",
              "| --- | --- | ---: | ---: | ---: | ---: | --- |"]
    for s in supplements:
        r = s["data"]
        m = r["metrics"]
        gate = "通过" if s["passed"] else "未通过"
        lines.append(f"| [{s['trial']['group']}](../../../{s['path']}) | {r['workflow_status']} | {s['count']}/4 | "
                     f"{scalar(s['duration'])} | {scalar(m.get('max_tote_lift_m'), 1000)} | "
                     f"{scalar(m.get('end_place_err_xy_mm'))} | {gate} |")
    lines += ["", "时长从 Workflow 创建到终态。MuJoCo 补充采样为 5 Hz，原窗口的提案、首动和 Token 统计仍保留在上表。", ""]
supplement = work / "report-findings-draft.md"
if supplement.is_file():
    lines += [supplement.read_text().strip(), ""]
lines.append((work / "report-runbook-draft.md").read_text().strip())
report = args.output or Path("experiments/d2-history/实验记录/D2_DeepSeek三组自然语言搬运复验报告_20261209.md")
text = "\n".join(lines) + "\n"
assert not re.search(r"\bsk-[A-Za-z0-9_-]{16,}",text)
with report.open("x", encoding="utf-8") as destination:
    destination.write(text)
print(report)
