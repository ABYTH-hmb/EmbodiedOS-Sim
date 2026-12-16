"""Drive the live FollowRoute feedback path from a periodic guest worker."""
from importlib.util import find_spec
from concurrent.futures import ThreadPoolExecutor
import threading
import time

from .execution import ExecutionStatus, ROUTE_WRITER
from .managed_gate import SCOPE

if find_spec(__package__ + ".managed_cycles") is None:
    from .feedback_trace import FeedbackTrace as RouteTrace
else:
    from .managed_cycles import ScheduledFeedbackTrace as RouteTrace

ACTIVE = (ExecutionStatus.ACCEPTED, ExecutionStatus.RUNNING)
INTERVAL_NS = 20_000_000


class RouteIO:
    """One reader per route. The control job still waits for, and charges, all elapsed time."""
    def __init__(self, pool, command):
        self.pool = pool
        self.command = command
        self.timings = []

    def _measure(self, kind, callback, *args):
        start = time.monotonic_ns()
        cpu = time.thread_time_ns()
        try:
            return callback(*args)
        finally:
            self.timings.append(dict(kind=kind, tid=threading.get_native_id(), start_ns=start,
                                     finish_ns=time.monotonic_ns(), cpu_ns=time.thread_time_ns()-cpu))

    @staticmethod
    def _read_command(sdk, command):
        # Preserve the original SDK calls and order, including the feedback cursor.
        return list(sdk.commands.feedback(command)), sdk.commands.get(command)

    def read_command(self, sdk, command):
        if command != self.command:
            raise RuntimeError("Different command on the active route")
        return self.pool.submit(self._measure, "command", self._read_command, sdk, command).result()

    @staticmethod
    def _read_state(sdk):
        return sdk.state.snapshot(), sdk.state.capabilities().tools

    def persist(self, write, record):
        return self.pool.submit(self._measure, "persist", write, record).result()

    def read_state(self, sdk):
        return self.pool.submit(self._measure, "load_state", self._read_state, sdk).result()


class RouteFeedback:
    def __init__(self, service, record):
        self.service = service
        self.invocation = record.invocation_id
        self.command = record.command_id
        self.task = record.task_name
        self.loaded = bool(record.request.get("carrying_object"))
        self.stopped = threading.Event()
        self.lock = threading.Lock()
        self.latest = record.to_dict()
        self.worker = threading.Thread(target=self.run, daemon=True, name="route-feedback")

    def read(self, after):
        with self.lock:
            snapshot = self.latest.copy()
        snapshot["feedback"] = [e for e in snapshot["feedback"] if e["sequence"] > after]
        return snapshot

    def close(self):
        self.stopped.set()
        self.worker.join()

    def run(self):
        writer_token = None
        token = SCOPE.set((self.task, self.invocation))
        label = "posture_feedback" if self.task=="MoveToPosture" else "navigation_feedback"
        try:
            with ThreadPoolExecutor(max_workers=1, thread_name_prefix="route-io") as pool, RouteTrace(label, INTERVAL_NS / 1e9, self.invocation) as trace:
                reader = RouteIO(pool, self.command)
                writer_token = ROUTE_WRITER.set(reader.persist)
                trace.info.update(command=self.command, carried=self.loaded, reader="sdk-io-persist")
                release = time.monotonic_ns()
                while not self.stopped.is_set():
                    delay = (release - time.monotonic_ns()) / 1e9
                    if delay > 0 and self.stopped.wait(delay):
                        break
                    wake = time.monotonic_ns()
                    trace.next_release = release
                    reader.timings = []
                    with trace.sample():
                        record = self.service.executions.refresh(
                            self.service.sdk, self.invocation, command_reader=reader.read_command)
                        if self.task=="MoveToPosture":
                            record = self.service.handler.after_refresh(record)
                        else:
                            record = self.service.handler.after_refresh(record, state_reader=reader.read_state)
                        if record.command_id != self.command:
                            raise RuntimeError("Navigation command changed during feedback")
                        with self.lock:
                            self.latest = record.to_dict()
                    row = trace.rows[-1]
                    row.update(wake_ns=wake, status=record.status.value, io=reader.timings,
                               progress=record.progress, feedback_cursor=record.feedback_cursor,
                               load_check=any(v.get("kind")=="navigation.carrying_load" for v in record.observations))
                    if record.status not in ACTIVE:
                        break
                    release += INTERVAL_NS
                    # Skip expired releases instead of manufacturing catch-up samples.
                    missed = max(0, (time.monotonic_ns() - release + INTERVAL_NS - 1) // INTERVAL_NS)
                    row["skipped"] = missed
                    release += missed * INTERVAL_NS
        finally:
            if writer_token is not None:
                ROUTE_WRITER.reset(writer_token)
            SCOPE.reset(token)
