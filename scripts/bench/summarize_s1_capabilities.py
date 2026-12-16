"""Summarize the registered idle S1 sensor and clamp calls from their per-invocation evidence."""
import argparse
from datetime import datetime
import json
from pathlib import Path
from statistics import median

def read(path):
    return json.loads(path.read_text())

def summarize(work):
    matrix = read(work / "formal-matrix.json")
    specs = {}
    for name in ("s1-sensor-order", "s1-gripper-order"):
        for row in read(work / (name + ".json"))["calls"]:
            key = row["group"], row["ability"], row["group_round"]
            if key in specs:
                raise ValueError(f"Duplicate preregistered slot {key}")
            specs[key] = row
    invocations = set()
    cells = []
    for cell in matrix["formal_cells"]:
        group, ability = cell["group"], cell["case"]
        if cell["load"] != "idle" or (group, ability, 1) not in specs:
            continue
        rows = []
        for trial in cell["trials"]:
            key = group, ability, trial["group_round"]
            directory = work.parent / trial["directory"]
            result, api, native = (read(directory / (name + ".json")) for name in ("result", "api", "native"))
            if any(result[field] != value for field, value in specs[key].items()) or result != trial:
                raise ValueError(f"Order or matrix mismatch {directory}")
            inv = result["invocation"]
            if inv in invocations or inv != api["debug"]["invocation_id"] or result["framework_task"] != api["debug"]["framework_task_id"]:
                raise ValueError(f"Invocation mismatch {directory}")
            invocations.add(inv)
            with (directory / "trajectory.jsonl").open() as points:
                measured_samples = sum(1 for line in points if line.strip())
            if measured_samples != result["trajectory_samples"] or result["status"] != api["status"]:
                raise ValueError(f"Missing samples or mismatched API terminal {directory}")
            before, after = native["before"], native["after"]
            imports = after["buffer_imported_objects"] - before["buffer_imported_objects"]
            if "buffer_imports" in result and imports != result["buffer_imports"]:
                raise ValueError(f"Buffer counter mismatch {directory}")
            rows.append(dict(pair=result["pair"], route_pair=result["route_pair"], group_round=result["group_round"],
                             passed=result["passed"], status=api["status"], directory=trial["directory"], invocation=inv,
                             api_ms=1000*api["elapsed_s"], client_ms=1000*result["wall_s"], buffer_imports=imports,
                             registered_callbacks=len(native.get("receipts", {}).get("scheduler", native.get("scheduler", []))),
                             host_commands=result["host_commands"], trajectory_samples=measured_samples))
        passed = [r for r in rows if r["passed"]]
        if (len(rows), len(passed), len(rows)-len(passed)) != (cell["attempted"], cell["passed"], cell["failed"]):
            raise ValueError(f"Count mismatch for {group} {ability}")
        cells.append(dict(group=group,ability=ability,target=cell["target"],attempted=len(rows),passed=len(passed),
                          failed=len(rows)-len(passed),missing=cell["target"]-len(rows),
                          guest_blocks=len(set(r["route_pair"] for r in rows)),
                          api_ms_median_passed=median(r["api_ms"] for r in passed) if passed else None,
                          client_ms_median_passed=median(r["client_ms"] for r in passed) if passed else None,
                          buffer_imports=sum(r["buffer_imports"] for r in rows),
                          callbacks=sum(r["registered_callbacks"] for r in rows),host_commands=sum(r["host_commands"] for r in rows),
                          trials=rows))
    return dict(observed=datetime.now().astimezone().isoformat(), formal=True, cells=cells)

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    summary=summarize(args.work)
    if args.save:
        dest=args.work/"s1-capability-summary.json"
        temp=dest.with_suffix(".summary.tmp")
        temp.write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n")
        temp.replace(dest)
    print(json.dumps([dict(group=c["group"],ability=c["ability"],attempted=c["attempted"],passed=c["passed"],missing=c["missing"])
                      for c in summary["cells"]],ensure_ascii=False))
