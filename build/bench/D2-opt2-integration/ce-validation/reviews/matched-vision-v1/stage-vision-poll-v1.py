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
root=q/'vision-poll-v1'
revision=root.name
st=read(w/'matched-vision-state.json')
prev=read(dest/'vision-recheck-v1-qual.audit.json')
assert prev['paired'] and not prev['both_passed'] and all(v['capture_terminal_used'] for v in prev['results'])
assert st['phase']!='running' and st['directory'].endswith('cycles-r32')
assert any(r['rejects']==1 and r['timing_ms']['receive']>600 and r['snapshot_encoding']=='gzip' for r in prev['results'])
with ExitStack() as stack:
 full_lock(stack)
 assert not list(qemu_pids())
 root.mkdir()
 scratch=root/'pilot'
 def sub(s,old,new):
  assert s.count(old)==1,old[:80]
  return s.replace(old,new)
 old=q/'vision-cas-v1/pilot/semantic-pilot-src'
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
 helper='func captureWaitInterval(interval, elapsed time.Duration, capture bool) time.Duration {\n // Keep the framework interval while the paired camera is still starting.\n // Switch to the fast terminal check within 1.2 s; a slow GET may itself\n // have used this budget. Never extend caller deadlines or retry a start.\n if capture && elapsed < 1200*time.Millisecond {\n  return min(interval,1200*time.Millisecond-elapsed)\n }\n return min(interval,25*time.Millisecond)\n}\n'
 tests='package pilot\nimport("testing";"time")\nfunc TestCaptureCadence(t *testing.T){\n for _, c:=range []struct{ms,spent int; paired bool; want int}{\n {200,0,true,200},{200,1100,true,100},{200,1200,true,25},{200,2000,true,25},\n {200,0,false,25},{10,0,true,10},{10,3000,true,10},\n }{\n if got:=captureWaitInterval(time.Duration(c.ms)*time.Millisecond,time.Duration(c.spent)*time.Millisecond,c.paired);got!=time.Duration(c.want)*time.Millisecond{t.Fatal(c,got)}\n }\n}\n'

 code=af.read_text()
 mark='func (c *AbilityFrameworkClient) waitTask('
 code=sub(code,mark,'type captureCadenceKey struct{}'+chr(10)+helper+mark)
 code=sub(code,'payload, err := c.waitTask(ctx, instanceID, taskID)','''waitContext := ctx
    if taskName=="CaptureRGBD" && taskID!="" {
      if ids,ok:=input["sensor_ids"].([]any);ok && len(ids)==2 && ids[0]=="camera.rgb" && ids[1]=="camera.depth" {
       waitContext=context.WithValue(ctx,captureCadenceKey{},taskID)
      }
    }
    payload, err := c.waitTask(waitContext,instanceID,taskID)''')
 mark='for poll := 0; ; poll++ {'
 code=sub(code,mark,'''pollBegin := time.Now()
    capHint,_ := ctx.Value(captureCompletionKey{}).(*captureCompletion)
    paired := taskID!="" && ctx.Value(captureCadenceKey{})==taskID && capHint != nil && capHint.id != "" && capHint.instance == instanceID && ctx.Value(visionStatusRead{})==true
    for poll := 0; ; poll++ {
      if paired { stampVision(capHint.id,fmt.Sprintf("capture_poll_%03d",poll)) }''')
 code=sub(code,'wait = 25 * time.Millisecond','''wait = captureWaitInterval(wait,time.Since(pollBegin),paired)
     if paired && wait > 25*time.Millisecond {stampVision(capHint.id,fmt.Sprintf("capture_backoff_%03d",poll))}''')
 af.write_text(code)
 testfile=gofile.with_name('capture_wait_test.go')
 testfile.write_text(tests)
 entries["Replace"][str(source/'internal/pilot/capture_wait_test.go')]=str(testfile.resolve())
 overlay.write_text(json.dumps(entries))
 env=dict(os.environ,CGO_ENABLED='0',GOOS='linux',GOARCH='amd64',GOTOOLCHAIN='local',GOPROXY='off')
 go=Path.home()/'.local/opt/go-1.25.4/bin/go'
 subprocess.run([go.parent/'gofmt','-w',gofile,af,storefile,testfile],check=True)
 subprocess.run([go,'test','-vet=off','-overlay',overlay,'-count=1','-run','TestAbilityDebug|TestAbilityFramework|TestFrameCAS|TestCaptureCadence','./internal/pilot'],cwd=source,env=env,check=True)
 binary=(scratch/'semantic-pilot').resolve()
 subprocess.run([go,'build','-overlay',overlay,'-trimpath','-buildvcs=false','-tags=netgo,osusergo','-o',binary,'./cmd/semantic-pilot'],cwd=source,env=env,check=True)
 print('rebuilt',digest(binary)[:14],flush=True)
 assert digest(binary)!=digest(q/'pilot-interval/vision-pilot')
 for side in ('independent','joint'):
  parent=read(q/'vision-encoding-v1'/side/'seal.json')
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
    assert prior==digest(q/'vision-cas-v1/pilot/semantic-pilot')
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



clock=create(w/'vision-poll-v1-clock.py',swap((w/'vision-encoding-v1-clock.py').read_text(),'spec["revision"]=="vision-encoding-v1"','spec["revision"]=="vision-poll-v1"'))
launch=create(dest/'vision-poll-v1-qual.py',swap((dest/'vision-recheck-v1-qual.py').read_text(),'vision-encoding-v1-clock.py','vision-poll-v1-clock.py'))
files=[clock,launch,Path(__file__),gofile,af,storefile,testfile]
jobs=read(dest/'vision-recheck-v1-qual.json')['runs']
for row in jobs:
 name=row['directory'].rsplit('-r',1)[0]+'-r33'
 seal=read(root/row['side']/'seal.json')
 assert seal['verified'] and seal['parent_sha256']==row['seed_image'] and seal['kernel']==row['kernel']
 row.update(index=33,pair=28,directory=name,revision=revision,seed_image=seal['top_sha256'],capture_cadence=True,registered=fm.stamp())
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
