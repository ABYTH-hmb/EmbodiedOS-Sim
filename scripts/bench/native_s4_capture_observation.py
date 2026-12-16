"""Correlate guest RGB and depth artifacts, their leases and the invoking ability."""
from pathlib import Path


def capture_metrics(index, begin, end, answer):
    debug = answer.get("debug") or {}
    candidates = (debug.get("result") or {}).get("artifact_candidates") or []
    invocation = debug.get("invocation_id")
    return dict(index=index, begin_ns=begin, end_ns=end, latency_s=(end-begin)/1e9,
                invocation=invocation, framework_task=debug.get("framework_task_id"), status=answer.get("status"),
                target_matches=bool(invocation and invocation==answer.get("debug_id") and len(candidates)==2
                                    and {c.get("sensor_id") for c in candidates}=={"camera.rgb","camera.depth"}))


def capture_proof(row, proof, frames, reservations, scene, generation, robot, group):
    invocation = row["invocation"]
    sensors = [r for r in frames if r["invocation"]==invocation]
    schedules = [r for r in reservations if r["invocation"]==invocation]
    samples = []
    for f in sensors:
        name = Path(f["artifact"]).name
        native = proof.get("kernel_receipts",{}).get(name,{})
        digest = proof.get("published_sha256",{}).get(name)
        valid = bool(f["scene"]==scene and f["generation"]==generation and f["robot"]==robot
                     and f["sequence"]>0 and digest and native.get("sha256")==digest==f["sha256"]
                     and native.get("handle") and native.get("lease") and native.get("released")
                     and native.get("sensor_bytes")==f["size"]>0 and 0<f["host_capture_ns"]<=f["host_serve_ns"]
                     and 0<f["capture_earliest_ns"]<=f["capture_latest_ns"]<=f["guest_receive_ns"])
        samples.append(dict(sensor=f["sensor"], sequence=f["sequence"], sha256=digest,
                            payload_bytes=f["size"], handle=native.get("handle"), verified=valid))
    reserved = bool(len(schedules)==int(group=="Opt1+Opt2") and all(
        r["task"]=="CaptureRGBD" and r["registered"] and r["unregistered"] and r["start_ns"]<r["end_ns"]
        and r["before_cpu_ns"]<=r["after_cpu_ns"] for r in schedules))
    bound = bool(proof.get("scene")==scene and proof.get("execution")==invocation and len(samples)==2
                 and {s["sensor"] for s in samples}=={"camera.rgb","camera.depth"} and all(s["verified"] for s in samples))
    return dict(frames=samples, reservation_verified=reserved, artifacts_verified=bound)


def capture_accounting(before, after, retained, workers, frames, schedules, count, group):
    balanced = (before["buffer_objects"]==after["buffer_objects"] and
                all(before[k]==after[k]==0 for k in ("buffer_used_sensor", "buffer_closing_bytes", "buffer_job_leases", "registered")))
    return bool(balanced and not workers and len(frames)==2*count
                and len(schedules)==(count if group=="Opt1+Opt2" else 0)
                and retained["acquired"]==retained["released"]
                and after["buffer_imported_objects"]-before["buffer_imported_objects"]==len(frames)+retained["acquired"]
                and before["registration_rejects"]==after["registration_rejects"])
