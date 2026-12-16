"""Run two background depth analysis jobs when testing the guest planning queue.

The first grant is held at an explicit test barrier until the two contenders arrive.
Barrier time is excluded from the image calculation and from performance reporting.
"""
import ctypes as ct
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import threading
import time
import zlib

from r1pro_abilities.managed_accel import Status, check, library


def depth_pixels(content):
    """Reconstruct the native 16-bit grayscale image from the original PNG scanlines."""
    if content[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Expected a PNG frame")
    pos = 8
    parts = []
    while pos + 12 <= len(content):
        size = int.from_bytes(content[pos:pos+4], "big")
        chunk = content[pos+4:pos+8]
        data = content[pos+8:pos+8+size]
        if zlib.crc32(chunk + data) != int.from_bytes(content[pos+8+size:pos+12+size], "big"):
            raise ValueError("Corrupt PNG chunk")
        if chunk == b"IHDR":
            width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", data)
            if (depth, color, compression, filtering, interlace) != (16, 0, 0, 0, 0):
                raise ValueError("Expected non-interlaced 16-bit grayscale depth")
        if chunk == b"IDAT":
            parts.append(data)
        if chunk == b"IEND":
            break
        pos += size + 12
    stride = 2 * width
    source = zlib.decompress(b"".join(parts))
    if len(source) != height * (stride + 1):
        raise ValueError("Unexpected scanline length")
    previous = bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        filt = source[start]
        row = bytearray(source[start+1:start+1+stride])
        if filt:
            if filt > 4:
                raise ValueError("Invalid PNG filter")
            for i, byte in enumerate(row):
                left = row[i-2] if i >= 2 else 0
                up = previous[i]
                if filt == 1:
                    prediction = left
                elif filt == 2:
                    prediction = up
                elif filt == 3:
                    prediction = (left + up) // 2
                else:
                    corner = previous[i-2] if i >= 2 else 0
                    estimate = left + up - corner
                    a, b, c = abs(estimate-left), abs(estimate-up), abs(estimate-corner)
                    prediction = left if a <= b and a <= c else (up if b <= c else corner)
                row[i] = (byte + prediction) & 255
        yield y, struct.unpack(">" + str(width) + "H", row)
        previous = row


def device_counters():
    with open("/dev/embodied") as f:
        return {k:int(v) for k, v in (line.split() for line in f if line.strip())}


def wait_until(predicate, seconds=45):
    end = time.monotonic() + seconds
    while not predicate():
        if time.monotonic() >= end:
            raise TimeoutError("Queue contention handshake timed out")
        time.sleep(.01)


def run(frame_path, expected_hash, out):
    content = Path(frame_path).read_bytes()
    if hashlib.sha256(content).hexdigest() != expected_hash:
        raise ValueError("Depth image differs from the saved camera receipt")
    out.mkdir(exist_ok=False)
    first_granted = threading.Event()
    second_queued = threading.Event()
    failures = []
    def work(label, near_limit):
        event = dict(label=label, threshold_mm=near_limit, frame_sha256=expected_hash)
        job = ct.c_uint64()
        status = Status()
        lib = library()
        success = False
        try:
            check(lib.emb_acc_worker_submit(3, 60_000_000_000, ct.byref(job)))
            event["job"] = job.value
            def state():
                check(lib.emb_acc_query(job.value, ct.byref(status)))
                return status.state
            if label == "waiting":
                if state() != 1:
                    raise RuntimeError("Background contender was not observed queued")
                second_queued.set()
            wait_until(lambda: state() != 1)
            if status.state != 2:
                raise RuntimeError(f"Missing grant: {status.state}")
            event.update(submitted_ns=status.submitted_ns, grant_observed_ns=time.monotonic_ns())
            if label == "holder":
                first_granted.set()
            event["compute_begin_ns"] = time.monotonic_ns()
            event["near_pixels"] = sum(sum(0 < mm <= near_limit for mm in row) for y, row in depth_pixels(content))
            event["compute_end_ns"] = time.monotonic_ns()
            if label == "holder":
                wait_until(lambda: second_queued.is_set() and device_counters()["accel_used_slots"] == 3)
                event["barrier_slots"] = device_counters()["accel_used_slots"]
            success = True
        except Exception as error:
            event["error"] = str(error)
            failures.append(label)
        finally:
            if job.value:
                check(lib.emb_acc_query(job.value, ct.byref(status)))
                if status.state == 1:
                    check(lib.emb_acc_cancel(job.value))
                elif status.state == 2:
                    check(lib.emb_acc_worker_finish(job.value, int(success)))
                check(lib.emb_acc_query(job.value, ct.byref(status)))
                event.update(terminal=status.state, finished_ns=status.finished_ns)
                check(lib.emb_acc_reap(job.value))
            (out/(label+".json")).write_text(json.dumps(event))
    holder = threading.Thread(target=work, args=("holder", 1000))
    holder.start()
    wait_until(first_granted.is_set)
    waiting = threading.Thread(target=work, args=("waiting", 2000))
    waiting.start()
    wait_until(second_queued.is_set)
    (out/"ready").write_text("ready")
    for thread in (holder, waiting):
        thread.join()
    if failures:
        raise RuntimeError("One or more background jobs failed")


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
