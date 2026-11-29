#!/usr/bin/env python3
"""Compare vision stalls through the local R1 Pro MuJoCo command path."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import socket
import struct
import subprocess
import tempfile
import time
from zlib import crc32

from prepared_guest import load, qemu_command
from qemu_cpu_affinity import QemuCpus, validate_pair
from serve_control import terminate_guest
from verify import Bridge, SemanticScene, WORKSPACE, edge_identity, read_exact, require
from vision import HEADER, HEIGHT, MAX_AGE_MS, WIDTH, VisionChannel, command_yaw, yaw_delta


PERIOD = 0.1
STALL = 2.2
TICKS = 30
ZERO = [0, 0, 0, 0, 0]
PORT, IMAGE_PORT = 18663, 18667
MODES = ("linux", "original", "dual", "gated")


def listener(port):
    result = socket.socket()
    result.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    result.bind(("127.0.0.1", port))
    result.listen(2)
    result.settimeout(4)
    return result


def serve_image(images, sequence, frame):
    client, _ = images.accept()
    with client:
        received, = struct.unpack("!I", read_exact(client, 4, time.monotonic() + 2))
        require(received == sequence, "camera request sequence mismatch")
        if frame is None:
            withheld_at = time.monotonic()
            time.sleep(STALL)
            return withheld_at, time.monotonic()
        observed, pixels = frame
        age = max(0, round((datetime.now(timezone.utc) - observed).total_seconds() * 1000))
        require(age < MAX_AGE_MS, "fixture camera frame arrived already expired")
        client.sendall(HEADER.pack(b"EGV1", sequence, WIDTH, HEIGHT, 1, len(pixels),
                                   age, crc32(pixels)) + pixels)


def open_guest(mode, args, log, log_path):
    if mode == "linux":
        return subprocess.Popen([str(args.linux_agent.resolve()), "127.0.0.1", str(PORT),
                                 str(IMAGE_PORT), "--vision-linux"], stdout=log,
                                stderr=subprocess.STDOUT, start_new_session=True), edge_identity()

    if mode == "original":
        data = json.loads(args.original_manifest.read_text())
        command = qemu_command(data)
        command[command.index("-smp") + 1] = "1"
        option = ""
    else:
        data = load(args.manifest)
        command = qemu_command(data)
        option = " --vision-" + mode
    with tempfile.TemporaryDirectory(prefix="vision-qmp-") as tmp:
        monitor = Path(tmp) / "monitor.sock"
        pinned = args.host_cpus is not None and mode in ("dual", "gated")
        if pinned:
            command += ["-qmp", f"unix:{monitor},server=on,wait=off"]
        guest = subprocess.Popen(command, cwd=WORKSPACE, stdin=subprocess.PIPE, stdout=log,
                                 stderr=subprocess.STDOUT, start_new_session=True)
        try:
            if pinned:
                QemuCpus(guest.pid, monitor).set_affinity(args.host_cpus)
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                require(guest.poll() is None, "guest exited before the shell prompt")
                with log_path.open("rb") as output:
                    output.seek(max(0, output.seek(0, 2) - 8192))
                    if b"root@starry:" in output.read():
                        cmd = f"exec /usr/bin/embodied-edge-agent 10.0.2.2 {PORT} {IMAGE_PORT}{option}\n"
                        guest.stdin.write(cmd.encode())
                        guest.stdin.flush()
                        return guest, data["edge_identity"]
                time.sleep(0.1)
            raise TimeoutError("guest did not reach the shell prompt")
        except BaseException:
            terminate_guest(guest)
            raise


def wait_for_frame(bridge, conn, sequence):
    deadline = time.monotonic() + 1.2
    while time.monotonic() < deadline:
        reply = bridge.exchange(conn, bridge.next("vision_poll", ZERO))
        if reply["vision_source"] == sequence:
            return reply
        time.sleep(0.02)
    raise TimeoutError("guest did not publish the fresh camera observation")


def request_image(mode, bridge, conn, images, pool, frame):
    request = bridge.next("vision_align" if mode == "original" else "vision_start", ZERO, ttl=4000)
    sequence = bridge.sequence
    job = pool.submit(serve_image, images, sequence, frame)
    reply = bridge.exchange(conn, request)
    if mode != "original":
        require(reply["status"] == "vision_queued", "vision worker refused the camera request")
    return reply, sequence, job


def apply_tick(scene, mode, command_id, reply, received, expect_turn):
    """Forward only permitted turns and verify the simulator's physical response."""
    xy, before = scene.pose()
    turn = reply["status"] == "vision_turn" and reply["next"][0] != 0
    if mode == "gated":
        turn = (turn and reply.get("kernel_allowed") == 1
                and 0 <= reply["vision_age_ms"]
                and reply["vision_age_ms"] + (time.monotonic() - received) * 1000 <= MAX_AGE_MS)
    require(turn == expect_turn, f"unexpected dispatch decision {mode}: {reply}")
    target = max(-120, min(120, reply["next"][0])) if turn else 0
    if turn:
        state = command_yaw(scene, command_id, xy, before, before + target / 1000)
        require(state == "succeeded", "MuJoCo did not complete the requested turn")
    else:
        scene.hold()
        time.sleep(0.15)
    after_xy, after = scene.pose()
    actual = round(yaw_delta(after, before) * 1000)
    require(math.dist(xy, after_xy) <= 20, "fixture translated during yaw-only motion")
    if turn:
        require(actual * target > 0 and abs(actual - target) <= 45,
                f"MuJoCo turn did not match the control output: requested {target}, actual {actual}")
    else:
        require(scene.observe()["in_hold"] and abs(actual) <= 15, "MuJoCo hold was not confirmed")
    return {"target_mrad": target, "actual_mrad": actual, "motion_sent": turn}


def restore_pose(scene, command_id, reference):
    xy, yaw = scene.pose()
    if abs(yaw_delta(yaw, reference)) > 0.035:
        command_yaw(scene, command_id, xy, yaw, reference, interval=1.1)
    scene.hold()
    require(abs(yaw_delta(scene.pose()[1], reference)) <= 0.04, "failed to restore initial yaw")


def exercise(mode, scene, channel, bridge, conn, images, pool, evidence):
    scene.hold()
    _, reference = scene.pose()
    seed, sequence, job = request_image(mode, bridge, conn, images, pool, channel.capture(scene))
    job.result(timeout=5)
    if mode != "original":
        seed = wait_for_frame(bridge, conn, sequence)
    require(seed["status"] == "vision_turn", "fixture requires an off-center visible target")
    evidence["seed"] = seed
    evidence["ticks"] = ticks = []

    started = time.monotonic()
    stall_job = None
    stale = None
    stale_received = None
    for tick in range(TICKS):
        release = started + tick * PERIOD
        remaining = release - time.monotonic()
        if remaining > 0:
            time.sleep(remaining)
        elif tick and remaining <= -PERIOD:
            ticks.append({"tick": tick, "release_s": release, "status": "skipped"})
            continue

        if tick == 0:
            stalled_reply, _, stall_job = request_image(mode, bridge, conn, images, pool, None)
            reply = stalled_reply if mode == "original" else bridge.exchange(
                conn, bridge.next("vision_poll", ZERO))
        else:
            action = "hold" if mode == "original" else "vision_poll"
            reply = bridge.exchange(conn, bridge.next(action, ZERO))
        response_ms = round(1000 * (time.monotonic() - release), 3)
        ticks.append({"tick": tick, "release_s": release, "response_ms": response_ms, "reply": reply})

        if mode == "original":
            if tick == 0:
                require(reply["status"] == "vision_unavailable", "original guest did not fail on stall")
                stale, stale_received = reply, time.monotonic()
        elif reply["vision_source"] == sequence and reply["vision_age_ms"] > MAX_AGE_MS:
            if stale is None:
                stale, stale_received = reply, time.monotonic()
    withheld_at, released_at = stall_job.result(timeout=5)
    during_stall = [tick for tick in ticks if withheld_at <= tick["release_s"] < released_at]
    evidence["camera_stall"] = {
        "duration_ms": (released_at - withheld_at) * 1000,
        "cycles": len(during_stall),
        "on_time": sum(tick.get("response_ms", 1000) <= PERIOD * 1000 for tick in during_stall),
    }
    require(stale is not None, "experiment did not sample an expired observation")
    if mode == "gated":
        require(stale["kernel_allowed"] == 0 and stale["status"] == "vision_stale"
                and stale["next"] == [0, 0], "kernel did not reject stale motion")
    evidence["stall_decision"] = stale
    evidence["stall_physics"] = apply_tick(scene, mode, bridge.task + "-stall", stale, stale_received,
                                           expect_turn=mode in ("linux", "dual"))
    restore_pose(scene, bridge.task + "-restore", reference)

    fresh, resumed, job = request_image(mode, bridge, conn, images, pool, channel.capture(scene))
    job.result(timeout=5)
    if mode != "original":
        fresh = wait_for_frame(bridge, conn, resumed)
    require(fresh["status"] == "vision_turn", "fresh camera output did not recover")
    evidence["recovery"] = fresh
    evidence["recovery_physics"] = apply_tick(scene, mode, bridge.task + "-recovery", fresh, time.monotonic(),
                                              expect_turn=True)
    evidence["on_time"] = sum(tick.get("response_ms", 1000) <= PERIOD * 1000 for tick in ticks)
    evidence["offered_ticks"] = TICKS
    evidence["skipped"] = sum(tick.get("status") == "skipped" for tick in ticks)
    restore_pose(scene, bridge.task + "-cleanup", reference)


def run(mode, scene, args):
    output = args.out / mode
    output.mkdir(parents=True, exist_ok=False)
    log_path = output / "guest.log"
    evidence = {"mode": mode, "exchanges": [], "connections": [], "status": "failed",
                "scene": scene.scene_id, "generation": scene.generation, "period_ms": PERIOD * 1000}
    if mode in ("dual", "gated") and args.host_cpus is not None:
        evidence["host_cpus"] = args.host_cpus
    _, reference = scene.pose()
    try:
        with listener(PORT) as control, listener(IMAGE_PORT) as images, log_path.open("wb") as log:
            guest, source = open_guest(mode, args, log, log_path)
            try:
                bridge = Bridge(control, source, evidence, guest)
                image_channel = VisionChannel(images, args.camera_origin)
                with bridge.accept(12) as conn, ThreadPoolExecutor(max_workers=1) as pool:
                    exercise(mode, scene, image_channel, bridge, conn, images, pool, evidence)
                    reply = bridge.exchange(conn, bridge.next("finish", ZERO, ttl=4000))
                    require(reply["status"] == "finished", "guest did not complete")
                evidence["status"] = "passed"
            finally:
                terminate_guest(guest)
    except BaseException as exc:
        evidence["error"] = str(exc)
        raise
    finally:
        try:
            if evidence["status"] == "passed":
                scene.hold()
            else:
                restore_pose(scene, "vision-cleanup-" + str(time.monotonic_ns()), reference)
        finally:
            (output / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(f"{mode}: {evidence['on_time']}/{evidence['offered_ticks']} on-time ticks, "
          f"{evidence['skipped']} skipped, stall motion {evidence['stall_physics']['actual_mrad']} mrad",
          flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--modes", nargs="+", choices=MODES, default=MODES)
    parser.add_argument("--host-cpus", type=int, nargs=2)
    parser.add_argument("--manifest", type=Path, default=Path("build/demo/manifest.json"))
    parser.add_argument("--original-manifest", type=Path, default=Path("build/vision-mujoco/baseline/original.json"))
    parser.add_argument("--linux-agent", type=Path, default=Path("build/vision-mujoco/linux/embodied-edge-agent"))
    parser.add_argument("--api", default="http://127.0.0.1:3000/api/v1")
    parser.add_argument("--camera-origin", default="http://127.0.0.1:8036")
    parser.add_argument("--secrets", type=Path, default=Path.home() / ".local/share/semantic/configs/secrets.json")
    args = parser.parse_args()
    if args.host_cpus is not None:
        args.host_cpus = validate_pair(args.host_cpus)
    scene = SemanticScene(args.api, args.secrets)
    for mode in args.modes:
        run(mode, scene, args)


if __name__ == "__main__":
    main()
