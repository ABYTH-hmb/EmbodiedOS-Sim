"""Relay approved Pilot skill transitions to the StarryOS command session."""

import hashlib
import json
import re

from verify import ROBOT, require

PHASES = {"begin": 1, "dispatch": 2, "feedback": 3, "finish": 4}
OUTCOMES = {"": 0, "succeeded": 1, "failed": 2, "stopped": 3, "interrupted": 4}


def references(intent):
    target = intent.get("target")
    target = target if isinstance(target, dict) else {}
    subject = (intent.get("object_ref") or intent.get("carried_object_ref")
               or target.get("object_ref") or intent.get("target_object_ref"))
    destination = (intent.get("placement_target_ref") or intent.get("target_ref")
                   or target.get("target_ref") or target.get("slot_ref") or intent.get("destination_ref"))
    return subject or "-", destination or "-"


def label(value):
    if isinstance(value, str) and re.fullmatch(r"[-a-zA-Z0-9_.:/@]{1,80}", value):
        return value
    return "ref-" + hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class Mission:
    def __init__(self, execution, scene, output):
        self.execution = execution
        self.scene_id, self.generation = scene.scene_id, scene.generation
        self.task = "starry-" + hashlib.sha256(execution["id"].encode()).hexdigest()[:20]
        self.path = output / ("mission-" + execution["id"] + ".jsonl")
        self.tokens = {}
        self.append({"type": "intent", "task_id": self.task, "scene_id": self.scene_id,
                     "scene_generation": self.generation, "execution_id": execution["id"],
                     "run_id": execution.get("run_id"), "project_id": execution["project_id"],
                     "skill_name": execution["skill_name"], "skill_version": execution["skill_version"],
                     "input": execution["input"]})

    def append(self, row):
        with self.path.open("a") as file:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")

    def relay(self, bridge, conn, step):
        phase, key = step["phase"], step.get("action_key", "")
        token = self.tokens.setdefault(key, len(self.tokens) + 1) if key else 0
        subject, destination = references(self.execution["input"])
        fields = {"subject": label(subject), "destination": label(destination),
                  "operation": label(step.get("operation") or self.execution["skill_name"]),
                  "digest": step["digest"]}
        values = [PHASES[phase], token, OUTCOMES[step.get("outcome", "")],
                  step.get("observations", 0), int(step.get("physical", False))]
        previous_task, previous_evidence = bridge.task, bridge.evidence
        evidence = {"exchanges": []}
        bridge.task, bridge.evidence = self.task, evidence
        try:
            reply = bridge.exchange(conn, bridge.next("mission", values, fields=fields))
            require(reply.get("digest") == fields["digest"] and reply.get("next") == values[:2],
                    "StarryOS decision does not match the approved step")
        except (OSError, EOFError, ValueError, RuntimeError) as error:
            self.append({"type": "error", "step": step, "error": str(error)})
            raise
        finally:
            bridge.task, bridge.evidence = previous_task, previous_evidence
        self.append({"type": "decision", "step": step, **evidence["exchanges"][0]})
        return {"status": reply["status"], "task_id": self.task, "sequence": reply["sequence"]}


def authorized_step(scene, data):
    identity = data.get("execution_id", "")
    if not isinstance(identity, str) or not re.fullmatch(r"rex-[a-f0-9-]{36}", identity):
        raise ValueError("invalid Semantic execution identity")
    phase, digest = data.get("phase"), data.get("digest")
    if (not isinstance(phase, str) or phase not in PHASES or not isinstance(digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)):
        raise ValueError("invalid mission phase or payload digest")
    outcome = data.get("outcome", "")
    if not isinstance(outcome, str) or outcome not in OUTCOMES:
        raise ValueError("invalid mission feedback status")
    if phase in ("dispatch", "feedback") and (not isinstance(data.get("action_key"), str)
                                                or not data["action_key"]):
        raise ValueError("missing Pilot action key")
    if type(data.get("physical", False)) is not bool:
        raise ValueError("invalid physical action flag")
    observations = data.get("observations", 0)
    if type(observations) is not int or not 0 <= observations <= 1000000:
        raise ValueError("invalid mission observation count")
    execution = scene.api("/robot-executions/" + identity)["execution"]
    if ((execution["id"], execution["robot_id"], execution.get("project_id"),
         execution["skill_name"], execution["skill_version"])
            != (identity, ROBOT, data.get("project_id"), data.get("skill_name"), data.get("skill_version"))
            or not execution.get("project_id")):
        raise ValueError("the Pilot step does not match the approved simulation execution")
    states = ("queued", "running", "accepted")
    if phase in ("feedback", "finish"):
        states += ("stopping", "interrupted")
    if execution["status"] not in states:
        raise ValueError("the simulation execution is no longer active")
    return execution
