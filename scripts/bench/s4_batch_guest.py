"""Run concurrent, non-actuating class-3 A* route batches in a StarryOS guest."""
import ctypes as ct
import errno
import hashlib
import inspect
from pathlib import Path
import json
import os
import queue
import sys
import threading
import time
from types import SimpleNamespace
from urllib.parse import urlencode
from urllib.request import ProxyHandler, build_opener, install_opener, urlopen

from r1pro_abilities.managed_accel import Status, check, library
from semantic_robot_sdk_r1pro.providers.local_navigation_algorithms import astar, smooth_path
from semantic_robot_sdk_r1pro.providers.navigation_map import RuntimeSceneNavigationMapSource


def produce(worker, grid, endpoints, batch_size, output, stop):
    lib = library()
    while not stop.is_set():
        job, status = ct.c_uint64(), Status()
        record = dict(worker=worker, tid=threading.get_native_id(), task_class=3, paths=0)
        ok = False
        try:
            try:
                check(lib.emb_acc_worker_submit(3, 60_000_000_000, ct.byref(job)))
            except OSError as error:
                if error.errno != errno.EDQUOT or job.value:
                    raise
                # No job was admitted. The next submit still passes through the kernel gate.
                record.update(admission_errno=error.errno, denied_ns=time.monotonic_ns())
                stop.wait(.05)
                continue
            record["job"] = job.value
            while True:
                check(lib.emb_acc_query(job.value, ct.byref(status)))
                if status.state != 1:
                    break
                record["last_queued_ns"] = time.monotonic_ns()
                record.setdefault("first_queued_ns", record["last_queued_ns"])
                time.sleep(.005)
            if status.state != 2 or status.flags:
                raise RuntimeError("Background planner did not receive a valid grant")
            record.update(submitted_ns=status.submitted_ns, begin_ns=time.monotonic_ns())
            cpu = time.thread_time_ns()
            digest = hashlib.sha256()
            for i in range(batch_size):
                start, goal = endpoints[::1 if (i + worker) % 2 == 0 else -1]
                path = astar(grid, start, goal)
                waypoints = smooth_path(path, grid)
                assert len(waypoints) >= 2 and path[0] == grid.cell_to_world(grid.world_to_cell(*start)) and path[-1] == grid.cell_to_world(grid.world_to_cell(*goal))
                digest.update(json.dumps(waypoints, separators=(",", ":")).encode())
                record["paths"] += 1
                if i == 0:
                    record.update(first_route=waypoints, first_grid_cells=len(path))
            record.update(cpu_ns=time.thread_time_ns()-cpu, end_ns=time.monotonic_ns(), path_digest=digest.hexdigest())
            ok = True
        except Exception as error:
            record.update(error=type(error).__name__, detail=str(error)[:200])
            stop.set()
        finally:
            try:
                if job.value:
                    check(lib.emb_acc_query(job.value, ct.byref(status)))
                    if status.state == 1:
                        check(lib.emb_acc_cancel(job.value))
                    elif status.state == 2:
                        check(lib.emb_acc_worker_finish(job.value, int(ok)))
                    check(lib.emb_acc_query(job.value, ct.byref(status)))
                    record.update(terminal=status.state, finished_ns=status.finished_ns)
                    check(lib.emb_acc_reap(job.value))
                    record["reaped"] = True
            except Exception as error:
                record.update(cleanup_error=type(error).__name__, detail=str(error)[:200])
                stop.set()
            output.put(record)


def main(url):
    install_opener(build_opener(ProxyHandler({})))
    base = url.rsplit("/", 1)[0]
    def request(endpoint):
        with urlopen(endpoint, timeout=10) as response:
            return response.read()
    def report(phase, **fields):
        data = dict(phase=phase, pid=os.getpid(), guest_ns=time.monotonic_ns(), **fields)
        return request(url+"?"+urlencode({"sample":json.dumps(data, separators=(",", ":"))})).strip()
    stop = threading.Event()
    received = queue.Queue(maxsize=32)
    workers = []
    jobs = 0
    denied = 0
    failed = False
    try:
        cfg = json.loads(request(base+"/input"))
        endpoints = [tuple(x) for x in cfg["endpoints"]]
        source = RuntimeSceneNavigationMapSource(base, cfg["scene"])
        state = SimpleNamespace(generation=cfg["generation"], base_pose=SimpleNamespace(position=endpoints[0]))
        goal = SimpleNamespace(frame_id="world", position=endpoints[1])
        grid = source.get_occupancy(robot_id=cfg["robot_id"], state=state, goal=goal)
        cells = sorted(grid.occupied)
        if not cells or len(endpoints) != 2 or endpoints[0] == endpoints[1]:
            raise ValueError("No real obstacle map or distinct station pair")
        grid_sha = hashlib.sha256(json.dumps(cells, separators=(",", ":")).encode()).hexdigest()
        report("map", scene=cfg["scene"], generation=cfg["generation"], occupied=len(cells),
               grid_digest=grid_sha, origin=grid.origin_xy, resolution_m=grid.resolution_m,
               sdk_sha256={obj.__name__:hashlib.sha256(Path(inspect.getfile(obj)).read_bytes()).hexdigest()
                           for obj in (astar,RuntimeSceneNavigationMapSource)},
               width=grid.width, height=grid.height, endpoints=endpoints)
        for index in range(2):
            thread = threading.Thread(target=produce, daemon=True, args=(index,grid,endpoints,cfg["batch_size"],received,stop))
            thread.start()
            workers.append(thread)
        while any(t.is_alive() for t in workers) or not received.empty():
            try:
                events = [received.get(timeout=.25)]
            except queue.Empty:
                events = []
            while len(events)<4:
                try:
                    events.append(received.get_nowait())
                except queue.Empty:
                    break
            rejected = [r for r in events if "admission_errno" in r]
            events = [r for r in events if "admission_errno" not in r]
            denied += len(rejected)
            jobs += len(events)
            failed |= any(j.get("error") or j.get("cleanup_error") for j in events)
            if report("working", jobs=jobs, events=events, admission_rejections=rejected)==b"stop":
                stop.set()
        report("error" if failed else "released", jobs=jobs, admission_denied=denied, joined=all(not t.is_alive() for t in workers))
    except Exception as error:
        stop.set()
        report("error", error=type(error).__name__, detail=str(error)[:240], jobs=jobs)


if __name__ == "__main__":
    main(sys.argv[1])
