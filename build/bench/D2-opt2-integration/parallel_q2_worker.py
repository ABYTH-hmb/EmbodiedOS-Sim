"""Generate the design's bounded background load inside the platform operating system."""
import json
import uuid
import multiprocessing
import sys
import threading
import time
import urllib.request
import urllib.parse
import subprocess
from pathlib import Path

import common
from exp_a_latency import default_ability_cases

def main():
    gate,studio,runtime,password_file,target=sys.argv[1:6]
    client=common.SemanticClient(studio,runtime,"admin",Path(password_file).read_text().strip(),target=target,timeout=15)
    client.login()
    project=client.resolve_project()
    endpoint=client.get_af_endpoint()
    assert endpoint.startswith("http://127.0.0.1:"), endpoint
    # Capture selected identity once, while the robot is idle.
    selected=client.get_ability_map()
    client.get_af_endpoint=lambda: endpoint
    client.get_ability_map=lambda: selected
    stop=threading.Event()
    stats={"plan_ok":0,"plan_error":0,"glb_ok":0,"glb_bytes":0,"glb_stream_bytes":0,"glb_error":0,"snapshots":0,"snapshot_error":0}
    route=default_ability_cases()[1]
    def planning():
        while not stop.is_set():
            try:
                reply=client.run_ability_direct(route["role"],route["task_name"],dict(route["input"],invocation_id="d-bg-"+uuid.uuid4().hex),timeout=12)
                out=reply.get("payload") or {}
                execution=out.get("execution",out)
                if execution.get("status")!="succeeded":
                    stats["plan_business_errors"]=stats.get("plan_business_errors",0)+1
                stats["plan_ok" if reply["status"] in {"succeeded","completed"} else "plan_error"]+=1
            except Exception as e:
                stats["plan_error"]+=1; stats["last_plan_error"]=type(e).__name__
            stop.wait(.5)
    latest={"scene":None}
    def poll_snapshots():
        while not stop.is_set():
            try:
                snap=client.api("GET",f"/api/v1/projects/{project}/simulation/snapshot")
                client.api("GET","/api/v1/devices/snapshot")
                latest["scene"]=snap["simulation"]["instance"]["instance_id"]
                stats["snapshots"]+=1
            except Exception as e:
                stats["snapshot_error"]+=1;stats["last_snapshot_error"]=type(e).__name__
            stop.wait(1.0)
    def download():
        while not stop.is_set():
            instance=latest["scene"]
            if not instance:
                stop.wait(.2);continue
            try:
                request=urllib.request.Request(f"{studio}/api/v1/projects/{project}/simulation/instances/{instance}/viewer-scene/content",
                                    headers={"Authorization":"Bearer "+client.token})
                with client._opener.open(request,timeout=30) as response:
                    head=response.read(4)
                    if head!=b"glTF":raise ValueError("not glTF")
                    length=4
                    while True:
                        block=response.read(65536)
                        if not block:break
                        length+=len(block);stats["glb_stream_bytes"]+=len(block)
                stats["glb_ok"]+=1;stats["glb_bytes"]+=length
            except Exception as e:
                stats["glb_error"]+=1;stats["last_glb_error"]=type(e).__name__+" "+str(e)[:120]
            stop.wait(1.0)
    load=common.InterferenceManager(cpu_workers=4,mem_burst_mb=128,studio_pollers=0)
    load.start()
    threads=[threading.Thread(target=f,daemon=True) for f in [planning,poll_snapshots,download]]
    for t in threads:t.start()
    net=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def record_workers():
        workers=load._procs
        stats["alive_cpu_workers"]=sum(proc.is_alive() for proc in workers[:4])
        stats["alive_memory_workers"]=sum(proc.is_alive() for proc in workers[4:5])
        ticks=[]
        for proc in workers[:4]:
            try:
                tail=Path(f"/proc/{proc.pid}/stat").read_text().rsplit(")",1)[1].split()
                ticks.append(int(tail[11])+int(tail[12]))
            except (OSError,IndexError,ValueError):pass
        if len(ticks)==4:stats["cpu_worker_ticks"]=sum(ticks)
        try:
            stat=Path(f"/proc/{workers[4].pid}/status").read_text().splitlines()
            rss=next(line for line in stat if line.startswith("VmRSS:"))
            stats["memory_worker_rss_kib"]=int(rss.split()[1])
        except (OSError,IndexError,StopIteration,ValueError):pass
    failures=0
    try:
        while failures<4:
            try:
                record_workers()
                if target=="starry":
                    # Match the tested BusyBox transport used to obtain this archive.
                    url=gate+"?"+urllib.parse.urlencode({"stats":json.dumps(stats)})
                    response=subprocess.run(["wget","-q","-O","-",url],capture_output=True,timeout=8)
                    if response.returncode:raise OSError("guest heartbeat download failed")
                    active=response.stdout
                else:
                    req=urllib.request.Request(gate,data=json.dumps(stats).encode(),method="POST")
                    with net.open(req,timeout=6) as res:active=res.read(8)
                failures=0
                if active!=b"go":break
            except (OSError,subprocess.TimeoutExpired):failures+=1
            time.sleep(2)
    finally:
        stop.set();load.stop()
        for t in threads:t.join(35)
    print("D2_LOAD_ENDED",json.dumps(stats),flush=True)

if __name__=="__main__":main()
