"""Gate observation and actual SDK command submission on an identified depth frame."""
from contextvars import ContextVar
import fcntl
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import time
import zlib

from .managed_sensor import read_managed_depth

SCOPE = ContextVar("vision_invocation", default=("", ""))
REPORT = "/tmp/embodied-ability-gate.jsonl"
CONFIG = Path("/etc/embodied-platform/vision-gate.json")
FRAME_IOCTL = 49
FRAME = struct.Struct("=6Q")
LIMIT_NS = 1_500_000_000


class FrameRejected(ValueError):
    pass


def log_event(e):
    block = (json.dumps(e, separators=(",", ":")) + "\n").encode()
    fd = os.open(REPORT, os.O_APPEND | os.O_WRONLY | os.O_CREAT | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
    try:
        if os.write(fd, block) != len(block):
            raise OSError("Incomplete vision decision receipt")
    finally:
        os.close(fd)


def log_after_dispatch(event):
    try:
        log_event(event)
    except OSError as error:
        print(f"Vision dispatch receipt failed: {error}", file=sys.stderr)


def depth_present(data, width, height):
    """A nonzero PNG residual requires at least one nonzero decoded depth sample."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Expected native depth PNG")
    parts = []
    index = 8
    header = None
    kind = None
    while index + 12 <= len(data):
        length = int.from_bytes(data[index:index+4], "big")
        kind = data[index+4:index+8]
        block = data[index+8:index+8+length]
        crc = data[index+8+length:index+12+length]
        if len(crc) != 4 or zlib.crc32(kind + block) != int.from_bytes(crc, "big"):
            raise ValueError("Corrupt depth PNG chunk")
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", block)
        if kind == b"IDAT":
            parts.append(block)
        index += length + 12
        if kind == b"IEND":
            break
    if header != (width, height, 16, 0, 0, 0, 0) or kind != b"IEND" or index != len(data):
        raise ValueError("Unsupported depth image layout")
    stride = width * 2 + 1
    raw = zlib.decompress(b"".join(parts))
    if len(raw) != height * stride or any(raw[y*stride] > 4 for y in range(height)):
        raise ValueError("Invalid native depth scanlines")
    return any(raw[k+1:k+stride].strip(b"\0") for k in range(0, len(raw), stride))


def _alignment_refused_before_submit(e):
    """Only the initial, pre-IK alignment observation. Never replay a motion."""
    try:
        return bool(
            e["task"] == "MoveEndEffector" and e["boundary"] == "placement-alignment"
            and e["invocation"] and e["reference"] == e["invocation"] + ":alignment"
            and e["scene"] and e["generation"] == e["expected_generation"]
            and e["sensor"] == "camera.depth" and e["sequence"] > 0
            and e["post_request_motion"] is True and e["single_staged"] is False
            and 0 < e["host_request_ns"] <= e["host_capture_ns"] <= e["host_serve_ns"]
            and e["buffer_path"] == "sealed-fd" and e["buffer_released"] is True
            and e["mode"] == "kernel" and e["allowed"] is False
            and e["error_type"] == "FrameRejected" and not e.get("injected_ms")
            and e["hold_confirmed"] is True
            and 0 < e["guest_request_ns"] <= e["capture_earliest_ns"]
            <= e["capture_latest_ns"] <= e["guest_receive_ns"]
            <= e["buffer_begin_ns"] <= e["buffer_end_ns"]
            <= e["depth_validated_ns"] <= e["check_ns"]
            <= e["hold_begin_ns"] <= e["hold_end_ns"]
            and e["check_ns"] - e["capture_earliest_ns"] == e["age_upper_ns"] > LIMIT_NS
            and e["check_ns"] - e["capture_latest_ns"] == e["age_lower_ns"] >= 0
        )
    except (KeyError, ValueError, TypeError):
        return False


def authorize(backend, generation, where, reference, *, observed_depth=None):
    alignment_age_rejected = False
    task, invocation = SCOPE.get()
    e = dict(task=task, invocation=invocation, boundary=where, reference=reference,
             robot=backend.robot_id, expected_generation=generation, allowed=False)
    try:
        if where == "placement-alignment":
            captured = backend._alignment_get.get()
            e["alignment_wire"] = getattr(captured, "alignment_wire", {})
        policy = json.loads(CONFIG.read_text()) if CONFIG.exists() else {"mode": "kernel"}
        mode = policy["mode"]
        if mode not in ("kernel","user"):
            raise ValueError("Unknown vision gate mode")
        first_depth = None
        if task == "MoveEndEffector" and where == "motion":
            # Clearance recovery can need two independent frames. Confirm the hold
            # before acquiring the first one, so the hold RPC cannot consume its lifetime.
            mode_path = Path("/etc/embodied-platform/grasp-dispatch-mode")
            if mode_path.is_file() and mode_path.read_text().strip() == "reobserve":
                from .managed_grasp_dispatch import PARAMETERS
                if (PARAMETERS.get() or {}).get("purpose") == "clearance":
                    e["clearance_hold_begin_ns"] = time.monotonic_ns()
                    backend.hold(backend.robot_id)
                    if not backend.state(backend.robot_id).in_hold:
                        raise FrameRejected("Clearance hold unconfirmed")
                    e["clearance_hold_confirmed_ns"] = time.monotonic_ns()
                    setting = Path("/etc/embodied-platform/clearance-pair")
                    if setting.is_file() and setting.read_text().strip() == "native-published":
                        from .managed_depth_pair import acquire
                        first_depth = acquire(backend, generation, reference)
                        e["paired_depth"] = True
        if first_depth is not None:
            frame, clock = first_depth
        elif observed_depth is None and task == "MoveEndEffector" and where in ("motion","placement-alignment") and hasattr(backend, "next_motion_depth"):
            frame, clock = backend.next_motion_depth(generation, reference)
        elif observed_depth is None and task in ("FollowRoute", "LiftHeldObject", "SetOpening", "CloseUntilContact", "Release") and where == "motion":
            frame, clock = backend.next_motion_depth(generation, reference)
            if not (clock.get("post_request_motion") and clock.get("single_staged")
                    and 0 < clock["host_request_ns"] <= clock["host_capture_ns"] <= clock["host_serve_ns"]):
                raise FrameRejected("Motion requires a staged command and a new depth frame")
        elif observed_depth is None and task == "MoveToPosture" and where == "motion":
            # A posture request has no staged jaw payload. Require a real publication
            # after this request, before the same sealed-buffer and kernel age checks.
            if not invocation or reference != invocation + ":command":
                raise FrameRejected("Posture command identity mismatch")
            frame, clock = backend.next_motion_depth(generation, reference)
            if not (clock.get("post_request_motion") and
                    0 < clock["host_request_ns"] <= clock["host_capture_ns"] <= clock["host_serve_ns"]):
                raise FrameRejected("Posture requires a post-request depth frame")
            e.update(posture_depth_request=reference)
        elif observed_depth is None and task == "LocateObject" and where == "locate":
            # This S2 image has no capture_ref. Ask for a new publication in
            # the same scene. Never replace the timestamps of a cached frame.
            request_id = invocation + ":locate"
            frame, clock = backend.next_motion_depth(generation, request_id)
            if not (clock.get("post_request_motion") and
                    0 < clock["host_request_ns"] <= clock["host_capture_ns"] <= clock["host_serve_ns"]):
                raise FrameRejected("Location requires a post-request depth frame")
            e.update(locate_depth_request=request_id, post_request_locate=True)
        elif observed_depth is None:
            frame, clock = backend.latest_timed_sensor_frame(backend.robot_id, "camera.depth")
        elif where == "clearance-reobservation" and task == "MoveEndEffector":
            frame, clock = observed_depth
        else:
            raise ValueError("Unexpected pre-observed depth at this boundary")
        e.update(clock, mode=mode, sequence=frame.sequence, generation=frame.generation,
                 sensor=frame.sensor_id, frame_id=frame.frame_id)
        if (clock["scene"] != backend._scene_instance_id or frame.generation != generation
                or frame.encoding != "png16-mm" or frame.sensor_id != "camera.depth"):
            raise ValueError("Frame does not match this scene, plan or sensor")
        e["buffer_begin_ns"] = time.monotonic_ns()
        cpu_begin = time.thread_time_ns()
        data, proof = read_managed_depth(frame.payload)
        e.update(buffer_handle=proof["handle"], buffer_released=proof["released"], buffer_path="sealed-fd",
                 buffer_end_ns=time.monotonic_ns(), buffer_cpu_ns=time.thread_time_ns()-cpu_begin)
        e.update(sha256=hashlib.sha256(data).hexdigest(), size=len(data))
        if not proof["released"] or not depth_present(data, frame.width, frame.height):
            raise ValueError("No validated depth samples")
        e["depth_validated_ns"] = time.monotonic_ns()
        if policy.get("delay_task") == task and policy.get("delay_boundary") == where:
            if policy.get("delay_ms") != 2200:
                raise ValueError("Unexpected diagnostic delay")
            time.sleep(2.2)
            e["injected_ms"] = 2200
        earliest,latest = clock["capture_earliest_ns"],clock["capture_latest_ns"]
        if mode == "kernel":
            request = bytearray(FRAME.pack(earliest,latest,generation,frame.sequence,0,0))
            with open("/dev/embodied","r+b",buffering=0) as device:
                fcntl.ioctl(device, FRAME_IOCTL, request)
            *_, now, allowed = FRAME.unpack(request)
        else:
            now=time.monotonic_ns()
            allowed=int(0 < earliest <= latest <= now and now-earliest <= LIMIT_NS)
        e.update(check_ns=now, age_upper_ns=now-earliest, age_lower_ns=now-latest, allowed=bool(allowed))
        if not allowed:
            alignment_age_rejected = (where == "placement-alignment" and mode == "kernel"
                                      and task == "MoveEndEffector" and allowed == 0
                                      and not observed_depth and reference == invocation + ":alignment"
                                      and 0 < earliest <= latest <= now and now - earliest > LIMIT_NS)
            raise FrameRejected("Frame exceeds the permitted age or has an invalid clock")
    except Exception as exc:
        e.update(allowed=False,error_type=type(exc).__name__,hold_begin_ns=time.monotonic_ns())
        if task == "MoveToPosture" and hasattr(exc, "posture_wire"):
            e["posture_wire"] = exc.posture_wire
        try:
            backend.hold(backend.robot_id)
            e["hold_confirmed"] = bool(backend.state(backend.robot_id).in_hold)
        finally:
            e["hold_end_ns"] = time.monotonic_ns()
            retryable = alignment_age_rejected and _alignment_refused_before_submit(e)
            if retryable:
                e["alignment_entry_expired_before_submit"] = True
            log_event(e)
        if retryable:
            # The existing skill permits one new observation only after verifying
            # bilateral support. Neither the refused frame nor the action is reused.
            raise FrameRejected("Placement alignment expired before submission with confirmed hold") from exc
        raise FrameRejected(str(exc)) from exc
    return e
