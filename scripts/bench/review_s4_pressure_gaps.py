"""Acknowledge missing in-window pressure evidence without changing a formal score."""
import argparse
import hashlib
import json
from pathlib import Path

from register_s4_route import rows_for


def read(path):
    return json.loads(path.read_text())


def require(ok):
    if not ok:
        raise ValueError("Incomplete or changed original formal block, manual review required")


def receipt(work, spec):
    return work / "ce-validation/reviews" / (spec["directory"]+"-pressure-gaps.json")


def check(work, spec):
    require(spec.get("formal") and spec["option"] in ("--s4-capture-block","--s4-candidates-block"))
    kind = spec["option"][5:-6]
    ability = {"capture":"CaptureRGBD","candidates":"GenerateCandidates"}[kind]
    target = work.parent / spec["directory"]
    verdict, end, release = [read(target / name) for name in
                             ("priority-verdict.json", kind+"-only-result.json", "exp_a/scene-release.json")]
    require(verdict["directory"] == target.name and verdict["group"] == spec["group"]
            and verdict["passed"] is False and verdict["phase"] == "needs_review"
            and verdict["scene_released"] and release["guest_released"] and release["scene_released"])
    require(end["submitted"] and end["passed"] is False and end["calls"] == 30 and end["ability"] == ability)
    out = work.parent / end["block_directory"]
    block = read(out / (kind+"-block.json"))
    config = read(out / "registered.json")
    require(config["calls"] == 30 and config["formal"] and config["ability"] == ability
            and block["passed"] is False and block["formal"] and block["api_verified"]
            and block["group"] == spec["group"] and block["ability"] == ability)
    rows = rows_for(target, out, spec, block, True)
    cell, = [c for c in read(work/"formal-matrix.json")["formal_cells"] if c["experiment"] == "A/S1"
             and c["case"] == ability and c["group"] == spec["group"] and c["load"] == "S4"]
    require(rows == read(out/"formal-original-calls.json") == cell["trials"] and
            len(rows) == len(block["calls"]) == len(block["call_pressure_windows"]) ==
            cell["attempted"] == cell["target"] == 30 and cell["missing"] == 0)
    require(all(len({r[key] for r in rows}) == 30 for key in ("invocation","framework_task")))
    gaps = []
    for i, (row, window) in enumerate(zip(rows, block["call_pressure_windows"]),1):
        require(row["submitted"] and row["functional_verified"] and row["block_verified"] and row["terminal_file"]
                and row["group_round"] == i and row["invocation"] == window["invocation"]
                and row["host_call_begin_ns"] == window["begin_ns"] < window["end_ns"] == row["host_call_end_ns"]
                and row["passed"] == row["all_four_sampled_inside"] == window["verified"])
        samplers = window["samplers"]
        require(set(samplers) == {"cpu","planning","buffer","browser"}
                and all(x.get("owner_stable") and x["bracketed"] for x in samplers.values()))
        absent = {name:s["witness_ns"] for name,s in samplers.items() if not s["inside"]}
        require(bool(absent) == (not row["passed"]))
        if absent:
            gaps.append(dict(index=i, invocation=row["invocation"], begin_ns=window["begin_ns"],
                             end_ns=window["end_ns"], missing=absent))
    require(0 < len(gaps) == cell["failed"] == 30-cell["passed"] < 30)
    data = json.dumps([spec, verdict, end, release, block, config, rows], sort_keys=True).encode()
    return dict(directory=target.name, group=spec["group"], ability=ability, failed=gaps,
                action="retain_failed_calls_advance_without_replay", sha256=hashlib.sha256(data).hexdigest())


def reviewed(work, spec):
    path = receipt(work, spec)
    return path.is_file() and read(path) == check(work, spec)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("trial")
    parser.add_argument("--accept-failures", type=int, nargs="+", help="Reviewed original indices, no replacements")
    args = parser.parse_args()
    spec, = [r for r in read(args.work / "s4-priority-order.json")["runs"] if r["directory"] == args.trial]
    result = check(args.work, spec)
    if args.accept_failures:
        from audit_carry_windows import persist
        require([g["index"] for g in result["failed"]] == args.accept_failures)
        persist(receipt(args.work, spec), result)
        require(reviewed(args.work, spec))
    print(json.dumps(result))
