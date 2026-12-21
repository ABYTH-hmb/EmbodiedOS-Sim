"""Measure and raise only the admitted Studio storage thread, restore it before delivery."""
import os,sys,tempfile,hashlib,subprocess,json
from pathlib import Path
import stage_stop_trace as old
import stage_stop_update_progress_v70 as previous
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once

REV='stop-storage-nice-v72'


from stage_stop_server_update_v18b import service,handoff,store,gateway,handler,TEST,add_update,stop_update

def input_status(body):
    return once(body,'case errors.Is(err, robotdomain.ErrRequestConflict):','''case errors.Is(err, robotdomain.ErrSkillInputInvalid):
        writeError(w, http.StatusUnprocessableEntity, "ROBOT_SKILL_INPUT_INVALID", err.Error())
    case errors.Is(err, robotdomain.ErrRequestConflict):''')
def input_test(body):
    body=once(body,'import (\n','import (\n    "fmt"\n')
    return body+'''
func TestStopContractHTTPStatus(t *testing.T) {
    for _,tc:=range []struct{err error; status int; code string}{
        {fmt.Errorf("wrapped: %w",robotdomain.ErrSkillInputInvalid),422,"ROBOT_SKILL_INPUT_INVALID"},
        {robotdomain.ErrRobotBusy,409,"ROBOT_BUSY"},
        {robotdomain.ErrPilotOffline,503,"PILOT_OFFLINE"},
        {fmt.Errorf("unexpected"),500,"ROBOT_OPERATION_FAILED"},
    } {
        w:=httptest.NewRecorder()
        writeRobotError(w,tc.err)
        var out struct{Error struct{Code string}}
        if err:=json.Unmarshal(w.Body.Bytes(),&out);err!=nil || w.Code!=tc.status||out.Error.Code!=tc.code {t.Fatal("wrong status mapping",w.Code,out.Error.Code)}
    }
}
'''


def capture_conflict(text):
    left=text.index("func (s *Store) MarkExistingStop(")
    return text[:left]+'var ErrStopSnapshotChanged=fmt.Errorf("stop snapshot changed: %w",ErrNotFound)\n'+once(text[left:],'if n!=1{return ErrNotFound}', 'if n==0{return ErrStopSnapshotChanged};if n!=1{return ErrNotFound}')

def handle_conflict(text):
    start=text.index("priorStatus:=execution.Status")
    end=text.index('f1.mark("existingUpdated")',start)
    assert "s.st.MarkExistingStop(execution,priorStatus)" in text[start:end]
    return text[:start]+'''f1.mark("save")
    execution,err=stopAdmittedSnapshot(s.st,execution,s.now,&f1)
    if err!=nil{return execution,err}
    '''+text[end:]+GUARDED

GUARDED='\n// This only retries a zero-row conditional database update. Nothing has\n// been sent at that point. A real write error, missing row, or changed\n// owner must never trigger a second action.\nfunc stopAdmittedSnapshot(st *store.Store, original store.RobotExecution, now func() time.Time, f *f1Trace) (store.RobotExecution, error) {\n    current:=original\n    for attempt:=int64(1);attempt<=2;attempt++ {\n        f.At["casCount"]=attempt\n        f.At["casFrom"]=current.Revision\n        next:=current\n        next.Status="stopping"\n        next.Revision++\n        next.UpdatedAt=now().UTC()\n        err:=st.MarkExistingStop(next,current.Status)\n        if err==nil {\n            f.At["casTo"]=next.Revision\n            return next,nil\n        }\n        if err!=store.ErrStopSnapshotChanged || attempt!=1 {\n            return current,err\n        }\n        f.mark("casMiss")\n        fresh,e:=st.GetRobotExecution(original.ID)\n        if e!=nil{return current,e}\n        f.At["casOld"]=original.Revision\n        f.At["casLatest"]=fresh.Revision\n        if fresh.ID!=original.ID || fresh.ProjectID!=original.ProjectID || fresh.RobotID!=original.RobotID ||\n           fresh.WorkflowID!=original.WorkflowID || fresh.TaskID!=original.TaskID || fresh.SubtaskID!=original.SubtaskID ||\n           fresh.RunID!=original.RunID || fresh.PilotInstanceID!=original.PilotInstanceID ||\n           fresh.SkillName!=original.SkillName || fresh.SkillVersion!=original.SkillVersion ||\n           fresh.RequestKey!=original.RequestKey || fresh.RequestDigest!=original.RequestDigest ||\n           !fresh.CreatedAt.Equal(original.CreatedAt) || !reflect.DeepEqual(fresh.Input,original.Input) {\n            f.mark("casIdentityMismatch")\n            return current,store.ErrNotFound\n        }\n        if fresh.Revision<=original.Revision || !activeRobotStatus(original.Status) ||\n           !activeRobotStatus(fresh.Status) || original.Status=="stopping" || fresh.Status=="stopping" {\n            f.mark("casStateRejected")\n            return current, ErrExecutionNotActive\n        }\n        f.mark("casRefreshed")\n        current=fresh\n    }\n    return current,store.ErrStopSnapshotChanged\n}\n'
REGRESSION='\nfunc TestStopCurrentRevisionGuard(t *testing.T) {\n    st:=openRobotTestStore(t)\n    p,err:=st.CreateProject("guard-live","update revision")\n    if err!=nil {t.Fatal(err)}\n    tm:=time.Now().UTC()\n    for _,kind:=range []string{"progress","terminal","owner","stopping","sameversion","request","generation","inactive","deleted"}{\n        old:=store.RobotExecution{ID:"rex-"+kind,RobotID:"r-live",ProjectID:p.ID,RequestKey:kind,PilotInstanceID:"pilot-live",Status:"running",Revision:6,CreatedAt:tm,UpdatedAt:tm}\n        if kind!="deleted" {\n            if err:=st.SaveRobotExecution(old);err!=nil{t.Fatal(err)}\n        }\n        current:=old\n        current.Revision++\n        current.Stage="fresh-observation"\n        switch kind {\n        case "terminal":current.Status="completed"\n        case "owner":current.PilotInstanceID="replacement"\n        case "stopping":current.Status="stopping"\n        case "sameversion":current.Status="queued";current.Revision=old.Revision\n        case "request":current.RequestDigest="changed"\n        case "generation":current.CreatedAt=tm.Add(time.Hour)\n        case "inactive":current.Status="interrupted"\n        }\n        if kind!="deleted" {\n            if err:=st.SaveRobotExecution(current);err!=nil{t.Fatal(err)}\n        }\n        f:=f1Trace{"server",old.ID,map[string]int64{}}\n        apply:=func(item store.RobotExecution)(store.RobotExecution,error){\n             return stopAdmittedSnapshot(st,item,time.Now,&f)\n        }\n        updated,err:=apply(old)\n        saved,readErr:=st.GetRobotExecution(old.ID)\n        if kind=="progress" {\n            if err!=nil || readErr!=nil || saved.Status!="stopping" || saved.Revision!=8 || updated.Revision!=8 ||\n                saved.Stage!="fresh-observation" || f.At["casCount"]!=2 {t.Fatal("concurrent progress rejected",err,saved.Revision,saved.Status)}\n            touched,err:=apply(old)\n            if err==nil {t.Fatal("duplicate allowed",touched.Revision)}\n            again,e:=st.GetRobotExecution(old.ID)\n            if e!=nil||again.Revision!=8{t.Fatal("repeated write")}\n        } else {\n            if err==nil{t.Fatal(kind,"unsafe refresh")}\n            if kind=="deleted" {if readErr==nil{t.Fatal("missing row inserted")};continue}\n            if readErr!=nil || saved.Revision!=current.Revision || saved.Status!=current.Status || saved.Stage!=current.Stage {t.Fatal(kind,"record changed")}\n        }\n    }\n}\n'
def warmServer(text):
    text=once(text,'import (\n','import (\n    "unsafe"\n    "golang.org/x/sys/unix"\n')
    text=once(text,'func (f f1Trace) flush() {','func (f f1Trace) flush() {\n    if f.Part=="server" {serverStopPages.record(f)}')
    return text+'\n// Populate executable pages only. No action or framework call is made.\n// The count returned by mincore may include pages in the file cache.\ntype stopTextReceipt struct {\n    begin, end, functions, pages, before, after, applied, probeErrors, firstErr int64\n}\nvar serverStopPages stopTextReceipt\n\nfunc init() {\n    if _,err:=os.Stat("/dev/embodied");err==nil {\n        serverStopPages = touchStopCode()\n    }\n}\nfunc touchStopCode() stopTextReceipt {\n    out:=stopTextReceipt{begin:time.Now().UnixNano()}\n    size:=uintptr(os.Getpagesize())\n    seen:=make(map[uintptr]bool)\n    probe:=func(page uintptr) int64 {\n        var state byte\n        _,_,errno:=unix.Syscall(unix.SYS_MINCORE,page,size,uintptr(unsafe.Pointer(&state)))\n        runtime.KeepAlive(&state)\n        if errno!=0 {out.probeErrors++; return 0}\n        return int64(state&1)\n    }\n    for _,fn:=range []any{(*Service).Stop, (*Service).StopTarget, (*Service).sendTracked,\n        (*store.Store).GetRobotExecution, (*store.Store).LookupRobotStopTarget,\n        (*store.Store).MarkExistingStop, stopAdmittedSnapshot, activeRobotStatus,\n        wsWriteJSON, (*Service).publishExecution, (f1Trace).collectHandoff} {\n        pc:=reflect.ValueOf(fn).Pointer()\n        f:=runtime.FuncForPC(pc)\n        if f==nil || pc==0 {continue}\n        out.functions++\n        for n:=0;n<16;n++ {\n            page:=(pc/size+uintptr(n))*size\n            if n>0 {\n                next:=runtime.FuncForPC(page)\n                if next==nil || next.Entry()!=f.Entry(){break}\n            }\n            if seen[page] {continue}\n            seen[page]=true\n            out.pages++\n            out.before+=probe(page)\n            _,_,errno:=unix.Syscall(unix.SYS_MADVISE,page,size,unix.MADV_POPULATE_READ)\n            if errno!=0 {\n                if out.firstErr==0 {out.firstErr=int64(errno)}\n            }else{out.applied++}\n            out.after+=probe(page)\n        }\n    }\n    out.end=time.Now().UnixNano()\n    return out\n}\nfunc (r stopTextReceipt) record(t f1Trace) {\n    t.At["textBegin"]=r.begin\n    t.At["textEnd"]=r.end\n    t.At["textFuncs"]=r.functions\n    t.At["textPages"]=r.pages\n    t.At["textBefore"]=r.before\n    t.At["textAfter"]=r.after\n    t.At["textApplied"]=r.applied\n    t.At["textProbeErr"]=r.probeErrors\n    t.At["textErr"]=r.firstErr\n}\n'

def injectStore(text):
    return once(text,'type Store struct {','''type Store struct {
    stopStmtOnce sync.Once
    stopStmt *sql.Stmt
    stopPreparedAt int64''')

def injectExisting(text):
    pos=text.index('func (s *Store) MarkExistingStop(')
    frag=text[pos:]
    anchor='res,err:=s.db.Exec('
    left=frag.index(anchor)+len(anchor)
    right=frag.index('",',left)+1
    sql=frag[left:right]
    assert sql.startswith('"UPDATE robot_executions SET') and 'AND revision=? AND status=?' in sql
    args=frag[right+1:frag.index(')',right)].strip()
    before=anchor+frag[left:frag.index(')',right)+1]
    frag=once(frag,'item RobotExecution, prior string) error {','item RobotExecution, prior string, logs ...map[string]int64) error {')
    frag=once(frag,before,'''var trace map[string]int64
    if len(logs)>0 {trace=logs[0]}
    s.PrepareStopStatement()
    before:=s.db.Stats()
    if trace!=nil{
        trace["stopPreparedAt"]=s.stopPreparedAt
        trace["dbInUse"]=int64(before.InUse)
        trace["dbMax"]=int64(before.MaxOpenConnections)
        trace["dbWriteBegin"]=time.Now().UnixNano()
    }
    var res sql.Result
    if s.stopStmt!=nil{
        res,err=s.stopStmt.Exec('''+args+''')
    }else{
        res,err=s.db.Exec(stopUpdateSQL,'''+args+''')
    }
    if trace!=nil {
        trace["dbWriteEnd"]=time.Now().UnixNano()
        after:=s.db.Stats()
        trace["dbWaitN"]=after.WaitCount-before.WaitCount
        trace["dbWaitNS"]=int64(after.WaitDuration-before.WaitDuration)
    }''')
    return text[:pos]+'''const stopUpdateSQL = '''+sql+'''
func(s *Store) PrepareStopStatement() {
    if s==nil || s.db==nil {return}
    s.stopStmtOnce.Do(func(){
        stmt,err:=s.db.Prepare(stopUpdateSQL)
        if err==nil{
            s.stopStmt=stmt
            s.stopPreparedAt=time.Now().UnixNano()
        }
    })
}
'''+frag

def readyService(text):
    text=once(text,'func NewService(st *store.Store, events EventSink) *Service {','func NewService(st *store.Store, events EventSink) *Service {\n    st.PrepareStopStatement()')
    return once(text,'st.MarkExistingStop(next,current.Status)','st.MarkExistingStop(next,current.Status,f.At)')

def fuseRead(src):
    src=once(src,'import (\n','import (\n    "context"\n')
    pos=src.index('func (s *Store) withRobotExecutionArtifacts(')
    cut=src.index('item.ArtifactSync = nil',pos)
    return src[:cut]+'''
    return mergeStopMappings(item,mappings)
}
func mergeStopMappings(item RobotExecution,mappings []RobotArtifactMapping)(RobotExecution,error){
    '''+src[cut:]+'''
// One statement after admission. Preserve all artifact rows in rowid order.
// Never reuse the routing hint as an execution or substitute a cached state.
func(s *Store) ReadStopSnapshot(id string,t map[string]int64)(RobotExecution,error){
    var item RobotExecution
    ctx:=context.Background()
    t["snapshotBegin"]=time.Now().UnixNano()
    c,err:=s.db.Conn(ctx)
    if err!=nil{return RobotExecution{},err}
    defer c.Close()
    t["snapshotGot"]=time.Now().UnixNano()
    rows,err:=c.QueryContext(ctx,`SELECT 0 AS part,0 AS ord,body FROM robot_executions WHERE id=?
        UNION ALL SELECT 1,rowid,body FROM robot_artifact_mappings WHERE json_extract(body,'$.execution_id')=? ORDER BY part,ord`,id,id)
    if err!=nil{return RobotExecution{},err}
    defer rows.Close()
    t["snapshotQueried"]=time.Now().UnixNano()
    seen:=false
    mappings:=make([]RobotArtifactMapping,0)
    for rows.Next(){
        var part,ord int64
        var b []byte
        if err=rows.Scan(&part,&ord,&b);err!=nil{return RobotExecution{},err}
        if part==0 {
            if seen{return RobotExecution{},ErrNotFound}
            if err=json.Unmarshal(b,&item);err!=nil{return RobotExecution{},err}
            if item.ID!=id || id==""{return RobotExecution{},ErrNotFound}
            seen=true
        }else{
            if !seen{return RobotExecution{},ErrNotFound}
            var m RobotArtifactMapping
            if err=json.Unmarshal(b,&m);err!=nil{return RobotExecution{},err}
            mappings=append(mappings,m)
        }
    }
    if err=rows.Err();err!=nil{return RobotExecution{},err}
    if !seen{return RobotExecution{},ErrNotFound}
    t["snapshotRead"]=time.Now().UnixNano()
    t["snapshotMaps"]=int64(len(mappings))
    t["snapshotStatements"]=1
    return mergeStopMappings(item,mappings)
}
'''
def oneStopRead(body):
    ix=body.index('f1.mark("reload")')
    end=body.index('f1.mark("reloaded")',ix)
    return body[:ix]+once(body[ix:end],'s.st.GetRobotExecution(executionID)','s.st.ReadStopSnapshot(executionID,f1.At)')+body[end:]
joinedTest='''
func TestStopSingleSnapshot(t *testing.T){
    st:=openRobotTestStore(t)
    p,err:=st.CreateProject("one-snapshot","read-after-admission")
    if err!=nil {t.Fatal(err)}
    tm:=time.Now().UTC()
    r:=store.RobotExecution{ID:"rex-stop-all",RobotID:"r",ProjectID:p.ID,RequestKey:"snap",PilotInstanceID:"here",Status:"running",Revision:6,CreatedAt:tm,UpdatedAt:tm}
    if err=st.SaveRobotExecution(r);err!=nil{t.Fatal(err)}
    check:=func(n int64){
        before,e:=st.GetRobotExecution(r.ID)
        if e!=nil{t.Fatal(e)}
        trace:=map[string]int64{}
        snap,e:=st.ReadStopSnapshot(r.ID,trace)
        if e!=nil{t.Fatal(e)}
        a,ea:=json.Marshal(before); b,eb:=json.Marshal(snap)
        if ea!=nil || eb!=nil || string(a)!=string(b) || trace["snapshotMaps"]!=n || trace["snapshotStatements"]!=1 || trace["snapshotGot"]<trace["snapshotBegin"] {t.Fatal("snapshot mismatch",trace)}
    }
    check(0)
    for _,m:=range []store.RobotArtifactMapping{
        {PilotInstanceID:"here",LocalArtifactID:"z",ExecutionID:r.ID,ServerArtifactID:"a",Status:"synced",UpdatedAt:tm},
        {PilotInstanceID:"here",LocalArtifactID:"b",ExecutionID:r.ID,Status:"pending",UpdatedAt:tm},
        {PilotInstanceID:"elsewhere",LocalArtifactID:"x",ExecutionID:r.ID,ServerArtifactID:"x",Status:"synced",UpdatedAt:tm},
        {PilotInstanceID:"here",LocalArtifactID:"y",ExecutionID:"other",Status:"pending",UpdatedAt:tm},
    } {if e:=st.SaveRobotArtifactMapping(m);e!=nil{t.Fatal(e)}}
    check(3)
    r.Revision++;r.Status="stopped"
    if err=st.SaveRobotExecution(r);err!=nil{t.Fatal(err)}
    check(3)
    if _,e:=st.ReadStopSnapshot("other",map[string]int64{});e!=store.ErrNotFound {t.Fatal("orphan accepted",e)}
}
'''

def pairedService(src):
    pos=src.index('func (s *Service) HandlePilotEvent(')
    cut=src.index('func executionLifecycleEvent(',pos)
    check=src[pos:cut]
    check=once(check,'if err := s.st.AppendRobotExecutionEvent(event); err != nil {','''var pair *store.LiveFeedback
    if store.CanPairProgress(typ) && execution.Status=="running" {
        pair,execution,err=s.st.BeginLiveFeedback(event, execution)
        if err!=nil{return err}
        if pair!=nil{defer pair.Rollback()}
        if execution.PilotInstanceID!=pilotID{return store.ErrNotFound}
    }
    if pair==nil {
        if e:=s.st.AppendRobotExecutionEvent(event);e!=nil{return e}
    }
    if err != nil {''')
    check=once(check,'if err := s.st.SaveRobotExecution(execution); err != nil {','''if pair!=nil {
        if e:=pair.Commit(execution);e!=nil{return e}
    }else if err := s.st.SaveRobotExecution(execution); err != nil {''')
    src=src[:pos]+check+src[cut:]
    return once(src,'f1.mark("reloaded")','f1.mark("reloaded");s.st.StampLiveFeedback(executionID,f1.At)')
def pairedStore(src):
    return src+'''
// Both records become visible on the original single-connection database
// at the same durable commit. No transaction survives into event delivery.
func CanPairProgress(typ string)bool{
    return typ=="feedback.emitted"||typ=="stage.running"||typ=="action.started"
}
type LiveFeedback struct{
    kind string
    st *Store
    tx *sql.Tx
    base RobotExecution
    start int64
}
func (s *Store) BeginLiveFeedback(e RobotExecutionEvent, old RobotExecution)(*LiveFeedback,RobotExecution,error){
    if !CanPairProgress(e.Type) || old.ID=="" || old.Status!="running" || e.ExecutionID!=old.ID || old.PilotInstanceID==""{
        return nil,old,ErrNotFound
    }
    b,err:=json.Marshal(e);if err!=nil{return nil,old,err}
    start:=time.Now().UnixNano()
    tx,err:=s.db.Begin()
    if err!=nil{return nil,old,err}
    sent:=false
    defer func(){if !sent{_=tx.Rollback()}}()
    fresh,err:=scanRobotExecution(tx.QueryRow(`SELECT body FROM robot_executions WHERE id=?`,old.ID))
    if err!=nil{return nil,old,err}
    if fresh.ID!=old.ID || fresh.PilotInstanceID!=old.PilotInstanceID || fresh.RobotID!=old.RobotID || fresh.ProjectID!=old.ProjectID || fresh.RequestKey!=old.RequestKey || !fresh.CreatedAt.Equal(old.CreatedAt){return nil,old,ErrNotFound}
    if fresh.Status!=old.Status || fresh.Revision!=old.Revision || !fresh.UpdatedAt.Equal(old.UpdatedAt) {
        // Nothing was written. Late feedback must see the new status.
        if err:=tx.Rollback();err!=nil{return nil,old,err}
        again,err:=s.GetRobotExecution(old.ID)
        if err==nil && (again.ProjectID!=old.ProjectID || again.RobotID!=old.RobotID || again.ID!=old.ID || again.PilotInstanceID!=old.PilotInstanceID){err=ErrNotFound}
        return nil,again,err
    }
    _,err=tx.Exec(`INSERT INTO robot_execution_events(execution_id,sequence,body)
        VALUES(?,?,?) ON CONFLICT(execution_id,sequence) DO NOTHING`,e.ExecutionID,e.Sequence,b)
    if err!=nil{return nil,old,err}
    sent=true
    return &LiveFeedback{st:s,tx:tx,base:old,start:start,kind:e.Type},old,nil
}
func (p *LiveFeedback)Rollback(){_=p.tx.Rollback()}
func (p *LiveFeedback)Commit(r RobotExecution)error{
    old:=p.base
    if r.ID!=old.ID || r.Status!="running" || r.Revision!=old.Revision+1 || old.PilotInstanceID!=r.PilotInstanceID || r.RobotID!=old.RobotID || r.ProjectID!=old.ProjectID || r.RequestKey!=old.RequestKey{return ErrNotFound}
    body,err:=json.Marshal(r);if err!=nil{return err}
    res,err:=p.tx.Exec(`UPDATE robot_executions SET status=?,revision=?,updated_at=?,body=?,subtask_id=?
        WHERE id=? AND project_id=? AND robot_id=? AND revision=? AND status=?`,r.Status,r.Revision,r.UpdatedAt,body,r.SubtaskID,r.ID,r.ProjectID,r.RobotID,old.Revision,old.Status)
    if err!=nil{return err}
    n,err:=res.RowsAffected();if err!=nil{return err};if n!=1{return ErrNotFound}
    if err=p.tx.Commit();err!=nil{return err}
    s:=p.st
    s.fbMu.Lock()
    if s.fbID!=r.ID{s.fbID=r.ID;s.fbCount=0;s.fbStage=0;s.fbAction=0;s.fbData=0}
    s.fbCount++
    switch p.kind{case "stage.running": s.fbStage++;case "action.started":s.fbAction++;case "feedback.emitted":s.fbData++}
    s.fbRevision=r.Revision
    s.fbStart=p.start
    s.fbDone=time.Now().UnixNano()
    s.fbMu.Unlock()
    return nil
}
func(s *Store)StampLiveFeedback(id string,m map[string]int64){
    s.fbMu.Lock();defer s.fbMu.Unlock()
    m["feedbackPairs"]=0
    if id==s.fbID{
        m["feedbackPairs"]=s.fbCount
        m["progressStage"]=s.fbStage
        m["progressAction"]=s.fbAction
        m["progressFeedback"]=s.fbData
        m["feedbackRevision"]=s.fbRevision
        m["feedbackStart"]=s.fbStart
        m["feedbackDone"]=s.fbDone
    }
}
'''
pairTests='''
func TestStopPairedFeedback(t *testing.T){
    st:=openRobotTestStore(t)
    pr,e:=st.CreateProject("paired-run","progress")
    if e!=nil{t.Fatal(e)}
    tm:=time.Now().UTC()
    r:=store.RobotExecution{ID:"rex-pair",RobotID:"bot",ProjectID:pr.ID,RequestKey:"req",PilotInstanceID:"pilot",Status:"running",Revision:3,CreatedAt:tm,UpdatedAt:tm}
    if err:=st.SaveRobotExecution(r);err!=nil{t.Fatal(err)}
    ev:=store.RobotExecutionEvent{ExecutionID:r.ID,Sequence:1,Type:"feedback.emitted",CreatedAt:tm}
    p,cur,e:=st.BeginLiveFeedback(ev,r)
    if e!=nil||p==nil{t.Fatal("begin",e)}
    cur.Revision++;cur.RobotID="wrong"
    if p.Commit(cur)==nil{t.Fatal("wrong owner")}
    p.Rollback()
    rows,e:=st.ListRobotExecutionEvents(r.ID,0,10)
    if e!=nil||len(rows)!=0{t.Fatal("unpaired event leaked",e)}
    p,cur,e=st.BeginLiveFeedback(ev,r)
    if e!=nil || p==nil{t.Fatal(e)}
    cur.Revision++;cur.Stage="moving"
    if e=p.Commit(cur);e!=nil{t.Fatal(e)}
    p.Rollback()
    rows,e=st.ListRobotExecutionEvents(r.ID,0,10)
    if e!=nil||len(rows)!=1{t.Fatal("missing event",e)}
    after,e:=st.GetRobotExecution(r.ID)
    if e!=nil || after.Revision!=4 || after.Stage!="moving"{t.Fatal(e)}
    m:=map[string]int64{}
    st.StampLiveFeedback(r.ID,m)
    if m["feedbackPairs"]!=1 || m["feedbackRevision"]!=4{t.Fatal(m)}
    after.Status="stopping";after.Revision++
    if e=st.MarkExistingStop(after,"running");e!=nil{t.Fatal(e)}
    ev.Sequence++
    p,late,e:=st.BeginLiveFeedback(ev,cur)
    if e!=nil || p!=nil || late.Status!="stopping" || late.Revision!=5{t.Fatal("stale feedback",e)}
    for _,x:=range []string{"execution.terminal","skill.stop.finalized","action.terminal","agent.requested","agent.resolved","stop.outcome","skill.started",""}{
        if store.CanPairProgress(x){t.Fatal("lifecycle paired",x)}
    }
    if !store.CanPairProgress("stage.running") || !store.CanPairProgress("action.started") || m["progressFeedback"]!=1 || m["progressStage"]!=0 || m["progressAction"]!=0{t.Fatal("coverage",m)}
    ev.Type="execution.terminal"
    if p,_,e=st.BeginLiveFeedback(ev,cur);e==nil || p!=nil{t.Fatal("terminal paired")}
}
'''

def admittedScope(body):
    body=once(body,'f1.mark("reload")','''_,fromStudio:=ctx.Value(stopTargetKey{}).(stopTargetHint)
    privilege:=beginStopStorage(&f1,fromStudio && storageNative)
    defer privilege.restore()
    f1.mark("reload")''')
    body=once(body,'f1.mark("reloaded")','''f1.mark("reloaded")
    privilege.sample("afterRead")''')
    body=once(body,'f1.mark("save")','''privilege.sample("beforeWrite")
    f1.mark("save")''')
    body=once(body,'f1.mark("existingUpdated")','''f1.mark("existingUpdated")
    privilege.restore()''')
    return body+'''
var storageNative=func()bool{_,err:=os.Stat("/dev/embodied");return err==nil}()
type stopStorageBoost struct{
    trace *f1Trace
    active bool
    changed bool
    original int
}
func storageNice()int{
    n,err:=unix.Getpriority(unix.PRIO_PROCESS,0)
    if err!=nil{return 99}
    return 20-n
}
func (g *stopStorageBoost)sample(k string){
    if !g.active{return}
    a:=g.trace.At
    a["storage"+k+"TID"]=int64(unix.Gettid())
    a["storage"+k+"Wall"]=time.Now().UnixNano()
    var v unix.Timespec
    if unix.ClockGettime(unix.CLOCK_THREAD_CPUTIME_ID,&v)==nil{a["storage"+k+"CPU"]=v.Nano()}
    if unix.ClockGettime(unix.CLOCK_PROCESS_CPUTIME_ID,&v)==nil{a["storage"+k+"Process"]=v.Nano()}
}
func beginStopStorage(f *f1Trace,native bool)*stopStorageBoost{
    g:=&stopStorageBoost{trace:f}
    if !native{return g}
    runtime.LockOSThread()
    g.active=true
    g.original=storageNice()
    f.At["storageOriginal"]=int64(g.original)
    if g.original==0 && unix.Setpriority(unix.PRIO_PROCESS,0,-5)==nil{
        g.changed=true
    }
    f.At["storageActive"]=int64(storageNice())
    g.sample("begin")
    return g
}
func (g *stopStorageBoost)restore(){
    if !g.active{return}
    g.sample("finish")
    g.active=false
    a:=g.trace.At
    if g.changed && unix.Setpriority(unix.PRIO_PROCESS,0,g.original)!=nil{
        a["storageRestoreError"]=1
        return
    }
    n:=storageNice()
    a["storageRestored"]=int64(n)
    a["storageDone"]=time.Now().UnixNano()
    if n==g.original{runtime.UnlockOSThread()}else{a["storageRestoreError"]=2}
}
'''
scopeTest="""
func TestStopScopeCleanup(t *testing.T){
    f:=f1Trace{"server","s",map[string]int64{}}
    w:=beginStopStorage(&f,false)
    w.sample("afterRead");w.restore()
    if len(f.At)!=0{t.Fatal("inactive guard")}
    func(){
        a:=beginStopStorage(&f,true)
        defer a.restore()
        a.sample("afterRead")
        a.sample("beforeWrite")
        a.restore()
    }()
    x:=f.At
    if x["storageOriginal"]!=x["storageRestored"]|| x["storageDone"]==0 || x["storageRestoreError"]!=0{t.Fatal("failed cleanup",x)}
    if x["storagebeginTID"]!=x["storagefinishTID"] || x["storagefinishCPU"]<x["storagebeginCPU"] || x["storagefinishWall"]<x["storagebeginWall"]{t.Fatal("clock mismatch",x)}
    func(){a:=beginStopStorage(&f,true);defer a.restore();return}()
    if x["storageOriginal"]!=x["storageRestored"]|| x["storageRestoreError"]!=0||x["storagebeginTID"]!=x["storagefinishTID"]{t.Fatal("early return",x)}
}
"""

def build(work,folder):
    sys.path.insert(0,str(SRC))
    import prepare
    prefix=work/'ce-validation/reviews/server-baseline-v1'
    os.environ.update(GOPROXY="off",GOTOOLCHAIN="local",PATH=str(Path.home()/".local/opt/go-1.25.4/bin")+":"+str(prefix)+":"+os.environ["PATH"])
    patch=prepare.patch_semantic_sources
    def timed(tmp,component,paths,patches):
        changes={'internal/robot/service.go':lambda s:readyService(warmServer(handle_conflict(stop_update(handoff(service(s)))))),'internal/robot/gateway.go':gateway,'internal/store/robot.go':lambda s:injectExisting(capture_conflict(add_update(store(s)))),'internal/store/store.go':injectStore,
                 'internal/server/http/handlers/robots.go':lambda text:input_status(handler(text)),
                 'internal/server/http/handlers/robots_test.go':input_test,
                 'internal/robot/service_test.go':lambda s:(s if '"encoding/json"' in s else once(s,"import (\n",'import (\n\t"encoding/json"\n'))+TEST+REGRESSION+'\nfunc TestStopServerTextPages(t *testing.T){\n    r:=touchStopCode()\n    if r.functions!=11 || r.pages<=0 || r.pages>176 || r.applied!=r.pages || r.after!=r.pages || r.probeErrors!=0 || r.firstErr!=0 || r.end<r.begin { t.Fatal(r) }\n    f:=f1Trace{"server","test",map[string]int64{}}\n    r.record(f)\n    if f.At["textAfter"]!=r.applied {t.Fatal("wrong receipt")}\n    t.Log("server text pages",r.pages,r.before,r.after)\n}\n'}
        src,overlay=patch(tmp,component,tuple(dict.fromkeys((*paths,*changes))),patches)
        for path,apply in changes.items():
            local=Path(read(overlay)['Replace'][str(src/path)])
            body=apply(local.read_text())
            if path=='internal/store/robot.go':body=fuseRead(body)
            if path=='internal/robot/service.go':body=oneStopRead(body)
            if path=='internal/robot/service_test.go':body+=joinedTest
            if path=='internal/robot/service.go':body=pairedService(body)
            if path=='internal/store/robot.go':body=pairedStore(body)
            if path=='internal/store/store.go':body=once(body,'type Store struct {','type Store struct {\n    fbMu sync.Mutex; fbID string;fbCount,fbRevision,fbStart,fbDone,fbStage,fbAction,fbData int64')
            if path=='internal/robot/service_test.go':body+=pairTests
            if path=='internal/robot/service.go':body=admittedScope(body)
            if path=='internal/robot/service_test.go':body+=scopeTest
            local.write_text(body)
            subprocess.run(['gofmt','-w',local],check=True)
        subprocess.run(['go','test','-overlay',str(overlay),'-vet=off','-buildvcs=false','-tags=netgo,osusergo','-count=1',
                        '-run','^Test(RunRejectsInvalidSkillInputBeforeCreatingExecution|StopContractHTTPStatus|StopTarget.*|.*Stop.*|TerminalSnapshotCannotLoseConcurrentArtifactMappings|ConcurrentHTTPAdmissionCannotCreateTwoExecutions)$',
                        '-v','./internal/robot','./internal/store','./internal/server/http/handlers'],
                       cwd=src,env=dict(os.environ,CGO_ENABLED='1'),check=True)
        return src,overlay
    (folder/'bin').mkdir(parents=True)
    prepare.patch_semantic_sources=timed
    try:
        prepare.build_compatible_server(folder,folder,wait_for_robot=False,fresh_model_connections=True,early_eof_retry=True)
    finally:
        prepare.patch_semantic_sources=patch
    prior=work/'ce-validation/stop-progress-pair-v60/server/semantic-server-src'
    new=folder/'semantic-server-src'
    delta={str(p.relative_to(prior)) for p in prior.rglob('*.go') if sha(new/p.relative_to(prior))!=sha(p)}
    assert delta=={'internal/robot/service.go','internal/robot/service_test.go'} and (new/'internal/store/store.go').exists(),delta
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
    assert parent['verified'] and sha(base)==parent['top_sha256']==seal['storage_boost_parent'] and atomic['top_sha256']==seal['pair_parent']
    assert seal['pair_builder']==sha(Path(__file__)) and seal['pair_revision']==REV
    assert sha(image)==seal['top_sha256'] and image.stat().st_ino==seal['image_inode'] and str(image)==seal['image']
    assert seal['chain']==json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
    assert len(seal['chain'])==len(parent['chain'])==2 and seal['chain'][-1]['format']=='raw' and Path(seal['chain'][-1]['filename']).resolve()==Path(parent['chain'][-1]['filename']).resolve()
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
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","raw","-b",Path(parent["chain"][-1]["filename"]).resolve(),image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    seal=dict(parent,image=str(image),image_inode=image.stat().st_ino,bytes_allocated=image.stat().st_blocks*512,
              top_sha256=sha(image),chain=chain,pair_revision=REV,storage_boost_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print(group,seal["top_sha256"][:14],flush=True)


