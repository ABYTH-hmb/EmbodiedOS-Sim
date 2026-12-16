"""F stop qualification. Prepare the same two snapshots using guarded UPDATE RETURNING.
Keep v3 commit overlap with the checked brake.
Only remote safe stops are eligible. The server has already persisted STOPPING.
No local completion/ack until local commits and original physical evidence.
Build a child of the paired sealed images. No edits to qualified artifacts.
"""
import sys, os, hashlib, subprocess, tempfile, json
from pathlib import Path
import stage_stop_trace as old
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once
REV='stop-returning-v4'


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
                f1.At["skillWritten"]=stopping.first
                f1.At["actionReturned"]=stopping.second
                f1.mark("pairPrepared")
                defer func(){
                    if stopping.wait()==nil { f1.At["pairCommit"]=stopping.at }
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
    } else {
        if pending!=nil {
            if err:=pending.wait(); err!=nil { return ActionExecution{},err }
        }
'''+body[a:b].replace('execution, err :=','execution, err =')+'''    }
'''+body[b:c]+'''
    if pending!=nil {
        if commitErr:=pending.wait(); commitErr!=nil {
            return r.markInterrupted(execution,"STOP_COMMIT_UNCONFIRMED",commitErr.Error()),commitErr
        }
    }'''+body[c:]


def store(body):
    body=once(body,'\t"database/sql"','\t"database/sql"\n\t"time"')
    body=once(body,'type SQLiteStore struct {','type SQLiteStore struct {\n    stopSkill,stopAction *sql.Stmt')
    body=once(body,'\treturn store, nil','''    var prepErr error
    store.stopSkill,prepErr=db.Prepare(stopSkillUpdate)
    if prepErr!=nil { return nil,prepErr }
    store.stopAction,prepErr=db.Prepare(stopActionUpdate)
    if prepErr!=nil { _=store.stopSkill.Close();return nil,prepErr }
    return store, nil''')
    return body+'''
// SQL touches only status and update time. A stale status, owner, malformed
// payload or failed readback rolls back both rows. RETURNING exposes the same
// journal record the transaction changed, including its immutable invocation.
const stopSkillUpdate = `
UPDATE pilot_skill_executions
SET status=?1,body=CAST(json_set(CAST(body AS TEXT),'$.Status',?1,'$.UpdatedAt',?2) AS BLOB)
WHERE id=?3 AND status=?4
AND json_extract(CAST(body AS TEXT),'$.ID')=?3
AND json_extract(CAST(body AS TEXT),'$.Status')=?4
AND json_extract(CAST(body AS TEXT),'$.RobotID')=?5`
const stopActionUpdate = `
UPDATE pilot_action_journal
SET body=CAST(json_set(CAST(body AS TEXT),'$.Status',?1,'$.UpdatedAt',?2) AS BLOB)
WHERE id=?3 AND skill_execution_id=?4
AND json_extract(CAST(body AS TEXT),'$.Status')=?5
AND json_extract(CAST(body AS TEXT),'$.RobotID')=?6
AND json_extract(CAST(body AS TEXT),'$.Physical')=1
RETURNING body,action_key`

type pairedWrite struct {
    action ActionExecution
    done chan struct{}
    at int64
    begun,first,second int64
    err error
    overlap bool
}
func (w *pairedWrite) wait() error { <-w.done; return w.err }

// pairStopping writes the same two stopping snapshots in one FULL transaction.
// Only commit may overlap checked braking. On any mismatch leave the
// original separate stop paths in charge. Never send a physical command here.
func (s *SQLiteStore) pairStopping(skill SkillExecution, id string) ActionExecution {
    w:=s.beginPair(skill,id,false)
    if w==nil || w.wait()!=nil { return ActionExecution{} }
    return w.action
}
func (s *SQLiteStore) beginPair(skill SkillExecution,id string,overlap bool) *pairedWrite {
    var none *pairedWrite
    if skill.Status!=SkillStopping || skill.RobotID=="" || skill.ID=="" || id=="" { return none }
    tx,err:=s.db.Begin()
    if err!=nil { return none }
    handed:=false
    defer func(){ if !handed { _=tx.Rollback() } }()
    begun:=time.Now().UnixNano()
    stamp:=skill.UpdatedAt.Format(time.RFC3339Nano)
    res,err:=tx.Stmt(s.stopSkill).Exec(SkillStopping,stamp,skill.ID,SkillRunning,skill.RobotID)
    if err!=nil { return none }
    if n,err:=res.RowsAffected(); err!=nil || n!=1 { return none }
    first:=time.Now().UnixNano()
    var snapshot []byte
    var key string
    err=tx.Stmt(s.stopAction).QueryRow(ActionStopping,stamp,id,skill.ID,ActionRunning,skill.RobotID).Scan(&snapshot,&key)
    if err!=nil { return none }
    second:=time.Now().UnixNano()
    var check ActionExecution
    if err=json.Unmarshal(snapshot,&check); err!=nil {return none}
    if check.Status!=ActionStopping || check.ID!=id || check.InvocationID=="" || check.InstanceID=="" ||
        check.SkillExecutionID!=skill.ID || check.RobotID!=skill.RobotID || key=="" || check.Key!=key ||
        !check.Physical || !check.UpdatedAt.Equal(skill.UpdatedAt) { return none }
    w:=&pairedWrite{action:check,done:make(chan struct{}),overlap:overlap,begun:begun,first:first,second:second}
    handed=true
    commit:=func(){ w.err=tx.Commit(); w.at=time.Now().UnixNano(); close(w.done) }
    if overlap { go commit() } else { commit() }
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
    if w==nil || w.action.InvocationID!=act.InvocationID || w.wait()!=nil || w.wait()!=nil || w.at==0 { t.Fatal("join") }
    if a,err:=s.GetActionByID(act.ID); err!=nil || a.Status!=ActionStopping {t.Fatal("commit missing")}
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
        assert sha(updated)==sha(q/'stop-overlap-v3'/group/'execution.py')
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
    assert (w/'ce-validation/reviews/matched-empty-stop-v3/failure-01-reconciled.json').is_file()
    build(w,target/'pilot')
    for group in ('independent','joint'):
        stage(w,group)
