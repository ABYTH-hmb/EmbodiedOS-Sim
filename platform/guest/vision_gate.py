"""Validate a current simulator frame before starting a native manipulation action."""

import fcntl
import struct
import time

VISION_CHECK = 48
CHECK = struct.Struct("=QQQ")
MOTION_TASKS = {
    "MoveEndEffector", "FollowWaypoints", "LiftHeldObject", "MoveToPosture",
    "SetOpening", "CloseUntilContact", "Release",
}


def check_motion_frame(sdk, task_name):
    if task_name not in MOTION_TASKS:
        return

    frame = sdk.sensors.latest("camera.rgb")
    if frame.observed_at.utcoffset() is None:
        raise RuntimeError("RGB frame timestamp does not identify a time zone")
    age_ns = time.time_ns() - int(frame.observed_at.timestamp() * 1_000_000_000)
    now_ns = time.monotonic_ns()
    captured_ns = now_ns - age_ns if 0 <= age_ns < now_ns else 0
    buffer = bytearray(CHECK.pack(captured_ns, 0, 0))

    with open("/dev/embodied", "rb", buffering=0) as device:
        size = fcntl.ioctl(device, VISION_CHECK, buffer, True)

    _, checked_ns, allowed = CHECK.unpack(buffer)
    if size != CHECK.size or allowed != 1 or not 0 < captured_ns <= checked_ns:
        raise RuntimeError(f"StarryOS kernel rejected RGB frame {frame.sequence} for {task_name}")
    print(f"EMBODIED_VISION_ALLOWED task={task_name} generation={frame.generation} "
          f"sequence={frame.sequence} age_ns={checked_ns - captured_ns}", flush=True)
