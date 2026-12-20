"""Metered native Pilot WS receive thread, no change to protocol or message sequence."""
import os,sys,tempfile,hashlib,subprocess,json
from pathlib import Path
import stage_stop_trace as old
import stage_stop_snapshot_v8 as pilot
import stage_stop_wire_v11 as previous
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once
REV='stop-pilot-reader-v28b'

def receive(body):
    body=once(body,'import (\n','import (\n    "io"\n    "net/url"\n    "strconv"\n')
    body=once(body,'type serverCommand struct {','''type ingressKey struct{}
type pilotIngress struct { waiting, header, received, decoded, port int64; budget map[string]int64 }
type serverCommand struct {''')
    body=once(body,'kind, data, err := conn.Read(ctx)','''waiting:=time.Now().UnixNano()
        kind, payload, err:=conn.Reader(ctx)
        header:=time.Now().UnixNano()
        if err!=nil{return err}
        probe:=&f1Trace{"pilot","",map[string]int64{}}
        release:=reserveStopThread(probe)
        data, err:=io.ReadAll(payload)
        received:=time.Now().UnixNano()
        if release!=nil {release()}''')
    body=once(body,'if err := c.handleCommand(ctx, command); err != nil {','''commandCtx:=ctx
        if command.Type=="execution.stop"{
            decoded:=time.Now().UnixNano()
            port:=int64(0)
            if u,e:=url.Parse(c.config.ServerWebSocketURL);e==nil { port,_=strconv.ParseInt(u.Port(),10,64) }
            commandCtx=context.WithValue(ctx,ingressKey{},pilotIngress{waiting,header,received,decoded,port,probe.At})
        }
        if err := c.handleCommand(commandCtx, command); err != nil {''')
    return body

def timing(body):
    body=once(body,'import (\n','import (\n    "runtime"\n    "unsafe"\n    "golang.org/x/sys/unix"\n')
    body+="\n"+'type stopProfile struct{\n    Version,Size,Class,Flags uint32\n    Low,High,Deadline,Period uint64\n    CPU,Reserved uint32\n}\ntype stopBudget struct{ CPU,Exhaust uint64 }\nfunc newStopProfile() stopProfile {\n    return stopProfile{Version:1,Size:56,Class:1,Low:500000,High:1000000,Deadline:20000000,Period:20000000}\n}\nfunc reserveStopThread(f *f1Trace) func(){\n    p:=newStopProfile()\n    if unsafe.Sizeof(p)!=56{return nil}\n    dev,err:=os.OpenFile(pilotEmbodiedDev,os.O_RDWR,0)\n    if err!=nil { f.mark("profileUnavailable");return nil }\n    runtime.LockOSThread()\n    f.At["profileTID"]=int64(unix.Gettid())\n    _,_,e:=unix.Syscall(unix.SYS_IOCTL,dev.Fd(),3,uintptr(unsafe.Pointer(&p)))\n    runtime.KeepAlive(&p)\n    f.At["profileRegisterErr"]=int64(e)\n    if e!=0 {runtime.UnlockOSThread();dev.Close();return nil}\n    f.mark("profileRegistered")\n    sample:=func(k string){\n        var b stopBudget\n        _,_,e:=unix.Syscall(unix.SYS_IOCTL,dev.Fd(),10,uintptr(unsafe.Pointer(&b)))\n        runtime.KeepAlive(&b)\n        f.At[k+"Err"]=int64(e)\n        f.At[k+"CPU"]=int64(b.CPU)\n        f.At[k+"Exhaust"]=int64(b.Exhaust)\n    }\n    sample("profileBefore")\n    return func(){\n        sample("profileAfter")\n        f.At["profileEndTID"]=int64(unix.Gettid())\n        _,_,err:=unix.Syscall(unix.SYS_IOCTL,dev.Fd(),4,0)\n        f.At["profileReleaseErr"]=int64(err)\n        if err==0 {f.mark("profileReleased")}\n        dev.Close()\n        // Never return a thread with unconfirmed restoration to the pool.\n        if err==0 {runtime.UnlockOSThread()}\n    }\n}\n'
    return once(body,'f1.mark("entry")','''f1.mark("entry")
    if w,ok:=ctx.Value(ingressKey{}).(pilotIngress);ok{
        f1.At["receiveWait"]=w.waiting
        f1.At["receiveHeader"]=w.header
        f1.At["receiveFrame"]=w.received
        f1.At["receiveDecoded"]=w.decoded
        f1.At["receivePort"]=w.port
        for k,v:=range w.budget { f1.At[k]=v }
    }''')

def build(work,folder):
    sys.path.insert(0,str(SRC))
    import prepare
    prefix=work/'ce-validation/reviews/server-baseline-v1'
    os.environ.update(GOPROXY="off",GOTOOLCHAIN="local",PATH=str(Path.home()/".local/opt/go-1.25.4/bin")+":"+str(prefix)+":"+os.environ["PATH"])
    patch=prepare.patch_semantic_sources
    def timed(tmp, component, paths, patches):
        changes={"internal/pilot/remote.go":"remote","internal/pilot/runner.go":"runner", "internal/pilot/runtime.go":"pilot",
                 "internal/pilot/store.go":"store","internal/pilot/store_test.go":"test"}
        src, overlay=patch(tmp,component,tuple(dict.fromkeys((*paths,*changes))),patches)
        for path,part in changes.items():
            local=Path(read(overlay)["Replace"][str(src/path)])
            body=local.read_text()
            if part=='test':
                body+=pilot.TEST+"\n"+'func TestReaderProfileScope(t *testing.T) {\n    p:=newStopProfile()\n    if p.Version!=1||p.Size!=56||p.Class!=1||p.Low>p.High||p.High*1000/p.Period!=50||p.Deadline!=p.Period||p.Flags!=0||p.Reserved!=0{t.Fatal("native stop profile mismatch")}\n    f:=&f1Trace{"pilot","test",map[string]int64{}}\n    if release:=reserveStopThread(f);release!=nil {release();t.Fatal("host must not take native schedule")}\n    if _,ok:=f.At["profileUnavailable"];!ok {t.Fatal("host fallback absent")}\n}\n'
            elif part=='remote':
                body=receive(body)
            elif part=='store':
                body=pilot.store(old.use_wal(part,body))
            else:
                body=(pilot.runtime if part=='pilot' else pilot.runner)(old.go_trace(body,part))
                if part=='pilot':body=timing(body)
            local.write_text(body)
            subprocess.run(['gofmt','-w',local],check=True)
        subprocess.run(['go','test','-overlay',str(overlay),'-vet=off','-buildvcs=false','-tags=netgo,osusergo','-count=1',
                        '-run','^Test(ReaderProfileScope|Remote.*|PairedStopPreservesOwnerAndTerminal|SQLiteStoreRestoresSkillCheckpointAndActionJournal|Runner.*Stop.*|DecisionStopCancelsExistingAndLateRequests)$',
                        '-v','./internal/pilot'],cwd=src,env=dict(os.environ,CGO_ENABLED='0'),check=True)
        return src,overlay
    (folder/'bin').mkdir(parents=True)
    bundle=folder/'robot-bundles'/prepare.BUNDLE/'bin'
    bundle.mkdir(parents=True)
    (bundle/'semantic-pilot').touch()
    prepare.patch_semantic_sources=timed
    try:
        prepare.build_compatible_pilot(folder,folder)
    finally:
        prepare.patch_semantic_sources=patch
    print('pilot',sha(folder/'bin/semantic-pilot'),flush=True)


    a=folder/'semantic-pilot-src'
    prior=work/'ce-validation'/pilot.REV/'pilot/semantic-pilot-src'
    changed={str(p.relative_to(prior))for p in prior.rglob('*.go')if sha(a/p.relative_to(prior))!=sha(p)}
    assert changed=={'internal/pilot/runtime.go','internal/pilot/store_test.go'} and (a/'internal/pilot/remote.go').is_file(),changed

def verify(work,group,parent):
    assert group=='joint'
    dest=work.resolve()/'ce-validation'/REV/group
    seal=read(dest/'seal.json')
    image=dest/'seed.img'
    atomic=parent
    parent=previous.verify(work,group,atomic)
    base=Path(parent['image'])
    name='semantic-pilot'
    assert atomic==read(dest.parents[1]/old.ATOMIC_REV/group/'seal.json')
    assert parent['verified'] and sha(base)==parent['top_sha256']==seal['receive_parent'] and atomic['top_sha256']==seal['pair_parent']
    assert seal['pair_builder']==sha(Path(__file__)) and seal['pair_revision']==REV
    assert sha(image)==seal['top_sha256'] and image.stat().st_ino==seal['image_inode'] and str(image)==seal['image']
    assert seal['chain']==json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
    assert Path(seal['chain'][1]['filename']).resolve()==base.resolve()
    change=dict(before=parent['modules'][name]['after'],after=sha(dest.parent/'pilot/bin'/name))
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
    name='semantic-pilot'
    new=dest.parent/'pilot/bin'/name
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        raw=Path(tmp)/"base.raw"
        subprocess.run([QIMG,"convert","-f","qcow2","-O","raw",base,raw],check=True)
        def debug(cmd,write=False):
            args=[DEBUGFS]+(["-w"] if write else [])+["-R",cmd,raw]
            return subprocess.run(args,capture_output=True,check=True).stdout
        for path in ["/opt/embodied-platform/bin/semantic-pilot","/opt/embodied-platform/robot-bundles/"+BUNDLE+"/bin/semantic-pilot"]:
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
              top_sha256=sha(image),chain=chain,pair_revision=REV,receive_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print(group,seal["top_sha256"][:14],flush=True)


