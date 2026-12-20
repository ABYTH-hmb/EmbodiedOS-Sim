"""Read both rows in one statement under the original transaction. Prepare the two existing write statements and observe writer activity."""
import os,sys,tempfile,hashlib,subprocess,json
from pathlib import Path
import stage_stop_trace as old
import stage_stop_snapshot_v8 as pilot
import stage_stop_wire_v11 as previous
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once
REV='stop-pilot-prepare-v21'

def store(body):
    body=once(body,'type pairedWrite struct {','type pairedWrite struct {\n    pinnedSkill SkillExecution')
    return once(body,'w:=&pairedWrite{action:check,','w:=&pairedWrite{pinnedSkill:latest,action:check,')

def runtime(body):
    # Generate from the v8 pilot used unchanged in v11.
    start=body.index('func (r *SkillRuntime) Stop(')
    entry=body.index('active := r.getActive(executionID)',start)
    body=body[:entry]+'var stopping *pairedWrite\n    '+body[entry:]
    a=body.index('defer active.stopMu.Unlock()',start)+len('defer active.stopMu.Unlock()')
    b=body.index('\n\t}',a)
    assert 'r.store.GetSkillExecution(executionID)' in body[a:b]
    body=body[:a]+'''
        // stopMu serializes competing stops. Never use the in-memory lookup
        // as a substitute for reading the live database record.
        if source=="runtime" && mode=="safe" {
            stopping=r.pinActiveStop(executionID,active,&f1)
        }
        if stopping!=nil {
            execution=stopping.pinnedSkill
        } else {
'''+body[a:b]+'\n        }'+body[b:]
    a=body.index('f1.mark("decisions")',start)
    b=body.index('    var stopping *pairedWrite',a)
    c=body.index('            if stopping!=nil {',b)
    d=body.index('    if stopping==nil {\n        f1.mark("ordinary")',c)
    pre=body[a:b]+body[b+len('    var stopping *pairedWrite'):c]
    # Only the pre-existing acquisition is conditional. Keep the common
    # watchdog, receipt, worker cancellation, and durable commit path.
    assert pre.count('store.beginPair(')==1 and 'active.stopDecisions()' in pre
    join=body[c:d]
    assert join.rstrip().endswith('}\n        }\n    }')
    join=join.rstrip()[:-len('\n        }\n    }')]
    body=body[:a]+'if stopping==nil {\n'+pre+'\n        }\n    }\n    }\n'+join+'\n'+body[d:]
    return body+'''
// pinActiveStop requires the original stopMu to be held. The in-memory
// identities are hints for the transaction only. No other store access is
// made in this path before the prepared, validated snapshot.
func (r *SkillRuntime) pinActiveStop(id string,a *activeSkill, f *f1Trace) *pairedWrite {
    store,ok:=r.store.(*SQLiteStore)
    if !ok || !store.privateWAL || r.runner==nil || r.runner.journal!=store || id=="" || a==nil {
        return nil
    }
    if !r.mu.TryLock(){return nil}
    var robot string
    if r.active[id]==a {
        for key,owner:=range r.activeRobots {
            if owner==id {
                if robot!="" {r.mu.Unlock();return nil}
                robot=key
            }
        }
    }
    r.mu.Unlock()
    if robot=="" || !a.mu.TryLock(){return nil}
    defer a.mu.Unlock()
    // An outstanding agent decision must use the ordinary cancellation path.
    if a.stopping || a.decisionCancel!=nil || len(a.actions)!=1 {return nil}
    var action string
    for _,v:=range a.actions {action=v}
    if action=="" || r.runner.physicalOwner(robot)!=action {return nil}
    f.mark("activeCheck")
    f.mark("privateWALFull")
    f.mark("ownerCheck")
    f.mark("pairBegin")
    // beginPair verifies both live status fields, owner, physical action,
    // instance, invocation, journal key and parent skill within one transaction.
    snapshot:=SkillExecution{ID:id,RobotID:robot,Status:SkillStopping,UpdatedAt:r.now()}
    w:=store.beginPair(snapshot,action,true)
    if w==nil{return nil}
    a.stopping=true
    f.mark("decisions")
    f.mark("pinnedOnce")
    return w
}
'''

TEST='''
func TestSinglePinStopIdentityAndFallback(t *testing.T) {
    db,err:=sql.Open("sqlite",filepath.Join(t.TempDir(),"one-read.db"))
    if err!=nil {t.Fatal(err)}
    defer db.Close()
    db.SetMaxOpenConns(1)
    s,err:=NewSQLiteStore(db)
    if err!=nil {t.Fatal(err)}
    sk:=SkillExecution{ID:"s",RobotID:"robot",Status:SkillRunning,Checkpoint:map[string]any{"stage":"latest"}}
    act:=ActionExecution{ID:"a",SkillExecutionID:"s",Key:"move",Status:ActionRunning,Physical:true,RobotID:"robot",InstanceID:"i",InvocationID:"invoke"}
    if s.SaveSkillExecution(sk)!=nil || s.SaveAction(act)!=nil {t.Fatal("setup")}
    a:=&activeSkill{actions:map[string]string{"move":"a"}}
    r:=&SkillRuntime{store:s,active:map[string]*activeSkill{"s":a},activeRobots:map[string]string{"robot":"s"},now:time.Now,
        runner:&Runner{journal:s,activePhysical:map[string]string{"robot":"a"}}}
    f:=&f1Trace{"pilot","s",map[string]int64{}}
    reject:=func(reason string) {
        stoppingBefore:=a.stopping
        if w:=r.pinActiveStop("s",a,f);w!=nil || a.stopping!=stoppingBefore || db.Stats().InUse!=0 { t.Fatal(reason) }
    }
    a.decisionCancel=func(){t.Fatal("cancel not allowed here")}
    reject("decision")
    a.decisionCancel=nil
    a.actions["extra"]="b";reject("multiple actions");delete(a.actions,"extra")
    r.runner.activePhysical["robot"]="foreign";reject("wrong owner");r.runner.activePhysical["robot"]="a"
    act.RobotID="other";if s.SaveAction(act)!=nil{t.Fatal("wrong robot setup")};reject("journal mismatch")
    act.RobotID="robot";if s.SaveAction(act)!=nil{t.Fatal("restore action")}
    a.mu.Lock();reject("contended");a.mu.Unlock()
    w:=r.pinActiveStop("s",a,f)
    if w==nil || !a.stopping || f.At["pinnedOnce"]==0 || w.pinnedSkill.Checkpoint["stage"]!="latest" ||
       w.pinnedSkill.RobotID!="robot" || w.action.InvocationID!="invoke" || db.Stats().InUse!=1 {
        t.Fatal("missing validated snapshot")
    }
    w.wrote(); w.start("stopReply")
    if w.wait()!=nil || s.nAction.Load()<1 || s.nSkill.Load()<1 || db.Stats().InUse!=0 || f.At["connGot"]<f.At["connClaim"] || f.At["connGot"]<=0 {t.Fatal("commit or connection release")}
    state,err:=s.GetSkillExecution("s")
    if err!=nil || state.Status!=SkillStopping || state.Checkpoint["stage"]!="latest" {t.Fatal("writeback")}
    reject("duplicate")
    a.stopping=false
    sk.Status=SkillStopped
    if s.SaveSkillExecution(sk)!=nil{t.Fatal("terminal setup")}
    reject("terminal")
    sk.Status=SkillRunning
    if s.SaveSkillExecution(sk)!=nil{t.Fatal("test stale write")}
    if saved,e:=s.GetSkillExecution(sk.ID);e!=nil || saved.Status!=SkillStopped{t.Fatal("terminal overwritten")}
}
'''
def combined(body):
    # The single statement runs under the original exclusive transaction.
    body=once(body,'SELECT body FROM pilot_skill_executions WHERE id=?1 AND status=?2', '''SELECT s.body,a.body,a.action_key FROM pilot_skill_executions AS s
        JOIN pilot_action_journal AS a ON a.skill_execution_id=s.id
        WHERE s.id=?1 AND s.status=?2 AND a.id=?3''')
    i=body.index('    err=tx.Stmt(s.stopSkill).QueryRow(skill.ID,SkillRunning)')
    j=body.index('    var latest SkillExecution',i)
    assert body[i:j].count('QueryRow(')==2
    return body[:i]+'''    var key string
    err=tx.Stmt(s.stopSkill).QueryRow(skill.ID,SkillRunning,id).Scan(&originalSkill,&originalAction,&key)
    if err!=nil {return none}
    first:=time.Now().UnixNano()
    second:=first
'''+body[j:]

def mark(body):
    return once(body,'f.mark("pinnedOnce")','''f.At["joinedRead"]=w.first
    f.mark("pinnedOnce")''')


def separate(body):
    # Reserve a single pool slot with sql.Conn. No new connection or altered
    # timeout. Release on every return, including rollback and failed commit.
    i=body.index('func (s *SQLiteStore) beginPair(')
    front,part=body[:i],body[i:]
    front=once(front,'type pairedWrite struct {','''type pairedWrite struct {
    claim,got,queryStart,queryEnd,waitDelta,queueDelta,initialUse int64''')
    part=once(part,'    tx,err:=s.db.Begin()\n    if err!=nil { return none }','''    stat0:=s.db.Stats()
    claim:=time.Now().UnixNano()
    conn,err:=s.db.Conn(context.Background())
    if err!=nil{return none}
    got:=time.Now().UnixNano()
    stat1:=s.db.Stats()
    tx,err:=conn.BeginTx(context.Background(),nil)
    if err!=nil { _=conn.Close();return none }''')
    part=once(part,'if !handed { _=tx.Rollback() }','if !handed { _=tx.Rollback();_=conn.Close() }')
    part=once(part,'    err=tx.Stmt(s.stopSkill).QueryRow(skill.ID,SkillRunning,id).Scan(&originalSkill,&originalAction,&key)','''    queryStart:=time.Now().UnixNano()
    row:=tx.Stmt(s.stopSkill).QueryRow(skill.ID,SkillRunning,id)
    queryEnd:=time.Now().UnixNano()
    err=row.Scan(&originalSkill,&originalAction,&key)''')
    part=once(part,'w:=&pairedWrite{pinnedSkill:latest,','''w:=&pairedWrite{claim:claim,got:got,queryStart:queryStart,queryEnd:queryEnd,
        waitDelta:int64(stat1.WaitDuration-stat0.WaitDuration),queueDelta:stat1.WaitCount-stat0.WaitCount,
        initialUse:int64(stat0.InUse),pinnedSkill:latest,''')
    part=once(part,'    persist:=func() error {','''    persist:=func() error {
        defer conn.Close()''')
    return front+part

def record(body):
    return once(body,'f.At["joinedRead"]=w.first','''f.At["connClaim"]=w.claim
    f.At["connGot"]=w.got
    f.At["connWaitNs"]=w.waitDelta
    f.At["connQueueDelta"]=w.queueDelta
    f.At["connInitiallyUsed"]=w.initialUse
    f.At["connQueryStart"]=w.queryStart
    f.At["connQueryEnd"]=w.queryEnd
    f.At["joinedRead"]=w.first''')


def prepare_writers(body):
    body=once(body,'type SQLiteStore struct {','''type SQLiteStore struct {
    writeSkill,writeAction *sql.Stmt
    nSkill,nAction,enteredSkill,enteredAction,endedSkill,endedAction atomic.Int64''')
    statements=[]
    for k,name in [('Action','Action'),('Skill','SkillExecution')]:
        start=body.index('func (s *SQLiteStore) Save'+name+'(')
        stop=body.index('\n}',start)
        part=body[start:stop]
        skip='_, err = s.db.Exec('
        left=part.index(skip)
        a=left+len(skip)
        assert part[a]=='`'
        b=part.index('`',a+1)+1
        sql=part[a:b]
        assert part[b:b+1]==',' and 'ON CONFLICT' in sql
        statements.append('store.write'+k+',prepErr=db.Prepare('+sql+')\n    if prepErr!=nil { if store.writeAction!=nil {store.writeAction.Close()};store.stopSkill.Close();store.stopAction.Close();return nil,prepErr }')
        part=part[:left]+'''s.entered'''+k+'''.Store(time.Now().UnixNano())
    s.n'''+k+'''.Add(1)
    defer func(){s.ended'''+k+'''.Store(time.Now().UnixNano())}()
    _,err=s.write'''+k+'''.Exec('''+part[b+1:]
        body=body[:start]+part+body[stop:]
    hook=body.index('    return store, nil',body.index('store.stopAction,prepErr=db.Prepare'))
    return body[:hook]+'    '+'\n    '.join(statements)+'\n'+body[hook:]

def check_writers(body):
    return once(body,'w:=store.beginPair(snapshot,action,true)','''f.At["actionWriteIn"]=store.enteredAction.Load()
    f.At["actionWriteOut"]=store.endedAction.Load()
    f.At["skillWriteIn"]=store.enteredSkill.Load()
    f.At["skillWriteOut"]=store.endedSkill.Load()
    w:=store.beginPair(snapshot,action,true)
    f.At["actionWriteCount"]=store.nAction.Load()
    f.At["skillWriteCount"]=store.nSkill.Load()
    f.At["actionWriteOut2"]=store.endedAction.Load()
    f.At["skillWriteOut2"]=store.endedSkill.Load()''')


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
                body=prepare_writers(separate(combined(store(pilot.store(old.use_wal(part,body))))))
            else:
                body=(pilot.runtime if part=='pilot' else pilot.runner)(old.go_trace(body,part))
                if part=='pilot':body=check_writers(record(mark(runtime(body))))
            local.write_text(body)
            subprocess.run(['gofmt','-w',local],check=True)
        subprocess.run(['go','test','-overlay',str(overlay),'-vet=off','-buildvcs=false','-tags=netgo,osusergo','-count=1',
                        '-run','^Test(SinglePinStopIdentityAndFallback|PairedStopPreservesOwnerAndTerminal|SQLiteStoreRestoresSkillCheckpointAndActionJournal|Runner.*Stop.*|DecisionStopCancelsExistingAndLateRequests)$',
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


