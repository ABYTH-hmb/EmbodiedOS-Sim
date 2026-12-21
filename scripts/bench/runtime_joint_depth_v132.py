"""Pace staged joint depth response bodies only. Preserve the original PNG and response length."""
import asyncio
import hashlib
import json
import os
from time import monotonic_ns
from fastapi.responses import Response

class JointFrameResponse(Response):
    def __init__(self, command, sequence, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.command = command
        self.sequence = sequence

    async def __call__(self, scope, receive, send):
        payload = self.body
        pieces = []
        await send({"type": "http.response.start","status": self.status_code,"headers": self.raw_headers})
        for off in range(0,len(payload),4096):
            if off:
                await asyncio.sleep(0.004)
            chunk = payload[off:off+4096]
            started = monotonic_ns()
            await send({"type":"http.response.body","body":chunk,"more_body":off+len(chunk)<len(payload)})
            pieces.append((off,len(chunk),started,monotonic_ns()))
        if not pieces:
            await send({"type":"http.response.body","body":b"","more_body":False})
        if self.background is not None:
            await self.background()
        log = os.environ.get("EMBODIED_JOINT_FRAME_TIMING")
        if log:
            data=dict(command=self.command,sequence=self.sequence,size=len(payload),
                      sha256=hashlib.sha256(payload).hexdigest(),pieces=pieces)
            with open(log,"a",encoding="utf-8") as stream:
                stream.write(json.dumps(data,separators=(",",":"))+"\n")
