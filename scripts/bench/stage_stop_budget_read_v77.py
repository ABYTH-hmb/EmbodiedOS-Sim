"""Separate the final budget read and restore timestamps. Use the direct call for accounting reads only."""
import os,sys,tempfile,hashlib,subprocess,json
from pathlib import Path
import stage_stop_trace as old
import stage_stop_snapshot_v8 as pilot
import stage_stop_joined_read_v76 as previous
import stage_stop_pilot_pin_v14 as pin
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once
REV='stop-budget-read-v77'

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
// EmbodiedDev stores registration by current thread, never by file.
// The process owns exactly one descriptor until exit. Keep per-stop
// admission, accounting and unregister on the original bound thread.
var stopProfileDevice, stopProfileOpened = func() (*os.File,int64) {
    dev,err:=os.OpenFile(pilotEmbodiedDev,os.O_RDWR,0)
    if err!=nil {return nil,0}
    return dev,time.Now().UnixNano()
}()
func reserveStopThread(f *f1Trace) func(){
    p:=newStopProfile()
    if unsafe.Sizeof(p)!=56{return nil}
    dev:=stopProfileDevice
    var temporary *os.File
    if dev==nil {
        var err error
        temporary,err=os.OpenFile(pilotEmbodiedDev,os.O_RDWR,0)
        if err!=nil { f.mark("profileUnavailable");return nil }
        dev=temporary
    } else {
        f.At["profilePreopened"]=stopProfileOpened
    }
    closeTemporary:=func(){if temporary!=nil { temporary.Close() }}
    runtime.LockOSThread()
    f.At["profileTID"]=int64(unix.Gettid())
    _,_,e:=unix.Syscall(unix.SYS_IOCTL,dev.Fd(),3,uintptr(unsafe.Pointer(&p)))
    runtime.KeepAlive(&p)
    f.At["profileRegisterErr"]=int64(e)
    if e!=0 {runtime.UnlockOSThread();closeTemporary();return nil}
    f.mark("profileRegistered")
    sample:=func(k string){
        var b stopBudget
        // Read-only, bounded accounting lookup for this locked thread.
        // Registration and policy restoration still use the scheduler-aware syscall.
        fd:=dev.Fd()
        entered:=time.Now().UnixNano()
        _,_,e:=unix.RawSyscall(unix.SYS_IOCTL,fd,10,uintptr(unsafe.Pointer(&b)))
        returned:=time.Now().UnixNano()
        f.At[k+"ReadStart"]=entered
        f.At[k+"ReadEnd"]=returned
        runtime.KeepAlive(&b)
        f.At[k+"Err"]=int64(e)
        f.At[k+"CPU"]=int64(b.CPU)
        f.At[k+"Exhaust"]=int64(b.Exhaust)
    }
    sample("profileBefore")
    return func(){
        f.mark("accountingEnter")
        sample("profileAfter")
        f.mark("accountingDone")
        f.At["profileEndTID"]=int64(unix.Gettid())
        fd:=dev.Fd()
        releaseStart:=time.Now().UnixNano()
        _,_,err:=unix.Syscall(unix.SYS_IOCTL,fd,4,0)
        releaseDone:=time.Now().UnixNano()
        f.At["releaseStart"]=releaseStart
        f.At["releaseDone"]=releaseDone
        f.At["profileReleaseErr"]=int64(err)
        if err==0 {f.mark("profileReleased")}
        closeTemporary()
        // Never return a thread with unconfirmed restoration to the pool.
        if err==0 {runtime.UnlockOSThread(); f.mark("profileUnbound")}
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

def prepareAction(text):
    # Do not change the SQL, transaction boundary or synchronous setting.
    text=once(text,'type SQLiteStore struct {',"""type actionReceipt struct { enter, marshaled, ack, size int64 }
type SQLiteStore struct {
    preparedAction *sql.Stmt
    lastReceipt atomic.Pointer[actionReceipt]
    actionSaved atomic.Int64""")
    begin=text.index('func (s *SQLiteStore) SaveAction(')
    end=text.index('\n}',begin)
    fragment=text[begin:end]
    part='_, err = s.db.Exec('
    left=fragment.index(part)
    offset=left+len(part)
    assert fragment[offset]==chr(96)
    right=fragment.index(chr(96),offset+1)+1
    sql=fragment[offset:right]
    assert 'pilot_action_journal' in sql and 'ON CONFLICT' in sql and fragment[right]==','
    fragment=once(fragment, 's.lastActionEnter.Store(time.Now().UnixNano())',
             'now:=time.Now().UnixNano();s.lastActionEnter.Store(now)')
    fragment=once(fragment,part+sql+',','marshaled:=time.Now().UnixNano()\n    _,err=s.preparedAction.Exec(')
    fragment=fragment[:fragment.rindex('return err')]+"""if err==nil{
        s.lastReceipt.Store(&actionReceipt{now,marshaled,time.Now().UnixNano(),int64(len(body))})
        s.actionSaved.Add(1)
    }
    return err"""
    text=text[:begin]+fragment+text[end:]
    pos=text.index('return store, nil',text.index('store.stopAction,prepErr=db.Prepare'))
    return text[:pos]+"""store.preparedAction,prepErr=db.Prepare("""+sql+""")
    if prepErr!=nil {
        _=store.stopSkill.Close()
        _=store.stopAction.Close()
        return nil,prepErr
    }
    """+text[pos:]

def collectAction(text):
    return once(text,'f.At[tag+"Writes"]=s.writeBusy.Load()', """f.At[tag+"Writes"]=s.writeBusy.Load()
    if tag=="s0" {
        if sample:=s.lastReceipt.Load();sample!=nil {
            f.At["actionPreparedCount"]=s.actionSaved.Load()
            f.At["actionWriteEnter"]=sample.enter
            f.At["actionMarshalEnd"]=sample.marshaled
            f.At["actionWriteAck"]=sample.ack
            f.At["actionEncodedBytes"]=sample.size
        }
    }""")


def prepareSkill(text):
    text=once(text,'type SQLiteStore struct {',"""type SQLiteStore struct {
    preparedSkill *sql.Stmt
    lastSkillWrite atomic.Pointer[actionReceipt]
    skillUpdates atomic.Int64""")
    begin=text.index('func (s *SQLiteStore) SaveSkillExecution(')
    end=text.index('\n}',begin)
    fragment=text[begin:end]
    part='_, err = s.db.Exec('
    offset=fragment.index(part)+len(part)
    assert fragment[offset]==chr(96)
    right=fragment.index(chr(96),offset+1)+1
    sql=fragment[offset:right]
    assert 'pilot_skill_executions' in sql and 'ON CONFLICT' in sql and fragment[right]==','
    assert 'WHERE pilot_skill_executions.status NOT IN' in sql and 'OR pilot_skill_executions.status=excluded.status' in sql
    fragment=once(fragment, 's.lastSkillEnter.Store(time.Now().UnixNano())',
             'now:=time.Now().UnixNano();s.lastSkillEnter.Store(now)')
    fragment=once(fragment,part+sql+',','marshaled:=time.Now().UnixNano()\n    _,err=s.preparedSkill.Exec(')
    fragment=fragment[:fragment.rindex('return err')]+"""if err==nil {
        s.lastSkillWrite.Store(&actionReceipt{now,marshaled,time.Now().UnixNano(),int64(len(body))})
        s.skillUpdates.Add(1)
    }
    return err"""
    text=text[:begin]+fragment+text[end:]
    pos=text.index('return store, nil',text.index('store.preparedAction,prepErr=db.Prepare'))
    return text[:pos]+"""store.preparedSkill,prepErr=db.Prepare("""+sql+""")
    if prepErr!=nil {
        _=store.preparedAction.Close()
        _=store.stopAction.Close()
        _=store.stopSkill.Close()
        return nil,prepErr
    }
    """+text[pos:]

def collectSkill(text):
    return once(text,'f.At[tag+"Writes"]=s.writeBusy.Load()', """f.At[tag+"Writes"]=s.writeBusy.Load()
    if tag=="s0" || tag=="s3" {
        if sample:=s.lastSkillWrite.Load();sample!=nil {
            f.At[tag+"SkillCalls"]=s.skillUpdates.Load()
            f.At[tag+"SkillBegan"]=sample.enter
            f.At[tag+"SkillEncoded"]=sample.marshaled
            f.At[tag+"SkillAck"]=sample.ack
            f.At[tag+"SkillSize"]=sample.size
        }
    }""")

def prefault(text):
    text=once(text,'import (\n','import (\n    "reflect"\n    "net/http/httptrace"\n')
    text=once(text,'func (f f1Trace) flush() {','func (f f1Trace) flush() {\n    if f.Part=="pilot" {pilotStopPages.record(f)}')
    return text+'\n// Populate executable pages only. No action or framework call is made.\n// The count returned by mincore may include pages in the file cache.\ntype stopTextReceipt struct {\n    begin, end, functions, pages, before, after, applied, probeErrors, firstErr int64\n}\nvar pilotStopPages stopTextReceipt\n\nfunc init() {\n    if _,err:=os.Stat(pilotEmbodiedDev);err==nil {\n        pilotStopPages = touchStopCode()\n    }\n}\nfunc touchStopCode() stopTextReceipt {\n    out:=stopTextReceipt{begin:time.Now().UnixNano()}\n    size:=uintptr(os.Getpagesize())\n    seen:=make(map[uintptr]bool)\n    probe:=func(page uintptr) int64 {\n        var state byte\n        _,_,errno:=unix.Syscall(unix.SYS_MINCORE,page,size,uintptr(unsafe.Pointer(&state)))\n        runtime.KeepAlive(&state)\n        if errno!=0 {out.probeErrors++; return 0}\n        return int64(state&1)\n    }\n    for _,fn:=range []any{(*SkillRuntime).Stop, (*SkillRuntime).pinActiveStop,\n        (*SQLiteStore).beginPair, (*Runner).stopRecorded, (*AbilityFrameworkClient).StopExecution,\n        (*AbilityFrameworkClient).start, (*AbilityFrameworkClient).postStart, (*AbilityFrameworkClient).post,\n        httptrace.WithClientTrace, (*pairedWrite).wrote, reserveStopThread} {\n        pc:=reflect.ValueOf(fn).Pointer()\n        f:=runtime.FuncForPC(pc)\n        if f==nil || pc==0 {continue}\n        out.functions++\n        for n:=0;n<16;n++ {\n            page:=(pc/size+uintptr(n))*size\n            if n>0 {\n                next:=runtime.FuncForPC(page)\n                if next==nil || next.Entry()!=f.Entry(){break}\n            }\n            if seen[page] {continue}\n            seen[page]=true\n            out.pages++\n            out.before+=probe(page)\n            _,_,errno:=unix.Syscall(unix.SYS_MADVISE,page,size,unix.MADV_POPULATE_READ)\n            if errno!=0 {\n                if out.firstErr==0 {out.firstErr=int64(errno)}\n            }else{out.applied++}\n            out.after+=probe(page)\n        }\n    }\n    out.end=time.Now().UnixNano()\n    return out\n}\nfunc (r stopTextReceipt) record(t f1Trace) {\n    t.At["textBegin"]=r.begin\n    t.At["textEnd"]=r.end\n    t.At["textFuncs"]=r.functions\n    t.At["textPages"]=r.pages\n    t.At["textBefore"]=r.before\n    t.At["textAfter"]=r.after\n    t.At["textApplied"]=r.applied\n    t.At["textProbeErr"]=r.probeErrors\n    t.At["textErr"]=r.firstErr\n}\n'

def measuredWrite(body):
    body=once(body,'import (\n','import (\n    "runtime"\n    "golang.org/x/sys/unix"\n')
    body=once(body,'    preparedAction *sql.Stmt','''    preparedAction *sql.Stmt
    updateRunning *sql.Stmt''')
    body=once(body,'store.preparedAction,prepErr=db.Prepare(','''store.updateRunning,prepErr=db.Prepare("UPDATE pilot_action_journal SET body=? WHERE id=? AND skill_execution_id=? AND action_key=? AND json_extract(CAST(body AS TEXT),'$.InvocationID')=? AND json_extract(CAST(body AS TEXT),'$.Status') IN ('accepted','running')")
    if prepErr!=nil{
        _=store.stopSkill.Close()
        _=store.stopAction.Close()
        return nil,prepErr
    }
    store.preparedAction,prepErr=db.Prepare(''')
    start=body.index('func (s *SQLiteStore) SaveAction(')
    end=body.index('func (s *SQLiteStore) ListActiveActions(',start)
    piece=body[start:end]
    i=piece.index('_,err=s.preparedAction.Exec(')
    j=piece.index('if err==nil{',i)
    piece=piece[:i]+'''if progressCandidate(execution,s.privateWAL){
        err=s.updateRunningAction(execution,body)
    }else{
        '''+piece[i:j]+'''
    }
    '''+piece[j:]
    return body[:start]+piece+body[end:]+'''
var managedWriter=func()bool{_,err:=os.Stat("/dev/embodied");return err==nil}()
func progressCPU()int64{
    var ts unix.Timespec
    if unix.ClockGettime(unix.CLOCK_THREAD_CPUTIME_ID,&ts)!=nil{return -1}
    return ts.Nano()
}
func progressNice()int64{
    n,err:=unix.Getpriority(unix.PRIO_PROCESS,0)
    if err!=nil{return 99}
    return int64(20-n)
}
func (p *progressWriteReceipt)enterNative(native bool){
    if !native{return}
    runtime.LockOSThread()
    p.tid=int64(unix.Gettid())
    p.initial=progressNice()
    if p.initial==0 && unix.Setpriority(unix.PRIO_PROCESS,0,-5)==nil{p.modified=1}
    p.active=progressNice()
    p.cpuStart=progressCPU()
}
func (p *progressWriteReceipt)leaveNative(){
    if p.tid==0{return}
    p.cpuEnd=progressCPU()
    p.endTid=int64(unix.Gettid())
    if p.modified==1 && unix.Setpriority(unix.PRIO_PROCESS,0,int(p.initial))!=nil{p.modified=-1}
    p.restored=progressNice()
    if p.restored==p.initial && p.modified>=0{runtime.UnlockOSThread()}
}
type progressWriteReceipt struct{
    tid,endTid,initial,modified,active,restored,cpuStart,cpuEnd int64
    action,invocation,skill string
    status ActionStatus
    done atomic.Bool
    start,finishAt,count,bytes,waitBefore,waitAfter,mode int64
}
var progressWriteLast atomic.Pointer[progressWriteReceipt]
var progressWriteCount atomic.Int64
func progressCandidate(a ActionExecution,device bool)bool{
    return device && a.Physical && a.Status==ActionRunning && a.FrameworkTaskID!="" && a.Key!="" && a.ID!="" && a.SkillExecutionID!="" && a.RobotID!="" && a.InvocationID!=""
}
func(s *SQLiteStore)updateRunningAction(a ActionExecution,b []byte)error{
    p:=&progressWriteReceipt{skill:a.SkillExecutionID,action:a.ID,invocation:a.InvocationID,status:a.Status,bytes:int64(len(b)),waitBefore:int64(s.db.Stats().WaitDuration)}
    p.enterNative(managedWriter)
    p.start=time.Now().UnixNano()
    progressWriteLast.Store(p)
    defer func(){
        p.finishAt=time.Now().UnixNano()
        p.leaveNative()
        p.waitAfter=int64(s.db.Stats().WaitDuration)
        p.done.Store(true)
    }()
    result,err:=s.updateRunning.Exec(b,a.ID,a.SkillExecutionID,a.Key,a.InvocationID)
    if err!=nil{return err}
    n,err:=result.RowsAffected()
    if err!=nil{return err}
    if n==1{
        p.mode=1
        p.count=progressWriteCount.Add(1)
        return nil
    }
    // Preserve creation for first-time callers. A conflicting or terminal
    // row must never be overwritten by an old running result.
    if n!=0{return errors.New("invalid running update count")}
    _,err=s.db.Exec("INSERT INTO pilot_action_journal(id,skill_execution_id,action_key,body) VALUES(?,?,?,?)",a.ID,a.SkillExecutionID,a.Key,b)
    if err==nil{p.mode=2}
    return err
}
func progressStamp(f f1Trace,p *progressWriteReceipt,a ActionExecution){
    if p==nil || !p.done.Load() || p.skill!=f.ID || p.action!=a.ID || p.invocation!=a.InvocationID || a.ID=="" || a.InvocationID=="" {return}
    f.At["writerMatchedAtEntry"]=1
    f.At["writerStart"]=p.start
    f.At["writerEnd"]=p.finishAt
    f.At["writerBytes"]=p.bytes
    f.At["writerMode"]=p.mode
    f.At["writerCount"]=p.count
    f.At["writerWaitNS"]=p.waitAfter-p.waitBefore
    f.At["writerTID"]=p.tid
    f.At["writerReturnTID"]=p.endTid
    f.At["writerStartNice"]=p.initial
    f.At["writerBoost"]=p.active
    f.At["writerChanged"]=p.modified
    f.At["writerRestored"]=p.restored
    f.At["writerCPUStart"]=p.cpuStart
    f.At["writerCPUEnd"]=p.cpuEnd
}
'''
priorityTests='''
func TestStopWriterScope(t *testing.T){
    guard:=&progressWriteReceipt{}
    guard.enterNative(false);guard.leaveNative()
    if guard.tid!=0{t.Fatal("inactive")}
    func(){guard.enterNative(true);defer guard.leaveNative()}()
    if guard.tid<=0 || guard.tid!=guard.endTid || guard.restored!=guard.initial || guard.cpuStart<0 || guard.cpuEnd<guard.cpuStart{t.Fatal("writer thread not restored")}
    path:=filepath.Join(t.TempDir(),"narrow.db")
    db,err:=sql.Open("sqlite",path)
    if err!=nil{t.Fatal(err)}
    defer db.Close()
    s,err:=NewSQLiteStore(db)
    if err!=nil{t.Fatal(err)}
    a:=ActionExecution{ID:"p",RobotID:"bot",InvocationID:"iv",SkillExecutionID:"sk",Key:"key",Physical:true,Status:ActionAccepted}
    if progressCandidate(a,true){t.Fatal("accepted")}
    if err=s.SaveAction(a);err!=nil{t.Fatal(err)}
    a.Status=ActionRunning
    if progressCandidate(a,true){t.Fatal("unbound action must use original path")}
    a.FrameworkTaskID="fw-task"
    if !progressCandidate(a,true)||progressCandidate(a,false){t.Fatal("selection")}
    a.FeedbackCursor=3
    if err=s.SaveAction(a);err!=nil{t.Fatal(err)}
    saved:=progressWriteLast.Load()
    defer progressWriteLast.Store(nil)
    if !saved.done.Load() || saved.mode!=1{t.Fatal("did not update")}
    f:=f1Trace{"pilot","sk",map[string]int64{}}
    b:=a;b.InvocationID="other"
    progressStamp(f,saved,b)
    if len(f.At)!=0||s.SaveAction(b)==nil{t.Fatal("wrong invocation accepted")}
    b=a;b.Key="other";if s.SaveAction(b)==nil{t.Fatal("wrong key")}
    b=a;b.SkillExecutionID="other";if s.SaveAction(b)==nil{t.Fatal("wrong skill")}
    progressStamp(f,saved,a)
    if f.At["writerMode"]!=1||f.At["writerCount"]<1{t.Fatal(f)}
    back,err:=s.GetActionByID(a.ID)
    if err!=nil||back.FeedbackCursor!=3||back.InvocationID!=a.InvocationID{t.Fatal(err)}
    b=a;b.Status=ActionStopped
    if err=s.SaveAction(b);err!=nil{t.Fatal(err)}
    if s.SaveAction(a)==nil{t.Fatal("terminal overwritten")}
    if back,err=s.GetActionByID(b.ID);err!=nil||back.Status!=ActionStopped{t.Fatal("terminal changed")}
    a.ID="fresh";a.Key="fresh";a.InvocationID="next"
    if err=s.SaveAction(a);err!=nil||progressWriteLast.Load().mode!=2{t.Fatal("first insertion",err)}
    if err=db.Close();err!=nil{t.Fatal(err)}
    again,err:=sql.Open("sqlite",path)
    if err!=nil{t.Fatal(err)}
    defer again.Close()
    other,err:=NewSQLiteStore(again)
    if err!=nil{t.Fatal(err)}
    if back,err=other.GetActionByID("p");err!=nil||back.Status!=ActionStopped{t.Fatal("durable terminal",err)}
}
'''

def joined_read(body):
    old="SELECT body FROM pilot_skill_executions WHERE id=?1 AND status=?2`"
    body=once(body,old,"""SELECT s.body, a.body, a.action_key
FROM pilot_skill_executions AS s JOIN pilot_action_journal AS a
 ON a.skill_execution_id=s.id
WHERE s.id=?1 AND s.status=?2 AND a.id=?3 AND a.skill_execution_id=?1`""")
    start=body.index('    err=tx.Stmt(s.stopSkill).QueryRow(skill.ID,SkillRunning).Scan(&originalSkill)')
    end=body.index('    second:=time.Now().UnixNano()', start)+len('    second:=time.Now().UnixNano()')
    assert body[start:end].count('tx.Stmt(')==2
    # Both rows are returned by one scan. There is no inter-row timing interval.
    body=body[:start]+"""    var key string
    scanStart:=progressCPU()
    err=tx.Stmt(s.stopSkill).QueryRow(skill.ID,SkillRunning,id).Scan(&originalSkill,&originalAction,&key)
    if err!=nil {return none}
    first:=time.Now().UnixNano()
    second:=first
    scanCPU:=progressCPU()-scanStart
"""+body[end:]
    body=once(body,'type pairedWrite struct {','type pairedWrite struct {\n    scanCPU int64')
    body=once(body,'w:=&pairedWrite{pinnedSkill:latest,','w:=&pairedWrite{scanCPU:scanCPU,pinnedSkill:latest,')
    return body

JOINTEST="""
func TestStopOneRead(t *testing.T) {
    db,err:=sql.Open("sqlite",filepath.Join(t.TempDir(),"read.db"))
    if err!=nil{t.Fatal(err)}
    defer db.Close()
    db.SetMaxOpenConns(1)
    s,err:=NewSQLiteStore(db)
    if err!=nil{t.Fatal(err)}
    for _,id:=range []string{"left","right"}{
        sk:=SkillExecution{ID:id,RobotID:"r",Status:SkillRunning}
        if err:=s.SaveSkillExecution(sk);err!=nil{t.Fatal(err)}
    }
    act:=ActionExecution{ID:"a",SkillExecutionID:"left",Key:"move",Status:ActionRunning,Physical:true,RobotID:"r",InstanceID:"i",InvocationID:"abc"}
    if err:=s.SaveAction(act);err!=nil{t.Fatal(err)}
    check:=func(id,key string,ok bool){
        t.Helper()
        var x,y,ox,oy []byte
        var k,original string
        err:=s.stopSkill.QueryRow(id,SkillRunning,key).Scan(&x,&y,&k)
        if !ok {
            if err!=sql.ErrNoRows {t.Fatalf("invalid tuple %s %s: %v",id,key,err)}
            return
        }
        if err!=nil{t.Fatal(err)}
        if db.QueryRow("SELECT body FROM pilot_skill_executions WHERE id=? AND status=?",id,SkillRunning).Scan(&ox)!=nil ||
           db.QueryRow("SELECT body,action_key FROM pilot_action_journal WHERE id=? AND skill_execution_id=?",key,id).Scan(&oy,&original)!=nil ||
           string(x)!=string(ox) || string(y)!=string(oy) || original!=k || k!="move" {t.Fatal("row identity or bytes changed")}
    }
    check("left","a",true)
    check("left","unknown",false)
    check("right","a",false)
    check("missing","a",false)
    if _,err=db.Exec("UPDATE pilot_skill_executions SET status='completed' WHERE id='left'");err!=nil{t.Fatal(err)}
    check("left","a",false)
}
"""

def build(work,folder):
    sys.path.insert(0,str(SRC))
    import prepare
    prefix=work/'ce-validation/reviews/server-baseline-v1'
    os.environ.update(GOPROXY="off",GOTOOLCHAIN="local",PATH=str(Path.home()/".local/opt/go-1.25.4/bin")+":"+str(prefix)+":"+os.environ["PATH"])
    patch=prepare.patch_semantic_sources
    def timed(tmp, component, paths, patches):
        changes={"internal/pilot/runner.go":"runner", "internal/pilot/runtime.go":"pilot",
                 "internal/pilot/store.go":"store","internal/pilot/store_test.go":"test"}
        src, overlay=patch(tmp,component,tuple(dict.fromkeys((*paths,*changes))),patches)
        for path,part in changes.items():
            local=Path(read(overlay)["Replace"][str(src/path)])
            body=local.read_text()
            if part=='test':
                body+=pilot.TEST+TEST+pin.TEST+'\nfunc TestStopTextPages(t *testing.T){\n    r:=touchStopCode()\n    if r.functions!=11 || r.pages<=0 || r.pages>176 || r.applied!=r.pages || r.after!=r.pages || r.probeErrors!=0 || r.firstErr!=0 || r.end<r.begin { t.Fatal(r) }\n    f:=f1Trace{"pilot","test",map[string]int64{}}\n    r.record(f)\n    if f.At["textAfter"]!=r.applied {t.Fatal("wrong receipt")}\n    t.Log("text pages",r.pages,r.before,r.after)\n}\n'
            elif part=='store':
                body=prepareSkill(prepareAction(pin.store(store(pilot.store(old.use_wal(part,body))))))
            else:
                body=(pilot.runtime if part=='pilot' else pilot.runner)(old.go_trace(body,part))
                if part=='pilot':
                    body=pin.runtime(body)
                    # Sample both the fallback path and the stopMu-validated path.
                    body=once(body,'    f.mark("activeCheck")','    r.samplePilotDB(f,"s1")\n    f.mark("activeCheck")')
                    body=once(body,'    f.mark("pairBegin")','    r.samplePilotDB(f,"s2")\n    f.mark("pairBegin")')
                    body=prefault(collectSkill(collectAction(schedule(runtime(body)))))
            if part=='pilot':
                body=once(body,'f1.mark("entry")','writerAtEntry:=progressWriteLast.Load();f1.mark("entry")')
                body=once(body,'var stopping *pairedWrite','var stopping *pairedWrite;defer func(){if stopping!=nil{progressStamp(f1,writerAtEntry,stopping.action)}}()')
            if part=='store':body=joined_read(measuredWrite(body))
            if part=='test':body+=JOINTEST
            if part=='pilot':
                body=once(body,'f1.At["actionReturned"]=stopping.second','f1.At["actionReturned"]=stopping.second;f1.At["oneQuery"]=1;f1.At["queryCPU"]=stopping.scanCPU')
            if part=='test':body+=priorityTests
            local.write_text(body)
            subprocess.run(['gofmt','-w',local],check=True)
        subprocess.run(['go','test','-overlay',str(overlay),'-vet=off','-buildvcs=false','-tags=netgo,osusergo','-count=1',
                        '-run','^Test(StopOneRead|SinglePinStopIdentityAndFallback|StopTextPages|StopWriterScope|StopProfileScope|StopTraceCounters|PairedStopPreservesOwnerAndTerminal|SQLiteStoreRestoresSkillCheckpointAndActionJournal|Runner.*Stop.*|DecisionStopCancelsExistingAndLateRequests)$',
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
    prior=work/'ce-validation'/'stop-joined-read-v76'/'pilot/semantic-pilot-src'
    changed={str(p.relative_to(prior))for p in prior.rglob('*.go')if sha(a/p.relative_to(prior))!=sha(p)}
    assert changed=={'internal/pilot/runtime.go'},changed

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
    assert parent['verified'] and sha(base)==parent['top_sha256']==seal['budget_read_parent'] and atomic['top_sha256']==seal['pair_parent']
    assert seal['pair_builder']==sha(Path(__file__)) and seal['pair_revision']==REV
    assert sha(image)==seal['top_sha256'] and image.stat().st_ino==seal['image_inode'] and str(image)==seal['image']
    assert seal['chain']==json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
    assert len(seal['chain'])==len(parent['chain'])==2 and seal['chain'][-1]['format']=='raw' and Path(seal['chain'][-1]['filename']).resolve()==Path(parent['chain'][-1]['filename']).resolve()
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
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","raw","-b",Path(parent["chain"][-1]["filename"]).resolve(),image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    seal=dict(parent,image=str(image),image_inode=image.stat().st_ino,bytes_allocated=image.stat().st_blocks*512,
              top_sha256=sha(image),chain=chain,pair_revision=REV,budget_read_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print(group,seal["top_sha256"][:14],flush=True)


