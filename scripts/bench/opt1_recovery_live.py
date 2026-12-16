"""Private Opt1 recovery round. Never stops a scene or operates on other guests.
prepare/boot/run are explicit, single-use steps. A failed gate is NOT a benchmark.
"""
import datetime, json, os, pathlib, re, shutil, socket, stat, subprocess, sys, time, urllib.request
from pathlib import Path
import opt1_recovery_gate as x
G=x.G;R=x.ROOT; O=x.O; dbg=Path.home()/".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
DEBUGFS_SHA="b78e2605a3219b4bde8314016fab1eac06f98f309131a947c3a0442fdd1d3842"
SEED=R/"build/guest/seed.img"; SKU="/opt/embodied-platform/robot-skills/"
GUEST_ENV=dict(os.environ,EMBODIED_GUEST_DIR=str(G),EMBODIED_STUDIO_PORT=str(x.PORT),
  EMBODIED_OVMF_CODE=str(R/"build/ovmf/OVMF_CODE_4M.fd"),EMBODIED_OVMF_VARS=str(R/"build/ovmf/OVMF_VARS_4M.fd"),
  PATH=str(Path.home()/".cargo/bin")+":"+str(Path.home()/"local/bin")+":"+str(Path.home()/".local/opt/qemu-8.2.2/bin")+":"+os.environ["PATH"])
def now(): return datetime.datetime.now().astimezone().isoformat(timespec="seconds")
def jsonfile(p,v):
    with p.open("x") as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write("\n")
def handoff():
    h=G/"FAIR_RELEASED_FOR_OPT1_RECOVERY"; st=h.lstat()
    x.check(G.resolve()==G and G.stat().st_uid==os.getuid() and (G.stat().st_mode&0o077)==0 and stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and not st.st_mode&0o022 and h.read_text().strip()==x.TAG and 0<=time.time()-st.st_mtime<7200,"missing or stale explicit handoff")
def free():
    handoff();x.check(not O.exists(),"prior run or output exists")
    for p in Path("/proc").glob("[0-9]*"):
        try:
            c=(p/"comm").read_text().strip()
            if c=="rustc" or c.startswith("qemu-system"):raise RuntimeError("another guest or builder active")
            if c.startswith(("bash","python","cargo","sh")) and any(s.startswith((b"/tmp/eos-fair-owner-pair",b"/tmp/eos-fpair-")) for s in (p/"cmdline").read_bytes().split(b"\0")):raise RuntimeError("Fair supervisor/operation active")
        except (OSError,ProcessLookupError):continue
    with socket.socket() as s:s.bind(("127.0.0.1",x.PORT))
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with op.open("http://127.0.0.1:8036/api/v1/runtime",timeout=5) as r: d=json.load(r)
    x.check(d.get("state")=="ready" and "active_instance_id" in d and not d["active_instance_id"],"runtime not confirmed ready and unoccupied")
    avail=int(re.search(r"^MemAvailable:\s*(\d+)",Path("/proc/meminfo").read_text(),re.M)[1])//1024
    disk=shutil.disk_usage(G).free//(1024**2)
    x.check(avail>=5888 and disk>=10000,"insufficient free memory/space")
    return dict(time=now(),runtime="ready",active_instance=False,qemu_processes=0,free_port=x.PORT,mem_available_mib=avail,disk_free_mib=disk)
def pair():
    a=free(); time.sleep(3); b=free()
    return dict(first=a,second=b,minimum_mib=5888,guest_mib=4096,guest_vcpu=1,host_reserve_mib=1792,
                earlier_guard_mib=6000,reason="One authorized run at >=1.75 GiB host headroom; no competing VM or build. Guest resources and scoring unchanged.")
def dbgs(img,command,write=False):
    if write:x.check(x.digest(dbg)==DEBUGFS_SHA,"pinned debugfs changed");x.check(img==G/"seed.img" and not img.is_symlink() and not img.samefile(SEED) and img.stat().st_nlink==1,"nonprivate filesystem")
    a=[str(dbg)]+(["-w"] if write else [])+["-R",command,str(img)]
    k=subprocess.run(a,capture_output=True,check=True)
    x.check(all(not l or l.startswith(b"debugfs 1.47.2 ") for l in k.stderr.splitlines()),"debugfs error; no boot")
    return k.stdout
def prepare():
    check=pair();x.offline()
    p=subprocess.run([str(dbg),"-V"],capture_output=True,check=True);x.check(b"debugfs 1.47.2 " in p.stderr and b"EXT2FS Library version 1.47.2" in p.stderr,"wrong debugfs/library")
    dst=G/"seed.img"; x.check(not dst.exists(),"private seed exists; no overwrite")
    base=G/"preparation-start.json";jsonfile(base,check)
    m="grasp-object-0.4.23.zip"; new=x.V/"observation-recovery-v1/private-package/grasp-object-0.4.23.opt1-recovery.zip"
    before={n:x.hashlib.sha256(dbgs(SEED,"cat "+SKU+n)).hexdigest() for n in (m,"place-object-0.4.42.zip","semantic-navigation-0.4.7.zip")}
    x.check(before[m]=="1a9082bcb6e7bb35a3a4c70d3fabbecac2f59e5e77832e3146c4aa4f665177db" and x.digest(new)==x.PACKAGE,"wrong source")
    x.check(b"/embodied-platform/" not in dbgs(SEED,"ls -p /var/lib"),"source registry not clean")
    h=x.digest(SEED);subprocess.run(["cp","--reflink=auto","--sparse=always","--",str(SEED),str(dst)],check=True)
    x.check(x.digest(dst)==h and not dst.samefile(SEED),"clone mismatch")
    dbgs(dst,"rm "+SKU+m,True);dbgs(dst,"write "+str(new)+" "+SKU+m,True)
    after={n:x.hashlib.sha256(dbgs(dst,"cat "+SKU+n)).hexdigest() for n in before}
    x.check(after==dict(before,**{m:x.PACKAGE}) and x.digest(SEED)==h,"private change mismatch/original changed")
    src=x.V/"starryos-opt1-owner-preflight.elf"; (G/"starryos.elf").symlink_to(src);(G/"smp").symlink_to(R/"build/guest/smp");(G/"admin-password").symlink_to(R/"build/guest/admin-password")
    efi=G/"run/esp/EFI/BOOT/BOOTX64.EFI";efi.parent.mkdir(parents=True);shutil.copy2(x.OLD/"run/esp/EFI/BOOT/BOOTX64.EFI",efi);shutil.copy2(x.OLD/"run/efi.sha256",G/"run/efi.sha256")
    x.check(x.digest(src)==x.ELF and x.digest(efi)==x.EFI,"ELF or EFI mismatch")
    jsonfile(G/"prepared.json",dict(time=now(),debugfs_sha256=x.digest(dbg),source_image_sha256=h,private_image_sha256=x.digest(dst),original_untouched=True,before=before,after=after,elf=x.ELF,efi=x.EFI))
def boot():
    x.check(x.digest(dbg)==DEBUGFS_SHA and json.loads((G/"prepared.json").read_text())["debugfs_sha256"]==DEBUGFS_SHA,"prepared snapshot tool digest mismatch")
    jsonfile(G/"boot-handshake.json",pair())
    x.check(json.loads((G/"prepared.json").read_text())["after"]["grasp-object-0.4.23.zip"]==x.PACKAGE,"missing prep receipt")
    with (G/"boot.log").open("x") as f:subprocess.run(["bash","scripts/democtl.sh","start-test"],cwd=R,env=GUEST_ENV,check=True,stdout=f,stderr=subprocess.STDOUT)
def sample(phase):
    def tail(p):
        if not p.exists():return ""
        with p.open("rb") as f:f.seek(max(f.seek(0,2)-128000,0));return f.read().decode(errors="ignore")
    st=tail(G/"live.log"); se=tail(G/"run/serial.log");
    phase_marks=re.findall(r"^PHASE=(\w+)",st,re.M); pct=re.findall(r"(\d+)/7",st)
    d=dict(time=now(),phase=phase,guest_pid=(G/"run/pid").read_text().strip() if (G/"run/pid").exists() else None,
        last_runner_phase=(phase_marks or [None])[-1],ability_count=(pct or [None])[-1],live_result=(O/"exp_a/result.json").is_file(),
        sigbus="SIGBUS" in se,owner_warning="could not publish prepared page owner" in se,serial_bytes=(G/"run/serial.log").stat().st_size)
    if O.exists() and (O/"private-gate.jsonl").exists():
        rows=[json.loads(s) for s in (O/"private-gate.jsonl").read_text().splitlines() if s.strip()]
        d["last_gate_phase"]=rows[-1]["phase"] if rows else None
    if phase=="ten-minute-check" and (G/"s3-single-use-started").exists():
        # The original runner buffers stdout until its child returns. Read the currently
        # selected private workflow instead of inferring progress from CPU or elapsed time.
        try:
            import opt1_recovery_evidence as evidence
            c=evidence.client(); x.manual()
            matches=re.findall(r"/api/v1/projects/(proj-[0-9a-f-]{36})/workflows/(wf-[0-9a-f-]{36})/view",se)
            if matches:
                pr,wf=matches[-1];x.check(pr==c.resolve_project(),"monitor project mismatch")
                page=c.api("GET",f"/api/v1/projects/{pr}/workflows/{wf}/view");view=page.get("workflow_view") or page
                d["workflow_status"]=(view.get("workflow") or view).get("status")
                steps=view.get("subtasks") or [s for t in view.get("tasks",[]) for s in (t.get("subtasks") or [])]
                d["workflow_steps"]=[{"skill":(y.get("spec") or {}).get("skill_name") or y.get("skill_name"),"status":y.get("status")} for y in steps]
            else:d["workflow_progress"]="waiting for workflow view"
        except Exception as e:d["progress_lookup_error_class"]=type(e).__name__
    with (G/"monitor.jsonl").open("a") as f:f.write(json.dumps(d)+"\n")
def run():
    x.manual()
    with (G/"live.log").open("x") as f:
        p=subprocess.Popen([sys.executable,"-B","-u","scripts/bench/opt1_recovery_gate.py","run"],cwd=R,env=GUEST_ENV,stdout=f,stderr=subprocess.STDOUT)
        jsonfile(G/"private-run-pid.json",dict(time=now(),pid=p.pid,operator_pid=os.getpid()))
        sample("started")
        while True:
            try:rc=p.wait(timeout=600);break
            except subprocess.TimeoutExpired:sample("ten-minute-check")
        sample("runner-ended");jsonfile(G/"runner-ended.json",dict(time=now(),rc=rc,has_result=(O/"exp_a/result.json").is_file()))
    if rc:raise SystemExit(rc)
if __name__=="__main__":
    os.umask(0o077)
    mode=sys.argv[1]
    if mode=="prepare":prepare()
    elif mode=="boot":boot()
    elif mode=="run":run()
    elif mode=="check":print(json.dumps(free()))
    else:raise SystemExit("expected check/prepare/boot/run")
