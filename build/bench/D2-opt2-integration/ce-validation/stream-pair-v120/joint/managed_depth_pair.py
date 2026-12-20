"""Receive two separate native depth publications plus their held scene observation."""
import base64
from contextvars import ContextVar
from datetime import datetime
import json
from pathlib import Path
from time import monotonic_ns
from types import SimpleNamespace
from urllib.parse import urlencode

from semantic_robot_sdk_core.models import SensorFrame


PENDING = ContextVar("pending_clearance_pair", default=None)


def unpack_observation(response, wire):
    import hashlib, zlib
    begin = monotonic_ns()
    h = response.headers
    limit = 16 * 1024 * 1024
    if h.get("X-Pair-Stream") == "zlib-pair-1":
        import struct
        if len(wire) <= 64 or len(wire) > limit+64 or not response.chunked or h.get("Content-Length") is not None:
            raise ValueError("Invalid streamed pair length")
        magic,size,packed,prefix,encode_ns,served,digest = struct.unpack(">4sIIIQQ32s",wire[-64:])
        if not (magic==b"EP01" and 0<size<=limit and 0<prefix<packed==len(wire)-64
                and int(h["X-Pair-Prefix"])==prefix and encode_ns>0 and served>0):
            raise ValueError("Invalid streamed pair footer")
        decoder = zlib.decompressobj()
        plain = decoder.decompress(wire[:-64],size+1)
        if (not decoder.eof or decoder.unused_data or decoder.unconsumed_tail
                or len(plain)!=size or hashlib.sha256(plain).digest()!=digest):
            raise ValueError("Invalid streamed observation content")
        return plain,dict(wire_bytes=len(wire),raw_bytes=size,digest=digest.hex(),
                          wire_sha=hashlib.sha256(wire).hexdigest(),served_ns=served,prefix_bytes=prefix,
                          encode_ns=encode_ns,decode_ns=monotonic_ns()-begin,protocol="zlib-pair-1")
    size = int(h["X-Pair-Size"])
    if not (h["Content-Encoding"] == "deflate" and 0 < size <= limit
            and 0 < len(wire) == int(h["Content-Length"]) <= limit):
        raise ValueError("Invalid paired observation framing")
    decoder = zlib.decompressobj()
    plain = decoder.decompress(wire, size + 1)
    if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or len(plain) != size:
        raise ValueError("Incomplete or excess observation data")
    digest = hashlib.sha256(plain).hexdigest()
    if digest != h["X-Pair-Digest"]:
        raise ValueError("Observation digest mismatch")
    return plain, dict(wire_bytes=len(wire), raw_bytes=len(plain), digest=digest,
                       encode_ns=int(h["X-Pair-Encode-Ns"]), decode_ns=monotonic_ns()-begin)

def acquire(backend, generation, command):
    scene = backend._scene_instance_id
    url = backend._robot_path("clearance-depth-pair") + "?" + urlencode(dict(generation=generation, command=command))
    upload_times = {}
    # Older paired builds use the original read endpoint. The staged build installs
    # the optional transport module along with the SDK submission entry point.
    if Path(__file__).with_name("managed_clearance_transport.py").is_file():
        from .managed_clearance_transport import CHANNEL
        channel = CHANNEL.get()
        if channel is None:
            raise ValueError("No owned clearance transport for this command")
        if hasattr(channel,"upload"):
            channel.upload(generation,command)
            upload_times = dict(upload_begin_ns=channel.upload_begin_ns,upload_ack_ns=channel.upload_ack_ns,
                                uploaded_bytes=len(channel.body))
        sent = monotonic_ns()
        response, payload = channel.prepare(generation,command)
        upload_times["pair_wire"] = channel.pair_wire
    else:
        sent = monotonic_ns()
        response, payload = backend._request("GET", url)
    received = monotonic_ns()
    payload, codec = unpack_observation(response, payload)
    upload_times["pair_codec"] = codec
    doc = json.loads(payload)
    served = codec["served_ns"] if codec.get("protocol")=="zlib-pair-1" else int(response.headers["X-Semantic-Served-Mono-Ns"])
    entered = doc["entered"]
    if (doc["scene"] != scene or doc["generation"] != generation or doc["robot"] != backend.robot_id
            or doc["command"] != command or doc["held"] is not True or len(doc["frames"]) != 2):
        raise ValueError("Invalid held observation identity")
    observed = []
    for row in doc["frames"]:
        m, captured = row["metadata"], row["capture"]
        if not (0 < entered <= captured <= served and m["generation"] == generation
                and m["sensor_id"] == "camera.depth" and m["stream"] == "sensor" and m["encoding"] == "png16-mm"):
            raise ValueError("Invalid original depth producer or capture clock")
        # The host enters after guest transmit and serves before guest receive.
        # The two monotonic clock offsets therefore have conservative lower/upper bounds.
        # Allow an extra 1% of host service time (at least 1 ms) for clock-rate uncertainty.
        guard = max(1_000_000,(served-entered)//100)
        earliest = max(sent,sent+captured-entered-guard)
        latest = min(received,received-(served-captured)+guard)
        if not 0 < earliest <= latest <= received:
            raise ValueError("Inconsistent clearance clock bounds")
        frame = SensorFrame(sensor_id=m["sensor_id"],sequence=m["sequence"],generation=m["generation"],
                            frame_id=m["frame"],encoding=m["encoding"],width=m["width"],height=m["height"],
                            observed_at=m["observed_at"],payload=base64.b64decode(row["payload"],validate=True))
        clock = dict(scene=scene,host_request_ns=entered,host_capture_ns=captured,host_serve_ns=served,
                     guest_request_ns=sent,guest_receive_ns=received,capture_earliest_ns=earliest,
                     capture_latest_ns=latest,clock_guard_ns=guard)
        clock.update(upload_times)
        observed.append((frame,clock))
    first, second = observed
    if not (first[0].sequence < second[0].sequence and first[1]["host_capture_ns"] < second[1]["host_capture_ns"]):
        raise ValueError("Native camera did not supply two independent publications")
    raw = doc["snapshot"]
    if raw["instance_id"] != scene or raw["generation"] != generation:
        raise ValueError("Geometry and frames belong to different scene generations")
    def items(rows):
        return [SimpleNamespace(source_id=item["source_id"],extent=item.get("extent"),category=item.get("category"),
                                pose=backend._pose(item["pose"])) for item in rows]
    snapshot = SimpleNamespace(instance_id=scene,generation=generation,coordinate_frame=raw["coordinate_frame"],
                               observed_at=datetime.fromisoformat(raw["observed_at"].replace("Z","+00:00")),
                               objects=items(raw["objects"]), regions=items(raw["regions"]))
    PENDING.set((command,first[0].sequence,second,snapshot,backend._pose(doc["base"])))
    return first


def take(command, sequence):
    pair = PENDING.get()
    PENDING.set(None)
    if not pair or pair[:2] != (command,sequence):
        raise ValueError("Missing paired evidence for this command and safety frame")
    return pair[2:]
