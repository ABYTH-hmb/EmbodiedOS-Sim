"""Optional rechecks of the real load sensor during native scheduler recovery."""
import ctypes
import time

from .managed_cycles import CONTROL, _active
from .managed_threads import _check


def observe_mode(trace, deadline, interval, extending, safe):
    # Query only after the real JOB_END so an overload of this cycle is visible.
    lib, profile = _active.reservation
    if lib is None or profile != CONTROL:
        raise RuntimeError("Missing registered load control thread")
    mode = ctypes.c_uint32()
    _check(lib.emb_get_mode(ctypes.byref(mode)))
    if mode.value not in (0, 1, 2):
        raise RuntimeError("Unknown scheduler mode")
    row = trace.rows[-1]
    remaining = deadline - time.monotonic()
    # Keep the existing acquisition deadline. Leave room for the longest
    # observed sensor read in this invocation as well as the normal wait.
    longest_ns = max(r["finish_ns"] - r["start_ns"] for r in trace.rows)
    row.update(mode_after_job=mode.value, recovery_observation=extending,
               load_accepted=bool(safe), remaining_ns=round(remaining * 1e9))
    return mode.value != 0 and remaining > interval + longest_ns / 1e9
