"""Guest-only test of SQLite lock reuse for the private one-connection Studio server.
The v11 image, controller and SDK are unchanged. No process outside this isolated
guest should open its server database during the experiment.
"""
import os,sys,tempfile,hashlib,subprocess,json
from pathlib import Path
import stage_stop_trace as old
import stage_stop_wire_v11 as previous
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once
REV='stop-server-lock-v13'

def private_lock(body):
    return once(body, 'var journalMode string', '''// This native single-owner guest builds a private server. Keep the WAL
    // and durable commit semantics. Never switch the host or pilot store.
    if db.Stats().MaxOpenConnections != 1 {
        return fmt.Errorf("private server requires one SQLite connection")
    }
    var lockMode string
    if err := db.QueryRow("PRAGMA locking_mode=EXCLUSIVE").Scan(&lockMode); err != nil {
        return err
    }
    if !strings.EqualFold(lockMode, "exclusive") {
        return fmt.Errorf("private server lock unavailable")
    }
    var journalMode string''').replace(
        'if !strings.EqualFold(journalMode, "wal") {',
        '''var syncLevel int
    if err := db.QueryRow("PRAGMA synchronous").Scan(&syncLevel); err != nil {
        return err
    }
    if syncLevel < 2 {
        if _,err:=db.Exec("PRAGMA synchronous=FULL");err!=nil{return err}
        if err:=db.QueryRow("PRAGMA synchronous").Scan(&syncLevel);err!=nil{return err}
        if syncLevel<2 {return fmt.Errorf("private server durable mode unavailable")}
    }
    if !strings.EqualFold(journalMode, "wal") {''',1)

def build(work,folder):
    sys.path.insert(0,str(SRC))
    import prepare
    patch=prepare.patch_semantic_sources
    def overlay_db(tmp,component,paths,patches):
        assert component=='server'
        name='internal/store/store.go'
        src,overlay=patch(tmp,component,tuple(dict.fromkeys((*paths,name))),patches)
        path=Path(read(overlay)['Replace'][str(src/name)])
        body=private_lock(path.read_text())
        assert body.count('private server durable mode unavailable')==1
        path.write_text(body)
        subprocess.run(['gofmt','-w',path],check=True)
        return src,overlay
    prepare.patch_semantic_sources=overlay_db
    try:
        previous.build(work,folder)
    finally:
        prepare.patch_semantic_sources=patch
    a=folder/'semantic-server-src'
    prior=work/'ce-validation'/previous.REV/'server/semantic-server-src'
    for p in prior.rglob('*.go'):
        assert sha(a/p.relative_to(prior))==sha(p),p
    assert (a/'internal/store/store.go').is_file()

def verify(work,group,parent):
    assert group=='joint'
    dest=work.resolve()/'ce-validation'/REV/group
    seal=read(dest/'seal.json')
    image=dest/'seed.img'
    atomic=parent
    parent=previous.verify(work,group,atomic)
    base=Path(parent['image'])
    name='semantic-server'
    assert atomic==read(dest.parents[1]/old.ATOMIC_REV/group/'seal.json')
    assert parent['verified'] and sha(base)==parent['top_sha256']==seal['lock_parent'] and atomic['top_sha256']==seal['pair_parent']
    assert seal['pair_builder']==sha(Path(__file__)) and seal['pair_revision']==REV
    assert sha(image)==seal['top_sha256'] and image.stat().st_ino==seal['image_inode'] and str(image)==seal['image']
    assert seal['chain']==json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
    assert Path(seal['chain'][1]['filename']).resolve()==base.resolve()
    change=dict(before=parent['modules'][name]['after'],after=sha(dest.parent/'server/bin'/name))
    assert change['before']!=change['after']
    for k in ('modules','stop_modules','measurement_modules'):
        assert seal[k]==dict(parent[k],**{name:change})
    for k in parent.keys()-{'pair_revision','pair_builder','image','image_inode','bytes_allocated','chain','top_sha256','modules','stop_modules','measurement_modules'}:
        assert parent[k]==seal[k]
    return seal


def stage(work,group):
    sys.path.insert(0,str(SRC))
    from prepare import BUNDLE
    from measurement_kernel import inode_reader_kernel
    assert group=='joint'
    q=work.resolve()/'ce-validation'
    atomic=read(q/old.ATOMIC_REV/group/'seal.json')
    inode_reader_kernel(work.resolve(),group,atomic,atomic['control_kernel'])
    parent=previous.verify(work,group,atomic)
    base=Path(parent['image'])
    assert sha(base)==parent['top_sha256']
    dest=q/REV/group
    dest.mkdir(exist_ok=False)
    image=dest/'seed.img'
    root=read(work.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    name='semantic-server'
    new=dest.parent/'server/bin'/name
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        raw=Path(tmp)/"base.raw"
        subprocess.run([QIMG,"convert","-f","qcow2","-O","raw",base,raw],check=True)
        def debug(cmd,write=False):
            args=[DEBUGFS]+(["-w"] if write else [])+["-R",cmd,raw]
            return subprocess.run(args,capture_output=True,check=True).stdout
        for path in ["/opt/embodied-platform/bin/semantic-server"]:
            before=hashlib.sha256(debug("cat "+path)).hexdigest()
            assert before==parent['modules'][name]['after']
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
              top_sha256=sha(image),chain=chain,pair_revision=REV,lock_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print(group,seal["top_sha256"][:14],flush=True)


