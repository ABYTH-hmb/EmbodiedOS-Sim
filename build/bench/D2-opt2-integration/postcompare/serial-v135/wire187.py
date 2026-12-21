"""Exactly the same HTTP/1.0 response bytes, submitted to the socket in one write. No retries."""
from pathlib import Path
import time,json,sys,hashlib,io,ast,tempfile,http.server,types
S=Path("scripts/bench")
def code():
 p=S/'s4_buffer_host.py'
 assert hashlib.sha256(p.read_bytes()).hexdigest()=='dcf17560d934806adbb30a0349178326f0894f499be3d58e0ac0b408b9d0c241'
 src=p.read_text()
 old="""                self.end_headers()
                self.wfile.write(body)"""
 new="""                if self.request_version=="HTTP/0.9":
                    self.wfile.write(body)
                    return
                # Only the isolated BatchPlanning class is imported from this module.
                self._headers_buffer.append(b"\\r\\n")
                head=b"".join(self._headers_buffer)
                self._headers_buffer=[]
                begin=time.monotonic_ns()
                sent=False
                try:
                    self.wfile.write(head+body)
                    sent=True
                finally:
                    end=time.monotonic_ns()
                    if body in (b"go",b"wait",b"stop"):
                        with (owner.directory/"control-response.jsonl").open("a")as stream:
                            stream.write(json.dumps(dict(begin_ns=begin,end_ns=end,submitted=sent,
                                response=body.decode("ascii"),head_bytes=len(head),body_bytes=len(body)))+"\\n")"""
 assert src.count(old)==1
 updated=src.replace(old,new)
 assert updated.replace(new,old)==src
 compile(updated,'s4_planning_host_v187a.py','exec')
 return src,updated
def test():
 class Sink(io.BytesIO):
  def __init__(self):super().__init__();self.writes=0
  def write(self,b):self.writes+=1;return super().write(b)
 with tempfile.TemporaryDirectory() as folder:
  owner=types.SimpleNamespace(directory=Path(folder))
  for b in [b"go",b"stop",b"wait",b"abc",b"x"*8192,b""]:
   before=None
   for slot,source in enumerate(code()):
    func,=[f for f in ast.walk(ast.parse(source)) if isinstance(f,ast.FunctionDef)and f.name=='send']
    env=dict(owner=owner,time=time,json=json)
    exec(compile(ast.Module(body=[func],type_ignores=[]),'real_handler','exec'),env)
    h=http.server.BaseHTTPRequestHandler.__new__(http.server.BaseHTTPRequestHandler)
    h.request_version=h.protocol_version='HTTP/1.0';h.command='GET';h.log_request=lambda *args:None;h.date_time_string=lambda:'Thu, 01 Jan 1970 00:00:00 GMT';h.wfile=Sink()
    env['send'](h,b)
    if slot==0:
     assert h.wfile.writes==2
     before=h.wfile.getvalue()
    else:
     assert h.wfile.writes==1 and h.wfile.getvalue()==before
  assert len((owner.directory/'control-response.jsonl').read_text().splitlines())==3
 print('verified original two writes, new one write, six identical response bodies and headers')
if __name__=='__main__':test()
