"""Audit requests issued by the native Studio tab wholly inside each foreground skill."""
import argparse
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def audit(trial):
    folder = trial / "background-browser"
    identity = read(folder / "identity.json")["identity"]
    start = read(folder / "start.json")
    end = read(folder / "end.json") if (folder/"end.json").is_file() else {}
    samples = [json.loads(line) for line in (folder / "samples.jsonl").read_text().splitlines()]
    original = read(trial / "result.json")
    run, = next(iter(original["loads"].values()))["rounds"]
    identity_ok = bool("Edg/" in identity["userAgent"] and identity["edgePid"] > 0 and identity["scripts"] > 0
                       and identity["targetId"] and identity["origin"].startswith("http://127.0.0.1:"))
    keys = ("snapshot", "status", "glb", "streamBytes", "fullBytes")
    chain = [start] + samples + ([end] if end.get("sample") else [])
    ordered = all(a["host_request_ns"] <= a["host_received_ns"] < b["host_request_ns"] and
                  a["sample"]["pageMs"] < b["sample"]["pageMs"] and
                  all(a["sample"][k] <= b["sample"][k] for k in keys) for a,b in zip(chain,chain[1:]))
    details = []
    for step in run["steps"]:
        rows = [r for r in samples if step["submit_monotonic_ns"] <= r["host_request_ns"] and
                r["host_received_ns"] <= step["terminal_observed_monotonic_ns"]]
        delta = {k:rows[-1]["sample"][k]-rows[0]["sample"][k] if len(rows)>1 else 0 for k in keys}
        details.append(dict(skill=step["skill_name"], execution=step["execution_id"], samples=len(rows),
                            progress=delta, verified=bool(step["ok"] and min(delta[k] for k in
                            ("snapshot","status","streamBytes"))>0)))
    # A broken tab may never return its final sample. Keep the last real totals and
    # mark the interval incomplete so the physical and kernel receipts can still be read.
    totals = end.get("sample") or (samples[-1]["sample"] if samples else start["sample"])
    checked_power = folder/"host-power-event.json"
    power = read(checked_power) if checked_power.exists() else None
    ended = end.get("host_request_ns", 0)
    checks = dict(native_document=identity_ok, ordered=ordered, errors_absent=not totals["errors"],
                  complete_models=totals["glb"] - start["sample"]["glb"] >= 2,
                  closed=end.get("closed",False) and end.get("process_exit")==0 and not end.get("sampling_error"),
                  windows_continuous=power is None or (power.get("verified") and power.get("uninterrupted")),
                  full_window=bool(run["steps"] and start["host_received_ns"] < run["steps"][0]["submit_monotonic_ns"]
                                   and ended > run["steps"][-1]["terminal_observed_monotonic_ns"]),
                  four_steps=len(details)==4 and len({s["execution"] for s in details if s["execution"]})==4
                             and all(s["verified"] for s in details))
    return dict(verified=all(checks.values()), checks=checks, trial=trial.name, formal=False, strict_s4=False,
                identity=identity, steps=details, totals=totals)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    result=audit(args.trial)
    if args.save:
        dst=args.trial/"browser-interval-audit.json"
        temp=dst.with_suffix(".audit.tmp")
        temp.write_text(json.dumps(result,indent=2)+"\n")
        temp.replace(dst)
    print(json.dumps(result))
    raise SystemExit(0 if result["verified"] else 1)
