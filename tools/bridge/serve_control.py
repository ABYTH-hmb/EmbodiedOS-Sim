#!/usr/bin/env python3
"""Connect installed Semantic Robot Skills to one local simulated StarryOS controller."""

import argparse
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
import urllib.error

from control_actions import execute
from control_contract import COMPATIBLE_VERSIONS, SKILL, VERSION, validate_control
from mission import Mission, authorized_step
from verify import Bridge, QEMU_CONFIG, ROBOT, STAMP, WORKSPACE, SemanticScene, edge_identity, require
from vision import VisionChannel


class Controller:
    def __init__(self, scene, bridge, conn, vision, output):
        self.scene, self.bridge, self.conn, self.vision = scene, bridge, conn, vision
        self.output = output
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
        action, value = validate_control(input_data)
        execution = self.authorize(execution_id)
        if execution["status"] not in ("queued", "running") or validate_control(execution["input"]) != (action, value):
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
                    "model_selected_input": execution["input"], "project_id": execution["project_id"],
                    "scene_id": self.scene.scene_id, "scene_generation": self.scene.generation,
                    "connections": [], "exchanges": []}
        self.bridge.evidence = evidence
        self.bridge.task = "starry-" + hashlib.sha256(execution_id.encode()).hexdigest()[:20]
        result = None
        try:
            self.scene.observe()
            if self.conn is None:
                self.conn = self.bridge.accept(4)
            result = execute(self.scene, self.bridge, self.conn, self.vision, action, value, evidence)
        except (OSError, EOFError, ValueError, RuntimeError) as error:
            evidence["error"] = "Semantic HTTP error {}".format(error.code) if isinstance(
                error, urllib.error.HTTPError) else str(error)
            if isinstance(error, (OSError, EOFError)) and not isinstance(error, urllib.error.HTTPError):
                if self.conn:
                    self.conn.close()
                    self.conn = None
        finally:
            try:
                self.scene.hold()
                activity["held"] = bool(self.scene.observe()["in_hold"])
                if not activity["held"]:
                    evidence.setdefault("error", "could not verify final hold")
            except Exception:
                evidence.setdefault("error", "could not verify final hold")
            with self.lock:
                try:
                    if self.scene.cancel.is_set():
                        evidence.setdefault("error", "motion cancelled")
                    evidence["confirmed_hold"] = activity["held"]
                    if result is not None:
                        evidence["result"] = result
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
                return mission.relay(self.bridge, self.conn, data)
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
                    self.bridge.exchange(self.conn, self.bridge.next("finish", [0, 0, 0, 0, 0]))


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
    args = parser.parse_args()
    scene = SemanticScene(args.api, args.secrets)
    args.out.mkdir(parents=True)
    here = Path(__file__).resolve().parent
    guest, controller, staged = None, None, False
    try:
        with socket.socket() as control, socket.socket() as images, (args.out / "qemu.log").open("w") as log:
            for listener, port in ((control, 18463), (images, 18467)):
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                listener.bind(("127.0.0.1", port))
                listener.listen(4)
            vision = VisionChannel(images, args.camera_origin)
            sha = edge_identity()
            with QEMU_CONFIG.open("x") as config:
                staged = True
                template = QEMU_CONFIG.with_suffix(".toml.in").read_text()
                config.write(template.replace("10.0.2.2 18463", "10.0.2.2 18463 18467 --serve")
                             .replace("timeout = 330", "timeout = 43260"))
            STAMP.write_text(sha + "\n")
            guest = subprocess.Popen(
                ["cargo", "xtask", "starry", "test", "qemu", "--arch", "riscv64", "-c", "embodied-bridge"],
                cwd=WORKSPACE, env=dict(os.environ, FEATURES="embodied"), stdout=log,
                stderr=subprocess.STDOUT, start_new_session=True)
            handshake = {"connections": []}
            bridge = Bridge(control, sha, handshake, guest)
            print("Waiting for StarryOS, see " + str(args.out / "qemu.log"), flush=True)
            conn = bridge.accept(800)
            (args.out / "guest.json").write_text(json.dumps(handshake, indent=2) + "\n")
            controller = Controller(scene, bridge, conn, vision, args.out)
            try:
                with ThreadingHTTPServer(("127.0.0.1", 18464), handler_for(controller)) as server:
                    scene.install_skill(SKILL, [here / "control-skill/SKILL.md", here / "control-skill/control_skill.py",
                                                here / "control_contract.py", here / "skill/requirements.lock"], VERSION)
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
        if guest and guest.poll() is None:
            try:
                guest.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(guest.pid, signal.SIGTERM)
                guest.wait(timeout=10)
        if staged:
            QEMU_CONFIG.unlink()


if __name__ == "__main__":
    main()
