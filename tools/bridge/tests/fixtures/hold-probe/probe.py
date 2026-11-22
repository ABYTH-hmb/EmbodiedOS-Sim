"""Semantic Pilot worker for the local Starry hold probe."""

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


def receipt(ticket):
    request = urllib.request.Request("http://127.0.0.1:18464/probe/" + ticket, data=b"")
    with urllib.request.urlopen(request, timeout=5) as response:
        return Result.model_validate(json.load(response))


async def run(ctx):
    ctx.check_cancelled()
    outcome = await asyncio.to_thread(receipt, ctx.input(Input).ticket)
    ctx.check_cancelled()
    if outcome.status != "holding":
        raise RuntimeError("Starry did not acknowledge hold")
    ctx.complete(outcome)


async def on_stop(ctx, request):
    return ctx.stop_outcome(safe=True, summary="只读诊断已停止",
                            physical_state="unchanged", requires_intervention=False,
                            evidence_refs=[])
