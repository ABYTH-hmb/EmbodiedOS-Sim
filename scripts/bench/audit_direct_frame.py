"""Verify in-flight depth images were read back from real managed kernel buffers."""
import argparse
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def audit(trial):
    gates = read(trial / "gate-during-transport.json")
    stats = read(trial / "transport-mechanisms.json")
    checked = []
    for gate in gates:
        if not gate.get("buffer_handle"):
            continue
        stamps = [gate[k] for k in ("guest_receive_ns", "buffer_begin_ns", "buffer_end_ns",
                                    "depth_validated_ns", "check_ns") if k in gate]
        good = (gate.get("buffer_path") == "sealed-fd" and gate["buffer_released"]
                and len(stamps) == 5 and stamps == sorted(stamps)
                and gate["size"] > 0 and len(gate["sha256"]) == 64 and gate["buffer_cpu_ns"] >= 0)
        checked.append(dict(invocation=gate["invocation"], task=gate["task"], verified=good,
                            delivered_ns=gate["guest_receive_ns"]-gate["guest_request_ns"],
                            local_validation_ns=gate["check_ns"]-gate["guest_receive_ns"],
                            buffer_ns=gate.get("buffer_end_ns",0)-gate.get("buffer_begin_ns",0),
                            buffer_cpu_ns=gate.get("buffer_cpu_ns")))
    result = read(trial/"fixed-result.json")
    delta = stats["after"]["buffer_imported_objects"] - stats["before"]["buffer_imported_objects"]
    return dict(verified=bool(result["physical_pass"] and result["vision_verified"] and checked
                              and len(checked)==len(gates) and all(r["verified"] for r in checked)
                              and result["buffer_imports"]==delta and delta >= len(gates)),
                measured_imports=delta, checked_gates=checked)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trial",type=Path)
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    evidence=audit(args.trial)
    if args.save:
        (args.trial/"direct-frame-audit.json").write_text(json.dumps(evidence,indent=2)+"\n")
    print(json.dumps(evidence))
    raise SystemExit(0 if evidence["verified"] else 1)
