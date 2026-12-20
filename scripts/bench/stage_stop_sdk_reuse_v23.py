"""Use the single acknowledged base command's HTTP socket for its checked stop only."""
import os,sys,hashlib,json,tempfile,subprocess,ast
from pathlib import Path
import stage_stop_wire_v11 as previous
import stage_stop_trace as original_sdk
from stage_stop_trace import QIMG,DEBUGFS,SRC,read,sha,once,ATOMIC_REV
REV='stop-sdk-reuse-v23'
MODULE='mujoco'

def patch(body):
    body=once(body,'        self.endpoint = endpoint.rstrip("/")','''        import threading
        self._base_http_guard = threading.Lock()
        self._base_http = None
        self.endpoint = endpoint.rstrip("/")''')
    body=once(body,'                        result = self._command(self._json("POST", self._robot_path("commands"), body))','''                        address = urllib.parse.urlsplit(self.endpoint)
                        conn = None
                        if plan.kind is PlanKind.BASE and address.scheme == "http" and address.hostname:
                            import http.client
                            conn = http.client.HTTPConnection(address.hostname,address.port,timeout=self.timeout_seconds)
                        try:
                            result = self._command(self._json("POST", self._robot_path("commands"), body, _conn=conn))
                            if (conn is not None and conn.sock is not None and result.kind is plan.kind
                                    and result.command_id == command_id and result.robot_id == self.robot_id
                                    and result.generation == plan.generation
                                    and result.status in (CommandState.ACCEPTED,CommandState.RUNNING)):
                                self._remember_base_http(conn,result)
                                conn = None
                        finally:
                            if conn is not None:
                                conn.close()''')
    body=once(body,'                return verified(self._command(self._json("POST", path, {})))','''                conn = self._take_base_http(before,f1_at) if bound else None
                try:
                    return verified(self._command(self._json("POST", path, {}, _conn=conn)))
                finally:
                    if conn is not None:
                        conn.close()''')
    body=once(body,'    def _json(self, method: str, path: str, body: Any | None = None) -> Any:',methods+'''
    def _json(self, method: str, path: str, body: Any | None = None, *, _conn=None) -> Any:''')
    body=once(body,'        _, payload = self._request(method, path, body)','        _, payload = self._request(method, path, body, _conn=_conn)')
    body=once(body,'    def _request(self, method: str, path: str, body: Any | None = None) -> tuple[Any, bytes]:','    def _request(self, method: str, path: str, body: Any | None = None, *, _conn=None) -> tuple[Any, bytes]:')
    body=once(body,'            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:', '''            if _conn is not None:
                import http.client
                import io
                try:
                    _conn.request(method,request.selector,body=data,headers=dict(request.header_items()))
                    with _conn.getresponse() as response:
                        content = response.read()
                        if not 200 <= response.status < 300:
                            raise urllib.error.HTTPError(request.full_url,response.status,response.reason,response.headers,io.BytesIO(content))
                        return response,content
                except http.client.HTTPException as exc:
                    raise BackendUnavailable("Runtime transport incomplete") from exc
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:''')
    compile(body,'mujoco.py','exec')
    return body

methods='''
    def _remember_base_http(self, conn, command):
        import time
        snapshot = (command.robot_id,command.generation,command.command_id,self.endpoint)
        try:
            port = conn.sock.getsockname()[1]
        except (OSError,AttributeError):
            conn.close()
            return
        with self._base_http_guard:
            stale = self._base_http
            self._base_http = (conn,snapshot,port,time.time_ns())
        if stale is not None:
            stale[0].close()

    def _take_base_http(self, command, at):
        import select
        import time
        key = (command.robot_id,command.generation,command.command_id,self.endpoint)
        with self._base_http_guard:
            current = self._base_http
            if current is None or current[1] != key:
                return None
            self._base_http = None
        conn,_,port,ready = current
        try:
            sock = conn.sock
            if sock is not None and sock.getsockname()[1]==port and not select.select([sock],[],[],0)[0]:
                conn.auto_open = False
                at["baseSocketSaved"] = ready
                at["baseSocketReused"] = time.time_ns()
                at["basePort"] = port
                at["stopPort"] = sock.getsockname()[1]
                return conn
        except (OSError,AttributeError,ValueError):
            pass
        conn.close()
        return None
'''

def test(text):
    import types,threading,urllib,urllib.parse,urllib.request,urllib.error,http.server,http.client
    from types import SimpleNamespace
    names={'_remember_base_http','_take_base_http','_request','_json'}
    funcs=[ast.get_source_segment(text,x)for x in ast.walk(ast.parse(text))if isinstance(x,ast.FunctionDef)and x.name in names]
    assert len(funcs)==4
    class BackendUnavailable(Exception):pass
    class BackendRequestError(Exception):pass
    class GenerationMismatch(Exception):pass
    ns=dict(locals(),json=json)
    exec('from __future__ import annotations\n'+'\n'.join(funcs),ns)
    Backend=type('Backend',(),{k:ns[k]for k in names})
    seen=[]
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version='HTTP/1.1'
        def log_message(self,*args):pass
        def do_POST(self):
            seen.append((self.client_address[1],self.path,self.rfile.read(int(self.headers['Content-Length']))))
            if self.path=='/lost':
                self.close_connection=True
                return
            b=b'{"code":"generation_mismatch"}' if self.path=='/stale' else b'{"ok":true}'
            self.send_response(409 if self.path=='/stale'else 200)
            self.send_header('Content-Length',str(len(b)))
            self.end_headers()
            self.wfile.write(b)
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        b=Backend()
        b._base_http_guard=threading.Lock()
        b._base_http=None
        b.endpoint='http://127.0.0.1:'+str(server.server_port)
        b.timeout_seconds=2
        ack=SimpleNamespace(robot_id='A',generation=9,command_id='X')
        for route,err in [('/stop',None),('/stale',GenerationMismatch),('/lost',BackendUnavailable)]:
            c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=2)
            assert b._json('POST','/command',{},_conn=c)=={'ok':True}
            b._remember_base_http(c,ack)
            for key,value in [('robot_id','B'),('generation',8),('command_id','Y')]:
                assert b._take_base_http(SimpleNamespace(**dict(vars(ack),**{key:value})),{}) is None
            at={}
            assert b._take_base_http(ack,at) is c and at['basePort']==at['stopPort']
            assert b._take_base_http(ack,{}) is None
            try:
                assert b._json('POST',route,{},_conn=c)=={'ok':True}
                assert err is None
            except (BackendUnavailable,GenerationMismatch)as e:
                assert type(e)is err
            finally:c.close()
            assert seen[-2][0]==seen[-1][0]
        server.shutdown()
    assert [x[1]for x in seen]==['/command','/stop','/command','/stale','/command','/lost']
    print('same socket and identity, stale generation, lost reply without retry passed',flush=True)

def verify(work,group,atomic):
    assert group=='joint'
    parent=previous.verify(work,group,atomic)
    dest=work.resolve()/'ce-validation'/REV/group
    v=read(dest/'seal.json')
    image=dest/'seed.img'
    assert sha(image)==v['top_sha256'] and image.stat().st_ino==v['image_inode'] and str(image)==v['image']
    assert v['pair_builder']==sha(Path(__file__)) and v['pair_revision']==REV
    assert v['sdk_reuse_parent']==parent['top_sha256'] and v['pair_parent']==atomic['top_sha256']
    assert v['chain']==json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
    assert Path(v['chain'][1]['filename']).resolve()==Path(parent['image']).resolve()
    change=dict(before=sha(dest/'original.py'),after=sha(dest/'mujoco.py'))
    assert change['before']==parent['modules'][MODULE]['after']!=change['after']
    assert (dest/'mujoco.py').read_text()==patch((dest/'original.py').read_text())
    for k in ('modules','stop_modules','measurement_modules'):
        assert v[k]==dict(parent[k],**{MODULE:change})
    for k in parent.keys()-{'pair_revision','pair_builder','image','image_inode','bytes_allocated','chain','top_sha256','modules','stop_modules','measurement_modules'}:
        assert v[k]==parent[k]
    return v

def stage(work,group='joint'):
    assert __debug__ and group=='joint'
    q=work.resolve()/'ce-validation'
    atomic=read(q/ATOMIC_REV/group/'seal.json')
    parent=previous.verify(work,group,atomic)
    base=Path(parent['image'])
    assert sha(base)==parent['top_sha256']
    dest=q/REV/group
    dest.mkdir(parents=True,exist_ok=False)
    new=dest/'mujoco.py'
    original=dest/'verified-parent.py'
    original.write_text(original_sdk.trace_py('mujoco',(q/ATOMIC_REV/group/'mujoco.original.py').read_text(),ATOMIC_REV))
    assert sha(original)==parent['modules'][MODULE]['after']
    (dest/'original.py').write_bytes(original.read_bytes())
    new.write_text(patch(original.read_text()))
    test(new.read_text())
    image=dest/'seed.img'
    root=read(work.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        raw=Path(tmp)/"base.raw"
        subprocess.run([QIMG,"convert","-f","qcow2","-O","raw",base,raw],check=True)
        def debug(cmd,write=False):
            args=[DEBUGFS]+(["-w"] if write else [])+["-R",cmd,raw]
            return subprocess.run(args,capture_output=True,check=True).stdout
        path=root+"/"+original_sdk.PY_PATHS[MODULE]
        assert debug("cat "+path)==original.read_bytes()
        debug("rm "+path,True)
        debug("write "+str(new)+" "+path,True)
        cache=str(Path(path).parent/"__pycache__/mujoco.cpython-313.pyc")
        if debug("stat "+cache):debug("rm "+cache,True)
        assert not debug("stat "+cache) and debug("cat "+path)==new.read_bytes()
        solver=debug("cat "+root+"/semantic_robot_sdk_r1pro/providers/local_kinematics.py")
        assert hashlib.sha256(solver).hexdigest()==parent["original_solver_sha256"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","qcow2","-b",base,image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    seal=dict(parent,image=str(image),image_inode=image.stat().st_ino,bytes_allocated=image.stat().st_blocks*512,
              top_sha256=sha(image),chain=chain,pair_revision=REV,sdk_reuse_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{MODULE:dict(before=sha(original),after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print('verified',group,REV,seal['top_sha256'][:14],flush=True)
