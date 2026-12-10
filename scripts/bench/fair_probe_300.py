#!/usr/bin/env python3
"""Manual Fair S3 probe. verify/guard/collect never boot or stop a guest."""
import argparse,ast,hashlib,io,json,os,re,shutil,socket,stat,subprocess,sys,tempfile,time,urllib.request,zipfile
from pathlib import Path
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/"build/guest/seed.img"
PATCH=ROOT/"platform/guest/patches/ability/fair-planner-timing.opt-in.patch"
OLD=Path("/tmp/eos-s3-1208-fair")
PRIVATE=Path("/tmp/eos-fair-t300-probe-r2")
PORT=13107
SRC=OLD/"s3-runner.py"
OLD_TAG="D2-Fair-S3-20261208"

BUNDLE="/opt/embodied-platform/robot-bundles/r1pro-mujoco-0.5.0-dev"
PKG=BUNDLE+"/python/venv/lib/python3.13/site-packages"
ENTRY="r1pro_abilities/entrypoint.py"
MOD="r1pro_abilities/fair_timing.py"
TAG="D2-Fair-S3-300-probe-r2"
def sha(b): return hashlib.sha256(b).hexdigest()
DEBUGFS=Path("/home/oslab/.local/opt/e2fsprogs-1.47.2/sbin/debugfs")
@lru_cache(maxsize=1)
def dbg_identity():
    if not DEBUGFS.is_file():raise RuntimeError("Missing project-pinned debugfs 1.47.2; no fallback to PATH")
    p=subprocess.run([str(DEBUGFS),"-V"],capture_output=True,check=True)
    s=(p.stderr+b"\n"+p.stdout).decode(errors="replace")
    if not re.search(r"\bdebugfs 1\.47\.2\b",s) or not re.search(r"EXT2FS Library version 1\.47\.2\b",s,re.I):
        raise RuntimeError("Both debugfs and its loaded ext2fs library must be 1.47.2")
    return {"debugfs":str(DEBUGFS.resolve()),"debugfs_version":"1.47.2","debugfs_sha256":sha(DEBUGFS.read_bytes())}
def dbg(image,op):
    dbg_identity()
    return subprocess.check_output([str(DEBUGFS),"-R",op,str(image)],stderr=subprocess.DEVNULL)
def change_private(image,op):
    dbg_identity()
    assert image==PRIVATE/"seed.img" and not image.is_symlink() and not image.samefile(BASE)
    p=subprocess.run([str(DEBUGFS),"-w","-R",op,str(image)],capture_output=True)
    extra=[l for l in p.stderr.decode(errors="replace").splitlines() if l.strip() and not l.startswith("debugfs 1.47.2 ")]
    if p.returncode or extra:
        raise RuntimeError("Pinned private image edit failed: rc="+str(p.returncode)+"; "+"; ".join(extra)[:300])
def bytefile(image,name):return dbg(image,"cat "+name)
def inputs(base):
    assert base.is_file()
    ent=bytefile(base,PKG+"/"+ENTRY)
    meta=json.loads((ROOT/"build/bench/D2-Fair-S3-20261208-t600-r1/fair-probe-validation.json").read_text())
    assert sha(ent)==meta["source_sha256"],"Unexpected installed entrypoint"
    assert sha(PATCH.read_bytes())==meta["patch_sha256"],"Unexpected timing patch"
    archive=bytefile(base,BUNDLE+"/abilities/r1pro-grasp-planning.zip")
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        main=z.read("main.py"); launcher=z.read("bin/ability")
    assert b'"${SEMANTIC_ABILITY_PYTHON:-python3}" "$ABILITY_ROOT/main.py"' in launcher
    assert b"from r1pro_abilities.entrypoint import run_ability" in main and b"R1ProGraspPlanning.V2" in main
    return ent,sha(archive)
def render(base,tmp):
    entry,zsha=inputs(base)
    (tmp/ENTRY).parent.mkdir(parents=True)
    (tmp/ENTRY).write_bytes(entry)
    subprocess.run(["patch","--batch","--forward","--fuzz=0","-p1","-i",str(PATCH)],cwd=tmp,check=True,stdout=subprocess.DEVNULL)
    # This is a separate diagnostic image, not the reference; scope activation to one role.
    q=tmp/ENTRY
    txt=q.read_text()
    point='            if ability_name == "R1ProGraspPlanning.V2" and os.environ.get("EMBODIED_FAIR_PLANNER_TIMING") == "1":'
    assert txt.count(point)==1
    txt=txt.replace(point,'            if ability_name == "R1ProGraspPlanning.V2":\n                os.environ["EMBODIED_FAIR_PLANNER_TIMING"] = "1"\n'+point)
    q.write_text(txt)
    q=tmp/MOD; txt=q.read_text()
    anchor='                os.write(fd, (message + "\\n").encode("ascii"))'
    assert txt.count(anchor)==1
    # Mirror the already sanitized records to the PRIVATE guest serial before snapshot teardown.
    txt=txt.replace('        def emit(message):','''        try:
            console_fd = os.open("/dev/console", os.O_WRONLY | os.O_NONBLOCK)
        except OSError:
            console_fd = None
        def emit(message):''')
    txt=txt.replace(anchor,anchor+'''
                if console_fd is not None:
                    os.write(console_fd, ("EOS_FAIR_T300 " + message + "\\n").encode("ascii"))''')
    q.write_text(txt)
    for f in (ENTRY,MOD):compile((tmp/f).read_bytes(),f,"exec")
    return {**dbg_identity(),"official_launcher_verified":True,"entry_cache_in_source":bool(bytefile(base,PKG+"/r1pro_abilities/__pycache__/entrypoint.cpython-313.pyc")),"entry_in":sha(entry),"entry_out":sha((tmp/ENTRY).read_bytes()),"probe_out":sha((tmp/MOD).read_bytes()),"planner_archive":zsha}
def insert_into_private(source,dest,tmp,expect):
    assert dest.is_file() and not dest.is_symlink() and not source.samefile(dest)
    assert dest.name=="seed.img" and dest.parent.resolve()==PRIVATE.resolve()
    for rel in (ENTRY,MOD):
        target=PKG+"/"+rel
        before=bytefile(dest,target)
        if rel==ENTRY:
            assert sha(before)==expect["entry_in"]
            change_private(dest,"rm "+target)
        else: assert not before
        change_private(dest,"write "+str(tmp/rel)+" "+target)
        got=bytefile(dest,target);wanted=(tmp/rel).read_bytes()
        if got!=wanted:
            raise RuntimeError(f"Offline readback mismatch for {rel}: expected {len(wanted)} B {sha(wanted)}; got {len(got)} B {sha(got)}")
    # Disallow timestamp/hash pyc shortcuts: only remove this private image's single entrypoint cache.
    cache=PKG+"/r1pro_abilities/__pycache__/entrypoint.cpython-313.pyc"
    if bytefile(dest,cache):
        change_private(dest,"rm "+cache)
    assert not bytefile(dest,cache),"Stale private entrypoint pyc remains"
    e,z=inputs(source);assert sha(e)==expect["entry_in"] and z==expect["planner_archive"]
    assert sha(bytefile(dest,BUNDLE+"/abilities/r1pro-grasp-planning.zip"))==z

def get_runtime():
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with op.open("http://127.0.0.1:8036/api/v1/runtime",timeout=4) as r:return json.load(r)
def release_gate():
    gate=Path("/tmp/eos-opt1-owner-r1/OPT1_RELEASED_FOR_FAIR_T300_PROBE_R2")
    flags=os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK
    try:
        with os.fdopen(os.open(gate,flags),"r") as f:
            s=os.fstat(f.fileno())
            assert stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid() and not s.st_mode&0o022
            assert 0<=time.time()-s.st_mtime<=7200,"Release is stale"
            assert f.read(129).strip()=="APPROVED FAIR T300 PROBE R2; OPT1 RELEASED"
    except OSError as e:raise SystemExit("No current, explicit Opt1-to-Fair release. Nothing started.") from e
    for p in Path("/proc").glob("[0-9]*/cmdline"):
        try: argv=p.read_bytes().split(b"\0")
        except (FileNotFoundError,ProcessLookupError,PermissionError):continue
        if not argv or not Path(os.fsdecode(argv[0])).name.startswith("qemu-system-"): continue
        if any(str(ROOT).encode() in a or b"/tmp/eos-" in a for a in argv):
            raise SystemExit("Another tagged guest still runs; no takeover or stop")
    info=get_runtime()
    assert not info.get("active_instance_id") and info.get("state") in ("ready","idle"),"Shared runtime must positively report idle"
    with socket.socket() as s:s.bind(("127.0.0.1",PORT))
    ma=re.search(r"^MemAvailable:\s+(\d+)",Path("/proc/meminfo").read_text(),re.M)
    if not ma or int(ma[1])<4300000:raise SystemExit("Insufficient available memory for one 4 GiB guest")
def capture():
    log=PRIVATE/"run/serial.log"
    if not log.exists():return {}
    pattern=re.compile(r"EOS_FAIR_T300 (mono_ns=\d+ pid=\d+ event=(?:installed|plan.begin|plan.end|candidate.begin|candidate.end|status.enter|status.return)(?: (?:elapsed_ms|index|candidates|seq|thread_cpu_ms)=\d+)*)")
    with log.open("rb") as f:
        rec=[m.group(1) for line in f for m in [pattern.search(line.decode("ascii","ignore"))] if m]
    dest=OUT if (OUT/"result.json").is_file() else PRIVATE
    (dest/"fair-timing.log").write_text("".join(line+"\n" for line in rec))
    status={}
    f=PRIVATE/"fair-runner.log"
    if f.is_file():
        with f.open("rb") as rb:
            rb.seek(max(0,f.stat().st_size-192000)); lines=rb.read().decode(errors="replace")
        status["runner_phase"]=(re.findall(r"^PHASE=(\w+)",lines,re.M) or ["not_reported"])[-1]
        status["preheat_health"]=(re.findall(r"healthy=(\d+/7)",lines) or [None])[-1]
        status["runner_timeout_reported"]="Client.Timeout exceeded" in lines
    status["serial_age_s"]=max(0,int(time.time()-log.stat().st_mtime))
    return {**status,"records":len(rec),"live_probe_proven":any("event=installed" in t for t in rec),"candidate_begins":sum("event=candidate.begin" in t for t in rec),"candidate_ends":sum("event=candidate.end" in t for t in rec)}

OUT=ROOT/"build/bench"/TAG/"exp_a"
def saved_json(p,o):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(p.name+".partial")
    tmp.write_text(json.dumps(o,indent=2,ensure_ascii=False)+"\n")
    tmp.replace(p)
def adapted():
    # Match only exact known non-credential literals. No broad source replacement.
    repl={str(OLD):str(PRIVATE),"http://127.0.0.1:13001":f"http://127.0.0.1:{PORT}",
          f"build/bench/{OLD_TAG}/exp_a":f"build/bench/{TAG}/exp_a",OLD_TAG:TAG}
    tree=ast.parse(SRC.read_text());changed={k:0 for k in repl};suspect=[]
    inner_nodes={id(n.value) for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="wrapper" for t in n.targets)}
    inner_count=0
    for n in ast.walk(tree):
        if not isinstance(n,ast.Constant) or not isinstance(n.value,str):continue
        val=n.value
        if val in repl:changed[val]+=1;n.value=repl[val]
        elif id(n) in inner_nodes:
            nested=ast.parse(val)
            hits=[p for p in ast.walk(nested) if isinstance(p,ast.Constant) and p.value=="http://127.0.0.1:13001"]
            if len(hits)!=1:raise RuntimeError("Unexpected preheat wrapper URL count: "+str(len(hits)))
            h=hits[0];lines=val.encode().splitlines(keepends=True)
            start=sum(map(len,lines[:h.lineno-1]))+h.col_offset
            end=sum(map(len,lines[:h.end_lineno-1]))+h.end_col_offset
            b=val.encode()
            assert ast.literal_eval(b[start:end].decode())=="http://127.0.0.1:13001"
            n.value=(b[:start]+repr(repl["http://127.0.0.1:13001"]).encode()+b[end:]).decode()
            compile(n.value,"verified-preheat-wrapper","exec");inner_count+=1
            if any(k in n.value for k in (str(OLD),"127.0.0.1:13001",OLD_TAG)):suspect.append(n.lineno)
        elif any(k in val for k in [str(OLD),"127.0.0.1:13001",OLD_TAG]):
            suspect.append(n.lineno)
    if not all(changed.values()) or inner_count!=1 or suspect:
        raise RuntimeError("Protected runner shape changed; reject without showing source, exact counts="+str(list(changed.values()))+", lines="+str(suspect))
    # The original runner must not override the S3 prompt or model timeout.
    args=[n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str)]
    assert "--s3-prompt" not in args and not any(x.startswith("--model-http-timeout") for x in args)
    args+= [n.arg for n in ast.walk(tree) if isinstance(n,ast.keyword) and n.arg]
    for expected in ("--mode","live-ai","deepseek-flash","https://api.deepseek.com/v1","DEEPSEEK_API_KEY"):
        assert expected in args,"Missing baseline token: "+expected
    src_hash=sha(SRC.read_bytes())
    return compile(tree,str(SRC),"exec"),{"runner_source_sha256":src_hash,"exact_operand_replacements":changed,"exact_nested_preheat_url_replacements":inner_count}
def baseline_prompt():
    sys.path.insert(0,str(ROOT/"scripts/bench"))
    from exp_a_latency import DEFAULT_S3_PROMPT
    old=json.loads((ROOT/f"build/bench/{OLD_TAG}/exp_a/result.json").read_text())["s3_live_ai"]["prompt"]
    assert old==DEFAULT_S3_PROMPT.strip(),"Baseline prompt drift"
    return sha(old.encode())
def verify():
    assert not sys.flags.optimize,"Python -O is not supported"
    _,r=adapted()
    with tempfile.TemporaryDirectory(prefix="fair-t300-verify-") as t:
        tmp=Path(t); im=render(BASE,tmp)
        tests=ROOT/"build/bench/D2-Fair-S3-20261208-t600-r1/test-fair-planner-probe.py"
        env={};exec(compile((tmp/MOD).read_bytes(),MOD,"exec"),env);exec(compile(tests.read_bytes(),str(tests),"exec"),env)
    return {**r,**im,"prompt_sha256":baseline_prompt(),"ready_timeout_s":3600,"skill_timeout_s":600,"workflow_timeout_s":1800,"model_timeout_expected_s":300,"guest_created":False,"live_test":False}
def make_private():
    release_gate()
    if PRIVATE.exists():raise SystemExit("Private guest directory already exists; refusing to overwrite")
    if OUT.exists():raise SystemExit("Result destination exists; refusing to overwrite")
    PRIVATE.mkdir(mode=0o700)
    target=PRIVATE/"seed.img"
    source_info=BASE.stat()
    # Requires a one-off private raw copy; do not run this during another trial.
    if shutil.disk_usage(PRIVATE).free < source_info.st_blocks*512+512*1024**2:
        raise SystemExit("Insufficient free space for a sparse, writable private image")
    subprocess.run(["cp","--sparse=always","--reflink=auto","--",str(BASE),str(target)],check=True)
    assert target.stat().st_size==source_info.st_size and not target.samefile(BASE)
    with tempfile.TemporaryDirectory(prefix="fair-t300-copy-") as t:
        tmp=Path(t); im=render(BASE,tmp);insert_into_private(BASE,target,tmp,im)
    for f in ("starryos.elf","smp","admin-password"):
        origin=OLD/f; assert origin.is_file()
        (PRIVATE/f).symlink_to(origin.resolve())
    assert (PRIVATE/"smp").read_text().strip()=="1","Fair must use its original 1 vCPU setting"
    args=adapted()[1]
    saved_json(PRIVATE/"prepared.json",{**im,**args,"prompt_sha256":baseline_prompt(),"kernel_sha256":sha((PRIVATE/"starryos.elf").read_bytes()),"base_source_mutated":False})
def validate_private():
    assert PRIVATE.is_dir() and not PRIVATE.is_symlink() and PRIVATE.stat().st_uid==os.getuid() and not PRIVATE.stat().st_mode&0o077
    proof=json.loads((PRIVATE/"prepared.json").read_text());d=PRIVATE/"seed.img"
    assert proof["debugfs_sha256"]==dbg_identity()["debugfs_sha256"]
    assert not d.is_symlink() and not d.samefile(BASE)
    for f,k in [(ENTRY,"entry_out"),(MOD,"probe_out")]:
        assert sha(bytefile(d,PKG+"/"+f))==proof[k]
    assert sha(bytefile(d,BUNDLE+"/abilities/r1pro-grasp-planning.zip"))==proof["planner_archive"]
    assert not bytefile(d,PKG+"/r1pro_abilities/__pycache__/entrypoint.cpython-313.pyc")
    assert proof["runner_source_sha256"]==adapted()[1]["runner_source_sha256"]
    assert proof["prompt_sha256"]==baseline_prompt()
    assert (PRIVATE/"starryos.elf").samefile(OLD/"starryos.elf") and (PRIVATE/"smp").read_text().strip()=="1"
def our_guest():
    pid=int((PRIVATE/"run/pid").read_text().strip())
    a=(Path("/proc")/str(pid)/"cmdline").read_bytes().decode().split("\0")
    assert Path(a[0]).name=="qemu-system-x86_64" and a[a.index("-pidfile")+1]==str(PRIVATE/"run/pid")
    assert any("file="+str(PRIVATE/"seed.img")+"," in v and "snapshot=on" in v for v in a)
    return pid
def endpoint():
    sys.path.insert(0,str(ROOT/"scripts/bench"));import common
    c=common.SemanticClient(f"http://127.0.0.1:{PORT}","http://127.0.0.1:8036","admin",(PRIVATE/"admin-password").read_text().strip(),target="starry",timeout=12)
    c.login();return c
def collect():
    captured=capture()
    if not (OUT/"result.json").is_file():return captured
    s=json.loads((OUT/"result.json").read_text())["s3_live_ai"]
    o={**captured,"raw_status":s["status"],"expected_300_verified":False,"prompt_matches":sha(s.get("prompt","").encode())==baseline_prompt()}
    phys=s.get("physical") or {};o["step_states"]=[z.get("status") for t in s.get("tasks",[]) for z in t.get("subtasks",[])]
    o["physical"]=phys;o["metering"]={k:v for k,v in (s.get("metering") or {}).items() if k!="per_run"}
    try:
        o["qemu_pid_verified"]=our_guest()
        c=endpoint();project=c.resolve_project()
        llm=c.api("GET","/api/v1/settings").get("settings",{}).get("llm",{}).get("providers",{}).get("deepseek-flash",{})
        o["expected_300_verified"]=llm.get("options",{}).get("timeout_seconds")==300 and s.get("model")=="deepseek-flash" and s.get("base_url")=="https://api.deepseek.com/v1"
        w=s.get("workflow_id")
        if w:
            v=c.api("GET",f"/api/v1/projects/{project}/workflows/{w}/view")["workflow_view"]
            assert v["workflow"]["id"]==w and v["workflow"]["project_id"]==project
            o["guest_workflow_status"]=v["workflow"]["status"]
            o["executions"]=[]
            for z in v["subtasks"]:
                k=z.get("execution_ref")
                if not k:continue
                obs=c.get_robot_execution(k);e=obs["execution"]
                err=e.get("error") or {};o["executions"].append({"skill":e.get("skill_name"),"stage":e.get("stage"),"status":e.get("status"),"error_code":err.get("code"),"local_status_timeout":"/api/task/status" in str(err) and "Timeout" in str(err),"events":[{k:a.get(k) for k in ("sequence","type","created_at")} for a in obs["events"]]})
    except Exception as e:o["collection_error_type"]=type(e).__name__
    saved_json(OUT/"fair-t300-audit.json",o);return o

def launch():
    release_gate();validate_private()
    if OUT.exists() or (PRIVATE/"run/pid").exists():raise SystemExit("Previous run exists; refuse to reuse")
    h=ROOT/"build/ovmf"; env=dict(os.environ,EMBODIED_GUEST_DIR=str(PRIVATE),EMBODIED_STUDIO_PORT=str(PORT),EMBODIED_OVMF_CODE=str(h/"OVMF_CODE_4M.fd"),EMBODIED_OVMF_VARS=str(h/"OVMF_VARS_4M.fd"))
    assert Path(env["EMBODIED_OVMF_CODE"]).is_file() and Path(env["EMBODIED_OVMF_VARS"]).is_file()
    os.umask(0o077)
    flag=PRIVATE/"manual-run-started"
    with flag.open("x") as f:f.write("Manual handoff consumed; no automatic retries\n")
    subprocess.run(["bash","scripts/democtl.sh","start-test"],cwd=ROOT,env=env,check=True)
    our_guest()
    info=get_runtime()
    assert not info.get("active_instance_id") and info.get("state") in ("ready","idle"),"New foreign instance; refuse original preheat"
    with (PRIVATE/"fair-runner.log").open("xb") as out:
        p=subprocess.Popen([sys.executable,"-B",str(Path(__file__).resolve()),"_baseline"],cwd=ROOT,env=env,stdout=out,stderr=subprocess.STDOUT)
        with (PRIVATE/"ten-minute-monitor.jsonl").open("x") as monitor:
            while True:
                try:rc=p.wait(timeout=600)
                except subprocess.TimeoutExpired:rc=None
                obs=capture();obs["runner_alive"]=rc is None;obs["wall_time"]=time.time()
                monitor.write(json.dumps(obs)+"\n");monitor.flush()
                if rc is not None:break
    evidence=collect()
    print(json.dumps({k:evidence.get(k) for k in ("raw_status","expected_300_verified","live_probe_proven","records","prompt_matches","step_states")}))
    if not evidence.get("live_probe_proven"):print("Uninstrumented or no forwarded console evidence; do not treat as probed.")
    print("Private guest retained for operator-verified evidence export and scoped cleanup; no new release issued.")
    return rc
def main():
    if sys.flags.optimize:raise SystemExit("Use standard Python without -O (identity guards rely on assertions)")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["verify","guard","prepare","run","collect","_baseline"]);parser.add_argument("--confirm",default="")
    a=parser.parse_args()
    if a.mode=="verify": print(json.dumps(verify(),indent=2));return 0
    if a.mode=="guard": release_gate();print("Fresh explicit handoff + ready/no active instance + private port free + no other tagged QEMU");return 0
    if a.mode=="collect": print(json.dumps(collect(),indent=2));return 0
    if a.mode=="_baseline":
        # Internal child only; even direct invocation must not mutate somebody else's scene.
        our_guest();validate_private()
        if not (PRIVATE/"manual-run-started").is_file():raise SystemExit("No explicitly launched private guest")
        rt=get_runtime();assert not rt.get("active_instance_id") and rt.get("state") in ("ready","idle")
        code,_=adapted();sys.argv=[str(SRC)];exec(code,{"__name__":"__main__","__file__":str(SRC)});return 0
    if a.mode=="prepare":
        if a.confirm!="PRIVATE-COPY-ONLY":raise SystemExit("Refusing unconfirmed private-copy preparation")
        make_private();print("Prepared private image and verified installed source readback; no guest started.");return 0
    if a.confirm!="RUN-FAIR-300":raise SystemExit("No explicit manual run confirmation; nothing started")
    return launch()
if __name__=="__main__":
    raise SystemExit(main())
