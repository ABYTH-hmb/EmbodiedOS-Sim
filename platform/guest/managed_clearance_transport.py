"""Send the prepared native motion before collecting the two frames, then commit by ID."""
from contextlib import contextmanager
from contextvars import ContextVar
from http.client import HTTPConnection, HTTPSConnection, HTTPException
import json
from time import monotonic_ns
from urllib.parse import urlencode, urlsplit

from semantic_robot_sdk_core.errors import BackendRequestError, BackendUnavailable, GenerationMismatch
from .managed_gate import SCOPE


CHANNEL = ContextVar("native_clearance_transport", default=None)


class ClearanceTransport:
    def __init__(self, backend, generation, command, body):
        endpoint = urlsplit(backend.endpoint)
        if endpoint.scheme not in ("http","https") or not endpoint.hostname:
            raise ValueError("Invalid native Runtime endpoint")
        conn = HTTPSConnection if endpoint.scheme == "https" else HTTPConnection
        self.connection = conn(endpoint.hostname, endpoint.port, timeout=backend.timeout_seconds)
        self.backend = backend
        self.prefix = endpoint.path.rstrip("/")
        self.command = command
        self.generation = generation
        self.body = json.dumps(body).encode("utf-8")
        self.prepared = False

    def request(self, method, path, data, extra_headers=None):
        try:
            self.connection.request(method, self.prefix+path, body=data,
                                    headers={"Content-Type":"application/json","Accept":"application/json",**(extra_headers or {})})
            response = self.connection.getresponse()
            raw = response.read()
        except (OSError, HTTPException) as problem:
            raise BackendUnavailable("Native clearance connection unavailable") from problem
        if not 200 <= response.status < 300:
            try:
                detail = json.loads(raw)["error"]
            except (ValueError, KeyError, TypeError):
                detail = {}
            message = detail.get("message","Native clearance request refused")
            if response.status == 409 and (detail.get("code")=="generation_mismatch" or "generation" in message.lower()):
                raise GenerationMismatch(message)
            raise BackendRequestError(f"Native clearance request refused ({response.status}): {message}")
        return response, raw

    def post(self, path, data, extra_headers=None):
        return self.request("POST",path,data,extra_headers)

    def motion_frame(self, path):
        if not self.prepared or self.connection.sock is None:
            raise BackendUnavailable("Motion upload not acknowledged on this connection")
        return self.request("GET",path,None,{"X-Clearance-Receipt":self.receipt})

    def upload(self, generation, command):
        if self.prepared or (generation,command) != (self.generation,self.command):
            raise ValueError("Clearance staging identity mismatch")
        self.upload_begin_ns = monotonic_ns()
        response, raw = self.post(self.backend._robot_path("clearance-stage"),self.body)
        self.upload_ack_ns = monotonic_ns()
        if response.status != 204 or raw:
            raise BackendUnavailable("Unexpected clearance upload acknowledgement")
        if response.will_close or self.connection.sock is None:
            raise BackendUnavailable("Native clearance transport did not remain connected")
        self.receipt = response.getheader("X-Clearance-Receipt")
        if not self.receipt:
            raise BackendUnavailable("Native clearance staging acknowledgement missing")
        self.prepared = True


    def prepare(self, generation, command):
        if not self.prepared or (generation,command) != (self.generation,self.command) or self.connection.sock is None:
            raise BackendUnavailable("Staged motion not ready for observation")
        query = urlencode(dict(generation=generation,command=command))
        return self.post(self.backend._robot_path("clearance-observe")+"?"+query,b"",{"X-Clearance-Receipt":self.receipt})

    def commit(self, decision):
        if not self.prepared or self.connection.sock is None or decision["reference"] != self.command:
            raise BackendUnavailable("Native clearance connection lost before commit")
        path = self.backend._robot_path("clearance-commit")+"?"+urlencode(dict(generation=self.generation,command=self.command))
        decision.update(commit_begin_ns=monotonic_ns(),staged_body_bytes=len(self.body))
        response, raw = self.post(path,b"",{"X-Clearance-Receipt":self.receipt})
        decision.update(commit_replied_ns=monotonic_ns())
        return json.loads(raw)


@contextmanager
def command_transport(backend, generation, command, body):
    if SCOPE.get()[0] != "MoveEndEffector":
        yield None
        return
    channel = ClearanceTransport(backend,generation,command,body)
    token = CHANNEL.set(channel)
    try:
        yield channel
    finally:
        CHANNEL.reset(token)
        channel.connection.close()
