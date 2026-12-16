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
root=q/'vision-result-v1'
with ExitStack() as stack:
 full_lock(stack)
 assert not list(qemu_pids())
 root.mkdir()
 scratch=root/'pilot'
 def sub(s,old,new):
  assert s.count(old)==1,old[:80]
  return s.replace(old,new)
 old=q/'vision-status-v6/pilot/semantic-pilot-src'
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
 a=af.read_text()
 mark='return AbilityTask{TaskID: taskID}, nil'
 a=sub(a,mark,'''if complete, _ := ctx.Value(captureCompletionKey{}).(*captureCompletion); complete != nil {
   complete.accept(ctx, instanceID, taskName, taskID, input, payload)
  }
  '''+mark)
 af.write_text(a)
 src=gofile.read_text()+"\n// This short-lived result is private to one StartTask. Consume only the\n// framework's completed, identity-matched, read-only RGBD record.\ntype captureCompletionKey struct{}\ntype captureCompletion struct {\n id string\n instance string\n frameworkID string\n state AbilityExecution\n valid bool\n}\nfunc (a *captureCompletion) accept(ctx context.Context, instance, task, taskID string, input, payload map[string]any) {\n if a == nil || ctx.Err()!=nil || task!=\"CaptureRGBD\" || instance!=a.instance || taskID==\"\" ||\n    a.id==\"\" || input[\"invocation_id\"]!=a.id { return }\n record:=payload\n if nested,ok:=payload[\"execution\"].(map[string]any);ok{record=nested}\n if record[\"invocation_id\"]!=a.id || record[\"task_name\"]!=\"CaptureRGBD\" || record[\"status\"]!=\"succeeded\" { return }\n state,err:=decodeAbilityExecution(payload)\n if err!=nil || state.Status!=\"succeeded\" || len(state.Error)!=0 { return }\n items,ok:=state.Result[\"artifact_candidates\"].([]any)\n if !ok || len(items)!=2 { return }\n seen:=map[string]bool{}\n for _,v:=range items{\n  frame,ok:=v.(map[string]any)\n  if !ok { return }\n  sensor,ok:=frame[\"sensor_id\"].(string)\n  if !ok || seen[sensor] || (sensor!=\"camera.depth\" && sensor!=\"camera.rgb\") { return }\n  id,ok:=frame[\"candidate_id\"].(string)\n  if !ok || id==\"\" || frame[\"sequence\"]==nil || frame[\"generation\"]==nil { return }\n  seen[sensor]=true\n }\n a.frameworkID=taskID\n a.state=state\n a.valid=true\n}\n"
 src=sub(src,'task, err := s.Client.StartTask(visionDebugContext(ctx, request.TaskName),','''startCtx:=visionDebugContext(ctx, request.TaskName)
  var completion *captureCompletion
  if request.TaskName=="CaptureRGBD" {
   completion=&captureCompletion{id:request.InvocationID,instance:request.AbilityInstanceID}
   startCtx=context.WithValue(startCtx,captureCompletionKey{},completion)
  }
  task, err := s.Client.StartTask(startCtx,''')
 src=sub(src,'s.startMonitor(request.ID)','s.startMonitorWithCompletion(request.ID,completion)')
 marker='func (s *AbilityDebugService) startMonitor(id string) {'
 src=sub(src,marker,marker+'''
  s.startMonitorWithCompletion(id,nil)
 }
 func (s *AbilityDebugService) startMonitorWithCompletion(id string, completion *captureCompletion) {''')
 src=sub(src,'go s.monitor(ctx, id)','''if completion!=nil && completion.valid {
   ctx=context.WithValue(ctx,captureCompletionKey{},completion)
  }
  go s.monitor(ctx, id)''')
 src=sub(src,'state, pollErr := s.Client.GetExecution(readCtx, execution.AbilityInstanceID, execution.InvocationID, 0)','''var state AbilityExecution
  var pollErr error
  complete, _ := ctx.Value(captureCompletionKey{}).(*captureCompletion)
  if poll==0 && complete!=nil && complete.valid && ctx.Err()==nil && execution.Status=="running" &&
    execution.TaskName=="CaptureRGBD" && execution.InvocationID==id && id==complete.id &&
    execution.AbilityInstanceID==complete.instance && execution.FrameworkTaskID==complete.frameworkID {
   stampVision(id,"framework_completion_used")
   state=complete.state
  }else{
   state,pollErr=s.Client.GetExecution(readCtx, execution.AbilityInstanceID, execution.InvocationID, 0)
  }''')
 gofile.write_text(src)
 
 env=dict(os.environ,CGO_ENABLED='0',GOOS='linux',GOARCH='amd64',GOTOOLCHAIN='local',GOPROXY='off')
 go=Path.home()/'.local/opt/go-1.25.4/bin/go'
 subprocess.run([go.parent/'gofmt','-w',gofile,af],check=True)
 subprocess.run([go,'test','-vet=off','-overlay',overlay,'-count=1','-run','TestAbilityDebug|TestAbilityFramework','./internal/pilot'],cwd=source,env=env,check=True)
 binary=(scratch/'semantic-pilot').resolve()
 subprocess.run([go,'build','-overlay',overlay,'-trimpath','-buildvcs=false','-tags=netgo,osusergo','-o',binary,'./cmd/semantic-pilot'],cwd=source,env=env,check=True)
 print('rebuilt',digest(binary)[:14],flush=True)
 assert digest(binary)!=digest(q/'pilot-interval/vision-pilot')
 for side in ('independent','joint'):
  parent=read(q/'vision-http-v1'/side/'seal.json')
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
    assert prior==digest(q/'vision-status-v6/pilot/semantic-pilot')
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

import run_formal_motion as fm
st=read(w/'matched-vision-state.json')
assert st['phase']!='running' and st['directory'].endswith('cycles-r18') and not list(fm.qemu_pids())
def create(p,code):
 compile(code,str(p),'exec')
 with p.open("x")as f:f.write(code)
 return p
clock=create(w/'vision-result-v1-clock.py',sub((w/'vision-http-v2-clock.py').read_text(),'spec["revision"]=="vision-http-v1"','spec["revision"]=="vision-result-v1"'))
launch=create(dest/'vision-result-v1-qual.py',sub((dest/'vision-http-v2-qual.py').read_text(),'vision-http-v2-clock.py','vision-result-v1-clock.py'))
files=[clock,launch,Path(__file__),gofile,af]
jobs=read(dest/'vision-http-v2-qual.json')['runs']
for row in jobs:
 name=row['directory'].rsplit('-r',1)[0]+'-r19'
 seal=read(root/row["side"]/'seal.json')
 assert seal['verified'] and seal['parent_sha256']==row['seed_image'] and seal['kernel']==row['kernel']
 row.update(index=19,pair=14,directory=name,revision=root.name,seed_image=seal['top_sha256'],capture_terminal=True,registered=fm.stamp())
 row['source_sha256'].update({str(f):digest(f)for f in files})
 assert not any(p.exists() for p in [b/name, q/'jobs'/(name+'.json'),q/'runs'/(name+'.json'),Path('/tmp')/('eos-'+name[3:])])
 assert all(digest(Path(p))==h for p,h in row['source_sha256'].items())
persist(launch.with_suffix('.json'),dict(runs=jobs,formal=False))
with launch.with_suffix('.log').open('x')as out:
 p=subprocess.Popen([sys.executable,'-Bu',str(launch)],start_new_session=True,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT)
 print('launch',p.pid)
