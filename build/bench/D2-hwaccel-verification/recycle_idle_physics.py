"""Release memory at a boundary by gracefully recycling only the idle 1208 private test physics service."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import signal
import subprocess
import time
from urllib.request import build_opener, ProxyHandler

WORK=Path(__file__).parent.resolve()
ROOT=Path.cwd().resolve()
EXPECTED=Path.home()/".local/share/semantic/runtime-envs/local-native-mujoco/0.4.0-dev.0/bin/plugin-mujoco"
LOG=Path("/tmp/eos-s3-1208-linux-mujoco.log")
OUT=WORK/"idle-physics-recycle.json"
NET=build_opener(ProxyHandler({}))
OLD=61302
DISPATCHER=419217
OWNER=419216


def status(pid):
    f=Path("/proc")/str(pid)
    stat=(f/"stat").read_text()
    parts=stat[stat.rindex(")")+2:].split()
    return parts[0],int(parts[1]),int(parts[19])


def memory(pid):
    free={l.split(":")[0]:int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith(("MemAvailable:","SwapFree:"))}
    f=Path("/proc")/str(pid)/"status"
    proc={l.split(":")[0]:int(l.split()[1]) for l in f.read_text().splitlines() if l.startswith(("VmRSS:","VmSwap:"))} if f.exists() else {}
    return dict(host_kib=free,physics_kib=proc)


def runtime():
    with NET.open("http://127.0.0.1:8036/api/v1/runtime",timeout=6) as handle:
        return json.load(handle)


def save(data):
    temp=OUT.with_suffix(".tmp");temp.write_text(json.dumps(data,indent=2));temp.replace(OUT)


def no_guest():
    for f in Path("/proc").glob("[0-9]*/comm"):
        try:
            if f.read_text().startswith("qemu-system"):
                raise RuntimeError("A virtual guest is still using the testbed")
        except FileNotFoundError:
            pass


def main():
    assert not OUT.exists()
    old=Path("/proc")/str(OLD)
    argv=(old/"cmdline").read_bytes().split(b"\0")
    assert len(argv)==3 and argv[1]==os.fsencode(EXPECTED)
    assert (old/"cwd").resolve()==ROOT and (old/"fd/1").resolve()==LOG and (old/"fd/2").resolve()==LOG
    assert status(DISPATCHER)[1]==OWNER and b"build/bench/D2-hwaccel-verification/design_suite.py" in (Path("/proc")/str(DISPATCHER)/"cmdline").read_bytes().split(b"\0")
    identity=status(DISPATCHER)[2]
    original_start=status(OLD)[2]
    fair=list((ROOT/"build/bench").glob("D2-fair-KVM-waypoint3-r2/exp_a/scene-release.json"))
    assert len(fair)==1 and json.loads(fair[0].read_text())["guest_released"]
    assert not runtime().get("active_instance_id")
    no_guest()
    data=dict(previous_pid=OLD,previous_start_tick=original_start,old_log=str(LOG),program=str(EXPECTED),
              program_sha256=hashlib.sha256(EXPECTED.read_bytes()).hexdigest(),prior_scene_release=str(fair[0]),
              phase="waiting_between_completed_trials",requested_at=datetime.datetime.now().astimezone().isoformat())
    save(data)
    os.kill(DISPATCHER,signal.SIGSTOP)
    try:
        d=Path("/proc")/str(DISPATCHER)
        while True:
            children=(d/"task"/str(DISPATCHER)/"children").read_text().split()
            if all(status(int(p))[0]=="Z" for p in children):
                break
            time.sleep(2)
        assert status(DISPATCHER)==("T",OWNER,identity)
        no_guest()
        before=runtime()
        assert before["engine"]=="mujoco" and not before.get("active_instance_id") and before["state"] in {"ready","idle"}
        assert (old/"fd/1").resolve()==LOG and status(OLD)[2]==original_start
        keep={b"PLUGIN_MUJOCO_PUBLIC_ENDPOINT",b"MUJOCO_GL",b"PLUGIN_MUJOCO_HOST",b"PLUGIN_MUJOCO_PORT",b"MUJOCO_ASSET_ROOT"}
        setting={k.decode():v.decode() for field in (old/"environ").read_bytes().split(b"\0") for k,sep,v in [field.partition(b"=")] if k in keep}
        assert setting["PLUGIN_MUJOCO_PUBLIC_ENDPOINT"]=="http://10.0.2.2:8036" and setting["PLUGIN_MUJOCO_HOST"]=="127.0.0.1" and setting["MUJOCO_GL"]=="egl"
        data.update(phase="stopping_idle_owned_runtime",before=memory(OLD),old_endpoint=before,settings=setting,
                    boundary_at=datetime.datetime.now().astimezone().isoformat())
        save(data)
        os.kill(OLD,signal.SIGTERM)
        for _ in range(120):
            if not old.exists() or status(OLD)[0]=="Z":
                break
            time.sleep(.5)
        else:raise RuntimeError("The old process did not shut down gracefully")
        data.update(phase="starting_identical_runtime",after_stop=memory(0));save(data)
        env=dict(os.environ,**setting)
        env.pop("DEEPSEEK_API_KEY",None)
        with (WORK/"fresh-shared-physics.log").open("x") as log:
            proc=subprocess.Popen(["bash","build/start_mujoco.sh"],env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        data["new_pid"]=proc.pid;save(data)
        deadline=time.monotonic()+120
        while time.monotonic()<deadline and proc.poll() is None:
            try:
                new=runtime()
            except OSError:
                time.sleep(.5);continue
            if new.get("engine")==before["engine"] and new.get("version")==before["version"] and new.get("state") in {"idle","ready"} and not new.get("active_instance_id"):
                break
            time.sleep(.5)
        else:raise RuntimeError("The replacement runtime did not verify")
        effective=(Path("/proc")/str(proc.pid)/"environ").read_bytes().split(b"\0")
        assert all((k+"="+v).encode() in effective for k,v in setting.items())
        data.update(phase="verified",after=memory(proc.pid),new_endpoint=new,ready_at=datetime.datetime.now().astimezone().isoformat())
        save(data)
    except Exception as error:
        data.update(error=str(error)[:450]);save(data);raise
    finally:
        if status(DISPATCHER)==("T",OWNER,identity):
            os.kill(DISPATCHER,signal.SIGCONT)


if __name__=="__main__":
    main()
