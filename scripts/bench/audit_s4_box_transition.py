"""Read the host-monotonic interval between two adjacent S4 natural-language boxes.

Does not change the preregistered verdict, scene, guest or experiment queue.
"""
import argparse
import json
import sys
from pathlib import Path

from audit_full_s4 import common_activity
from formal_design_s3_idle import same_guest
from native_s4_design_chain import pressure_streams


def read(path):
    return json.loads(path.read_text())


def trajectory_edge(box, last):
    path = box / "transport/round-01/s3-trajectory.jsonl"
    with path.open("rb") as f:
        if not last:
            return json.loads(f.readline())
        f.seek(max(0, path.stat().st_size-65536))
        lines = f.read().splitlines()
        return json.loads(lines[-1])


def boundaries(trial):
    sys.path.insert(0, str(trial.parent / "D2-hwaccel-verification"))
    first, second = (trial / f"box-{index:02}" for index in (1, 2))
    receipt = "design-box.json" if trial.name.startswith("D2-formal-design-chain-s4-") else "design-qualification.json"
    before = read(first / "identity-before.json")
    after = read(first / "identity-after.json")
    next_id = read(second / "identity-before.json")
    start = read(trial / "formal-start.json")
    assert start["load"] == "S4" and start["guest_pid"] == before["platform"]["platform_id"]
    assert read(first / receipt)["terminal"] == "completed"
    assert read(first / "s4-box-audit.json")["verified"]
    assert all(read(folder / "background-map-check.json")["verified"] for folder in (first,second))
    a, b = trajectory_edge(first, True), trajectory_edge(second, False)
    assert a["instance_id"] == b["instance_id"] == start["scene"]
    assert a["generation"] == before["platform"]["generation"] == after["platform"]["generation"]
    assert b["generation"] == next_id["platform"]["generation"] == a["generation"]+1
    lo, hi = a["t_ns"], b["t_ns"]
    assert 0 < lo < hi
    assert same_guest(before,after) and same_guest(after,next_id)
    traces = pressure_streams(trial)
    active = common_activity(dict(execution_id=None,skill_name="inter_box_reset",
                                  submit_monotonic_ns=lo,terminal_observed_monotonic_ns=hi),traces)
    # Bracket each end with measured samples; a full download need not finish during a short reset.
    gaps, segment = {}, {}
    for name, rows in traces.items():
        left = max(i for i,r in enumerate(rows) if r["host_received_ns"] <= lo)
        right = min(i for i,r in enumerate(rows) if r.get("host_request_ns",r["host_received_ns"]) >= hi)
        band = rows[left:right+1]
        assert len(band) >= 2
        gap_ns = [y["host_received_ns"]-x["host_received_ns"] for x,y in zip(band,band[1:])]
        gaps[name] = dict(max_gap_s=max(gap_ns)/1e9,monotonic=min(gap_ns)>=0,
                          left_margin_s=(lo-band[0]["host_received_ns"])/1e9,
                          right_margin_s=(band[-1].get("host_request_ns",band[-1]["host_received_ns"])-hi)/1e9)
        segment[name] = band
    cpu = segment["cpu"]
    workers = [{w["worker"]:(w["pid"],w["tid"]) for w in r["workers"]} for r in cpu]
    plans = segment["planning"]
    mem = segment["buffer"]
    browser = segment["browser"]
    browser_monotonic = all(y["sample"]["pageMs"]>x["sample"]["pageMs"] and
                            all(y["sample"][key]>=x["sample"][key] for key in
                                ("snapshot","status","glb","streamBytes"))
                            for x,y in zip(browser,browser[1:]))
    checks = dict(guest=True,one_generation_advance=True,common_load_progress=active["verified"],
                  sample_order=all(v["monotonic"] for v in gaps.values()),
                  same_cpu_workers=len({r["pid"] for r in cpu})==1 and
                      all(w==workers[0] and len(w)==4 for w in workers),
                  same_planner=len({r["pid"] for r in plans})==1 and
                      len({e["tid"] for r in plans for e in r["events"]})==2,
                  memory_retained=len({(r["owner_pid"],tuple(r["handles"])) for r in mem})==1 and
                      all(r["unit_bytes"]==1048576 and r["held_bytes"]>0 and not r["released"] for r in mem),
                  no_browser_reset=browser_monotonic and all(r["ok"] and not r["sample"]["errors"] for r in browser))
    return dict(directory=trial.name,group=read(first/receipt)["group"],
                guest_pid=start["guest_pid"],pilot_processes=before["platform"]["pilot_processes"],
                generations=[a["generation"],b["generation"]],scene=start["scene"],
                host_interval_s=(hi-lo)/1e9,first_last_xyz=a["tote_pos"],second_initial_xyz=b["tote_pos"],
                first_last_contact=[a["left_contact"],a["right_contact"]],
                second_initial_contact=[b["left_contact"],b["right_contact"]],
                cpu_workers=workers[0],planner_pid=plans[0]["pid"],buffer_pid=mem[0]["owner_pid"],
                edge_pid=read(trial/"background-browser/identity.json")["identity"]["edgePid"],
                common=active,brackets=gaps,checks=checks,verified=all(checks.values()))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    report=boundaries(args.trial)
    text=json.dumps(report,indent=2)
    if args.save:
        dest=args.trial.parent/"D2-opt2-integration/ce-validation/reviews"/(args.trial.name+"-transition.json")
        if dest.exists():
            assert read(dest)==json.loads(text)
        else:
            with dest.open("x") as stream:
                stream.write(text+"\n")
    print(text)
