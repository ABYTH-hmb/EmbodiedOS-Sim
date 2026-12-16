"""Charge the actual ability callback on its own StarryOS thread."""
import ctypes
from functools import wraps
import json
import os
from pathlib import Path
import sys
import threading
import time

# Low/high CPU budgets and reservation period in ns; deadline equals period.
CONTROL = (0, 2_000_000, 10_000_000, 20_000_000)
SENSOR = (1, 2_000_000, 3_000_000, 33_000_000)
RECEIPTS = "/tmp/embodied-ability-scheduler.jsonl"
_library = None
_init_lock = threading.Lock()


class BudgetSample(ctypes.Structure):
    _fields_ = [("charged_cpu_ns", ctypes.c_uint64), ("cbs_exhaustions", ctypes.c_uint64)]


def _sample_budget(lib, event, boundary):
    sample = BudgetSample()
    if lib.emb_get_job_budget(ctypes.byref(sample)) < 0:
        event[boundary + "_sample_errno"] = ctypes.get_errno()
        return
    event[boundary + "_cpu_ns"] = sample.charged_cpu_ns
    event[boundary + "_cbs_exhaustions"] = sample.cbs_exhaustions


def _check(rc):
    if rc < 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


def _device():
    global _library
    with _init_lock:
        if _library is None:
            lib = ctypes.CDLL(str(Path(__file__).with_name("libembodied_sched.so")), use_errno=True)
            lib.emb_register.argtypes = (ctypes.c_uint32,) + (ctypes.c_uint64,) * 4
            lib.emb_get_job_budget.argtypes = (ctypes.POINTER(BudgetSample),)
            lib.emb_negotiate.argtypes = (ctypes.POINTER(ctypes.c_uint32),)
            for name in ("emb_open", "emb_unregister", "emb_job_begin", "emb_job_end"):
                getattr(lib, name).argtypes = ()
            _check(lib.emb_open())
            _check(lib.emb_negotiate(None))
            _library = lib
        return _library


def _record(entry):
    data = (json.dumps(entry, separators=(",", ":")) + "\n").encode()
    fd = os.open(RECEIPTS, os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
    try:
        if os.write(fd, data) != len(data):
            raise OSError("Incomplete scheduler receipt")
    finally:
        os.close(fd)


def scheduled(profile, *tasks):
    """Preserve the original callback and record whether the kernel admitted it."""
    def decorate(callback):
        @wraps(callback)
        def invoke(self, task_name, data, invocation_id, digest):
            if task_name not in tasks or (task_name == "FollowRoute" and data.get("mode") is not None
                                         and data.get("reason") is not None):
                return callback(self, task_name, data, invocation_id, digest)
            bucket, low, high, period = profile
            event = dict(task=task_name, invocation=invocation_id, pid=os.getpid(),
                         tid=threading.get_native_id(), task_class=bucket,
                         low_ns=low, high_ns=high, period_ns=period, start_ns=time.monotonic_ns(),
                         registered=False, begun=False, ended=False, unregistered=False)
            try:
                lib = _device()
                _check(lib.emb_register(bucket, low, high, period, period))
                event["registered"] = True
                _sample_budget(lib, event, "before")
                _check(lib.emb_job_begin())
                event["begun"] = True
            except OSError as error:
                event["admission_errno"] = error.errno
            try:
                return callback(self, task_name, data, invocation_id, digest)
            finally:
                if event["begun"]:
                    _sample_budget(lib, event, "after")
                    rc = lib.emb_job_end()
                    event["ended"] = rc >= 0
                    if rc < 0:
                        event["end_errno"] = ctypes.get_errno()
                if event["registered"]:
                    rc = lib.emb_unregister()
                    event["unregistered"] = rc >= 0
                    if rc < 0:
                        event["unregister_errno"] = ctypes.get_errno()
                event["end_ns"] = time.monotonic_ns()
                try:
                    _record(event)
                except OSError as error:
                    print(f"Scheduler receipt was not saved: {error}", file=sys.stderr)
        return invoke
    return decorate
