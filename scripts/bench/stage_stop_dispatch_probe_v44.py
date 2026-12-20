"""Observe original enqueue and switch timestamps in a diagnostic guest."""
import os,sys,tempfile,hashlib,subprocess,json
from pathlib import Path
import stage_stop_trace as old
import stage_stop_snapshot_v8 as pilot
import stage_stop_dequeue_v42 as previous
import stage_stop_pilot_pin_v14 as pin
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once
REV='stop-dispatch-probe-v44'

def store(body):
    body=once(body,'type SQLiteStore struct {','''type SQLiteStore struct {
    lastSkillEnter,lastSkillExit,lastActionEnter,lastActionExit atomic.Int64
    writeBusy atomic.Int64''')
    for name in ('SkillExecution','Action'):
        header='func (s *SQLiteStore) Save'+name+'('
        p=body.index('{', body.index(header))+1
        part='Skill' if name=='SkillExecution' else 'Action'
        body=body[:p]+'''
        s.last'''+part+'''Enter.Store(time.Now().UnixNano())
        s.writeBusy.Add(1)
        defer func(){
            s.last'''+part+'''Exit.Store(time.Now().UnixNano())
            s.writeBusy.Add(-1)
        }()
'''+body[p:]
    return body

def runtime(body):
    body=once(body,'import (\n','import (\n    "golang.org/x/sys/unix"\n')
    body=once(body,'f1.mark("locked")','f1.mark("locked")\n        r.samplePilotDB(&f1,"s0")')
    body=once(body,'f1.mark("decisions")','r.samplePilotDB(&f1,"s1")\n    f1.mark("decisions")')
    body=once(body,'f1.mark("pairBegin")','r.samplePilotDB(&f1,"s2")\n            f1.mark("pairBegin")')
    body=once(body,'f1.mark("pairPrepared")','f1.mark("pairPrepared")\n                r.samplePilotDB(&f1,"s3")')
    return body+'''
// Nonblocking counters sampled on the existing stop path; no extra SQL.
// Stats are connection-pool wide. CPU endpoints are only comparable with
// matching thread IDs. A failed CPU clock is explicitly recorded as missing.
func (r *SkillRuntime) samplePilotDB(f *f1Trace, tag string) {
    s,ok:=r.store.(*SQLiteStore)
    if !ok {return}
    ts:=unix.Timespec{}
    tid:=unix.Gettid()
    cpu:=int64(-1)
    if unix.ClockGettime(unix.CLOCK_THREAD_CPUTIME_ID,&ts)==nil && tid==unix.Gettid(){
        cpu=ts.Nano()
    }
    st:=s.db.Stats()
    f.At[tag+"Ts"]=time.Now().UnixNano()
    f.At[tag+"Tid"]=int64(tid)
    f.At[tag+"CPU"]=cpu
    f.At[tag+"InUse"]=int64(st.InUse)
    f.At[tag+"NWait"]=st.WaitCount
    f.At[tag+"WaitNs"]=st.WaitDuration.Nanoseconds()
    f.At[tag+"Writes"]=s.writeBusy.Load()
    f.At[tag+"SkillIn"]=s.lastSkillEnter.Load()
    f.At[tag+"SkillOut"]=s.lastSkillExit.Load()
    f.At[tag+"ActionIn"]=s.lastActionEnter.Load()
    f.At[tag+"ActionOut"]=s.lastActionExit.Load()
}
'''

TEST='''
func TestStopTraceCounters(t *testing.T) {
    db,err:=sql.Open("sqlite",filepath.Join(t.TempDir(),"counter.db"))
    if err!=nil {t.Fatal(err)}
    defer db.Close()
    db.SetMaxOpenConns(1)
    s,err:=NewSQLiteStore(db)
    if err!=nil {t.Fatal(err)}
    sk:=SkillExecution{ID:"s",RobotID:"robot",Status:SkillRunning}
    if s.SaveSkillExecution(sk)!=nil {t.Fatal("save")}
    r:=&SkillRuntime{store:s}
    f:=&f1Trace{"pilot","s",map[string]int64{}}
    r.samplePilotDB(f,"s0")
    tx,err:=s.db.Begin()
    if err!=nil {t.Fatal(err)}
    r.samplePilotDB(f,"s1")
    if err:=tx.Rollback();err!=nil {t.Fatal(err)}
    if f.At["s0InUse"]!=0 || f.At["s1InUse"]!=1 || f.At["s0Writes"]!=0 || f.At["s0SkillIn"]<=0 || f.At["s0SkillIn"]>f.At["s0SkillOut"] || f.At["s0Tid"]<=0 || f.At["s0CPU"]<0 {t.Fatal("counter mismatch")}
    if state,e:=s.GetSkillExecution("s");e!=nil||state.Status!=SkillRunning {t.Fatal("state changed")}
}
'''

def schedule(body):
    body=once(body,'import (\n','import (\n    "runtime"\n    "unsafe"\n')
    body=once(body,'f1.mark("entry")','''f1.mark("entry")
    var restore func()
    defer func(){if restore!=nil{restore()}}()''')
    lo=body.index('func (r *SkillRuntime) Stop(')
    hi=body.index('\n}',lo)
    part=body[lo:hi]
    part=once(part,'active := r.getActive(executionID)', '''releaseEarly:=func(){
        if restore!=nil {restore();restore=nil}
    }
    if source=="runtime" && mode=="safe" {
        restore=reserveStopThread(&f1)
    }
    f1.mark("lookupEnter")
    var active *activeSkill
    if restore!=nil && r.mu.TryLock(){
        active=r.active[executionID]
        r.mu.Unlock()
        f1.mark("lookupUncontended")
    }else{
        releaseEarly()
        active=r.getActive(executionID)
    }
    f1.mark("lookupExit")
    if active==nil {releaseEarly()}''')
    part=once(part,'active.stopMu.Lock()', '''if restore==nil || !active.stopMu.TryLock() {
            releaseEarly()
            active.stopMu.Lock()
        } else {f1.mark("uncontendedStop")}''')
    body=body[:lo]+part+body[hi:]
    body=once(body,'f1.mark("dispatch")','''if restore!=nil{restore();restore=nil}
    f1.mark("dispatch")''')
    # Release before standard paths may block waiting for unrelated work.
    body=once(body,'f1.mark("ordinary")','''if restore!=nil{restore();restore=nil}
        f1.mark("ordinary")''')
    return body+'''
// Use the existing StarryOS per-thread profile ABI only in this native
// guest. The reservation covers preparation, never network response waits.
// Denied admission leaves the ordinary stop path in control.
type stopProfile struct{
    Version,Size,Class,Flags uint32
    Low,High,Deadline,Period uint64
    CPU,Reserved uint32
}
type stopBudget struct{ CPU,Exhaust uint64 }
func newStopProfile() stopProfile {
    return stopProfile{Version:1,Size:56,Class:1,Low:2000000,High:3000000,Deadline:20000000,Period:20000000}
}
func reserveStopThread(f *f1Trace) func(){
    p:=newStopProfile()
    if unsafe.Sizeof(p)!=56{return nil}
    dev,err:=os.OpenFile(pilotEmbodiedDev,os.O_RDWR,0)
    if err!=nil { f.mark("profileUnavailable");return nil }
    runtime.LockOSThread()
    f.At["profileTID"]=int64(unix.Gettid())
    _,_,e:=unix.Syscall(unix.SYS_IOCTL,dev.Fd(),3,uintptr(unsafe.Pointer(&p)))
    runtime.KeepAlive(&p)
    f.At["profileRegisterErr"]=int64(e)
    if e!=0 {runtime.UnlockOSThread();dev.Close();return nil}
    f.mark("profileRegistered")
    sample:=func(k string){
        var b stopBudget
        _,_,e:=unix.Syscall(unix.SYS_IOCTL,dev.Fd(),10,uintptr(unsafe.Pointer(&b)))
        runtime.KeepAlive(&b)
        f.At[k+"Err"]=int64(e)
        f.At[k+"CPU"]=int64(b.CPU)
        f.At[k+"Exhaust"]=int64(b.Exhaust)
    }
    sample("profileBefore")
    return func(){
        sample("profileAfter")
        f.At["profileEndTID"]=int64(unix.Gettid())
        _,_,err:=unix.Syscall(unix.SYS_IOCTL,dev.Fd(),4,0)
        f.At["profileReleaseErr"]=int64(err)
        if err==0 {f.mark("profileReleased")}
        dev.Close()
        // Never return a thread with unconfirmed restoration to the pool.
        if err==0 {runtime.UnlockOSThread()}
    }
}
'''
TEST+='''
func TestStopProfileScope(t *testing.T) {
    p:=newStopProfile()
    if p.Version!=1||p.Size!=56||p.Class!=1||p.Low>p.High||p.High*1000/p.Period!=150||p.Deadline!=p.Period||p.Flags!=0||p.Reserved!=0{t.Fatal("native stop profile mismatch")}
    f:=&f1Trace{"pilot","test",map[string]int64{}}
    if release:=reserveStopThread(f);release!=nil {release();t.Fatal("host must not take native schedule")}
    if _,ok:=f.At["profileUnavailable"];!ok {t.Fatal("host fallback absent")}
}
'''

import stage_stop_pilot_receive_v26 as rx
def instrument(body):
    txt=rx.receive(body)
    txt=once(txt,'import (\n','import (\n    "bytes"\n    "golang.org/x/sys/unix"\n')
    txt=once(txt,'case "execution.start":\n\t\treturn c.startExecution(ctx, payload)', '''case "execution.start":
        // Diagnostic image only. The duplicate call is never executed twice.
        if err:=os.WriteFile(switchGate,[]byte("1"),0600);err==nil{
            pilotGateOn.Store(1)
        }
        return c.startExecution(ctx, payload)''')
    txt=once(txt,'import (\n','import (\n    "sync/atomic"\n')
    txt=once(txt,'_, err := c.runtime.Stop(ctx, id, "runtime", reason, "safe")','''// This timer only closes the diagnostic ring. It cannot send a command.
        at:=time.Now().UnixNano()
        time.AfterFunc(120*time.Millisecond,func(){closePilotWindow(id,at)})
        _, err := c.runtime.Stop(ctx, id, "runtime", reason, "safe")''')
    return txt+'''
const switchGate = "/sys/kernel/debug/tracing/events/sched/sched_switch/enable"
var pilotGateOn atomic.Int64
type dispatchSample struct {
    previous, next, reason, ready, handoff, tid, role int64
}
func parseDispatch(line []byte) (dispatchSample,bool) {
    var row dispatchSample
    i:=bytes.Index(line,[]byte("prev_tid="))
    if i<0{return row,false}
    if count,_:=fmt.Sscanf(string(line[i:]),"prev_tid=%d next_tid=%d prev_state=%d ready_ns=%d handoff_ns=%d",&row.previous,&row.next,&row.reason,&row.ready,&row.handoff);count!=5{return row,false}
    parts:=bytes.Fields(line[:i])
    if len(parts)>0 {
        ident:=parts[0]
        if delim:=bytes.LastIndexByte(ident,'-');delim>=0 {
            row.tid,_=strconv.ParseInt(string(ident[delim+1:]),10,64)
        }
        switch {
        case bytes.HasPrefix(ident,[]byte("semantic-web")): row.role=1
        case bytes.HasPrefix(ident,[]byte("semantic-server")):row.role=2
        case bytes.HasPrefix(ident,[]byte("semantic-pilot")):row.role=3
        case bytes.HasPrefix(ident,[]byte("python")):row.role=4
        }
    }
    return row,true
}
func closePilotWindow(id string,arrival int64) {
    f:=f1Trace{"pilotSwitch",id,map[string]int64{"enabled":pilotGateOn.Load(),"arrival":arrival}}
    defer f.flush()
    f.mark("begin")
    if f.At["enabled"]!=1{return}
    if os.WriteFile(switchGate,[]byte("0"),0600)!=nil{return}
    f.mark("off")
    ts:=unix.Timespec{}
    f.mark("wall0")
    if unix.ClockGettime(unix.CLOCK_MONOTONIC,&ts)!=nil{return}
    f.mark("wall1")
    f.At["mono"]=ts.Nano()
    data,err:=os.ReadFile("/sys/kernel/debug/tracing/trace")
    if err!=nil{return}
    f.At["bytes"]=int64(len(data))
    f.At["switches"]=int64(bytes.Count(data,[]byte("prev_tid=")))
    off:=f.At["wall0"]+(f.At["wall1"]-f.At["wall0"])/2-ts.Nano()
    // Keep no payload, process name or descriptor. Map kernel IDs back
    // to exiting user tids before filtering the measured stop interval.
    owners:=make(map[int64]dispatchSample)
    var rows []dispatchSample
    for _,line:=range bytes.Split(data,[]byte{10}){
        r,ok:=parseDispatch(line)
        if !ok {continue}
        if r.tid>0 {owners[r.previous]=r}
        if f.At["oldest"]==0 || f.At["oldest"]>r.handoff{f.At["oldest"]=r.handoff}
        if r.handoff>f.At["latest"]{f.At["latest"]=r.handoff}
        if t:=r.handoff+off; t>=arrival-150000000 && t<=arrival+110000000 {rows=append(rows,r)}
    }
    n:=0
    for _,r:=range rows{
        u,ok:=owners[r.next];if !ok||u.role==0 {continue}
        if r.ready==0{f.At["withoutWake"]++;continue}
        if r.ready>r.handoff{f.At["inverted"]++;continue}
        if n>=220 {f.At["truncated"]++;continue}
        k:=strconv.Itoa(n)
        f.At["role"+k]=u.role
        f.At["tid"+k]=u.tid
        f.At["ready"+k]=r.ready+off
        f.At["handoff"+k]=r.handoff+off
        n++
    }
    f.At["samples"]=int64(n)
}
'''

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
            if part=='remote':
                body=instrument(body)
            elif part=='test':
                body+=pilot.TEST+TEST+pin.TEST+'func TestPilotDispatchWindow(t *testing.T){\n    got,ok:=parseDispatch([]byte(" semantic-pilot-427     [000] .. 5.362718: sched_switch(prev_tid=101 next_tid=122 prev_state=7 ready_ns=135637000 handoff_ns=136000000)"))\n    if !ok || got.tid!=427 || got.role!=3 || got.previous!=101 || got.next!=122 || got.handoff-got.ready!=363000 { t.Fatalf("invalid dispatch sample %+v %v",got,ok) }\n    for _,raw:=range []string{"", "sched_switch(prev_tid=1 next_tid=2 prev_state=3)", "prev_tid=7 next_tid=1 prev_state=3 ready_ns=12 handoff_ns=bad"} {\n        if _,ok:=parseDispatch([]byte(raw));ok {t.Fatal("accepted event without original timestamps")}\n    }\n}\n'
            elif part=='store':
                body=pin.store(store(pilot.store(old.use_wal(part,body))))
            else:
                body=(pilot.runtime if part=='pilot' else pilot.runner)(old.go_trace(body,part))
                if part=='pilot':
                    body=pin.runtime(body)
                    # Sample both the fallback path and the stopMu-validated path.
                    body=once(body,'    f.mark("activeCheck")','    r.samplePilotDB(f,"s1")\n    f.mark("activeCheck")')
                    body=once(body,'    f.mark("pairBegin")','    r.samplePilotDB(f,"s2")\n    f.mark("pairBegin")')
                    body=rx.timing(schedule(runtime(body)))
            local.write_text(body)
            subprocess.run(['gofmt','-w',local],check=True)
        subprocess.run(['go','test','-overlay',str(overlay),'-vet=off','-buildvcs=false','-tags=netgo,osusergo','-count=1',
                        '-run','^Test(PilotDispatchWindow|Remote.*|SinglePinStopIdentityAndFallback|StopProfileScope|StopTraceCounters|PairedStopPreservesOwnerAndTerminal|SQLiteStoreRestoresSkillCheckpointAndActionJournal|Runner.*Stop.*|DecisionStopCancelsExistingAndLateRequests)$',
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
    assert changed=={'internal/pilot/runtime.go','internal/pilot/store.go','internal/pilot/store_test.go'} and (a/'internal/pilot/remote.go').is_file(),changed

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
    assert parent['verified'] and sha(base)==parent['top_sha256']==seal['dispatch_parent'] and atomic['top_sha256']==seal['pair_parent']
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
              top_sha256=sha(image),chain=chain,pair_revision=REV,dispatch_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print(group,seal["top_sha256"][:14],flush=True)


