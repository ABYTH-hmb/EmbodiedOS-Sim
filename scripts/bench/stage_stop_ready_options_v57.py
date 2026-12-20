"""Preconnect at most one empty TCP stream per acknowledged base command. No new action or retry."""
import os,sys,hashlib,json,tempfile,subprocess,ast
from pathlib import Path
import stage_stop_read_once_v56 as previous
import stage_stop_trace as original_sdk
from stage_stop_trace import QIMG,DEBUGFS,SRC,read,sha,once,ATOMIC_REV
REV='stop-ready-options-v57'
MODULE='mujoco'


def patch(text):
    text=once(text,'def warm(self, key):','def warm(self, key, timeout=3):')
    text=once(text,'urllib.parse.urlencode({"expected_generation": result.generation}))','urllib.parse.urlencode({"expected_generation": result.generation}), self.timeout_seconds)')
    text=once(text,'            port = sock.getsockname()[1]', '''            port = sock.getsockname()[1]
            # A positive timeout leaves the socket nonblocking. No application bytes.
            if not isinstance(timeout, (int,float)) or timeout<=0:
                return
            option_start=time.time_ns()
            sock.settimeout(timeout)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            option_done=time.time_ns()''')
    text=once(text,'(sock, key, peer, port, start, time.monotonic())','(sock, key, peer, port, start, option_start, option_done, time.monotonic())')
    text=once(text,'except (OSError, ValueError, AttributeError):\n            return\n        finally:\n            if sock is not None:', 'except (OSError, ValueError, AttributeError, OverflowError):\n            return\n        finally:\n            if sock is not None:')
    text=once(text,'        sock, _, peer, port, start, mono = slot','''        sock, _, peer, port, start, option_start, option_done, mono = slot
        guarded = time.time_ns()''')
    start=text.index('            rd, wr, ex = select.select([sock]')
    end=text.index('        except (OSError, ValueError, TypeError):',start)
    return text[:start]+'''            rd, wr, ex = select.select([sock], [sock], [sock], 0)
            ready = time.time_ns()
            if time.monotonic()-mono < 2.0 and wr and not rd and not ex:
                if sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0:
                    clean = time.time_ns()
                    if sock.getpeername()==peer and sock.getsockname()[1]==port:
                        bound = time.time_ns()
                        if sock.gettimeout()!=timeout:
                            sock.settimeout(timeout)
                            trace["laneRetimed"]=1
                        checked = sock.getsockname()[1]
                        if checked==port:
                            trace.update(preconnectStart=start, reservedPort=port, checkedPort=checked,
                                         laneOptionStart=option_start, laneOptionDone=option_done,
                                         laneTaken=guarded, laneSelected=ready, laneClean=clean,
                                         laneBound=bound, laneChecked=time.time_ns())
                            return sock
'''+text[end:]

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
                    import socket
                    assert lane.slot[0].gettimeout()==3 and lane.slot[0].getsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY)==1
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
                    assert tr['laneOptionStart']<=tr['laneOptionDone']<tr['connectStart']<=tr['laneTaken']<=tr['laneSelected']<=tr['laneClean']<=tr['laneBound']<=tr['laneChecked']<=tr['connected'] and not tr.get('laneRetimed')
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
            with socket.socket() as listener:
                listener.bind(('127.0.0.1',0))
                listener.listen(1);listener.settimeout(1)
                key='http://127.0.0.1:'+str(listener.getsockname()[1])+'/stop-checked?expected_generation=2'
                lane.warm(key,1.5)
                with listener.accept()[0] as peer:
                    tr={}
                    stream=lane.take(urllib.request.Request(key),2,tr)
                    assert tr['laneRetimed']==1 and stream.gettimeout()==2 and lane.slot is None
                    stream.close()
                    assert peer.recv(1)==b''
            print('timed preparation, option parity and timeout fallback verified',flush=True)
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
    assert v['tcp_options_parent']==parent['top_sha256'] and v['pair_parent']==atomic['top_sha256']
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
    original=q/'stop-warm-tcp-v50'/group/'mujoco.py'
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
              top_sha256=sha(image),chain=chain,pair_revision=REV,tcp_options_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{MODULE:dict(before=sha(original),after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print('verified',group,REV,seal['top_sha256'][:14],flush=True)
