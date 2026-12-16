"""Summarize independent Fair repeat attempts separately from the formal paired cohort."""
from pathlib import Path
import json

BENCH = Path("build/bench")
CASES = [
    ("原有部署，延长回执观察", "D2-fair-S4-reconciliation-repeat-r1"),
    ("新部署，原服务", "D2-fair-isolated-runtime-S4-r1"),
    ("新部署，等待机器人就绪", "D2-fair-isolated-runtime-handoff-S4-r1"),
]


def load(path):
    return json.loads(path.read_text())


def link(path):
    return f"[记录](../{path})"


def cell_text(value):
    return str(value).replace("|", "／").replace("\n", " ").strip()


def lines():
    table = []
    resources = []
    for label, tag in CASES:
        base = BENCH / tag
        pair_file = base / "result.json"
        pairs = load(pair_file).get("pairs", []) if pair_file.is_file() else []
        verified = {p["pair"]: p for p in pairs}
        for raw_file in sorted(base.glob("pair-*/round-*/result.json")):
            pair = int(raw_file.parent.parent.name.split("-")[-1])
            index = int(raw_file.parent.name.split("-")[-1])
            raw = load(raw_file)["s3_live_ai"]
            pair_data = verified.get(pair, {})
            rounds = pair_data.get("rounds", [])
            trial = rounds[index - 1] if len(rounds) >= index else {}
            status = trial.get("status") or raw.get("status")
            xy = trial.get("xy_mm") if trial.get("strict_success") else None
            xy_text = f"{xy:.3f}" if xy is not None else "—"
            elapsed = trial.get("e2e_s") if trial else raw.get("e2e_wct_s")
            time_text = f"{elapsed:.2f}" if elapsed is not None else "缺测"
            qualification = "待整对核对"
            if pair_data:
                qualification = f"同期干扰{'已核验' if pair_data.get('load_verified') else '未核实'}，平台连续性{'已核验' if pair_data.get('uninterrupted') else '未核实'}"
            reason = "、".join(cell_text(t["reason"]) for t in raw.get("tasks", []) if t.get("reason"))
            states = [t.get("status") for parent in raw.get("tasks", []) for t in parent.get("subtasks", [])]
            source = link(raw_file)
            audit_file = raw_file.with_name("observation-audit.json")
            if audit_file.is_file():
                audit = load(audit_file)
                states = audit["last_logged_steps"]
                time_text = f"{audit['observation_wall_s']:.2f}（观测时长）"
                status = "观测中断，终态缺测"
                reason = (f"已确认提交。读取工作流时连接重置，最后一次状态变更为抓箱中。"
                          f"同一场景 {audit['trajectory_samples']} 个样本中双爪同时接触 {audit['dual_contact_samples']} 次")
                source += "、" + link(audit_file)
            table.append(f"| {label} | {pair}/{index} | {cell_text(status)} | {states.count('completed')}/{len(states)} | {time_text} | {xy_text} | {reason or '—'} | {qualification} | {source} |")
        trace = base / "host-resources.jsonl"
        if trace.exists() and (base / "deployment.json").is_file() and pairs:
            samples = [json.loads(v) for v in trace.read_text().splitlines() if v.strip()]
            def values(section,key):
                return [r[section][key]/1024 for r in samples if key in r.get(section,{})]
            resident = values("physics","VmRSS")
            swapped = values("physics","VmSwap")
            available = values("free_kib","MemAvailable")
            if resident and swapped and available:
                resources.append(f"{label}采样 {len(samples)} 次。物理进程常驻内存峰值 {max(resident):.1f} MiB、换出峰值 {max(swapped):.1f} MiB，宿主可用内存最低 {min(available):.1f} MiB。{link(trace)}")
    if not table:
        return []
    return ["","### Fair 强干扰独立复测的逐箱结果","",
            "每对沿用设计稿的同一条 DeepSeek 搬运指令并提交两次。四步依次为空载导航、抓箱、携箱导航、放箱。耗时从提交指令计起，仅在箱体通过物理验收后报告落点误差。下表中的补测单独计数，正式五对的原始分母保留。","",
            "| 部署条件 | 对/箱 | 观测终态 | 已完成步骤 | 耗时（秒） | 落点误差（毫米） | 任务回执中的原因 | 整对核验 | 原始记录 |",
            "|---|---:|---|---:|---:|---:|---|---|---|",*table,"",*resources,""]
