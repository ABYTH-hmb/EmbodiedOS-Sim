"""Candidate-only lossless transport. Keep the existing load observations, deadlines and controller."""
from pathlib import Path
import sys,runpy,hashlib
R=Path(__file__).resolve().parent.relative_to(Path.cwd());W=R.parent.parent;Q=W/'ce-validation';S=Path('scripts/bench')
sha=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()
def prepare():
 f=Q/'verify-entry-v112/joint/tool_load.py'
 assert sha(f)=='2cb27b075403c66c0f2120a842e7b894ef5842a2ddc95e0943b90e4ba1449f65'
 assert sha(S/'exp_d_state_wire.py')=='9a908b05c6afde23003f21fba245a302e22970e26ce0bfa239a2761bfad14fc1'
 assert sha(S/'stage_state_wire.py')=='eb8ae4085a7e630de8c23e02dd8f12deda9fc2d08b295067afd74295692d2e52'
 src=f.read_text()
 before='        response, raw = channel.request("GET", path, None, timings=timings)'
 after='''        response, wire = channel.request("GET", path, None, {
            "Accept-Encoding": "gzip", "X-Embodied-Load-State": "1"}, timings=timings)
        import zlib, hashlib
        if response.getheader("Content-Encoding") != "gzip":
            raise BackendUnavailable("Fresh load-state encoding missing")
        size = int(response.getheader("X-Load-Bytes") or "-1")
        if not 0 < size <= 4194304:
            raise BackendUnavailable("Fresh load-state length invalid")
        unpacker = zlib.decompressobj(31)
        raw = unpacker.decompress(wire, size + 1)
        digest = hashlib.sha256(raw).hexdigest()
        if (not unpacker.eof or unpacker.unused_data or unpacker.unconsumed_tail
                or len(raw) != size or digest != response.getheader("X-Load-SHA256")):
            raise BackendUnavailable("Invalid compressed load state")'''
 p='                             same_connection=current is not None and current is last_socket,'
 q='                             raw_bytes=len(raw), wire_bytes=len(wire), sha256=digest,\n'+p
 assert src.count(before)==src.count(p)==1
 out=src.replace(before,after).replace(p,q)
 assert out.replace(q,p).replace(after,before)==src
 compile(out,str(f),'exec')
 runpy.run_path(str(R/'test177b.py'))['test'](out)
 return out
if __name__=='__main__':
 a=prepare()
 print('verified candidate',hashlib.sha256(a.encode()).hexdigest()[:16])
