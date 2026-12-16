"""Native StarryOS. Select one policy, then test overload only after the final measured window."""
import errno
import fcntl
import json
import os
import struct
import subprocess
import sys
import time
from urllib.parse import urlencode

from r1pro_abilities.managed_sensor import (ADD_SEALS, BUF_DESTROY, BUF_IMPORT, FRAME_SEALS, IMPORT, release)

CREATE = struct.Struct("=IIIIQQ")
PROFILE = struct.Struct("=IIIIQQQQII")
MIB = 1 << 20


def report(phase, **kw):
    row = dict(phase=phase, pid=os.getpid(), guest_ns=time.monotonic_ns(), **kw)
    url = sys.argv[1] + "?" + urlencode({"sample": json.dumps(row, separators=(",", ":"))})
    return subprocess.check_output(["wget", "-qO", "-", url], timeout=10).strip()


def mode(dev):
    value = bytearray(4)
    fcntl.ioctl(dev, 8, value)
    return struct.unpack("=I", value)[0]


def budget(dev):
    value = bytearray(16)
    fcntl.ioctl(dev, 10, value)
    return struct.unpack("=QQ", value)


def job(dev, overload):
    before, old = budget(dev)
    started = time.monotonic_ns()
    fcntl.ioctl(dev, 6, 0)
    try:
        if overload:
            until = time.thread_time_ns() + 14_000_000
            while time.thread_time_ns() < until:
                pass
    finally:
        fcntl.ioctl(dev, 7, 0)
    after, new = budget(dev)
    return [mode(dev), started, time.monotonic_ns(), after-before, new-old]


def admission(dev, fd, cls, size):
    # Release every accepted object before testing the next rule.
    if fd is None:
        cmd, arg = 16, bytearray(CREATE.pack(1, CREATE.size, cls, 0, size, 0))
    else:
        cmd, arg = BUF_IMPORT, bytearray(IMPORT.pack(1, IMPORT.size, cls, 0, fd, 0, size, 0))
    try:
        fcntl.ioctl(dev, cmd, arg)
    except OSError as exc:
        if exc.errno != errno.EDQUOT:
            raise
        return -exc.errno
    handle = struct.unpack_from("=Q", arg, len(arg)-8)[0]
    assert handle
    release(dev, BUF_DESTROY, handle)
    return handle


def sample(dev, fd, phase, jobs):
    at = mode(dev)
    # One fresh owner isolates the mode gate from the already saturated S4 owner.
    data = {k: [admission(dev, desc, cls, n) for cls, n in
                [(0,4096), (1,4096), (2,4096), (3,MIB)]]
            for k, desc in (("create", None), ("imported", fd))}
    # A single HC allocation larger than the HI and recovering owner quotas.
    quota = admission(dev, None, 0, MIB + MIB//2 + 4096)
    report(phase, mode=at, end_mode=mode(dev), jobs=jobs, quota=quota, **data)


def overload_test(dev):
    assert mode(dev) == 0
    frame = os.memfd_create("exp-d-class", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    with os.fdopen(frame, "wb") as f:
        f.write(bytes(MIB))
        f.flush()
        fcntl.fcntl(frame, ADD_SEALS, FRAME_SEALS)
        # Separate test task. Same budget profile as the deployed control reservation.
        profile = PROFILE.pack(1, PROFILE.size, 0, 0, 2_000_000, 10_000_000, 20_000_000, 20_000_000, 0, 0)
        fcntl.ioctl(dev, 3, bytearray(profile))
        try:
            sample(dev, frame, "overload", [job(dev, True)])
            for phase in ("recovering", "normal"):
                sample(dev, frame, phase, [job(dev, False) for _ in range(4)])
        finally:
            fcntl.ioctl(dev, 4, 0)


def run(arm, flag):
    dev = os.open("/dev/embodied", os.O_RDWR | os.O_CLOEXEC)
    try:
        if arm:
            assert mode(dev) == 0
            fcntl.ioctl(dev, 9, bytearray(struct.pack("=I", flag)))
        else:
            try:
                overload_test(dev)
            finally:
                fcntl.ioctl(dev, 9, bytearray(4))
        report("released", flag=flag if arm else 0, mode=mode(dev))
    except BaseException as exc:
        tb = exc.__traceback__
        frames = []
        while tb:
            frames.append(tb.tb_lineno)
            tb = tb.tb_next
        report("error", cause=type(exc).__name__, errno=getattr(exc, "errno", None), lines=frames)
        raise
    finally:
        os.close(dev)
