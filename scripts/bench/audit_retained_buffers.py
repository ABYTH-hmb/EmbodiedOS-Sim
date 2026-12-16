"""Recompute per-skill buffer pressure from guest leases, host sampling times and device counters."""
import argparse
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def audit(trial):
    result = read(trial / "fixed-result.json")
    pressure = trial / "background-buffer"
    records = [json.loads(line) for line in (pressure / "samples.jsonl").read_text().splitlines()]
    first = read(pressure / "start.json")["first_qualified"]
    end = read(pressure / "end.json")
    release = end["last"]
    required = ("result.json", "transport-mechanisms.json", "vision-during-transport.json",
                "gate-during-transport.json")
    missing = [name for name in required if not (trial / name).is_file()]
    if missing or not end.get("released"):
        return dict(trial=trial.name, formal=False, strict_s4=False, verified=False,
                    flow_verified=result.get("passed"), physical_pass=result.get("physical_pass"),
                    missing=missing, release_acknowledged=bool(end.get("released")),
                    last_phase=release.get("phase"), last_attempts=release.get("attempts"),
                    last_rejections=release.get("edquot"), last_held_bytes=release.get("held_bytes"),
                    samples_available=len(records))
    device = read(trial / "transport-mechanisms.json")
    def delta(key):
        return device["after"][key] - device["before"][key]
    raw = read(trial / "result.json")["loads"][result["load"]]["rounds"][0]
    handles = set(first["handles"])
    held_bytes = len(handles) * first["unit_bytes"]
    objects = {o["handle"]: o for o in release.get("objects", [])}
    times = [r["host_received_ns"] for r in records]
    account = all(r["attempts"] == r["acquired"] + r["edquot"] for r in records)
    closed = bool(end["released"] and records[-1] == release and release.get("phase") == "released"
                  and release["acquired"] == release["released"] == len(handles)
                  and release["held_bytes"] == 0 and set(objects) == set(release["closed"]) == handles
                  and len({o["lease"] for o in objects.values()}) == len(handles)
                  and all(o["capacity"] == 1048576 for o in objects.values()))
    samples = [r for r in records if r["phase"] == "holding" and r["host_received_ns"] >= first["host_received_ns"]]
    stable = bool(samples and handles and all(r["owner_pid"] == first["owner_pid"] and r["task_class"] == 3
                  and set(r["handles"]) == handles and r["held_bytes"] == held_bytes and r["released"] == 0 for r in samples))
    chronological = all(a < b for a, b in zip(times, times[1:]))
    progressing = all(b["attempts"] >= a["attempts"] and b["edquot"] >= a["edquot"]
                      for a, b in zip(records, records[1:]))
    reuse = first.get("reuse_pending", False)
    sources = [o.get("source_number") for o in objects.values()]
    staged_ok = None
    if reuse:
        staged_ok = bool(len(handles) == 2 and len(sources) == 2 and None not in sources
                         and len(set(sources)) == len(handles)
                         and all(r.get("staged_frames") == len(handles) + 1 for r in samples + [release]))
    def window(start, stop):
        active = [r for r in samples if start <= r["host_received_ns"] <= stop]
        return dict(samples=len(active),new_rejections=active[-1]["edquot"]-active[0]["edquot"] if active else 0,
                    max_gap_s=max((b-a for a,b in zip([start]+[r["host_received_ns"] for r in active],
                                  [r["host_received_ns"] for r in active]+[stop])),default=0)/1e9)
    steps = []
    for step in raw["steps"]:
        begin, stop = step["submit_monotonic_ns"], step["terminal_observed_monotonic_ns"]
        steps.append(dict(skill=step["skill_name"],execution=step["execution_id"],elapsed_s=(stop-begin)/1e9,
                          **window(begin,stop)))
    start, stop = raw["steps"][0]["submit_monotonic_ns"], raw["steps"][-1]["terminal_observed_monotonic_ns"]
    pressure_window = window(start,stop)
    scope = first["host_received_ns"] <= start < stop <= release["host_received_ns"]
    errors = {k:delta("buffer_"+k) for k in ["quota_rejects","reject_owner","reject_capacity"]}
    # Guest EDQUOT counts include warm-up and drain. Per-step counts use samples strictly within the skill.
    all_rejects = release["edquot"]
    reconciled = sum(errors.values()) == all_rejects
    no_leak = delta("buffer_used_background") == delta("buffer_objects") == delta("buffer_closing_objects") == 0
    foreground = len(read(trial/"vision-during-transport.json")) + sum(bool(g.get("buffer_handle")) for g in read(trial/"gate-during-transport.json"))
    imports_ok = delta("buffer_imported_objects") == foreground + len(handles)
    return dict(trial=trial.name, formal=False, strict_s4=False,physical_pass=result["physical_pass"], flow_verified=result["passed"],
                verified=bool(closed and stable and scope and account and reconciled and no_leak and imports_ok and chronological and progressing and (not reuse or staged_ok)
                              and steps and all(s["samples"]>=2 and s["new_rejections"]>0 for s in steps)),
                reuse_pending=reuse,staged_frames=release.get("staged_frames"),source_numbers=sources,
                staged_inputs_verified=staged_ok,chronological=chronological,counts_monotone=progressing,
                pid=first["owner_pid"],handles=sorted(handles),held_bytes=held_bytes,unique_leases=len({o["lease"] for o in objects.values()}),
                samples_in_window=pressure_window["samples"],max_sample_gap_s=pressure_window["max_gap_s"],
                rejections_in_window_lower_bound=pressure_window["new_rejections"],all_guest_rejections=all_rejects,
                kernel_rejections=errors,closed=closed,balanced_at_end=no_leak,stable_observed_identity=stable,accounted_imports=imports_ok,
                image_and_gate_imports=foreground,background_imports=len(handles),total_imports=delta("buffer_imported_objects"),steps=steps)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    data=audit(args.trial)
    if args.save:
        dest=args.trial/"buffer-interval-audit.json"
        tmp=dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
        tmp.replace(dest)
    print(json.dumps(data,ensure_ascii=False))
