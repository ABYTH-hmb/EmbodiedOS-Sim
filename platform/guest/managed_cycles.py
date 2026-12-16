"""Keep the native reservation on the real worker. Charge each gripper feedback job separately."""
from contextlib import contextmanager
from functools import wraps
import ctypes
import os
import sys
import threading
import time

from .managed_threads import CONTROL, SENSOR, _check, _device, _record, _sample_budget

_active = threading.local()


def _save(row):
    try:
        _record(row)
    except OSError as exc:
        print(f"Missing native scheduler receipt: {exc}", file=sys.stderr)


@contextmanager
def reservation(profile, task, invocation):
    existing = getattr(_active, "reservation", None)
    if existing is not None:
        if existing[1] != profile:
            raise RuntimeError("Incompatible overlapping native reservations")
        yield
        return
    kind, low, high, period = profile
    row = dict(scope="reservation", task=task, invocation=invocation, pid=os.getpid(),
               tid=threading.get_native_id(), task_class=kind, low_ns=low, high_ns=high,
               period_ns=period, start_ns=time.monotonic_ns(), registered=False, unregistered=False)
    lib = None
    try:
        try:
            candidate = _device()
            _check(candidate.emb_register(kind, low, high, period, period))
            lib = candidate
            row["registered"] = True
            _sample_budget(lib, row, "before")
        except OSError as exc:
            row["admission_errno"] = exc.errno
        _active.reservation = (lib, profile)
        yield
    finally:
        _active.reservation = None
        if lib is not None:
            try:
                _sample_budget(lib, row, "after")
            finally:
                rc = lib.emb_unregister()
                row["unregistered"] = rc >= 0
                if rc < 0:
                    row["unregister_errno"] = ctypes.get_errno()
        row["end_ns"] = time.monotonic_ns()
        _save(row)


def scheduled(profile, *tasks):
    def decorate(callback):
        @wraps(callback)
        def run(self, task_name, data, invocation_id, digest):
            stopping = task_name == "FollowRoute" and data.get("mode") is not None and data.get("reason") is not None
            if stopping or task_name not in tasks:
                return callback(self, task_name, data, invocation_id, digest)
            with reservation(profile, task_name, invocation_id):
                return callback(self, task_name, data, invocation_id, digest)
        return run
    return decorate


@contextmanager
def control_sample(info, release_ns):
    lib, profile = _active.reservation
    if profile != CONTROL or info["interval_ns"] != profile[3]:
        raise ValueError("Feedback period must match its control reservation")
    row = dict(scope="control_period", task=info["task"], invocation=info["invocation"],
               loop=info["loop"], pid=os.getpid(), tid=threading.get_native_id(),
               period_ns=profile[3], high_ns=profile[2], task_class=profile[0],
               release_ns=release_ns, begun=False, ended=False)
    if lib is not None:
        _sample_budget(lib, row, "before")
        rc = lib.emb_job_begin()
        row["begun"] = rc >= 0
        if rc < 0:
            row["begin_errno"] = ctypes.get_errno()
    row["start_ns"] = time.monotonic_ns()
    try:
        yield
    finally:
        row["end_ns"] = time.monotonic_ns()
        if row["begun"]:
            rc = lib.emb_job_end()
            row["ended"] = rc >= 0
            if rc < 0:
                row["end_errno"] = ctypes.get_errno()
            _sample_budget(lib, row, "after")
        _save(row)

from .feedback_trace import FeedbackTrace


class ScheduledFeedbackTrace(FeedbackTrace):
    def __enter__(self):
        self.native_reservation = reservation(CONTROL, self.info["task"], self.info["invocation"])
        self.native_reservation.__enter__()
        return super().__enter__()

    def __exit__(self, *exc):
        try:
            return super().__exit__(*exc)
        finally:
            self.native_reservation.__exit__(*exc)

    @contextmanager
    def sample(self):
        with control_sample(self.info, self.next_release):
            with super().sample():
                yield
