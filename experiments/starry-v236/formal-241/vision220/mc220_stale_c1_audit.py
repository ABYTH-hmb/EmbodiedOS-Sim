"""Audit a completed isolated S4 same-frame qualification from original receipts.

The input is the trial directory name, not a PID. No requests are sent to a
robot. The audit never upgrades a failed measurement or writes formal scores.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
from audit_carry_windows import persist
from audit_full_s4 import common_activity
from native_s4_design_chain import pressure_streams

BENCH = Path("build/bench")
WORK = BENCH / "D2-opt2-integration"
QUEUE = WORK / "ce-validation"
OUT = QUEUE / "reviews/matched-vision-v1"


def read(f):
    return json.loads(f.read_text())


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def audit(name):
    assert __debug__ and name.startswith(("D2-qual-vision-stale-","D2-formal-vision-stale-")) and Path(name).name == name
    trial = BENCH / name
    row = read(QUEUE / "jobs" / (name + ".json"))
    receipt = read(QUEUE / "runs" / (name + ".json"))
    m = read(trial / "measurement.json")
    release = read(trial / "exp_a/scene-release.json")
    assert all(r["directory"] == name and r["formal"]==name.startswith("D2-formal-") for r in (row, receipt, m))
    assert row["load"] in ("S4","idle") and row["stale"] and row["controls"] == [row["variant"]]
    mode=row["variant"]
    assert mode in ("user","kernel") and row["delay_ms"]==2200 and row["limit_ms"]==1500
    folder=(trial/(mode+"-stale")).resolve()
    assert read(folder/"gate-policy.json")==dict(mode=mode,delay_task="LocateObject",delay_boundary="locate",delay_ms=2200)
    assert (row["solver_seconds"],row["vcpu"],row["mib"],row["batch_size"]) == (3,2,4096,24)
    assert receipt["passed"] == m["passed"] == (receipt["returncode"] == 0)
    assert all(sha(Path(f)) == h for f,h in row["source_sha256"].items())
    assert release["guest_released"] and release["scene_released"]
    t = read(trial / folder/"timing.json")
    c, = m["cases"]
    g, = read(trial / "gate-window.json")
    frames = read(trial / "vision-window.json")
    frame, = [r for r in frames if r["sensor"] == "camera.depth"]
    rgb, = [r for r in frames if r["sensor"] == "camera.rgb"]
    assert c["locate"] == g["invocation"] == t["invocation"]
    assert c["capture"] == g["capture_invocation"] == frame["invocation"] == rgb["invocation"] == t["capture"]["invocation_id"]
    assert g["published_artifact"] == frame["artifact"]
    assert g["capture_candidate"] == frame["candidate_id"] == t["capture"]["candidate_id"]
    for k in ("sequence","scene","robot","generation","host_capture_ns","host_serve_ns","guest_request_ns","guest_receive_ns","sha256","size"):
        assert g[k] == frame[k], k
    assert rgb["generation"] == frame["generation"] == m["generation"]
    assert g["published_handle"] and g["buffer_released"] and g["buffer_handle"]
    assert g["mode"]==t["mode"]==c["mode"]==mode and t["stale"] and c["stale"]
    assert g["task"]=="LocateObject" and g["boundary"]=="locate" and g["injected_ms"]==2200
    assert g["requested_capture"]==t["capture"]==read(folder/"capture-resolved.json")
    assert g["sequence"]==t["capture"]["sequence"] and g["published_sha256"]==frame["sha256"]
    assert g["expected_generation"]==frame["generation"]
    assert read(folder/"locate-input.json")["pending_capture_ref"]==dict(
        invocation_id=c["capture"],generation=frame["generation"])
    for role,task in (("capture","CaptureRGBD"),("locate","LocateObject")):
        assert read(folder/(task+"-submission.json"))["id"]==read(folder/(role+"-issued.json"))["id"]==c[role]
    assert g["check_ns"]-g["capture_latest_ns"]==g["age_lower_ns"]>=2_200_000_000
    assert g["age_upper_ns"]>=g["age_lower_ns"] and g["depth_validated_ns"]>=g["buffer_end_ns"]
    wait_ms=(g["check_ns"]-g["depth_validated_ns"])/1e6
    assert wait_ms>=2200
    age = g["host_serve_ns"] - g["host_capture_ns"]
    assert age >= 0 and g["guest_request_ns"]-age == g["capture_earliest_ns"]
    assert g["guest_receive_ns"]-age == g["capture_latest_ns"]
    assert g["check_ns"] - g["capture_earliest_ns"] == g["age_upper_ns"]
    assert g["allowed"] == (0 <= g["age_upper_ns"] <= 1_500_000_000)
    assert (t["vision_accepts"], t["vision_rejects"]) == ((int(g["allowed"]), int(not g["allowed"])) if mode=="kernel" else (0,0))
    assert not g["allowed"] and g["error_type"]=="FrameRejected"
    assert g["check_ns"]<=g["hold_begin_ns"]<=g["hold_end_ns"]
    assert c["hold_ms"]==(g["hold_end_ns"]-g["check_ns"])/1e6
    assert c["status"]=="failed" and g["hold_confirmed"] and not t["target_matches"]
    assert all(m["checks"][k] for k in ("no_commands","steady_base","balanced","drained","workers","continuous"))
    assert m["max_base_mm"] < .1 and c["samples"] > 0
    trace = [json.loads(line) for line in (trial / "trajectory.jsonl").read_text().splitlines() if line.strip()]
    assert trace and all(x["generation"] == frame["generation"] and x["instance_id"] == frame["scene"] for x in trace)
    displacement = 1000 * max(math.dist(x["base_pos"],trace[0]["base_pos"]) for x in trace)
    assert abs(displacement-m["max_base_mm"]) < 1e-6
    held=sum(1 for x in trace if t["begin_ns"]<=x["t_ns"]<=t["end_ns"] and x.get("in_hold"))
    assert held>0 and not t["position_m"] and not t["includes_planning"]
    assert not (trial/"host-command-receipts.jsonl").exists() or not (trial/"host-command-receipts.jsonl").read_text().strip()
    loaded=row["load"]=="S4"
    assert loaded == row["strict_s4_requested"] == row["buffer_witness"] == row["require_transfer_ready"]
    if loaded:
        actual = common_activity(dict(execution_id=c["locate"],skill_name="CaptureRGBD+LocateObject",
                submit_monotonic_ns=t["capture_begin_ns"], terminal_observed_monotonic_ns=t["end_ns"]), pressure_streams(trial))
        if row.get("buffer_witness"):
            from vision_buffer_samples import with_witnesses
            assert json.loads(json.dumps(actual)) == m["original_common"]
            actual = common_activity(dict(execution_id=c["locate"],skill_name="CaptureRGBD+LocateObject",
                    submit_monotonic_ns=t["capture_begin_ns"], terminal_observed_monotonic_ns=t["end_ns"]),
                    with_witnesses(trial,pressure_streams(trial)))
        assert json.loads(json.dumps(actual)) == m["common"]
        assert m["passed"] == (not g["allowed"] and actual["verified"] and c["verified"])
    else:
        power=read(trial/"host-power.json")
        assert power["verified"] and power["uninterrupted"] and not any(trial.glob("background-*"))
        assert m["common"] is None and m["original_common"] is None and not m["jobs"]
        assert m["passed"] == (not g["allowed"] and c["verified"])
    pilot = {n["invocation"]:n for n in read(trial / "pilot-vision-window.json")}
    a,z = pilot[c["capture"]],pilot[c["locate"]]
    points = [g["capture_earliest_ns"],g["guest_receive_ns"],a["framework_return"],a["query"],a["query_return"],
              a["before_terminal_save"],a["after_terminal_save"],z["producer_ready"],z["before_save"],z["after_save"],
              z["before_framework"],g["buffer_begin_ns"],g["check_ns"]]
    keys = "receive return_capture monitor query pre_save capture_save notification prepare locate_save launch locate_to_buffer buffer_to_check".split()
    times = dict(zip(keys,[(j-i)/1e6 for i,j in zip(points,points[1:])]))
    assert abs(sum(times.values())-g["age_upper_ns"]/1e6) < 1e-5
    sched = read(trial / "scheduler-window.json")
    detail = {}
    if row["side"] == "joint":
        first,second = sched
        assert first["invocation"] == c["capture"] and second["invocation"] == c["locate"]
        assert all(x["registered"] and x["unregistered"] for x in sched)
        detail = dict(capture_tail=(first["end_ns"]-g["guest_receive_ns"])/1e6,
            between=(second["start_ns"]-first["end_ns"])/1e6, locate_before_buffer=(g["buffer_begin_ns"]-second["start_ns"])/1e6)
    else:
        assert not sched
    detail_flags = {}
    if row.get("capture_terminal"):
        used = a.get("framework_completion_used")
        assert not z.get("framework_completion_used")
        if used is not None:
            assert a['query'] <= used <= a['query_return']
            capture = read(trial / folder/'capture.json')["debug"]
            assert capture["status"] == "succeeded" and capture["invocation_id"] == c["capture"]
            assert capture["task_name"] == "CaptureRGBD" and capture["framework_task_id"]
            candidates = capture["result"]["artifact_candidates"]
            assert len(candidates) == 2 and {r["candidate_id"] for r in candidates} == {frame["candidate_id"],rgb["candidate_id"]}
        detail_flags["capture_terminal_used"] = used is not None
        if loaded: detail_flags["original_samples"] = m["original_common"]["samples"]
        if loaded: detail_flags["original_pressure"] = m["original_common"]["verified"]
        if loaded: detail_flags["browser_progress"] = actual.get("browser")
    if row.get("depth_clock"):
        wire=frame['wire']
        points=[frame['guest_request_ns'],wire['request_begin'],wire['request_sent'],
                wire['response_headers'],wire['body_end'],frame['guest_receive_ns']]
        assert all(i<=j for i,j in zip(points,points[1:]))
        assert 0 < wire['host_frame_begin'] <= frame['host_serve_ns']
        assert read(trial/'wire-probe.json')['before']!=read(trial/'wire-probe.json')['after']
        detail_flags['depth_ms'] = dict(zip(
            ('prepare','send','headers','body','finish'),[(j-i)/1e6 for i,j in zip(points,points[1:])]))
        detail_flags['runtime_frame_ms']=(frame['host_serve_ns']-wire['host_frame_begin'])/1e6
        detail_flags['source_age_ms']=(frame['host_serve_ns']-frame['host_capture_ns'])/1e6
        assert abs(sum(detail_flags['depth_ms'].values())+detail_flags['source_age_ms']-times['receive']) < 1e-5
    if row.get("paired_producer"):
        events=[json.loads(line) for line in (trial/'producer-starts.jsonl').read_text().splitlines()]
        started,=[e for e in events if e['scene']==frame['scene'] and e['robot']==frame['robot']
                  and e["generation"]==frame["generation"] and e['sequence']==rgb['sequence']]
        assert started['sensor']=='camera.rgb'
        assert rgb['host_capture_ns']<=started['begin_ns']<=started['end_ns']<=rgb['host_serve_ns']
        assert started['end_ns'] < wire['host_frame_begin']
        assert frame['host_capture_ns']>=started['begin_ns']
        assert read(trial/'producer-patch.json')['before']!=read(trial/'producer-patch.json')['after']
        detail_flags.update(early_depth=True,depth_sequence=frame["sequence"],
            lead_ms=(wire['host_frame_begin']-started['end_ns'])/1e6,
            depth_at_request_ms=(wire['host_frame_begin']-frame['host_capture_ns'])/1e6)
    if row.get("camera_cost"):
        cap, = [r for r in read(trial/'vision-cost-window.json') if r['invocation']==c['capture']]
        if row.get("sensor_journal"):
            journal = cap['journal']
            assert journal['synchronous'] >= journal['before_sync']
            if journal['before'] not in ("memory","off"):
                assert journal['mode']=="wal" and journal['synchronous']>=2
            detail_flags['sensor_journal'] = journal
        snap=g['snapshot_cost']
        if row.get("standby_socket"):
            ns = snap["standby_ns"]
            assert ns == 0 or 0 < ns < z["before_framework"] <= snap["snapshot_begin"] < snap["request_begin"]
            detail_flags.update(standby_used=ns>0, standby_open_ms=(snap['request_begin']-ns)/1e6 if ns else None)
        def split_clock(points, labels, target):
            assert len(points)==len(labels)+1 and all(i<=j for i,j in zip(points,points[1:]))
            segments=dict(zip(labels,[(j-i)/1e6 for i,j in zip(points,points[1:])]))
            assert abs(sum(segments.values())-times[target])<1e-5
            return segments
        cp=split_clock([g['guest_receive_ns'],cap['publish_begin'],cap['publish_end'],cap['clock_end'],
            cap['commit_begin'],cap['commit_end'],a['framework_return']],
            "frame_decode publish record_clock observations persist_result return_to_pilot".split(),"return_capture")
        lp=split_clock([z['before_framework'],snap['snapshot_begin'],snap['request_begin'],snap['request_sent'],
            snap['response_headers'],snap['snapshot_received'],snap['snapshot_decoded'],snap['snapshot_end'],
            g['publication_begin'],g['publication_end'],g['buffer_begin_ns']],
            "dispatch prepare_request request headers body decode scene_model before_verify verify_artifact before_buffer".split(),
            "locate_to_buffer")
        if row.get("dispatch_cost"):
            fields = snap["dispatch"]
            assert fields["invocation"] == c["locate"]
            assert fields["imports_begin"] <= fields["imports_ready"] < z["before_framework"]
            points=[z['before_framework']]+[fields[k] for k in (
                'service_enter','validation_done','identity_done','digest_done','lookup_done','callback_begin')]+[snap['snapshot_begin']]
            assert all(i<=j for i,j in zip(points,points[1:]))
            parts=dict(zip(('framework','validation','identity','digest','lookup','setup','callback'),
                           [(j-i)/1e6 for i,j in zip(points,points[1:])]))
            assert abs(sum(parts.values())-lp["dispatch"])<1e-5
            detail_flags.update(dispatch_ms=parts,modules_loaded=fields['imports_new'],
                startup_import_ms=(fields["imports_ready"]-fields["imports_begin"])/1e6)
            if row.get("prepared_locate"):
                handoff = fields.get("handoff")
                detail_flags["prepared_worker_used"] = handoff is not None
                if handoff is not None:
                    debug = read(trial/folder/"locate.json")["debug"]
                    assert handoff['invocation'] == debug['invocation_id'] == c["locate"]
                    assert handoff["task_id"] == debug["framework_task_id"]
                    assert handoff["ready"] <= z["before_framework"]
                    if row["side"]=="joint":
                        assert handoff["tid"] == sched[1]["tid"]
                    points=[z["before_framework"]]+[handoff[k] for k in (
                        "request_enter","manager_enter","signal","worker_enter","execute")]+[fields["service_enter"]]
                    assert all(i<=j for i,j in zip(points,points[1:]))
                    delays=dict(zip(("pilot_to_http","request_decode","admission","wakeup","handler_lookup","adapter"),
                        [(j-i)/1e6 for i,j in zip(points,points[1:])]))
                    assert abs(sum(delays.values())-parts['framework']) < 1e-5
                    detail_flags.update(handoff_ms=delays,locate_tid=handoff["tid"],framework_task=handoff["task_id"])
        assert snap['snapshot_bytes']>0
        detail_flags.update(capture_ms=cp,locate_ms=lp,snapshot_bytes=snap["snapshot_bytes"],
            snapshot_cpu_ms=(snap['snapshot_cpu_end']-snap['snapshot_cpu_begin'])/1e6,
            publish_commit_cpu_ms=(cap['cpu_end']-cap['cpu_begin'])/1e6)
    if row.get("capture_cas"):
        used = 'terminal_cas' in a
        detail_flags['capture_cas_used'] = used
        if used:
            capture = read(trial/folder/'capture.json')['debug']
            assert capture["status"]=="succeeded" and a["framework_completion_used"] and not a.get("monitor")
            assert a['terminal_cas']>=a['after_terminal_save']
            clock=[a[k] for k in ("before_terminal_save","capture_encoded","capture_db_ready","capture_db_return","after_terminal_save")]
            assert all(i<=j for i,j in zip(clock,clock[1:]))
            parts=dict(zip(('encode','wait_connection','update_and_sync','return'),[(j-i)/1e6 for i,j in zip(clock,clock[1:])]))
            assert abs(sum(parts.values())-times["capture_save"])<1e-5
            detail_flags.update(cas_ms=parts, capture_revision=capture.get('revision'))
        if detail_flags.get("prepared_worker_used"):
            stages=("before_framework","locate_post","locate_connect","locate_connected","locate_written")
            raw={k:z.get(k) for k in stages}
            raw['http_entry']=snap["dispatch"]["handoff"]["request_enter"]
            detail_flags.update(post_clock=raw,http_reused=bool(z.get("locate_reused")))
            if all(raw.values()):
                stamps=list(raw.values())
                # WroteRequest may run after peer delivery. Preserve any callback overlap.
                vals=dict(zip(('prepare','get_conn','connect','write','delivery'),[(j-i)/1e6 for i,j in zip(stamps,stamps[1:])]))
                assert abs(sum(vals.values())-detail_flags["handoff_ms"]["pilot_to_http"])<1e-5
                detail_flags.update(post_ms=vals, callback_overlap=any(v<0 for v in vals.values()))
    if row.get("snapshot_encoding"):
        # The endpoint compresses only the real FastAPI response to this SDK.
        # Mark identity fallback separately, even for a physically valid result.
        proof=read(trial/"snapshot-encoding.json")
        assert proof['before']!=proof['after']
        assert len(snap["snapshot_sha256"])==64 and int(snap['snapshot_sha256'],16)>=0
        coding=snap['snapshot_encoding']
        assert coding in ('gzip','identity')
        assert 0<snap['snapshot_wire_bytes']<=snap['snapshot_bytes']
        assert (coding=='gzip')==(snap['snapshot_wire_bytes']<snap['snapshot_bytes'])
        def spans(names):
            vals=[snap[k] for k in names.split()]
            assert vals==sorted(vals)
            return dict(zip(('delivery','inflate_verify','decode','build'),[(j-i)/1e6 for i,j in zip(vals,vals[1:])]))
        wall=spans('snapshot_begin snapshot_received inflated_ns snapshot_decoded snapshot_end')
        cpu=spans('snapshot_cpu_begin received_cpu_ns inflated_cpu_ns decoded_cpu_ns snapshot_cpu_end')
        assert abs(wall['inflate_verify']+wall['decode']-lp['decode'])<1e-5
        assert abs(sum(cpu.values())-detail_flags['snapshot_cpu_ms'])<1e-5
        detail_flags.update(snapshot_encoding=coding,snapshot_wire_bytes=snap["snapshot_wire_bytes"],
                            snapshot_sha256=snap["snapshot_sha256"],scene_wall_ms=wall,scene_cpu_ms=cpu)
    if row.get("capture_cadence"):
        polls = sorted(int(v) for k,v in a.items() if k.startswith('capture_poll_'))
        slow = sorted(int(v) for k,v in a.items() if k.startswith('capture_backoff_'))
        assert all(a['before_framework']<=stamp<=a['framework_return'] for stamp in polls+slow)
        assert not any(k.startswith(('capture_poll_', 'capture_backoff_')) for k in z)
        assert len(polls)>=len(slow)
        detail_flags.update(capture_cadence_used=bool(slow),
                            capture_queries=len(polls),capture_backoffs=len(slow),
                            queries_before_depth=sum(stamp<frame["guest_request_ns"] for stamp in polls),
                            queries_receiving_depth=sum(frame["guest_request_ns"]<=stamp<=frame["guest_receive_ns"] for stamp in polls),
                            queries_after_commit=sum(stamp>=cap["commit_end"] for stamp in polls))
    if row.get("require_transfer_ready"):
        ready = read(trial / 'browser-transfer-ready.json')
        assert ready["start_ns"] <= ready["previous_ns"] < ready["current_ns"] < t["capture_begin_ns"]
        previous, current = [r for r in pressure_streams(trial)["browser"] if r["host_received_ns"] in (ready["previous_ns"], ready["current_ns"])]
        assert previous["sample"]["streamBytes"] == ready["bytes_before"] < ready["bytes_after"] == current["sample"]["streamBytes"]
        assert current["sample"]["fullBytes"] == ready["full_bytes"] < ready["bytes_after"]
        detail_flags["browser_ready_ms"] = ready["wait_ms"]
    return dict(**detail_flags,mode=mode,hold_ms=c["hold_ms"],held_samples=held,gate_wait_ms=wait_ms,
        hold_confirmed=g["hold_confirmed"],stale_rejected=not g["allowed"],directory=name, group=row["group"], formal=row["formal"], passed=m["passed"], verified=True,
        outcome=c["status"], capture=c["capture"],locate=c["locate"], age_ms=g["age_upper_ns"]/1e6, age_lower_ms=g["age_lower_ns"]/1e6,
        pressure=actual["verified"] if loaded else None,samples=actual["samples"] if loaded else None,timing_ms=times,thread_ms=detail,
        elapsed_ms=(t["end_ns"]-t["capture_begin_ns"])/1e6, max_base_mm=displacement,trajectory_samples=len(trace),
        http_reuse=frame.get("vision_http_reuse"), pressure_jobs=m.get("jobs"),
        measurement=sha(trial/"measurement.json"),trace=sha(trial/"trajectory.jsonl"),
        accepts=t["vision_accepts"],rejects=t["vision_rejects"])


