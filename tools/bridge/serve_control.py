#!/usr/bin/env python3
"""Connect installed Semantic Robot Skills to one local simulated StarryOS controller."""

import argparse
import fcntl
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
from threading import Event, Lock
import time
import urllib.error

from control_actions import execute
from control_contract import COMPATIBLE_VERSIONS, SKILL, VERSION, validate_execution
from decision_backends import LinuxDecisionBackend
from mission import Mission, authorized_step
from prepared_guest import DEFAULT_MANIFEST, load as load_prepared, qemu_command
from verify import Bridge, QEMU_CONFIG, ROBOT, ROOT, STAMP, WORKSPACE, SemanticScene, edge_identity, require
from vision import VisionChannel


RUN_DIR = ROOT / "build/run"
STATE = RUN_DIR / "starry-control.json"
LOCK = RUN_DIR / "starry-control.lock"
DEFAULT_ROOTFS_CACHE = ROOT / "build/cache/starry-rootfs"


class SingleInstance:
    def __init__(self):
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        self.file = LOCK.open("a+")
        try:
            fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            self.file.seek(0)
            owner = self.file.read().strip() or "unknown"
            self.file.close()
            raise RuntimeError("another StarryOS control service owns the lock (pid={})".format(owner)) from error
        self.file.seek(0)
        self.file.truncate()
        self.file.write(str(os.getpid()) + "\n")
        self.file.flush()

    def close(self):
        fcntl.flock(self.file, fcntl.LOCK_UN)
        self.file.close()


def write_state(status, output, guest=None, detail=None, backend="starry"):
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    state = {
        "status": status,
        "bridge_pid": os.getpid(),
        "guest_pid": guest.pid if guest is not None and guest.poll() is None else None,
        "output": str(output.resolve()),
        "decision_backend": backend,
    }
    if detail:
        state["detail"] = detail
    temporary = STATE.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2) + "\n")
    temporary.replace(STATE)


def remove_owned_state():
    try:
        state = json.loads(STATE.read_text())
        if state.get("bridge_pid") == os.getpid():
            STATE.unlink()
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        pass


def terminate_guest(guest):
    if guest is None or guest.poll() is not None:
        return
    try:
        os.killpg(guest.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        guest.wait(timeout=12)
    except subprocess.TimeoutExpired:
        os.killpg(guest.pid, signal.SIGKILL)
        guest.wait(timeout=5)


def shutdown_on_signal(signum, _frame):
    raise KeyboardInterrupt("received signal {}".format(signum))


PREPARED_INIT = ('init=/bin/sh HOME=/root USER=root HOSTNAME=starry -- -c '
                 '"export PS1=$USER@$HOSTNAME:~#; exec /bin/sh -i"')


def start_prepared_guest(manifest, log, log_path):
    prepared = load_prepared(manifest)
    command = qemu_command(prepared) + ["-append", PREPARED_INIT]
    guest = subprocess.Popen(command, cwd=WORKSPACE, stdin=subprocess.PIPE,
                             stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            if guest.poll() is not None:
                raise RuntimeError("prepared StarryOS exited before the shell prompt")
            with log_path.open("rb") as output:
                output.seek(0, os.SEEK_END)
                output.seek(max(0, output.tell() - 8192))
                observed = output.read()
            if b"root@starry:" in observed:
                agent = "/usr/bin/embodied-edge-agent 10.0.2.2 18463 18467 --serve\n"
                guest.stdin.write(agent.encode())
                guest.stdin.flush()
                return guest
            time.sleep(0.2)
        raise RuntimeError("prepared StarryOS did not reach the shell prompt within 180 seconds")
    except BaseException:
        terminate_guest(guest)
        raise


class Controller:
    def __init__(self, scene, bridge, conn, vision, output, linux_backend=None):
        self.scene, self.bridge, self.conn, self.vision = scene, bridge, conn, vision
        self.output = output
        self.linux_backend = linux_backend or LinuxDecisionBackend()
        self.lock = Lock()
        self.active = None
        self.mission = None

    def authorize(self, execution_id):
        if not isinstance(execution_id, str) or not re.fullmatch(r"rex-[a-f0-9-]{36}", execution_id):
            raise ValueError("invalid Semantic execution identity")
        execution = self.scene.api("/robot-executions/" + execution_id)["execution"]
        if ((execution.get("id"), execution.get("robot_id"), execution.get("skill_name"))
                != (execution_id, ROBOT, SKILL) or execution.get("skill_version") not in COMPATIBLE_VERSIONS
                or not execution.get("project_id")):
            raise ValueError("execution does not belong to this StarryOS robot and skill")
        return execution

    def run(self, execution_id, input_data):
        action, value, backend_name = validate_execution(input_data)
        execution = self.authorize(execution_id)
        if execution["status"] not in ("queued", "running") or validate_execution(execution["input"]) != (action, value, backend_name):
            raise ValueError("execution cannot start or differs from the approved input")

        with self.lock:
            require(self.active is None, "StarryOS already controls another execution")
            self.scene.bind(execution["project_id"])
            path = self.output / (execution_id + ".json")
            with path.open("x") as file:
                file.write(json.dumps({"execution_id": execution_id, "status": "started"}) + "\n")
            activity = {"id": execution_id, "done": Event(), "held": False}
            self.active = activity
            self.scene.cancel.clear()

        evidence = {"execution_id": execution_id, "semantic_run_id": execution.get("run_id"),
                    "decision_backend": backend_name, "timings_ns": {"bridge_received": time.time_ns()},
                    "model_selected_input": execution["input"], "project_id": execution["project_id"],
                    "scene_id": self.scene.scene_id, "scene_generation": self.scene.generation,
                    "connections": [], "exchanges": []}
        backend = self.bridge if backend_name == "starry" else self.linux_backend
        backend.evidence = evidence
        backend.task = backend_name + "-" + hashlib.sha256(execution_id.encode()).hexdigest()[:20]
        result = None
        try:
            self.scene.observe()
            evidence["timings_ns"]["scene_validated"] = time.time_ns()
            if backend_name == "starry" and self.conn is None:
                self.conn = self.bridge.accept(4)
            evidence["timings_ns"]["decision_backend_ready"] = time.time_ns()
            if backend_name == "linux" and action == "center_green":
                raise ValueError("center_green requires the StarryOS vision backend")
            result = execute(self.scene, backend, self.conn, self.vision, action, value, evidence)
            result["decision_backend"] = backend_name
        except (OSError, EOFError, ValueError, RuntimeError) as error:
            evidence["error"] = "Semantic HTTP error {}".format(error.code) if isinstance(
                error, urllib.error.HTTPError) else str(error)
            if backend_name == "starry" and isinstance(error, (OSError, EOFError)) and not isinstance(error, urllib.error.HTTPError):
                if self.conn:
                    self.conn.close()
                    self.conn = None
        finally:
            # A successful terminal command already has a verified final state.
            # Holding every success adds another simulator RPC and changes the
            # state that the next command observes. Keep hold synchronous only
            # for failure, cancellation and transport uncertainty.
            must_hold = result is None or "error" in evidence or self.scene.cancel.is_set()
            if must_hold:
                try:
                    self.scene.hold()
                    activity["held"] = bool(self.scene.observe()["in_hold"])
                    evidence["timings_ns"]["hold_confirmed"] = time.time_ns()
                    if not activity["held"]:
                        evidence.setdefault("error", "could not verify final hold")
                except Exception:
                    evidence.setdefault("error", "could not verify final hold")
            else:
                evidence["successful_hold_skipped"] = True
            with self.lock:
                try:
                    if self.scene.cancel.is_set():
                        evidence.setdefault("error", "motion cancelled")
                    evidence["confirmed_hold"] = activity["held"]
                    if result is not None:
                        evidence["result"] = result
                    evidence["timings_ns"]["bridge_finished"] = time.time_ns()
                    path.write_text(json.dumps(evidence, indent=2) + "\n")
                finally:
                    activity["done"].set()
                    self.active = None

        if "error" in evidence:
            return {"error": evidence["error"]}
        print("{} {} -> {} ({} commands)".format(execution_id, action, self.bridge.task,
                                                  len(result["command_ids"])), flush=True)
        return result

    def skill_step(self, data):
        with self.lock:
            execution = authorized_step(self.scene, data)
            require(self.active is None, "a primitive controller execution is still active")
            phase = data["phase"]
            if phase in ("begin", "dispatch"):
                self.scene.bind(execution["project_id"])
            if phase == "begin" and (self.mission is None or self.mission.execution["id"] != execution["id"]):
                self.mission = Mission(execution, self.scene, self.output)
            mission = self.mission
            require(mission is not None and mission.execution["id"] == execution["id"],
                    "StarryOS mission has not started")
            require((self.scene.scene_id, self.scene.generation) == (mission.scene_id, mission.generation),
                    "the simulation instance or generation changed during the mission")
            try:
                if self.conn is None:
                    self.conn = self.bridge.accept(4)
                return mission.relay(self.bridge, self.conn, data, self.scene, self.vision)
            except (OSError, EOFError, ValueError, RuntimeError):
                if self.conn is not None:
                    self.conn.close()
                    self.conn = None
                raise

    def stop(self, execution_id):
        execution = self.authorize(execution_id)
        if execution["status"] != "stopping":
            raise ValueError("the platform did not request a stop")
        with self.lock:
            activity = self.active
            if activity is None:
                if self.scene.project != "/projects/" + execution["project_id"]:
                    return {"held": False}
                return {"held": bool(self.scene.observe()["in_hold"])}
            if activity["id"] != execution_id:
                raise ValueError("the requested execution does not own the controller")
            self.scene.cancel.set()
        return {"held": activity["done"].wait(7) and activity["held"]}

    def close(self):
        self.scene.cancel.set()
        with self.lock:
            activity = self.active
        if activity and not activity["done"].wait(12):
            if self.conn:
                self.conn.close()
                self.conn = None
            activity["done"].wait(3)
        if self.conn:
            with self.conn:
                if not activity or activity["done"].is_set():
                    try:
                        self.bridge.exchange(self.conn, self.bridge.next("finish", [0, 0, 0, 0, 0]))
                    except (OSError, EOFError, ValueError, RuntimeError) as error:
                        print("StarryOS did not acknowledge shutdown: {}".format(error), flush=True)


def handler_for(controller):
    class Handler(BaseHTTPRequestHandler):
        timeout = 3

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 4096:
                    raise ValueError("invalid request length")
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise ValueError("request must be an object")
                if self.path == "/control/run" and set(data) == {"execution_id", "input"}:
                    result = controller.run(data["execution_id"], data["input"])
                elif self.path == "/control/skill-step":
                    result = controller.skill_step(data)
                elif self.path == "/control/stop" and set(data) == {"execution_id"}:
                    result = controller.stop(data["execution_id"])
                else:
                    raise ValueError("unknown control request")
            except (OSError, EOFError, ValueError, RuntimeError, KeyError) as error:
                result = {"error": "Semantic HTTP error {}".format(error.code) if isinstance(
                    error, urllib.error.HTTPError) else str(error)}
            payload = json.dumps(result).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--api", default="http://127.0.0.1:3000/api/v1")
    parser.add_argument("--camera-origin", default="http://127.0.0.1:8036")
    parser.add_argument("--secrets", type=Path, default=Path.home() / ".local/share/semantic/configs/secrets.json")
    parser.add_argument("--rootfs-cache", type=Path, default=DEFAULT_ROOTFS_CACHE,
                        help="persistent extracted rootfs/cache directory for repeated demo starts")
    parser.add_argument("--no-rootfs-cache", action="store_true",
                        help="use the original disposable test rootfs behavior")
    parser.add_argument("--guest-mode", choices=("test", "prepared"), default="test")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    instance = SingleInstance()
    old_handlers = {}
    for watched in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        old_handlers[watched] = signal.signal(watched, shutdown_on_signal)
    scene = SemanticScene(args.api, args.secrets)
    args.out.mkdir(parents=True, exist_ok=True)
    here = Path(__file__).resolve().parent
    guest, controller, staged = None, None, False
    try:
        write_state("starting", args.out)
        log_path = args.out / "qemu.log"
        with socket.socket() as control, socket.socket() as images, log_path.open("w") as log:
            for listener, port in ((control, 18463), (images, 18467)):
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                listener.bind(("127.0.0.1", port))
                listener.listen(4)
            vision = VisionChannel(images, args.camera_origin)
            sha = edge_identity()
            if args.guest_mode == "test":
                with QEMU_CONFIG.open("x") as config:
                    staged = True
                    template = QEMU_CONFIG.with_suffix(".toml.in").read_text()
                    config.write(template.replace("10.0.2.2 18463", "10.0.2.2 18463 18467 --serve")
                                 .replace("timeout = 330", "timeout = 43260"))
                STAMP.write_text(sha + "\n")
                guest_env = dict(os.environ, FEATURES="embodied")
                if not args.no_rootfs_cache:
                    args.rootfs_cache.mkdir(parents=True, exist_ok=True)
                    guest_env["AXBUILD_STARRY_ROOTFS_SCOPE_DIR"] = str(args.rootfs_cache.resolve())
                guest = subprocess.Popen(
                    ["cargo", "xtask", "starry", "test", "qemu", "--arch", "riscv64", "-c", "embodied-bridge"],
                    cwd=WORKSPACE, env=guest_env, stdout=log,
                    stderr=subprocess.STDOUT, start_new_session=True)
            else:
                guest = start_prepared_guest(args.manifest.resolve(), log, log_path)
            write_state("waiting-for-guest", args.out, guest, "guest_mode={}".format(args.guest_mode))
            handshake = {"connections": []}
            bridge = Bridge(control, sha, handshake, guest)
            print("Waiting for StarryOS, see " + str(args.out / "qemu.log"), flush=True)
            # A clean StarryOS release build can exceed the old 800-second
            # window on the 101 VM, especially when the feature set changes.
            conn = bridge.accept(1800)
            (args.out / "guest.json").write_text(json.dumps(handshake, indent=2) + "\n")
            controller = Controller(scene, bridge, conn, vision, args.out, LinuxDecisionBackend())
            try:
                with ThreadingHTTPServer(("127.0.0.1", 18464), handler_for(controller)) as server:
                    scene.install_skill(SKILL, [here / "skill/SKILL.md", here / "skill/control_skill.py",
                                                here / "control_contract.py", here / "skill/requirements.lock"], VERSION)
                    write_state("ready", args.out, guest, "Semantic callback and StarryOS guest are connected")
                    print("STARRY_CONTROL_READY skill={}@{}".format(SKILL, VERSION), flush=True)
                    server.timeout = 0.5
                    while guest.poll() is None:
                        server.handle_request()
                    raise RuntimeError("StarryOS exited; see qemu.log")
            except KeyboardInterrupt:
                print("Closing StarryOS control service", flush=True)
            finally:
                controller.close()
    finally:
        try:
            write_state("stopping", args.out, guest)
        finally:
            terminate_guest(guest)
            if staged:
                QEMU_CONFIG.unlink(missing_ok=True)
            remove_owned_state()
            for watched, handler in old_handlers.items():
                signal.signal(watched, handler)
            instance.close()


if __name__ == "__main__":
    main()
