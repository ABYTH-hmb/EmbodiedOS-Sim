"""Boot an isolated stock Linux guest, run the original live workload and release only its own scene."""
import errno
import hashlib,json,os,shlex,socket,subprocess,sys,time,urllib.request
from pathlib import Path
from datetime import datetime
sys.path.insert(0,"scripts/bench")
import common
from advance import cred

work=Path(__file__).parent;root=Path("/tmp/eos-stock014-board");case=sys.argv[1] if len(sys.argv)>1 else "1"
matched="--matched-solver" in sys.argv[2:]
if matched and "--formal-control" not in sys.argv[2:] and case!="7":raise ValueError("Use the registered case for the matched solver")
out=Path("build/bench")/("D2-qual-board-linux-matched-r1" if matched else "D2-Board-Linux-stock014-r"+case)
formal_control="--formal-control" in sys.argv[2:]
if formal_control:
    assert matched
    design_input="--design-input" in sys.argv[2:]
    plan_name="board-design-order.json" if design_input else "board-formal-order.json"
    formal_plan=json.loads((work.parent/"D2-opt2-integration"/plan_name).read_text())
    formal_row,=[r for r in formal_plan["runs"] if str(r["case_id"])==case]
    if design_input:
        expected="D2-formal-board-design-r"+str(formal_row["round"]) if formal_row["formal"] else "D2-qual-board-design-r1"
    else:
        expected="D2-formal-board-linux-matched-r"+str(formal_row["round"])
    assert formal_row["directory"]==expected
    out=work.parent/formal_row["directory"]
os.umask(0o077);out.mkdir(exist_ok=False,parents=True)
if not (root/"stock.img").is_file():
    with (out/"stage.log").open("x") as f:subprocess.run(["nice","-n","15",sys.executable,"-Bu",str(work/"stage_board.py")],stdout=f,stderr=subprocess.STDOUT,check=True)
q=Path.home()/".local/opt/qemu-8.2.2/bin/qemu-system-x86_64"
sock=root/("qmp-"+case);console=root/("console-"+case);serial=out.resolve()/"serial.log"
port=19481+int(case)
assert 19482<=port<19580
url=f"http://127.0.0.1:{port}";runtime="http://127.0.0.1:8036"
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def get(path):
    with opener.open(runtime+path,timeout=8) as r:return json.load(r)
assert not get("/api/v1/runtime").get("active_instance_id")
with socket.socket() as probe:
    probe.settimeout(1)
    assert probe.connect_ex(("127.0.0.1",port))==errno.ECONNREFUSED,"stock gateway port is already listening"
disk=root/"stock.img"
disk_format="raw"
if matched:
    from board_matched_solver import stage as stage_matched
    matched_work=work.parent/"D2-opt2-integration"
    if formal_control:
        from board_matched_solver import reuse_qualified
        disk=reuse_qualified(out,matched_work,formal_plan)
    else:
        assert json.loads((matched_work/"board-matched-order.json").read_text())["directory"]==out.name
        disk=stage_matched(out,matched_work)
    disk_format="qcow2"
elif case=="6":
    from board_asset_path import stage
    disk=stage(out)
cmd=[str(q),"-machine","q35","-accel","kvm","-cpu","host","-smp","1","-m","4G","-display","none","-monitor","none","-no-reboot",
     "-kernel","/mnt/c/Program Files/WSL/tools/kernel","-append","root=/dev/nvme0n1 rootfstype=ext4 rw rootwait console=ttyS0 init=/init net.ifnames=0",
     "-drive","file="+str(disk)+",format="+disk_format+",if=none,id=disk0,snapshot=on","-device","nvme,drive=disk0,serial=embodied,max_ioqpairs=64,msix_qsize=65",
     "-device","virtio-net-pci,netdev=net0","-netdev",f"user,id=net0,hostfwd=tcp:127.0.0.1:{port}-:19300",
     "-chardev","socket,id=boarduart,path="+str(console)+",server=on,wait=off,logfile="+str(serial),"-serial","chardev:boarduart",
     "-qmp","unix:"+str(sock)+",server=on,wait=off"]
receipt={"linux_release":"0.1.4","qemu":cmd,"started":datetime.now().astimezone().isoformat(),"outcome":"started"}
password=(root/"admin-password").read_text().strip()
c=common.SemanticClient(url,runtime,"admin",password,target="linux",ready_timeout=300,timeout=35,ability_timeout=90,exec_timeout=600)
child=None;pr=None;scene=None
def tty(message):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(2);s.connect(str(console));s.sendall(("\n"+message+"\n").encode());time.sleep(1.5)
try:
    with (out/"qemu.log").open("x") as log:child=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT)
    deadline=time.monotonic()+70
    while time.monotonic()<deadline and child.poll() is None:
        try:
            with opener.open(url+"/api/v1/system/healthz",timeout=1) as r:
                if r.status==200:break
        except OSError:time.sleep(1)
    else:raise RuntimeError("Linux guest gateway did not become healthy")
    assert "BOARD_CPUS=1" in serial.read_text(errors="replace")
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(5);s.connect(str(sock))
        with s.makefile("rwb") as f:
            json.loads(f.readline())
            for name in ["qmp_capabilities","query-kvm","query-cpus-fast","query-memory-size-summary"]:
                f.write((json.dumps({"execute":name,"id":name})+"\n").encode());f.flush()
                while True:
                    row=json.loads(f.readline())
                    if row.get("id")==name:break
                receipt[name]=row["return"]
    assert receipt["query-kvm"]["enabled"] and len(receipt["query-cpus-fast"])==1 and receipt["query-memory-size-summary"]["base-memory"]==4*2**30
    c.login();pr=c.resolve_project()
    rel=Path("/tmp/eos-linux014-qualified/install/current");manifest=json.loads((rel/"release.json").read_text())
    for skill in manifest["robot_skills"]:
        req=urllib.request.Request(url+"/api/v1/robot-skills",data=(rel/skill["path"]).read_bytes(),headers={"Authorization":"Bearer "+c.token,"Content-Type":"application/zip"},method="POST")
        with opener.open(req,timeout=30) as reply:published=json.load(reply)
        actual=published.get("skill",published);assert actual["name"]==skill["name"] and actual["version"]==skill["version"]
    mark=time.monotonic()
    if formal_control:
        c.ensure_ready(variant=formal_plan["layout"],seed=formal_plan["seed"])
        receipt["requested_seed"]=formal_plan["seed"]
    else:
        c.ensure_ready()
    receipt["preheat_s"]=time.monotonic()-mark
    scene=c.instance_id;receipt.update(project=pr,scene=scene)
    if matched:
        info=get("/api/v1/scene-instances/"+scene)
        snapshot=get("/api/v1/scene-instances/"+scene+"/snapshot")
        manifest={k:info.get(k) for k in ("instance_id","scene_key","layout","layout_id","generation","state")}
        manifest["snapshot_generation"]=snapshot.get("generation")
        manifest["robot_models"]=[{k:r.get(k) for k in ("robot_id","model_profile")} for r in snapshot.get("robots",[])]
        (out/"board-scene-before.json").write_text(json.dumps(manifest,indent=2))
    dest=out/"exp_a"
    args=[sys.executable,"-Bu","scripts/bench/exp_a_latency.py","--target","linux","--stage-tag",out.name,"--studio-url",url,"--runtime-url",runtime,"--password-file",str(root/"admin-password"),"--out-dir",str(dest),"--mode","live-ai","--save-s3-trajectory","--ready-timeout","300"]
    if matched:args+=["--verify-robot-model","--load","idle"]
    if formal_control and design_input:
        text=json.loads((matched_work/"s3-prompt-provenance.json").read_text())["design"]
        assert hashlib.sha256(text.encode()).hexdigest()==formal_plan["prompt_sha256"]
        args+=["--s3-prompt",text]
    with (out/"live.log").open("x") as f:
        key=cred.read_text().strip()
        proc=subprocess.Popen(args,env=dict(os.environ,DEEPSEEK_API_KEY=key),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace")
        for line in proc.stdout:f.write(line.replace(key,"[REDACTED]"));f.flush()
        if proc.wait():raise RuntimeError("Live bench did not exit normally")
    result=json.loads((dest/"result.json").read_text())["s3_live_ai"];receipt["outcome"]=result["status"];receipt["e2e_s"]=result.get("e2e_wct_s");receipt["xy_mm"]=(result.get("physical") or {}).get("end_place_err_xy_mm")
    if result.get("workflow_id"):
        from board_evidence import collect
        try:collect(c,result["workflow_id"],out/"executions.json")
        except (common.SemanticError,KeyError) as exc:receipt["detail_error"]=str(exc)[:240]
    from visible_token import save
    save(c,dest/"result.json")
except Exception as error:
    receipt.update(outcome="error",error=str(error).replace(password,"[redacted]"))
    print("Stock Linux Board probe",type(error).__name__,receipt["error"][:380],flush=True)
    if child and child.poll() is None and console.exists():
        try:tty("echo BOARD_LOCAL_DIAGNOSTIC; tail -c 3000 /tmp/eos-linux014-qualified/install/logs/server.log")
        except OSError:pass
finally:
    if matched and child and child.poll() is None and console.exists():
        from board_matched_solver import collect as collect_solver
        try:
            collect_solver(out,serial,tty)
        except Exception as exc:
            receipt["solver_collection_error"]=type(exc).__name__
    if pr:
        try:
            c.api("DELETE","/api/v1/settings/keys/deepseek",expected=(200,204,404))
            snap=(c.api("GET",f"/api/v1/projects/{pr}/simulation/snapshot").get("simulation") or {}).get("instance") or {}
            active=get("/api/v1/runtime").get("active_instance_id")
            if active:
                assert snap.get("instance_id")==active and snap.get("layout")=="layout_smoke"
                c.api("POST",f"/api/v1/projects/{pr}/simulation/instances/{active}/stop",{},timeout=90)
                for _ in range(45):
                    if not get("/api/v1/runtime").get("active_instance_id"):break
                    time.sleep(1)
                else:raise RuntimeError("Failed to release Board scene")
            receipt["scene_released"]=True
        except Exception as error:receipt["cleanup_error"]=str(error).replace(password,"[redacted]")
    if child is not None and child.poll() is None:
        child.terminate();child.wait(timeout=20)
    receipt["finished"]=datetime.now().astimezone().isoformat()
    (out/"result.json").write_text(json.dumps(receipt,indent=2))
    print("Stock Linux Board",receipt["outcome"],receipt.get("e2e_s"),receipt.get("xy_mm"),flush=True)
