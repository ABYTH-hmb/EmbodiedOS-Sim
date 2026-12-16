"""Stage an immutable command without executing it. Accept its one-use commit on the same connection."""
import json
import os
from pathlib import Path
from secrets import compare_digest, token_urlsafe
from time import monotonic_ns

from fastapi.responses import Response
from plugin_mujoco.errors import ConflictError
from .runtime_clearance_pair import ClearancePairs


class StagedClearancePairs(ClearancePairs):
    def __init__(self):
        super().__init__()
        self.staged = {}

    def store(self, instance, robot, payload, peer):
        key = (instance.record.instance_id,payload.scene_generation,robot,payload.command_id)
        item = dict(payload=payload.model_copy(deep=True),peer=peer,token=token_urlsafe(24),claimed=False,ready=False)
        with self.lock:
            if key in self.staged:
                raise ConflictError("Duplicate clearance preparation")
            self.staged[key] = item
        return item

    def stage(self, instance, robot, payload, peer):
        item = self.store(instance,robot,payload,peer)
        return Response(status_code=204, headers={"X-Clearance-Receipt": item["token"]})

    def observe(self, instance, robot, generation, command, peer, receipt):
        key = (instance.record.instance_id,generation,robot,command)
        with self.lock:
            item = self.staged.get(key)
            if (not item or item["peer"] != peer or item["ready"] or item["claimed"] or item.get("observing")
                    or not receipt or not compare_digest(item["token"],receipt)):
                raise ConflictError("Invalid staged clearance observation")
            item["observing"] = True
        response = self.capture(instance,robot,generation,command)
        with self.lock:
            item["ready"] = True
        return response

    def bind_single_observation(self, key, peer, receipt):
        with self.lock:
            item = self.staged.get(key)
            if item is None:
                if receipt:
                    raise ConflictError("No staged motion matches this observation")
                return None
            if (not receipt or not compare_digest(item["token"],receipt) or item["peer"] != peer
                    or item["claimed"] or item["ready"] or item.get("observing")):
                raise ConflictError("Invalid staged single-frame observation")
            item["observing"] = True
            return item

    def prepare(self, instance, robot, payload, peer):
        item = self.store(instance,robot,payload,peer)
        response = self.capture(instance,robot,payload.scene_generation,payload.command_id)
        with self.lock:
            item["ready"] = True
        response.headers["X-Clearance-Receipt"] = item["token"]
        return response

    def check_command(self, instance, robot, payload, claimed):
        key = (instance.record.instance_id,payload.scene_generation,robot,payload.command_id)
        with self.lock:
            staged = self.staged.get(key)
            if staged is not None and not (claimed and staged["claimed"] and staged["payload"] is payload):
                raise ConflictError("Staged motion requires its one-use clearance commit")
        self.check_dispatch(instance,robot,payload)

    def commit(self, instance, robot, generation, command, peer, receipt, submit):
        key = (instance.record.instance_id,generation,robot,command)
        arrival = monotonic_ns()
        with self.lock:
            item = self.staged.get(key)
            if (not item or not item["ready"] or item["claimed"] or item["peer"] != peer or
                    not receipt or not compare_digest(item["token"],receipt)):
                raise ConflictError("Unrecognized or expired clearance commit")
            item["claimed"] = True
            stamps = self.frames[key]
            payload = item["payload"]
        record = dict(scene=key[0],generation=generation,robot=robot,command=command,reused_tcp=True,
                      capture_ns=list(stamps),arrival_ns=arrival,accepted=False)
        try:
            result = submit(instance,robot,payload,True)
            record["accepted"] = True
            return result
        finally:
            path = os.environ.get("EMBODIED_MOTION_RECEIPTS")
            if path:
                try:
                    with Path(path).with_name("clearance-commit-receipts.jsonl").open("a") as log:
                        log.write(json.dumps(record)+"\n")
                except OSError:
                    pass
