
import io, asyncio, tempfile, os, json, hashlib, zlib, threading, http.client, base64
from types import SimpleNamespace as NS
from pathlib import Path
from time import monotonic_ns, thread_time_ns, sleep
from fastapi.responses import JSONResponse
class ConflictError(Exception):pass
class BackendUnavailable(Exception):pass
HTTPException=http.client.HTTPException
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


def unpack_observation(response, wire):
    import hashlib, zlib
    begin = monotonic_ns()
    h = response.headers
    limit = 16 * 1024 * 1024
    if h.get("X-Pair-Stream") == "zlib-pair-1":
        import struct
        if len(wire) <= 64 or len(wire) > limit+64 or not response.chunked or h.get("Content-Length") is not None:
            raise ValueError("Invalid streamed pair length")
        magic,size,packed,prefix,encode_ns,served,digest = struct.unpack(">4sIIIQQ32s",wire[-64:])
        if not (magic==b"EP01" and 0<size<=limit and 0<prefix<packed==len(wire)-64
                and int(h["X-Pair-Prefix"])==prefix and encode_ns>0 and served>0):
            raise ValueError("Invalid streamed pair footer")
        decoder = zlib.decompressobj()
        plain = decoder.decompress(wire[:-64],size+1)
        if (not decoder.eof or decoder.unused_data or decoder.unconsumed_tail
                or len(plain)!=size or hashlib.sha256(plain).digest()!=digest):
            raise ValueError("Invalid streamed observation content")
        return plain,dict(wire_bytes=len(wire),raw_bytes=size,digest=digest.hex(),
                          wire_sha=hashlib.sha256(wire).hexdigest(),served_ns=served,prefix_bytes=prefix,
                          encode_ns=encode_ns,decode_ns=monotonic_ns()-begin,protocol="zlib-pair-1")
    size = int(h["X-Pair-Size"])
    if not (h["Content-Encoding"] == "deflate" and 0 < size <= limit
            and 0 < len(wire) == int(h["Content-Length"]) <= limit):
        raise ValueError("Invalid paired observation framing")
    decoder = zlib.decompressobj()
    plain = decoder.decompress(wire, size + 1)
    if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or len(plain) != size:
        raise ValueError("Incomplete or excess observation data")
    digest = hashlib.sha256(plain).hexdigest()
    if digest != h["X-Pair-Digest"]:
        raise ValueError("Observation digest mismatch")
    return plain, dict(wire_bytes=len(wire), raw_bytes=len(plain), digest=digest,
                       encode_ns=int(h["X-Pair-Encode-Ns"]), decode_ns=monotonic_ns()-begin)


class StreamPair(JSONResponse):
    """Stream a prefix containing the first live depth frame, then the rest.

    The producer, sampling rate, snapshot and two-frame commit test stay intact.
    An interrupted response never substitutes a partial pair for the full one.
    """
    def __init__(self, owner, instance, robot_id, generation, command, key, item):
        import zlib
        entered = monotonic_ns()
        if not command or len(command) > 192 or generation != instance.record.generation:
            raise ConflictError("Invalid clearance identity")
        first = instance.encoded_sensor_frame(robot_id, "camera.depth")
        while first.captured_mono_ns < entered:
            if monotonic_ns() - entered >= 1_500_000_000:
                raise ConflictError("No post-hold native depth publication")
            first = instance.encoded_sensor_frame(robot_id, "camera.depth", after_sequence=first.metadata.sequence)
        if first.metadata.generation != generation:
            raise ConflictError("Native depth generation changed")
        self.owner, self.key, self.item = owner, key, item
        self.instance, self.first = instance, first
        self.entered = entered
        self.base_doc = dict(scene=key[0],generation=generation,command=command,robot=robot_id,
                             entered=entered,frames=[self.encode_frame(first)])
        partial = JSONResponse(self.base_doc).body
        if not partial.endswith(b']}'):
            raise ValueError("Unexpected initial JSON framing")
        self.prefix = partial[:-2]
        begin = monotonic_ns()
        self.compressor = zlib.compressobj(1)
        self.head = self.compressor.compress(self.prefix)+self.compressor.flush(zlib.Z_SYNC_FLUSH)
        self.cost = monotonic_ns()-begin
        super().__init__(None,headers={"X-Pair-Stream":"zlib-pair-1","X-Pair-Prefix":str(len(self.head))},
                         media_type="application/octet-stream")
        del self.headers["content-length"]

    @staticmethod
    def encode_frame(frame):
        return dict(metadata=frame.metadata.model_dump(mode="json"),capture=frame.captured_mono_ns,
                    payload=base64.b64encode(frame.payload).decode("ascii"))

    def finish(self):
        import hashlib
        first = self.first
        instance = self.instance
        scene, generation, robot_id, command = self.key
        second = instance.encoded_sensor_frame(robot_id, "camera.depth", after_sequence=first.metadata.sequence)
        if not (self.entered <= first.captured_mono_ns < second.captured_mono_ns
                and first.metadata.generation == second.metadata.generation == generation
                and first.metadata.sequence < second.metadata.sequence):
            raise ConflictError("Native depth pair changed generation or sequence")
        snapshot = instance.snapshot()
        robots = [robot for robot in snapshot.robots if robot.robot_id == robot_id]
        if (snapshot.instance_id != scene or snapshot.generation != generation or len(robots) != 1
                or not robots[0].in_hold or robots[0].generation != generation):
            raise ConflictError("Clearance requires a held robot in the same scene generation")
        geometry = snapshot.model_dump(mode="json", include={"instance_id","generation","coordinate_frame",
                                                             "observed_at","objects","regions"})
        body = dict(self.base_doc,frames=self.base_doc['frames']+[self.encode_frame(second)],
                    snapshot=geometry,base=robots[0].base_pose.model_dump(mode="json"),held=robots[0].in_hold)
        raw = JSONResponse(body).body
        if not raw.startswith(self.prefix):
            raise ValueError("Changed original first frame")
        begin = monotonic_ns()
        tail = self.compressor.compress(raw[len(self.prefix):])+self.compressor.flush()
        digest = hashlib.sha256(raw).digest()
        cost = self.cost + monotonic_ns()-begin
        return second, len(raw), tail, digest, cost

    async def __call__(self, scope, receive, send):
        import asyncio, os, json, struct, hashlib
        from pathlib import Path
        stamps = []
        async def piece(data, last=False):
            begin = monotonic_ns()
            await send(dict(type='http.response.body', body=data, more_body=not last))
            stamps.append((len(data),begin,monotonic_ns()))
        await send(dict(type='http.response.start',status=self.status_code,headers=self.raw_headers))
        await piece(self.head)
        second, length, tail, digest, cost = await asyncio.to_thread(self.finish)
        count = len(self.head) + len(tail)
        if not 0 < length <= 16777216 or not 0 < count <= 16777216:
            raise ValueError("Invalid streamed depth pair size")
        with self.owner.lock:
            if (self.owner.staged.get(self.key) is not self.item or self.item['ready'] or self.item['claimed']
                    or not self.item.get('observing') or self.key in self.owner.frames):
                raise ConflictError("Invalid depth observation state")
            self.owner.frames[self.key] = (self.first.captured_mono_ns, second.captured_mono_ns)
            self.item['ready'] = True
        served = monotonic_ns()
        footer = struct.pack('>4sIIIQQ32s',b'EP01',length,count,len(self.head),cost,served,digest)
        await piece(tail + footer, last=True)
        record = dict(command=self.key[-1],first_ns=self.first.captured_mono_ns,second_ns=second.captured_mono_ns,
                      entered_ns=self.entered,serve_ns=served,payload_bytes=count,footer_bytes=len(footer),
                      wire_bytes=count+len(footer),plain_sha=digest.hex(),segments=stamps,
                      wire_sha=hashlib.sha256(self.head+tail+footer).hexdigest())
        with Path(os.environ["EMBODIED_PAIR_TIMING"]).open("a") as f:
            f.write(json.dumps(record)+"\n")

class Meta(NS):
    def model_dump(self,**kw):
        return vars(self)
class Snapshot:
    generation=7
    instance_id='scene'
    robots=[NS(robot_id='robot',generation=7,in_hold=True,base_pose=Meta(x=1,y=2))]
    def model_dump(self,**kw):
        return dict(generation=7,instance_id='scene',coordinate_frame='m',objects=[],regions=[])
class Camera:
    record=NS(generation=7)
    def __init__(self,wrong):
        self.frames=[]
        self.wrong=wrong
    def encoded_sensor_frame(self,robot,sensor,after_sequence=0):
        if after_sequence:sleep(.05)
        f=NS(metadata=Meta(sequence=1 if self.wrong else after_sequence+1,generation=7,sensor_id=sensor),
             captured_mono_ns=monotonic_ns(),payload=os.urandom(7100))
        self.frames.append(f)
        return f
    def snapshot(self):return Snapshot()
class FakeSocket:
    def __init__(self,blob):self.blob=blob
    def makefile(self,*args):return io.BytesIO(self.blob)
class Conn:
    def __init__(self,blob):self.blob=blob
    def request(self,*args,**kwargs):pass
    def getresponse(self):
        result=http.client.HTTPResponse(FakeSocket(self.blob))
        result.begin()
        return result
async def check(wrong):
    key=('scene',7,'robot','action')
    item=dict(ready=False,claimed=False,observing=True)
    owner=NS(lock=threading.Lock(),staged={key:item},frames={})
    camera=Camera(wrong)
    res=StreamPair(owner,camera,'robot',7,'action',key,item)
    events=[]
    async def send(m):
        events.append(m)
        if len(events)<=2: assert not item['ready'] and key not in owner.frames
    try:await res({},None,send)
    except ConflictError:
        assert wrong and not item['ready'] and key not in owner.frames
        return
    assert not wrong and item['ready'] and len(events)==3 and events[1]['more_body'] and not events[2]['more_body']
    header=b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n'
    for k,v in events[0]['headers']:
        assert k!=b'content-length'
        header+=k+b': '+v+b'\r\n'
    blob=header+b'\r\n'
    for event in events[1:]:
        body=event['body']
        blob+=('%x\r\n'%len(body)).encode()+body+b'\r\n'
    blob+=b'0\r\n\r\n'
    obj=NS(connection=Conn(blob),prefix='',pair_wire={})
    resp,wire=request(obj,'POST','/test',b'',timings=obj.pair_wire)
    plain,c=unpack_observation(resp,wire)
    e=json.loads(Path(os.environ['EMBODIED_PAIR_TIMING']).read_text())
    assert c['wire_sha']==e['wire_sha'] and c['served_ns']==e['serve_ns']
    assert c['prefix_bytes']==obj.pair_wire['prefix_bytes']
    assert e['segments'][0][-1] < e['second_ns']
    raw=json.loads(plain)
    assert 'snapshot' in raw and raw['held']
    assert [base64.b64decode(k['payload'])for k in raw['frames']]==[x.payload for x in camera.frames]
    for bad in [wire[:-1],wire[:-64]+b'BAD!'+wire[-60:],wire[:-1]+bytes([wire[-1]^3]),wire[:128]+b'z'+wire[129:]]:
        try:unpack_observation(resp,bad)
        except (ValueError,zlib.error):pass
        else:raise AssertionError("damaged pair accepted")
    print('pair codec, two frames, original bytes, authority, corruption, incomplete payload verified',len(wire))
with tempfile.TemporaryDirectory()as td:
    os.environ["EMBODIED_PAIR_TIMING"]=str(Path(td)/'test.jsonl')
    asyncio.run(check(True))
    asyncio.run(check(False))
