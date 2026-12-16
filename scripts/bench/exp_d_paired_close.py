"""Qualify simultaneous delivery of two already staged clearance commands in a private runtime."""
import json
import os
from pathlib import Path
from threading import Condition
from time import monotonic_ns

from plugin_mujoco.errors import ConflictError


class PairedClose:
    def __init__(self, clearance):
        self.clearance = clearance
        self.changed = Condition()
        self.pending = {}
        self.logged = set()

    def _key(self, instance, robot, payload):
        prefix, sep, side = payload.command_id.rpartition(":tool:")
        if not prefix or not sep or side not in ("0", "1") or not payload.target.get("close_until_contact"):
            return None
        return (instance.record.instance_id, payload.scene_generation, robot, prefix)

    def accept(self, instance, robot, payload, arrival):
        key = self._key(instance, robot, payload)
        if key is None:
            return None
        name = payload.command_id
        keys = [key[:3] + (key[3]+":tool:"+side,) for side in ("0", "1")]
        # Wait without either the scene lock or the camera lock. A one-sided
        # recovery action has no staged peer and takes its original path.
        with self.changed:
            with self.clearance.lock:
                stage = [self.clearance.staged.get(k) for k in keys]
                if any(v is None for v in stage):
                    self.pending[key] = {"single":True}
                    return None
                if self.pending.get(key, {}).get("single"):
                    return None
                if any(not x["payload"].target.get("close_until_contact") for x in stage):
                    raise ConflictError("Mismatched paired gripper preparation")
                if len({x["payload"].target["gripper"] for x in stage}) != 2:
                    raise ConflictError("Duplicate gripper resource")
                stamps = self.clearance.frames.get(key[:3]+(name,), ())
                if len(stamps) != 1:
                    raise ConflictError("Expected one gated image per gripper")
                deadline = min(stamps)+1_500_000_000
            state = self.pending.setdefault(key, dict(requests={}, closed=False, ready=False))
            if state["closed"] or name in state["requests"]:
                raise ConflictError("Paired command already settled")
            state["requests"][name] = (payload, arrival)
            leader = len(state["requests"]) == 2
            if leader:
                state["ready"] = True
                self.changed.notify_all()
            else:
                while not state["ready"]:
                    remaining = deadline-monotonic_ns()
                    if remaining <= 0:
                        state["closed"] = True
                        self.clearance.check_command(instance,robot,payload,True)
                        raise ConflictError("Missing second close confirmation")
                    self.changed.wait(remaining/1e9)
                while not state["closed"]:
                    self.changed.wait()
        if leader:
            try:
                state["results"] = self._accept_both(instance, robot, state["requests"])
            finally:
                with self.changed:
                    state["closed"] = True
                    self.changed.notify_all()
        if "results" not in state:
            self.clearance.check_command(instance,robot,payload,True)
            raise ConflictError("Neither gripper was submitted")
        return state["results"][name]

    def _accept_both(self, instance, robot, requests):
        # Use the existing reentrant command lock. Nothing can enter the
        # physics loop before both independent admissions have succeeded.
        with instance._condition:
            if any((robot, name) in instance._commands for name in requests):
                raise ConflictError("Unexpected previously accepted gripper command")
            values = list(requests.values())
            for payload, _ in values:
                self.clearance.check_command(instance, robot, payload, True)
            results = {}
            try:
                for payload, _ in values:
                    self.clearance.check_command(instance, robot, payload, True)
                    results[payload.command_id] = instance.submit_command(robot, payload)
                for payload, _ in values:
                    self.clearance.check_command(instance, robot, payload, True)
            except BaseException:
                # Neither command was visible while this lock was held. Only
                # the two new entries can be removed, never an existing command.
                for name in requests:
                    instance._commands.pop((robot, name), None)
                    instance._command_fingerprints.pop((robot, name), None)
                raise
            return results

    def observe(self, instance, robot, command):
        key = self._key(instance, robot, command)
        if key is None:
            return
        with self.changed:
            state = self.pending.get(key)
            if not state or "results" not in state or key in self.logged:
                return
            with instance._condition:
                times = {name:instance._command_started_monotonic.get((robot, name)) for name in state["requests"]}
            if any(t is None for t in times.values()):
                return
            path = os.environ.get("EMBODIED_MOTION_RECEIPTS")
            if path:
                row = dict(scene=key[0], generation=key[1], robot=robot, invocation=key[3],
                           arrivals_ns={n:v[1] for n,v in state["requests"].items()}, started_sim_s=times)
                try:
                    with Path(path).with_name("paired-starts.jsonl").open("a") as out:
                        out.write(json.dumps(row)+"\n")
                    self.logged.add(key)
                except OSError:
                    pass
