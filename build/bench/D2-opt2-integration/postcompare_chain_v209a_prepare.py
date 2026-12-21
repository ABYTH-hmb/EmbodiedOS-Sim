"""Record matched idle S3 conditions before submitting a formal single-box trial."""
import json
import os
from pathlib import Path
import secrets
import socket
import sys
import time
from urllib.request import ProxyHandler, build_opener
sys.path.insert(0,"scripts/bench")
from common import SemanticClient

guest=Path(sys.argv[1])
cfg=json.loads((guest/"continue-run.json").read_text())
out=Path("build/bench")/cfg["stage"]
boot=json.loads((out/"exp_a/boot-evidence.json").read_text())
assert boot["guest_cpu"]==2 and boot["guest_mib"]==4096 and boot["solver_wall_budget_s"]==3
assert boot["qemu_accel"]=="kvm" and boot["kernel_sha256"]==cfg["kernel_sha256"]
pid=int((guest/"run/pid").read_text())
channel=guest/"run/console.sock"
cmdline=(Path("/proc")/str(pid)/"cmdline").read_bytes()
assert os.fsencode(channel) in cmdline and b"snapshot=on" in cmdline
tag="VERIFY"+secrets.token_hex(5)
policy="/etc/embodied-platform/vision-gate.json"
command=(f"""printf '%s' '{{"mode":"kernel"}}' > {policy}.formal && mv {policy}.formal {policy} && """
         f"""test "$(cat {policy})" = '{{"mode":"kernel"}}' && echo {tag[:5]}'{tag[5:]}'""")
with socket.socket(socket.AF_UNIX) as sock:
    sock.settimeout(2);sock.connect(str(channel));sock.sendall(b"\x15"+command.encode()+b"\n")
    data=b"";deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        try: block=sock.recv(8192)
        except socket.timeout:continue
        if not block:break
        data+=block
        if tag.encode() in data.splitlines():break
    if tag.encode() not in data.splitlines():raise RuntimeError("Cannot verify the normal gate policy")

base="http://127.0.0.1:"+str(cfg["physics_port"])
c=SemanticClient("http://127.0.0.1:"+str(cfg["port"]),base,"admin",(guest/"admin-password").read_text().strip(),target="starry")
c.login()
native=c.get_embodied_status()["counters"]
assert native["mode"]==native["ablation"]==native["registered"]==native["accel_used_slots"]==0
scene=json.loads((out/"exp_a/fault-ready.json").read_text())["scene_id"]
net=build_opener(ProxyHandler({}))
with net.open(base+"/api/v1/scene-instances/"+scene,timeout=5) as response:
    d=json.load(response)
assert d["seed"]==7 and d["layout"]=="layout_smoke" and d["scene_key"]=="palletizing_depalletizing_tote_v1"
record=dict(scene=scene,seed=d["seed"],generation=d["generation"],layout=d["layout"],scene_key=d["scene_key"],
            start_mode=native["mode"],ablation=native["ablation"],box_in_chain=1,load="idle",
            gate="kernel",delay_ms=0,model="deepseek-flash",guest_pid=pid,kernel=cfg["kernel_sha256"],
            resources=dict(vcpu=2,mib=4096,acceleration="kvm",solver_wall_s=3),mechanisms=cfg["mechanisms"])
from postcompare_chain_v209a_check import bind
row,_=bind(Path(__file__).resolve().parent,out.name)
assert cfg['verify_robot_model'] and cfg['kernel_sha256']==row['kernel']
assert record['resources']==row['resources']
record.update(formal=row["formal"],scenario="S3",experiment="B",load="S4",strict_s4_requested=True,
                  input_condition=row["input_condition"],prompt_sha256=row["prompt_sha256"],pair=row["pair"])
with (out/"formal-start.json").open("x") as f:json.dump(record,f,indent=2)
