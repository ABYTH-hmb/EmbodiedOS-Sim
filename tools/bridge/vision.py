"""Transport actual MuJoCo RGB pixels and check the StarryOS steering loop."""

import ast
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import math
import socket
import struct
import time
from urllib.parse import urlsplit
from zlib import crc32

WIDTH, HEIGHT = 160, 120
HEADER = struct.Struct("!4s7I")
MAX_AGE_MS = 1500


def extract_rgb(data, width, height):
    # MuJoCo raw RGB uses a NPY v1.0 header and contiguous HWC uint8 pixels.
    if data[:8] != b"\x93NUMPY\x01\x00" or len(data) < 10:
        raise ValueError("unsupported RGB array header")
    length = int.from_bytes(data[8:10], "little")
    if not 1 <= length <= 512 or length + 10 > len(data):
        raise ValueError("invalid RGB array header length")
    header = ast.literal_eval(data[10:10 + length].decode("ascii").strip())
    expected = {"descr": "|u1", "fortran_order": False, "shape": (height, width, 3)}
    if header != expected or len(data) != length + 10 + width * height * 3:
        raise ValueError("unexpected RGB layout")
    if (width, height) != (640, 480):
        raise ValueError("vision demo expects 640x480 source RGB")

    rgb = memoryview(data)[10 + length:]
    sample = bytearray(WIDTH * HEIGHT * 3)
    for y in range(HEIGHT):
        base = ((y * 4 + 2) * width + 2) * 3
        for x in range(WIDTH):
            start, dest = base + x * 12, (y * WIDTH + x) * 3
            sample[dest:dest + 3] = rgb[start:start + 3]
    return bytes(sample)


class VisionChannel:
    def __init__(self, listener, origin):
        url = urlsplit(origin)
        if (url.scheme != "http" or url.hostname not in ("127.0.0.1", "localhost")
                or url.username or url.password or url.query or url.fragment or url.path not in ("", "/")):
            raise ValueError("camera origin must be a local HTTP origin")
        self.listener = listener
        self.api = origin.rstrip("/") + "/api/v1"
        self.url = self.api + "/robots/r1_pro_tote_gripper-1/sensors/camera.rgb/frames/latest"
        self.last_observed = None

    def check_scene(self, scene):
        with scene.http.open(self.api + "/runtime", timeout=3) as response:
            active = json.load(response)
        if active.get("active_instance_id") != scene.scene_id:
            raise ValueError("camera runtime is not serving the approved scene")

    def capture(self, scene):
        self.check_scene(scene)
        with scene.http.open(self.url, timeout=6) as response:
            raw = response.read(2_000_001)
        self.check_scene(scene)
        if len(raw) > 2_000_000:
            raise ValueError("RGB response above size limit")
        obj = json.loads(raw)
        if (obj["sensor_id"], obj["kind"], obj["media_type"], obj["encoding"], obj["generation"]) != (
                "camera.rgb", "rgb", "application/x-npy", "base64", scene.generation):
            raise ValueError("unexpected camera metadata")
        observed = datetime.fromisoformat(obj["observed_at"].replace("Z", "+00:00"))
        identity = (scene.scene_id, scene.generation)
        if observed.tzinfo is None:
            raise ValueError("camera observation has no time zone")
        if self.last_observed and self.last_observed[0] == identity and observed <= self.last_observed[1]:
            raise ValueError("camera observation is not new")
        pixels = extract_rgb(base64.b64decode(obj["data"], validate=True), obj["width"], obj["height"])
        self.last_observed = identity, observed
        return observed, pixels

    def request(self, scene, bridge, conn, fault=None):
        request = bridge.next("vision_align", [0, 0, 0, 0, 0], ttl=4000)
        return self.exchange_frame(scene, bridge, conn, request, fault)

    def exchange_frame(self, scene, bridge, conn, request, fault=None):
        observed, pixels = self.capture(scene)
        crc = crc32(pixels)
        sequence = json.loads(request[4:])["sequence"]

        def serve():
            self.listener.settimeout(3)
            client, _ = self.listener.accept()
            with client:
                client.settimeout(2)
                read = bytearray()
                while len(read) < 4:
                    data = client.recv(4 - len(read))
                    if not data:
                        raise EOFError("missing guest image request")
                    read.extend(data)
                if struct.unpack("!I", read)[0] != sequence:
                    raise ValueError("image request refers to a different action")
                age = round((datetime.now(timezone.utc) - observed).total_seconds() * 1000)
                if age < -100:
                    raise ValueError("camera clock is ahead of host")
                age = max(0, age)
                if fault == "unavailable":
                    return age
                header = HEADER.pack(b"EGV1", sequence + (fault == "sequence"), WIDTH, HEIGHT,
                                     2 if fault == "format" else 1, len(pixels),
                                     MAX_AGE_MS + 1 if fault == "stale" else age, crc ^ (fault == "crc"))
                if fault in ("sequence", "format", "stale") or age > MAX_AGE_MS:
                    client.sendall(header)
                else:
                    client.sendall(header + (pixels[:300] if fault == "short" else pixels))
                return age

        with ThreadPoolExecutor(max_workers=1) as pool:
            job = pool.submit(serve)
            result = bridge.exchange(conn, request)
            age = job.result(timeout=5)
        return result, {"observed_at": observed.isoformat(), "host_age_ms": age,
                        "rgb_sha256": hashlib.sha256(pixels).hexdigest(), "host_crc32": crc,
                        "payload_bytes": len(pixels), "fault": fault}


def require_fresh_vision(result, frame):
    if result.get("kernel_allowed") != 1 or not 0 <= result.get("vision_age_ms", -1) <= MAX_AGE_MS:
        raise RuntimeError("StarryOS kernel did not approve a fresh camera frame")
    if frame["host_crc32"] != result["vision"]["crc32"]:
        raise RuntimeError("camera checksum mismatch")
    observed = datetime.fromisoformat(frame["observed_at"])
    if not -100 <= (datetime.now(timezone.utc) - observed).total_seconds() * 1000 <= MAX_AGE_MS:
        raise RuntimeError("camera frame expired before dispatch")


def yaw_delta(after, before):
    delta = after - before
    return math.atan2(math.sin(delta), math.cos(delta))


def command_yaw(scene, command_id, xy, before, after, interval=0.65):
    points = [{"time_from_start_seconds": seconds,
               "positions": {"x": xy[0] / 1000, "y": xy[1] / 1000, "yaw": angle}}
              for seconds, angle in ((0, before), (interval, after))]
    return scene.apply(command_id, "base_trajectory", {"frame_id": "world", "points": points})


def verify_visual_servo(scene, bridge, conn, channel, evidence):
    scene.hold()
    initial_xy, initial_yaw = scene.pose()
    records = evidence["vision"] = []

    def check(condition, message):
        if not condition:
            raise RuntimeError(message)

    def reposition(yaw, label):
        for attempt in range(3):
            _, before = scene.pose()
            if abs(yaw_delta(before, yaw)) <= 0.04:
                return
            command_id = "{}-fixture-{}-{}".format(bridge.task, label, attempt)
            command_yaw(scene, command_id, initial_xy, before, yaw, interval=1.25)
        _, actual = scene.pose()
        check(abs(yaw_delta(actual, yaw)) <= 0.04,
              "could not position camera fixture {}: target {:.3f}, actual {:.3f}".format(label, yaw, actual))

    def observe(fault=None):
        result, meta = channel.request(scene, bridge, conn, fault)
        row = {**meta, "guest": result}
        records.append(row)
        if fault is None:
            require_fresh_vision(result, meta)
        elif fault == "stale":
            check(result.get("kernel_allowed") == 0, "kernel did not reject the stale frame")
        return row

    def verify_hold(row, expected):
        result = row["guest"]
        check(result["status"] == expected and result["next"] == [0, 0],
              "expected hold decision: " + str(result))
        scene.hold()
        xy, before = scene.pose()
        time.sleep(0.15)
        after_xy, after = scene.pose()
        check(scene.observe()["in_hold"] and math.dist(xy, after_xy) <= 10
              and abs(yaw_delta(after, before)) <= 0.015, "physical hold could not be confirmed")
        row["confirmed_hold"] = True

    def align(label, first_sign):
        start = len(records)
        for _ in range(9):
            row = observe()
            result = row["guest"]
            if result["status"] == "vision_aligned":
                verify_hold(row, "vision_aligned")
                check(len(records) > start + 1, "fixture started already aligned")
                return
            delta, unused = result["next"]
            check(result["status"] == "vision_turn" and unused == 0 and 0 < abs(delta) <= 240,
                  "expected bounded guest turn: " + str(result))
            if len(records) == start + 1:
                check(delta * first_sign > 0, "unexpected first turn for " + label)
            xy, before = scene.pose()
            require_fresh_vision(result, row)
            state = command_yaw(scene, bridge.task + "-rgb-" + str(result["sequence"]),
                                xy, before, before + delta / 1000)
            after_xy, after = scene.pose()
            actual = round(yaw_delta(after, before) * 1000)
            check(state == "succeeded" and math.dist(xy, after_xy) <= 15
                  and abs(actual - delta) <= 35 and actual * delta > 0, "physical turn did not follow guest decision")
            row.update({"scenario": label, "actual_delta_mrad": actual})
        raise RuntimeError("target did not align within nine visual frames")

    try:
        # Two camera viewpoints on the existing green pallet in the pinned R1 Pro scene.
        align("target_left", 1)
        reposition(initial_yaw + 1.25, "right")
        align("target_right", -1)
        for fault, status in (("crc", "vision_invalid"), ("format", "vision_invalid"),
                              ("sequence", "vision_invalid"), ("short", "vision_invalid"),
                              ("stale", "vision_stale"), ("unavailable", "vision_unavailable")):
            verify_hold(observe(fault), status)
        reposition(initial_yaw - 0.4, "missing")
        verify_hold(observe(), "vision_missing")
        reposition(initial_yaw, "restore")
    finally:
        scene.hold()
