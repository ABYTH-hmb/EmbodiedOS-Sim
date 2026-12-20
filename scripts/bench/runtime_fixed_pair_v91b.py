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
