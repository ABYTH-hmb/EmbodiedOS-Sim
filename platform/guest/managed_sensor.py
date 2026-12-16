"""Publish a real sensor payload through StarryOS's managed sensor-buffer ABI."""
import ctypes
import fcntl
import hashlib
import json
import os
import struct
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path

ABI_VERSION = 1
SENSOR_CLASS = 1
PAGE_SIZE = 4096
# The bundle's CPython lacks these exported names. StarryOS implements the
# Linux x86-64 fcntl ABI (linux/fcntl.h), including the actual seal operation.
ADD_SEALS = getattr(fcntl, "F_ADD_SEALS", 1033)
FRAME_SEALS = (getattr(fcntl, "F_SEAL_SHRINK", 2) |
               getattr(fcntl, "F_SEAL_GROW", 4) |
               getattr(fcntl, "F_SEAL_WRITE", 8))
BUF_DESTROY, BUF_QUERY, BUF_ATTACH, BUF_DETACH, BUF_IMPORT = 17, 18, 19, 20, 21
IMPORT = struct.Struct("=IIIIIIQQ")
STATUS = struct.Struct("=IIIIQQQQ")
ATTACH = struct.Struct("=QQ")
ioctl = ctypes.CDLL(None, use_errno=True).ioctl
ioctl.argtypes = (ctypes.c_int, ctypes.c_ulong)
ioctl.restype = ctypes.c_int


def release(device, command, value):
    # Handles and leases are 64-bit scalar arguments, not addresses.
    if ioctl(device, command, ctypes.c_ulong(value)) < 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


@contextmanager
def managed_frame(payload: bytes):
    if not payload:
        raise ValueError("Cannot import an empty sensor frame")
    size = len(payload)
    capacity = (size + PAGE_SIZE - 1) // PAGE_SIZE * PAGE_SIZE
    with ExitStack() as stack:
        device = os.open("/dev/embodied", os.O_RDWR | os.O_CLOEXEC)
        stack.callback(os.close, device)
        fd = os.memfd_create("rgbd-frame", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
        frame = stack.enter_context(os.fdopen(fd, "w+b"))
        frame.write(payload)
        frame.flush()
        os.ftruncate(fd, capacity)
        fcntl.fcntl(fd, ADD_SEALS, FRAME_SEALS)
        request = bytearray(IMPORT.pack(ABI_VERSION, IMPORT.size, SENSOR_CLASS, 0, fd, 0, capacity, 0))
        fcntl.ioctl(device, BUF_IMPORT, request)
        handle = IMPORT.unpack(request)[-1]
        stack.callback(release, device, BUF_DESTROY, handle)
        ref = bytearray(ATTACH.pack(handle, 0))
        fcntl.ioctl(device, BUF_ATTACH, ref)
        _, lease = ATTACH.unpack(ref)
        stack.callback(release, device, BUF_DETACH, lease)
        status = bytearray(STATUS.pack(ABI_VERSION, STATUS.size, 0, 0, handle, 0, 0, 0))
        fcntl.ioctl(device, BUF_QUERY, status)
        _, _, bucket, _, seen, allocated, used, limit = STATUS.unpack(status)
        if (bucket, seen, allocated) != (SENSOR_CLASS, handle, capacity):
            raise RuntimeError("Kernel buffer query does not match the imported frame")

        frame.seek(0)
        yield frame, dict(handle=handle, lease=lease, sensor_bytes=size, allocated_bytes=allocated,
                          class_used_bytes=used, class_limit_bytes=limit)


def read_managed_depth(payload: bytes):
    """Read the actual sealed sensor buffer while its kernel lease is live."""
    with managed_frame(payload) as (frame, proof):
        data = frame.read(len(payload))
        if len(data) != len(payload) or data != payload:
            raise ValueError("Depth buffer differs from the delivered sensor bytes")
    # ExitStack has released the kernel lease and handle; failure cannot report success.
    return data, dict(proof, released=True)


def publish_frame(target: Path, payload: bytes):
    with managed_frame(payload) as (frame, proof):
        digest = hashlib.sha256()
        temporary_file = tempfile.NamedTemporaryFile(dir=target.parent, delete=False)
        temporary = Path(temporary_file.name)
        try:
            with temporary_file as artifact:
                remaining = len(payload)
                while remaining:
                    chunk = frame.read(min(remaining, 65536))
                    if not chunk:
                        raise EOFError("Managed sensor frame ended early")
                    artifact.write(chunk)
                    digest.update(chunk)
                    remaining -= len(chunk)
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    evidence = dict(proof, sha256=digest.hexdigest(), artifact=target.name, released=True)
    receipt = target.with_suffix(target.suffix + ".kernel.json")
    with tempfile.NamedTemporaryFile(mode="w", dir=target.parent, delete=False) as out:
        pending = Path(out.name)
        try:
            json.dump(evidence, out)
            out.flush()
            os.replace(pending, receipt)
        finally:
            pending.unlink(missing_ok=True)
