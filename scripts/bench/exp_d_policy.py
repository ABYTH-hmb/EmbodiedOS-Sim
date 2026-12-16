"""Run one policy per fresh native guest. Diagnostic overload is explicitly outside the transport clocks."""
import errno
import hashlib
import json
from pathlib import Path
import time

from s4_buffer_host import GuestPressure

MASKS = {"full": 0, "cs": 1, "cm": 2, "ca": 4}


def snapshot(client):
    before = time.monotonic_ns()
    status = client.get_embodied_status()["counters"]
    return dict(before_ns=before, after_ns=time.monotonic_ns(), counters=status)


class Policy(GuestPressure):
    program = "exp_d_policy_guest.py"

    def __init__(self, guest, trial, client, variant, arm):
        self.arm = arm
        self.flag = MASKS[variant]
        self.directory_name = "policy-select" if arm else "policy-after-transport"
        self.client = client
        self.samples = {}
        super().__init__(guest, trial)

    def probe_bytes(self):
        return super().probe_bytes() + f"\nrun({self.arm!r}, {self.flag})\n".encode()

    def qualified(self, data):
        phase = data["phase"]
        try:
            obs = snapshot(self.client)
        except Exception as exc:
            obs = dict(error=type(exc).__name__)
        self.samples[phase] = obs
        with (self.directory/(phase+".json")).open("x") as f:
            json.dump(obs, f, indent=2)
        return phase == "released"

    def fully_released(self, last):
        expected = self.flag if self.arm else 0
        obs = self.samples["released"].get("counters", {})
        return (obs.get("ablation") == expected == last["flag"] and
                last["mode"] == obs.get("mode") == obs.get("registered") == obs.get("accel_used_slots") == 0)


def select(guest, trial, client, spec):
    assert spec["policy_mask"] == MASKS[spec["policy"]]
    for filename, digest in spec["policy_sources"].items():
        assert hashlib.sha256(Path(filename).read_bytes()).hexdigest() == digest
    original = snapshot(client)
    with (trial/"policy-initial.json").open("x") as f:
        json.dump(original, f, indent=2)
    assert all(original["counters"][k] == 0 for k in ("ablation", "mode", "registered", "accel_used_slots"))
    with Policy(guest, trial, client, spec["policy"], True):
        pass


def postflight(guest, trial, client, spec, before, after):
    flag = spec["policy_mask"]
    assert before["ablation"] == after["ablation"] == flag
    result = dict(scope="post-transport diagnostic only", formal=False, policy=spec["policy"], mask=flag,
                  transport_mode_entries=after["mode_switches"]-before["mode_switches"],
                  transport_overruns=after["jobs_over_budget"]-before["jobs_over_budget"],
                  transport_closed_ns=time.monotonic_ns())
    with Policy(guest, trial, client, spec["policy"], False) as test:
        pass
    samples = [json.loads(x) for x in (test.directory/"samples.jsonl").read_text().splitlines()]
    rows = {s["phase"]: s for s in samples}
    checks = {}
    for i, (name, mode) in enumerate([("overload", 1), ("recovering", 2), ("normal", 0)]):
        row = rows[name]
        obs = test.samples[name]["counters"]
        levels = (0,0,0) if flag == 1 else (2,1,0)
        accepted = [True, True, levels[i] != 2, levels[i] == 0 or flag == 2]
        checks[name] = {
            "mode": row["mode"] == row["end_mode"] == obs["mode"] == mode,
            "link": obs["degrade_level"] == levels[i] and obs["ablation"] == flag,
            "registered": obs["registered"] == 1,
            "owner_quota": (row["quota"] > 0 if levels[i] == 0 else row["quota"] == -errno.EDQUOT),
            "jobs": [r[0] for r in row["jobs"]] == ([1], [1,1,1,2], [2,2,2,0])[i],
        }
        for key in ("create", "imported"):
            checks[name][key] = len(row[key]) == 4 and all(
                x > 0 if ok else x == -errno.EDQUOT for x, ok in zip(row[key], accepted))
    end = test.samples["released"]["counters"]
    delta = {k:end[k]-after[k] for k in ("jobs_completed","jobs_over_budget","mode_switches",
                                         "buffer_quota_rejects","buffer_reject_owner","buffer_imported_objects")}
    checks["end"] = dict(complete=delta["jobs_completed"]==9, overload=delta["jobs_over_budget"]==1,
                         entries=delta["mode_switches"]==1, cleared=end["mode"]==end["ablation"]==end["registered"]==0,
                         recovery=end["recovery_latency_ns"]>0, drained=all(end[k]==after[k] for k in
                         ("buffer_objects","buffer_used_background","buffer_used_control","buffer_used_inference","buffer_used_sensor","accel_used_slots")))
    result.update(checks=checks, delta=delta, recovery_ns=end["recovery_latency_ns"],
                  passed=all(all(x.values()) for x in checks.values()))
    with (trial/"policy-diagnostic.json").open("x") as f:
        json.dump(result, f, indent=2)
    return result
