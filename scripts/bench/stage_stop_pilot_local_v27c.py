"""Native Studio still owns all browser traffic. Connect internal Pilot to the same guest WS handler directly."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
import stage_stop_pilot_receive_v26 as previous
from stage_stop_trace import QIMG,DEBUGFS,SRC,read,sha,once,ATOMIC_REV
REV='stop-pilot-local-v27c'
MODULE='studio_init'
def patch(body):
    out=once(body,'''pilot_ws_peer=$ws_peer
if [ "$EMBODIED_GUEST_MODE" = studio ]; then
    pilot_ws_peer=$(connect_addr "$SEMANTIC_WEB_ADDR")
fi''','''# Internal Pilot and Server share the same guest. Browser stays on the original Studio gateway.
pilot_ws_peer=$ws_peer''')
    assert 'exec "$product/bin/semantic-web-gateway"' in out and 'server_websocket_url=' in out
    assert out.count('/ws/pilot')==body.count('/ws/pilot')>0
    return out

def test(text):
    subprocess.run(['sh','-n'],input=text,text=True,check=True)
    part=text[text.index('connect_addr() {'):text.index('"$product/bin/semantic" init')]
    for addr in ('127.0.0.1:8035','0.0.0.0:8035','[::]:8035'):
        env=dict(SEMANTIC_WS_ADDR=addr,SEMANTIC_WEB_ADDR='0.0.0.0:3000',SEMANTIC_HTTP_ADDR='127.0.0.1:8034',EMBODIED_GUEST_MODE='studio')
        result=subprocess.check_output(['sh','-ec',part+'\nprintf "%s %s" "$pilot_ws_peer" "$SEMANTIC_WEB_ADDR"'],env=env,text=True)
        assert result==(('[::1]' if addr.startswith('[') else '127.0.0.1')+':8035 0.0.0.0:3000')
    print('guest loopback and original Studio listener passed',flush=True)

def verify(work,group,atomic):
    assert group=='joint'
    parent=previous.verify(work,group,atomic)
    dest=work.resolve()/'ce-validation'/REV/group
    v=read(dest/'seal.json')
    image=dest/'seed.img'
    assert sha(image)==v['top_sha256'] and image.stat().st_ino==v['image_inode'] and str(image)==v['image']
    assert v['pair_builder']==sha(Path(__file__)) and v['pair_revision']==REV
    assert v['local_ws_parent']==parent['top_sha256'] and v['pair_parent']==atomic['top_sha256']
    assert v['chain']==json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
    assert Path(v['chain'][1]['filename']).resolve()==Path(parent['image']).resolve()
    change=dict(before=sha(dest/'original.py'),after=sha(dest/'init.sh'))
    assert change['before']=='3d22113a568750955a4966fca823d0ca0c6cdad1cc2a8836d9e24053ca1033a9'!=change['after']
    assert (dest/'init.sh').read_text()==patch((dest/'original.py').read_text())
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
    new=dest/'init.sh'
    original=work.resolve()/'postcompare/v26-init.original.sh'
    assert sha(original)=='3d22113a568750955a4966fca823d0ca0c6cdad1cc2a8836d9e24053ca1033a9'
    old=original.read_bytes().splitlines(True)
    assert b''.join(old[:96]+old[97:])==(Path(SRC)/'init.sh').read_bytes()
    assert MODULE not in parent['modules']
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
        path="/opt/embodied-platform/init.sh"
        assert debug("cat "+path)==original.read_bytes()
        debug("rm "+path,True)
        debug("write "+str(new)+" "+path,True)
        debug("set_inode_field "+path+" mode 0100755",True)
        assert b"0755" in debug("stat "+path) and debug("cat "+path)==new.read_bytes()
        solver=debug("cat "+root+"/semantic_robot_sdk_r1pro/providers/local_kinematics.py")
        assert hashlib.sha256(solver).hexdigest()==parent["original_solver_sha256"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","qcow2","-b",base,image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    seal=dict(parent,image=str(image),image_inode=image.stat().st_ino,bytes_allocated=image.stat().st_blocks*512,
              top_sha256=sha(image),chain=chain,pair_revision=REV,local_ws_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{MODULE:dict(before=sha(original),after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print('verified',group,REV,seal['top_sha256'][:14],flush=True)
