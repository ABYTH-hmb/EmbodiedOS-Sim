"""Bound native transport mode intervals from job-end receipts. No simulation or guest writes."""
from pathlib import Path
import argparse
from collections import Counter
import hashlib
import json
from audit_carry_windows import persist


def read(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(x) for x in path.read_text().splitlines()]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def observations(feedback, native, ctl, ids):
    """Timestamps in this function are guest monotonic nanoseconds."""
    periods = [r for r in native if r["scope"] == "control_period"]
    samples = [(g, x) for g in feedback for x in g["samples"]]
    count = len(periods)
    require(count == len(samples) == len(ctl["data"]) == ctl["matched"] > 0,
            "Missing or duplicated control periods")
    out = []
    for i, ((g, sample), job, link) in enumerate(zip(samples, periods, ctl["data"])):
        require(job["begun"] and job["ended"] and link["execution"] in ids, "Unverified period")
        require(all(g[k] == job[k] == link[k] for k in ("task", "invocation", "tid"))
                and g["pid"] == job["pid"] and g["loop"] == job["loop"], "Period identity")
        require(job["release_ns"] == link["release_ns"] == sample["release_ns"]
                and link["start_ns"] == sample["start_ns"] and link["finish_ns"] == sample["finish_ns"]
                and job["start_ns"] <= sample["start_ns"] <= sample["finish_ns"] <= job["end_ns"],
                "Unmatched period timestamps")
        if i:
            require(periods[i-1]["end_ns"] <= job["start_ns"], "Overlapping period ordering")
        mode = sample.get("mode_after_job")
        if mode is None:
            continue
        require(mode in (0, 1, 2) and g["task"] == "VerifyToolLoad", "Unsupported mode source")
        # managed_cycles records end_ns immediately before JOB_END. observe_mode
        # reads the mode after JOB_END, then timestamps deadline - remaining.
        # Allow 2 ns for the two rounded seconds-to-nanoseconds conversions.
        lower = job["end_ns"]
        upper = g["load_deadline_ns"] - sample["remaining_ns"] + 2
        require(lower <= upper and (i+1 == count or upper <= periods[i+1]["start_ns"]),
                "Mode read outside period boundary")
        out.append(dict(period=i+1, execution=link["execution"], task=job["task"],
                        invocation=job["invocation"], tid=job["tid"], mode=mode,
                        extending=sample["recovery_observation"], lower_ns=lower, upper_ns=upper))
    return out


def bracket(rows, before, after, active_ns):
    entries = after["mode_switches"] - before["mode_switches"]
    require(entries >= 0 and before["mode"] == 0, "Unknown starting mode")
    if entries == 0:
        require(after["mode"] == 0 and not any(z["mode"] for z in rows),
                "Counter and mode evidence disagree")
        return dict(state="not_triggered", hi_ns_bounds=[0, 0], episodes=[], observed_entries=0)
    episodes = []
    last, last_period = 0, 0
    open_window = None
    seen = 0
    for row in rows:
        m = row["mode"]
        adjacent = row["period"] == last_period + 1
        if m != last:
            if m == 1:
                seen += 1
                open_window = dict(enter=row) if adjacent and last == 0 else None
            elif m == 2 and last == 1 and adjacent and open_window:
                open_window["recovering"] = row
            elif m == 0 and last == 2 and adjacent and open_window and "recovering" in open_window:
                open_window["normal"] = row
                episodes.append(open_window)
                open_window = None
            else:
                open_window = None
        if not adjacent and open_window:
            open_window = None
        last, last_period = m, row["period"]
    complete = seen == entries == len(episodes) and after["mode"] == 0
    if complete:
        end = episodes[-1]["normal"]
        require(end["lower_ns"] <= after["last_switch_ns"] <= end["upper_ns"],
                "Final kernel switch outside the observed range")
        for e in episodes:
            a, b = e["enter"], e["recovering"]
            e["hi_ns_bounds"] = [b["lower_ns"] - a["upper_ns"], b["upper_ns"] - a["lower_ns"]]
            require(0 < e["hi_ns_bounds"][0] <= e["hi_ns_bounds"][1], "Inverted interval")
        duration = [sum(e["hi_ns_bounds"][i] for e in episodes) for i in range(2)]
        require(duration[1] <= active_ns, "Mode duration inconsistent with measured transport")
    else:
        duration = None
    return dict(state="bounded" if complete else "incomplete", observed_entries=seen,
                hi_ns_bounds=duration, episodes=episodes,
                hi_fraction_of_host_wct_estimate=[n/active_ns for n in duration] if duration else None)


def pressure_evidence(root, event):
    """The browser uses host time. Only join it using causal receipt order."""
    def samples(name):
        return lines(root/("background-" + name)/"samples.jsonl")
    buffers, batches, browser = samples("buffer"), samples("planning"), samples("browser")
    enter, recover, normal = (event[k] for k in ("enter", "recovering", "normal"))
    lower = upper = 0
    covered = (buffers[0]["guest_ns"] <= enter["lower_ns"] and
               buffers[-1]["guest_ns"] >= recover["upper_ns"])
    for a, b in zip(buffers, buffers[1:]):
        inc = b["edquot"] - a["edquot"]
        require(inc >= 0 and b["guest_ns"] >= a["guest_ns"], "Discontinuous pressure stream")
        if a["guest_ns"] >= enter["upper_ns"] and b["guest_ns"] <= recover["lower_ns"]:
            lower += inc
        if a["guest_ns"] <= recover["upper_ns"] and b["guest_ns"] >= enter["lower_ns"]:
            upper += inc
    rejected = [j for b in batches for j in b.get("admission_rejections", [])
                if enter["upper_ns"] <= j["denied_ns"] <= recover["lower_ns"]]
    resumed = [j for b in batches for j in b.get("events", [])
               if j.get("submitted_ns", 0) >= normal["upper_ns"] and j.get("terminal")==3 and j.get("reaped")]
    # A sample timestamped in the guest after the upper LO bound was received
    # by the host no earlier than the actual LO transition.
    marker = min((r["host_received_ns"] for r in batches + buffers
                  if r["guest_ns"] >= normal["upper_ns"]), default=None)
    pages = [r for r in browser if marker is not None and r["host_request_ns"] >= marker and r["ok"]]
    progress = {}
    if pages:
        for key in ("status", "snapshot", "glb", "fullBytes"):
            progress[key] = next((r["host_received_ns"] for r in pages[1:]
                                  if r["sample"][key] > pages[0]["sample"][key]), None)
    observed = bool(progress and all(progress.values()))
    return dict(buffer_edquot_count_bounds=[lower,upper] if covered else None,buffer_reason="not attributed by EDQUOT alone",
                background_denial_reports_in_hi=len(rejected),jobs_submitted_and_finished_after_lo=len(resumed),
                post_lo_host_marker_ns=marker, post_marker_browser_progress_ns=progress,
                browser_activity_after_lo=observed, recovery_latency_from_browser_ns=None)


def audit(root):
    job = read(root.parent/"D2-opt2-integration"/"ce-validation"/"jobs"/(root.name+".json"))
    require(job["kind"]=="mixed" and read(root/"exp_a/scene-release.json")["guest_released"],
            "Not a closed mixed trial")
    result = read(root/"fixed-result.json")
    require(result["physical_pass"] and result["unique_four_executions"] and result["policy_verified"],
            "Review failed trial separately")
    require(not read(root/"fixed-window/clock.json")["requires_review"], "Clock review required")
    status = read(root/"transport-mechanisms.json")
    before, after = status["before"], status["after"]
    require(before == read(root/"fixed-window/before.json")["counters"]
            and after == read(root/"fixed-window/after.json"), "Counter boundaries differ")
    require(before["ablation"]==after["ablation"]==job["policy_mask"], "Policy changed")
    fields = ("mode_switches", "jobs_completed", "jobs_over_budget", "jobs_over_suppressed",
              "jobs_cpu_caliber", "jobs_wall_fallback", "buffer_quota_rejects", "buffer_reject_owner")
    delta = {k:after[k]-before[k] for k in fields}
    require(min(delta.values())>=0, "Counter regression")
    raw = read(root/"result.json")["loads"][job["load"]]["rounds"][0]
    ids = [s["execution_id"] for s in raw["steps"]]
    require(len(set(ids))==len(ids)==4 and all(ids), "Incomplete execution set")
    rows = []
    if job["group"] == "Opt1+Opt2":
        ctl = read(root/"control-period-verification.json")
        require(ctl["verified"] and ctl["balanced"] and ctl["matched"]==delta["jobs_completed"]
                and delta["jobs_wall_fallback"]==0, "Missing kernel job accounting")
        rows = observations(read(root/"feedback-during-transport.json"),
                            read(root/"scheduler-during-transport.json"), ctl, ids)
    else:
        require(job["group"]=="Opt2" and delta["jobs_completed"]==0,
                "Unexpected control jobs for independent group")
    exposure = bracket(rows, before, after, round(raw["wct_s"]*1e9))
    if job["load"]=="S4" and exposure["state"]=="bounded":
        require(read(root/"s4-overlap.json")["verified"], "Unverified pressure")
        for event in exposure["episodes"]:
            event["service"] = pressure_evidence(root, event)
    return dict(trial=root.name, policy=job["policy"], group=job["group"], load=job["load"],
                formal=job["formal"], diagnostic_included=False, execution_ids=ids,
                deltas=delta, observed_mode_counts=dict(Counter(str(r["mode"]) for r in rows)),
                terminal_mode=after["mode"], last_full_recovery_ns=after["recovery_latency_ns"],
                transport_wall_s=raw["wct_s"], exposure=exposure, observations=rows,
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    arg = parser.parse_args()
    record = audit(arg.trial)
    persist(arg.trial/"fixed-window/mode-bounds.json", record)
    print(record["trial"], record["exposure"]["state"], record["exposure"]["hi_ns_bounds"])
