"""Check the source depth frame named by a grasp candidate request on the native guest."""
import fcntl
import json
import os
from pathlib import Path
import time

from .managed_gate import FRAME, FRAME_IOCTL, FrameRejected, LIMIT_NS, REPORT

CONFIG = Path("/etc/embodied-platform/candidate-source-mode")
AUDIT = "/tmp/embodied-ability-candidate-source.jsonl"


def write_receipt(record):
    data = (json.dumps(record, separators=(",", ":")) + "\n").encode()
    fd = os.open(AUDIT, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
    try:
        if os.write(fd, data) != len(data):
            raise OSError("Incomplete candidate source receipt")
    finally:
        os.close(fd)


def check_candidate(backend, data, invocation):
    mode = CONFIG.read_text().strip()
    revision, object_ref = data["target_revision"], data["object_ref"]
    scene = backend._scene_instance_id
    record = dict(task="GenerateCandidates", invocation=invocation, robot=backend.robot_id,
                  scene=scene, object_ref=object_ref, target_revision=revision, mode=mode, allowed=False)
    try:
        if mode not in ("observe", "enforce"):
            raise ValueError("Invalid candidate source policy")
        if data["target_pose"].get("revision") != revision:
            raise ValueError("Pose revision differs from candidate target revision")
        with open(REPORT) as stream:
            matches = []
            for line in stream:
                if not line.endswith("\n"):
                    continue
                row = json.loads(line)
                if (row.get("task") == "LocateObject" and row.get("boundary") == "locate"
                        and row.get("robot") == backend.robot_id and row.get("scene") == scene
                        and row.get("reference") == revision and row.get("object_ref") == object_ref
                        and row.get("allowed") and row.get("buffer_released")):
                    matches.append(row)
        if len(matches) != 1:
            raise ValueError("Expected one validated LocateObject source for this candidate")
        source = matches[0]
        if source["target_pose"] != data["target_pose"] or source["extent_m"] != data["object_extent_m"]:
            raise ValueError("Candidate geometry differs from its located object")
        generation = source["generation"]
        if not revision.startswith(f"scene:{scene}:{generation}:"):
            raise ValueError("Candidate target has a different scene generation")
        earliest, latest = source["capture_earliest_ns"], source["capture_latest_ns"]
        record.update(source_invocation=source["invocation"], sequence=source["sequence"],
                      generation=generation, sha256=source["sha256"], host_capture_ns=source["host_capture_ns"],
                      capture_earliest_ns=earliest, capture_latest_ns=latest)
        if mode == "enforce":
            args = bytearray(FRAME.pack(earliest,latest,generation,source["sequence"],0,0))
            with open("/dev/embodied","r+b",buffering=0) as device:
                fcntl.ioctl(device,FRAME_IOCTL,args)
            *_,now,allowed = FRAME.unpack(args)
            record["kernel_allowed"] = bool(allowed)
        else:
            now = time.monotonic_ns()
            allowed = True
        record.update(check_ns=now,age_lower_ns=now-latest,age_upper_ns=now-earliest,
                      exceeds_limit=now-earliest>LIMIT_NS,allowed=bool(allowed))
        if not allowed:
            raise FrameRejected("Original LocateObject frame expired before candidate planning")
    except Exception as exc:
        record.update(allowed=False,error_type=type(exc).__name__,hold_begin_ns=time.monotonic_ns())
        try:
            backend.hold(backend.robot_id)
            record["hold_confirmed"] = bool(backend.state(backend.robot_id).in_hold)
        finally:
            record["hold_end_ns"] = time.monotonic_ns()
            write_receipt(record)
        raise FrameRejected(str(exc)) from exc
    write_receipt(record)
