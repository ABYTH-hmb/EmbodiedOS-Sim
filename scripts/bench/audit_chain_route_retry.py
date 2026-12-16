"""Check the physical hold and the fresh replacement for a refused navigation command."""
from collections import Counter
from math import dist

MAX_FRAME_NS = 1_500_000_000

def audit_route_retry(events, host, trace):
    def identity(row, command):
        return (row[command], row["robot"], row["scene"], row["generation"])

    arrivals = Counter(identity(row, "command") for row in host)
    accepted = [g for g in events if g["allowed"] and g["boundary"] == "motion"]
    expected = Counter(identity(row, "reference") for row in accepted)
    matched = bool(accepted and expected == arrivals and all(n == 1 for n in arrivals.values())
                   and len({r["command"] for r in host}) == len(host)
                   and all(g.get("runtime_ack") and 0 < g.get("capture_to_host_command_ns", 0) <= MAX_FRAME_NS
                           for g in accepted))
    decisions = []
    for index, old in enumerate(events):
        if old["allowed"]:
            continue
        decision = dict(refused=old["reference"], verified=False)
        decisions.append(decision)
        if index + 1 == len(events):
            continue
        new = events[index + 1]
        same = all(old.get(key) is not None and old[key] == new.get(key) for key in
                   ("task", "boundary", "execution", "scene", "generation", "robot", "expected_generation", "sensor"))
        end_ns = new.get("host_arrival_ns", 0)
        start_ns = old["host_serve_ns"]
        samples = [r for r in trace if start_ns <= r["t_ns"] < end_ns]
        if len(samples) < 2:
            continue
        drift = max(dist(samples[0]["base_pos"], r["base_pos"]) for r in samples)
        check = (same and old["task"] == "FollowRoute" and old["boundary"] == "motion"
                 and old["sensor"] == "camera.depth" and old.get("mode") == new.get("mode") == "kernel"
                 and old["generation"] == old["expected_generation"]
                 and old.get("error_type") == "FrameRejected" and old["age_lower_ns"] > MAX_FRAME_NS
                 and old.get("hold_confirmed") and old["check_ns"] <= old["hold_begin_ns"] <= old["hold_end_ns"] < new["guest_request_ns"]
                 and old["reference"] != new["reference"] and old["invocation"] != new["invocation"]
                 and identity(old, "reference") not in arrivals and not old.get("runtime_ack") and not old.get("host_arrival_ns")
                 and new["allowed"] and new.get("runtime_ack") and new["age_upper_ns"] <= MAX_FRAME_NS
                 and new["sequence"] > old["sequence"] and new["sha256"] != old["sha256"]
                 and start_ns < new["host_capture_ns"] <= new["host_serve_ns"] <= end_ns
                 and not any(start_ns <= r["received_ns"] < end_ns for r in host)
                 and all(r["generation"] == old["generation"] and r["instance_id"] == old["scene"] for r in samples)
                 and drift <= 0.0001)
        decision.update(verified=bool(check), replacement=new["reference"], execution=old.get("execution"),
                        refused_age_ms=old["age_upper_ns"]/1e6, fresh_age_ms=new.get("age_upper_ns", 0)/1e6,
                        host_age_ms=new.get("capture_to_host_command_ns", 0)/1e6,
                        samples=len(samples), base_displacement_mm=drift*1000)
    verified = bool(matched and decisions and all(d["verified"] for d in decisions)
                    and all(g["buffer_released"] and (not g["allowed"] or g["age_upper_ns"] <= MAX_FRAME_NS)
                            for g in events))
    return dict(verified=verified, matched=matched, host_commands=len(host), decisions=decisions)
