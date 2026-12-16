"""Observe the original gripper feedback loops without changing their sleep interval."""
from contextlib import contextmanager
import json
import os
import sys
import threading
import time


class FeedbackTrace:
    def __init__(self, label, interval, invocation=None):
        from r1pro_abilities.managed_gate import SCOPE
        task, parent = SCOPE.get()
        self.rows = []
        self.next_release = None
        self.info = dict(loop=label, interval_ns=round(interval * 1e9), task=task,
                         invocation=invocation or parent, tid=threading.get_native_id(), pid=os.getpid())

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if not self.rows:
            return
        try:
            raw = (json.dumps(dict(self.info, samples=self.rows), separators=(",", ":")) + "\n").encode()
            fd = os.open("/tmp/embodied-ability-feedback.jsonl",
                         os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
            try:
                if os.write(fd, raw) != len(raw):
                    raise OSError("Incomplete feedback trace")
            finally:
                os.close(fd)
        except OSError as error:
            print(f"Feedback trace unavailable: {error}", file=sys.stderr)

    @contextmanager
    def sample(self):
        started = time.monotonic_ns()
        cpu = time.thread_time_ns()
        try:
            yield
        finally:
            charged = time.thread_time_ns() - cpu
            self.rows.append(dict(release_ns=self.next_release, start_ns=started,
                                  finish_ns=time.monotonic_ns(), thread_cpu_ns=charged))

    def wait(self, sleeper, interval):
        self.next_release = time.monotonic_ns() + round(interval * 1e9)
        sleeper(interval)
