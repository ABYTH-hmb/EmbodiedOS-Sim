"""Retest two S3 instructions with a fresh Fair guest and a dedicated instance of the same physics runtime."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import threading
import time
from urllib.request import build_opener, ProxyHandler

from run_live import host_idle, qemu_pids

WORK=Path(__file__).parent
BASE=Path("/tmp/eos-kw-fair-3-r2")
GUEST=Path("/tmp/eos-fair-isolated-runtime-r1")
TAG="D2-fair-isolated-runtime-S4-r1"
BENCH=Path("build/bench")
OUT=BENCH/TAG
PORT=8046
GATEWAY=13242
NET=build_opener(ProxyHandler({}))


def persist(path,value):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(value,indent=2))
    temp.replace(path)


def read_runtime(port):
    with NET.open(f"http://127.0.0.1:{port}/api/v1/runtime",timeout=6) as stream:
        return json.load(stream)


def stage():
    cfg=json.loads((BASE/"continue-run.json").read_text())
    assert cfg["solver_wall_budget_s"]==3 and not cfg["expect_embodied"]
    GUEST.mkdir(mode=0o700)
    image=GUEST/"seed.img"
    subprocess.run(["cp","--reflink=auto","--sparse=always","--",str(BASE/"seed.img"),str(image)],check=True)
    assert image.stat().st_ino!=(BASE/"seed.img").stat().st_ino
    debugfs=Path.home()/".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
    def edit(cmd,write=False):
        args=[str(debugfs)]+(["-w"] if write else [])+["-R",cmd,str(image)]
        return subprocess.run(args,check=True,capture_output=True).stdout
    name="/etc/embodied-platform/config.env"
    orig=edit("cat "+name)
    old=b"http://10.0.2.2:8036"
    assert orig.count(old)==1
    updated=orig.replace(old,f"http://10.0.2.2:{PORT}".encode())
    tmp=GUEST/"private-physics.env";tmp.write_bytes(updated)
    edit("rm "+name,True)
    edit("write "+str(tmp)+" "+name,True)
    assert edit("cat "+name)==updated
    if HANDOFF:
        product=GUEST/"product"
        (product/"bin").mkdir(parents=True)
        build=GUEST/"server-build";build.mkdir()
        extra_path=[str(Path.home()/".local/opt/go-1.25.4/bin"),str(Path.home()/"local/bin")]
        os.environ["PATH"]=":".join(extra_path+[os.environ["PATH"]])
        os.environ["GOFLAGS"]="-p=1"
        os.environ["GOMEMLIMIT"]="700MiB"
        os.environ["GOTOOLCHAIN"]="local"
        with (OUT/"server-build.log").open("x") as build_log:
            command=[sys.executable,"-c","import sys; from pathlib import Path; sys.path.insert(0,'platform/guest'); import prepare; prepare.build_compatible_server(Path(sys.argv[1]),Path(sys.argv[2]),wait_for_robot=True)",str(product),str(build)]
            subprocess.run(command,stdout=build_log,stderr=subprocess.STDOUT,check=True)
        overlay=build/"semantic-server-src/overlay.json"
        tests=json.loads(overlay.read_text())
        repo=Path("platform/semantic").resolve()
        case=Path("platform/guest/patches/server/tests/robot-handoff_test.go.in").resolve()
        tests["Replace"][str(repo/"internal/workflow/guest_handoff_test.go")]=str(case)
        test_overlay=build/"handoff-test-overlay.json";test_overlay.write_text(json.dumps(tests))
        with (OUT/"handoff-regression.log").open("x") as log:
            subprocess.run(["go","test","-vet=off","-p=1","-count=1","-overlay",str(test_overlay),
                            "-run","TestGuestHandoff|TestRobotExecutionCompletedAdvancesOnlyItsSubTask|TestRobotAvailabilityEventWakesWaitingTask",
                            "./internal/workflow"],cwd=repo,stdout=log,stderr=subprocess.STDOUT,check=True)
        binary=product/"bin/semantic-server"
        installed="/opt/embodied-platform/bin/semantic-server"
        old_server=edit("cat "+installed)
        if not old_server.startswith(b"\x7fELF"):
            raise RuntimeError("The reference image has no native platform server at the validated path")
        cfg["reference_server_sha256"]=hashlib.sha256(old_server).hexdigest()
        del old_server
        edit("rm "+installed,True)
        edit("write "+str(binary)+" "+installed,True)
        edit("set_inode_field "+installed+" mode 0100700",True)
        cfg["handoff_server_sha256"]=hashlib.sha256(binary.read_bytes()).hexdigest()
        if hashlib.sha256(edit("cat "+installed)).hexdigest()!=cfg["handoff_server_sha256"]:
            raise RuntimeError("Server read-back differs from the freshly compiled binary")
    for item in ["admin-password","starryos.elf"]:
        (GUEST/item).symlink_to((BASE/item).resolve(strict=True))
    shutil.copyfile(BASE/"smp",GUEST/"smp")
    cfg.update(port=GATEWAY,physics_port=PORT,seed_inode=image.stat().st_ino,
               stage=TAG+"-warmup",base_config_sha256=hashlib.sha256(orig).hexdigest(),
               private_config_sha256=hashlib.sha256(updated).hexdigest())
    persist(GUEST/"continue-run.json",cfg)
    return cfg


def memory(pid):
    try:
        return {l.split(":")[0]:int(l.split()[1]) for l in Path(f"/proc/{pid}/status").read_text().splitlines()
                if l.startswith(("VmRSS:","VmSwap:","VmHWM:","Threads:"))}
    except FileNotFoundError:
        return {}


def trace(physics,stop):
    with (OUT/"host-resources.jsonl").open("x") as f:
        while not stop.is_set():
            guests=list(qemu_pids())
            available={l.split(":")[0]:int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines()
                       if l.startswith(("MemAvailable:","SwapFree:"))}
            f.write(json.dumps(dict(unix_s=time.time(),physics=memory(physics),free_kib=available,
                                    guest=memory(guests[0]) if len(guests)==1 else {}))+"\n");f.flush()
            stop.wait(10)


def run():
    os.umask(0o077)
    host_idle()
    assert not list(qemu_pids())
    for port in (PORT,GATEWAY):
        import errno
        with socket.socket() as s:
            assert s.connect_ex(("127.0.0.1",port))==errno.ECONNREFUSED
    OUT.mkdir(parents=True,exist_ok=False)
    cfg=stage()
    install=Path.home()/".local/share/semantic/runtime-envs/local-native-mujoco/0.4.0-dev.0"
    plugin=install/"bin/plugin-mujoco"
    assets=Path.home()/".local/share/semantic/releases/0.1.0-musl.3/assets/mujoco"
    assert plugin.is_file() and assets.is_dir()
    env=dict(os.environ,PLUGIN_MUJOCO_HOST="127.0.0.1",PLUGIN_MUJOCO_PORT=str(PORT),MUJOCO_GL="egl",
             MUJOCO_ASSET_ROOT=str(assets),PLUGIN_MUJOCO_PUBLIC_ENDPOINT=f"http://10.0.2.2:{PORT}",
             PLUGIN_MUJOCO_AUTHORING_ROOT=str((GUEST/"authoring").resolve()),PLUGIN_MUJOCO_REALTIME="1",
             PLUGIN_MUJOCO_BACKEND="mujoco",EMBODIED_QEMU_ACCEL="kvm")
    env.pop("DEEPSEEK_API_KEY",None)
    stop=threading.Event()
    with (OUT/"physics.log").open("x") as log, (OUT/"driver.log").open("x") as driver:
        proc=subprocess.Popen([str(plugin)],env=env,stdout=log,stderr=subprocess.STDOUT)
        monitor=threading.Thread(target=trace,args=(proc.pid,stop),daemon=True);monitor.start()
        evidence=dict(physics_pid=proc.pid,physics_port=PORT,assets=str(assets),physics_program=str(plugin),
                      physics_program_sha256=hashlib.sha256(plugin.read_bytes()).hexdigest(),
                      installed_runtime_source_sha256=hashlib.sha256(next(install.glob("lib/python*/site-packages/plugin_mujoco/**/instance.py")).read_bytes()).hexdigest(),
                      gateway=GATEWAY,group="fair",virtual_cpus=1,guest_mib=4096,solver_s=cfg["solver_wall_budget_s"],
                      waits_for_robot_handoff=HANDOFF,reference_server=cfg.get("reference_server_sha256"),
                      patched_server=cfg.get("handoff_server_sha256"))
        persist(OUT/"deployment.json",evidence)
        booted=False
        try:
            start=time.monotonic()
            while time.monotonic()-start<120:
                if proc.poll() is not None:
                    raise RuntimeError("Private physics runtime exited before readiness")
                try:
                    rt=read_runtime(PORT)
                except OSError:
                    time.sleep(1);continue
                if rt.get("engine")=="mujoco" and not rt.get("active_instance_id"):
                    break
                time.sleep(1)
            else:
                raise RuntimeError("Private physics runtime did not become ready")
            evidence.update(runtime_version=rt.get("version"),physics_ready_s=time.monotonic()-start)
            persist(OUT/"deployment.json",evidence)
            cmd=[sys.executable,"-Bu",str(WORK/"run_live.py"),str(GUEST),"--preheat-only","--review-seconds","0"]
            subprocess.run(cmd,env=env,stdout=driver,stderr=subprocess.STDOUT,check=True)
            booted=True
            cmd=[sys.executable,"-Bu",str(WORK/"pairs.py"),"--guest",str(GUEST),"--load","s4","--tag",TAG,"--pairs","1"]
            subprocess.run(cmd,env=env,stdout=driver,stderr=subprocess.STDOUT,check=True)
            path=OUT/"result.json"
            pairs=json.loads(path.read_text())["pairs"]
            evidence["strict_pair_pass"]=len(pairs)==1 and len(pairs[0]["rounds"])==2 and pairs[0]["completed_prefix"]==8 and pairs[0]["uninterrupted"] and pairs[0]["load_verified"]
            persist(OUT/"deployment.json",evidence)
            if not HANDOFF:
                from single_wrist import run as run_single_wrist
                run_single_wrist(GUEST,GUEST,"D2-fair-formal")
        finally:
            try:
                if booted:
                    subprocess.run([sys.executable,"-Bu",str(WORK/"release.py"),str(GUEST),"--fault-only"],env=env,stdout=driver,stderr=subprocess.STDOUT,check=True)
            finally:
                stop.set();monitor.join(12)
                # The process and this entire fixture were created solely for this trial.
                # Keep an active failed fixture available for investigation.
                if proc.poll() is None:
                    try:
                        idle=not read_runtime(PORT).get("active_instance_id")
                    except OSError:
                        idle=False
                    if idle and not list(qemu_pids()):
                        proc.terminate();proc.wait(timeout=30)
                        evidence["owned_runtime_released"]=True
                persist(OUT/"deployment.json",evidence)
    print("Independent fresh-deployment pair",evidence.get("strict_pair_pass"),evidence.get("owned_runtime_released"),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--handoff",action="store_true",help="Test the event-driven robot availability handoff in an independent guest")
    HANDOFF=parser.parse_args().handoff
    if HANDOFF:
        GUEST=Path("/tmp/eos-fair-isolated-runtime-handoff-r1")
        TAG="D2-fair-isolated-runtime-handoff-S4-r1"
        OUT=BENCH/TAG
    run()
