"""Native simulation side of a held grasp clearance. Both frames come from the existing sensor producer."""
import base64
import threading
from time import monotonic_ns

from fastapi.responses import JSONResponse
from plugin_mujoco.errors import ConflictError


class UnsubmittedExpiredFrame(ConflictError):
    """Only raised by check_dispatch before instance.submit_command is called."""


def compress_observation(response):
    import zlib, hashlib
    begin = monotonic_ns()
    plain = response.body
    wire = zlib.compress(plain, 1)
    response.body = wire
    response.headers["Content-Encoding"] = "deflate"
    response.headers["Content-Length"] = str(len(wire))
    response.headers["X-Pair-Size"] = str(len(plain))
    response.headers["X-Pair-Digest"] = hashlib.sha256(plain).hexdigest()
    response.headers["X-Pair-Encode-Ns"] = str(monotonic_ns()-begin)
    return response

class ClearancePairs:
    def __init__(self):
        self.lock = threading.Lock()
        self.frames = {}

    def capture(self, instance, robot_id, generation, command):
        entered = monotonic_ns()
        if not command or len(command) > 192 or generation != instance.record.generation:
            raise ConflictError("Invalid clearance identity")
        first = instance.encoded_sensor_frame(robot_id, "camera.depth")
        # Require two real post-request capture instants; the guest has already confirmed hold.
        while first.captured_mono_ns < entered:
            if monotonic_ns() - entered >= 1_500_000_000:
                raise ConflictError("No post-hold native depth publication")
            first = instance.encoded_sensor_frame(robot_id, "camera.depth", after_sequence=first.metadata.sequence)
        second = instance.encoded_sensor_frame(robot_id, "camera.depth", after_sequence=first.metadata.sequence)
        if not (entered <= first.captured_mono_ns < second.captured_mono_ns
                and first.metadata.generation == second.metadata.generation == generation
                and first.metadata.sequence < second.metadata.sequence):
            raise ConflictError("Native depth pair changed generation or sequence")
        snapshot = instance.snapshot()
        robots = [robot for robot in snapshot.robots if robot.robot_id == robot_id]
        if (snapshot.generation != generation or len(robots) != 1 or not robots[0].in_hold
                or robots[0].generation != generation):
            raise ConflictError("Clearance requires a held robot in the same scene generation")
        def encode(frame):
            return dict(metadata=frame.metadata.model_dump(mode="json"), capture=frame.captured_mono_ns,
                        payload=base64.b64encode(frame.payload).decode("ascii"))
        geometry = snapshot.model_dump(mode="json", include={"instance_id","generation","coordinate_frame",
                                                             "observed_at","objects","regions"})
        body = dict(scene=snapshot.instance_id, generation=generation, command=command, robot=robot_id,
                    entered=entered, frames=[encode(first),encode(second)], snapshot=geometry,
                    base=robots[0].base_pose.model_dump(mode="json"), held=robots[0].in_hold)
        response = compress_observation(JSONResponse(body))
        key = (snapshot.instance_id,generation,robot_id,command)
        with self.lock:
            if key in self.frames:
                raise ConflictError("Duplicate clearance observation request")
            self.frames[key] = (first.captured_mono_ns,second.captured_mono_ns)
        response.headers["X-Semantic-Served-Mono-Ns"] = str(monotonic_ns())
        return response

    def check_dispatch(self, instance, robot_id, payload):
        key = (instance.record.instance_id,payload.scene_generation,robot_id,payload.command_id)
        with self.lock:
            captures = self.frames.get(key)
        if captures is not None:
            now = monotonic_ns()
            if any(not 0 <= now - stamp <= 1_500_000_000 for stamp in captures):
                raise UnsubmittedExpiredFrame("Native camera pair expired before physical command acceptance")


class StreamPair(JSONResponse):
    """Stream a prefix containing the first live depth frame, then the rest.

    The producer, sampling rate, snapshot and two-frame commit test stay intact.
    An interrupted response never substitutes a partial pair for the full one.
    """
    def __init__(self, owner, instance, robot_id, generation, command, key, item):
        import zlib
        entered = monotonic_ns()
        if not command or len(command) > 192 or generation != instance.record.generation:
            raise ConflictError("Invalid clearance identity")
        first = instance.encoded_sensor_frame(robot_id, "camera.depth")
        while first.captured_mono_ns < entered:
            if monotonic_ns() - entered >= 1_500_000_000:
                raise ConflictError("No post-hold native depth publication")
            first = instance.encoded_sensor_frame(robot_id, "camera.depth", after_sequence=first.metadata.sequence)
        if first.metadata.generation != generation:
            raise ConflictError("Native depth generation changed")
        self.owner, self.key, self.item = owner, key, item
        self.instance, self.first = instance, first
        self.entered = entered
        self.base_doc = dict(scene=key[0],generation=generation,command=command,robot=robot_id,
                             entered=entered,frames=[self.encode_frame(first)])
        partial = JSONResponse(self.base_doc).body
        if not partial.endswith(b']}'):
            raise ValueError("Unexpected initial JSON framing")
        self.prefix = partial[:-2]
        begin = monotonic_ns()
        self.compressor = zlib.compressobj(1)
        self.head = self.compressor.compress(self.prefix)+self.compressor.flush(zlib.Z_SYNC_FLUSH)
        self.cost = monotonic_ns()-begin
        super().__init__(None,headers={"X-Pair-Stream":"zlib-pair-1","X-Pair-Prefix":str(len(self.head))},
                         media_type="application/octet-stream")
        del self.headers["content-length"]

    @staticmethod
    def encode_frame(frame):
        return dict(metadata=frame.metadata.model_dump(mode="json"),capture=frame.captured_mono_ns,
                    payload=base64.b64encode(frame.payload).decode("ascii"))

    def finish(self):
        import hashlib
        first = self.first
        instance = self.instance
        scene, generation, robot_id, command = self.key
        second = instance.encoded_sensor_frame(robot_id, "camera.depth", after_sequence=first.metadata.sequence)
        if not (self.entered <= first.captured_mono_ns < second.captured_mono_ns
                and first.metadata.generation == second.metadata.generation == generation
                and first.metadata.sequence < second.metadata.sequence):
            raise ConflictError("Native depth pair changed generation or sequence")
        snapshot = instance.snapshot()
        robots = [robot for robot in snapshot.robots if robot.robot_id == robot_id]
        if (snapshot.instance_id != scene or snapshot.generation != generation or len(robots) != 1
                or not robots[0].in_hold or robots[0].generation != generation):
            raise ConflictError("Clearance requires a held robot in the same scene generation")
        geometry = snapshot.model_dump(mode="json", include={"instance_id","generation","coordinate_frame",
                                                             "observed_at","objects","regions"})
        body = dict(self.base_doc,frames=self.base_doc['frames']+[self.encode_frame(second)],
                    snapshot=geometry,base=robots[0].base_pose.model_dump(mode="json"),held=robots[0].in_hold)
        raw = JSONResponse(body).body
        if not raw.startswith(self.prefix):
            raise ValueError("Changed original first frame")
        begin = monotonic_ns()
        tail = self.compressor.compress(raw[len(self.prefix):])+self.compressor.flush()
        digest = hashlib.sha256(raw).digest()
        cost = self.cost + monotonic_ns()-begin
        return second, len(raw), tail, digest, cost

    async def __call__(self, scope, receive, send):
        import asyncio, os, json, struct, hashlib
        from pathlib import Path
        stamps = []
        async def piece(data, last=False):
            begin = monotonic_ns()
            await send(dict(type='http.response.body', body=data, more_body=not last))
            stamps.append((len(data),begin,monotonic_ns()))
        await send(dict(type='http.response.start',status=self.status_code,headers=self.raw_headers))
        await piece(self.head)
        second, length, tail, digest, cost = await asyncio.to_thread(self.finish)
        count = len(self.head) + len(tail)
        if not 0 < length <= 16777216 or not 0 < count <= 16777216:
            raise ValueError("Invalid streamed depth pair size")
        with self.owner.lock:
            if (self.owner.staged.get(self.key) is not self.item or self.item['ready'] or self.item['claimed']
                    or not self.item.get('observing') or self.key in self.owner.frames):
                raise ConflictError("Invalid depth observation state")
            self.owner.frames[self.key] = (self.first.captured_mono_ns, second.captured_mono_ns)
            self.item['ready'] = True
        served = monotonic_ns()
        footer = struct.pack('>4sIIIQQ32s',b'EP01',length,count,len(self.head),cost,served,digest)
        await piece(tail + footer, last=True)
        record = dict(command=self.key[-1],first_ns=self.first.captured_mono_ns,second_ns=second.captured_mono_ns,
                      entered_ns=self.entered,serve_ns=served,payload_bytes=count,footer_bytes=len(footer),
                      wire_bytes=count+len(footer),plain_sha=digest.hex(),segments=stamps,
                      wire_sha=hashlib.sha256(self.head+tail+footer).hexdigest())
        with Path(os.environ["EMBODIED_PAIR_TIMING"]).open("a") as f:
            f.write(json.dumps(record)+"\n")
