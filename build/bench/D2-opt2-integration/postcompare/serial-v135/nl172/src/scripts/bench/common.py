#!/usr/bin/env python3
"""Shared client, telemetry sampler, interference generator, and statistics for D2 benchmarks."""

from __future__ import annotations

import argparse
import base64
import hashlib
import http.client
import json
import math
import multiprocessing
import os
import random
import re
import socket
import ssl
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple


DEFAULT_PROJECT_NAME = "Default Project"
DEFAULT_ROBOT_ID = "r1_pro_tote_gripper-1"
SKILL_VERSIONS = {
    "semantic-navigation": "0.4.7",
    "grasp-object": "0.4.23",
    "place-object": "0.4.42",
}
TERMINAL_EXECUTION_STATUSES = {"completed", "failed", "stopped", "interrupted"}
TERMINAL_WORKFLOW_STATUSES = {"completed", "failed", "stopped"}
TERMINAL_DEBUG_STATUSES = {"succeeded", "completed", "failed", "stopped", "interrupted", "error"}


def add_common_args(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    parser.add_argument("--target", choices=("linux", "starry"), default="linux",
                        help="Target platform under test (affects output folder & metadata)")
    parser.add_argument("--stage-tag", default="",
                        help="Optional stage tag such as L0, D2-Fair, D2-Opt1, D2-Opt2")
    parser.add_argument("--studio-url",
                        default=f"http://127.0.0.1:{os.environ.get('EMBODIED_STUDIO_PORT', '3000')}",
                        help="Studio / Semantic HTTP origin")
    parser.add_argument("--runtime-url", default="http://127.0.0.1:8036",
                        help="Host MuJoCo Runtime HTTP origin")
    parser.add_argument("--username", default="admin", help="Semantic login username")
    parser.add_argument("--password-file", type=Path,
                        default=Path("/home/oslab/.local/share/semantic/configs/secrets.json"),
                        help="Plain password file (0600) or JSON file with SEMANTIC_ADMIN_PASSWORD")
    parser.add_argument("--password-env", default="SEMANTIC_ADMIN_PASSWORD",
                        help="Environment variable fallback for admin password")
    parser.add_argument("--project-id", default="", help="Existing project ID override")
    parser.add_argument("--robot-id", default=DEFAULT_ROBOT_ID, help="Robot ID")
    parser.add_argument("--out-dir", type=Path, default=None, help="Override output directory")
    parser.add_argument("--timeout", type=float, default=0.0, help="Default HTTP timeout in seconds (0=auto)")
    parser.add_argument("--ready-timeout", type=float, default=0.0, help="Readiness timeout in seconds (0=auto)")
    parser.add_argument("--ability-timeout", type=float, default=0.0, help="Per-ability call timeout in seconds (0=auto)")
    parser.add_argument("--exec-timeout", type=float, default=0.0, help="Skill execution timeout in seconds (0=auto)")
    return parser


def resolve_timeouts(args: argparse.Namespace) -> Dict[str, float]:
    is_starry = getattr(args, "target", "linux") == "starry"
    http_t = float(getattr(args, "timeout", 0.0) or 0.0)
    ready_t = float(getattr(args, "ready_timeout", 0.0) or 0.0)
    ab_t = float(getattr(args, "ability_timeout", 0.0) or 0.0)
    ex_t = float(getattr(args, "exec_timeout", 0.0) or 0.0)
    return {
        "timeout": http_t if http_t > 0 else (360.0 if is_starry else 60.0),
        "ready_timeout": ready_t if ready_t > 0 else (3600.0 if is_starry else 120.0),
        "ability_timeout": ab_t if ab_t > 0 else (120.0 if is_starry else 30.0),
        "exec_timeout": ex_t if ex_t > 0 else (600.0 if is_starry else 240.0),
    }


def make_client(args: argparse.Namespace, pw: str) -> "SemanticClient":
    tm = resolve_timeouts(args)
    return SemanticClient(
        args.studio_url,
        args.runtime_url,
        args.username,
        pw,
        project_id=args.project_id,
        robot_id=args.robot_id,
        timeout=tm["timeout"],
        target=getattr(args, "target", "linux"),
        ready_timeout=tm["ready_timeout"],
        ability_timeout=tm["ability_timeout"],
        exec_timeout=tm["exec_timeout"],
    )


def resolve_password(args: argparse.Namespace) -> str:
    env_name = getattr(args, "password_env", "SEMANTIC_ADMIN_PASSWORD")
    if env_name and os.environ.get(env_name):
        return os.environ[env_name].strip()
    pw_file = Path(getattr(args, "password_file"))
    if not pw_file.is_file():
        guest_pw = Path(__file__).resolve().parents[2] / "build" / "guest" / "admin-password"
        if guest_pw.is_file():
            pw_file = guest_pw
        else:
            raise FileNotFoundError(f"Password file not found: {pw_file}")
    text = pw_file.read_text(encoding="utf-8").strip()
    if text.startswith("{"):
        data = json.loads(text)
        val = str(data.get("SEMANTIC_ADMIN_PASSWORD") or data.get("password") or "").strip()
        if not val:
            raise ValueError(f"No password field found in JSON file: {pw_file}")
        return val
    if not text:
        raise ValueError(f"Empty password file: {pw_file}")
    return text


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def make_out_dir(args: argparse.Namespace, exp_name: str) -> Path:
    if getattr(args, "out_dir", None):
        out = Path(args.out_dir)
    else:
        tag = args.stage_tag.strip() or args.target
        out = repo_root() / "build" / "bench" / tag / exp_name
    out.mkdir(parents=True, exist_ok=True)
    return out


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def append_jsonl(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, ensure_ascii=False) + "\n")


def read_embodied_dev() -> Optional[Dict[str, Any]]:
    dev = Path("/dev/embodied")
    if not dev.exists():
        return None
    try:
        raw = dev.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    parsed: Dict[str, Any] = {"raw": raw}
    for line in raw.splitlines():
        for part in re.split(r"[\s,]+", line.strip()):
            if "=" in part:
                k, v = part.split("=", 1)
                if re.fullmatch(r"-?\d+", v):
                    parsed[k] = int(v)
                else:
                    parsed[k] = v
    return parsed


def work_pose(x: float, y: float, z: float = 0.02) -> Dict[str, Any]:
    return {
        "frame_id": "world",
        "position_m": [x, y, z],
        "orientation_xyzw": [0.0, 0.0, 0.7071068, 0.7071068],
    }


def fixed_skill_steps(skill_versions: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    vers = dict(SKILL_VERSIONS)
    if skill_versions:
        vers.update(skill_versions)
    return [
        {
            "id": "source-navigation",
            "skill_name": "semantic-navigation",
            "skill_version": vers["semantic-navigation"],
            "input": {
                "target": {"target_ref": "source-work-pose", "pose": work_pose(0.0, 0.5)},
                "navigation_purpose": "approach_grasp",
                "maximum_speed_mps": 0.15,
                "arrival_radius_m": 0.03,
                "minimum_clearance_m": 0.05,
            },
        },
        {
            "id": "grasp",
            "skill_name": "grasp-object",
            "skill_version": vers["grasp-object"],
            "input": {
                "target": {
                    "object_ref": "tote-large-smoke",
                    "pose_hint": None,
                    "extent_hint_m": [0.6, 0.4, 0.34],
                    "category_hint": "tote",
                },
                "tool_refs": ["component://tool/left", "component://tool/right"],
                "preferred_strategy": "auto",
                "minimum_lift_height_m": 0.08,
            },
        },
        {
            "id": "carry-navigation",
            "skill_name": "semantic-navigation",
            "skill_version": vers["semantic-navigation"],
            "input": {
                "target": {"target_ref": "pallet-b-slot-r1-c1", "pose": work_pose(1.19, 0.5)},
                "navigation_purpose": "carry_to_place",
                "carried_object_ref": "tote-large-smoke",
                "maximum_speed_mps": 0.05,
                "arrival_radius_m": 0.03,
                "minimum_clearance_m": 0.05,
            },
        },
        {
            "id": "place",
            "skill_name": "place-object",
            "skill_version": vers["place-object"],
            "input": {
                "object_ref": "tote-large-smoke",
                "target": {
                    "target_ref": "pallet-b-slot-r1-c1",
                    "pose_hint": None,
                    "extent_hint_m": [0.56, 0.36, 0.02],
                    "category_hint": "placement_slot",
                    "stability_duration_ms": 1000,
                },
            },
        },
    ]


def extract_execution_id(body: Any) -> str:
    if not isinstance(body, dict):
        return ""
    ex = body.get("execution") if isinstance(body.get("execution"), dict) else body
    return str(ex.get("id") or ex.get("execution_id") or "")


class SemanticError(RuntimeError):
    pass


def transient_read_error(exc: SemanticError) -> bool:
    cause = exc.__cause__
    if isinstance(cause, urllib.error.HTTPError):
        return cause.code in {408, 429, 502, 503, 504}
    return isinstance(cause, (OSError, http.client.HTTPException))


class _WSConn:
    """Minimal stdlib RFC6455 WebSocket client for /ws/devices, /ws/chat, /ws/studio."""

    def __init__(self, base_url: str, path: str, timeout: float = 10.0) -> None:
        parts = urllib.parse.urlsplit(base_url)
        host = parts.hostname or "127.0.0.1"
        use_tls = parts.scheme == "https"
        port = parts.port or (443 if use_tls else 80)
        raw = socket.create_connection((host, port), timeout=timeout)
        if use_tls:
            raw = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
        self.sock = raw
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {parts.netloc}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise SemanticError(f"WS handshake closed on {path}")
            resp += chunk
        status_line = resp.split(b"\r\n", 1)[0]
        if b" 101 " not in status_line:
            raise SemanticError(f"WS upgrade failed on {path}: {status_line!r}")
        self._buf = resp.split(b"\r\n\r\n", 1)[1]

    def _exact(self, n: int) -> bytes:
        while len(self._buf) < n:
            chunk = self.sock.recv(max(4096, n - len(self._buf)))
            if not chunk:
                raise EOFError("WebSocket closed")
            self._buf += chunk
        out = self._buf[:n]
        self._buf = self._buf[n:]
        return out

    def send_json(self, obj: Any) -> None:
        payload = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + mask + masked)

    def recv_json(self, timeout: float = 10.0) -> Dict[str, Any]:
        self.sock.settimeout(timeout)
        fragments: List[bytes] = []
        while True:
            b1, b2 = self._exact(2)
            fin = (b1 & 0x80) != 0
            opcode = b1 & 0x0F
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._exact(8))[0]
            if b2 & 0x80:
                mask = self._exact(4)
                raw = self._exact(length)
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(raw))
            else:
                payload = self._exact(length)
            if opcode == 0x8:
                raise EOFError("WebSocket closed by server")
            if opcode == 0x9:
                # pong
                mask = os.urandom(4)
                hdr = bytearray([0x8A, 0x80 | min(len(payload), 125)])
                self.sock.sendall(bytes(hdr) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload[:125])))
                continue
            if opcode == 0xA:
                continue
            if opcode in (0x1, 0x0):
                fragments.append(payload)
                if fin:
                    val = json.loads(b"".join(fragments).decode("utf-8"))
                    return val if isinstance(val, dict) else {"value": val}

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


class SemanticClient:
    def __init__(
        self,
        studio_url: str,
        runtime_url: str,
        username: str,
        password: str,
        project_id: str = "",
        robot_id: str = DEFAULT_ROBOT_ID,
        timeout: float = 60.0,
        target: str = "linux",
        ready_timeout: float = 0.0,
        ability_timeout: float = 0.0,
        exec_timeout: float = 0.0,
    ) -> None:
        self.studio_url = studio_url.rstrip("/")
        self.runtime_url = runtime_url.rstrip("/")
        self.username = username
        self.password = password
        self.project_id = project_id
        self.robot_id = robot_id
        self.timeout = timeout
        self.target = target
        is_starry = target == "starry"
        self.ready_timeout = ready_timeout if ready_timeout > 0 else (900.0 if is_starry else 120.0)
        self.ability_timeout = ability_timeout if ability_timeout > 0 else (120.0 if is_starry else 30.0)
        self.exec_timeout = exec_timeout if exec_timeout > 0 else (600.0 if is_starry else 240.0)
        self.skill_versions = dict(SKILL_VERSIONS)
        self.token = ""
        self.instance_id = ""
        self.generation = 0
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def req_json(
        self,
        base: str,
        method: str,
        path: str,
        data: Any = None,
        *,
        auth: bool = True,
        timeout: Optional[float] = None,
        expected: Sequence[int] = (200, 201, 202),
    ) -> Tuple[int, Any]:
        url = base + path
        headers = {"Accept": "application/json"}
        body = None
        if data is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        if auth and self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with self._opener.open(req, timeout=timeout or self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                parsed = json.loads(raw) if raw.strip() else {}
                if resp.status not in expected:
                    raise SemanticError(f"{method} {path} -> HTTP {resp.status}: {raw[:400]}")
                return resp.status, parsed
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            if exc.code in expected:
                return exc.code, json.loads(err_body) if err_body.strip() else {}
            raise SemanticError(f"{method} {path} -> HTTP {exc.code}: {err_body[:500]}") from exc
        except (OSError, http.client.HTTPException) as exc:
            raise SemanticError(f"{method} {path} -> {type(exc).__name__}: {exc}") from exc

    def api(self, method: str, path: str, data: Any = None, **kwargs: Any) -> Any:
        _, payload = self.req_json(self.studio_url, method, path, data, **kwargs)
        return payload

    def runtime(self, method: str, path: str, data: Any = None, **kwargs: Any) -> Any:
        _, payload = self.req_json(self.runtime_url, method, path, data, auth=False, **kwargs)
        return payload

    def login(self) -> str:
        res = self.api(
            "POST",
            "/api/v1/auth/login",
            {"username": self.username, "password": self.password},
            auth=False,
        )
        self.token = str(res["token"])
        return self.token

    def resolve_project(self) -> str:
        if self.project_id:
            return self.project_id
        projects = self.api("GET", "/api/v1/projects").get("projects") or []
        active = [p for p in projects if p.get("is_active")]
        if active:
            self.project_id = str(active[0]["id"])
            return self.project_id
        if projects:
            pid = str(projects[0]["id"])
        else:
            try:
                created = self.api(
                    "POST",
                    "/api/v1/projects",
                    {"name": "bench-default", "runtime_profile_id": "native-mujoco"},
                )
            except SemanticError:
                created = self.api("POST", "/api/v1/projects", {"name": "bench-default"})
            proj = created.get("project") or created
            pid = str(proj["id"])
        self.api("POST", f"/api/v1/projects/{pid}/activate", {})
        self.project_id = pid
        return self.project_id

    def _read_ready_snapshot(self, pid):
        """Retry a disconnected readiness read once within its original timeout."""
        path = f"/api/v1/projects/{pid}/simulation/snapshot"
        deadline = time.monotonic() + self.timeout
        try:
            return self.api("GET", path)
        except SemanticError as exc:
            if not isinstance(exc.__cause__, http.client.RemoteDisconnected):
                raise
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise
            return self.api("GET", path, timeout=remaining)

    def ensure_ready(self, variant: str = "layout_smoke", seed: int = 7, wait_sec: Optional[float] = None) -> Dict[str, Any]:
        if wait_sec is None:
            wait_sec = self.ready_timeout
        if not self.token:
            self.login()
        pid = self.resolve_project()

        # 0. Ensure project runtime preference is bound (needed on fresh DBs such as StarryOS Guest)
        try:
            pref = self.api("GET", f"/api/v1/projects/{pid}/simulation/runtime-preference")
            if not pref.get("runtime_profile_id"):
                self.api(
                    "PUT",
                    f"/api/v1/projects/{pid}/simulation/runtime-preference",
                    {"runtime_profile_id": "native-mujoco"},
                )
        except SemanticError:
            pass

        # 1. Check MuJoCo runtime & ensure if offline
        try:
            rt_info = self.runtime("GET", "/api/v1/runtime")
        except SemanticError:
            self.api("POST", f"/api/v1/projects/{pid}/simulation/runtime/ensure?runtime_profile_id=native-mujoco", {})
            rt_info = self.runtime("GET", "/api/v1/runtime")

        # 2. Check existing active running instance
        snap = self._read_ready_snapshot(pid).get("simulation") or {}
        inst = snap.get("instance") or {}
        owned_instance_id = inst.get("instance_id")
        foreign_scene_error = (
            "MuJoCo runtime is in use by a different project; "
            "use an isolated runtime or wait for that project to stop its own scene"
        )
        active_id = rt_info.get("active_instance_id")
        if active_id and active_id != owned_instance_id:
            raise SemanticError(foreign_scene_error)
        if inst.get("instance_id") and inst.get("layout") == variant and inst.get("state") == "running":
            try:
                live = self.runtime("GET", f"/api/v1/scene-instances/{inst['instance_id']}")
                dev_check = self.get_device()
                ds_check = self.api("GET", "/api/v1/devices/snapshot").get("snapshot") or {}
                rob_check = {r["robot_id"]: r for r in ds_check.get("robots") or []}.get(self.robot_id) or {}
                pilot_ok = (rob_check.get("pilot") or {}).get("status") == "online"
                af_ok = (rob_check.get("ability_framework") or {}).get("status") == "ready"
                dev_idle = (
                    str(dev_check.get("status") or "").lower() in ("idle", "ready", "")
                    and not str(dev_check.get("current_execution_id") or "")
                )
                if live.get("state") == "running" and dev_idle and pilot_ok and af_ok:
                    self.instance_id = str(live["instance_id"])
                    self.generation = int(live.get("generation") or 1)
                elif live.get("state") == "running":
                    try:
                        self.api("POST", f"/api/v1/projects/{pid}/simulation/instances/{inst['instance_id']}/stop", {})
                    except SemanticError:
                        pass
            except SemanticError:
                inst = {}

        if not self.instance_id:
            if inst.get("instance_id"):
                if inst.get("state") == "running" or inst.get("layout") != variant:
                    try:
                        self.api(
                            "POST",
                            f"/api/v1/projects/{pid}/simulation/instances/{inst['instance_id']}/stop",
                            {},
                        )
                    except SemanticError:
                        pass
                try:
                    self.api(
                        "POST",
                        f"/api/v1/projects/{pid}/simulation/runtime/recover-interrupted",
                        {"instance_id": inst["instance_id"]},
                    )
                except SemanticError:
                    pass
            # Wait for our scene to stop; never mutate another project through the raw runtime
            for _ in range(15):
                try:
                    rt_now = self.runtime("GET", "/api/v1/runtime")
                except SemanticError:
                    break
                active_id = rt_now.get("active_instance_id")
                if not active_id and rt_now.get("state") != "busy":
                    break
                if active_id and active_id != owned_instance_id:
                    raise SemanticError(foreign_scene_error)
                time.sleep(1.0)
            self.api("POST", f"/api/v1/projects/{pid}/simulation/runtime/ensure?runtime_profile_id=native-mujoco", {})
            ps_list = self.api("GET", f"/api/v1/projects/{pid}/simulation/project-scenes").get("project_scenes") or []
            ps = next((x for x in ps_list if x.get("catalog_scene_id") == "depalletizing-r1pro"), None)
            if not ps:
                try:
                    added = self.api(
                        "POST",
                        f"/api/v1/projects/{pid}/simulation/project-scenes",
                        {
                            "catalog_scene_id": "depalletizing-r1pro",
                            "scene_version": "1.0.0",
                            "default_variant_id": variant,
                        },
                    )
                    ps = added.get("project_scene") or added
                except SemanticError:
                    ps = None
            if ps and ps.get("project_scene_id"):
                started = self.api(
                    "POST",
                    f"/api/v1/projects/{pid}/simulation/project-scenes/{ps['project_scene_id']}/instances",
                    {"request_id": f"bench-{int(time.time()*1000)}", "variant_id": variant, "seed": seed, "headless": True},
                    timeout=max(self.timeout, 300.0),
                )
            else:
                started = self.api(
                    "POST",
                    f"/api/v1/projects/{pid}/simulation/scenes/palletizing_depalletizing_tote_v1/instances",
                    {"request_id": f"bench-{int(time.time()*1000)}", "layout": variant, "seed": seed, "headless": True},
                    timeout=max(self.timeout, 300.0),
                )
            s_inst = started.get("instance") or started
            self.instance_id = str(s_inst["instance_id"])
            self.generation = int(s_inst.get("generation") or 1)

        # 3. Wait for Pilot + 7/7 Abilities + installed skills
        deadline = time.monotonic() + wait_sec
        last_robot: Dict[str, Any] = {}
        while time.monotonic() < deadline:
            ds = self.api("GET", "/api/v1/devices/snapshot").get("snapshot") or {}
            robots = {r["robot_id"]: r for r in ds.get("robots") or []}
            last_robot = robots.get(self.robot_id) or {}
            pilot_ok = (last_robot.get("pilot") or {}).get("status") == "online"
            af_ok = (last_robot.get("ability_framework") or {}).get("status") == "ready"
            healthy = [a for a in (last_robot.get("abilities") or []) if a.get("healthy") and a.get("selected")]
            if pilot_ok and af_ok and len(healthy) >= 7 and last_robot.get("status") in ("idle", "ready", ""):
                dev_full = self.get_device()
                installed_by_name = {
                    str(s.get("name")): str(s.get("version"))
                    for s in (dev_full.get("installed_skills") or [])
                    if s.get("enabled") and s.get("status") == "installed" and s.get("name") and s.get("version")
                }
                skills_ok = all(name in installed_by_name for name in SKILL_VERSIONS)
                live = self.runtime("GET", f"/api/v1/scene-instances/{self.instance_id}")
                dev_full_idle = (
                    str(dev_full.get("status") or "").lower() in ("idle", "ready", "")
                    and not str(dev_full.get("current_execution_id") or "")
                )
                if live.get("state") == "running" and skills_ok and dev_full_idle:
                    for name in SKILL_VERSIONS:
                        self.skill_versions[name] = installed_by_name[name]
                    self.generation = int(live.get("generation") or self.generation)
                    return dev_full
            time.sleep(5.0 if self.target == "starry" else 1.0)
        raise SemanticError(f"Robot {self.robot_id} did not become ready in {wait_sec}s: {last_robot.get('pilot')} / {last_robot.get('ability_framework')}")

    def reset_scene(self) -> int:
        pid = self.resolve_project()
        try:
            dev0 = self.get_device()
            cur_id = str(dev0.get("current_execution_id") or "")
            if cur_id:
                try:
                    self.stop_robot_execution(cur_id)
                except SemanticError:
                    try:
                        self.stop_device()
                    except SemanticError:
                        pass
                time.sleep(0.5)
        except SemanticError:
            pass
        try:
            res = self.api("POST", f"/api/v1/projects/{pid}/simulation/instances/{self.instance_id}/reset", {})
            inst = res.get("instance") or {}
            self.generation = int(inst.get("generation") or (self.generation + 1))
        except SemanticError:
            self.instance_id = ""
            self.ensure_ready()
        # Ensure robot idle, current_execution_id empty, and pilot online after reset
        poll_s = 2.0 if self.target == "starry" else 0.5
        deadline = time.monotonic() + (180.0 if self.target == "starry" else 15.0)
        cleared = False
        pilot_ok = False
        af_ok = False
        while time.monotonic() < deadline:
            dev = self.get_device()
            pilot_ok = (dev.get("pilot") or {}).get("status") == "online"
            af_ok = (dev.get("ability_framework") or {}).get("status") == "ready"
            healthy = sum(1 for a in (dev.get("abilities") or []) if a.get("healthy") and a.get("selected"))
            dev_idle = (
                str(dev.get("status") or "").lower() in ("idle", "ready", "")
                and not str(dev.get("current_execution_id") or "")
            )
            if pilot_ok and af_ok and healthy >= 7 and dev_idle:
                cleared = True
                break
            time.sleep(poll_s)
        if not cleared:
            try:
                self.api("POST", f"/api/v1/projects/{pid}/simulation/instances/{self.instance_id}/stop", {})
            except SemanticError:
                pass
            self.instance_id = ""
            self.ensure_ready()
        snap = self.get_mujoco_snapshot()
        self.generation = int(snap.get("generation") or self.generation)
        return self.generation

    def get_device_snapshot(self) -> Dict[str, Any]:
        return self.api("GET", "/api/v1/devices/snapshot")

    def get_device(self) -> Dict[str, Any]:
        return self.api("GET", f"/api/v1/devices/{urllib.parse.quote(self.robot_id)}").get("device") or {}

    def get_ability_map(self) -> Dict[str, Dict[str, Any]]:
        dev = self.get_device()
        return {a["role"]: a for a in dev.get("abilities") or [] if isinstance(a, dict) and a.get("role")}

    def get_af_endpoint(self) -> str:
        dev = self.get_device()
        ri = dev.get("runtime_instance") or {}
        ep = str(ri.get("ability_framework_endpoint") or "").strip()
        return ep

    def get_embodied_status(self) -> Optional[Dict[str, Any]]:
        try:
            res = self.api("GET", "/api/v1/system/embodied/status", timeout=15.0)
        except SemanticError:
            return None
        if isinstance(res, dict) and res.get("available"):
            return res
        return None

    def embodied_vision_check(self, captured_ns: int = 0) -> Optional[Dict[str, Any]]:
        try:
            res = self.api(
                "POST",
                "/api/v1/system/embodied/vision-check",
                {"captured_ns": int(captured_ns)},
                timeout=15.0,
            )
        except SemanticError:
            return None
        if isinstance(res, dict) and res.get("available"):
            return res
        return None

    def run_ability_direct(
        self, role: str, task_name: str, input_data: Dict[str, Any], timeout: float = 60.0
    ) -> Dict[str, Any]:
        """Call AbilityFramework directly when endpoint is reachable from runner host."""
        ep = self.get_af_endpoint()
        if not ep:
            raise SemanticError("No ability_framework_endpoint exposed")
        ab = self.get_ability_map()[role]
        ab_name = ab["ability_name"]
        ab_ver = ab["version"]
        ab_uuid = ab["instance_id"]
        _, manifest = self.req_json(
            ep, "GET", f"/api/manifest/{urllib.parse.quote(ab_name)}/{urllib.parse.quote(ab_ver)}", auth=False
        )
        task_def = next((t for t in manifest.get("tasks") or [] if t.get("taskName") == task_name), None)
        if not task_def:
            raise SemanticError(f"Task {task_name} missing in manifest for {role}")
        t0 = time.monotonic()
        _, start_res = self.req_json(
            ep,
            "POST",
            f"/api/ability/{urllib.parse.quote(ab_uuid)}/api/task/start",
            {"task_type": task_def["taskType"], "input": input_data},
            auth=False,
        )
        task_id = start_res["task_id"]
        deadline = t0 + timeout
        while time.monotonic() < deadline:
            _, st = self.req_json(
                ep,
                "POST",
                f"/api/ability/{urllib.parse.quote(ab_uuid)}/api/task/status",
                {"task_id": task_id},
                auth=False,
            )
            status = str(st.get("status") or "").lower()
            if status in ("completed", "failed", "stopped", "canceled"):
                elapsed = time.monotonic() - t0
                return {
                    "mode": "direct_af",
                    "role": role,
                    "task_name": task_name,
                    "task_id": task_id,
                    "status": status,
                    "payload": st.get("payload") or {},
                    "elapsed_s": elapsed,
                }
            time.sleep(0.05)
        raise SemanticError(f"Ability task {role}.{task_name} ({task_id}) timed out after {timeout}s")

    def run_ability_debug(
        self, role: str, task_name: str, input_data: Dict[str, Any], timeout: float = 60.0
    ) -> Dict[str, Any]:
        """Run ability via official Pilot debug endpoint + /ws/devices event stream."""
        ab = self.get_ability_map()[role]
        ab_uuid = ab["instance_id"]
        ws = _WSConn(
            self.studio_url,
            f"/ws/devices?token={urllib.parse.quote(self.token)}",
            timeout=timeout,
        )
        debug_id = ""

        def _stop_debug_best_effort() -> None:
            if not debug_id:
                return
            try:
                self.req_json(
                    self.studio_url,
                    "POST",
                    f"/api/v1/devices/{urllib.parse.quote(self.robot_id)}/abilities/debug/{urllib.parse.quote(debug_id)}/stop",
                    {},
                    expected=(200, 201, 202, 404, 409),
                    timeout=min(30.0, self.timeout),
                )
            except Exception:
                pass

        try:
            ws.send_json({"type": "sync", "after_sequence": 0})
            time.sleep(0.25 if self.target == "starry" else 0.05)
            t0 = time.monotonic()
            res = self.api(
                "POST",
                f"/api/v1/devices/{urllib.parse.quote(self.robot_id)}/abilities/debug",
                {"ability_instance_id": ab_uuid, "task_name": task_name, "input": input_data},
            )
            debug_obj = res.get("debug_execution") or {}
            debug_id = str(debug_obj.get("id") or "")
            deadline = t0 + timeout
            while time.monotonic() < deadline:
                rem = max(0.5, deadline - time.monotonic())
                try:
                    evt = ws.recv_json(timeout=min(5.0, rem))
                except socket.timeout:
                    continue
                if evt.get("type") == "error":
                    raise SemanticError(f"WS /ws/devices error: {evt}")
                if evt.get("resource_type") == "ability_debug" and evt.get("resource_id") == debug_id:
                    dbg = (evt.get("payload") or {}).get("debug") or {}
                    st = str(dbg.get("status") or "").lower()
                    if st in TERMINAL_DEBUG_STATUSES:
                        if st == "interrupted":
                            _stop_debug_best_effort()
                        return {
                            "mode": "pilot_debug",
                            "role": role,
                            "task_name": task_name,
                            "debug_id": debug_id,
                            "status": st,
                            "debug": dbg,
                            "elapsed_s": time.monotonic() - t0,
                        }
            raise SemanticError(f"Ability debug {role}.{task_name} ({debug_id}) timed out")
        except Exception:
            _stop_debug_best_effort()
            raise
        finally:
            ws.close()

    def start_skill_execution(
        self, skill_name: str, skill_version: str, input_data: Dict[str, Any], request_key: str
    ) -> Tuple[int, Dict[str, Any]]:
        pid = self.resolve_project()
        return self.req_json(
            self.studio_url,
            "POST",
            f"/api/v1/projects/{pid}/robots/{urllib.parse.quote(self.robot_id)}/skill-executions",
            {
                "skill_name": skill_name,
                "skill_version": skill_version,
                "request_key": request_key,
                "input": input_data,
            },
            expected=(200, 201, 202, 400, 422),
        )

    def get_robot_execution(
        self, execution_id: str, after_sequence: int = 0, *, deadline: Optional[float] = None
    ) -> Dict[str, Any]:
        after = after_sequence
        events: List[Dict[str, Any]] = []
        execution: Dict[str, Any] = {}
        while True:
            path = f"/api/v1/robot-executions/{execution_id}?after_sequence={after}"
            remaining = (deadline - time.monotonic()) if deadline is not None else self.timeout
            if remaining <= 0:
                raise SemanticError(f"Execution {execution_id} observation deadline expired after sequence {after}")
            try:
                res = self.api("GET", path, timeout=min(remaining, self.timeout))
            except SemanticError as exc:
                if deadline is None or not transient_read_error(exc) or time.monotonic() >= deadline:
                    raise
                time.sleep(min(1.0, max(0.0, deadline - time.monotonic())))
                continue
            execution = res.get("execution") or execution
            events.extend(res.get("events") or [])
            if not res.get("has_more"):
                return {"execution": execution, "events": events}
            nxt = int(res.get("next_sequence") or 0)
            if nxt <= after:
                break
            after = nxt
        return {"execution": execution, "events": events}

    def wait_robot_execution(
        self, execution_id: str, timeout: float = 240.0, stop_on_waiting_agent: bool = True
    ) -> Dict[str, Any]:
        poll_s = 1.5 if self.target == "starry" else 0.25
        deadline = time.monotonic() + timeout
        after = 0
        all_events: List[Dict[str, Any]] = []
        last: Dict[str, Any] = {"execution": {}, "events": all_events}
        while time.monotonic() < deadline:
            chunk = self.get_robot_execution(execution_id, after_sequence=after, deadline=deadline)
            ex = chunk.get("execution") or {}
            evs = chunk.get("events") or []
            if evs:
                all_events.extend(evs)
                seqs = [int(ev.get("sequence") or 0) for ev in evs if isinstance(ev, dict)]
                if seqs:
                    after = max(after, max(seqs))
            last = {"execution": ex, "events": all_events}
            st = str(ex.get("status") or "").lower()
            if st in TERMINAL_EXECUTION_STATUSES:
                return last
            if stop_on_waiting_agent and st == "waiting_agent":
                try:
                    self.stop_robot_execution(execution_id)
                except SemanticError:
                    pass
                stop_dl = time.monotonic() + (30.0 if self.target == "starry" else 15.0)
                while time.monotonic() < stop_dl:
                    chunk2 = self.get_robot_execution(execution_id, after_sequence=after, deadline=stop_dl)
                    ex2 = chunk2.get("execution") or {}
                    evs2 = chunk2.get("events") or []
                    if evs2:
                        all_events.extend(evs2)
                        seqs2 = [int(ev.get("sequence") or 0) for ev in evs2 if isinstance(ev, dict)]
                        if seqs2:
                            after = max(after, max(seqs2))
                    last = {"execution": ex2, "events": all_events}
                    st2 = str(ex2.get("status") or "").lower()
                    if st2 in TERMINAL_EXECUTION_STATUSES:
                        last["original_status"] = "waiting_agent"
                        return last
                    time.sleep(poll_s)
                last["original_status"] = "waiting_agent"
                return last
            time.sleep(poll_s)
        raise SemanticError(f"Execution {execution_id} timed out after {timeout}s (last status={last.get('execution', {}).get('status')})")

    def stop_robot_execution(self, execution_id: str) -> Any:
        return self.api("POST", f"/api/v1/robot-executions/{execution_id}/stop", {})

    def stop_device(self) -> Any:
        return self.api("POST", f"/api/v1/devices/{urllib.parse.quote(self.robot_id)}/stop", {})

    def get_mujoco_snapshot(self) -> Dict[str, Any]:
        if self.instance_id and self.runtime_url:
            try:
                return self.runtime("GET", f"/api/v1/scene-instances/{self.instance_id}/snapshot", timeout=5.0)
            except SemanticError:
                pass
        pid = self.resolve_project()
        return (self.api("GET", f"/api/v1/projects/{pid}/simulation/instances/{self.instance_id}/snapshot") or {}).get("snapshot") or {}

    def mujoco_hold(self) -> Any:
        snap = self.get_mujoco_snapshot()
        gen = int(snap.get("generation") or self.generation or 1)
        return self.runtime(
            "POST",
            f"/api/v1/scene-instances/{self.instance_id}/robots/{urllib.parse.quote(self.robot_id)}/hold",
            {"generation": gen},
        )

    def configure_llm_provider(
        self,
        endpoint_name: str,
        model: str,
        base_url: str,
        service: str,
        api_key: str,
    ) -> Dict[str, Any]:
        """Configure OpenAI-compatible LLM provider via Settings API and store service key."""
        cur = self.api("GET", "/api/v1/settings")
        base_hash = str(cur.get("base_hash") or "")
        if not base_hash:
            raise SemanticError(f"Settings snapshot missing base_hash: {list(cur.keys())}")
        patch_body = {
            "base_hash": base_hash,
            "patch": {
                "llm": {
                    "default": endpoint_name,
                    "providers": {
                        endpoint_name: {
                            "component": "openai",
                            "service": service,
                            "base_url": base_url,
                            "model": model,
                            "capabilities": ["text", "tool_call", "reasoning_effort"],
                            "options": {"max_tokens": 16384, "timeout_seconds": 300},
                            "price": {"prompt": 0, "completion": 0},
                        }
                    },
                }
            },
        }
        self.api("PATCH", "/api/v1/settings", patch_body)
        self.api("PUT", f"/api/v1/settings/keys/{urllib.parse.quote(service, safe='')}", {"key_value": api_key})
        verify = self.api("GET", "/api/v1/settings")
        ks = verify.get("key_sources") or {}
        llm_default = ((verify.get("settings") or {}).get("llm") or {}).get("default")
        if ks.get(endpoint_name) not in ("store", "env") or llm_default != endpoint_name:
            raise SemanticError(
                f"LLM provider verification failed: default={llm_default!r}, key_sources={ks}"
            )
        return verify

    def create_conversation(self, title: str = "D2 Bench") -> str:
        pid = self.resolve_project()
        res = self.api("POST", f"/api/v1/projects/{pid}/conversations", {"title": title})
        conv = res.get("conversation") or res
        return str(conv["id"])

    def send_plan_message(self, session_id: str, text: str) -> None:
        query = urllib.parse.urlencode({"token": self.token, "session_id": session_id})
        ws = _WSConn(self.studio_url, f"/ws/chat?{query}", timeout=30.0)
        try:
            ws.send_json({
                "type": "chat.message",
                "session_id": session_id,
                "text": text,
                "send_scope": {"type": "conversation", "intent": "plan"},
            })
            reply = ws.recv_json(timeout=30.0)
            if reply.get("type") == "error":
                raise SemanticError(f"WS chat error: {reply}")
        finally:
            ws.close()

    def wait_ready_proposal_or_clarify(
        self,
        timeout: float = 120.0,
        *,
        ignore_run_ids: Optional[Sequence[str]] = None,
        ignore_proposal_ids: Optional[Sequence[str]] = None,
        ignore_interaction_ids: Optional[Sequence[str]] = None,
    ) -> Tuple[str, Any]:
        pid = self.resolve_project()
        ign_runs = set(ignore_run_ids or ())
        ign_props = set(ignore_proposal_ids or ())
        retried_active_read = False
        ign_inter = set(ignore_interaction_ids or ())
        poll_s = 2.0 if self.target == "starry" else 0.5
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            inter = self.api(
                "GET", f"/api/v1/interactions?status=pending&project_id={urllib.parse.quote(pid)}"
            ).get("interactions") or []
            new_inter = [x for x in inter if str(x.get("id") or "") not in ign_inter]
            if new_inter:
                return "interaction", new_inter
            try:
                # One disconnected read per wait, no new instructions or approvals.
                path = f"/api/v1/projects/{pid}/plan-proposals/active"
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                read_deadline = min(deadline, time.monotonic() + self.timeout)
                try:
                    body = self.api("GET", path, timeout=min(remaining, self.timeout))
                except SemanticError as read_error:
                    if retried_active_read or not isinstance(read_error.__cause__, http.client.RemoteDisconnected):
                        raise
                    remaining = read_deadline - time.monotonic()
                    if remaining <= 0:
                        raise
                    retried_active_read = True
                    body = self.api("GET", path, timeout=remaining)
                if time.monotonic() >= read_deadline:
                    raise SemanticError("Active proposal response exceeded its read deadline")
                prop = body.get("plan_proposal") or {}
                pid_str = str(prop.get("id") or "")
                if prop.get("status") == "ready" and (not pid_str or pid_str not in ign_props):
                    return "proposal", prop
            except SemanticError as exc:
                if "HTTP 404" not in str(exc):
                    raise
            runs = self.api("GET", f"/api/v1/projects/{pid}/runs?page_size=20").get("runs") or []
            failed = [
                r for r in runs
                if r.get("status") == "failed" and str(r.get("id") or "") not in ign_runs
            ]
            if failed:
                raise SemanticError(f"Agent run failed: {failed[0]}")
            time.sleep(poll_s)
        raise SemanticError(f"Timed out waiting for Plan Proposal ({timeout}s)")


def _quat_to_yaw(q: Sequence[float]) -> float:
    if len(q) != 4:
        return 0.0
    x, y, z, w = float(q[0]), float(q[1]), float(q[2]), float(q[3])
    siny_cosp = 2.0 * (w * z + x * y)
    cosy_cosp = 1.0 - 2.0 * (y * y + z * z)
    return math.atan2(siny_cosp, cosy_cosp)


def _dist3(a: Sequence[float], b: Sequence[float]) -> float:
    return math.sqrt(sum((float(a[i]) - float(b[i])) ** 2 for i in range(3)))


def _dist2(a: Sequence[float], b: Sequence[float]) -> float:
    return math.sqrt((float(a[0]) - float(b[0])) ** 2 + (float(a[1]) - float(b[1])) ** 2)


class TrajectorySampler:
    """Async 20-30 Hz MuJoCo snapshot sampler computing TTFM, SPL, RMS Jerk, and physical errors."""

    def __init__(self, client: SemanticClient, out_jsonl: Optional[Path] = None, hz: float = 25.0) -> None:
        self.client = client
        self.out_jsonl = out_jsonl
        self.interval = 1.0 / max(1.0, hz)
        self.samples: List[Dict[str, Any]] = []
        self._stop_evt = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.t_start_ns = 0

    def start(self) -> None:
        self.samples = []
        self._stop_evt.clear()
        self.t_start_ns = time.monotonic_ns()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _capture_once(self) -> Optional[Dict[str, Any]]:
        try:
            snap = self.client.get_mujoco_snapshot()
        except Exception:
            return None
        t_ns = time.monotonic_ns()
        robots = {r.get("robot_id"): r for r in snap.get("robots") or []}
        robot = robots.get(self.client.robot_id) or {}
        bp = robot.get("base_pose") or {}
        pos = bp.get("position") or [0.0, 0.0, 0.0]
        quat = bp.get("quaternion_xyzw") or [0.0, 0.0, 0.0, 1.0]
        joints = {k: float((v or {}).get("position") or 0.0) for k, v in (robot.get("joints") or {}).items()}
        gs = robot.get("gripper_states") or {}
        objs = {o.get("source_id"): o for o in snap.get("objects") or []}
        tote = objs.get("tote-large-smoke") or {}
        tote_pos = ((tote.get("pose") or {}).get("position")) or [0.0, 0.0, 0.0]
        regs = {r.get("source_id"): r for r in snap.get("regions") or []}
        slot = regs.get("pallet-b-slot-r1-c1") or {}
        slot_pos = ((slot.get("pose") or {}).get("position")) or [1.19, 1.29, 0.16]
        rec = {
            "t_ns": t_ns,
            "generation": snap.get("generation"),
            "observed_at": snap.get("observed_at"),
            "instance_id": snap.get("instance_id"),
            "tote_observed": bool((tote.get("pose") or {}).get("position")),
            "base_pos": [float(pos[0]), float(pos[1]), float(pos[2])],
            "base_yaw": _quat_to_yaw(quat),
            "in_hold": bool(robot.get("in_hold")),
            "left_contact": bool((gs.get("left") or {}).get("hook_contact") or (gs.get("left") or {}).get("clamp_contact")),
            "right_contact": bool((gs.get("right") or {}).get("hook_contact") or (gs.get("right") or {}).get("clamp_contact")),
            "left_pos": float((gs.get("left") or {}).get("position") or 0.0),
            "right_pos": float((gs.get("right") or {}).get("position") or 0.0),
            "joints": joints,
            "tote_pos": [float(tote_pos[0]), float(tote_pos[1]), float(tote_pos[2])],
            "slot_pos": [float(slot_pos[0]), float(slot_pos[1]), float(slot_pos[2])],
        }
        self.samples.append(rec)
        if self.out_jsonl is not None:
            append_jsonl(self.out_jsonl, rec)
        return rec

    def _loop(self) -> None:
        while not self._stop_evt.is_set():
            t0 = time.monotonic()
            self._capture_once()
            dt = time.monotonic() - t0
            wait = self.interval - dt
            if wait > 0:
                self._stop_evt.wait(wait)

    def stop(self) -> List[Dict[str, Any]]:
        self._stop_evt.set()
        if self._thread is not None:
            self._thread.join(timeout=3.0)
        self._capture_once()
        return self.samples

    def compute_metrics(
        self,
        t_submit_ns: Optional[int] = None,
        ideal_path_m: Optional[float] = None,
        target_slot_xy: Tuple[float, float] = (1.19, 1.29),
    ) -> Dict[str, Any]:
        if not self.samples:
            return {"sample_count": 0}
        ref_t = t_submit_ns or self.t_start_ns
        s0 = self.samples[0]
        p0 = s0["base_pos"]
        y0 = s0["base_yaw"]
        j0 = s0["joints"]
        tote_z0 = s0["tote_pos"][2]

        # TTFM: first sample after ref_t with base move > 1mm, yaw > 5mrad, or joint delta > 5mrad
        ttfm_s: Optional[float] = None
        for s in self.samples:
            if s["t_ns"] < ref_t:
                continue
            moved = (
                _dist2(s["base_pos"], p0) > 0.001
                or abs((s["base_yaw"] - y0 + math.pi) % (2 * math.pi) - math.pi) > 0.005
                or any(abs(s["joints"].get(k, 0.0) - j0.get(k, 0.0)) > 0.005 for k in j0)
            )
            if moved:
                ttfm_s = (s["t_ns"] - ref_t) / 1e9
                break

        # Actual base path length
        path_m = 0.0
        for i in range(1, len(self.samples)):
            path_m += _dist2(self.samples[i]["base_pos"], self.samples[i - 1]["base_pos"])

        # RMS Jerk (3rd time derivative of base x,y position)
        rms_jerk: Optional[float] = None
        if len(self.samples) >= 5:
            # Estimate velocity, acceleration, jerk using consecutive valid dt > 1e-4 s
            pts = [(s["t_ns"] / 1e9, s["base_pos"][0], s["base_pos"][1]) for s in self.samples]
            vels = []
            for i in range(1, len(pts)):
                dt = pts[i][0] - pts[i - 1][0]
                if dt > 1e-4:
                    vels.append((0.5 * (pts[i][0] + pts[i - 1][0]), (pts[i][1] - pts[i - 1][1]) / dt, (pts[i][2] - pts[i - 1][2]) / dt))
            accs = []
            for i in range(1, len(vels)):
                dt = vels[i][0] - vels[i - 1][0]
                if dt > 1e-4:
                    accs.append((0.5 * (vels[i][0] + vels[i - 1][0]), (vels[i][1] - vels[i - 1][1]) / dt, (vels[i][2] - vels[i - 1][2]) / dt))
            jerks_sq = []
            for i in range(1, len(accs)):
                dt = accs[i][0] - accs[i - 1][0]
                if dt > 1e-4:
                    jx = (accs[i][1] - accs[i - 1][1]) / dt
                    jy = (accs[i][2] - accs[i - 1][2]) / dt
                    jerks_sq.append(jx * jx + jy * jy)
            if jerks_sq:
                rms_jerk = math.sqrt(sum(jerks_sq) / len(jerks_sq))

        max_lift_m = max(s["tote_pos"][2] - tote_z0 for s in self.samples)
        end_tote = self.samples[-1]["tote_pos"]
        place_err_xy_mm = _dist2(end_tote, target_slot_xy) * 1000.0
        end_robot = self.samples[-1]

        spl: Optional[float] = None
        if ideal_path_m is not None and ideal_path_m > 0:
            spl = ideal_path_m / max(path_m, ideal_path_m)

        return {
            "sample_count": len(self.samples),
            "duration_s": (self.samples[-1]["t_ns"] - self.samples[0]["t_ns"]) / 1e9,
            "ttfm_s": ttfm_s,
            "path_length_m": path_m,
            "ideal_path_m": ideal_path_m,
            "spl_if_success": spl,
            "rms_jerk_mps3": rms_jerk,
            "max_tote_lift_m": max_lift_m,
            "end_tote_pos_m": end_tote,
            "end_place_err_xy_mm": place_err_xy_mm,
            "end_base_pos_m": end_robot["base_pos"],
            "end_base_yaw_rad": end_robot["base_yaw"],
            "end_in_hold": end_robot["in_hold"],
            "end_grippers_released": (not end_robot["left_contact"]) and (not end_robot["right_contact"]),
        }


def _cpu_hog(stop_flag: Any) -> None:
    x = 1.0001
    while not stop_flag.is_set():
        for _ in range(50000):
            x = (x * 1.000001) % 999999.0 + 0.0001


def _mem_burst_hog(stop_flag: Any, max_mb: int) -> None:
    blocks: List[bytearray] = []
    while not stop_flag.is_set():
        blocks.append(bytearray(1024 * 1024))
        blocks[-1][0] = 1
        blocks[-1][-1] = 1
        if len(blocks) >= max_mb:
            blocks.pop(0)
        time.sleep(0.02)


def _studio_poller_hog(
    stop_flag: Any, studio_url: str, token: str, pid: str, poll_interval_s: float = 0.05
) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    while not stop_flag.is_set():
        for path in (f"/api/v1/projects/{pid}/simulation/snapshot", "/api/v1/devices/snapshot"):
            if stop_flag.is_set():
                break
            try:
                req = urllib.request.Request(studio_url + path, headers=headers)
                with opener.open(req, timeout=5) as resp:
                    resp.read()
            except Exception:
                pass
        time.sleep(poll_interval_s)


class InterferenceManager:
    """S4 synthetic interference generator: CPU workers, 1 MiB memory bursts, and Studio polling."""

    def __init__(
        self,
        cpu_workers: int = 0,
        mem_burst_mb: int = 0,
        studio_pollers: int = 0,
        studio_url: str = "",
        token: str = "",
        project_id: str = "",
        poll_interval_s: Optional[float] = None,
    ) -> None:
        is_guest_studio = ":3000" in (studio_url or "")
        self.cpu_workers = cpu_workers
        self.mem_burst_mb = mem_burst_mb
        self.studio_pollers = min(studio_pollers, 1) if is_guest_studio else studio_pollers
        self.studio_url = studio_url
        self.token = token
        self.project_id = project_id
        self.poll_interval_s = (
            float(poll_interval_s) if poll_interval_s is not None else (1.5 if is_guest_studio else 0.05)
        )
        self._stop = multiprocessing.Event()
        self._procs: List[multiprocessing.Process] = []

    def start(self) -> None:
        if self.cpu_workers <= 0 and self.mem_burst_mb <= 0 and self.studio_pollers <= 0:
            return
        self._stop.clear()
        for _ in range(self.cpu_workers):
            p = multiprocessing.Process(target=_cpu_hog, args=(self._stop,), daemon=True)
            p.start()
            self._procs.append(p)
        if self.mem_burst_mb > 0:
            p = multiprocessing.Process(target=_mem_burst_hog, args=(self._stop, self.mem_burst_mb), daemon=True)
            p.start()
            self._procs.append(p)
        if self.studio_pollers > 0 and self.studio_url and self.token and self.project_id:
            for _ in range(self.studio_pollers):
                p = multiprocessing.Process(
                    target=_studio_poller_hog,
                    args=(self._stop, self.studio_url, self.token, self.project_id, self.poll_interval_s),
                    daemon=True,
                )
                p.start()
                self._procs.append(p)

    def stop(self) -> None:
        self._stop.set()
        for p in self._procs:
            p.join(timeout=2.0)
            if p.is_alive():
                p.terminate()
                p.join(timeout=1.0)
        self._procs.clear()


def percentile(sorted_vals: Sequence[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(sorted_vals[int(k)])
    return float(sorted_vals[f]) * (c - k) + float(sorted_vals[c]) * (k - f)


def summarize_series(values: Sequence[float], seed: int = 20261206) -> Dict[str, Any]:
    nums = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    if not nums:
        return {"count": 0}
    s = sorted(nums)
    mean = sum(s) / len(s)
    var = sum((x - mean) ** 2 for x in s) / max(1, len(s) - 1)
    rng = random.Random(seed)
    n = len(s)
    if n >= 2:
        boots = []
        for _ in range(1000):
            sample = sorted(s[rng.randrange(n)] for _ in range(n))
            boots.append(percentile(sample, 50.0))
        boots.sort()
        ci_low, ci_high = percentile(boots, 2.5), percentile(boots, 97.5)
    else:
        ci_low, ci_high = s[0], s[0]
    return {
        "count": n,
        "min": s[0],
        "p50": percentile(s, 50.0),
        "p95": percentile(s, 95.0),
        "p99": percentile(s, 99.0),
        "max": s[-1],
        "mean": mean,
        "std": math.sqrt(var),
        "p50_ci95": [ci_low, ci_high],
    }


def cliffs_delta(a: Sequence[float], b: Sequence[float]) -> Optional[float]:
    if not a or not b:
        return None
    gt = sum(1 for x in a for y in b if x > y)
    lt = sum(1 for x in a for y in b if x < y)
    return (gt - lt) / (len(a) * len(b))


def mann_whitney_u(a: Sequence[float], b: Sequence[float]) -> Optional[Dict[str, Any]]:
    na, nb = len(a), len(b)
    if na == 0 or nb == 0:
        return None
    combined = [(float(x), 0) for x in a] + [(float(y), 1) for y in b]
    combined.sort(key=lambda item: item[0])
    ranks_a = 0.0
    tie_corr = 0.0
    i = 0
    n = na + nb
    while i < n:
        j = i
        while j < n and combined[j][0] == combined[i][0]:
            j += 1
        avg_rank = 0.5 * ((i + 1) + j)
        t = j - i
        if t > 1:
            tie_corr += (t ** 3 - t)
        for k in range(i, j):
            if combined[k][1] == 0:
                ranks_a += avg_rank
        i = j
    u_a = ranks_a - na * (na + 1) / 2.0
    u_b = na * nb - u_a
    u = min(u_a, u_b)
    mu = na * nb / 2.0
    denom_tie = max(1e-12, (n * (n - 1) - tie_corr / n))
    sigma_sq = (na * nb / 12.0) * ((n + 1) - tie_corr / (n * (n - 1))) if n > 1 else 0.0
    if sigma_sq <= 0:
        p_val = 1.0
    else:
        z = abs(u - mu) / math.sqrt(sigma_sq)
        p_val = math.erfc(z / math.sqrt(2.0))
    return {"u": u, "p_two_sided": p_val, "cliffs_delta": cliffs_delta(a, b)}


def fisher_exact_2x2(a_succ: int, a_fail: int, b_succ: int, b_fail: int) -> float:
    def log_comb(n: int, k: int) -> float:
        return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)

    r1 = a_succ + a_fail
    r2 = b_succ + b_fail
    c1 = a_succ + b_succ
    n = r1 + r2
    if n == 0:
        return 1.0
    denom = log_comb(n, c1)
    p_obs = math.exp(log_comb(r1, a_succ) + log_comb(r2, b_succ) - denom)
    p_sum = 0.0
    lo = max(0, c1 - r2)
    hi = min(r1, c1)
    for x in range(lo, hi + 1):
        p = math.exp(log_comb(r1, x) + log_comb(r2, c1 - x) - denom)
        if p <= p_obs * (1.0 + 1e-12):
            p_sum += p
    return min(1.0, p_sum)


def degradation_ratio(loaded: Optional[float], baseline: Optional[float]) -> Optional[float]:
    if loaded is None or baseline is None or baseline <= 0:
        return None
    return loaded / baseline


def gain_pct(before: Optional[float], after: Optional[float]) -> Optional[float]:
    if before is None or after is None or before <= 0:
        return None
    return (before - after) / before * 100.0
