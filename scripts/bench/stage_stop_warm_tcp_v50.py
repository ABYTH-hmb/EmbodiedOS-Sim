"""Preconnect at most one empty TCP stream per acknowledged base command. No new action or retry."""
import os,sys,hashlib,json,tempfile,subprocess,ast
from pathlib import Path
import stage_stop_skill_write_v49 as previous
import stage_stop_trace as original_sdk
from stage_stop_trace import QIMG,DEBUGFS,SRC,read,sha,once,ATOMIC_REV
REV='stop-warm-tcp-v50'
MODULE='mujoco'


POOL = r"""class _PendingBrakeSocket:
    # One unconsumed, nonblocking HTTP connection per accepted base command.
    def __init__(self):
        import threading
        self.guard = threading.Lock()
        self.slot = None

    def warm(self, key):
        import socket, errno, time, urllib.parse, urllib.request
        sock = None
        try:
            addr = urllib.parse.urlsplit(key)
            if (addr.scheme != "http" or addr.username is not None or not addr.hostname or addr.fragment
                    or urllib.request.getproxies().get("http") and not urllib.request.proxy_bypass(addr.netloc)):
                return
            # Never resolve a hostname, change the endpoint or write a command.
            socket.inet_pton(socket.AF_INET, addr.hostname)
            start = time.time_ns()
            peer = (addr.hostname, addr.port or 80)
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setblocking(False)
            code = sock.connect_ex(peer)
            if code not in (0, errno.EINPROGRESS, errno.EWOULDBLOCK, errno.EALREADY):
                return
            port = sock.getsockname()[1]
            with self.guard:
                old = self.slot
                self.slot = (sock, key, peer, port, start, time.monotonic())
                sock = None
            if old is not None:
                old[0].close()
        except (OSError, ValueError, AttributeError):
            return
        finally:
            if sock is not None:
                sock.close()

    def retire(self, key):
        import time
        with self.guard:
            old = self.slot
            if old is None or (old[1] != key and time.monotonic()-old[-1]<2.0):
                return
            self.slot = None
        try:
            old[0].close()
        except OSError:
            pass

    def take(self, req, timeout, trace):
        import socket, select, time
        if req.has_proxy() or req.type != "http":
            return None
        with self.guard:
            slot = self.slot
            if slot is None or slot[1] != req.full_url:
                return None
            self.slot = None
        sock, _, peer, port, start, mono = slot
        try:
            # Only a fresh, fully established, idle stream may be used.
            rd, wr, ex = select.select([sock], [sock], [sock], 0)
            if (time.monotonic() - mono < 2.0 and wr and not rd and not ex
                    and sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0
                    and sock.getpeername() == peer and sock.getsockname()[1] == port):
                sock.settimeout(timeout)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                trace.update(preconnectStart=start, reservedPort=port, checkedPort=sock.getsockname()[1])
                return sock
        except (OSError, ValueError, TypeError):
            pass
        sock.close()
        return None
"""
def patch(body):
    body=once(body,'        self._stop_opener = _new_stop_opener()',"""        self._stop_opener = _new_stop_opener()
        self._stop_opener[0].preflight = _PendingBrakeSocket()""")
    body=once(body,'                        self._last_base_ack = result.model_copy(deep=True)',"""                        self._last_base_ack = result.model_copy(deep=True)
                        path = self._robot_path("commands", urllib.parse.quote(command_id, safe=""), "stop-checked")
                        self._stop_opener[0].preflight.warm(self.endpoint + path + "?" +
                            urllib.parse.urlencode({"expected_generation": result.generation}))""")
    body=once(body,'                    super().connect()',"""                    pool = getattr(req, "_one_pending_lane", None)
                    self.sock = pool.take(req, self.timeout, trace) if pool is not None else None
                    if self.sock is None:
                        super().connect()""")
    body=once(body,'    request._local_stop_trace = trace',"""    request._local_stop_trace = trace
    request._one_pending_lane = getattr(opener, "preflight", None)""")
    start=body.index('    def command(self, robot_id: str, command_id: str)')
    stop=body.index('    def feedback(',start)
    part=once(body[start:stop],"return self._command(","observed=self._command(")
    body=body[:start]+part.rstrip()+"""
        key = None
        if observed.status not in (CommandState.ACCEPTED, CommandState.RUNNING):
            target = self._robot_path("commands", urllib.parse.quote(command_id, safe=""), "stop-checked")
            key = self.endpoint + target + "?" + urllib.parse.urlencode({"expected_generation": observed.generation})
        self._stop_opener[0].preflight.retire(key)
        return observed

"""+body[stop:]
    return body+"\n"+POOL+"\n"

def test(text):
    import threading,http.server,urllib.request,urllib.error
    ast.parse(text)
    obj={};exec(text[text.index('def _new_stop_opener():'):],obj);seen=[];ready=obj['_new_stop_opener']()
    class Check(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            data=self.rfile.read(int(self.headers['Content-Length']))
            seen.append((self.path,data,self.headers['Content-Type']))
            code=409 if self.path=='/conflict' else 200
            self.send_response(code);self.send_header('Content-Length','2');self.end_headers();self.wfile.write(b'{}')
    with http.server.HTTPServer(('127.0.0.1',0),Check)as server:
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        try:
            for path,data in [('/stop',b'{}'),('/conflict',b'{}'),('/other',b'{"foo":1}')]:
                tr={};req=urllib.request.Request('http://127.0.0.1:'+str(server.server_port)+path,data=data,method='POST',headers={'Content-Type':'application/json'})
                lane = ready[0].preflight = obj["_PendingBrakeSocket"]()
                if data == b'{}':
                    lane.warm(req.full_url)
                    import select
                    assert lane.slot is not None
                    assert select.select([], [lane.slot[0]], [], 1)[1]
                    assert lane.take(urllib.request.Request(req.full_url+'-wrong-generation'),3,tr) is None
                    assert lane.slot is not None and not tr
                try:
                    with obj['_checked_stop_urlopen'](req,3,tr,ready)as res:
                        assert res.status==200 and path!='/conflict' and res.read()==b'{}'
                except urllib.error.HTTPError as e:
                    assert path=='/conflict' and e.code==409 and e.read()==b'{}'
                if data==b'{}':assert tr['openerCreated']==ready[1]<tr['openerReady'] and tr['batchCalls']==1 and not tr.get('regularCalls') and tr['connectStart']<=tr['connected']<=tr['batchWrite']<=tr['batchDone']
                else:assert not tr
                if data == b'{}':
                    assert tr['preconnectStart']<=tr['connectStart'] and tr['reservedPort']==tr['checkedPort']
                    assert lane.slot is None and lane.take(req,3,tr) is None
                assert seen[-1]==(path,data,'application/json')
            assert len(seen)==3
            lane.warm(req.full_url)
            assert lane.slot is not None
            current = lane.slot[0]
            lane.retire(req.full_url)
            assert lane.slot is None and current.fileno()==-1
            import socket
            with socket.socket() as listener:
                listener.bind(('127.0.0.1',0))
                listener.listen(1)
                listener.settimeout(1)
                key='http://127.0.0.1:'+str(listener.getsockname()[1])+'/stop-checked?expected_generation=1'
                lane.warm(key)
                with listener.accept()[0] as peer:
                    assert not select.select([peer],[],[],0.03)[0], 'data sent before stop'
                    lane.slot=(*lane.slot[:-1], lane.slot[-1]-3.0)
                    assert lane.take(urllib.request.Request(key),2,{}) is None and lane.slot is None
                    peer.settimeout(1)
                    assert peer.recv(1)==b''
            print('silent warm-up, expired socket retirement, single-use binding passed',flush=True)
            print('3 loopback requests verified, no replay on conflict, other body unchanged',flush=True)
        finally:server.shutdown();t.join()
def verify(work,group,atomic):
    assert group=='joint'
    parent=previous.verify(work,group,atomic)
    dest=work.resolve()/'ce-validation'/REV/group
    v=read(dest/'seal.json')
    image=dest/'seed.img'
    assert sha(image)==v['top_sha256'] and image.stat().st_ino==v['image_inode'] and str(image)==v['image']
    assert v['pair_builder']==sha(Path(__file__)) and v['pair_revision']==REV
    assert v['tcp_warm_parent']==parent['top_sha256'] and v['pair_parent']==atomic['top_sha256']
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
    original=q/'stop-sdk-ready-v40'/group/'mujoco.py'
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
              top_sha256=sha(image),chain=chain,pair_revision=REV,tcp_warm_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{MODULE:dict(before=sha(original),after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print('verified',group,REV,seal['top_sha256'][:14],flush=True)
