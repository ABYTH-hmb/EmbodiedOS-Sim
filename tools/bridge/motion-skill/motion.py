"""Pilot adapter for the local R1 Pro simulation motion verification."""

import asyncio
import json
import urllib.request

from pydantic import BaseModel, Field


class Input(BaseModel):
    ticket: str = Field(pattern=r"^[0-9a-f]{32}$")


class State(BaseModel):
    pass


class Result(BaseModel):
    task_id: str
    sequence: int
    status: str
    base_commands: int
    axis_commands: int


def call(operation, ticket, timeout):
    request = urllib.request.Request("http://127.0.0.1:18464/{}/{}".format(operation, ticket), data=b"")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


async def run(ctx):
    ctx.check_cancelled()
    outcome = await asyncio.to_thread(call, "probe", ctx.input(Input).ticket, 70)
    ctx.check_cancelled()
    ctx.complete(Result.model_validate(outcome))


async def on_stop(ctx, request):
    try:
        held = bool((await asyncio.to_thread(call, "cancel", ctx.input(Input).ticket, 8))["held"])
    except (OSError, ValueError, KeyError):
        held = False
    return ctx.stop_outcome(safe=held, summary="模拟场景已保持" if held else "未确认模拟场景保持",
                            physical_state="holding" if held else "unknown",
                            requires_intervention=not held, evidence_refs=[])
