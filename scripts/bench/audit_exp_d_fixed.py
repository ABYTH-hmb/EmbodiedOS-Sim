"""Audit the fixed guest's original single transport without inventing a natural-language workflow."""
import json
from pathlib import Path
import sys
import audit_carry_windows, audit_fixed_dispatch, audit_full_s4, audit_jaw_transport, audit_lift_stream
import audit_load_preflight, audit_placement_feedback, audit_placement_timeline, audit_retained_buffers
import audit_single_frame_commit, audit_trajectory_clock, exp_d_metrics
from audit_carry_windows import persist, read


def fixed_audits(root):
    spec = read(root.parent/"D2-opt2-integration"/"ce-validation"/"jobs"/(root.name+".json"))
    assert spec["kind"] == "mixed" and not spec["formal"]
    assert read(root/"exp_a/scene-release.json")["guest_released"]
    facts = read(root/"fixed-result.json")
    raw = read(root/"result.json")["loads"][spec["load"]]["rounds"][0]
    events = [json.loads(z) for z in (root/"ability-invocations.jsonl").read_text().splitlines()]
    steps = raw["steps"]
    ids = [s["execution_id"] for s in steps if s.get("execution_id")]
    workflows = {e["workflow"] for e in events if e["execution"] in ids}
    assert len(workflows) == 1
    gate = read(root/"gate-during-transport.json")
    data = read(root/"transport-mechanisms.json")
    scene = read(root/"formal-start.json")["scene"]
    # Keep direct fixed skill calls separate from chat traces. A null workflow stays null.
    box = root/"fixed-window"
    box.mkdir(exist_ok=True)
    for name, src in [("ability-invocations.jsonl","ability-invocations.jsonl"),
                      ("gate-window.json","gate-during-transport.json"),
                      ("feedback-window.json","feedback-during-transport.json"),
                      ("scheduler-window.json","scheduler-during-transport.json"),
                      ("control-period-verification.json","control-period-verification.json")]:
        link = box/name
        if (root/src).is_file():
            if not link.is_symlink():
                link.symlink_to("../"+src)
            assert link.samefile(root/src)
    persist(box/"before.json",dict(counters=data["before"], generation=raw["generation"], scene=scene))
    persist(box/"after.json",data["after"])
    persist(box/"design-qualification.json",dict(source="fixed direct calls",formal=False,
            execution_ids=ids, workflow=next(iter(workflows)), scene_ids=[scene], generations=[raw["generation"]]))
    traj, = (root/"trajectories").glob("*.jsonl")
    checks = {}
    errors = {}
    def run(path, fn):
        try:
            value = fn()
            persist(path,value)
            checks[path.stem] = value.get("verified", value.get("transport_verified", value.get("consistent")))
        except Exception as exc:
            import traceback
            errors[path.stem] = dict(error=type(exc).__name__,frames=[(Path(f.filename).name,f.lineno)
                                       for f in traceback.extract_tb(exc.__traceback__)])
    for task in ("SetOpening","CloseUntilContact","LiftHeldObject","Release"):
        run(box/(task+".json"), lambda: audit_jaw_transport.audit(box, task))
    run(box/"preflight.json",lambda:audit_load_preflight.audit(box))
    run(box/"lift-stream.json",lambda:audit_lift_stream.audit(box))
    run(box/"periods.json",lambda:audit_carry_windows.periods(box,spec["group"]=="Opt1+Opt2",fixed=True))
    run(box/"clock.json",lambda:audit_trajectory_clock.inspect(traj))
    run(box/"deadlines.json",lambda:exp_d_metrics.audit(root))
    for name, fn in [("buffer-interval-audit",audit_retained_buffers.audit),
                     ("fixed-dispatch-audit",audit_fixed_dispatch.audit),
                     ("single-frame-commit-audit",audit_single_frame_commit.audit),
                     ("placement-timeline",audit_placement_timeline.inspect_trial),
                     ("placement-feedback-audit",audit_placement_feedback.audit),
                     ("s4-overlap",audit_full_s4.audit)]:
        if spec.get("control_only") and name in ("buffer-interval-audit","s4-overlap"):
            continue
        run(root/(name+".json"),lambda:fn(root))
    print(json.dumps(dict(checks=checks, errors=errors),ensure_ascii=False))
    return checks, errors


if __name__ == "__main__":
    fixed_audits(Path(sys.argv[1]))
