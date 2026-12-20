"""Read-only load generated inside a Windows Edge tab opened on the native Studio gateway."""
import json
import os
from pathlib import Path
import select
import subprocess
import threading
import time


def save(path, value):
    with path.open("x") as handle:
        json.dump(value, handle, indent=2)


class StudioBrowser:
    def __init__(self, client, port, trial, scene):
        self.client = client
        self.origin = "http://127.0.0.1:" + str(port)
        self.dir = trial / "background-browser"
        self.scene = scene
        self.stop_sampling = threading.Event()
        self.thread = None
        self.proc = None
        self.failed = None

    def request(self, op, config=None, timeout=25):
        req = {"op": op}
        if config:
            req["cfg"] = config
        start = time.monotonic_ns()
        self.proc.stdin.write(json.dumps(req).encode() + b"\n")
        self.proc.stdin.flush()
        if not select.select([self.proc.stdout], [], [], timeout)[0]:
            raise TimeoutError("browser response deadline " + op)
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("browser pipe closed " + op)
        reply = json.loads(line)
        finish = time.monotonic_ns()
        if not reply.get("ok"):
            raise RuntimeError("browser " + str(reply.get("stage")) + " " + str(reply.get("reason")))
        return dict(reply, host_request_ns=start, host_received_ns=finish)

    def watch(self):
        try:
            with (self.dir / "samples.jsonl").open("x", buffering=1) as handle:
                while not self.stop_sampling.is_set():
                    row = self.request("sample")
                    handle.write(json.dumps(row) + "\n")
                    self.stop_sampling.wait(0.4)
        except Exception as exc:
            self.failed = type(exc).__name__ + " " + str(exc)[:100]

    def close(self):
        if self.proc:
            self.proc.stdin.close()
            try:
                self.proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self.proc.terminate()
                self.proc.wait(timeout=10)
            self.proc.stdout.close()

    def __enter__(self):
        self.dir.mkdir()
        self.start_unix_ns = time.time_ns()
        script = Path(__file__).with_name("studio_browser_probe211.cjs").resolve()
        win_path = subprocess.check_output(["wslpath", "-w", str(script)], text=True).strip()
        self.proc = subprocess.Popen(["/mnt/d/node/node.exe", win_path], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0,
                                     env={k:v for k,v in os.environ.items() if k in ("PATH","WSL_INTEROP","WSL_DISTRO_NAME","SYSTEMROOT")})
        try:
            cfg = dict(origin=self.origin, project=self.client.resolve_project(), robot=self.client.robot_id,
                       scene=self.scene, token=self.client.token)
            identity = self.request("init", cfg, timeout=100)
            del cfg
            save(self.dir / "identity.json", identity)
            due = time.monotonic() + 180
            with (self.dir / "bootstrap.jsonl").open("x", buffering=1) as log:
                while True:
                    row = self.request("sample")
                    log.write(json.dumps(row) + "\n")
                    s = row["sample"]
                    if all(s[key] > 0 for key in ("snapshot", "status", "glb")):
                        break
                    if time.monotonic() >= due:
                        raise TimeoutError("native browser load preflight did not qualify")
                    time.sleep(0.5)
            save(self.dir / "start.json", row)
            self.thread = threading.Thread(target=self.watch, name="browser-evidence", daemon=True)
            self.thread.start()
            return self
        except Exception as exc:
            save(self.dir / "startup-failure.json", {"reason":str(exc)[:160], "type":type(exc).__name__})
            self.close()
            raise

    def __exit__(self, exc_type, exc, tb):
        from studio_host_power import collect
        self.stop_sampling.set()
        self.thread.join(timeout=28)
        ended = time.time_ns()
        row = dict(closed=False, sampling_error=self.failed)
        try:
            if not self.thread.is_alive() and not self.failed:
                row = self.request("stop", timeout=50)
            elif self.thread.is_alive():
                row["sampling_error"] = "browser sampler did not exit"
        except (OSError, RuntimeError, TimeoutError) as problem:
            row["sampling_error"] = type(problem).__name__
        finally:
            try:
                self.close()
            except (OSError, subprocess.TimeoutExpired) as problem:
                row["cleanup_error"] = type(problem).__name__
            save(self.dir/"end.json", dict(row,process_exit=self.proc.poll()))
        try:
            power = collect(self.start_unix_ns, ended)
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as problem:
            power = dict(verified=False, uninterrupted=False, error=type(problem).__name__)
        save(self.dir/"host-power-event.json", power)
