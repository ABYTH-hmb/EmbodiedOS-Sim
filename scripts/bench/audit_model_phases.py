"""Read only numeric, credential-free model transport markers from one native guest."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

PATTERN = re.compile(
    rb"D2_MODEL_PHASE id=(\d+) phase=(begin|connection|written|first_byte|headers|transport_error) "
    rb"value=(\d+) us=(\d+) unix_ns=(\d{18,20})(?=\r?\n)"
)


def audit(trial):
    if trial.name.startswith("D2-formal-design-chain-s4-"):
        from run_matched_s4_carry import check
        work = trial.parent / "D2-opt2-integration"
        assert check(work, json.loads((work / "ce-validation/jobs" / (trial.name + ".json")).read_text()))
    elif not re.fullmatch(r"D2-qual-(?:carry|idlecarry)-[a-z0-9-]+", trial.name):
        raise ValueError("Expected a registered carry qualification")
    storage = json.loads((trial / "seed-storage.json").read_text())
    server = storage["measurement_modules"]["semantic-server"]
    if not server["fresh_connections"]:
        raise ValueError("Guest does not contain the measured transport")
    guest = Path("/tmp") / ("eos-" + trial.name[3:])
    groups = defaultdict(list)
    with (guest / "run/serial.log").open("rb") as inp:
        for line in inp:
            for match in PATTERN.finditer(line):
                request, phase, value, us, stamp = match.groups()
                groups[int(request)].append(dict(phase=phase.decode("ascii"), value=int(value),
                                                 elapsed_us=int(us), guest_unix_ns=int(stamp)))
    calls = []
    for num, events in sorted(groups.items()):
        pairs = [(x["phase"], x["value"]) for x in events]
        end = events[-1]
        parent = events[0]["value"] if events[0]["phase"] == "begin" else None
        known = [("begin", parent), ("connection", 0), ("written", 1), ("first_byte", 0), ("headers", 200)]
        calls.append(dict(id=num, retry_of=parent or None, new_connection=pairs.count(("connection", 0)) == 1 and
                          not any(k == "connection" and v != 0 for k,v in pairs),
                          verified_headers=pairs == known, last_phase=end["phase"], events=events))
    counts = []
    for box in sorted(trial.glob("box-??")):
        raw = box/"transport/round-01/result.json"
        if raw.is_file():
            ai = json.loads(raw.read_text()).get("s3_live_ai", {})
            counts.append(dict(box=box.name, workflow=ai.get("workflow_id"), status=ai.get("status"),
                               metered_calls=ai.get("metering", {}).get("calls")))
    seen = len(calls)
    return dict(trial=trial.name, guest_server=server["after"], requests=seen, boxes=counts,
                contiguous=bool(seen and sorted(groups) == list(range(1, seen + 1))),
                retries=[(c["id"],c["retry_of"]) for c in calls if c["retry_of"]],
                fresh=sum(c["new_connection"] for c in calls),
                header_200=sum(c["verified_headers"] for c in calls),
                transport_errors=sum(c["last_phase"] == "transport_error" for c in calls),
                requests_with_multiple_writes=[c["id"] for c in calls if
                                               sum(e["phase"] == "written" for e in c["events"]) > 1],
                calls=calls)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("--save", type=Path)
    opts = parser.parse_args()
    report = audit(opts.trial)
    if opts.save:
        with opts.save.open("x") as f:
            json.dump(report, f, indent=2)
    print(json.dumps({k: v for k, v in report.items() if k != "calls"}))
