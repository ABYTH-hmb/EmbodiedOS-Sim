"""Build F1-only timing probes. The sealed parent and normal launcher remain usable."""
from pathlib import Path
import os, ast, sys, hashlib, tempfile, json, subprocess
from stage_load_probe import QIMG, DEBUGFS, read, sha

REV = "stop-trace-v1"
BASE = "lift-stage-v1"
SRC = Path(__file__).resolve().parents[2] / "platform/guest"

def once(body, needle, new):
    assert body.count(needle)==1, (needle, body.count(needle))
    return body.replace(needle, new, 1)

def go_trace(body, part):
    if part != "runner":
        missing = [pkg for pkg in ("os","time","encoding/json") if '\t"'+pkg+'"' not in body]
        imports = ''.join('\t"'+pkg+'"\n' for pkg in missing)
        body = once(body, "import (\n", "import (\n"+imports)
        body += r'''
// F1 timestamps share the guest wall clock. Flush after the original handler.
type f1Trace struct {
    Part string
    ID string
    At map[string]int64
}
func (f f1Trace) mark(name string) { f.At[name]=time.Now().UnixNano() }
func (f f1Trace) flush() {
    f.mark("return")
    b, err := json.Marshal(f)
    if err != nil { return }
    file, err := os.OpenFile("/tmp/embodied-ability-stop-trace.jsonl",os.O_APPEND|os.O_CREATE|os.O_WRONLY,0600)
    if err == nil { _, _ = file.Write(append(b, '\n')); _ = file.Close() }
}
'''
    cls, steps = {
        "server": ("s *Service", [('admitted','\tdefer admission.Unlock()'),('save','\texecution.Status = "stopping"'),('send','\t_, err = s.sendCommand(execution.PilotInstanceID, "execution.stop"')]),
        "pilot": ("r *SkillRuntime",[('decisions','\tactive.stopDecisions()'),('save','\texecution.Status = SkillStopping'),('cancel','\tif canceler, ok := r.agent.'),('actions','\tactive.mu.Lock()\\n\tcurrent :='.replace('\\n','\n')),('dispatch','\tfor _, actionID := range current {')]),
        "runner": ("r *Runner",[('save','\texecution.Status = ActionStopping'),('http','\tstate, err := r.client.StopExecution(')])
    }[part]
    pos=body.index("func ("+cls+") Stop(")
    start=body.index("\n",pos)+1
    end=body.index("\n}",start)
    chunk=body[start:end]
    for k,line in steps:
        chunk=once(chunk,line,'\tf1.mark("'+k+'")\n'+line)
    return body[:start]+'\tf1 := f1Trace{"'+part+'",executionID,map[string]int64{}}\n\tf1.mark("entry")\n\tdefer f1.flush()\n'+chunk+body[end:]


WAL_REV="stop-wal-v1"
from stage_atomic_stop import REVISION as ATOMIC_REV

def use_wal(part, source):
    """Only change the two F1 single-connection journals. No batching or deferred writes."""
    if part=="store":
        source=once(source,'\t"database/sql"','\t"database/sql"\n\t"os"')
        marker='\tstore := &SQLiteStore{db: db}'
        return once(source,marker,r'''    var mode string
    var syncMode int
    if err := db.QueryRow("PRAGMA journal_mode=WAL").Scan(&mode); err != nil { return nil, err }
    if mode != "wal" { return nil, fmt.Errorf("pilot journal mode %q",mode) }
    if _, err := db.Exec("PRAGMA synchronous=FULL"); err != nil { return nil, err }
    if err := db.QueryRow("PRAGMA synchronous").Scan(&syncMode); err != nil { return nil, err }
    if syncMode != 2 { return nil, errors.New("pilot sync mode mismatch") }
    f, err := os.OpenFile("/tmp/embodied-ability-stop-db.jsonl",os.O_APPEND|os.O_WRONLY|os.O_CREATE,0600)
    if err != nil { return nil,err }
    err = json.NewEncoder(f).Encode(map[string]any{"part":"pilot","journal":mode,"synchronous":syncMode})
    _ = f.Close()
    if err != nil { return nil,err }
'''+marker)
    if part=="execution":
        marker='        self._db = sqlite3.connect(str(database_path), check_same_thread=False)'
        return once(source,marker,marker+'''
        if str(database_path) != ":memory:":
            mode = self._db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            self._db.execute("PRAGMA synchronous=FULL")
            sync_mode = self._db.execute("PRAGMA synchronous").fetchone()[0]
            if (mode,sync_mode) != ("wal",2):
                raise RuntimeError("ability journal mode mismatch")
            with open("/tmp/embodied-ability-stop-db.jsonl", "a") as audit:
                audit.write(json.dumps(dict(part="execution",journal=mode,synchronous=sync_mode))+"\\n")''')
    return source

def build(work, folder, revision=REV):
    assert revision in (REV,WAL_REV)  # Atomic stop reuses both verified WAL binaries.
    sys.path.insert(0,str(SRC))
    import prepare
    prefix=work/'ce-validation/reviews/server-baseline-v1'
    os.environ.update(GOPROXY="off",GOTOOLCHAIN="local",PATH=str(Path.home()/".local/opt/go-1.25.4/bin")+":"+str(prefix)+":"+os.environ["PATH"])
    patch=prepare.patch_semantic_sources
    def timed(tmp, component, paths, patches):
        changes = {"internal/robot/service.go":"server"} if component=="server" else {
            "internal/pilot/runner.go":"runner", "internal/pilot/runtime.go":"pilot"}
        if revision==WAL_REV and component=="pilot":
            changes["internal/pilot/store.go"]="store"
        src, overlay=patch(tmp,component,tuple(dict.fromkeys((*paths,*changes))),patches)
        for path,part in changes.items():
            local=Path(read(overlay)["Replace"][str(src/path)])
            local.write_text(use_wal(part,local.read_text()) if part=="store" else go_trace(local.read_text(),part))
        return src,overlay
    target=folder/"bin"
    bundle=folder/"robot-bundles"/prepare.BUNDLE/"bin"
    folder.mkdir(parents=True,exist_ok=False)
    for name in ("original","trace"):
        dest=folder/name
        (dest/"bin").mkdir(parents=True)
        bundled=dest/bundle.relative_to(folder)
        bundled.mkdir(parents=True)
        (bundled/"semantic-pilot").touch()
        prepare.patch_semantic_sources=timed if name=="trace" else patch
        try:
            prepare.build_compatible_pilot(dest,dest)
            prepare.build_compatible_server(dest,dest,wait_for_robot=False,fresh_model_connections=True,early_eof_retry=True)
        finally:
            prepare.patch_semantic_sources=patch
        print(name, [sha(p)[:14] for p in sorted((dest/'bin').glob('semantic-*'))],flush=True)

PY_PATHS = {"execution":"r1pro_abilities/execution.py","mujoco":"semantic_robot_sdk_r1pro/backends/mujoco.py"}
HOST_BASE = "0c85936a746406f5a125c127ee97b2f35ae70bfa748566d4dcc377f7664a27e4"

def trace_py(name, source, revision=REV):
    if revision in (WAL_REV,ATOMIC_REV):
        source=use_wal(name,source)
    start = source.index("    def stop(self, ")
    end = source.index("\n    def ", start+1)
    seg = source[start:end]
    header, body = seg.split("\n",1)
    changes = {
        "execution": [("lock","            record = self._require(invocation_id)"),
                      ("save",'            record.phase = "stopping"'),
                      ("saved","            command_ids = record.command_ids"),
                      ("sdk","                command = sdk.safety.stop_and_hold("),
                      ("snapshot","                holding = sdk.state.snapshot().in_hold"),
                      ("evidence","            confirmed = (")],
        "mujoco": [("get","        before = self.command(robot_id, command_id)"),
                   ("checked","        if before.status in {"),
                   ("post",'            return self._command(self._json("POST", path, {}))')]
    }
    for k,line in changes[name]:
        indent=line[:len(line)-len(line.lstrip())]
        body=once(body,line,indent+'f1_at["'+k+'"] = f1_time.time_ns()\n'+line)
    import textwrap
    subject="invocation_id" if name=="execution" else "command_id"
    instrumented=header+'''
        import time as f1_time
        f1_at = {"entry": f1_time.time_ns()}
        try:
'''+textwrap.indent(body,"    ")+'''
        finally:
            f1_at["return"] = f1_time.time_ns()
            try:
                import json as f1_json
                with open("/tmp/embodied-ability-stop-trace.jsonl", "a") as out:
                    out.write(f1_json.dumps(dict(Part="'''+name+'''",ID='''+subject+''',At=f1_at))+"\\n")
            except OSError:
                pass
'''
    out=source[:start]+instrumented+source[end:]
    if revision==ATOMIC_REV and name=="mujoco":
        from stage_atomic_stop import sdk
        out=sdk(out)
    ast.parse(out)
    return out

def host_trace(path, out):
    assert sha(path)==HOST_BASE
    body=path.read_text()
    for method,fn in (("stop_command","stop_robot"),("hold_robot","hold_robot")):
        start=body.index("    def "+method+"(")
        end=body.index("\n    def ",start+1)
        section=body[start:end]
        section=once(section,"        with self._condition:\n            "+("command =" if method=="stop_command" else "for command"),
                     '        f1_at={"entry": time.monotonic_ns()}\n        with self._condition:\n            f1_at["lock"]=time.monotonic_ns()\n            '+("command =" if method=="stop_command" else "for command"))
        cmd="self._physics_call(lambda: self.components.robots."+fn+"(robot_id))"
        indent=" "*(12 if method=="stop_command" else 8)
        subject="command_id" if method=="stop_command" else "robot_id"
        lines=['f1_at["queue"]=time.monotonic_ns()', 'def f1_apply():','    f1_at["physics"]=time.monotonic_ns()',
               '    self.components.robots.'+fn+'(robot_id)','    f1_at["effect"]=time.monotonic_ns()',
               'self._physics_call(f1_apply)','f1_at["return"]=time.monotonic_ns()','try:',
               '    with open('+repr(str(out.resolve()/'host-stop-timing.jsonl'))+', "a") as f1_out:',
               '        f1_out.write(json.dumps(dict(Part="'+method+'",ID='+subject+',At=f1_at))+"\\n")',
               'except OSError:', '    pass']
        section=once(section,cmd,("\n"+indent).join(lines))
        body=body[:start]+section+body[end:]
    ast.parse(body)
    path.write_text(body)
    return sha(path)

def descriptor(parent, dest, modules, chain, revision):
    assert revision in (REV,WAL_REV,ATOMIC_REV)
    archive=dest.parents[1]/"reviews"
    builder=archive/"stage_stop_trace_v1.py" if revision==REV else archive/"stage_stop_wal_v1.py" if revision==WAL_REV else Path(__file__)
    extra={}
    if revision==ATOMIC_REV:
        import stage_atomic_stop
        extra["atomic_builder"]=sha(Path(stage_atomic_stop.__file__))
    image=dest/"seed.img"
    return dict(parent, measurement_revision=revision, image=str(image), image_inode=image.stat().st_ino,
                top_sha256=sha(image), chain=chain, bytes_allocated=image.stat().st_blocks*512,
                modules={**parent["modules"],**modules},measurement_modules={**parent["measurement_modules"],**modules},
                stop_parent=parent["top_sha256"],stop_modules=modules,stop_builder=sha(builder),host_base=HOST_BASE,**extra)

def binaries(q,revision):
    return q/(WAL_REV if revision==ATOMIC_REV else revision)/"binaries"

def verify(work, group, seal):
    revision=seal["measurement_revision"]
    assert revision in (REV,WAL_REV,ATOMIC_REV)
    q=work.resolve()/"ce-validation"
    dest=q/revision/group
    parent=read(q/BASE/group/"seal.json")
    base=Path(parent["image"])
    assert sha(base)==parent["top_sha256"]
    modules={}
    for name in PY_PATHS:
        original=dest/(name+".original.py")
        content=trace_py(name,original.read_text(),revision).encode()
        modules[name]=dict(before=sha(original),after=hashlib.sha256(content).hexdigest())
    for name in ("semantic-pilot","semantic-server"):
        modules[name]=dict(before=sha(binaries(q,revision)/"original/bin"/name),after=sha(binaries(q,revision)/"trace/bin"/name))
    for name,item in modules.items():
        if name in parent["modules"]:
            assert parent["modules"][name]["after"]==item["before"]
    chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",dest/"seed.img"]))
    assert Path(chain[0]["full-backing-filename"]).samefile(base)
    assert seal==descriptor(parent,dest,modules,chain,revision)
    return parent

def stage(work,group,revision=REV):
    assert revision in (REV,WAL_REV,ATOMIC_REV)
    sys.path.insert(0,str(SRC))
    from prepare import BUNDLE
    from measurement_kernel import inode_reader_kernel
    q=work.resolve()/"ce-validation"
    parent=read(q/BASE/group/"seal.json")
    base=Path(parent["image"])
    inode_reader_kernel(work.resolve(),group,parent,parent["control_kernel"])
    assert sha(base)==parent["top_sha256"]
    dest=q/revision/group
    dest.mkdir(exist_ok=False)
    image=dest/"seed.img"
    root=read(work.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    modules={}
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        folder=Path(tmp)
        raw=folder/"base.raw"
        subprocess.run([QIMG,"convert","-f","qcow2","-O","raw",base,raw],check=True)
        def debug(cmd,write=False):
            args=[DEBUGFS]+(["-w"] if write else [])+["-R",cmd,raw]
            return subprocess.run(args,capture_output=True,check=True).stdout
        targets={k:[root+"/"+v] for k,v in PY_PATHS.items()}
        targets.update({"semantic-server":["/opt/embodied-platform/bin/semantic-server"],
                        "semantic-pilot":["/opt/embodied-platform/bin/semantic-pilot",
                                          "/opt/embodied-platform/robot-bundles/"+BUNDLE+"/bin/semantic-pilot"]})
        for name,paths in targets.items():
            for path in paths:
                old=debug("cat "+path)
                assert old
                if name in PY_PATHS:
                    (dest/(name+".original.py")).write_bytes(old)
                    new=folder/Path(path).name
                    new.write_text(trace_py(name,old.decode(),revision))
                else:
                    assert old==(binaries(q,revision)/"original/bin"/name).read_bytes(), (name,hashlib.sha256(old).hexdigest())
                    new=binaries(q,revision)/"trace/bin"/name
                debug("rm "+path,True)
                debug("write "+str(new)+" "+path,True)
                if name not in PY_PATHS:
                    debug("set_inode_field "+path+" mode 0100755",True)
                    assert b"0755" in debug("stat "+path)
                else:
                    cache=str(Path(path).parent/"__pycache__"/(Path(path).stem+".cpython-313.pyc"))
                    if debug("stat "+cache):debug("rm "+cache,True)
                    assert not debug("stat "+cache)
                assert debug("cat "+path)==new.read_bytes()
                modules[name]=dict(before=hashlib.sha256(old).hexdigest(),after=sha(new))
        solver=debug("cat "+root+"/semantic_robot_sdk_r1pro/providers/local_kinematics.py")
        assert hashlib.sha256(solver).hexdigest()==parent["original_solver_sha256"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","qcow2","-b",base,image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    seal=descriptor(parent,dest,modules,chain,revision)
    assert verify(work,group,seal)==parent
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    print(group,seal["top_sha256"][:14],flush=True)
