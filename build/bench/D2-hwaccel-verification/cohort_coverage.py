"""Count planned trials with published evidence independently from physical success or failure."""
import json
import os
from pathlib import Path

BASE = Path("build/bench")
COHORTS = [("原生 Linux","L0-formal","L0-S3-pairs","L0-stock014-pilot-reconnect"),
           ("StarryOS Fair","D2-fair-formal","D2-fair-formal-pairs","D2-fair-fault-only-F2"),
           ("StarryOS Opt1","D2-opt1-formal","D2-opt1-formal-pairs","D2-opt1-fault-only-F2")]


def read(path):
    if not path.is_file():
        return {}
    return json.loads(path.read_text())


def reconnect_batches(base, tag):
    paths = [base / tag]
    # Only the exact group and numbered independent retry directories.
    for path in sorted(base.glob(tag + "-r*")):
        suffix = path.name[len(tag) + 2:]
        if suffix.isdigit() and int(suffix) >= 2:
            paths.append(path)
    return [path / "result.json" for path in paths if (path / "result.json").is_file()]


def injected_executions(rows):
    ids = [r["execution_id"] for r in rows if r.get("disconnected")]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate injection evidence for an execution")
    return len(ids)


def check(name, tag, pair_tag, reconnect_tag):
    directory = BASE / tag
    summary = read(directory / "summary.json")
    cases = {}
    def cell(label, observed, planned):
        cases[label] = dict(observed=observed, planned=planned)
    for condition, title in (("idle","空载"),("s4","强干扰")):
        atomic = summary.get("A", {}).get(condition, {})
        abilities = dict(atomic.get("abilities", {}), **summary.get("A_extra", {}).get(condition, {}))
        cell("A 七类能力 "+title, sum(min(v["n"],30) for v in abilities.values()), 210)
        cell("A 单段导航 "+title, atomic.get("nav_n",0), 10)
        cell("B 固定搬运 "+title, summary.get("B",{}).get(condition,{}).get("n",0), 10)
        paired = read(BASE/(pair_tag+"-"+condition)/"result.json").get("pairs",[])
        submitted = sum(1 for p in paired if p.get("load_verified") and len(p.get("rounds",[]))==2 and all(r.get("submitted") for r in p["rounds"]))
        cell("B 连续两箱 "+title, submitted, 5)
        visual = "exp_c" if condition=="idle" else "exp_c_resident_load"
        vision = summary.get(visual,{})
        cell("C 取帧与定位 "+title,vision.get("vision_n",0) if vision.get("load_verified") else 0,10)
        raw=read(directory/visual/"result.json").get("freshness_gate",{})
        modes = ["none","user","kernel"] if tag=="D2-opt1-formal" else ["none","user"]
        for gate in modes:
            rows=raw.get(gate,{}).get("samples",[])
            cell("C 过期帧 "+gate+" "+title,len(rows) if vision.get("load_verified") else 0,10)
        direct=read(directory/"exp_d_resident_direct/result.json").get("platform",{}).get(condition,{})
        if condition=="s4" and not direct.get("interference_receipt",{}).get("verified"):
            repeat=read(directory/"exp_d_resident_direct-r2/result.json").get("platform",{}).get(condition,{})
            if repeat.get("interference_receipt",{}).get("verified"):
                direct=repeat
        valid=condition=="idle" or direct.get("interference_receipt",{}).get("verified")
        cell("D 三路并发 "+title,len(direct.get("samples",[])) if valid else 0,90)
        cell("E 运动控制 "+title,summary.get("E",{}).get(condition,{}).get("n",0),10)
    wrist=directory/"exp_e_single_wrist_s4"
    witness=read(wrist.with_name(wrist.name+"-background")/"result.json")
    wrist_rows=read(wrist/"result.json").get("rows",[])
    load_ok=witness.get("parallel_activity_observed") and witness.get("last_heartbeat_age_s",1e6)<30
    cell("E 强干扰单关节连续定位",sum(bool(r.get("submitted") and r.get("measured_samples")) for r in wrist_rows) if load_ok else 0,30)
    cell("F 空载停止、重复请求及非法参数",summary.get("F",{}).get("n",0),10)
    cell("F 携物停止",sum(bool(r.get("clock",{}).get("request_ns") and r.get("motion_started_before_stop")) for r in read(directory/"exp_f/loaded-stop/result.json").get("rounds",[])),10)
    f4=BASE/(tag+"-F4-ambiguous")
    retry=f4.with_name(f4.name+"-r2")
    if (retry/"result.json").is_file():
        f4=retry
    f4_rows=read(f4/"result.json").get("rows",[])
    cell("F 含糊指令",sum("未配置 API Token" not in str(r.get("error","")) for r in f4_rows),10)
    cell("F 实际断线重连",injected_executions([row for batch in reconnect_batches(BASE, reconnect_tag) for row in read(batch)["rows"]]),10)
    return dict(group=name, formal_directory=tag, complete_cells=sum(v["observed"]>=v["planned"] for v in cases.values()),
                planned_cells=len(cases), cells=cases)


def collect():
    return [check(*spec) for spec in COHORTS]


def save():
    cohorts=collect()
    path=Path(__file__).with_name("cohort-coverage.json")
    tmp=path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(dict(all_requested_trials_recorded=all(c["complete_cells"]==c["planned_cells"] for c in cohorts),
                               cohorts=cohorts),indent=2,ensure_ascii=False))
    os.replace(tmp,path)
    return cohorts


if __name__=="__main__":
    for cohort in save():
        print(cohort["group"],cohort["complete_cells"],"/",cohort["planned_cells"])
