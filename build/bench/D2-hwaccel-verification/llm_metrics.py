"""Summarize actual provider metering and first-plan acceptance for the specified S3 cohorts."""
import json
import re
from pathlib import Path
from statistics import median
import subprocess
import sys

BENCH=Path("build/bench")
WORK=Path(__file__).parent


def subtask_durations(sample, path):
    tasks = [st for t in sample.get("tasks",[]) for st in t.get("subtasks",[])]
    if not path.is_file() or [t.get("skill_name") for t in tasks] != ["semantic-navigation","grasp-object","semantic-navigation","place-object"]:
        return None
    state = {t["id"]:{} for t in tasks}
    for line in path.read_text(errors="replace").splitlines():
        marker = re.search(r"\+(\d+(?:\.\d+)?)s\].*?\|st=(.*)",line)
        if marker is None:
            continue
        for item in marker[2].split(","):
            ident,_,value=item.partition(":")
            if ident in state:
                state[ident].setdefault(value,float(marker[1]))
    points=[state[t["id"]] for t in tasks]
    if any("running" not in v or "completed" not in v or v["completed"]<v["running"] for v in points):
        return None
    return [round(v["completed"]-v["running"],3) for v in points]


def summary_lines():
    for install in ("install","recovery-install-1"):
        root=Path("/tmp/eos-linux014-qualified")/install
        for db in sorted(root.glob("data*/semantic.db")):
            subprocess.run([sys.executable,str(WORK/"first_plan.py"),"linux","--db",str(db)],capture_output=True,check=True)
    header=["","### 首轮计划与模型用量","","一次通过要求一条用户指令产生的第一份计划直接生成可审批的第一版，并与已批准的计划编号一致。核对计划中是否明确引用本场景机器人、蓝色箱体、目标槽位，以及实际工作流使用的机器人编号。表中另列三个编号均作为结构化字段值出现的次数；有的计划在文字摘要中指定机器人。抓取和放置成败另由轨迹判定。模型词元是平台统计的输入和输出文本单位，调用包括生成计划及后续编排任务。每轮保留原始计量，缺少计量的轮次单列。","","| 平台 | 指令与工况 | 首轮计划一次通过 / 可核验 | 三个编号均有结构化值 / 可核验 | 有计量 / 提交 | 每箱模型调用中位数 | 输入词元合计 | 输出词元合计 | 数据 |","|---|---|---:|---:|---:|---:|---:|---:|---|"]
    rows=[]
    stage_rows=[]
    for name,short,pair in [("原生 Linux","L0-design-short","L0-S3-pairs"),("Fair","D2-fair-KVM-design-short","D2-fair-formal-pairs"),("Opt1","D2-opt1-KVM-design-short","D2-opt1-formal-pairs")]:
        for label,directory,pattern in [("原句单箱",short,"round-*/result.json"),
                                       ("连续两箱，空载",pair+"-idle","pair-*/round-*/result.json"),
                                       ("连续两箱，强干扰",pair+"-s4","pair-*/round-*/result.json")]:
            dest=BENCH/directory
            files=sorted(dest.glob(pattern))
            if not files:
                continue
            observations=[]
            for f in files:
                s=json.loads(f.read_text()).get("s3_live_ai") or {}
                if not s.get("conversation_id"):
                    continue
                exact=f.with_name("first-plan-validity.json")
                evidence=json.loads(exact.read_text()) if exact.exists() else None
                met=s.get("metering") or {}
                if not (met.get("per_run") and met.get("calls",0)>0):
                    met={}
                observations.append(dict(result=str(f.relative_to(dest)),conversation=s["conversation_id"],
                                         plan=evidence, e2e_s=s.get("e2e_wct_s"), plan_s=s.get("ttfp_s"),
                                         observed_step_durations_s=subtask_durations(s,f.with_name("runner.log")), metering={k:met[k] for k in ("calls","prompt_tokens","completion_tokens","total_tokens") if k in met}))
            if not observations:
                continue
            audits=[x["plan"] for x in observations if x["plan"] is not None]
            meters=[r["metering"] for r in observations if r["metering"]]
            valid=sum(bool(a["first_plan_valid"]) for a in audits)
            structured=sum(bool(a.get("structured_references")) and all(a["structured_references"].values()) for a in audits)
            mcall=f"{median(r['calls'] for r in meters):g}" if meters else "缺测"
            pt=f"{sum(r['prompt_tokens'] for r in meters):,}" if meters else "缺测"
            ct=f"{sum(r['completion_tokens'] for r in meters):,}" if meters else "缺测"
            saved=dest/"llm-evidence.json"
            saved.write_text(json.dumps(dict(submitted=len(observations),first_plan_checked=len(audits),first_plan_valid=valid,observations=observations),indent=2))
            observed=[e for e in observations if e["observed_step_durations_s"] and e["e2e_s"] is not None]
            if observed:
                duration=" | ".join(f"{median(values):.1f}" for values in zip(*(q["observed_step_durations_s"] for q in observed)))
                longest=max(observed,key=lambda e:e["e2e_s"])
                longest_stages="、".join(f"{x:.1f}" for x in longest["observed_step_durations_s"])
                log=dest/Path(longest["result"]).with_name("runner.log")
                stage_rows.append(f"| {name} | {label} | {len(observed)} | {duration} | {longest['e2e_s']:.1f} | {longest_stages} | [最慢试次日志](../{log}) |")
            rows.append(f"| {name} | {label} | {str(valid)+'/'+str(len(audits)) if audits else '待核验'} | {str(structured)+'/'+str(len(audits)) if audits else '待核验'} | {len(meters)}/{len(observations)} | {mcall} | {pt} | {ct} | [逐轮记录](../{saved}) |")
    if stage_rows:
        rows.extend(["","### 自然语言工作流的四个阶段各耗时多久","","从同一轮日志中读取每个子任务首次显示 running（正在执行）和 completed（完成）的时间差。此时段包含子任务内部的模型调用、代理和物理执行。计时精度受工作流状态轮询间隔影响。仅纳入四个子任务都记录了两个状态的轮次。前四个阶段列为中位数，最慢一箱另列整轮时长及该箱四段时长，单位均为秒。","","| 平台 | 工况 | 有效箱数 | 空载导航 | 抓箱 | 携箱导航 | 放箱 | 最慢一箱总时长 | 该箱四段耗时 | 依据 |","|---|---|---:|---:|---:|---:|---:|---:|---|---|",*stage_rows])
    return header+rows+[""] if rows else []
