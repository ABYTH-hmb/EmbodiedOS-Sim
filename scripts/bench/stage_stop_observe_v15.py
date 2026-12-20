"""Trace active stop DB acquisition and thread CPU in the v11 Pilot. No action replay."""
import os,sys,tempfile,hashlib,subprocess,json
from pathlib import Path
import stage_stop_trace as old
import stage_stop_snapshot_v8 as pilot
import stage_stop_wire_v11 as previous
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once
REV='stop-pilot-observe-v15'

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
                body+=pilot.TEST+TEST
            elif part=='store':
                body=store(pilot.store(old.use_wal(part,body)))
            else:
                body=(pilot.runtime if part=='pilot' else pilot.runner)(old.go_trace(body,part))
                if part=='pilot':body=runtime(body)
            local.write_text(body)
            subprocess.run(['gofmt','-w',local],check=True)
        subprocess.run(['go','test','-overlay',str(overlay),'-vet=off','-buildvcs=false','-tags=netgo,osusergo','-count=1',
                        '-run','^Test(StopTraceCounters|PairedStopPreservesOwnerAndTerminal|SQLiteStoreRestoresSkillCheckpointAndActionJournal|Runner.*Stop.*|DecisionStopCancelsExistingAndLateRequests)$',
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
    assert changed=={'internal/pilot/runtime.go','internal/pilot/store.go','internal/pilot/store_test.go'},changed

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
    assert parent['verified'] and sha(base)==parent['top_sha256']==seal['pin_parent'] and atomic['top_sha256']==seal['pair_parent']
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
              top_sha256=sha(image),chain=chain,pair_revision=REV,pin_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print(group,seal["top_sha256"][:14],flush=True)


