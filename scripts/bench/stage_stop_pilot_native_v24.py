"""Use native SQLite within the original v11 Pilot only. No workflow or timer changes."""
import os,sys,tempfile,hashlib,subprocess,json
from pathlib import Path
import stage_stop_trace as old
import stage_stop_snapshot_v8 as pilot
import stage_stop_wire_v11 as previous
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once
REV='stop-pilot-native-v24'


def native_runtime(body):
    body=once(body,'import (\n','import (\n    native "github.com/mattn/go-sqlite3"\n')
    return once(body,'f1.mark("entry")','''f1.mark("entry")
    _,version,_:=native.Version()
    f1.At["nativeSQLite"]=int64(version)''')

def build(work,folder):
    sys.path.insert(0,str(SRC))
    import prepare
    prefix=work/'ce-validation/reviews/server-baseline-v1'
    cc=str(prefix/'x86_64-linux-musl-gcc')
    folder.mkdir(parents=True)
    mod=folder/'pilot.mod'
    sm=folder/'pilot.sum'
    src=Path(prepare.HERE).parent/'semantic'
    mod.write_text((src/'go.mod').read_text()+'\nrequire github.com/mattn/go-sqlite3 v1.14.24\n')
    sm.write_text((src/'go.sum').read_text()+'\ngithub.com/mattn/go-sqlite3 v1.14.24 h1:tpSp2G2KyMnnQu99ngJ47EIkWVmliIizyZBfPrBWDRM=\ngithub.com/mattn/go-sqlite3 v1.14.24/go.mod h1:Uh1q+B4BYcTPb+yiD3kU8Ct7aC0hY9fxUwlHK0RXw+Y=\n')
    os.environ.update(GOPROXY=(work/'postcompare/deps').as_uri(),GOAUTH='off',GOWORK='off',GOTOOLCHAIN='local',
        PATH=str(Path.home()/".local/opt/go-1.25.4/bin")+":"+str(prefix)+":"+os.environ["PATH"])
    dl=json.loads(subprocess.check_output(['go','mod','download','-json','-modfile='+str(mod),'github.com/mattn/go-sqlite3'],cwd=src))
    assert dl['Sum']=='h1:tpSp2G2KyMnnQu99ngJ47EIkWVmliIizyZBfPrBWDRM=' and dl['GoModSum']=='h1:Uh1q+B4BYcTPb+yiD3kU8Ct7aC0hY9fxUwlHK0RXw+Y='
    print('verified local module',dl['Version'],dl['Sum'],flush=True)
    os.environ.update(GOPROXY='off')
    files={'internal/pilot/runner.go':'runner','internal/pilot/runtime.go':'pilot','internal/pilot/store.go':'store',
           'internal/pilot/store_test.go':'test','cmd/semantic-pilot/main.go':'main'}
    base=work/'ce-validation'/pilot.REV/'pilot/semantic-pilot-src'
    target=folder/'semantic-pilot-src'
    mapping={}
    for f in base.rglob('*.go'):
        key=str(f.relative_to(base)); mapping[key]=f.read_text()
    mapping['cmd/semantic-pilot/main.go']=(src/'cmd/semantic-pilot/main.go').read_text()
    overlay=target/'overlay.json'
    replacements={}
    for name,body in mapping.items():
        local=target/name;local.parent.mkdir(parents=True,exist_ok=True)
        if files.get(name) in ('test','main'):
            body=once(body,'_ "modernc.org/sqlite"','_ "github.com/mattn/go-sqlite3"')
            body=body.replace('sql.Open("sqlite",','sql.Open("sqlite3",')
            if files[name]=='main':
                body=once(body,'filepath.Join(dataDir, "pilot.db"))','filepath.Join(dataDir, "pilot.db")+"?_busy_timeout=0")')
        if files.get(name)=='pilot':body=native_runtime(body)
        local.write_text(body)
        if files.get(name)in ('test','main','pilot'):subprocess.run(['gofmt','-w',local],check=True)
        replacements[str(src/name)]=str(local)
    overlay.write_text(json.dumps({'Replace':replacements}))
    assert 'nativeSQLite' in (target/'internal/pilot/runtime.go').read_text()
    assert 'sql.Open("sqlite3"' in (target/'cmd/semantic-pilot/main.go').read_text()
    env=dict(os.environ,CGO_ENABLED='1',CC=cc,GOOS='linux',GOARCH='amd64')
    opts=['-modfile='+str(mod),'-mod=readonly','-overlay',str(overlay),'-buildvcs=false','-tags=netgo,osusergo','-ldflags=-linkmode=external -extldflags=-static']
    subprocess.run(['go','test',*opts,'-vet=off','-count=1','-run','^Test(PairedStopPreservesOwnerAndTerminal|SQLiteStore.*|Runner.*Stop.*|DecisionStopCancelsExistingAndLateRequests)$','-v','./internal/pilot'],cwd=src,env=env,check=True)
    (folder/'bin').mkdir()
    binary=folder/'bin/semantic-pilot'
    subprocess.run(['go','build',*opts,'-trimpath','-o',binary,'./cmd/semantic-pilot'],cwd=src,env=env,check=True)
    assert 'statically linked'in subprocess.check_output(['file',binary],text=True)
    assert 'github.com/mattn/go-sqlite3' in subprocess.check_output(['go','version','-m',binary],text=True)
    print('verified static pilot',sha(binary),flush=True)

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
    assert parent['verified'] and sha(base)==parent['top_sha256']==seal['native_parent'] and atomic['top_sha256']==seal['pair_parent']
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
              top_sha256=sha(image),chain=chain,pair_revision=REV,native_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print(group,seal["top_sha256"][:14],flush=True)


