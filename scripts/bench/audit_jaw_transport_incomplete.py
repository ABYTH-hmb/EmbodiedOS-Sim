"""Preserve pre-frame failures in loaded-stop audits. Never grant credit without a gate."""
from audit_jaw_transport import audit as original_audit, events, read


def audit(box, task="CloseUntilContact"):
    if task not in ("CloseUntilContact", "SetOpening", "LiftHeldObject", "Release"):
        raise ValueError("Unknown gripper action")
    gates = [g for g in read(box / "gate-window.json")
             if g["task"] == task and g["boundary"] == "motion"]
    required = {"age_upper_ns", "host_capture_ns", "generation", "scene", "sequence"}
    if all(required <= g.keys() for g in gates):
        return original_audit(box, task)
    # The command ID alone is only a diagnostic correlation. A missing frame
    # identity cannot prove actual ownership or a successful physical action.
    root = box.parent
    commits = events(root / "clearance-commit-receipts.jsonl")
    host = events(root / "host-command-receipts.jsonl")
    actions = events(box / "ability-invocations.jsonl")
    rows = []
    for g in gates:
        ref = g["reference"]
        cmd = [c for c in host if c.get("command") == ref]
        tx = [c for c in commits if c.get("command") == ref]
        terminal = [a for a in actions if a["event"] == "action.terminal"
                    and a["ability_task"] == task and a["invocation_id"] == g["invocation"]]
        age = g.get("age_upper_ns")
        rows.append(dict(command=ref, invocation=g["invocation"],
                         execution=terminal[0]["execution"] if len(terminal) == 1 else None,
                         missing=sorted(required - g.keys()), frame=g.get("sequence"),
                         error_type=g.get("error_type"), error_site=g.get("error_site"),
                         status=terminal[0]["status"] if len(terminal) == 1 else None,
                         age_upper_ms=None if age is None else age / 1e6,
                         gate_allowed=g.get("allowed"), hold_confirmed=g.get("hold_confirmed"),
                         commit_count=len(tx), physical_count=len(cmd),
                         accepted=False, verified=False))
    return dict(trial=root.name, box=box.name, task=task, logical_commands=len(gates),
                results=rows, reason="incomplete_gate_receipt", verified=False)
