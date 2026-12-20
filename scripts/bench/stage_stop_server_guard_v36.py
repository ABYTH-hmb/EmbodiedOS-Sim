"""Map the typed validation error to 422, preserving rejection and no motion."""
import os,sys,tempfile,hashlib,subprocess,json
from pathlib import Path
import stage_stop_trace as old
import stage_stop_pilot_guard_v35 as previous
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once

REV='stop-server-guard-v36'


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

def build(work,folder):
    sys.path.insert(0,str(SRC))
    import prepare
    prefix=work/'ce-validation/reviews/server-baseline-v1'
    os.environ.update(GOPROXY="off",GOTOOLCHAIN="local",PATH=str(Path.home()/".local/opt/go-1.25.4/bin")+":"+str(prefix)+":"+os.environ["PATH"])
    patch=prepare.patch_semantic_sources
    def timed(tmp,component,paths,patches):
        changes={'internal/robot/service.go':lambda s:stop_update(handoff(service(s))),'internal/robot/gateway.go':gateway,'internal/store/robot.go':lambda s:add_update(store(s)),
                 'internal/server/http/handlers/robots.go':lambda text:input_status(handler(text)),
                 'internal/server/http/handlers/robots_test.go':input_test,
                 'internal/robot/service_test.go':lambda s:(s if '"encoding/json"' in s else once(s,"import (\n",'import (\n\t"encoding/json"\n'))+TEST}
        src,overlay=patch(tmp,component,tuple(dict.fromkeys((*paths,*changes))),patches)
        for path,apply in changes.items():
            local=Path(read(overlay)['Replace'][str(src/path)])
            local.write_text(apply(local.read_text()))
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
    assert parent['verified'] and sha(base)==parent['top_sha256']==seal['verified_update_parent'] and atomic['top_sha256']==seal['pair_parent']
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
              top_sha256=sha(image),chain=chain,pair_revision=REV,verified_update_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print(group,seal["top_sha256"][:14],flush=True)


