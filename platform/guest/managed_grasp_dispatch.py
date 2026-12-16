"""Validate the original perception used by an issued grasp clearance at SDK submission."""
from contextvars import ContextVar
import fcntl
import json
import math
import os
from pathlib import Path
import time

from .managed_gate import FRAME, FRAME_IOCTL, FrameRejected, LIMIT_NS

PARAMETERS = ContextVar("grasp_dispatch_parameters", default=None)
MODE = Path("/etc/embodied-platform/grasp-dispatch-mode")
ISSUED = Path("/tmp/embodied-ability-issued-clearance.jsonl")
AUDIT = Path("/tmp/embodied-ability-grasp-dispatch.jsonl")


def append(path, record):
    data = (json.dumps(record, separators=(",", ":"), allow_nan=False) + "\n").encode()
    fd = os.open(path, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        if os.write(fd, data) != len(data):
            raise OSError("Incomplete grasp dispatch record")
    finally:
        os.close(fd)


def targets(items):
    values = {}
    for item in items:
        pose = item["target_pose"]
        vec = tuple(map(float, pose["position_m"] + pose["orientation_xyzw"]))
        tool = item["tool_ref"]
        if tool in values or len(vec) != 7 or not all(map(math.isfinite, vec)):
            raise ValueError("Invalid clearance target geometry")
        values[tool] = [pose["frame_id"], pose["revision"], *vec]
    if not values:
        raise ValueError("Empty clearance target set")
    return values


def issue(source, candidates):
    for candidate in candidates:
        if candidate["observation_revision"] != source["target_revision"] or candidate["object_ref"] != source["object_ref"]:
            raise ValueError("Clearance belongs to another observation")
        append(ISSUED, dict(candidate=candidate["candidate_id"], targets=targets(candidate["clearance_poses"]), source=source))


def before_dispatch(backend, safety):
    data = PARAMETERS.get()
    if safety["task"] != "MoveEndEffector" or data.get("purpose") != "clearance":
        return
    event = dict(task=safety["task"], invocation=safety["invocation"], command=safety["reference"],
                 scene=safety["scene"], generation=safety["generation"], safety_sequence=safety["sequence"],
                 safety_sha256=safety["sha256"], safety_check_ns=safety["check_ns"], safety_allowed=safety["allowed"])
    try:
        mode = MODE.read_text().strip()
        if mode not in ("observe", "enforce"):
            raise ValueError("Unknown grasp dispatch mode")
        request = targets(data["targets"])
        event.update(mode=mode, object_ref=data["object_ref"], candidate=data["candidate_id"],
                     target_revision=data["target_revision"], targets=request)
        matches = []
        with ISSUED.open() as stream:
            for line in stream:
                if not line.endswith("\n"):
                    continue
                item = json.loads(line)
                source = item["source"]
                if (source["robot"] == backend.robot_id and source["scene"] == safety["scene"]
                        and source["generation"] == safety["generation"] and source["object_ref"] == data["object_ref"]
                        and source["target_revision"] == data["target_revision"] and item["candidate"] == data["candidate_id"]
                        and all(item["targets"].get(tool) == value for tool,value in request.items())):
                    matches.append(source)
        if len(matches) != 1:
            raise ValueError(f"Expected one issued clearance, found {len(matches)}")
        source, = matches
        earliest,latest = source["capture_earliest_ns"],source["capture_latest_ns"]
        event.update(candidate_invocation=source["invocation"],locate_invocation=source["source_invocation"],
                     source_sequence=source["sequence"],source_sha256=source["sha256"],
                     capture_earliest_ns=earliest,capture_latest_ns=latest,source_host_capture_ns=source["host_capture_ns"])
        if mode == "enforce":
            args = bytearray(FRAME.pack(earliest,latest,source["generation"],source["sequence"],0,0))
            with open("/dev/embodied", "r+b", buffering=0) as device:
                fcntl.ioctl(device, FRAME_IOCTL, args)
            *_,now,allowed = FRAME.unpack(args)
            event["kernel_allowed"] = bool(allowed)
        else:
            now,allowed = time.monotonic_ns(),True
        event.update(check_ns=now,age_lower_ns=now-latest,age_upper_ns=now-earliest,
                     exceeds_limit=now-earliest > LIMIT_NS,allowed=bool(allowed))
        if not allowed:
            raise FrameRejected("Grasp clearance original observation expired at dispatch")
    except Exception as exc:
        event.update(allowed=False,error=str(exc)[:180],hold_begin_ns=time.monotonic_ns())
        try:
            backend.hold(backend.robot_id)
            event["hold_confirmed"] = bool(backend.state(backend.robot_id).in_hold)
        finally:
            event["hold_end_ns"] = time.monotonic_ns()
            append(AUDIT,event)
        raise FrameRejected(str(exc)) from exc
    append(AUDIT,event)
