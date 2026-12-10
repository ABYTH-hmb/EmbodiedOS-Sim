"""Manually gated private Opt1 S3 experiment. No boot, image write, or cleanup.
offline only checks pinned inputs. run requires already hand-released, booted private guest.
"""
import datetime, fcntl, hashlib, io, json, os, pathlib, re, runpy, secrets, socket, stat, sys, time, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OLD=Path("/tmp/eos-opt1-owner-r1")
G=Path("/tmp/eos-opt1-prereg-r3")
TAG="D2-Opt1-S3-prereg-r3"; PORT=13110
OLD_TAG="D2-Opt1-S3-20261208-owner-r1"
V=ROOT/"build/bench"/OLD_TAG/"kernel-validation"
O=ROOT/"build/bench"/TAG
TRACE=O/"private-gate.jsonl"
ROBOT="r1_pro_tote_gripper-1"
D="/var/lib/embodied-platform"
PACKAGE="bf49f3464eb5e2aa1f02b4805f7dbadc495f0fca74cd7a392a659ac06bf76384"
SKILL="bc140e82532baf046929bc1e3c177bce245628d3edb2eb528db3a2ce519ae9d1"
MODELS="2d673ac3c36be82f239688e9a73ef3a923da2057a703227b8b69bbdbde0e5225"
ELF="b879f41041573259a5136988207f421ace1debc276691f7e27ae8f26cc6b0acd"
EFI="8c98040f2be67603a9e0c469ec6185fc6e8adf01a7d803b5b2515e470392f858"
RUNNER="034431e4651ee839596542a6675ddf6e723de0b47f58d4e68b3ce6105c76f837"
def check(ok,reason):
    if not ok: raise RuntimeError(reason)
def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()
def event(phase,**kw):
    stamp=datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")
    with TRACE.open("a") as f:f.write(json.dumps(dict(time=stamp,monotonic_ns=time.monotonic_ns(),phase=phase,**kw))+"\n")

BASE_R1_SEED_SHA="3bfd9142acfd95cf8d8b31ef1a28c8b8b9551bbfa12b1ac1f003047ddf42686a"
R2_SEED="8fd515147f45f7f12c03e39ca2406268aa76eeb743d3ecf4e9624a43edd618ce"
IMAGE_PIN="f96816020ac63fb1e105646a3627574dcb005e75a8d81ee0b25f06b75e3e23dc"
STAGING_PIN="c2c046e7d25784347a1271321bb6556db4188fa5d3640de7e044b724bde637f4"
VERIFIER_PIN="eea87ac39928626c6a062e947b575d0e5a701d57747fc8b4ebabfa554d6f9c30"
STAGING=G/"role-staging.json"
RELEASE=G/"OPERATOR_RELEASE_FOR_OPT1_PREREG_R3"
VERIFIER=ROOT/"scripts/bench/opt1_prereg_r3_roleproof.py"
def release_doc():
    st=RELEASE.lstat();check(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and not st.st_mode&0o077,"not a private launch permit")
    p=json.loads(RELEASE.read_text())
    check(p.get("tag")==TAG and p.get("port")==PORT and p.get("one_private_qemu") is True and p.get("one_original_prompt") is True,"run not individually approved")
    check(p.get("staging_sha256")==digest(STAGING) and p.get("verifier_sha256")==digest(VERIFIER),"staging/role verifier differs from approved artifact")
    check(p.get("operator_sources")=={n:digest(ROOT/"scripts/bench"/n) for n in ("opt1_prereg_r3_gate.py","opt1_prereg_r3_live.py","opt1_prereg_r3_evidence.py")},"operator code differs from approved review")
    check(p.get("staging_sha256")==STAGING_PIN and p.get("verifier_sha256")==VERIFIER_PIN and p.get("private_image_sha256")==IMAGE_PIN,"unreviewed role staging/seed")
    return p
def roleproof(c,ids):
    import importlib.util
    permit=release_doc()
    spec=importlib.util.spec_from_file_location("_verified_opt1_r3_roleproof",VERIFIER)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    raw=mod.collect_verified(c,ids,G)
    roles=validate_roles(raw,ids,json.loads(STAGING.read_text())["run"])
    event("CURRENT_PREREG_ROLE_PROOF",scene=ids["scene"],instance=ids["instance"],pilot=ids["pilot"],roles=roles,typed_prepared_both=True,af_registered_both=True,reused_prepared_objects_both=True)
    return roles

def validate_roles(raw,ids,run_nonce):
    check(isinstance(raw,dict) and all(ids[k]==raw.get(k) for k in ("scene","instance","pilot")), "wrong live role scope")
    roles=raw.get("roles")
    check(isinstance(roles,dict) and set(roles)=={"grasp_planning","manipulator_motion"},"expected two exact roles")
    check(isinstance(run_nonce,str) and re.fullmatch(r"[0-9a-f]{32}",run_nonce),"invalid private boot nonce")
    out={}
    for role,d in roles.items():
        check(isinstance(d,dict) and all(d.get(k) is True for k in ("af_registered","typed_prepared","cache_reuse")), "missing actual AF/prepare/reuse")
        check(d.get("run_nonce")==run_nonce and isinstance(d.get("epoch"),str) and re.fullmatch(r"[0-9a-f]{32}",d["epoch"]), "bad run or epoch")
        pid=d.get("pid");ticks=d.get("start_ticks");iid=d.get("ability_instance_id");ident=d.get("identity_verified")
        check(type(pid) is int and pid>1 and type(ticks) is int and ticks>=0 and isinstance(iid,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,200}",iid),"bad process instance")
        check(isinstance(ident,dict) and ident.get("pid")==pid and ident.get("start_ticks")==ticks and ident.get("epoch")==d["epoch"] and ident.get("method")==("posix-owner+fd+exe+cmdline" if not ticks else "posix-owner+fd+exe+cmdline+ticks"),"independent proc/lock proof missing")
        inode=ident.get("inode");check(isinstance(inode,list) and len(inode)==2 and all(type(v) is int for v in inode) and inode[0]>=0 and inode[1]>0,"invalid lease inode")
        for k in ("typed_hash","raw_hash","path_hash","scene_hash","iid_sha","sdk_sha","asset_sha"):
            check(isinstance(d.get(k),str) and re.fullmatch(r"[0-9a-f]{64}",d[k]),"bad live receipt digest: "+k)
        check(hashlib.sha256(ids["scene"].encode()).hexdigest()==d["scene_hash"] and hashlib.sha256(iid.encode()).hexdigest()==d["iid_sha"],"wrong scene or AF proof")
        check(d.get("asset_hash")==d["asset_sha"] and d.get("model")==[29,88,38,626] and type(d.get("port")) is int and 0<d["port"]<=65535,"unexpected model/role binding")
        for k in ("factory_ns","factory_cpu_ns","prep_start_ns","prep_end_ns","first_hb_ns","bound_ns","seq","ack_ns"):
            check(type(d.get(k)) is int and d[k]>0,"absent measured marker: "+k)
        check(d["prep_start_ns"]<d["prep_end_ns"]<=d["first_hb_ns"]<=d["bound_ns"]<=d["ack_ns"],"role phase clock conflict")
        out[role]={k:d[k] for k in ("identity_verified","pid","start_ticks","run_nonce","epoch","ability_instance_id","iid_sha","typed_hash","raw_hash","path_hash","scene_hash","sdk_sha","asset_sha","port","model","factory_ns","factory_cpu_ns","prep_start_ns","prep_end_ns","first_hb_ns","bound_ns","seq","ack_ns")}
    check(all(len({d[k] for d in out.values()})==2 for k in ("pid","epoch","ability_instance_id","port")) and len({tuple(d["identity_verified"]["inode"]) for d in out.values()})==2,"duplicated role/lease/AF identity")
    check(len({d["typed_hash"] for d in out.values()})==1,"different typed deployment")
    return out

def advanced(before,after):
    check(set(before)==set(after)=={"grasp_planning","manipulator_motion"},"role set changed")
    ok=True
    for n,a in before.items():
        b=after[n]; keys={"seq","ack_ns"}
        check({k:v for k,v in a.items() if k not in keys}=={k:v for k,v in b.items() if k not in keys},"stable role/lease/config identity changed; no prompt")
        check(b["seq"]>=a["seq"] and b["ack_ns"]>=a["ack_ns"],"heartbeat regressed; no prompt")
        ok=ok and b["seq"]>a["seq"] and b["ack_ns"]>a["ack_ns"]
    return ok

def await_advanced(c,ids,approval):
    cutoff=time.monotonic()+60.; previous=approval["roles"]
    event("RESET_ROLE_REREAD_BEGIN",scene=ids["scene"])
    while True:
        check(manual()==approval["pid"] and identify(c)==ids,"role snapshot no longer refers to current guest")
        now=roleproof(c,ids)
        progressed=advanced(approval["roles"],now)
        advanced(previous,now)  # any rewind even while waiting must fail closed
        check(time.monotonic()<=cutoff,"fresh dual receipt window expired; no prompt")
        if progressed:
            check(manual()==approval["pid"] and identify(c)==ids and time.monotonic()<=cutoff,"lost identity before issuance")
            return now
        previous=now;remaining=cutoff-time.monotonic()
        check(remaining>1.5,"no progressing receipt from both roles")
        time.sleep(min(3.,remaining))

def source():
    p=OLD/"original_s3.py"; st=p.lstat()
    check(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_mode&0o077==0 and digest(p)==RUNNER,"pinned private original runner missing or changed")
    # Existing credential remains within the already verified local runner; never print/save its source.
    s=p.read_text()
    for old,new,n in [(str(OLD),str(G),1),(OLD_TAG,TAG,2),("127.0.0.1:13002","127.0.0.1:13110",2),
                      ("print('PHASE=S3',flush=True)","before_s3(se)\nprint('PHASE=S3',flush=True)",1),
                      ("'scripts/bench/exp_a_latency.py'","'scripts/bench/opt1_prereg_r3_gate.py','measured'",1)]:
        check(s.count(old)==n,"private runner template mismatch")
        s=s.replace(old,new)
    return compile(s,"<pinned-private-opt1-runner>","exec")
def manual():
    hand=G/"OPERATOR_RELEASE_FOR_OPT1_PREREG_R3"
    check(G.is_dir() and G.resolve()==G and G.stat().st_uid==os.getuid() and not (G.stat().st_mode&0o077),"private guest directory must be owned and mode 0700")
    st=hand.lstat()
    check(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and (st.st_mode&0o022)==0 and release_doc()["tag"]==TAG,"explicit handoff missing")
    disk=G/"seed.img"; check(not disk.is_symlink() and disk.stat().st_nlink==1 and not disk.samefile(ROOT/"build/guest/seed.img"),"not a private seed")
    check((G/"smp").read_text().strip()=="1" and (G/"run/session").read_text().split()==["test",str(PORT)],"non-original CPU count/session")
    pid=int((G/"run/pid").read_text())
    ours=(Path("/proc")/str(pid)/"cmdline").read_bytes().decode().split("\0")
    check("qemu-system-x86_64" in Path(ours[0]).name and
          "file="+str(disk)+",if=none,id=disk0,format=raw,snapshot=on" in ours and
          "unix:"+str(G/"run/qmp.sock")+",server=on,wait=off" in ours and
          "user,id=net0,hostfwd=tcp:127.0.0.1:"+str(PORT)+"-:3000" in ours and
          ours[ours.index("-m")+1]=="4G" and ours[ours.index("-smp")+1]=="1","wrong guest command line")
    for pp in Path("/proc").glob("[0-9]*"):
        if pp.name==str(pid): continue
        try:
            comm=(pp/"comm").read_text().strip()
            if comm=="rustc" or comm.startswith("qemu-system"): raise RuntimeError("competing guest/build")
            if comm.startswith(("python","bash","sh","cargo")):
                argv=(pp/"cmdline").read_bytes().split(b"\0")
                if any(a.startswith(b"/tmp/eos-fair-owner-pair") or (a.startswith(b"/tmp/eos-fair") and a.endswith(b".py")) for a in argv):
                    raise RuntimeError("Fair supervisor/runner still active")
        except (FileNotFoundError,ProcessLookupError,PermissionError):pass
    return pid
def offline():
    src=source()
    for rel,expected in {
        "build/preheat_starry.py":"9b43af8b75ea59cc2b1ce4aac6642965dc947a7af4afc4ef2e4a637c8e8e55c4",
        "scripts/bench/common.py":"1a26d0c56f0901f6c2660339c9e22d35f17167a8bcd7abf2db51ee3e9a71f1b3",
        "scripts/bench/exp_a_latency.py":"94dc0c4a87b6f2f6790fe10958f1c808f2f72c8cd73e40c6d6f20e46f5a4b8f0",
    }.items(): check(digest(ROOT/rel)==expected,"benchmark/preheat changed; re-audit before use")
    archive=V/"observation-recovery-v1/private-package/grasp-object-0.4.23.opt1-recovery.zip"
    check(digest(archive)==PACKAGE,"staged ZIP mismatch")
    with zipfile.ZipFile(archive) as z:
        check(hashlib.sha256(z.read("scripts/skill.py")).hexdigest()==SKILL and hashlib.sha256(z.read("scripts/models.py")).hexdigest()==MODELS,"staged sources mismatch")
    return src
def identify(c):
    d=c.get_device(); rt=d.get("runtime_instance") or {}; pilot=d.get("pilot") or {}
    scene=rt.get("scene_instance_id",""); rid=rt.get("instance_id","")
    pilot_id=pilot.get("instance_id","")
    check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}",scene) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,190}",rid),"bad instance identity")
    check(d.get("robot_id")==ROBOT and rt.get("robot_id")==ROBOT and pilot.get("status")=="online" and pilot_id==rt.get("pilot_instance_id") and pilot_id,"pilot identity")
    check(rt.get("data_directory")==D+"/robots/"+ROBOT+"/"+rid,"instance package root mismatch")
    check((d.get("ability_framework") or {}).get("status")=="ready" and sum(bool(a.get("selected") and a.get("healthy")) for a in d.get("abilities",[]))==7,"abilities not ready")
    check(not d.get("current_execution_id") and str(d.get("status") or "").lower() in ("idle","ready",""),"existing work must not be stopped or replaced")
    skills={i["name"]:i["version"] for i in d.get("installed_skills",[]) if i.get("enabled") and i.get("status")=="installed"}
    check(skills=={"grasp-object":"0.4.23","semantic-navigation":"0.4.7","place-object":"0.4.42"},"skill set mismatch")
    check(c.runtime("GET","/api/v1/runtime").get("active_instance_id")==scene,"runtime scene mismatch")
    return {"scene":scene,"instance":rid,"pilot":pilot_id,"catalog_revision":d.get("skill_catalog_revision")}
def proof(ids):
    base=D+"/robots/"+ROBOT+"/"+ids["instance"]+"/pilot/skills"
    active=base+"/active/grasp-object"; target=base+"/packages/grasp-object/0.4.23"
    files=["/opt/embodied-platform/robot-skills/grasp-object-0.4.23.zip",D+"/data/robot-skills/packages/grasp-object/0.4.23/package.zip",active+"/scripts/skill.py",active+"/scripts/models.py"]
    want=[PACKAGE,PACKAGE,SKILL,MODELS]
    mark="EOSO"+secrets.token_hex(9).upper(); begin=mark+"B";end=mark+"E"
    # Strict typed console transcript; do not relay or save other guest console contents.
    cmd=("printf '\\n%s\\n' "+begin+"; readlink -f "+active+"; sha256sum "+" ".join(files)+"; printf '\\n%s\\n' "+end+"\n").encode()
    check("root@starry:" in (G/"run/serial.log").read_text(errors="replace"),"owned guest shell not ready")
    buf=b""; stop=time.monotonic()+75
    with socket.socket(socket.AF_UNIX) as sk:
        sk.settimeout(2);sk.connect(str(G/"run/console.sock"));sk.sendall(b"\n"+cmd)
        while len(buf)<512000 and time.monotonic()<stop:
            try:b=sk.recv(16384)
            except socket.timeout:continue
            if not b:break
            buf+=b
            if (b"\n"+end.encode()+b"\n") in buf.replace(b"\r",b""):break
    lines=buf.replace(b"\r",b"").decode(errors="replace").splitlines()
    check(lines.count(begin)==lines.count(end)==1 and lines.index(begin)<lines.index(end),"incomplete console receipt")
    body=lines[lines.index(begin)+1:lines.index(end)]
    check(target in body,"active skill not selected")
    for f,h in zip(files,want):
        check(sum(bool(re.fullmatch(h+r"\s+"+re.escape(f),line)) for line in body)==1,"guest source/package hash missing or unequal")
    return dict(package_sha256=PACKAGE,active_skill_sha256=SKILL,active_models_sha256=MODELS,active_link_target=target)
def before_s3(c):
    pid=manual(); ids=identify(c); event("PREHEAT_RETURNED",pid=pid); values=proof(ids);roles=roleproof(c,ids)
    check(manual()==pid and identify(c)==ids,"identity changed during proof")
    nonce=secrets.token_hex(24)
    os.environ["OPT1_PREREG_R3_SINGLE_USE"]=nonce
    doc=dict(pid=pid,roles=roles,permit_sha256=hashlib.sha256(nonce.encode()).hexdigest(),**ids,**values)
    with (G/"verified-before-s3.json").open("x") as f:json.dump(doc,f)
    event("VERIFIED_BEFORE_S3",pid=pid,roles=roles,**ids,**values)
def measured():
    manual(); approval=json.loads((G/"verified-before-s3.json").read_text())
    check(manual()==approval["pid"],"QEMU changed before experiment")
    nonce=os.environ.pop("OPT1_PREREG_R3_SINGLE_USE","")
    check(len(nonce)==48 and hashlib.sha256(nonce.encode()).hexdigest()==approval["permit_sha256"],
          "not launched by current live identity gate")
    check(sys.argv[2:]==["--target","starry","--stage-tag",TAG,"--studio-url","http://127.0.0.1:13110",
          "--runtime-url","http://127.0.0.1:8036","--password-file",str(G/"admin-password"),
          "--out-dir",str(O/"exp_a"),"--ready-timeout","3600","--exec-timeout","600",
          "--mode","live-ai","--llm-model","deepseek-flash","--llm-base-url","https://api.deepseek.com/v1"],
          "benchmark protocol differs from allowlist")
    with (G/"s3-single-use-started").open("x") as f: f.write(TAG+"\n")
    import common,exp_a_latency
    check(hashlib.sha256(exp_a_latency.DEFAULT_S3_PROMPT.encode()).hexdigest()=="3ea8071ee892525be10c9358e168814264a8926017d75fc4294444830d9a2dc9","prompt mismatch")
    original=common.SemanticClient.reset_scene
    def reset(c,*a,**k):
        def check_selection():
            ids=identify(c)
            check(all(ids[n]==approval[n] for n in ("scene","instance","pilot")),"instance changed after proof")
        check_selection()
        settings=c.api("GET","/api/v1/settings")
        llm=(settings.get("settings") or {}).get("llm") or {}
        provider=(llm.get("providers") or {}).get("deepseek-flash") or {}
        options=provider.get("options") or {}
        check(llm.get("default")=="deepseek-flash" and provider.get("model")=="deepseek-flash"
              and provider.get("service")=="deepseek" and provider.get("base_url")=="https://api.deepseek.com/v1"
              and options.get("timeout_seconds")==300 and options.get("max_tokens")==16384,
              "provider configuration did not read back original settings; stop before timer")
        event("PROVIDER_READBACK_BEFORE_RESET",model="deepseek-flash",timeout_s=300,max_tokens=16384)
        value=original(c,*a,**k)
        check_selection()
        roles=await_advanced(c,identify(c),approval); check(manual()==approval["pid"],"guest changed after double role proof")
        with (G/"prompt-or-veto.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX);check(not (G/"pressure-veto.json").exists(),"resource veto before original prompt")
            with (G/"original-prompt-permitted").open("x") as f:f.write(TAG+"\n")
        event("RESET_CONFIRMED_BEFORE_TIMER",scene=approval["scene"],pid=approval["pid"],roles=roles)
        return value
    common.SemanticClient.reset_scene=reset
    sys.argv=sys.argv[:1]+sys.argv[2:]
    try:return exp_a_latency.main()
    finally:event("MEASURED_RUNNER_RETURNED",result_present=(O/"exp_a/result.json").is_file())
def main():
    cmd=sys.argv[1] if len(sys.argv)>1 else "offline"
    if cmd=="measured": return measured()
    code=offline()
    if cmd=="offline": print("OFFLINE_INPUTS_VERIFIED (no image or guest action)");return
    check(cmd=="run","usage: offline | run (explicit manual handoff only)")
    os.umask(0o077); pid=manual()
    check(digest(G/"starryos.elf")==ELF and digest(G/"run/esp/EFI/BOOT/BOOTX64.EFI")==EFI,"ELF/EFI identity mismatch")
    O.mkdir(exist_ok=False);event("PRIVATE_BOOT_IDENTITY_OK",pid=pid,elf_sha256=ELF,efi_sha256=EFI)
    exec(code,{"__name__":"__main__","before_s3":before_s3})
if __name__=="__main__":
    try: sys.exit(main())
    except Exception as e: print("OPT1_GATE_STOP",type(e).__name__,str(e) if isinstance(e,RuntimeError) else "",file=sys.stderr);sys.exit(2)
