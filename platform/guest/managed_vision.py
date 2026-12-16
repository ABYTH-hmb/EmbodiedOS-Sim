"""Carry source camera timing alongside each published, verified image."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

RECEIPTS = "/tmp/embodied-ability-vision.jsonl"


def record_frame(root, exchange_path, source_clock, candidate, invocation_id, robot):
    path = Path(root) / exchange_path
    with path.with_suffix(path.suffix + ".kernel.json").open() as stream:
        proof = json.load(stream)
    if not proof["released"] or proof["sensor_bytes"] != candidate["payload_size"]:
        raise ValueError("Incomplete managed frame publication")
    entry = dict(source_clock, robot=robot, invocation=invocation_id, sensor=candidate["sensor_id"],
                 sequence=candidate["sequence"], generation=candidate["generation"],
                 frame_id=candidate["frame_id"], candidate_id=candidate["candidate_id"],
                 encoding=candidate["encoding"], width=candidate["width"], height=candidate["height"],
                 observed_at=candidate["observed_at"], artifact=exchange_path, sha256=proof["sha256"], size=proof["sensor_bytes"])
    data = (json.dumps(entry, separators=(",", ":")) + "\n").encode()
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    try:
        os.replace(tmp.name, path.with_suffix(path.suffix + ".clock.json"))
    finally:
        if os.path.exists(tmp.name):
            os.unlink(tmp.name)
    fd = os.open(RECEIPTS, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
    try:
        if os.write(fd, data) != len(data):
            raise OSError("Incomplete frame clock receipt")
    finally:
        os.close(fd)
