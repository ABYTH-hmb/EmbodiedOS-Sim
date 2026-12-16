"""F stop qualification. Keep guest WAL/FULL and original checked stop.
Build a child of the paired sealed images. No edits to qualified artifacts.
"""
import sys, os, hashlib, subprocess, tempfile, json
from pathlib import Path
import stage_stop_trace as old
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once
REV='stop-pair-v2'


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
    body=body[:a]+'''    var stopping ActionExecution
    if store, ok := r.store.(*SQLiteStore); ok && r.runner != nil && r.runner.journal == store {
        active.mu.Lock()
        var single string
        if len(active.actions)==1 {
            for _, id := range active.actions { single=id }
        }
        active.mu.Unlock()
        if single!="" && r.runner.physicalOwner(execution.RobotID)==single {
            f1.mark("pairBegin")
            stopping=store.pairStopping(execution,single)
            if stopping.ID!="" { f1.mark("pairCommit") }
        }
    }
    if stopping.ID=="" {
        f1.mark("ordinary")
        _ = r.store.SaveSkillExecution(execution)
    }'''+body[b:]
    return once(body,'if _, stopErr := r.runner.Stop(ctx, actionID, reason); stopErr != nil {',
                'if _, stopErr := r.runner.stopRecorded(ctx, actionID, reason, stopping); stopErr != nil {')


def runner(body):
    header='func (r *Runner) Stop(ctx context.Context, executionID, reason string) (ActionExecution, error) {'
    body=once(body,header,header+'''
    return r.stopRecorded(ctx,executionID,reason,ActionExecution{})
}

func (r *Runner) stopRecorded(ctx context.Context, executionID, reason string, recorded ActionExecution) (ActionExecution,error) {''')
    a=body.index('\tf1.mark("save")',body.index('func (r *Runner) stopRecorded('))
    b=body.index('\tf1.mark("http")',a)
    return body[:a]+'''    // Re-read the actual journal even after a successful paired commit.
    if recorded.ID!="" && execution.Status==ActionStopping && execution.ID==recorded.ID &&
       execution.InvocationID==recorded.InvocationID && execution.InstanceID==recorded.InstanceID &&
       execution.SkillExecutionID==recorded.SkillExecutionID && execution.RobotID==recorded.RobotID &&
       execution.Key==recorded.Key && execution.Physical && execution.UpdatedAt.Equal(recorded.UpdatedAt) {
        f1.mark("pairReused")
    } else {
'''+body[a:b]+'''    }
'''+body[b:]


def store(body):
    return body+'''
// pairStopping writes the same two stopping snapshots in one FULL transaction.
// No external I/O while the transaction is open. On any mismatch leave the
// original separate stop paths in charge. Never send a physical command here.
func (s *SQLiteStore) pairStopping(skill SkillExecution, id string) ActionExecution {
    var none ActionExecution
    if skill.Status!=SkillStopping || skill.RobotID=="" || skill.ID=="" || id=="" { return none }
    payload,err:=json.Marshal(skill)
    if err!=nil { return none }
    tx,err:=s.db.Begin()
    if err!=nil { return none }
    defer tx.Rollback()
    res,err:=tx.Exec("UPDATE pilot_skill_executions SET status=?,body=? WHERE id=? AND status=?",
        skill.Status,payload,skill.ID,SkillRunning)
    if err!=nil { return none }
    if n,err:=res.RowsAffected(); err!=nil || n!=1 { return none }
    act,err:=scanAction(tx.QueryRow("SELECT body FROM pilot_action_journal WHERE id=? AND skill_execution_id=?",id,skill.ID))
    if err!=nil || act.Status!=ActionRunning || !act.Physical || act.ID!=id || act.SkillExecutionID!=skill.ID ||
        act.RobotID!=skill.RobotID || act.InvocationID=="" || act.InstanceID=="" || act.Key=="" { return none }
    act.Status=ActionStopping
    act.UpdatedAt=skill.UpdatedAt
    data,err:=json.Marshal(act)
    if err!=nil { return none }
    res,err=tx.Exec("UPDATE pilot_action_journal SET body=? WHERE id=? AND skill_execution_id=? AND action_key=?",
        data,id,skill.ID,act.Key)
    if err!=nil { return none }
    if n,err:=res.RowsAffected(); err!=nil || n!=1 { return none }
    if tx.Commit()!=nil { return none }
    return act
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
    if s.SaveAction(act)!=nil || s.pairStopping(sk,"p").ID!="p" {t.Fatal("commit")}
    if a,err:=s.GetActionByID("p"); err!=nil || a.Status!=ActionStopping || a.InvocationID!="x" {t.Fatal("action")}
    if v,err:=s.GetSkillExecution("s"); err!=nil || v.Status!=SkillStopping {t.Fatal("skill")}
    sk.Status=SkillStopped
    if s.SaveSkillExecution(sk)!=nil || s.SaveAction(act)!=nil {t.Fatal("terminal setup")}
    sk.Status=SkillStopping
    if s.pairStopping(sk,"p").ID!="" {t.Fatal("overwrote terminal")}
    if a,err:=s.GetActionByID("p"); err!=nil || a.Status!=ActionRunning {t.Fatal("unexpected action change")}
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
    for k in ('modules','stop_modules','measurement_modules'):
        assert seal[k]==dict(parent[k],**{name:change})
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
        solver=debug("cat "+root+"/semantic_robot_sdk_r1pro/providers/local_kinematics.py")
        assert hashlib.sha256(solver).hexdigest()==parent["original_solver_sha256"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","qcow2","-b",base,image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    seal=dict(parent,image=str(image),image_inode=image.stat().st_ino,bytes_allocated=image.stat().st_blocks*512,
              top_sha256=sha(image),chain=chain,pair_revision=REV,pair_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,parent)==seal
    print(group,seal["top_sha256"][:14],flush=True)


if __name__=='__main__':
    os.umask(0o077)
    w=Path(sys.argv[1]).resolve()
    target=w/'ce-validation'/REV
    assert (w/'ce-validation/reviews/matched-empty-stop-v1/failure-01-reconciled.json').is_file()
    build(w,target/'pilot')
    for group in ('independent','joint'):
        stage(w,group)
