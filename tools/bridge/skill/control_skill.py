"""Semantic Robot Skill forwarding approved parameters to the StarryOS bridge."""

import asyncio
import json
from typing import Literal, Optional
import urllib.request

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from semantic_robot_skill_sdk import SkillCancelled
from control_contract import MOTION_TIMEOUT_SECONDS, validate_control


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["move_base", "turn_base", "left_joint", "left_gripper", "center_green", "hold"] = Field(
        description="Execute one action. move_base: signed mm. turn_base: signed relative mrad. "
                    "left_joint: absolute mrad within R1 Pro travel. left_gripper: absolute mm within R1 Pro travel. "
                    "center_green and hold take no value.")
    value: Optional[StrictInt] = Field(default=None, description="Integer in the action's stated units.")
    backend: Literal["starry", "linux"] = Field(
        default="starry",
        description="Decision backend. Keep starry for normal use; linux is only for controlled A/B experiments.")

    @model_validator(mode="after")
    def check_action(self):
        validate_control(self.model_dump(include={"action", "value"}, exclude_none=True))
        return self


class State(BaseModel):
    pass


class Result(BaseModel):
    guest_task_id: str
    guest_sequence: int
    action: str
    value: Optional[int]
    observed: dict
    command_ids: list[str]
    decision_backend: Literal["starry", "linux"]


def call(operation, execution_id, arguments, timeout):
    req = urllib.request.Request("http://127.0.0.1:18464/control/" + operation,
                                 data=json.dumps({"execution_id": execution_id, **arguments}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout) as response:
        return json.load(response)


async def run(ctx):
    try:
        ctx.check_cancelled()
        arguments = ctx.input(Input).model_dump(exclude_none=True)
        ctx.report("stage.running", summary="已将结构化动作发送给 StarryOS",
                   stage="starry_control", stage_status="running")
        try:
            result = await asyncio.to_thread(call, "run", ctx.execution_id, {"input": arguments},
                                             MOTION_TIMEOUT_SECONDS + 15)
        finally:
            ctx.check_cancelled()
        if result.get("error"):
            ctx.fail("STARRY_CONTROL_FAILED", result["error"])
            return
        outcome = Result.model_validate(result)
        ctx.report("stage.completed", summary="StarryOS 已返回决策，仿真实际状态已核对",
                   stage="starry_control", stage_status="completed")
        ctx.complete(outcome)
    except SkillCancelled:
        # The stop RPC owns finalization. Keep the run RPC pending until Pilot
        # reaps the worker so the two RPCs do not share a notification barrier.
        await asyncio.Future()


async def on_stop(ctx, request):
    try:
        held = (await asyncio.to_thread(call, "stop", ctx.execution_id, {}, 9))["held"]
    except (OSError, ValueError, KeyError):
        held = False
    return ctx.stop_outcome(safe=held, summary="仿真已保持" if held else "未确认仿真保持",
                            physical_state="holding" if held else "unknown",
                            requires_intervention=not held, evidence_refs=[])
