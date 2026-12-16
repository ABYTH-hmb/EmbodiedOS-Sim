"""F stop qualification. Pin the running snapshot without an eager dirty page.
Keep the shared server database unchanged. Validate EXCLUSIVE, WAL and FULL.
Give the ability the first CPU window after handoff. Persist at the checked
stop reply or on an error/guard. Preserve the single writer and FULL join.
Only remote safe stops are eligible. The server has already persisted STOPPING.
No local completion/ack until local commits and original physical evidence.
Build a child of the paired sealed images. No edits to qualified artifacts.
"""
import sys, os, hashlib, subprocess, tempfile, json
from pathlib import Path
import stage_stop_trace as old
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once
REV='stop-snapshot-v8'


def runtime(body):
    # The only decisive read on active skills must occur after taking stopMu.
    start=body.index('func (r *SkillRuntime) Stop(')
    a=body.index('\texecution, err := r.store.GetSkillExecution(executionID)',start)
    b=body.index('\tactive := r.getActive(executionID)',a)
    c=body.index('\tif active != nil {',b)
    initial=body[a:b].replace('execution, err :=','execution, err =')
    body=body[:a]+body[b:c]+'''    var execution SkillExecution
    var err error
    if active == nil {
        f1.mark("inactive")
'''+initial+'''        active = r.getActive(executionID)
    }
'''+body[c:]
    a=body.index('\tactive.stopMu.Lock()',start)
    b=body.index('\tif active == nil {',a)
    chunk=body[a:b].replace('active.stopMu.Lock()', 'f1.mark("lock")\n        active.stopMu.Lock()\n        f1.mark("locked")')
    body=body[:a]+chunk+body[b:]
    a=body.index('\t_ = r.store.SaveSkillExecution(execution)',body.index('f1.mark("save")',start))
    b=body.index('\n',a)
    body=body[:a]+'''    var stopping *pairedWrite
    f1.mark("activeCheck")
    if store, ok := r.store.(*SQLiteStore); ok && r.runner != nil && r.runner.journal == store {
        if store.privateWAL { f1.mark("privateWALFull") }
        active.mu.Lock()
        var single string
        if len(active.actions)==1 {
            for _, id := range active.actions { single=id }
        }
        active.mu.Unlock()
        f1.mark("ownerCheck")
        if single!="" && r.runner.physicalOwner(execution.RobotID)==single {
            f1.mark("pairBegin")
            stopping=store.beginPair(execution,single,source=="runtime" && mode=="safe")
            if stopping!=nil {
                f1.At["pairTx"]=stopping.begun
                f1.At["skillPinned"]=stopping.first
                f1.At["actionReturned"]=stopping.second
                f1.mark("pairPrepared")
                defer func(){
                    if stopping.wait()==nil {
                        f1.At["pairCommit"]=stopping.at
                        f1.At["commitStart"]=stopping.started
                        f1.At[stopping.trigger]=stopping.fired
                        if t:=stopping.sent.Load(); t!=0 { f1.At["requestWritten"]=t }
                        if t:=stopping.accepted.Load(); t!=0 { f1.At["firstResponseByte"]=t }
                    }
                }()
            }
        }
    }
    if stopping==nil {
        f1.mark("ordinary")
        _ = r.store.SaveSkillExecution(execution)
    }'''+body[b:]
    # Always join, even if the action concluded during the stop.
    body=once(body,'\toutcome, err := worker.Stop(ctx, map[string]any{','''    if stopping!=nil {
        if err:=stopping.wait(); err!=nil {
            execution.Status=SkillInterrupted
            execution.Error=map[string]any{"code":"STOP_COMMIT_UNCONFIRMED","message":err.Error()}
            execution.UpdatedAt=r.now()
            _=r.store.SaveSkillExecution(execution)
            _=worker.Kill()
            active.cancel()
            return execution,err
        }
    }
\toutcome, err := worker.Stop(ctx, map[string]any{''')
    return once(body,'if _, stopErr := r.runner.Stop(ctx, actionID, reason); stopErr != nil {',
                'if _, stopErr := r.runner.stopRecorded(ctx, actionID, reason, stopping); stopErr != nil {')


def runner(body):
    body=once(body,'\t"context"','\t"context"\n\t"net/http/httptrace"')
    header='func (r *Runner) Stop(ctx context.Context, executionID, reason string) (ActionExecution, error) {'
    body=once(body,header,header+'''
    return r.stopRecorded(ctx,executionID,reason,nil)
}

func (r *Runner) stopRecorded(ctx context.Context, executionID, reason string, pending *pairedWrite) (ActionExecution,error) {''')
    a=body.index('\texecution, err := r.journal.GetActionByID(',body.index('func (r *Runner) stopRecorded('))
    b=body.index('\tf1.mark("http")',a)
    c=body.index('\n',body.index('state, err := r.client.StopExecution(',b))
    return body[:a]+'''    var execution ActionExecution
    var err error
    if pending!=nil && pending.overlap && pending.action.ID==executionID &&
       pending.action.Status==ActionStopping && r.physicalOwner(pending.action.RobotID)==executionID {
        // The snapshot was re-read in the same write transaction, indexed by
        // both immutable IDs. Never issue another request on commit failure.
        execution=pending.action
        f1.mark("pairReused")
        ctx=httptrace.WithClientTrace(ctx,&httptrace.ClientTrace{
            WroteRequest:func(info httptrace.WroteRequestInfo){
                if info.Err==nil { pending.wrote() } else { pending.start("transportError") }
            },
            GotFirstResponseByte:pending.firstByte,
        })
    } else {
        if pending!=nil {
            if err:=pending.wait(); err!=nil { return ActionExecution{},err }
        }
'''+body[a:b].replace('execution, err :=','execution, err =')+'''    }
'''+body[b:c]+'''
    if pending!=nil {
        f1.mark("stopReply")
        if err!=nil { pending.start("transportError") } else { pending.start("stopReply") }
        if commitErr:=pending.wait(); commitErr!=nil {
            return r.markInterrupted(execution,"STOP_COMMIT_UNCONFIRMED",commitErr.Error()),commitErr
        }
    }'''+body[c:]


def store(body):
    body=once(body,'\t"database/sql"','\t"database/sql"\n\t"time"\n\t"sync/atomic"')
    # A Pilot process already owns exactly one connection. External inspection
    # of its private journal is only supported after close, never on the live DB.
    body=once(body,'type SQLiteStore struct {','type SQLiteStore struct {\n    privateWAL bool\n    stopSkill,stopAction *sql.Stmt')
    body=once(body,'    var mode string','''    if db.Stats().MaxOpenConnections==0 { db.SetMaxOpenConns(1) }
    if db.Stats().MaxOpenConnections!=1 { return nil,errors.New("private pilot needs one connection") }
    var locking string
    if err:=db.QueryRow("PRAGMA locking_mode=EXCLUSIVE").Scan(&locking); err!=nil {return nil,err}
    if locking!="exclusive" {return nil,errors.New("pilot lock mode not exclusive")}
    var mode string''')
    body=once(body,'"part":"pilot","journal":mode','"part":"pilot","locking":locking,"journal":mode')
    body=once(body,'\treturn store, nil','''    if err:=db.QueryRow("PRAGMA locking_mode").Scan(&locking); err!=nil {return nil,err}
    store.privateWAL=locking=="exclusive" && mode=="wal" && syncMode==2
    if !store.privateWAL {return nil,errors.New("pilot private journal check failed")}
    var prepErr error
    store.stopSkill,prepErr=db.Prepare(stopSkillRead)
    if prepErr!=nil { return nil,prepErr }
    store.stopAction,prepErr=db.Prepare(stopActionRead)
    if prepErr!=nil { _=store.stopSkill.Close();return nil,prepErr }
    return store, nil''')
    return body+'''
// The exclusive database has one connection. Its transaction pins the current
// skill and action until writeback. Reserve the sole connection without an
// UPDATE on the brake path. Check BOTH original byte strings at writeback.
const stopSkillRead = `
SELECT body FROM pilot_skill_executions WHERE id=?1 AND status=?2`
const stopActionRead = `
SELECT body,action_key FROM pilot_action_journal
WHERE id=?1 AND skill_execution_id=?2`

type pairedWrite struct {
    action ActionExecution
    done chan struct{}
    at int64
    once sync.Once
    sent,accepted atomic.Int64
    trigger string
    fired,started int64
    commit func()
    begun,first,second int64
    err error
    overlap bool
}
func (w *pairedWrite) wrote() { w.sent.CompareAndSwap(0,time.Now().UnixNano()) }
func (w *pairedWrite) firstByte() { w.accepted.CompareAndSwap(0,time.Now().UnixNano()) }
func (w *pairedWrite) start(trigger string) {
    w.once.Do(func(){
        w.fired=time.Now().UnixNano()
        w.trigger=trigger
        go w.commit()
    })
}
func (w *pairedWrite) wait() error { w.start("joined"); <-w.done; return w.err }

// pairStopping writes the same two stopping snapshots in one FULL transaction.
// Only a locked, identity-matched, live pair may overlap checked braking. Leave the
// original separate stop paths in charge. Never send a physical command here.
func (s *SQLiteStore) pairStopping(skill SkillExecution, id string) ActionExecution {
    w:=s.beginPair(skill,id,false)
    if w==nil || w.wait()!=nil { return ActionExecution{} }
    return w.action
}
func (s *SQLiteStore) beginPair(skill SkillExecution,id string,overlap bool) *pairedWrite {
    var none *pairedWrite
    if skill.Status!=SkillStopping || skill.RobotID=="" || skill.ID=="" || id=="" { return none }
    if !s.privateWAL || s.db.Stats().MaxOpenConnections!=1 { return none }
    tx,err:=s.db.Begin()
    if err!=nil { return none }
    handed:=false
    defer func(){ if !handed { _=tx.Rollback() } }()
    begun:=time.Now().UnixNano()
    var originalSkill,originalAction []byte
    err=tx.Stmt(s.stopSkill).QueryRow(skill.ID,SkillRunning).Scan(&originalSkill)
    if err!=nil { return none }
    first:=time.Now().UnixNano()
    var key string
    err=tx.Stmt(s.stopAction).QueryRow(id,skill.ID).Scan(&originalAction,&key)
    if err!=nil { return none }
    second:=time.Now().UnixNano()
    var latest SkillExecution
    var check ActionExecution
    if json.Unmarshal(originalSkill,&latest)!=nil || json.Unmarshal(originalAction,&check)!=nil { return none }
    if latest.ID!=skill.ID || latest.RobotID!=skill.RobotID || latest.Status!=SkillRunning ||
       check.Status!=ActionRunning || check.ID!=id || check.InvocationID=="" || check.InstanceID=="" ||
       check.SkillExecutionID!=skill.ID || check.RobotID!=skill.RobotID || key=="" || check.Key!=key ||
       !check.Physical { return none }
    latest.Status=SkillStopping
    latest.UpdatedAt=skill.UpdatedAt
    check.Status=ActionStopping
    check.UpdatedAt=skill.UpdatedAt
    // Marshal in Go while the writer has exclusive ownership. Later DB
    // operations see immutable byte slices even if feedback arrives.
    newSkill,err:=json.Marshal(latest)
    if err!=nil { return none }
    newAction,err:=json.Marshal(check)
    if err!=nil { return none }
    w:=&pairedWrite{action:check,done:make(chan struct{}),overlap:overlap,begun:begun,first:first,second:second}
    persist:=func() error {
        defer tx.Rollback()
        res,e:=tx.Exec("UPDATE pilot_skill_executions SET status=?,body=? WHERE id=? AND status=? AND CAST(body AS BLOB)=?",
            SkillStopping,newSkill,latest.ID,SkillRunning,originalSkill)
        if e!=nil { return e }
        if n,e:=res.RowsAffected(); e!=nil || n!=1 {return errors.New("stop skill snapshot mismatch")}
        var raw []byte
        e=tx.QueryRow("UPDATE pilot_action_journal SET body=? WHERE id=? AND skill_execution_id=? AND action_key=? AND CAST(body AS BLOB)=? RETURNING body",
            newAction,id,latest.ID,key,originalAction).Scan(&raw)
        if e!=nil { return e }
        if string(raw)!=string(newAction) {return errors.New("stop journal readback mismatch")}
        return tx.Commit()
    }
    w.commit=func(){
        w.started=time.Now().UnixNano()
        w.err=persist()
        w.at=time.Now().UnixNano()
        close(w.done)
    }
    handed=true
    if overlap {
        // A TCP write is not a brake receipt. On a single vCPU, starting
        // WAL work from WroteRequest can preempt the receiving process.
        // Keep the original no-send guard. After handoff, cap occupancy
        // at one default action polling interval, even on a lost reply.
        time.AfterFunc(20*time.Millisecond,func(){
            if w.sent.Load()==0 { w.start("writerWatchdog") }
        })
        time.AfterFunc(200*time.Millisecond,func(){ w.start("replyWatchdog") })
    } else { w.start("local"); _=w.wait() }
    return w
}
'''


TEST='''
func TestPairedStopPreservesOwnerAndTerminal(t *testing.T) {
    db,err:=sql.Open("sqlite",filepath.Join(t.TempDir(),"paired.db"))
    if err!=nil {t.Fatal(err)}
    defer db.Close()
    db.SetMaxOpenConns(1)
    s,err:=NewSQLiteStore(db)
    if err!=nil {t.Fatal(err)}
    if !s.privateWAL {t.Fatal("missing private WAL")}
    sk:=SkillExecution{ID:"s",RobotID:"a",Status:SkillRunning}
    act:=ActionExecution{ID:"p",SkillExecutionID:"s",Key:"move",Status:ActionRunning,Physical:true,RobotID:"b",InstanceID:"i",InvocationID:"x"}
    if s.SaveSkillExecution(sk)!=nil || s.SaveAction(act)!=nil {t.Fatal("setup")}
    sk.Status=SkillStopping
    sk.UpdatedAt=time.Now().UTC()
    if s.pairStopping(sk,"p").ID!="" { t.Fatal("wrong owner accepted") }
    if v,err:=s.GetSkillExecution("s"); err!=nil || v.Status!=SkillRunning {t.Fatal("missing rollback")}
    act.RobotID="a"
    act.InvocationID=""
    if s.SaveAction(act)!=nil || s.pairStopping(sk,"p").ID!="" {t.Fatal("missing invocation was accepted")}
    if a,err:=s.GetActionByID("p"); err!=nil || a.Status!=ActionRunning {t.Fatal("missing rollback")}
    act.InvocationID="x"
    act.RequestJSON="opaque-012345"
    latest:=sk
    latest.Status=SkillRunning
    latest.Checkpoint=map[string]any{"stage":"latest"}
    if s.SaveSkillExecution(latest)!=nil {t.Fatal("checkpoint")}
    if s.SaveAction(act)!=nil || s.pairStopping(sk,"p").ID!="p" {t.Fatal("commit")}
    if a,err:=s.GetActionByID("p"); err!=nil || a.Status!=ActionStopping || a.InvocationID!="x" || a.RequestJSON!=act.RequestJSON {t.Fatal("action")}
    if v,err:=s.GetSkillExecution("s"); err!=nil || v.Status!=SkillStopping || v.Checkpoint["stage"]!="latest" {t.Fatal("skill")}
    sk.Status=SkillStopped
    if s.SaveSkillExecution(sk)!=nil || s.SaveAction(act)!=nil {t.Fatal("terminal setup")}
    sk.Status=SkillStopping
    if s.pairStopping(sk,"p").ID!="" {t.Fatal("overwrote terminal")}
    if a,err:=s.GetActionByID("p"); err!=nil || a.Status!=ActionRunning {t.Fatal("unexpected action change")}
    sk.ID="second"
    sk.Status=SkillRunning
    act.ID="other"
    act.SkillExecutionID=sk.ID
    if s.SaveSkillExecution(sk)!=nil || s.SaveAction(act)!=nil {t.Fatal("setup overlap")}
    sk.Status=SkillStopping
    w:=s.beginPair(sk,act.ID,true)
    if w==nil { t.Fatal("missing reservation") }
    if db.Stats().InUse!=1 { t.Fatal("lost exclusive transaction") }
    w.wrote()
    sent:=w.sent.Load()
    w.wrote()
    w.firstByte()
    if w.sent.Load()!=sent || w.accepted.Load()<sent {t.Fatal("wrong handoff trace")}
    select {case <-w.done:t.Fatal("write raced the handoff");default:}
    w.start("stopReply")
    w.start("duplicate")
    if w.action.InvocationID!=act.InvocationID || w.wait()!=nil || w.wait()!=nil || w.at==0 || w.trigger!="stopReply" || w.started<w.fired { t.Fatal("join") }
    if a,err:=s.GetActionByID(act.ID); err!=nil || a.Status!=ActionStopping {t.Fatal("commit missing")}
    if v,err:=s.GetSkillExecution(sk.ID); err!=nil || v.Status!=SkillStopping {t.Fatal("commit missing skill")}
    sk.ID="third"
    sk.Status=SkillRunning
    act.ID="watchdog"
    act.SkillExecutionID=sk.ID
    if s.SaveSkillExecution(sk)!=nil || s.SaveAction(act)!=nil {t.Fatal("setup watchdog")}
    sk.Status=SkillStopping
    wd:=s.beginPair(sk,act.ID,true)
    if wd==nil { t.Fatal("watchdog reservation") }
    select {
    case <-wd.done:
        if wd.err!=nil || wd.trigger!="writerWatchdog" {t.Fatal("watchdog failed")}
    case <-time.After(time.Second):t.Fatal("hung writer")
    }
    sk.ID="fourth"
    sk.Status=SkillRunning
    act.ID="lostreply"
    act.SkillExecutionID=sk.ID
    if s.SaveSkillExecution(sk)!=nil || s.SaveAction(act)!=nil {t.Fatal("setup reply lost")}
    sk.Status=SkillStopping
    lost:=s.beginPair(sk,act.ID,true)
    if lost==nil { t.Fatal("reply reservation") }
    lost.wrote()
    select {
    case <-lost.done:
        if lost.err!=nil || lost.trigger!="replyWatchdog" {t.Fatal("reply guard failed")}
    case <-time.After(time.Second):t.Fatal("missing reply leaked writer")
    }
    lost.start("stopReply")
    if lost.wait()!=nil || lost.trigger!="replyWatchdog" {t.Fatal("late duplicate")}
    if a,err:=s.GetActionByID(act.ID); err!=nil || a.Status!=ActionStopping {t.Fatal("lost reply must not create terminal success")}
    var locking,journal string
    var syncLevel int
    if db.QueryRow("PRAGMA locking_mode").Scan(&locking)!=nil || db.QueryRow("PRAGMA journal_mode").Scan(&journal)!=nil || db.QueryRow("PRAGMA synchronous").Scan(&syncLevel)!=nil ||
        locking!="exclusive" || journal!="wal" || syncLevel!=2 {t.Fatal("journal mode changed")}
}
'''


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
                body+=TEST
            elif part=='store':
                body=store(old.use_wal(part,body))
            else:
                body=(runtime if part=='pilot' else runner)(old.go_trace(body,part))
            local.write_text(body)
            subprocess.run(['gofmt','-w',local],check=True)
        subprocess.run(['go','test','-overlay',str(overlay),'-vet=off','-buildvcs=false','-tags=netgo,osusergo','-count=1',
                        '-run','^Test(PairedStopPreservesOwnerAndTerminal|SQLiteStoreRestoresSkillCheckpointAndActionJournal|Runner.*Stop.*|DecisionStopCancelsExistingAndLateRequests)$',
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

def ability(body):
    # The persisted invocation must already name this exact live command.
    # Keep the registry locked and write the intermediate snapshot before
    # braking. Its FULL commit precedes the hold query and any terminal write.
    body=once(body,'    def _save(self, record: ExecutionRecord) -> None:',
              '    def _save(self, record: ExecutionRecord, *, commit: bool = True) -> None:')
    a=body.index('        self._db.commit()',body.index('    def _save('))
    body=body[:a]+'''        if commit:
    '''+body[a:]
    a=body.index('                record.status = ExecutionStatus.STOPPING',body.index('    def stop('))
    b=body.index('                    f1_at["snapshot"]',a)
    body=body[:a]+'''                command_ids = record.command_ids or (record.command_id,)
                direct = False
                if (record.status in (ExecutionStatus.RUNNING, ExecutionStatus.ACCEPTED)
                        and tuple(command_ids) == (record.command_id,)
                        and record.invocation_id == invocation_id
                        and record.command_id == invocation_id + ":command"
                        and not self._db.in_transaction):
                    binding = (invocation_id, record.command_id, record.request_digest,
                               record.status.value, self._db.total_changes)
                    if self._private_stop_wal and self._last_commit_binding == binding:
                        direct = True
                        f1_at["committedBinding"] = f1_time.time_ns()
                    else:
                        f1_at["readBinding"] = f1_time.time_ns()
                        row = self._db.execute(
                            "SELECT payload FROM ability_executions WHERE invocation_id=?",
                            (invocation_id,),
                        ).fetchone()
                        before = json.loads(row[0]) if row else {}
                        direct = (
                            before.get("command_id") == record.command_id
                            and before.get("invocation_id") == invocation_id
                            and before.get("request_digest") == record.request_digest
                            and before.get("status") in ("accepted", "running")
                        )
                record.status = ExecutionStatus.STOPPING
                f1_at["save"] = f1_time.time_ns()
                record.phase = "stopping"
                record.updated_at = _now()
                self._save(record, commit=not direct)
                if direct:
                    f1_at["prepared"] = f1_time.time_ns()
                else:
                    f1_at["saved"] = f1_time.time_ns()
                if len(command_ids) > 1:
                    return self._stop_many_locked(sdk, record, command_ids, reason)

                try:
                    try:
                        f1_at["sdk"] = f1_time.time_ns()
                        command = sdk.safety.stop_and_hold(record.command_id)
                    finally:
                        if direct:
                            f1_at["commit"] = f1_time.time_ns()
                            self._db.commit()
                            f1_at["saved"] = f1_time.time_ns()
'''+body[b:]
    body=once(body,'        if str(database_path) != ":memory:":','''        self._private_stop_wal = False
        self._last_commit_binding = None
        if str(database_path) != ":memory:":
            locking = self._db.execute("PRAGMA locking_mode=EXCLUSIVE").fetchone()[0]
            if locking != "exclusive":
                raise RuntimeError("private registry lock not available")''')
    body=once(body,'dict(part="execution",journal=mode,synchronous=sync_mode)','dict(part="execution",locking=locking,journal=mode,synchronous=sync_mode)')
    body=once(body,'        self._load()','''        self._load()
        if str(database_path) != ":memory:":
            self._private_stop_wal = (
                self._db.execute("PRAGMA locking_mode").fetchone()[0] == "exclusive"
                and self._db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
                and self._db.execute("PRAGMA synchronous").fetchone()[0] == 2
            )
            if not self._private_stop_wal:
                raise RuntimeError("private registry journal check failed")''')
    body=once(body,'                f1_at["lock"] = f1_time.time_ns()','''                f1_at["lock"] = f1_time.time_ns()
                if self._private_stop_wal:
                    f1_at["privateWALFull"] = f1_time.time_ns()''')
    # The cache is a single immutable identity, never a command or terminal.
    # Reopen, any intervening write, status change or mismatch forces a read.
    pos=body.index('    def _save(')
    body=body[:pos]+once(body[pos:],'        if commit:\n            self._db.commit()', '''        self._last_commit_binding = None
        if commit:
            self._db.commit()
            if (self._private_stop_wal and not self._db.in_transaction
                    and payload["status"] in ("running", "accepted")
                    and payload.get("command_id") == payload["invocation_id"] + ":command"):
                self._last_commit_binding = (
                    payload["invocation_id"], payload["command_id"], payload["request_digest"],
                    payload["status"], self._db.total_changes,
                )''')
    compile(body,'execution.py','exec')
    return body


def verify(work,group,parent):
    dest=work.resolve()/'ce-validation'/REV/group
    seal=read(dest/'seal.json')
    image=dest/'seed.img'
    base=Path(parent['image'])
    name='semantic-pilot'
    assert parent==read(dest.parents[1]/old.ATOMIC_REV/group/'seal.json')
    assert parent['verified'] and sha(base)==parent['top_sha256']==seal['pair_parent']
    assert seal['pair_builder']==sha(Path(__file__)) and seal['pair_revision']==REV
    assert sha(image)==seal['top_sha256'] and image.stat().st_ino==seal['image_inode'] and str(image)==seal['image']
    assert seal['chain']==json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
    assert Path(seal['chain'][1]['filename']).resolve()==base.resolve()
    change=dict(before=parent['modules'][name]['after'],after=sha(dest.parent/'pilot/bin'/name))
    assert change['before']!=change['after']
    ability_change=dict(before=parent['modules']['execution']['after'],after=sha(dest/'execution.py'))
    assert ability_change['before']!=ability_change['after']
    for k in ('modules','stop_modules','measurement_modules'):
        assert seal[k]==dict(parent[k],**{name:change,'execution':ability_change})
    for k in parent.keys()-{'image','image_inode','bytes_allocated','chain','top_sha256','modules','stop_modules','measurement_modules'}:
        assert parent[k]==seal[k]
    return seal


def stage(work,group):
    sys.path.insert(0,str(SRC))
    from prepare import BUNDLE
    from measurement_kernel import inode_reader_kernel
    q=work.resolve()/'ce-validation'
    parent=read(q/old.ATOMIC_REV/group/'seal.json')
    base=Path(parent['image'])
    inode_reader_kernel(work.resolve(),group,parent,parent['control_kernel'])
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
        for path in ["/opt/embodied-platform/bin/semantic-pilot",
                     "/opt/embodied-platform/robot-bundles/"+BUNDLE+"/bin/semantic-pilot"]:
            before=hashlib.sha256(debug("cat "+path)).hexdigest()
            assert before==parent['modules'][name]['after']
            debug("rm "+path,True)
            debug("write "+str(new)+" "+path,True)
            debug("set_inode_field "+path+" mode 0100755",True)
            assert b"0755" in debug("stat "+path) and debug("cat "+path)==new.read_bytes()
        path=root+'/'+old.PY_PATHS['execution']
        src=debug("cat "+path)
        exec_before=hashlib.sha256(src).hexdigest()
        assert exec_before==parent['modules']['execution']['after']
        updated=dest/'execution.py'
        updated.write_text(ability(src.decode()))
        assert sha(updated)!=sha(q/'stop-private-wal-v7'/group/'execution.py')
        debug("rm "+path,True)
        debug("write "+str(updated)+" "+path,True)
        cache=str(Path(path).parent/"__pycache__/execution.cpython-313.pyc")
        if debug("stat "+cache):debug("rm "+cache,True)
        assert not debug("stat "+cache) and debug("cat "+path)==updated.read_bytes()
        solver=debug("cat "+root+"/semantic_robot_sdk_r1pro/providers/local_kinematics.py")
        assert hashlib.sha256(solver).hexdigest()==parent["original_solver_sha256"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","qcow2","-b",base,image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    seal=dict(parent,image=str(image),image_inode=image.stat().st_ino,bytes_allocated=image.stat().st_blocks*512,
              top_sha256=sha(image),chain=chain,pair_revision=REV,pair_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new)),
                                  'execution':dict(before=exec_before,after=sha(updated))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,parent)==seal
    print(group,seal["top_sha256"][:14],flush=True)


if __name__=='__main__':
    os.umask(0o077)
    w=Path(sys.argv[1]).resolve()
    target=w/'ce-validation'/REV
    assert (w/'ce-validation/reviews/matched-empty-stop-v7/failure-02-reconciled.json').is_file()
    build(w,target/'pilot')
    for group in ('independent','joint'):
        stage(w,group)
