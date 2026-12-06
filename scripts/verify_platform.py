#!/usr/bin/env python3
"""Read-only host acceptance checks for the running EmbodiedOS demo."""

import argparse
import base64
import gzip
import hashlib
import http.client
import json
import math
import os
import re
import socket
import ssl
import stat
import struct
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote, urlsplit


class CheckFailed(Exception):
    pass


def require(condition, message):
    if not condition:
        raise CheckFailed(message)


def object_field(parent, key):
    child = parent.get(key)
    require(isinstance(child, dict), f"missing or invalid {key} object")
    return child


def list_field(parent, key):
    child = parent.get(key)
    require(isinstance(child, list), f"missing or invalid {key} list")
    return child


def url_path(parts):
    return parts.path + (f"?{parts.query}" if parts.query else "")


class Origin:
    def __init__(self, url, timeout):
        self.url = urlsplit(url)
        require(
            self.url.scheme in ("http", "https") and self.url.hostname
            and self.url.username is None and self.url.password is None
            and not (self.url.query or self.url.fragment)
            and self.url.path in ("", "/"),
            "expected an HTTP(S) origin without credentials, path, query, or fragment",
        )
        self.timeout = timeout

    def same_origin_path(self, value, *, websocket=False):
        require(isinstance(value, str), "Viewer Scene did not provide a URL")
        parts = urlsplit(value)
        scheme = {"ws": "http", "wss": "https"}.get(parts.scheme, parts.scheme) if websocket else parts.scheme
        require(not parts.fragment and parts.path.startswith("/"), "invalid Viewer Scene URL")
        if parts.netloc or parts.scheme:
            require(
                scheme == self.url.scheme and parts.netloc == self.url.netloc,
                "Viewer Scene URL points outside the configured Studio origin",
            )
        return url_path(parts)

    @contextmanager
    def request(self, path, *, token=None, data=None, timeout=None, accept="application/json"):
        connection_type = http.client.HTTPSConnection if self.url.scheme == "https" else http.client.HTTPConnection
        conn = connection_type(self.url.hostname, self.url.port, timeout=timeout or self.timeout)
        method = "POST" if data is not None else "GET"
        headers = {"Accept": accept}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if data is not None:
            headers["Content-Type"] = "application/json"
        if accept == "model/gltf-binary":
            headers["Accept-Encoding"] = "gzip"
        try:
            conn.request(method, path, body=json.dumps(data).encode() if data is not None else None, headers=headers)
            with conn.getresponse() as response:
                hint = " (check the Guest admin password file)" if data is not None and response.status == 401 else ""
                require(response.status == 200, f"{method} {path}: HTTP {response.status}{hint}")
                yield response
        except (OSError, http.client.HTTPException, EOFError) as error:
            raise CheckFailed(f"{method} {path}: {type(error).__name__}: {error}") from None
        finally:
            conn.close()

    def json(self, path, *, token=None, data=None):
        with self.request(path, token=token, data=data) as response:
            try:
                result = json.load(response)
            except (ValueError, UnicodeError):
                raise CheckFailed(f"response to {path} is not valid JSON") from None
        require(isinstance(result, dict), f"response to {path} is not a JSON object")
        return result


def read_password(path):
    try:
        with path.open(encoding="utf-8") as file:
            mode = os.fstat(file.fileno()).st_mode
            require(stat.S_ISREG(mode), "the Guest password file must be a regular file")
            if os.name == "posix":
                require(not mode & 0o077, "the Guest password file must belong to a private mode such as 0600")
            value = file.read().strip()
    except (OSError, UnicodeError):
        raise CheckFailed("cannot read the Guest admin password file; pass --password-file with a private file") from None
    require(value, "the Guest admin password file is empty")
    return value


def running_scene(scene, expected_id=None):
    scene_id = scene.get("instance_id")
    require(isinstance(scene_id, str) and scene_id, "no existing scene instance; open the demo scene in Studio first")
    require(not expected_id or scene_id == expected_id, "the active scene instance differs from --instance-id")
    require(scene.get("state") == "running", f"scene {scene_id} must already be running (state={scene.get('state')})")
    require(type(scene.get("generation")) is int and scene["generation"] > 0, "scene has no valid generation")
    return scene_id


def check_snapshot(snapshot, scene_id, generation):
    require(snapshot.get("instance_id") == scene_id and snapshot.get("generation") == generation,
            "runtime snapshot refers to a different instance or generation")
    robots = list_field(snapshot, "robots")
    objects = list_field(snapshot, "objects")
    require(robots and objects, "runtime snapshot is missing the demo robot or scene objects")
    return f"robots={len(robots)} objects={len(objects)}"


def verify_host(args):
    runtime = Origin(args.runtime_url, args.timeout)
    require(runtime.json("/healthz").get("status") == "ok", "MuJoCo /healthz is not healthy")
    info = runtime.json("/api/v1/runtime")
    require(info.get("engine") == "mujoco" and info.get("runtime_profile_id") == "native-mujoco",
            "host runtime does not report the native MuJoCo profile")
    scene_id = info.get("active_instance_id")
    require(isinstance(scene_id, str) and scene_id, "host MuJoCo has no active instance; start the chosen scene on the Runtime")
    path = "/api/v1/scene-instances/" + quote(scene_id, safe="")
    scene = runtime.json(path)
    running_scene(scene, args.instance_id or scene_id)
    counts = check_snapshot(runtime.json(path + "/snapshot"), scene_id, scene["generation"])
    print(f"Stage 2 PASS | host MuJoCo {info.get('runtime_id')} | {scene_id} generation={scene['generation']} "
          f"scene={scene.get('scene_key')} layout={scene.get('layout')} {counts}", flush=True)


def guest_login(args):
    studio = Origin(args.studio_url, args.timeout)
    require(studio.json("/api/v1/system/healthz").get("status") == "ok", "Guest Semantic healthz is not healthy")
    auth = studio.json("/api/v1/auth/login", data={"username": args.username, "password": read_password(args.password_file)})
    token = auth.get("token")
    require(isinstance(token, str) and token and "\r" not in token and "\n" not in token, "Guest login did not return a valid token")
    return studio, token


def guest_project(args):
    studio, token = guest_login(args)
    projects = list_field(studio.json("/api/v1/projects", token=token), "projects")
    active = [project for project in projects if isinstance(project, dict) and project.get("is_active") is True]
    require(len(active) == 1, "Guest Semantic did not return exactly one active project")
    project_id = active[0].get("id")
    require(isinstance(project_id, str) and project_id, "the active project did not include an ID")
    require(not args.project_id or project_id == args.project_id, "Guest active project differs from --project-id")
    return studio, token, project_id, "/api/v1/projects/" + quote(project_id, safe="")


def guest_scene(studio, token, project, args):
    state = object_field(studio.json(project + "/simulation/snapshot", token=token), "simulation")
    instance = state.get("instance")
    require(isinstance(instance, dict), "Guest project has no existing simulation instance; start the demo scene first")
    scene_id = running_scene(instance, args.instance_id)
    return state, instance, project + "/simulation/instances/" + quote(scene_id, safe="")


def verify_guest(args):
    studio, token, project_id, project = guest_project(args)
    persisted = object_field(studio.json(project + "/studio/snapshot", token=token), "snapshot")
    require(object_field(persisted, "project").get("id") == project_id and persisted.get("snapshot_version"),
            "Studio snapshot did not include the existing project from the Semantic store")
    state, instance, instance_path = guest_scene(studio, token, project, args)
    installation = object_field(state, "runtime_installation")
    require(installation.get("installation_id") == args.runtime_installation,
            f"active project is not using expected runtime installation {args.runtime_installation}")
    require(installation.get("launch_mode") == "remote" and installation.get("engine") == "mujoco"
            and installation.get("enabled") is True and installation.get("status") == "ready",
            "Guest MuJoCo registration is not enabled, remote, and ready")
    snapshot = object_field(studio.json(instance_path + "/snapshot", token=token), "snapshot")
    counts = check_snapshot(snapshot, instance["instance_id"], instance["generation"])
    skills = list_field(studio.json("/api/v1/skills", token=token), "skills")
    names = {skill.get("name") for skill in skills if isinstance(skill, dict) and isinstance(skill.get("name"), str)}
    expected = args.require_skill or ["depalletizing-robot-task", "depalletizing-workflow-planning"]
    missing = sorted(set(expected) - names)
    require(not missing, f"required Agent skills missing from Guest registry: {', '.join(missing)}")
    robot_skills = list_field(studio.json("/api/v1/robot-skills", token=token), "skills")
    registered = {(item["name"], item["version"]) for item in robot_skills if isinstance(item, dict)
                  and isinstance(item.get("name"), str) and isinstance(item.get("version"), str)}
    expected_robot = {("semantic-navigation", "0.4.7"), ("grasp-object", "0.4.23"), ("place-object", "0.4.42")}
    missing_robot = sorted(f"{name}@{version}" for name, version in expected_robot - registered)
    require(not missing_robot, f"required Robot skills missing from Guest registry: {', '.join(missing_robot)}")
    print(f"Stage 3 PASS | Guest login | stored project {project_id} snapshot={persisted['snapshot_version']} "
          f"| remote runtime {args.runtime_installation} ready and reachable, {counts} "
          f"| Agent skills={len(names)} | pinned Robot skills={len(expected_robot)}", flush=True)


def read_glb(studio, token, path, timeout):
    start = time.monotonic()
    with studio.request(path, token=token, timeout=timeout, accept="model/gltf-binary") as response:
        require(response.headers.get_content_type() == "model/gltf-binary", "Viewer Scene response has an invalid GLB Content-Type")
        coding = response.headers.get("Content-Encoding", "identity").lower()
        require(coding in ("identity", "gzip"), "Viewer Scene response has an unsupported Content-Encoding")
        stream = gzip.GzipFile(fileobj=response) if coding == "gzip" else response
        with stream:
            header = stream.read(20)
            require(len(header) == 20, "GLB header is truncated")
            magic, version, expected, json_size, json_kind = struct.unpack("<4sIII4s", header)
            require(magic == b"glTF" and version == 2 and 20 < expected <= 256 * 1024 * 1024,
                    "GLB header has an invalid magic, version, or declared length")
            require(json_kind == b"JSON" and 0 < json_size <= expected - 20 and json_size % 4 == 0,
                    "GLB first chunk is not a valid JSON chunk")
            total = len(header)
            while chunk := stream.read(128 * 1024):
                total += len(chunk)
                require(total <= expected, "GLB body is larger than the length declared in its header")
    require(total == expected, f"GLB body truncated: {total} of {expected} bytes")
    return total, time.monotonic() - start


def socket_read(stream, size):
    data = stream.read(size)
    require(len(data) == size, "pose WebSocket closed before completing a frame")
    return data


def pose_message(sock, stream, deadline):
    message = bytearray()
    started = False
    while True:
        remaining = deadline - time.monotonic()
        require(remaining > 0, "timed out waiting for advancing pose frames")
        sock.settimeout(remaining)
        flags, size = socket_read(stream, 2)
        opcode = flags & 0x0f
        require(not flags & 0x70 and not size & 0x80, "invalid pose WebSocket frame header")
        if size == 126:
            size = int.from_bytes(socket_read(stream, 2), "big")
        elif size == 127:
            size = int.from_bytes(socket_read(stream, 8), "big")
        require(len(message) + size <= 2 * 1024 * 1024, "pose WebSocket message exceeds 2 MiB")
        payload = socket_read(stream, size)
        if opcode == 8:
            raise CheckFailed("pose WebSocket closed before two valid advancing pose frames")
        if opcode == 9:
            require(size <= 125 and flags & 0x80, "invalid pose WebSocket ping")
            mask = os.urandom(4)
            sock.sendall(bytes((0x8a, 0x80 | size)) + mask + bytes(byte ^ mask[i % 4] for i, byte in enumerate(payload)))
            continue
        if opcode == 10:
            continue
        require(opcode == (0 if started else 2), "pose WebSocket did not send a binary message")
        started = True
        message.extend(payload)
        if flags & 0x80:
            return message


def decode_pose(message, descriptor):
    require(len(message) >= 6, "binary pose message is too short")
    header_size = struct.unpack_from(">I", message)[0]
    require(2 <= header_size <= len(message) - 4, "invalid binary pose metadata length")
    try:
        metadata = json.loads(message[4:4 + header_size])
    except (ValueError, UnicodeError):
        raise CheckFailed("binary pose metadata is not valid JSON") from None
    require(isinstance(metadata, dict) and metadata.get("stream") == "scene_pose"
            and metadata.get("generation") == descriptor["generation"]
            and metadata.get("scene_revision") == descriptor["scene_revision"],
            "binary pose metadata does not match the Viewer Scene")
    node_count = len(list_field(descriptor, "dynamic_node_order"))
    require(node_count > 0 and metadata.get("node_count") == node_count, "pose node count does not match Viewer Scene")
    pose = memoryview(message)[4 + header_size:]
    require(len(pose) == node_count * 28 and all(math.isfinite(x) for values in struct.iter_unpack("<7f", pose) for x in values),
            "binary pose payload does not contain finite position and quaternion values for every node")
    sequence, sim_time = metadata.get("sequence"), metadata.get("sim_time")
    require(type(sequence) is int and isinstance(sim_time, (int, float)) and math.isfinite(sim_time),
            "binary pose metadata has an invalid sequence or simulation time")
    return sequence, sim_time, node_count


def verify_pose(studio, token, path, descriptor, timeout):
    key = base64.b64encode(os.urandom(16)).decode()
    protocol = "bearer." + token
    url = studio.url
    port = url.port or (443 if url.scheme == "https" else 80)
    deadline = time.monotonic() + timeout
    request = (f"GET {path} HTTP/1.1\r\nHost: {url.netloc}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Origin: {url.scheme}://{url.netloc}\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: {key}\r\n"
               f"Sec-WebSocket-Protocol: {protocol}\r\n\r\n")
    try:
        with socket.create_connection((url.hostname, port), timeout) as connection:
            sock = ssl.create_default_context().wrap_socket(connection, server_hostname=url.hostname) if url.scheme == "https" else connection
            with sock, sock.makefile("rb") as stream:
                sock.sendall(request.encode("ascii"))
                status = stream.readline(1024).split()
                require(len(status) > 1 and status[1] == b"101", "pose protocol upgrade did not return HTTP 101")
                headers = http.client.parse_headers(stream)
                accept = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
                require(headers.get("Sec-WebSocket-Accept") == accept and headers.get("Sec-WebSocket-Protocol") in (None, protocol),
                        "pose protocol upgrade returned invalid WebSocket headers")
                first = decode_pose(pose_message(sock, stream, deadline), descriptor)
                while True:
                    second = decode_pose(pose_message(sock, stream, deadline), descriptor)
                    if second[0] > first[0] and second[1] > first[1]:
                        return f"pose nodes={second[2]} sequence={first[0]}->{second[0]} sim_time={first[1]:.3f}->{second[1]:.3f}s"
    except (OSError, http.client.HTTPException, UnicodeError) as error:
        raise CheckFailed(f"pose WebSocket transport: {type(error).__name__}") from None


def verify_studio(args):
    studio, token, project_id, project = guest_project(args)
    _, instance, path = guest_scene(studio, token, project, args)
    descriptor = object_field(studio.json(path + "/viewer-scene", token=token), "viewer_scene")
    require(descriptor.get("generation") == instance["generation"] and descriptor.get("scene_revision"),
            "Viewer Scene metadata has an invalid generation or revision")
    content_path = studio.same_origin_path(descriptor.get("content_url"))
    total, elapsed = read_glb(studio, token, content_path, args.glb_timeout)
    pose_path = studio.same_origin_path(descriptor.get("pose_stream_url"), websocket=True)
    pose = verify_pose(studio, token, pose_path, descriptor, args.timeout)
    print(f"Stage 4 PASS | Studio protocol | {project_id} generation={instance['generation']} "
          f"| same-origin GLB v2 bytes={total} time={elapsed:.2f}s | {pose}", flush=True)
    print("Browser rendering check: open Studio > Scene > Live and confirm the model is visible.", flush=True)


def heartbeat_age(timestamp, server_date=None):
    if not isinstance(timestamp, str):
        return None
    # Go emits RFC3339 with up to nine fractional digits. Python 3.10 expects six.
    timestamp = re.sub(r"\.(\d+)(?=Z|[+-])", lambda part: "." + part[1][:6].ljust(6, "0"), timestamp)
    try:
        heartbeat = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    if heartbeat.tzinfo is None or heartbeat.year == 1:
        return None
    # Compare timestamps measured on the same Guest clock when HTTP supplies it.
    try:
        now = parsedate_to_datetime(server_date)
    except (TypeError, ValueError):
        now = datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = datetime.now(timezone.utc)
    return (now - heartbeat).total_seconds()


def verify_pilot_registration(args):
    studio, token = guest_login(args)
    devices = list_field(studio.json("/api/v1/devices", token=token), "devices")
    device = next((d for d in devices if isinstance(d, dict) and d.get("robot_id") == args.robot_id), None)
    require(device is not None, f"Robot {args.robot_id} is missing from Guest devices")
    pilot = object_field(device, "pilot")
    require(pilot.get("instance_id") == args.pilot_id, f"Robot {args.robot_id} is not paired with Pilot {args.pilot_id}")
    require(pilot.get("status") == "online", f"Guest Server reports Pilot {args.pilot_id} as {pilot.get('status')}")
    if args.instance_id:
        sdk = object_field(object_field(device, "configuration"), "sdk")
        require(sdk.get("scene_instance_id") == args.instance_id, "Pilot SDK scene differs from --instance-id")
    stamp = pilot.get("last_heartbeat_at")
    require(heartbeat_age(stamp) is not None, "registered Pilot has no valid heartbeat timestamp")
    if args.require_installed:
        installed = {f"{item['name']}@{item['version']}" for item in list_field(device, "installed_skills")
                     if isinstance(item, dict) and item.get("name") and item.get("version")
                     and item.get("status") == "installed" and item.get("enabled") is True}
        missing = sorted(set(args.require_installed) - installed)
        require(not missing, "Pilot has not installed and enabled " + ", ".join(missing))
        print("Pilot installed and enabled | " + ", ".join(sorted(set(args.require_installed))), flush=True)
    print(f"Pilot registration PASS | Robot {args.robot_id} | Pilot {args.pilot_id} | Server reports online "
          f"| last heartbeat {stamp}", flush=True)


def verify_device(args):
    studio, token, _, project = guest_project(args)
    state, instance, instance_path = guest_scene(studio, token, project, args)
    with studio.request("/api/v1/devices/snapshot", token=token) as response:
        result = json.load(response)
        server_date = response.headers.get("Date")
    require(isinstance(result, dict), "Guest device snapshot response is not a JSON object")
    snapshot = object_field(result, "snapshot")
    robots = list_field(snapshot, "robots")
    device = next((robot for robot in robots if isinstance(robot, dict) and robot.get("robot_id") == args.robot_id), None)
    require(device is not None, f"scene Robot {args.robot_id} is missing from the Guest device snapshot")
    pilot = object_field(device, "pilot")
    if args.pilot_id:
        require(pilot.get("instance_id") == args.pilot_id, f"Robot {args.robot_id} is not paired with Pilot {args.pilot_id}")
    runtime = None
    if device.get("runtime_instance") is not None or not args.pilot_id:
        runtime = object_field(device, "runtime_instance")
        require(runtime.get("scene_instance_id") == instance["instance_id"] and runtime.get("backend") == "mujoco",
                f"Robot {args.robot_id} device runtime does not belong to the active MuJoCo scene")
        deployment = "managed"
    else:
        sdk = object_field(object_field(device, "configuration"), "sdk")
        require(sdk.get("scene_instance_id") == instance["instance_id"], "paired Pilot SDK is bound to another scene")
        installation = object_field(state, "runtime_installation")
        require(installation.get("installation_id") == args.runtime_installation and installation.get("engine") == "mujoco"
                and installation.get("status") == "ready", "active MuJoCo installation is not ready")
        live = object_field(studio.json(instance_path + "/snapshot", token=token), "snapshot")
        check_snapshot(live, instance["instance_id"], instance["generation"])
        require(any(isinstance(r, dict) and r.get("robot_id") == args.robot_id for r in list_field(live, "robots")),
                "paired Robot is absent from the live MuJoCo scene")
        deployment = "independently paired"
    framework = object_field(device, "ability_framework")
    abilities = list_field(device, "abilities")
    required = set(args.require_role or (
        "end_effector", "grasp_planning", "manipulator_motion", "navigation",
        "object_perception", "robot_state", "sensor_capture",
    ))
    healthy = {ability["role"] for ability in abilities if isinstance(ability, dict)
               and isinstance(ability.get("role"), str) and ability.get("healthy") is True
               and ability.get("selected") is True}
    issues = []
    if runtime is not None and runtime.get("status") != "ready":
        issues.append(f"managed Runtime {runtime.get('status', 'unknown')}")
    if pilot.get("status") != "online":
        issues.append(f"Pilot {pilot.get('status', 'unknown')}")
    age = heartbeat_age(pilot.get("last_heartbeat_at"), server_date)
    if age is None:
        issues.append("no valid Pilot heartbeat")
    elif not -5 <= age <= args.heartbeat_max_age:
        issues.append(f"Pilot heartbeat age {age:.1f}s exceeds the allowed clock window")
    if framework.get("status") != "ready":
        issues.append(f"Ability Framework {framework.get('status', 'unknown')}")
    if missing := sorted(required - healthy):
        issues.append(f"{len(required & healthy)}/{len(required)} required Ability roles healthy and selected; missing {','.join(missing)}")
    require(not issues, f"Robot {args.robot_id}: " + " | ".join(issues))
    print(f"Stage 7 PASS | {deployment} Robot {args.robot_id} in scene {instance['instance_id']} | Pilot online heartbeat={max(age, 0):.1f}s "
          f"| selected healthy Ability roles={','.join(sorted(required))}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("2", "3", "4", "7", "pilot-registration", "all"), required=True,
                        help="2: host MuJoCo, 3: Guest Semantic, 4: Studio GLB/pose, 7: device readiness, "
                             "pilot-registration: paired Pilot identity from the Guest Server; all: 2-4 only")
    parser.add_argument("--runtime-url", default="http://127.0.0.1:18036", help="host MuJoCo HTTP origin")
    parser.add_argument("--studio-url", default=f"http://127.0.0.1:{os.environ.get('EMBODIED_STUDIO_PORT', '13000')}",
                        help="forwarded Guest Studio HTTP origin")
    guest_dir = Path(os.environ.get("EMBODIED_GUEST_DIR", Path(__file__).resolve().parents[1] / "build" / "guest"))
    parser.add_argument("--password-file", type=Path, default=guest_dir / "admin-password", help="private Semantic admin password file")
    parser.add_argument("--username", default="admin", help="Semantic login name")
    parser.add_argument("--project-id", help="require this project to be already active")
    parser.add_argument("--instance-id", help="require this scene instance to be already running")
    parser.add_argument("--runtime-installation", default="linux-native-mujoco", help="expected Guest remote runtime registration")
    parser.add_argument("--require-skill", action="append", help="stage 3 exact registry skill name, repeatable; defaults to the two depalletizing skills")
    parser.add_argument("--timeout", type=float, default=35, help="HTTP and pose socket timeout in seconds")
    parser.add_argument("--glb-timeout", type=float, default=270, help="GLB socket timeout in seconds")
    parser.add_argument("--robot-id", default="r1_pro_tote_gripper-1", help="Robot ID for device readiness or Pilot registration")
    parser.add_argument("--pilot-id", help="verify this enrolled Pilot for pilot-registration or stage 7; required for independently paired Robots")
    parser.add_argument("--require-installed", action="append", metavar="NAME@VERSION",
                        help="require the paired Pilot to report this exact Skill installed and enabled, repeatable")
    parser.add_argument("--require-role", action="append", help="stage 7 required selected Ability role, repeatable; defaults to the seven R1 Pro roles")
    parser.add_argument("--heartbeat-max-age", type=float, default=15, help="stage 7 maximum acceptable Pilot heartbeat age in seconds")
    args = parser.parse_args()
    if args.stage == "pilot-registration" and not args.pilot_id:
        parser.error("--stage pilot-registration requires --pilot-id")
    if args.require_installed and (args.stage != "pilot-registration" or any(
            not re.fullmatch(r"[^@\s]+@[^@\s]+", value) for value in args.require_installed)):
        parser.error("--require-installed needs --stage pilot-registration and an exact NAME@VERSION")
    if not all(math.isfinite(value) and value > 0 for value in (args.timeout, args.glb_timeout, args.heartbeat_max_age)):
        parser.error("timeouts and heartbeat age must be finite and greater than zero")
    for number, check in (("2", verify_host), ("3", verify_guest), ("4", verify_studio), ("7", verify_device),
                          ("pilot-registration", verify_pilot_registration)):
        if args.stage != number and not (args.stage == "all" and number in ("2", "3", "4")):
            continue
        try:
            check(args)
        except (CheckFailed, ValueError) as error:
            print(f"Stage {number} FAIL | {error}", file=sys.stderr, flush=True)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
