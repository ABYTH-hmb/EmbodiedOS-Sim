"""Reduce repeated HTTP stop reads on the native StarryOS server.
Keep project authorization and the authoritative post-admission read,
including artifact data. No Pilot, SDK, solver or physics changes.
"""
import os,sys,tempfile,hashlib,subprocess,json
from pathlib import Path
import stage_stop_trace as old
import stage_stop_snapshot_v8 as previous
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once

REV='stop-target-v9'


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


def build(work,folder):
    sys.path.insert(0,str(SRC))
    import prepare
    prefix=work/'ce-validation/reviews/server-baseline-v1'
    os.environ.update(GOPROXY="off",GOTOOLCHAIN="local",PATH=str(Path.home()/".local/opt/go-1.25.4/bin")+":"+str(prefix)+":"+os.environ["PATH"])
    patch=prepare.patch_semantic_sources
    def timed(tmp,component,paths,patches):
        changes={'internal/robot/service.go':service,'internal/store/robot.go':store,
                 'internal/server/http/handlers/robots.go':handler,
                 'internal/robot/service_test.go':lambda s:s+TEST}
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
    dest=work.resolve()/'ce-validation'/REV/group
    seal=read(dest/'seal.json')
    image=dest/'seed.img'
    atomic=parent
    parent=previous.verify(work,group,atomic)
    base=Path(parent['image'])
    name='semantic-server'
    assert atomic==read(dest.parents[1]/old.ATOMIC_REV/group/'seal.json')
    assert parent['verified'] and sha(base)==parent['top_sha256']==seal['server_parent'] and atomic['top_sha256']==seal['pair_parent']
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
              top_sha256=sha(image),chain=chain,pair_revision=REV,server_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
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
    assert (w/'ce-validation/reviews/matched-empty-stop-v8/failure-01-reconciled.json').is_file()
    build(w,target/'server')
    for group in ('independent','joint'):
        stage(w,group)
