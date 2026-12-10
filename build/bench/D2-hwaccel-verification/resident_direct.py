"""Run the original three-way mixed workload with the full benchmark load inside one OS."""
import http.server
import json
import multiprocessing
import sys
import threading
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0,"scripts/bench")
from exp_d_mixed_concurrency import run_concurrent_round
import load_worker


def active(stats):
    return (stats.get("alive_cpu_workers") == 4 and stats.get("alive_memory_workers") == 1
            and all(stats.get(k, 0) > 0 for k in ("plan_ok", "snapshots", "glb_ok")))


def overlapped(start, end):
    return (active(start) and active(end)
            and all(end[k] > start[k] for k in ("plan_ok", "snapshots"))
            and (end.get("glb_stream_bytes", 0) > start.get("glb_stream_bytes", 0)
                 or end["glb_ok"] > start["glb_ok"]))


def worker(gate, connection):
    sys.argv = ["load_worker.py", gate, *connection]
    load_worker.main()


def measure(client, iterations, connection):
    ready, stop = threading.Event(), threading.Event()
    latest = {}
    class Heartbeat(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def report(self, stats):
            nonlocal latest
            latest = dict(stats, received_s=time.monotonic())
            if active(latest):
                ready.set()
            body = b"end" if stop.is_set() else b"go"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self.report(json.loads(urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)["stats"][0]))

        def do_POST(self):
            self.report(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))

    with http.server.HTTPServer(("127.0.0.1", 0), Heartbeat) as server:
        gate = f"http://127.0.0.1:{server.server_port}/progress"
        child = multiprocessing.get_context("fork").Process(target=worker, args=(gate, connection))
        child.start()
        receiver = threading.Thread(target=server.serve_forever, daemon=True)
        receiver.start()
        try:
            if not ready.wait(180):
                raise RuntimeError("no verifiable strong interference before mixed calls")
            before = latest
            start = time.monotonic()
            data = run_concurrent_round(client, 3, iterations, "direct", "s4")
            end, inside = time.monotonic(), latest
            data["interference_receipt"] = dict(before=before, latest_during=inside,
                foreground_s=end-start, heartbeat_age_s=end-inside["received_s"],
                verified=(overlapped(before,inside) and 0 <= end-inside["received_s"] < 30))
            return data
        finally:
            stop.set()
            child.join(75)
            server.shutdown()
            if child.is_alive():
                raise RuntimeError("private background worker did not exit after receiving its stop signal")
            if child.exitcode:
                raise RuntimeError(f"private background worker exited with {child.exitcode}")


if __name__ == "__main__":
    import argparse
    import common
    parser = argparse.ArgumentParser()
    parser.add_argument("--linux", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--iters", type=int, default=30)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    studio, runtime = "http://127.0.0.1:19300", "http://127.0.0.1:19336"
    pw = args.linux / "admin-password"
    client = common.SemanticClient(studio,runtime,"admin",pw.read_text().strip(),target="linux",timeout=12,ability_timeout=15)
    client.login()
    assert client.get_device().get("status") in {"ready","idle","interrupted"}
    result = {"idle": run_concurrent_round(client,3,args.iters,"direct","idle")}
    result["s4"] = measure(client,args.iters,[studio,runtime,str(pw),"linux"])
    (args.out/"result.json").write_text(json.dumps(dict(group="L0-0.1.4",iters=args.iters,platform=result),indent=2))
