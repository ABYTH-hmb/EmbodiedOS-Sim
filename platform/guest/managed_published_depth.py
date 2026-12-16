"""Resolve a CaptureRGBD artifact inside the robot's own exchange directory."""
from hashlib import sha256
import json
from pathlib import Path

from semantic_robot_sdk_core.models import SensorFrame


def published_depth(root, reference, robot, scene, generation):
    invocation = reference["invocation_id"]
    sequence = reference["sequence"]
    candidate = f"frame:{robot}:camera.depth:{generation}:{sequence}"
    if reference["candidate_id"] != candidate:
        raise ValueError("Depth candidate does not belong to this robot or generation")
    key = sha256(invocation.encode()).hexdigest()[:20]
    sensor_key = sha256(b"camera.depth").hexdigest()[:16]
    generation_key = sha256(str(generation).encode()).hexdigest()[:12]
    relative = Path("captures", key, f"{sensor_key}-{generation_key}-{sequence}.png")
    root = Path(root).resolve(strict=True)
    path = root / relative
    sidecar = path.with_suffix(".png.clock.json")
    receipt = path.with_suffix(".png.kernel.json")
    if any(p.resolve(strict=True) != p for p in (path, sidecar, receipt)):
        raise ValueError("Unexpected image exchange redirect")
    entry = json.loads(sidecar.read_bytes())
    proof = json.loads(receipt.read_bytes())
    expected = dict(scene=scene, generation=generation, robot=robot, sensor="camera.depth",
                    sequence=sequence, invocation=invocation, candidate_id=candidate,
                    encoding="png16-mm", artifact=relative.as_posix())
    if any(entry.get(k) != v for k, v in expected.items()):
        raise ValueError("Depth publication identity mismatch")
    data = path.read_bytes()
    if not (proof["released"] and proof["handle"] and proof["lease"] and
            proof["artifact"] == path.name and len(data) == entry["size"] == proof["sensor_bytes"] and
            sha256(data).hexdigest() == entry["sha256"] == proof["sha256"]):
        raise ValueError("Published depth does not match the sealed sensor buffer")
    clock = {k: entry[k] for k in ("scene", "host_capture_ns", "host_serve_ns", "guest_request_ns",
                                   "guest_receive_ns", "capture_earliest_ns", "capture_latest_ns")}
    age = clock["host_serve_ns"] - clock["host_capture_ns"]
    if not (0 < clock["host_capture_ns"] <= clock["host_serve_ns"] and
            0 < clock["guest_request_ns"] - age == clock["capture_earliest_ns"] <=
            clock["capture_latest_ns"] == clock["guest_receive_ns"] - age):
        raise ValueError("Invalid source capture clock")
    clock.update(capture_invocation=invocation, capture_candidate=candidate,
                 published_handle=proof["handle"], published_sha256=entry["sha256"],
                 published_artifact=relative.as_posix())
    frame = SensorFrame(sensor_id="camera.depth", generation=generation, sequence=sequence,
                        frame_id=entry["frame_id"], encoding=entry["encoding"], width=entry["width"],
                        height=entry["height"], observed_at=entry["observed_at"], payload=data)
    return frame, clock
