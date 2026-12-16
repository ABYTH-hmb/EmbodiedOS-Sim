from pathlib import Path
import sys,os,datetime,subprocess,json,time,hashlib,ast,shutil
sys.dont_write_bytecode=True
w=Path("build/bench/D2-opt2-integration");b=w.parent;q=w/"ce-validation";d=Path("scripts/bench");sys.path[:0]=[str(d),str(b/"D2-hwaccel-verification")]
def read(f):return json.loads(f.read_text())if f.is_file()else {}
def recs(f):return [json.loads(z)for z in f.read_bytes().splitlines()if z.endswith(b'}')]if f.is_file()else []
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
from audit_carry_windows import persist
reviews=q/"reviews"
import tempfile
from contextlib import ExitStack
from run_formal_motion import full_lock,qemu_pids
from stage_pilot_reports import QIMG,DEBUGFS,SRC
sys.path.insert(0,str(SRC))
from prepare import BUNDLE,patch_semantic_sources
os.umask(0o077)
dest=reviews/'matched-vision-v1'
root=q/'vision-cas-v1'
revision=root.name
st=read(w/'matched-vision-state.json')
prev=read(dest/'vision-worker-v1-qual.audit.json')
assert prev['paired'] and not prev['both_passed'] and all(v['capture_terminal_used'] for v in prev['results'])
assert st['phase']!='running' and st['directory'].endswith('cycles-r27')
assert all(r['prepared_worker_used'] and r['timing_ms']['capture_save']>0 and r['rejects']==1 for r in prev['results'])
with ExitStack() as stack:
 full_lock(stack)
 assert not list(qemu_pids())
 root.mkdir()
 scratch=root/'pilot'
 def sub(s,old,new):
  assert s.count(old)==1,old[:80]
  return s.replace(old,new)
 old=q/'vision-result-v1/pilot/semantic-pilot-src'
 new=scratch/'semantic-pilot-src'
 shutil.copytree(old,new)
 overlay=(new/'overlay.json').resolve()
 entries=read(overlay)
 entries["Replace"]={p:v.replace(str(old.resolve()),str(new.resolve()))for p,v in entries["Replace"].items()}
 assert all(Path(f).is_file()and str(new.resolve()) in f for f in entries['Replace'].values())
 overlay.write_text(json.dumps(entries))
 source=Path('platform/semantic').resolve()
 gofile=new/'internal/pilot/abilitydebug.go'
 af=gofile.with_name('abilityframework.go')

 storefile=gofile.with_name('store.go')
 storefile.write_text(storefile.read_text()+'\n// A compare-and-swap on the exact committed request prevents a late camera\n// acknowledgement from replacing a concurrent stop or another revision.\nfunc (s *SQLiteStore) commitCapturedFrame(started, done AbilityDebugExecution) (bool,error) {\n if started.ID=="" || started.TaskName!="CaptureRGBD" || started.Status!="starting" ||\n    started.ID!=started.InvocationID || done.ID!=started.ID || done.InvocationID!=started.InvocationID ||\n    done.TaskName!=started.TaskName || done.AbilityInstanceID!=started.AbilityInstanceID ||\n    done.RobotID!=started.RobotID || done.Status!="succeeded" || done.FrameworkTaskID=="" ||\n    done.Revision!=started.Revision+1 {\n    return false,errors.New("inconsistent camera completion")\n }\n prior,err:=json.Marshal(started)\n if err!=nil{return false,err}\n body,err:=json.Marshal(done)\n if err!=nil{return false,err}\n stampVision(started.ID,"capture_encoded")\n conn,err:=s.db.Conn(context.Background())\n if err!=nil{return false,err}\n defer conn.Close()\n stampVision(started.ID,"capture_db_ready")\n res,err:=conn.ExecContext(context.Background(),"UPDATE pilot_ability_debug SET status=?,body=? WHERE id=? AND status=? AND body=?",done.Status,body,started.ID,started.Status,prior)\n stampVision(started.ID,"capture_db_return")\n if err!=nil{return false,err}\n n,err:=res.RowsAffected()\n return n==1,err\n}\n')
 begin='request.FrameworkTaskID = task.TaskID'
 gofile.write_text(sub(gofile.read_text(),begin,'// A successful read-only capture can already be terminal when StartTask\n // returns. Persist the starting -> succeeded edge once, only for this ID.\n if store,ok:=s.Store.(*SQLiteStore);ok && completion!=nil && completion.valid && ctx.Err()==nil &&\n    request.Status=="starting" && request.TaskName=="CaptureRGBD" && request.InvocationID==request.ID &&\n    completion.id==request.ID && completion.instance==request.AbilityInstanceID &&\n    task.TaskID!="" && task.TaskID==completion.frameworkID && completion.state.Status=="succeeded" {\n   stampVision(request.ID,"query")\n   stampVision(request.ID,"framework_completion_used")\n   terminal:=applyDebugState(request, completion.state)\n   terminal.FrameworkTaskID=task.TaskID\n   terminal.Revision++\n   terminal.UpdatedAt=time.Now().UTC()\n   stampVision(request.ID,"query_return")\n   stampVision(request.ID,"before_terminal_save")\n   committed,saveErr:=store.commitCapturedFrame(request,terminal)\n   stampVision(request.ID,"after_terminal_save")\n   if saveErr!=nil { return request,saveErr }\n   if !committed {\n      // The current state wins. Never send StartTask again.\n      current,readErr:=store.GetAbilityDebug(request.ID)\n      if readErr!=nil {return request,readErr}\n      if current.Status=="starting" {return current,errors.New("camera revision changed")}\n      if abilityDebugTerminal(current.Status) {finishVision(current.ID)}\n      return current,nil\n   }\n   stampVision(request.ID,"terminal_cas")\n   finishVision(request.ID)\n   s.report(terminal)\n   return cloneAbilityDebug(terminal),nil\n }\n '+begin))
 code=sub(af.read_text(),'import (','import ('+chr(10)+' "net/http/httptrace"')
 first='if err := c.postStart(ctx, instanceID,'
 af.write_text(sub(code,first,'if id,ok:=input["invocation_id"].(string);ok && taskName=="LocateObject" && input["capture_ref"]!=nil {\n  stampVision(id,"locate_post")\n  ctx=httptrace.WithClientTrace(ctx,&httptrace.ClientTrace{\n    GetConn:func(_ string){stampVision(id,"locate_connect")},\n    GotConn:func(v httptrace.GotConnInfo){\n      stampVision(id,"locate_connected")\n      if v.Reused {stampVision(id,"locate_reused")}\n    },\n    WroteRequest:func(v httptrace.WroteRequestInfo){if v.Err==nil {stampVision(id,"locate_written")}},\n    GotFirstResponseByte:func(){stampVision(id,"locate_first_byte")},\n  })\n }\n '+first))
 testfile=gofile.with_name('frame_cas_test.go')
 testfile.write_text('package pilot\nimport (\n "database/sql"\n "testing"\n "path/filepath"\n _ "modernc.org/sqlite"\n)\nfunc TestFrameCAS(t *testing.T){\n for _,test:=range []string{"success","stopping","stopped","wrong-instance","wrong-task","wrong-invocation","revision","closed"}{\n  t.Run(test,func(t *testing.T){\n   path:=filepath.Join(t.TempDir(),"db")\n   db,err:=sql.Open("sqlite",path)\n   if err!=nil{t.Fatal(err)}\n   defer db.Close()\n   db.SetMaxOpenConns(1)\n   _,err=db.Exec("PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; CREATE TABLE pilot_ability_debug(id TEXT PRIMARY KEY,status TEXT NOT NULL,body BLOB NOT NULL)")\n   if err!=nil{t.Fatal(err)}\n   st:=&SQLiteStore{db:db}\n   a:=AbilityDebugExecution{ID:"test-a",InvocationID:"test-a",AbilityInstanceID:"cap",RobotID:"r",TaskName:"CaptureRGBD",Status:"starting",Revision:1}\n   if err=st.SaveAbilityDebug(a);err!=nil{t.Fatal(err)}\n   b:=a\n   b.Status="succeeded";b.Revision=2;b.FrameworkTaskID="tid-5"\n   prior:=a\n   switch test{\n   case "stopping","stopped":prior.Status=test;prior.Revision++\n   case "revision":prior.Revision++\n   case "wrong-instance":b.AbilityInstanceID="bad"\n   case "wrong-task":b.TaskName="LocateObject"\n   case "wrong-invocation":b.InvocationID="different"\n   }\n   if err=st.SaveAbilityDebug(prior);err!=nil{t.Fatal(err)}\n   if test=="closed"{db.Close()}\n   ok,err:=st.commitCapturedFrame(a,b)\n   if ok!=(test=="success") || (ok && err!=nil) {t.Fatalf("CAS outcome %v %v",ok,err)}\n   if test=="closed"&&err==nil{t.Fatal("lost error")}\n   if ok{prior=b;if again,_:=st.commitCapturedFrame(a,b);again{t.Fatal("double commit")}}\n   db.Close()\n   reopened,err:=sql.Open("sqlite",path);if err!=nil{t.Fatal(err)}\n   defer reopened.Close()\n   actual,err:=(&SQLiteStore{db:reopened}).GetAbilityDebug(a.ID)\n   if err!=nil||actual.Status!=prior.Status||actual.Revision!=prior.Revision || actual.FrameworkTaskID!=prior.FrameworkTaskID{t.Fatalf("readback %s %v",actual.Status,err)}\n  })\n }\n}\n')
 entries["Replace"][str(source/'internal/pilot/frame_cas_test.go')]=str(testfile.resolve())
 overlay.write_text(json.dumps(entries))
 env=dict(os.environ,CGO_ENABLED='0',GOOS='linux',GOARCH='amd64',GOTOOLCHAIN='local',GOPROXY='off')
 go=Path.home()/'.local/opt/go-1.25.4/bin/go'
 subprocess.run([go.parent/'gofmt','-w',gofile,af,storefile,testfile],check=True)
 subprocess.run([go,'test','-vet=off','-overlay',overlay,'-count=1','-run','TestAbilityDebug|TestAbilityFramework|TestFrameCAS','./internal/pilot'],cwd=source,env=env,check=True)
 binary=(scratch/'semantic-pilot').resolve()
 subprocess.run([go,'build','-overlay',overlay,'-trimpath','-buildvcs=false','-tags=netgo,osusergo','-o',binary,'./cmd/semantic-pilot'],cwd=source,env=env,check=True)
 print('rebuilt',digest(binary)[:14],flush=True)
 assert digest(binary)!=digest(q/'pilot-interval/vision-pilot')
 for side in ('independent','joint'):
  parent=read(q/'vision-worker-v1'/side/'seal.json')
  base=Path(parent['image']).resolve()
  assert parent['verified'] and digest(base)==parent['top_sha256']
  path=(root/side).resolve()
  path.mkdir()
  image=path/'seed.img'
  with tempfile.TemporaryDirectory(dir=path) as tmp:
   raw=Path(tmp)/'source.raw'
   subprocess.run([QIMG,'convert','-f','qcow2','-O','raw',base,raw],check=True)
   def debug(line,write=False):
    return subprocess.run([DEBUGFS]+(['-w']if write else [])+['-R',line,raw],capture_output=True,check=True).stdout
   for p in ('/opt/embodied-platform/bin/semantic-pilot','/opt/embodied-platform/robot-bundles/'+BUNDLE+'/bin/semantic-pilot'):
    prior=hashlib.sha256(debug('cat '+p)).hexdigest()
    print(side,'source',prior[:14],flush=True)
    assert prior==digest(q/'vision-result-v1/pilot/semantic-pilot')
    debug('rm '+p,True)
    debug('write '+str(binary)+' '+p,True)
    debug('set_inode_field '+p+' mode 0100755',True)
    assert hashlib.sha256(debug('cat '+p)).hexdigest()==digest(binary) and b'0755' in debug('stat '+p)
   subprocess.run([QIMG,'create','-q','-f','qcow2','-F','raw','-b',raw,image],check=True)
   subprocess.run([QIMG,'rebase','-q','-f','qcow2','-F','qcow2','-b',base,image],check=True)
   subprocess.run([QIMG,'compare','-q','-f','qcow2','-F','raw',image,raw],check=True)
  chain=json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
  change={'semantic-pilot':dict(before=prior,after=digest(binary))}
  seal=dict(parent,measurement_revision=root.name,image=str(image),image_inode=image.stat().st_ino,top_sha256=digest(image),bytes_allocated=image.stat().st_blocks*512,chain=chain,modules={**parent['modules'],**change},measurement_modules={**parent['measurement_modules'],**change},parent_sha256=parent['top_sha256'])
  persist(path/'seal.json',seal)
  print(side,'verified',flush=True)

sys.path.insert(0,str(w))
import run_formal_motion as fm
def create(p,code):
 compile(code,str(p),'exec')
 if p.exists():assert p.read_text()==code,p
 else:
  with p.open("x")as f:f.write(code)
 return p
def swap(s,a,b):
 assert s.count(a)==1,a
 return s.replace(a,b)



clock=create(w/'vision-cas-v1-clock.py',swap((w/'vision-worker-v1-clock.py').read_text(),'spec["revision"]=="vision-worker-v1"','spec["revision"]=="vision-cas-v1"'))
launch=create(dest/'vision-cas-v1-qual.py',swap((dest/'vision-worker-v1-qual.py').read_text(),'vision-worker-v1-clock.py','vision-cas-v1-clock.py'))
files=[clock,launch,Path(__file__),gofile,af,storefile,testfile]
jobs=read(dest/'vision-worker-v1-qual.json')['runs']
for row in jobs:
 name=row['directory'].rsplit('-r',1)[0]+'-r28'
 seal=read(root/row['side']/'seal.json')
 assert seal['verified'] and seal['parent_sha256']==row['seed_image'] and seal['kernel']==row['kernel']
 row.update(index=28,pair=23,directory=name,revision=revision,seed_image=seal['top_sha256'],capture_cas=True,registered=fm.stamp())
 row['source_sha256'].update({str(f):digest(f)for f in files})
 assert not any(p.exists() for p in [b/name, q/'jobs'/(name+'.json'),q/'runs'/(name+'.json'),Path('/tmp')/('eos-'+name[3:])])
 assert all(digest(Path(p))==h for p,h in row['source_sha256'].items())
assert not list(fm.qemu_pids())
persist(launch.with_suffix('.json'),dict(runs=jobs,formal=False))
with launch.with_suffix('.log').open('x')as out:
 p=subprocess.Popen([sys.executable,'-Bu',str(launch)],start_new_session=True,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT)
 print(p.pid)

end=time.monotonic()+25
while not (q/'jobs'/(jobs[0]['directory']+'.json')).is_file():
 if p.poll()!=None or time.monotonic()>end:raise RuntimeError('No new registered first guest')
 time.sleep(.4)
with launch.with_suffix('.audit.log').open('x')as out:
 watcher=subprocess.Popen([sys.executable,'-Bu',str(d/'watch_vision_qualification_pair.py'),str(launch)],start_new_session=True,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT)
 print('watcher',watcher.pid)
