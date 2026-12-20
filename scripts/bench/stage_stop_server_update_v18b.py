"""Guarded update for an already admitted stop. Parent v11. Same durable commit before send."""
import os,sys,tempfile,hashlib,subprocess,json
from pathlib import Path
import stage_stop_trace as old
import stage_stop_wire_v11 as previous
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once

REV='stop-server-update-v18b'


def handler(body):
    if '\t"time"' not in body:
        body=once(body,'import (\n','import (\n\t"time"\n')
    i=body.index('func (h *RobotsHandler) HandleStopExecution(')
    j=body.index('\n}',i)
    part=body[i:j]
    assert '!h.projectOwned(r, item.ProjectID)' in part
    part=once(part,'item, err := h.st.GetRobotExecution(chi.URLParam(r, "execution_id"))','''entered:=time.Now().UnixNano()
    item,err:=h.st.LookupRobotStopTarget(chi.URLParam(r,"execution_id"))
    located:=time.Now().UnixNano()''')
    part=once(part,'var request struct {','authorized:=time.Now().UnixNano()\n    var request struct {')
    part=once(part,'h.service.Stop(r.Context(), item.ProjectID, item.ID, request.Reason)',
              'h.service.StopTarget(r.Context(),item,request.Reason,entered,located,authorized)')
    return body[:i]+part+body[j:]


def store(body):
    return body+'''
// LookupRobotStopTarget loads routing fields only, never status or permission.
// The HTTP handler must authorize the project. Service.Stop performs a fresh
// read of the complete execution under robot admission before acting.
type RobotStopTarget struct{ ID,ProjectID,RobotID string }
func (s *Store) LookupRobotStopTarget(id string) (RobotStopTarget,error) {
    var t RobotStopTarget
    err:=s.db.QueryRow("SELECT id,project_id,robot_id FROM robot_executions WHERE id=?",id).Scan(&t.ID,&t.ProjectID,&t.RobotID)
    if errors.Is(err,sql.ErrNoRows){return RobotStopTarget{},ErrNotFound}
    if err!=nil {return RobotStopTarget{},err}
    if t.ID!=id || id=="" || t.ProjectID=="" || t.RobotID=="" {return RobotStopTarget{},ErrNotFound}
    return t,nil
}
'''



def handoff(body):
    body=once(body,'import (\n','import (\n\t"runtime"\n')
    body=once(body,'type PilotCommand struct {','''type stopFrame struct {
    dequeued, written int64
    success bool
}
type stopHandoff struct {
    frame chan stopFrame
    ack chan int64
}
// This field remains server-local. No change to the Pilot protocol.
type PilotCommand struct {
    handoff *stopHandoff''')
    marker='func (s *Service) sendCommand(pilotID, typ string, payload any) (string, error) {'
    i=body.index(marker);j=body.index('\n}',i)
    part=body[i:j].replace(marker,marker+'''
    return s.sendTracked(pilotID,typ,payload,nil)
}
func (s *Service) sendTracked(pilotID,typ string,payload any,h *stopHandoff) (string,error) {''')
    body=body[:i]+once(part,'command := PilotCommand{Type: typ,','command := PilotCommand{handoff:h, Type: typ,')+body[j:]
    body=once(body,'\tif pending.Result != nil {','''    if h:=pending.Command.handoff; h!=nil {
        select { case h.ack<-time.Now().UnixNano(): default: }
    }
\tif pending.Result != nil {''')
    body=once(body,'\tdefer f1.flush()','''    var sent *stopHandoff
    defer func(){
        // Capture handler-return time here, not when the instrumentation is
        // persisted. The HTTP and WS handlers never wait for trace collection.
        f1.mark("return")
        if sent==nil { f1.flush(); return }
        go f1.collectHandoff(sent)
    }()''')
    body=once(body,'    f.mark("return")','    if _,ok:=f.At["return"]; !ok {f.mark("return")}')
    body=once(body,'\t_, err = s.sendCommand(execution.PilotInstanceID, "execution.stop", map[string]any{"execution_id": execution.ID, "reason": reason})','''    if _,ok:=ctx.Value(stopTargetKey{}).(stopTargetHint);ok {
        sent=&stopHandoff{frame:make(chan stopFrame,1),ack:make(chan int64,1)}
    }
    _,err=s.sendTracked(execution.PilotInstanceID,"execution.stop",map[string]any{"execution_id":execution.ID,"reason":reason},sent)
    if err!=nil {sent=nil} else if sent!=nil {
        f1.mark("queued")
        // Leave the existing FIFO and pending-command record intact. Give
        // the unblocked socket writer the turn before publishing UI events.
        runtime.Gosched()
        f1.mark("resumed")
    }''')
    return body+'''
func (f f1Trace) collectHandoff(h *stopHandoff) {
    // This is an observer only. The original stop, terminal, HTTP and
    // physics timers are never changed and no command can be sent here.
    defer f.flush()
    timer:=time.NewTimer(2*time.Second)
    defer timer.Stop()
    select {
    case frame:=<-h.frame:
        f.At["writerDequeued"]=frame.dequeued
        if !frame.success {f.At["wireError"]=frame.written;return}
        f.At["wireWritten"]=frame.written
    case <-timer.C:f.mark("wireUnobserved");return
    }
    select {
    case t:=<-h.ack:f.At["wireAck"]=t
    case <-timer.C:f.mark("ackUnobserved")
    }
}
'''


def gateway(body):
    body=once(body,'case command := <-commands:','''case command := <-commands:
                var stamp int64
                if command.handoff!=nil {stamp=time.Now().UnixNano()}''')
    return once(body,'err := wsWriteJSON(writeCtx, conn, command)','''err := wsWriteJSON(writeCtx, conn, command)
                if command.handoff!=nil {
                    command.handoff.frame<-stopFrame{dequeued:stamp,written:time.Now().UnixNano(),success:err==nil}
                }''')

def service(body):
    body=old.go_trace(body,'server')
    i=body.index('func (s *Service) Stop(')
    j=body.index('\n}',i)
    part=body[i:j]
    a=part.index('\texecution, err := s.st.GetRobotExecution(executionID)')
    b=part.index('\tadmission := s.robotAdmission(',a)
    part=part[:a]+'''    var execution store.RobotExecution
    var err error
    if hint,ok:=ctx.Value(stopTargetKey{}).(stopTargetHint);ok {
        t:=hint.target
        if t.ID!=executionID || t.ProjectID!=projectID || t.RobotID=="" || t.ID=="" || projectID=="" {
            return store.RobotExecution{},store.ErrNotFound
        }
        f1.At["httpEnter"]=hint.entered
        f1.At["targetLocated"]=hint.located
        f1.At["projectAuthorized"]=hint.authorized
        execution.RobotID=t.RobotID
    } else {
'''+part[a:b].replace('execution, err :=','execution, err =')+'''    }
    admittedRobot:=execution.RobotID
    f1.mark("admissionStart")
'''+part[b:]
    cut=part.index('defer admission.Unlock()')
    part=part[:cut]+once(part[cut:],'execution, err = s.st.GetRobotExecution(executionID)\n\tif err != nil {',
              '''f1.mark("reload")
    execution, err = s.st.GetRobotExecution(executionID)
    f1.mark("reloaded")
    if err != nil {''')
    part=once(part,'if !activeRobotStatus(execution.Status) {','''if execution.ID!=executionID || execution.RobotID!=admittedRobot ||
        (projectID!="" && execution.ProjectID!=projectID) {
        return store.RobotExecution{},store.ErrNotFound
    }
    f1.mark("identityConfirmed")
    if !activeRobotStatus(execution.Status) {''')
    return body[:i]+part+body[j:]+'''
type stopTargetKey struct{}
type stopTargetHint struct{
    target store.RobotStopTarget
    entered,located,authorized int64
}
// StopTarget is used only after projectOwned in the HTTP handler. It never
// supplies live status or a Pilot binding. Stop reads both after admission.
func (s *Service) StopTarget(ctx context.Context,t store.RobotStopTarget,reason string,entered,located,authorized int64) (store.RobotExecution,error) {
    ctx=context.WithValue(ctx,stopTargetKey{},stopTargetHint{t,entered,located,authorized})
    return s.Stop(ctx,t.ProjectID,t.ID,reason)
}
'''


TEST='''
func TestStopFIFOHandoffLeavesWireFormatAlone(t *testing.T) {
    h:=&stopHandoff{frame:make(chan stopFrame,1),ack:make(chan int64,1)}
    c:=PilotCommand{Type:"execution.stop",CommandID:"cmd-one",Payload:map[string]any{"execution_id":"rex-1"}}
    before,e:=json.Marshal(c)
    if e!=nil {t.Fatal(e)}
    c.handoff=h
    after,e:=json.Marshal(c)
    if e!=nil || string(before)!=string(after) { t.Fatal("local observer leaked into wire format") }
    service:=NewService(openRobotTestStore(t),nil)
    service.commands[c.CommandID]=pendingCommand{PilotInstanceID:"p",Command:c}
    if err:=service.HandleCommandAck("p",c.CommandID,true,"");err!=nil { t.Fatal(err) }
    select{case stamp:=<-h.ack:if stamp<=0 {t.Fatal("missing stamp")};default:t.Fatal("missing ack")}
    if err:=service.HandleCommandAck("p",c.CommandID,true,"");err==nil {t.Fatal("duplicate ack accepted")}
}
func TestStopTargetRechecksRobotAndTerminal(t *testing.T) {
    st:=openRobotTestStore(t)
    p,err:=st.CreateProject("stop-owner","stop test")
    if err!=nil { t.Fatal(err) }
    s:=NewService(st,nil)
    tm:=time.Now().UTC()
    r:=store.RobotExecution{ID:"rex-stop-guard",RobotID:"r-a",ProjectID:p.ID,RequestKey:"a",PilotInstanceID:"pilot-a",Status:"running",Revision:1,CreatedAt:tm,UpdatedAt:tm}
    if err:=st.SaveRobotExecution(r);err!=nil{t.Fatal(err)}
    target,err:=st.LookupRobotStopTarget(r.ID)
    if err!=nil || target.ID!=r.ID || target.ProjectID!=r.ProjectID || target.RobotID!=r.RobotID {t.Fatal("target lookup")}
    if _,err:=st.LookupRobotStopTarget("unknown");err!=store.ErrNotFound { t.Fatal("unknown id") }
    for _,bad:=range []store.RobotStopTarget{
        {ID:r.ID,ProjectID:p.ID,RobotID:"different"},
        {ID:r.ID,ProjectID:"other",RobotID:r.RobotID},
        {ID:r.ID,ProjectID:"",RobotID:r.RobotID},
    }{
        if _,err:=s.StopTarget(context.Background(),bad,"guard",1,2,3);err!=store.ErrNotFound {t.Fatal("identity guard",err)}
    }
    cur,err:=st.GetRobotExecution(r.ID)
    if err!=nil || cur.Revision!=1 || cur.Status!="running"{t.Fatal("unexpected change")}
    r.Status="completed"
    r.Revision++
    if err:=st.SaveRobotExecution(r);err!=nil{t.Fatal(err)}
    if _,err:=s.StopTarget(context.Background(),target,"late",1,2,3);err!=ErrExecutionNotActive{t.Fatal("terminal regression",err)}
    cur,err=st.GetRobotExecution(r.ID)
    if err!=nil || cur.Revision!=2 || cur.Status!="completed"{t.Fatal("late stop changed terminal")}
}
'''



def add_update(body):
    return body+'''
// Stop is always for an existing row whose identity has already been checked.
// Keep the same serialized body and SQLite durability. Do not resurrect an old
// or removed execution on a concurrent status change.
func (s *Store) MarkExistingStop(item RobotExecution, prior string) error {
    if item.Status!="stopping" || item.ID=="" || item.ProjectID=="" || item.RobotID=="" || prior=="" {return ErrNotFound}
    body,err:=json.Marshal(item)
    if err!=nil{return err}
    res,err:=s.db.Exec("UPDATE robot_executions SET status=?,revision=?,updated_at=?,body=? WHERE id=? AND project_id=? AND robot_id=? AND revision=? AND status=?",
        item.Status,item.Revision,item.UpdatedAt,body,item.ID,item.ProjectID,item.RobotID,item.Revision-1,prior)
    if err!=nil{return err}
    n,err:=res.RowsAffected()
    if err!=nil{return err}
    if n!=1{return ErrNotFound}
    return nil
}
'''

def stop_update(body):
    i=body.index('func (s *Service) Stop(')
    j=body.index('\n}',i)
    part=once(body[i:j],'f1.mark("save")','''priorStatus:=execution.Status
    f1.mark("save")''')
    part=once(part,'if err := s.st.SaveRobotExecution(execution)','if err := s.st.MarkExistingStop(execution,priorStatus)')
    part=once(part,'f1.mark("send")','''f1.mark("existingUpdated")
    f1.mark("send")''')
    return body[:i]+part+body[j:]

TEST+='''
func TestStopExistingGuardAndReadback(t *testing.T) {
    st:=openRobotTestStore(t)
    p,err:=st.CreateProject("stop-live","stop revision")
    if err!=nil {t.Fatal(err)}
    tm:=time.Now().UTC()
    r:=store.RobotExecution{ID:"rex-stop-update",RobotID:"r-live",ProjectID:p.ID,RequestKey:"one",PilotInstanceID:"pilot-live",Status:"running",Revision:6,CreatedAt:tm,UpdatedAt:tm}
    if err:=st.SaveRobotExecution(r);err!=nil{t.Fatal(err)}
    r.Status="stopping";r.Revision++
    stale:=r;stale.Revision++
    if st.MarkExistingStop(stale,"running")==nil {t.Fatal("stale revision")}
    stale=r;stale.RobotID="wrong"
    if st.MarkExistingStop(stale,"running")==nil {t.Fatal("wrong robot")}
    if st.MarkExistingStop(r,"accepted")==nil {t.Fatal("wrong prior")}
    if err:=st.MarkExistingStop(r,"running");err!=nil{t.Fatal(err)}
    if st.MarkExistingStop(r,"running")==nil {t.Fatal("duplicate overwrite")}
    now,err:=st.GetRobotExecution(r.ID)
    if err!=nil||now.Status!="stopping"||now.Revision!=7||now.PilotInstanceID!=r.PilotInstanceID||now.RequestKey!=r.RequestKey{t.Fatal("stop readback")}
    now.Status="completed";now.Revision++
    if err:=st.SaveRobotExecution(now);err!=nil{t.Fatal(err)}
    if st.MarkExistingStop(r,"running")==nil {t.Fatal("overwrote terminal")}
}
'''

def build(work,folder):
    sys.path.insert(0,str(SRC))
    import prepare
    prefix=work/'ce-validation/reviews/server-baseline-v1'
    os.environ.update(GOPROXY="off",GOTOOLCHAIN="local",PATH=str(Path.home()/".local/opt/go-1.25.4/bin")+":"+str(prefix)+":"+os.environ["PATH"])
    patch=prepare.patch_semantic_sources
    def timed(tmp,component,paths,patches):
        changes={'internal/robot/service.go':lambda s:stop_update(handoff(service(s))),'internal/robot/gateway.go':gateway,'internal/store/robot.go':lambda s:add_update(store(s)),
                 'internal/server/http/handlers/robots.go':handler,
                 'internal/robot/service_test.go':lambda s:(s if '"encoding/json"' in s else once(s,"import (\n",'import (\n\t"encoding/json"\n'))+TEST}
        src,overlay=patch(tmp,component,tuple(dict.fromkeys((*paths,*changes))),patches)
        for path,apply in changes.items():
            local=Path(read(overlay)['Replace'][str(src/path)])
            local.write_text(apply(local.read_text()))
            subprocess.run(['gofmt','-w',local],check=True)
        subprocess.run(['go','test','-overlay',str(overlay),'-vet=off','-buildvcs=false','-tags=netgo,osusergo','-count=1',
                        '-run','^Test(StopTarget.*|.*Stop.*|TerminalSnapshotCannotLoseConcurrentArtifactMappings|ConcurrentHTTPAdmissionCannotCreateTwoExecutions)$',
                        '-v','./internal/robot','./internal/store','./internal/server/http/handlers'],
                       cwd=src,env=dict(os.environ,CGO_ENABLED='1'),check=True)
        return src,overlay
    (folder/'bin').mkdir(parents=True)
    prepare.patch_semantic_sources=timed
    try:
        prepare.build_compatible_server(folder,folder,wait_for_robot=False,fresh_model_connections=True,early_eof_retry=True)
    finally:
        prepare.patch_semantic_sources=patch
    print('server',sha(folder/'bin/semantic-server'),flush=True)


def verify(work,group,parent):
    assert group=="joint"
    dest=work.resolve()/'ce-validation'/REV/group
    seal=read(dest/'seal.json')
    image=dest/'seed.img'
    atomic=parent
    parent=previous.verify(work,group,atomic)
    base=Path(parent['image'])
    name='semantic-server'
    assert atomic==read(dest.parents[1]/old.ATOMIC_REV/group/'seal.json')
    assert parent['verified'] and sha(base)==parent['top_sha256']==seal['server_update_parent'] and atomic['top_sha256']==seal['pair_parent']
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
              top_sha256=sha(image),chain=chain,pair_revision=REV,server_update_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print(group,seal["top_sha256"][:14],flush=True)


if __name__=='__main__':
    os.umask(0o077)
    w=Path(sys.argv[1]).resolve()
    target=w/'ce-validation'/REV
    assert (w/'ce-validation/reviews/matched-empty-stop-v10/failure-01-reconciled.json').is_file()
    build(w,target/'server')
    for group in ('independent','joint'):
        stage(w,group)
