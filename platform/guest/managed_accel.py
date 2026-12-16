"""Grant the real planning callback a single shared StarryOS execution slot."""
import ctypes as ct
from functools import wraps
import json
import os
from pathlib import Path
import sys
import threading
import time

# Application planning jobs share a class with other AI work; posture dispatch is control.
PROFILES = {"PlanRoute": 2, "GenerateCandidates": 2, "MoveToPosture": 0}
DEADLINE_NS = 60_000_000_000
RECEIPTS = "/tmp/embodied-ability-accel.jsonl"
_lock = threading.Lock()
_library = None


class Status(ct.Structure):
    _fields_ = [(name, ct.c_uint32) for name in ("version", "size", "state", "flags")] + [
        (name, ct.c_uint64) for name in ("job", "submitted_ns", "finished_ns")
    ]


def check(rc):
    if rc < 0:
        code = ct.get_errno()
        raise OSError(code, os.strerror(code))


def library():
    global _library
    with _lock:
        if _library is None:
            lib = ct.CDLL(str(Path(__file__).with_name("libembodied_sched.so")), use_errno=True)
            lib.emb_acc_worker_submit.argtypes = (ct.c_uint32, ct.c_uint64, ct.POINTER(ct.c_uint64))
            lib.emb_acc_worker_finish.argtypes = (ct.c_uint64, ct.c_int)
            lib.emb_acc_query.argtypes = (ct.c_uint64, ct.POINTER(Status))
            lib.emb_acc_reap.argtypes = lib.emb_acc_cancel.argtypes = (ct.c_uint64,)
            check(lib.emb_open())
            check(lib.emb_negotiate(None))
            _library = lib
        return _library


def thread_cpu():
    try:
        return time.thread_time_ns()
    except (OSError, ValueError):
        return None


def save(event):
    data = (json.dumps(event, separators=(",", ":")) + "\n").encode()
    fd = os.open(RECEIPTS, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        if os.write(fd, data) != len(data):
            raise OSError("Incomplete accelerator receipt")
    finally:
        os.close(fd)


def queued(expected):
    def decorate(callback):
        @wraps(callback)
        def execute(self, task_name, data, invocation_id, digest):
            if task_name != expected:
                return callback(self, task_name, data, invocation_id, digest)
            event = dict(task=task_name, invocation=invocation_id, tid=threading.get_native_id(),
                         pid=os.getpid(), task_class=PROFILES[task_name], deadline_ns=DEADLINE_NS)
            job = ct.c_uint64()
            status = Status()
            succeeded = False
            try:
                lib = library()
                check(lib.emb_acc_worker_submit(event["task_class"], DEADLINE_NS, ct.byref(job)))
                event["job"] = job.value
                while True:
                    check(lib.emb_acc_query(job.value, ct.byref(status)))
                    event["submitted_ns"] = status.submitted_ns
                    if status.state != 1:
                        break
                    event["queued_polls"] = event.get("queued_polls", 0) + 1
                    time.sleep(0.005)
                if status.state != 2 or status.flags:
                    return self.failed(task_name, data, invocation_id, digest, "PLANNER_GRANT_DENIED",
                                       f"Planner could not start (state {status.state})")
                event["callback_start_ns"] = time.monotonic_ns()
                cpu_start = thread_cpu()
                try:
                    original = callback(self, task_name, data, invocation_id, digest)
                finally:
                    cpu_end = thread_cpu()
                    event["callback_end_ns"] = time.monotonic_ns()
                    if cpu_start is not None and cpu_end is not None and cpu_end >= cpu_start:
                        event["callback_cpu_ns"] = cpu_end - cpu_start
                event["callback_status"] = str(original.status)
                event["command_id"] = original.command_id
                succeeded = event["callback_status"] in ("accepted", "running", "succeeded")
                return original
            except OSError as error:
                if "callback_start_ns" in event:
                    raise
                event["admission_errno"] = error.errno
                return self.failed(task_name, data, invocation_id, digest, "PLANNER_QUEUE_UNAVAILABLE", str(error))
            finally:
                if job.value:
                    # A failed grant query or callback must never strand the executing slot.
                    if "callback_start_ns" not in event:
                        lib.emb_acc_cancel(job.value)
                    if lib.emb_acc_query(job.value, ct.byref(status)) >= 0 and status.state == 2:
                        if lib.emb_acc_worker_finish(job.value, int(succeeded)) < 0:
                            event["finish_errno"] = ct.get_errno()
                    if lib.emb_acc_query(job.value, ct.byref(status)) >= 0:
                        event.update(terminal=status.state, finished_ns=status.finished_ns)
                    event["reaped"] = lib.emb_acc_reap(job.value) >= 0
                try:
                    save(event)
                except OSError as error:
                    print(f"Accelerator receipt failed: {error}", file=sys.stderr)
        return execute
    return decorate
