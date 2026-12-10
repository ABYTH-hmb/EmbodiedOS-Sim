"""Private Opt1 recovery round. Never stops a scene or operates on other guests.
prepare/boot/run are explicit, single-use steps. A failed gate is NOT a benchmark.
"""
import datetime, fcntl, signal, json, os, pathlib, re, shutil, socket, stat, subprocess, sys, time, urllib.request
from pathlib import Path
import opt1_prereg_r4_gate as x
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
    p=x.release_doc();st=x.RELEASE.stat()
    x.check(G.resolve()==G and G.stat().st_uid==os.getuid() and not(G.stat().st_mode&0o077) and 0<=time.time()-st.st_mtime<5400,"stale or unsafe launch permission")
    return p
def free():
    handoff();x.check(not O.exists(),"prior run or output exists")
    for p in Path("/proc").glob("[0-9]*"):
        try:
            c=(p/"comm").read_text().strip()
            if c in ("rustc","cc1","cc1plus","ld.lld","ninja") or c.startswith("qemu-system"):raise RuntimeError("another guest or builder active")
            if c=="cargo" and set((p/"cmdline").read_bytes().split(b"\0")) & {b"build",b"test",b"check",b"rustc"}:raise RuntimeError("competing cargo build")
            if c.startswith(("bash","python","cargo","sh")) and any(s.startswith((b"/tmp/eos-fair-owner-pair",b"/tmp/eos-fpair-")) for s in (p/"cmdline").read_bytes().split(b"\0")):raise RuntimeError("Fair supervisor/operation active")
        except (OSError,ProcessLookupError):continue
    with socket.socket() as s:s.bind(("127.0.0.1",x.PORT))
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with op.open("http://127.0.0.1:8036/api/v1/runtime",timeout=5) as r: d=json.load(r)
    x.check(d.get("state")=="ready" and "active_instance_id" in d and not d["active_instance_id"],"runtime not confirmed ready and unoccupied")
    a=capacity();disk=shutil.disk_usage(G).free//(1024**2)
    doc=dict(time=now(),runtime="ready",active_instance=False,qemu_processes=0,free_port=x.PORT,disk_free_mib=disk,**a)
    with (G/"eligibility.jsonl").open("a") as fh:fh.write(json.dumps(doc)+"\n")
    x.check(disk>=10000,"insufficient workspace disk")
    return doc
def winmem():
    ps="/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    v=subprocess.run([ps,"-NoLogo","-NoProfile","-NonInteractive","-Command","[int64](Get-CimInstance Win32_PerfRawData_PerfOS_Memory).AvailableMBytes"],capture_output=True,check=True,timeout=18)
    n=v.stdout.decode("ascii").strip();x.check(re.fullmatch(r"[0-9]{1,8}",n),"missing Windows available-memory sample");return int(n)
def capacity():
    begin=time.monotonic();w=winmem();m=Path("/proc/meminfo").read_text();v=Path("/proc/vmstat").read_text();psi=Path("/proc/pressure/memory").read_text()
    return dict(windows_available_mib=w,mem_available_mib=int(re.search(r"^MemAvailable:\s*(\d+)",m,re.M)[1])//1024,
        win_wsl_capture_span_s=round(time.monotonic()-begin,3),
        psi_avg10={k:float(n) for k,n in re.findall(r"^(some|full) avg10=([0-9.]+)",psi,re.M)},
        pswpin=int(re.search(r"^pswpin (\d+)",v,re.M)[1]),pswpout=int(re.search(r"^pswpout (\d+)",v,re.M)[1]),oom_kill=int(re.search(r"^oom_kill (\d+)",v,re.M)[1]))
def limits(p):
    policy=p.get("resource_policy") or {}
    a=policy.get("wsl_min_mib");b=policy.get("windows_min_mib")
    x.check(type(a) is int and type(b) is int and a>=5504 and b>=5120,"missing permitted resource floors")
    return a,b
def eligible(a,b,wal,win):
    return all(d["mem_available_mib"]>=wal and d["windows_available_mib"]>=win and d["win_wsl_capture_span_s"]<=15 and set(d["psi_avg10"])=={"some","full"} and max(d["psi_avg10"].values())<=.10 for d in (a,b)) and all(b[k]==a[k] for k in ("pswpin","pswpout","oom_kill"))
def pair():
    wal,win=limits(handoff());a=free();time.sleep(3);b=free()
    return dict(first=a,second=b,eligible=eligible(a,b,wal,win),minimum_mib=wal,windows_minimum_mib=win,guest_mib=4096,guest_vcpu=1,host_reserve_mib=wal-4096,earlier_guard_mib=6000,
                reason="Single explicitly permitted r4 only; two Windows/WSL near-simultaneous readings, quiet PSI, no swap/OOM deltas, no competing VM/build.")
def disk_sig(path):
    st=path.lstat();x.check(path.resolve()==path and stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_uid==os.getuid() and (st.st_mode&0o077)==0 and st.st_size==8589934592,"not a private regular image")
    return [st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_nlink,st.st_mode,st.st_uid]
def prep_identity_source():
    prev=Path("/tmp/eos-opt1-prereg-r3");rel=R/"build/bench/D2-Opt1-S3-prereg-r3/owner-scoped-release.json"
    x.check(rel.is_file(),"r3 not yet proven fully released")
    z=json.loads(rel.read_text());x.check(z.get("confirmed") is True and z.get("qemu_total")==0 and z.get("old_qmp_gone") is True and z.get("port_free")==13110 and z.get("shared_ready_no_active") is True,"prior owned scope lacks final evidence")
def prep_launcher():
    # No VM is created here. Stager owns seed.img+role-staging.json. Do not overwrite an older artifact.
    st=G.stat();x.check(G.resolve()==G and st.st_uid==os.getuid() and not st.st_mode&0o077 and not O.exists(),"not fresh private runtime")
    prep_identity_source();x.offline();receipt=json.loads(x.STAGING.read_text());disk=G/"seed.img"; before_disk=disk_sig(disk)
    x.check(x.digest(x.STAGING)==x.STAGING_PIN and x.digest(x.VERIFIER)==x.VERIFIER_PIN and receipt.get("tag")==x.TAG and receipt.get("port")==x.PORT and receipt.get("source_seed_sha256")==x.R3_SEED and receipt.get("r1_seed_sha256")==x.BASE_R1_SEED_SHA and x.digest(disk)==receipt.get("private_image_sha256")==x.IMAGE_PIN,"staged seed does not match pinned r1 source/final hash")
    x.check(disk.is_file() and not disk.is_symlink() and disk.stat().st_nlink==1 and all(not disk.samefile(f) for f in (SEED,Path("/tmp/eos-opt1-grasp-r1/seed.img"),Path("/tmp/eos-opt1-prereg-r2/seed.img"),Path("/tmp/eos-opt1-prereg-r3/seed.img"))),"private disk not independent")
    x.check(before_disk==disk_sig(disk) and before_disk[1]==receipt["private_inode"] and before_disk[1]!=receipt["source_inode"],"image incarnation changed during full hash")
    src=x.V/"starryos-opt1-owner-preflight.elf";efi=G/"run/esp/EFI/BOOT/BOOTX64.EFI"
    x.check(x.digest(src)==x.ELF and x.digest(x.OLD/"run/esp/EFI/BOOT/BOOTX64.EFI")==x.EFI,"kernel or EFI differs")
    (G/"starryos.elf").symlink_to(src);(G/"smp").symlink_to(R/"build/guest/smp");(G/"admin-password").symlink_to(R/"build/guest/admin-password")
    efi.parent.mkdir(parents=True,exist_ok=False);shutil.copy2(x.OLD/"run/esp/EFI/BOOT/BOOTX64.EFI",efi);shutil.copy2(x.OLD/"run/efi.sha256",G/"run/efi.sha256")
    jsonfile(G/"prepared.json",dict(time=now(),staging_sha256=x.digest(x.STAGING),image_sha256=receipt["private_image_sha256"],disk_sig=before_disk,elf=x.digest(src),efi=x.digest(efi),guest_started=False))
def boot():
    prep=json.loads((G/"prepared.json").read_text());license=handoff()
    x.check(x.digest(x.STAGING)==prep["staging_sha256"]==license["staging_sha256"] and prep["image_sha256"]==x.IMAGE_PIN and disk_sig(G/"seed.img")==prep["disk_sig"] and x.digest(G/"prepared.json")==license["prepared_sha256"],"staged artifacts changed; refusing boot")
    x.check((G/"smp").read_text().strip()=="1" and x.digest(G/"starryos.elf")==x.ELF and x.digest(G/"run/esp/EFI/BOOT/BOOTX64.EFI")==x.EFI,"boot inputs differ")
    x.check(not (G/"boot-attempted.json").exists(),"only one boot attempt")
    # A whole-file checksum can transiently fill Windows standby/cache. Wait for natural release, never flush caches.
    prep_identity_source(); jsonfile(G/"first-capacity-window.json",dict(time=now(),pid=os.getpid(),purpose="one bounded resource window before any boot"))
    deadline=time.monotonic()+600
    while True:
        guard=pair()
        if guard["eligible"]:
            z=free();wal,win=limits(handoff())
            if eligible(guard["first"],z,wal,win) and eligible(guard["second"],z,wal,win) and time.monotonic()<deadline:
                x.check(prep["disk_sig"]==disk_sig(G/"seed.img") and x.digest(G/"prepared.json")==license["prepared_sha256"],"image changed at launch")
                guard.update(immediate_before_boot=z,private_image_full_sha256=prep["image_sha256"],unchanged_since_full_hash=prep["disk_sig"],resource_window=1)
                break
        x.check(time.monotonic()<deadline,"resource gate still closed after 10 min; no guest booted")
        time.sleep(26)
    jsonfile(G/"boot-handshake.json",guard)
    jsonfile(G/"boot-attempted.json",dict(time=now(),monotonic_ns=time.monotonic_ns(),tag=x.TAG))
    with (G/"boot.log").open("x") as f:subprocess.run(["bash","scripts/democtl.sh","start-test"],cwd=R,env=GUEST_ENV,check=True,stdout=f,stderr=subprocess.STDOUT)
    x.manual();jsonfile(G/"boot-returned.json",dict(time=now(),monotonic_ns=time.monotonic_ns(),pid=x.manual()))
def sample_resources(phase):
    m=Path("/proc/meminfo").read_text();v=Path("/proc/vmstat").read_text()
    p=Path("/proc/pressure/memory")
    d=dict(time=now(),monotonic_ns=time.monotonic_ns(),phase=phase,
        memory_kib={k:int(n) for k,n in re.findall(r"^(MemTotal|MemAvailable|MemFree|Cached|SwapTotal|SwapFree):\s+(\d+)",m,re.M)},
        vm_counters={k:int(n) for k,n in re.findall(r"^(pswpin|pswpout|oom_kill)\s+(\d+)",v,re.M)},
        psi=p.read_text().splitlines() if p.is_file() else [])
    if not (G/"original-prompt-permitted").exists():
        try:d["windows_available_mib"]=winmem()
        except Exception:d["windows_available_mib"]=None
    with (G/"resource-samples.jsonl").open("a") as f:f.write(json.dumps(d)+"\n")
    return d
def stressed(prev,d):
    w=d.get("windows_available_mib");m=d["memory_kib"]["MemAvailable"]/1024
    psi={k:float(n) for k,n in re.findall(r"^(some|full) avg10=([0-9.]+)","\n".join(d["psi"]),re.M)}
    swing=sum(max(0,d["vm_counters"][k]-prev["vm_counters"][k]) for k in ("pswpin","pswpout"))
    return w is None or w<1024 or m<768 or psi.get("full",100.)>=1.0 or (swing>=1024 and psi.get("some",100.)>.10)
def veto_preheat(p):
    with (G/"prompt-or-veto.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if (G/"original-prompt-permitted").exists() or p.poll() is not None:return
        expected=str(R/"scripts/bench/opt1_prereg_r4_gate.py")
        args=(Path("/proc")/str(p.pid)/"cmdline").read_bytes().split(b"\0")
        x.check(os.getsid(p.pid)==p.pid and os.getpgid(p.pid)==p.pid and any(a.decode(errors="replace") in ("scripts/bench/opt1_prereg_r4_gate.py",expected) for a in args) and b"run" in args,"not our isolated preheat process group")
        jsonfile(G/"pressure-veto.json",dict(time=now(),reason="two consecutive 30-second pressure samples before S3",owned_group=p.pid))
        os.killpg(p.pid,signal.SIGTERM)

def sample(phase):
    def tail(p):
        if not p.exists():return ""
        with p.open("rb") as f:f.seek(max(f.seek(0,2)-128000,0));return f.read().decode(errors="ignore")
    st=tail(G/"live.log"); se=tail(G/"run/serial.log");
    phase_marks=re.findall(r"^PHASE=(\w+)",st,re.M); pct=re.findall(r"(\d+)/7",st)
    d=dict(time=now(),monotonic_ns=time.monotonic_ns(),phase=phase,guest_pid=(G/"run/pid").read_text().strip() if (G/"run/pid").exists() else None,
        last_runner_phase=(phase_marks or [None])[-1],ability_count=(pct or [None])[-1],live_result=(O/"exp_a/result.json").is_file(),
        sigbus="SIGBUS" in se,owner_warning="could not publish prepared page owner" in se,serial_bytes=(G/"run/serial.log").stat().st_size)
    if O.exists() and (O/"private-gate.jsonl").exists():
        rows=[json.loads(s) for s in (O/"private-gate.jsonl").read_text().splitlines() if s.strip()]
        d["last_gate_phase"]=rows[-1]["phase"] if rows else None
    if phase=="ten-minute-check" and (G/"s3-single-use-started").exists():
        # The original runner buffers stdout until its child returns. Read the currently
        # selected private workflow instead of inferring progress from CPU or elapsed time.
        try:
            import opt1_prereg_r4_evidence as evidence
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
        p=subprocess.Popen([sys.executable,"-B","-u","scripts/bench/opt1_prereg_r4_gate.py","run"],cwd=R,env=GUEST_ENV,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
        jsonfile(G/"private-run-pid.json",dict(time=now(),pid=p.pid,operator_pid=os.getpid()))
        sample("started");prev=sample_resources("runner-started");bad=0;due=time.monotonic()+600
        while True:
            try:rc=p.wait(timeout=max(.1,min(30.,due-time.monotonic())));break
            except subprocess.TimeoutExpired:
                d=sample_resources("regular")
                if not (G/"original-prompt-permitted").exists():
                    bad=bad+1 if stressed(prev,d) else 0
                    if bad>=2 and not (G/"pressure-veto.json").exists():veto_preheat(p)
                prev=d
                if time.monotonic()>=due:
                    sample("ten-minute-check");due+=600
        sample("runner-ended");sample_resources("runner-ended");jsonfile(G/"runner-ended.json",dict(time=now(),monotonic_ns=time.monotonic_ns(),rc=rc,has_result=(O/"exp_a/result.json").is_file()))
    if rc:raise SystemExit(rc)
def timeline():
    stamps={}
    for ph,name in (("BOOT_INVOKED","boot-attempted.json"),("QEMU_RETURNED","boot-returned.json"),("BENCH_RUNNER_ENDED","runner-ended.json")):
        p=G/name
        if p.exists():d=json.loads(p.read_text());stamps[ph]=d["monotonic_ns"]
    trace=O/"private-gate.jsonl"
    if trace.exists():
        for row in map(json.loads,trace.read_text().splitlines()):stamps[row["phase"]]=row["monotonic_ns"]
    def span(a,b):return (stamps[b]-stamps[a])*1e-9 if a in stamps and b in stamps else None
    d=dict(time=now(),monotonic_phases=stamps,boot_to_s3_gate_s=span("BOOT_INVOKED","RESET_CONFIRMED_BEFORE_TIMER"),boot_through_bench_return_s=span("BOOT_INVOKED","BENCH_RUNNER_ENDED"),original_prompt_permitted=(G/"original-prompt-permitted").exists(),physical_acceptance=None)
    mem=G/"resource-samples.jsonl"
    if mem.exists():
        rr=[j["memory_kib"]["MemAvailable"] for j in map(json.loads,mem.read_text().splitlines()) if "MemAvailable" in j["memory_kib"]]
        d.update(memory_samples=len(rr),wsl_minimum_sampled_available_mib=round(min(rr)/1024.,2) if rr else None,memory_cadence_seconds=30,continuous_minimum_known=False)
    rr=O/"exp_a/result.json"
    if rr.exists():
        raw=json.loads(rr.read_text())["s3_live_ai"];h=raw.get("physical") or {}; groups=raw.get("tasks") or [];subs=[s for t in groups for s in t.get("subtasks",[])]
        done=all(s.get("status")=="completed" for s in subs[:4]) and [s.get("skill_name") for s in subs[:4]]==["semantic-navigation","grasp-object","semantic-navigation","place-object"]
        end=h.get("end_tote_pos_m");xy=h.get("end_place_err_xy_mm");has_data=bool((h.get("sample_count") or 0)>0 and isinstance(end,list) and len(end)==3 and isinstance(xy,(int,float)))
        d.update(original_four_completed=done,benchmark_status=raw.get("status"),max_tote_lift_m=h.get("max_tote_lift_m"),final_xy_error_mm=xy,grippers_released=h.get("end_grippers_released"),physical_acceptance=bool(has_data and done and raw.get("status")=="completed" and end[2]>=.16 and xy<=180 and h.get("end_grippers_released") is True))
    jsonfile(G/"timeline.json",d)
def operate():
    os.umask(0o077);boot()
    try:
        try:run()
        except SystemExit:pass # benchmark failure is measured; still preserve actual evidence and stop own scene
        x.check((G/"runner-ended.json").is_file(),"runner result unknown; inspect before cleanup")
        timeline()
        import opt1_prereg_r4_evidence as evidence
        if (G/"original-prompt-permitted").exists():
            x.check((O/"exp_a/result.json").is_file(),"prompt may have run but no result; manual scope required")
            evidence.collect();evidence.cleanup()
        else:evidence.stop_before_prompt()
    finally:
        if O.exists():
            for name in ("role-staging.json","prepared.json","boot-handshake.json","boot-attempted.json","boot-returned.json","runner-ended.json","monitor.jsonl","resource-samples.jsonl","eligibility.jsonl","pressure-veto.json","preheat-owned-stop-response.json","timeline.json","owned-cleanup.json","boot-stop.log"):
                src=G/name;target=O/name
                if src.is_file() and not target.exists():
                    with target.open("xb") as f:f.write(src.read_bytes())
if __name__=="__main__":
    os.umask(0o077)
    mode=sys.argv[1]
    if mode=="prep-launcher":prep_launcher()
    elif mode=="operate":operate()
    elif mode=="boot":boot()
    elif mode=="run":run()
    elif mode=="check":print(json.dumps(free()))
    else:raise SystemExit("expected prep-launcher/check/boot/run")
