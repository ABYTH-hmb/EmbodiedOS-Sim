"""Read-only integrity and coverage checks for the published D2 experiment results."""
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "experiments/d2-history/实验数据"
FIRST = ARCHIVE / "d2-first-three"
NEW = ARCHIVE / "d2-opt2-matched"
W = NEW / "D2-opt2-integration"
F2 = W / "ce-validation/reviews/matched-pilot-drop-v1"
GROUPS = ("Opt2", "Opt1+Opt2")


def check(condition, subject):
    if not condition:
        raise ValueError("Archive mismatch: " + str(subject))


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def member(root, name):
    path = (root / name).resolve()
    check(root.resolve() in path.parents, name)
    return path


def checksums(base):
    seen = set()
    for line in (base / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ", 1)
        check(name not in seen and digest(member(base, name)) == expected, name)
        seen.add(name)
    files = {p.relative_to(base).as_posix() for p in base.rglob("*.json")}
    check(files == {name for name in seen if name.endswith(".json")}, base)
    print(base.name, len(files), "JSON files verified")


def verify_history():
    sys.path.insert(0, str(ROOT / "build/bench/D2-hwaccel-verification"))
    import cohort_coverage

    cohort_coverage.BASE = FIRST
    actual = cohort_coverage.collect()
    official = read(FIRST / "D2-hwaccel-verification/cohort-coverage.json")
    check(official["all_requested_trials_recorded"] and actual == official["cohorts"], "historical results")
    check([r["complete_cells"] for r in actual] == [23, 23, 25], "historical coverage")
    for row in actual:
        check(all(v["planned"] == v["observed"] for v in row["cells"].values()), row["group"])
        print(row["group"], row["complete_cells"], "conditions")
    return {k: v["planned"] for k, v in actual[-1]["cells"].items()}


def verify_terminal(cell, trial, index, number):
    directory = trial["directory"]
    root = member(NEW, directory)
    path = member(NEW, index["terminal"])
    check(path.parent == root and index["directory"] == directory, path)
    for k in ("group", "case", "load", "variant"):
        check(index[k] == cell[k], (k, directory))
    check(int(index["round"]) == number, directory)
    check(index["verdict"] == ("pass" if trial["passed"] else "fail"), directory)
    check(trial.get("formal") is not False, directory)
    payload = read(path)
    if trial.get("evidence"):
        check(path.name == trial["evidence"], path)
        check(payload["formal"] and payload["submitted"] and payload["input_condition"] == "design-verbatim", path)
        check(payload["group"] == cell["group"] and payload["pair"] == number, path)
        check(payload["passed"] == trial["passed"], path)
    elif path.name == "formal-original-calls.json":
        check(payload.count(trial) == 1, path)
    else:
        check(payload == trial, path)


def verify_f2(trials):
    check(len(trials) == 20, "F2")
    workflows = set()
    actions = []
    injected = 0
    for t in trials:
        root = member(NEW, t["directory"])
        trace = read(root / "pilot-reconnect.json")
        marker = read(F2 / ("after-%02d.json" % t["index"]))
        check(marker["result"] == digest(root / "result.json"), root)
        check(marker["review"] == digest(F2 / (root.name + "-reviewed.json")), root)
        check(t["workflow"] == marker["workflow"], root)
        workflows.add(t["workflow"])
        if t["injected"]:
            injected += 1
            check(t["passed"] and len(t["executions"]) == 4, root)
            actions.extend(t["executions"])
            grasp = t["executions"][1]
            check(trace["workflow_id"] == t["workflow"] and trace["execution_rows"] == [grasp], root)
            check(trace["disconnected"] and trace["reconnected"] and trace["same_execution_completed"], root)
            check(trace["duplicate_violations"] == 0 and trace["map_tote_within_5mm"], root)
            check(t["max_lift_m"] >= 0.08 and min(t["held_s"], t["released_s"]) >= 1, root)
            check(t["final_xy_mm"] <= 5 and all(t["checks"].values()), root)
        else:
            check(not t["passed"] and not t["executions"] and t["index"] == 13, root)
            check(t["reconnect_s"] is None and not trace["disconnected"], root)
    check(injected == 19 and len(workflows) == 20 and len(set(actions)) == len(actions) == 76, "F2 bindings")
    print("F2: 20 submissions, 19 injections, 76 distinct execution IDs")


def verify_matched(goals):
    path = W / "formal-matrix.json"
    matrix = read(path)
    check(matrix["profile"] == "matched-cohort-v1" and not matrix["diagnostic_in_formal_denominator"], path)
    check(digest(path) == read(W / "formal-coverage-audit.json")["matrix_sha256"], path)
    check(digest(path) == read(F2 / "completed.json")["matrix"] == read(F2 / "final-audit-v1.json")["matrix"], path)
    with (NEW / "rounds.csv").open(encoding="utf-8", newline="") as handle:
        index = list(csv.DictReader(handle))
    check(len(index) == 1410 and len(matrix["formal_cells"]) == 76, "rounds.csv")
    i = 0
    faults = []
    statistics = {g: Counter() for g in GROUPS}
    weighted = {g: Counter() for g in GROUPS}
    keys = set()
    for cell in matrix["formal_cells"]:
        group = cell["group"]
        key = (group, cell["case"], cell["load"], cell["variant"])
        check(key not in keys, key)
        keys.add(key)
        rows = cell["trials"]
        check(len(rows) == cell["attempted"] == cell["target"] and cell["missing"] == 0, key)
        passes = sum(t["passed"] for t in rows)
        check(cell["passed"] == passes and cell["failed"] == len(rows) - passes, key)
        statistics[group].update({"passed": passes, "failed": len(rows) - passes})
        if cell["historical_cell"]:
            weighted[group][cell["historical_cell"]] += len(rows) * cell.get("requests_per_round", 1)
        else:
            check(cell["case"] == "DeepSeek Flash 单箱" and len(rows) == 5, key)
        numbers = set()
        for trial in rows:
            number = trial.get("group_round", trial.get("pair"))
            verify_terminal(cell, trial, index[i], number)
            i += 1
            numbers.add(number)
        check(numbers == set(range(1, cell["target"] + 1)), key)
        if cell["case"].startswith("F2 "):
            faults.extend(rows)
    check(i == len(index), "terminal count")
    for group, expected in zip(GROUPS, ((664, 41), (653, 52))):
        counts = statistics[group]
        check((counts["passed"], counts["failed"]) == expected and dict(weighted[group]) == goals, group)
        print(group, "705 recorded", counts["passed"], "passed", counts["failed"], "failed")
    verify_f2(faults)


def main():
    for base in (FIRST, NEW):
        checksums(base)
    verify_matched(verify_history())
    print("D2 archive verified")


if __name__ == "__main__":
    main()
