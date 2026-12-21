"""Send the prepared native motion before collecting the two frames, then commit by ID."""
from contextlib import contextmanager
from contextvars import ContextVar
from http.client import HTTPConnection, HTTPSConnection, HTTPException
from hashlib import sha256
from .managed_gate import FrameRejected
import json
from time import monotonic_ns, thread_time_ns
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

    def request(self, method, path, data, extra_headers=None, *, timings=None):
        try:
            probe = timings is not None and "chunks" in timings
            if probe:
                self.connection.connect()
                timings["connected_ns"] = monotonic_ns()
            self.connection.request(method, self.prefix+path, body=data,
                                    headers={"Content-Type":"application/json","Accept":"application/json",**(extra_headers or {})})
            if timings is not None: timings["sent_ns"] = monotonic_ns()
            if timings is not None and (timings is getattr(self,"route_wire",None) or timings is getattr(self,"pair_wire",None)): timings["sent_cpu_ns"] = thread_time_ns()
            response = self.connection.getresponse()
            if timings is not None: timings["headers_ns"] = monotonic_ns()
            if timings is not None and (timings is getattr(self,"route_wire",None) or timings is getattr(self,"pair_wire",None)): timings["headers_cpu_ns"] = thread_time_ns()
            if (timings is not None and timings is getattr(self,"pair_wire",None)
                    and response.status == 200 and response.getheader("X-Pair-Stream") == "zlib-pair-1"):
                if not response.chunked or response.getheader("Content-Length") is not None:
                    raise BackendUnavailable("Unexpected pair stream framing")
                prefix = int(response.getheader("X-Pair-Prefix"))
                if not 0 < prefix <= 16777216:
                    raise BackendUnavailable("Invalid depth prefix length")
                parts = []
                total = 0
                while True:
                    block = response.read1(min(65536,16777216 + 65 - total))
                    if not block:
                        break
                    total += len(block)
                    if total > 16777216 + 64:
                        raise BackendUnavailable("Oversized pair stream")
                    if total >= prefix and "prefix_ns" not in timings:
                        timings["prefix_ns"] = monotonic_ns()
                    parts.append(block)
                if not response.isclosed() or total <= prefix + 64:
                    raise BackendUnavailable("Incomplete pair stream")
                raw = b"".join(parts)
                timings["prefix_bytes"] = prefix
                timings["parts"] = len(parts)
            elif probe and response.status == 200 and not response.chunked and response.length is not None:
                from http.client import IncompleteRead
                wanted = timings["content_length"] = response.length
                parts = []
                remaining = wanted
                while remaining:
                    block = response.read1(remaining)
                    timings["chunks"].append((monotonic_ns(), len(block)))
                    if not block:
                        raise IncompleteRead(b"".join(parts),remaining)
                    remaining -= len(block)
                    parts.append(block)
                raw = b"".join(parts)
                if not response.isclosed():
                    response.close()
            else:
                raw = response.read()
            if timings is not None: timings["body_ns"] = monotonic_ns()
            if timings is not None and (timings is getattr(self,"route_wire",None) or timings is getattr(self,"pair_wire",None)): timings["body_cpu_ns"] = thread_time_ns()
        except (OSError, HTTPException) as problem:
            raise BackendUnavailable("Native clearance connection unavailable") from problem
        if not 200 <= response.status < 300:
            try:
                detail = json.loads(raw)["error"]
            except (ValueError, KeyError, TypeError):
                detail = {}
            if (response.status==409 and detail.get("code")=="expired_before_submit"
                    and method=="POST" and path.partition("?")[0]==self.backend._robot_path("clearance-commit")
                    and self.prepared):
                return response,raw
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
        if SCOPE.get()[0] == "FollowRoute":
            import threading, time
            stamp = self.route_wire = dict(tid=threading.get_native_id(),
                begin_ns=monotonic_ns(), cpu0_ns=time.thread_time_ns())
            try:
                return self.request("GET",path,None,{"X-Clearance-Receipt":self.receipt},timings=stamp)
            finally:
                stamp.update(cpu1_ns=time.thread_time_ns(),end_ns=monotonic_ns(),
                             end_tid=threading.get_native_id())
        if SCOPE.get()[0] not in ("CloseUntilContact", "Release", "MoveEndEffector"):
            return self.request("GET",path,None,{"X-Clearance-Receipt":self.receipt})
        import os, threading, time
        first = os.getpriority(os.PRIO_PROCESS,0)
        part = self.close_wire = dict(tid=threading.get_native_id(), before=first,
                                      begin_ns=monotonic_ns(),cpu0_ns=time.thread_time_ns())
        changed = False
        try:
            if first == 0:
                try:
                    os.setpriority(os.PRIO_PROCESS,0,-5)
                    changed = True
                except OSError as e:
                    part["priority_error"] = e.errno
            part["during"] = os.getpriority(os.PRIO_PROCESS,0)
            part["start_ns"] = monotonic_ns()
            return self.request("GET",path,None,{"X-Clearance-Receipt":self.receipt},timings=part)
        finally:
            if changed:
                os.setpriority(os.PRIO_PROCESS,0,first)
            part.update(after=os.getpriority(os.PRIO_PROCESS,0),end_tid=threading.get_native_id(),
                        end_ns=monotonic_ns(),cpu1_ns=time.thread_time_ns())
            if part["after"] != first or part["tid"] != part["end_tid"]:
                raise BackendUnavailable("Depth receiver scheduling restore failed")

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
        import threading
        stamp = self.pair_wire = dict(tid=threading.get_native_id(),begin_ns=monotonic_ns(),cpu0_ns=thread_time_ns())
        try:
            stamp["start_ns"] = monotonic_ns()
            return self.request("POST",self.backend._robot_path("clearance-observe")+"?"+query,
                                b"",{"X-Clearance-Receipt":self.receipt,"Accept-Encoding":"deflate"},timings=stamp)
        finally:
            stamp.update(end_tid=threading.get_native_id(),end_ns=monotonic_ns(),cpu1_ns=thread_time_ns())

    def commit(self, decision):
        if not self.prepared or self.connection.sock is None or decision["reference"] != self.command:
            raise BackendUnavailable("Native clearance connection lost before commit")
        path = self.backend._robot_path("clearance-commit")+"?"+urlencode(dict(generation=self.generation,command=self.command))
        decision.update(commit_begin_ns=monotonic_ns(),staged_body_bytes=len(self.body))
        response, raw = self.post(path,b"",{"X-Clearance-Receipt":self.receipt})
        decision.update(commit_replied_ns=monotonic_ns())
        if response.status==409:
            # A timeout, a different 409 or an unmatched proof remains unconfirmed.
            proof=json.loads(raw)["error"].get("proof",{})
            stamps=proof.get("capture_ns",[])
            checked=proof.get("checked_ns")
            valid=(isinstance(checked,int) and proof.get("reason")=="expired_before_submit"
                   and proof.get("submitted") is False and proof.get("accepted") is False
                   and proof.get("robot")==decision["robot"]==self.backend.robot_id
                   and proof.get("scene")==decision["scene"]==self.backend._scene_instance_id
                   and proof.get("generation")==decision["generation"]==self.generation
                   and proof.get("command")==self.command==decision["reference"]
                   and proof.get("receipt_sha256")==sha256(self.receipt.encode()).hexdigest()
                   and decision["host_capture_ns"] in stamps and len(stamps) in (1,2)
                   and all(type(t) is int and 0<t<=checked for t in stamps)
                   and any(checked-t>1_500_000_000 for t in stamps))
            if not valid:
                raise BackendUnavailable("No matching host pre-dispatch proof")
            decision.update(guest_allowed=decision["allowed"],allowed=False,runtime_ack=False,
                            runtime_rejected=True,submitted=False,host_checked_ns=checked,
                            rejection="expired_before_submit",hold_begin_ns=monotonic_ns())
            self.backend.hold(self.backend.robot_id)
            status=self.backend.state(self.backend.robot_id)
            confirmed=bool(status.in_hold and status.generation==self.generation and status.robot_id==self.backend.robot_id)
            decision.update(hold_confirmed=confirmed,hold_end_ns=monotonic_ns())
            if not confirmed:
                raise BackendUnavailable("Hold not confirmed after host refusal")
            raise FrameRejected("Host rejected expired observation before physical submission")
        return json.loads(raw)


@contextmanager
def command_transport(backend, generation, command, body):
    if SCOPE.get()[0] not in ("MoveEndEffector", "FollowRoute", "LiftHeldObject", "SetOpening", "CloseUntilContact", "Release"):
        yield None
        return
    channel = ClearanceTransport(backend,generation,command,body)
    token = CHANNEL.set(channel)
    try:
        yield channel
    finally:
        CHANNEL.reset(token)
        channel.connection.close()
