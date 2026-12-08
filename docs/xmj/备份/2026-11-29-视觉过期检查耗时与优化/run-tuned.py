from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path.cwd()/"tools/bridge"))
from bench_vision_control import (apply_tick, listener, request_image, restore_pose, wait_for_frame, ZERO)
from bench_vision_latency import Serial
from prepared_guest import qemu_command, signature
from qemu_cpu_affinity import QemuCpus, validate_pair
from serve_control import terminate_guest
from verify import Bridge, SemanticScene, WORKSPACE, require
from vision import MAX_AGE_MS, VisionChannel

PORT, IMAGE_PORT = 18673, 18677
HOST = validate_pair((10,14))
CONFIG = {
    "fair-raw": ("fair", "raw"),
    "fair-cache": ("fair", "cache"),
    "fifo-raw": ("fifo", "raw"),
    "fifo-cache": ("fifo", "cache"),
}
out = Path(__file__).resolve().parent
data = json.loads((out/"base-manifest.json").read_text())
for artifact in data["artifacts"].values():
    require(signature(Path(artifact["path"])) == artifact,"prepared StarryOS artifact changed")

def boot(log, monitor, host, mode, timer, policy, gate):
    cmd=qemu_command(data)+["-qmp",f"unix:{monitor},server=on,wait=off"]
    guest=subprocess.Popen(cmd,cwd=WORKSPACE, stdin=subprocess.PIPE, stdout=log,
                           stderr=subprocess.STDOUT,start_new_session=True)
    try:
        cpu=QemuCpus(guest.pid,monitor)
        masks=cpu.set_affinity(host)
        host_policies=[os.sched_getscheduler(tid) for tid in cpu.tids]
        require(host_policies == [os.SCHED_OTHER]*2,"unexpected host vCPU policy")
        limit=time.monotonic()+105
        while time.monotonic()<limit:
            require(guest.poll() is None,"guest terminated before shell")
            with Path(log.name).open("rb") as boot_log:
                boot_log.seek(max(0,boot_log.seek(0,2)-8192))
                if b"root@starry:" in boot_log.read():
                    break
            time.sleep(.08)
        else:
            raise TimeoutError("guest shell prompt missing")
        command=f"exec /usr/bin/gate-tuned-agent 10.0.2.2 {PORT} {IMAGE_PORT} --vision-{mode} {timer} {policy} {gate}\n"
        guest.stdin.write(command.encode())
        guest.stdin.flush()
        return guest, cpu, masks, host_policies
    except BaseException:
        terminate_guest(guest)
        raise

def wait_state(bridge,conn,status):
    limit=time.monotonic()+9
    while time.monotonic()<limit:
        response=bridge.exchange(conn,bridge.next("bench_state",ZERO))
        if response["status"]==status:
            return
        require(response["status"]!="bench_failed","guest HMB benchmark failed")
        time.sleep(.1)
    raise TimeoutError(f"missing {status}")

def exercise(mode, scene, bridge, conn, images, pool, evidence):
    channel=VisionChannel(images,"http://127.0.0.1:8036")
    scene.hold()
    _, reference=scene.pose()
    warm=bridge.exchange(conn,bridge.next("bench_warm",ZERO))
    require(warm["status"]=="bench_warming","guest warm-up failed to start")
    t0=time.monotonic()
    wait_state(bridge,conn,"bench_ready")
    evidence["warmup_ms"]=(time.monotonic()-t0)*1000

    _, seed_seq, job=request_image(mode,bridge,conn,images,pool,channel.capture(scene))
    job.result(timeout=8)
    seed=wait_for_frame(bridge,conn,seed_seq)
    require(seed["status"]=="vision_turn","fixture requires off-center visual target")
    evidence["seed"]=seed

    _, stall_seq, stalled=request_image(mode,bridge,conn,images,pool,None)
    record=bridge.exchange(conn,bridge.next("bench_record",ZERO))
    require(record["status"]=="bench_recording","guest did not start capturing timing")
    withheld_at,released_at=stalled.result(timeout=8)
    evidence["camera_stall"]={"duration_ms":(released_at-withheld_at)*1000,"sequence":stall_seq}
    wait_state(bridge,conn,"bench_done")
    measured=bridge.exchange(conn,bridge.next("bench_stale",[0,0,seed_seq,0,0]))
    require(measured["vision_source"]==seed_seq and measured["vision_age_ms"]>MAX_AGE_MS,
            "no measured stale sample while camera was blocked")
    if mode=="gated":
        require(measured["kernel_allowed"]==0 and measured["next"]==[0,0] and measured["status"]=="vision_stale",
                "kernel gate did not clear expired output")
    evidence["stall_decision"]=measured
    evidence["stall_physics"]=apply_tick(scene,mode,bridge.task+"-stale",measured,time.monotonic(),
                                          expect_turn=mode=="dual")
    restore_pose(scene,bridge.task+"-restore",reference)
    _, fresh_seq, job=request_image(mode,bridge,conn,images,pool,channel.capture(scene))
    job.result(timeout=8)
    fresh=wait_for_frame(bridge,conn,fresh_seq)
    require(fresh["status"]=="vision_turn","fresh frame did not restore control")
    evidence["recovery"]=fresh
    evidence["recovery_physics"]=apply_tick(scene,mode,bridge.task+"-fresh",fresh,time.monotonic(),expect_turn=True)
    restore_pose(scene,bridge.task+"-cleanup",reference)

def parse_output(log, policy, mode, evidence):
    raw=log.read_text(errors="replace")
    expected = "policy=1 priority=1 cpu=0" if policy=="fifo" else "policy=0 priority=0 cpu=0"
    require("HMB_NATIVE "+expected in raw,"missing native policy readback")
    require("HMB_DONE samples=120 failed=0 background=8 warm=50" in raw,"incomplete HMB run")
    samples=[]
    for match in re.finditer(r"^HMB_LOOP ((?:-?\d+ ){10})(\w+)$",raw,re.M):
        i,release,start,finish,cpu,running,source,age,allow,turn=map(int,match[1].split())
        require(i==len(samples)+1 and cpu==0 and release<=start<=finish,"bad HMB record")
        if samples:
            require(release-samples[-1]["release_ns"]==20_000_000,"non-periodic guest release")
        samples.append(dict(job=i,release_ns=release,start_ns=start,finish_ns=finish,guest_cpu=cpu,
                            camera_running=bool(running),vision_source=source,vision_age_ms=age,
                            kernel_allowed=allow,turn_mrad=turn,decision=match[2]))
    require(len(samples)==120,"bad HMB sample count")
    expired=[row for row in samples if row["camera_running"] and
             row["vision_source"]==evidence["seed"]["vision_source"] and row["vision_age_ms"]>MAX_AGE_MS]
    require(expired,"no expired vision samples")
    if mode=="gated":
        require(all(r["kernel_allowed"]==0 and r["turn_mrad"]==0 and r["decision"]=="vision_stale"
                    for r in expired),"at least one stale command escaped")
    else:
        require(all(r["turn_mrad"]!=0 and r["decision"]=="vision_turn" for r in expired),
                "baseline failed to produce stale command fixture")
    stages=[tuple(map(int, m.split())) for m in re.findall(r"^HMB_STAGE ([-0-9 ]+)$", raw, re.M)]
    require(len(stages)==len(samples),"missing stage timestamps")
    for row, (i, cs, ce, snap, called, gate, before, after) in zip(samples, stages, strict=True):
        require(i==row["job"] and row["start_ns"]<=cs<=ce<=row["finish_ns"],"invalid stage order")
        require(snap+gate<=row["finish_ns"]-ce,"invalid decision split")
        row.update(compute_start_ns=cs,compute_end_ns=ce,snapshot_ns=snap,ioctl_called=bool(called),
                   ioctl_ns=gate,ioctl_before_check_ns=before,ioctl_after_check_ns=after)
    accounts=[tuple(map(int, m.split())) for m in re.findall(r"^HMB_ACCOUNT ([-0-9 ]+)$", raw, re.M)]
    require(len(accounts)==len(samples),"missing CPU accounting")
    for row, (i, cpu, cached) in zip(samples,accounts,strict=True):
        require(i==row["job"] and cpu>=8_000_000,"changed HMB load")
        row.update(cpu_work_ns=cpu,cached_denial=bool(cached))
    if evidence["gate"]=="cache":
        require(any(r["cached_denial"] for r in expired),"kernel denial cache not used")
        first_cached=next(r for r in expired if r["cached_denial"])
        require(any(r["ioctl_called"] and r["kernel_allowed"]==0 and
                    r["vision_source"]==first_cached["vision_source"] and r["job"]<first_cached["job"]
                    for r in samples), "no original kernel denial before cached repeats")
        require(all(not r["ioctl_called"] for r in expired if r["cached_denial"]),
                "redundant ioctl on cached denial")
    evidence["samples"]=samples

def run(scene,label,block,output):
    policy,gate=CONFIG[label]
    mode,timer,host="gated","absolute",HOST
    folder=output/f"{block}-{label}"
    folder.mkdir()
    evidence=dict(mode=label,block=block,policy=policy,gate=gate,timer=timer,status="failed",connections=[],exchanges=[])
    _,reference=scene.pose()
    try:
        with listener(PORT) as control, listener(IMAGE_PORT) as images, tempfile.TemporaryDirectory(prefix="hmb-loop-") as tmp:
            log=folder/"guest.log"
            with log.open("wb") as writer:
                guest,cpu,masks,host_policies=boot(writer,Path(tmp)/"qmp.sock",host,mode,timer,policy,gate)
                evidence.update(host_masks=masks,host_policies=host_policies)
                try:
                    bridge=Bridge(control,(out/"tuned-sha.txt").read_text().strip(),evidence,guest)
                    with bridge.accept(18) as conn, ThreadPoolExecutor(max_workers=1) as pool:
                        before=cpu.counters()
                        exercise(mode,scene,bridge,conn,images,pool,evidence)
                        after=cpu.counters()
                        evidence["host_schedstat"]=[{k:b[k]-a[k] for k in a}
                                                     for a,b in zip(before,after,strict=True)]
                        reply=bridge.exchange(conn,bridge.next("finish",ZERO))
                        require(reply["status"]=="finished","bridge did not finish")
                        limit=time.monotonic()+8
                        while time.monotonic()<limit and b"HMB_DONE" not in log.read_bytes():
                            time.sleep(.08)
                    parse_output(log,policy,mode,evidence)
                    evidence["status"]="passed"
                finally:
                    terminate_guest(guest)
    except Exception as error:
        evidence["error"]=str(error)
        print(f"{block} {label}: failed: {error}",flush=True)
    finally:
        try:
            if evidence["status"]=="passed":
                scene.hold()
            else:
                restore_pose(scene,"hmb-cleanup-"+str(time.monotonic_ns()),reference)
        finally:
            (folder/"evidence.json").write_text(json.dumps(evidence,indent=2)+"\n")
    if evidence["status"]=="passed":
        rows=evidence["samples"]
        late=sum(r["finish_ns"]-r["release_ns"]>10_000_000 for r in rows)
        print(f"{block} {label}: {late}/{len(rows)} late, "
              f"stall turn {evidence['stall_physics']['actual_mrad']} mrad, "
              f"fresh turn {evidence['recovery_physics']['actual_mrad']} mrad",flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--blocks",type=int,choices=(1,2,3,4),default=4)
    parser.add_argument("--smoke",action="store_true")
    args=parser.parse_args()
    data["artifacts"]["system_rootfs"]["path"]=str(out/"rootfs.img")
    output=out/("tuned-smoke" if args.smoke else "tuned")
    output.mkdir()
    for attempt in range(15):
        try:
            scene=SemanticScene("http://127.0.0.1:3000/api/v1",Path.home()/".local/share/semantic/configs/secrets.json")
            break
        except RuntimeError as error:
            if "select the running local R1 Pro" not in str(error) or attempt==14:
                raise
            time.sleep(2)
    orders=[("fair-raw","fifo-cache","fair-cache","fifo-raw"),
            ("fifo-raw","fair-cache","fifo-cache","fair-raw"),
            ("fair-cache","fair-raw","fifo-raw","fifo-cache"),
            ("fifo-cache","fifo-raw","fair-raw","fair-cache")]
    for block,order in enumerate([("fifo-cache",)] if args.smoke else orders[:args.blocks],1):
        for label in order:
            run(scene,label,block,output)
