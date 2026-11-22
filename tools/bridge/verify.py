#!/usr/bin/env python3
"""Drive the Starry controller through TCP, optionally applying it to Semantic's simulator."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import math
import os
from pathlib import Path
import signal
import socket
import struct
import subprocess
from threading import Event, Lock
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from zipfile import ZIP_DEFLATED, ZipFile

from vision import VisionChannel, verify_visual_servo

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT / "source/tgoskits"
RUNTIME = WORKSPACE / "apps/starry/embodied-runtime"
EDGE_FILES = ("edge-agent/main.c", "edge-agent/vision.h", "edge-agent/vision.c",
              "edge-agent/mission.h", "edge-agent/mission.c",
              "workloads/ring.h", "workloads/ring.c")
CASE = WORKSPACE / "test-suit/starryos/embodied-bridge"
STAMP = CASE / "c/.edge-source.sha256"
QEMU_CONFIG = CASE / "qemu-riscv64.toml"
PORT = 18463
MAX_FRAME = 512
ROBOT = "r1_pro_tote_gripper-1"


def edge_identity():
    parts = "".join(hashlib.sha256((RUNTIME / name).read_bytes()).hexdigest() + "\n" for name in EDGE_FILES)
    return hashlib.sha256(parts.encode()).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_exact(sock, size, deadline):
    data = bytearray()
    while len(data) < size:
        remaining = deadline - time.monotonic()
        require(remaining > 0, "guest reply deadline exceeded")
        sock.settimeout(remaining)
        part = sock.recv(size - len(data))
        if not part:
            raise EOFError("guest closed the connection")
        data.extend(part)
    return data


def read_frame(sock, deadline):
    size, = struct.unpack("!I", read_exact(sock, 4, deadline))
    require(0 < size <= MAX_FRAME, "invalid guest response size")
    return json.loads(read_exact(sock, size, deadline))


def packet(task_id, sequence, action, values, ttl=2500, tolerance=None, fields=None):
    payload = {"version": 1, "task_id": task_id, "sequence": sequence,
               "action": action, "arguments": values, "ttl_ms": ttl}
    if tolerance is not None:
        payload["tolerance"] = tolerance
    if fields is not None:
        payload.update(fields)
    body = json.dumps(payload, separators=(",", ":")).encode("ascii")
    require(len(body) <= MAX_FRAME, "guest request exceeds frame size")
    return struct.pack("!I", len(body)) + body


class Bridge:
    def __init__(self, listener, sha, evidence, child=None):
        self.listener = listener
        self.expected_hello = {"type": "hello", "version": 1, "abi": 1, "source": sha}
        self.evidence = evidence
        self.child = child
        self.task = "bridge-" + uuid.uuid4().hex[:16]
        self.sequence = 0

    def accept(self, timeout):
        end = time.monotonic() + timeout
        self.listener.settimeout(1)
        while time.monotonic() < end:
            require(self.child is None or self.child.poll() is None, "xtask stopped before guest connected")
            try:
                conn, _ = self.listener.accept()
            except socket.timeout:
                continue
            try:
                hello = read_frame(conn, time.monotonic() + 3)
                require(hello == self.expected_hello, "guest source or kernel ABI mismatch")
                self.evidence["connections"].append(hello)
                return conn
            except Exception:
                conn.close()
                raise
        raise TimeoutError("guest did not connect")

    def next(self, action, values, ttl=2500, tolerance=None, fields=None):
        self.sequence += 1
        return packet(self.task, self.sequence, action, values, ttl, tolerance, fields)

    def exchange(self, conn, data, split=False):
        request = json.loads(data[4:])
        started = time.monotonic()
        deadline = started + request["ttl_ms"] / 1000
        conn.settimeout(request["ttl_ms"] / 1000)
        if split:
            conn.sendall(data[:2])
            time.sleep(0.01)
            conn.sendall(data[2:9])
            time.sleep(0.01)
            conn.sendall(data[9:])
        else:
            conn.sendall(data)
        response = read_frame(conn, deadline)
        finished = time.monotonic()
        require(finished <= deadline, "discarding late reply")
        require(response.get("type") == "result" and response.get("version") == 1
                and response.get("task_id") == request["task_id"]
                and response.get("sequence") == request["sequence"], "misrouted guest response")
        self.evidence["exchanges"].append({"request": request, "response": response,
                                           "round_trip_ms": round((finished - started) * 1000, 3)})
        return response


def check_result(result, status, coords, decisions=None):
    require(result["status"] == status and result["next"] == coords
            and (decisions is None or result["decisions"] == decisions),
            "unexpected guest decision: " + str(result))


def verify_protocol(bridge):
    move = bridge.next("move_target", [0, 0, 300, 0, 0])
    with bridge.accept(800) as conn:
        first = bridge.exchange(conn, move, split=True)
        check_result(first, "step", [125, 0], 1)
        require(bridge.exchange(conn, move) == first, "duplicate was executed")
        same_sequence = packet(bridge.task, bridge.sequence, "hold", [0, 0, 0, 0, 0])
        check_result(bridge.exchange(conn, same_sequence), "rejected_sequence", [0, 0], 1)

    with bridge.accept(8) as conn:
        require(bridge.exchange(conn, move) == first, "reconnect replay executed again")
        hold = bridge.next("move_target", [125, 0, 300, 0, 1])
        check_result(bridge.exchange(conn, hold), "holding", [125, 0], 2)
        check_result(bridge.exchange(conn, move), "rejected_sequence", [0, 0], 2)
        wrong = bridge.next("other", [0, 0, 0, 0, 0])
        check_result(bridge.exchange(conn, wrong), "rejected_action", [0, 0], 2)
        conn.sendall(struct.pack("!I", MAX_FRAME + 1))
        conn.settimeout(3)
        require(conn.recv(1) == b"", "invalid frame did not close the connection")

    conn = bridge.accept(8)
    try:
        conn.sendall(bridge.next("hold", [0, 0, 0, 0, 0], ttl=0))
        conn.settimeout(3)
        require(conn.recv(1) == b"", "invalid TTL did not close the connection")
    finally:
        conn.close()
    conn = bridge.accept(8)
    conn.settimeout(3)
    return conn


def verify_mission_protocol(bridge, conn):
    fields = {"subject": "tote-large-smoke", "destination": "pallet-b-slot-r1-c1",
              "operation": "grasp-object", "digest": "a" * 64}
    steps = (
        ([1, 0, 0, 0, 0], "mission_ready", fields),
        ([2, 1, 0, 0, 1], "mission_mismatch", dict(fields, subject="different-tote")),
        ([2, 1, 0, 0, 1], "mission_dispatch", dict(fields, operation="arm.follow")),
        ([2, 2, 0, 0, 1], "mission_wait", fields),
        ([3, 1, 2, 1, 1], "mission_recover", dict(fields, operation="arm.follow")),
        ([2, 2, 0, 0, 1], "mission_dispatch", dict(fields, operation="tool.close")),
        ([3, 2, 1, 1, 1], "mission_observed", dict(fields, operation="tool.close")),
        ([4, 0, 1, 0, 0], "mission_complete", fields),
    )
    for values, status, attributes in steps:
        reply = bridge.exchange(conn, bridge.next("mission", values, fields=attributes))
        check_result(reply, status, values[:2])
        require(reply["digest"] == attributes["digest"], "mission reply lost the action digest")


class SemanticScene:
    def __init__(self, base, secrets):
        url = urllib.parse.urlsplit(base)
        require(url.scheme == "http" and url.hostname in ("127.0.0.1", "localhost")
                and not url.username and not url.password, "use the local Semantic API")
        self.base = base.rstrip("/")
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.token = None
        self.cancel = Event()
        self.active_command = None
        password = json.loads(secrets.read_text())["SEMANTIC_ADMIN_PASSWORD"]
        self.token = self.api("/auth/login", {"username": "admin", "password": password})["token"]

        self.bind()

    def bind(self, expected_project=None):
        project = next((p for p in self.api("/projects")["projects"]
                        if p.get("is_active") and not p.get("archived_at")), None)
        require(project is not None and expected_project in (None, project["id"]),
                "execution does not belong to the active project")
        project_route = "/projects/" + project["id"]
        simulation = project_route + "/simulation"
        active = self.api(simulation + "/snapshot")["simulation"].get("instance")
        require(active and active["state"] == "running"
                and active["scene_key"] == "palletizing_depalletizing_tote_v1",
                "select the running local R1 Pro test scenario in Studio")
        instance_id, generation = active["instance_id"], active["generation"]
        route = simulation + "/instances/" + instance_id
        self.read_robot(route, generation)
        self.project, self.route = project_route, route
        self.robot = route + "/robots/" + ROBOT
        self.scene_id, self.generation = instance_id, generation

    def api(self, path, body=None):
        is_zip = isinstance(body, bytes)
        headers = {"Content-Type": "application/zip" if is_zip else "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        request = urllib.request.Request(self.base + path, headers=headers,
                                         data=body if is_zip or body is None else json.dumps(body).encode())
        with self.http.open(request, timeout=5) as response:
            return json.load(response)

    def observe(self):
        return self.read_robot(self.route, self.generation)

    def read_robot(self, route, generation):
        snapshot = self.api(route + "/snapshot")["snapshot"]
        robot = next((r for r in snapshot["robots"] if r["robot_id"] == ROBOT), None)
        require(robot is not None and robot["generation"] == generation,
                "R1 Pro is unavailable or the scene generation changed")
        return robot

    def pose(self):
        pose = self.observe()["base_pose"]
        require(pose["frame_id"] == "world", "expected world pose")
        x, y = pose["position"][:2]
        a, b, c, d = pose["quaternion_xyzw"]
        yaw = math.atan2(2 * (d * c + a * b), 1 - 2 * (b * b + c * c))
        return [round(1000 * x), round(1000 * y)], yaw

    def install_probe(self, motion):
        skill = "starry-motion-demo" if motion else "starry-hold-probe"
        fixtures = Path(__file__).with_name("tests") / "fixtures"
        directory = fixtures / ("motion-skill" if motion else "hold-probe")
        module = "motion.py" if motion else "probe.py"
        lock = fixtures / "hold-probe/requirements.lock"
        return self.install_skill(skill, [directory / "SKILL.md", directory / module, lock])

    def install_skill(self, skill, files, version="0.1.0"):
        name = "/robot-skills/" + skill + "/" + version
        try:
            self.api(name)
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            archive = io.BytesIO()
            with ZipFile(archive, "w", ZIP_DEFLATED) as output:
                for source in files:
                    output.write(source, source.name)
            self.api("/robot-skills", archive.getvalue())
        self.api("/devices/" + ROBOT + "/skills/" + skill + "/" + version + "/install", {})
        until = time.monotonic() + 30
        while time.monotonic() < until:
            skills = self.api("/devices/" + ROBOT)["device"]["installed_skills"]
            if any(s["name"] == skill and s["version"] == version and s["status"] == "installed"
                   for s in skills):
                return skill
            time.sleep(0.25)
        raise TimeoutError("Pilot did not install " + skill)

    def hold(self):
        self.api(self.robot + "/hold", {"scene_generation": self.generation})

    def apply_base(self, command_id, before, waypoint, yaw):
        def point(ms, coordinates):
            return {"time_from_start_seconds": ms / 1000,
                    "positions": {"x": coordinates[0] / 1000, "y": coordinates[1] / 1000, "yaw": yaw}}

        return self.apply(command_id, "base_trajectory",
                          {"frame_id": "world", "points": [point(0, before), point(1200, waypoint)]})

    def apply_axis(self, command_id, action, before, waypoint):
        if action == "move_joint":
            joint = "left_arm_joint1"
            points = [{"time_from_start_seconds": 0, "positions": {joint: before / 1000}},
                      {"time_from_start_seconds": 1, "positions": {joint: waypoint / 1000}}]
            return self.apply(command_id, "joint_trajectory",
                              {"frame_id": "base", "resources": ["left_arm"], "points": points})
        return self.apply(command_id, "gripper_command",
                          {"gripper_id": "left", "position": waypoint / 1000})

    def apply(self, command_id, kind, control):
        require(not self.cancel.is_set(), "motion cancelled")
        command = {"command_id": command_id, "scene_generation": self.generation, "type": kind,
                   "timeout_seconds": 6, kind: control}
        self.api(self.robot + "/commands", command)
        self.active_command = command_id
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            require(not self.cancel.is_set(), "motion cancelled")
            state = self.api(self.robot + "/commands/" + command_id)["command"]["status"]
            if state == "succeeded":
                return state
            require(state not in ("failed", "cancelled", "rejected"), "physical command " + state)
            time.sleep(0.1)
        raise TimeoutError("physical command did not finish")


def verify_physics(scene, bridge, conn, evidence):
    scene.hold()
    initial, yaw = scene.pose()
    evidence.update({"scene_id": scene.scene_id, "initial_mm": initial, "physical_commands": []})
    outbound = [initial[0] - 220, initial[1]]

    def travel(target, leg):
        for _ in range(5):
            before, _ = scene.pose()
            result = bridge.exchange(conn, bridge.next("move_target", before + target + [0]))
            if result["status"] == "reached":
                require(math.dist(before, target) <= 25, "incorrect reached result")
                return
            waypoint = result["next"]
            require(result["status"] == "step" and 0 < math.dist(before, waypoint) <= 125
                    and math.dist(waypoint, target) < math.dist(before, target), "unsafe trajectory segment")
            command_id = "{}-{}".format(bridge.task, result["sequence"])
            state = scene.apply_base(command_id, before, waypoint, yaw)
            after, _ = scene.pose()
            require(math.dist(after, waypoint) <= 25 and math.dist(after, target) < math.dist(before, target),
                    "physical motion disagrees with the guest waypoint")
            evidence["physical_commands"].append({"leg": leg, "command_id": command_id, "before_mm": before,
                                                   "guest_waypoint_mm": waypoint, "after_mm": after, "status": state})
        raise RuntimeError("target did not converge")

    travel(outbound, "outbound")
    before, _ = scene.pose()
    blocked = bridge.exchange(conn, bridge.next("move_target", before + initial + [1]))
    check_result(blocked, "holding", before)
    scene.hold()
    time.sleep(0.25)
    held, _ = scene.pose()
    require(math.dist(before, held) <= 15, "base moved in hold")
    evidence["injected_obstacle_hold"] = {"before_mm": before, "held_mm": held}
    travel(initial, "return")
    evidence["final_mm"], _ = scene.pose()


def verify_axes(scene, bridge, conn, evidence):
    def positions(robot):
        return {
            "move_joint": round(1000 * robot["joints"]["left_arm_joint1"]["position"]),
            "move_gripper": round(1000 * robot["grippers"]["left"]),
        }

    robot = scene.observe()
    require(not robot.get("holding_object"), "axis demo requires an empty gripper")
    baseline = positions(robot)
    joint, gripper = baseline["move_joint"], baseline["move_gripper"]
    require(-30 <= joint <= 30,
            "left joint starts at {} mrad, expected -30..30 mrad; reset the demo scene".format(joint))
    require(0 <= gripper <= 6,
            "left gripper starts at {} mm, expected 0..6 mm; reset the demo scene".format(gripper))

    evidence["axis_baselines"] = baseline
    evidence["axis_commands"] = []
    evidence["axis_final"] = {}
    for action, excursion, limit, tolerance in (
            ("move_joint", 120, 75, 8), ("move_gripper", 12, 15, 2)):
        def observed():
            return positions(scene.observe())[action]

        for target in (excursion, baseline[action]):
            for _ in range(4):
                before = observed()
                result = bridge.exchange(conn, bridge.next(action, [before, 0, target, 0, 0]))
                if result["status"] == "reached":
                    require(abs(before - target) <= tolerance, "axis reached outside tolerance")
                    break
                waypoint, unused = result["next"]
                require(result["status"] == "step" and unused == 0 and 0 < abs(waypoint - before) <= limit
                        and abs(waypoint - target) < abs(before - target), "axis waypoint is not bounded")
                command_id = "{}-{}".format(bridge.task, result["sequence"])
                state = scene.apply_axis(command_id, action, before, waypoint)
                deadline = time.monotonic() + 3
                after = observed()
                while abs(after - waypoint) > tolerance and time.monotonic() < deadline:
                    time.sleep(0.1)
                    after = observed()
                require(abs(after - waypoint) <= tolerance and abs(after - target) < abs(before - target),
                        "axis feedback disagrees with guest waypoint: {} {} -> {} -> {}".format(
                            action, before, waypoint, after))
                evidence["axis_commands"].append({"action": action, "command_id": command_id, "before": before,
                                                  "guest_waypoint": waypoint, "after": after, "status": state})
            else:
                raise RuntimeError("axis did not converge: " + action)
        require(any(command["action"] == action for command in evidence["axis_commands"]),
                "axis had no observable movement")
        evidence["axis_final"][action] = before


def verify_pilot(scene, bridge, conn, evidence, skill, motion, axes, cancel_motion, vision=None):
    """Dispatch through the same Robot Skill debug API as Studio's device view."""
    ticket = uuid.uuid4().hex
    done, claimed = Event(), Event()
    claim_lock = Lock()
    outcome = {}

    class Receiver(BaseHTTPRequestHandler):
        timeout = 3

        def send_json(self, status, value):
            body = json.dumps(value).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if motion and self.path == "/cancel/" + ticket:
                scene.cancel.set()
                held = done.wait(6) and outcome.get("held", False)
                outcome["stop_ack"] = held
                self.send_json(200, {"held": held})
                return
            with claim_lock:
                if self.path != "/probe/" + ticket or claimed.is_set():
                    self.send_error(404)
                    return
                claimed.set()

            try:
                if motion:
                    try:
                        require(not scene.cancel.is_set(), "motion cancelled")
                        verify_physics(scene, bridge, conn, evidence)
                        if axes:
                            verify_axes(scene, bridge, conn, evidence)
                        if vision:
                            verify_visual_servo(scene, bridge, conn, vision, evidence)
                    finally:
                        scene.hold()
                        outcome["held"] = scene.observe()["in_hold"]
                    require(outcome["held"], "could not confirm simulation hold")
                require(not scene.cancel.is_set(), "motion cancelled")
                before, _ = scene.pose()
                request = bridge.next("hold", before + before + [0])
                result = bridge.exchange(conn, request)
                check_result(result, "holding", before)
                receipt = {key: result[key] for key in ("task_id", "sequence", "status")}
                if motion:
                    receipt["base_commands"] = len(evidence["physical_commands"])
                    receipt["axis_commands"] = len(evidence.get("axis_commands", []))
                outcome["receipt"] = receipt
                self.send_json(200, receipt)
            except Exception as error:
                outcome["error"] = str(error)
                self.send_json(502, {"status": "failed", "reason": "motion or guest check failed"})
            finally:
                done.set()

        def log_message(self, format, *args):
            # The URL contains a one-time ticket.
            return

    with ThreadingHTTPServer(("127.0.0.1", 18464), Receiver) as server:
        server.timeout = 0.15
        execution = scene.api(scene.project + "/robots/" + ROBOT + "/skill-executions",
                              {"skill_name": skill, "skill_version": "0.1.0",
                               "request_key": "starry-" + ticket, "input": {"ticket": ticket}})["execution"]
        execution_id = execution["id"]
        evidence["pilot_execution_id"] = execution_id
        evidence["pilot_skill"] = skill
        deadline = time.monotonic() + (85 if motion else 18)
        stop_requested = False
        try:
            while time.monotonic() < deadline:
                server.handle_request()
                if cancel_motion and scene.active_command and not stop_requested:
                    command_id = scene.active_command
                    active = scene.api(scene.robot + "/commands/" + command_id)["command"]["status"]
                    require(active in ("accepted", "running"), "motion finished before the stop test")
                    evidence["interrupted_command"] = {"id": command_id, "before": active}
                    scene.api("/robot-executions/" + execution_id + "/stop", {"reason": "bridge stop verification"})
                    stop_requested = True
                execution = scene.api("/robot-executions/" + execution_id)["execution"]
                status = execution["status"]
                if cancel_motion and status in ("stopped", "cancelled"):
                    require(stop_requested and outcome.get("stop_ack") and scene.observe()["in_hold"],
                            "stop did not reach the bridge or confirm hold")
                    command_id = evidence["interrupted_command"]["id"]
                    terminal = scene.api(scene.robot + "/commands/" + command_id)["command"]["status"]
                    require(terminal == "cancelled", "physical trajectory did not cancel: " + terminal)
                    before, _ = scene.pose()
                    time.sleep(0.25)
                    after, _ = scene.pose()
                    require(math.dist(before, after) <= 15, "base drifted after stop")
                    evidence["interrupted_command"].update({"after": terminal, "held_mm": after})
                    evidence["pilot_status"] = status
                    return
                if status in ("completed", "succeeded"):
                    require(not cancel_motion, "Pilot completed despite the requested stop")
                    receipt = outcome.get("receipt")
                    result = execution.get("output") or execution.get("result")
                    require(receipt and isinstance(result, dict)
                            and all(result.get(key) == value for key, value in receipt.items()),
                            "Semantic execution result does not contain the guest receipt")
                    evidence["pilot_result"] = receipt
                    evidence["pilot_status"] = status
                    return
                require(status not in ("failed", "cancelled", "rejected", "stopped"),
                        "Pilot execution failed: " + str(outcome.get("error", execution.get("error"))))
            raise TimeoutError("Pilot execution did not complete")
        finally:
            if motion and claimed.is_set() and not done.is_set():
                scene.cancel.set()
                done.wait(10)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--semantic", action="store_true", help="move the simulated base in the running local demo")
    pilot = parser.add_mutually_exclusive_group()
    pilot.add_argument("--pilot", action="store_true", help="verify a read-only Semantic Skill")
    pilot.add_argument("--pilot-motion", action="store_true", help="execute the simulation test through Pilot")
    parser.add_argument("--cancel-motion", action="store_true", help="stop a running Pilot motion")
    parser.add_argument("--axes", action="store_true", help="test a simulated arm joint and clamp")
    parser.add_argument("--vision", action="store_true", help="verify real RGB steering on the simulated base")
    parser.add_argument("--image-port", type=int, default=18467)
    parser.add_argument("--camera-origin", default="http://127.0.0.1:8036")
    parser.add_argument("--api", default="http://127.0.0.1:8034/api/v1")
    parser.add_argument("--secrets", type=Path, default=Path.home() / ".local/share/semantic/configs/secrets.json")
    parser.add_argument("--port", type=int, default=PORT, help="Linux Bridge TCP listen port")
    parser.add_argument("--external-qemu", action="store_true", help="listen for an already managed guest")
    args = parser.parse_args()
    if (args.pilot or args.pilot_motion or args.axes or args.vision) and not args.semantic:
        parser.error("--pilot, --pilot-motion, --axes and --vision require --semantic")
    if args.cancel_motion and not args.pilot_motion:
        parser.error("--cancel-motion requires --pilot-motion")
    if args.vision and (not 1 <= args.image_port <= 65535 or args.image_port in (args.port, 18464)):
        parser.error("--image-port must be a distinct TCP port")
    if not 1 <= args.port <= 65535:
        parser.error("--port must be a valid TCP port")
    args.out.mkdir(parents=True)
    if args.external_qemu:
        print("Waiting for an independently launched QEMU guest", flush=True)
    evidence = {"mode": "semantic_mujoco" if args.semantic else "protocol_only",
                "connections": [], "exchanges": [], "status": "failed"}
    guest = None
    staged_config = False
    try:
        sha = edge_identity()
        STAMP.write_text(sha + "\n")
        scene = SemanticScene(args.api, args.secrets) if args.semantic else None
        skill = scene.install_probe(args.pilot_motion) if args.pilot or args.pilot_motion else None
        with socket.socket() as listener, socket.socket() as image_listener, (args.out / "qemu.log").open("w") as log:
            channel = None
            if args.vision:
                image_listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                image_listener.bind(("127.0.0.1", args.image_port))
                image_listener.listen(2)
                channel = VisionChannel(image_listener, args.camera_origin)
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind(("127.0.0.1", args.port))
            listener.listen(4)
            if not args.external_qemu:
                with QEMU_CONFIG.open("x") as config:
                    staged_config = True
                    address = "10.0.2.2 " + str(args.port)
                    if channel:
                        address += " " + str(args.image_port)
                    config.write(QEMU_CONFIG.with_suffix(".toml.in").read_text().replace("10.0.2.2 18463", address))
                guest = subprocess.Popen(
                    ["cargo", "xtask", "starry", "test", "qemu", "--arch", "riscv64", "-c", "embodied-bridge"],
                    cwd=WORKSPACE, env=dict(os.environ, FEATURES="embodied"), stdout=log,
                    stderr=subprocess.STDOUT, start_new_session=True)
            bridge = Bridge(listener, sha, evidence, guest)
            with verify_protocol(bridge) as conn:
                verify_mission_protocol(bridge, conn)
                if scene and not args.pilot_motion:
                    try:
                        verify_physics(scene, bridge, conn, evidence)
                        if args.axes:
                            verify_axes(scene, bridge, conn, evidence)
                        if channel:
                            verify_visual_servo(scene, bridge, conn, channel, evidence)
                    finally:
                        scene.hold()
                if skill:
                    verify_pilot(scene, bridge, conn, evidence, skill, args.pilot_motion, args.axes,
                                 args.cancel_motion, channel)
                finish = bridge.exchange(conn, bridge.next("finish", [0, 0, 0, 0, 0]))
                check_result(finish, "finished", [0, 0])
            if guest:
                require(guest.wait(timeout=25) == 0, "xtask returned failure")
                qemu_log = (args.out / "qemu.log").read_text(errors="replace")
                require("\nEDGE_AGENT_PASSED\n" in qemu_log, "guest success line is absent")
        evidence["status"] = "passed"
        print("BRIDGE_PASSED mode=" + evidence["mode"], flush=True)
    except Exception as error:
        evidence["error"] = str(error)
        raise
    finally:
        if guest and guest.poll() is None:
            os.killpg(guest.pid, signal.SIGTERM)
            try:
                guest.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(guest.pid, signal.SIGKILL)
                guest.wait()
        if staged_config:
            QEMU_CONFIG.unlink()
        (args.out / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")


if __name__ == "__main__":
    main()
