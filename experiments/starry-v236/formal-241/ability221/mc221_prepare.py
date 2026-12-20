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
            resources=dict(vcpu=boot["guest_cpu"],mib=4096,acceleration="kvm",solver_wall_s=3),mechanisms=cfg["mechanisms"])
if out.name.startswith(("D2-qual-expiry-","D2-qual-carry-")):
    row=json.loads((Path(__file__).resolve().parent/"ce-validation/jobs"/(out.name+".json")).read_text())
    record.update(formal=False,scenario="S3",experiment="B",load="S4",strict_s4_requested=True,
                  input_condition=row["input_condition"],prompt_sha256=row["prompt_sha256"],pair=row["pair"],
                  commit_delay_ms=row["test_delay_ms"])
if out.name.startswith(("D2-formal-design-chain-s4-","D2-qual-design-chain-s4-")):
    active=Path(__file__).resolve().parent/"matched-s4-carry-v1-active.json"
    if out.name.startswith("D2-formal-") and active.is_file():
        from run_matched_s4_carry import check
        row,=[r for r in json.loads(active.read_text())["runs"] if r["directory"]==out.name]
        assert check(active.parent, row)
    else:
        row,=[r for r in json.loads((Path(__file__).resolve().parent/"design-s4-chain-order.json").read_text())["runs"] if r["directory"]==out.name]
    record.update(formal=row["formal"],scenario="S3",experiment="B",load="S4",strict_s4_requested=True,
                  input_condition=row["input_condition"],prompt_sha256=row["prompt_sha256"],pair=row["pair"])
if out.name.startswith(("D2-formal-design-single-idle-","D2-formal-design-chain-idle-")):
    row,=[r for r in json.loads((Path(__file__).resolve().parent/"design-native-idle-series-order.json").read_text())["runs"] if r["directory"]==out.name]
    record.update(formal=True,scenario="S3",experiment="B" if row["boxes"]==2 else "A",
                  input_condition=row["input_condition"],prompt_sha256=row["prompt_sha256"],pair=row["pair"])
if out.name.startswith("D2-formal-chain-idle-"):
    record.update(formal=cfg["chain_attempt"]==1,attempt=cfg["chain_attempt"],
                  approval_policy="live_scope_and_task_model_v2" if cfg.get("verify_robot_model") else "original")
if out.name.startswith(("D2-qual-hold-idle-","D2-formal-s2-fixed-","D2-qual-s4-fixed-","D2-formal-s4-fixed-","D2-diag-fixed-buffer-","D2-diag-fixed-batch-","D2-diag-fixed-cpu-","D2-diag-fixed-browser-")):
    record.pop("model")
    record.update(scenario="S2",experiment="A/B",formal=out.name.startswith("D2-formal-"),box_in_chain=None)
    if out.name.startswith(("D2-qual-s4-fixed-","D2-formal-s4-fixed-")):
        spec,=[s for s in json.loads((Path(__file__).resolve().parent/"s4-fixed-order.json").read_text())["runs"] if s["directory"]==out.name]
        record.update(load=spec["load"],formal=spec["formal"],strict_s4_requested=True)
    elif out.name.startswith("D2-diag-fixed-buffer-"):
        spec=json.loads((Path(__file__).resolve().parent/("buffer-control-retest-order.json" if out.name.endswith("-a2") else "buffer-control-order.json")).read_text())
        assert spec["directory"]==out.name
        record["load"]=spec["load"]
    elif out.name.startswith(("D2-diag-fixed-batch-","D2-diag-fixed-cpu-","D2-diag-fixed-browser-")):
        filename="cpu-control-order.json" if out.name.startswith("D2-diag-fixed-cpu-") else "batch-control-order.json"
        if out.name.startswith("D2-diag-fixed-browser-"): filename="browser-control-motion-order.json" if out.name.endswith("-a3") else "browser-control-retest-order.json" if out.name.endswith("-a2") else "browser-control-order.json"
        spec=json.loads((Path(__file__).resolve().parent/filename).read_text())
        assert spec["directory"]==out.name
        record["load"]=spec["load"]
if out.name.startswith(("D2-formal-s4-natural-","D2-qual-s4-natural-")):
    record.update(load="S4",scenario="S3",experiment="A",formal=out.name.startswith("D2-formal-"),strict_s4_requested=True)
if out.name.startswith(("D2-qual-s4-route-","D2-formal-s4-route-","D2-qual-s4-state-","D2-formal-s4-state-","D2-qual-s4-locate-","D2-formal-s4-locate-")):
    record.pop("model")
    ability="GetRobotState" if out.name.startswith(("D2-qual-s4-state-","D2-formal-s4-state-")) else "PlanRoute"
    if out.name.startswith(("D2-qual-s4-locate-","D2-formal-s4-locate-")):ability="LocateObject"
    record.update(load="S4",scenario="S1",ability=ability,experiment="A/S1",formal=out.name.startswith("D2-formal-"),box_in_chain=None)
if out.name.startswith(("D2-qual-vision-","D2-qual-navigation-","D2-qual-posture-","D2-qual-gripper-","D2-qual-arm-","D2-qual-p2a-")):
    record.pop("model")
    vision=out.name.startswith(("D2-qual-vision-","D2-qual-p2a-"))
    if out.name.startswith("D2-qual-posture-"):
        record["ability"]="MoveToPosture"
    record.update(formal=False, scenario="S1+S5" if vision else ("S1" if out.name.startswith("D2-qual-posture-") else "S2"),experiment="C" if vision else "E",
                  load="CPU+memory" if vision else "S4",box_in_chain=None)
    if out.name.startswith("D2-qual-arm-"):
        record.update(ability="MoveToPosture",scenario="S1",experiment="A/S1")
    if out.name.startswith("D2-qual-gripper-"):
        record.update(ability="SetOpening",scenario="S1",experiment="A/S1")
if out.name.startswith("D2-formal-s4-supplement-"):
    row=json.loads((Path(__file__).resolve().parent/"ce-validation/jobs"/(out.name+".json")).read_text())
    assert row["formal"] and row["design"]=="A/S1" and row["calls"]==30 and row["load"]=="S4"
    assert row["counted"]==["MoveToPosture","SetOpening","GenerateCandidates"]
    record.pop("model")
    record.update(formal=True,scenario="S1",experiment="A/S1",load="S4",strict_s4_requested=True,
                  ability=row["ability"],counted=row["counted"],protocol=row["protocol"],box_in_chain=None)
if out.name.startswith("D2-qual-mixed-"):
    row=json.loads((Path(__file__).resolve().parent/"ce-validation/jobs"/(out.name+".json")).read_text())
    assert row["design"]=="D" and not row["formal"]
    assert row["load"]==("idle" if row.get("control_only") else "S4")
    record.pop("model")
    record.update(scenario=row["scenario"],experiment="D",load=row["load"],box_in_chain=None,formal=False,
                  planned_mask=row["policy_mask"],planned_policy=row["policy"],warmup_load="idle")
if out.name.startswith("D2-qual-pilotdrop-"):
    row=json.loads((Path(__file__).resolve().parent/"ce-validation/jobs"/(out.name+".json")).read_text())
    record.update(formal=False,scenario="S5",experiment="F2",load="idle",input_condition=row["input_condition"],
                  prompt_sha256=row["prompt_sha256"],box_in_chain=1)
if out.name.startswith("D2-qual-loadedstop-"):
    record.pop("model")
    record.update(formal=False,scenario="S5",experiment="F1",load="idle",box_in_chain=None)
if "--s1-route" in sys.argv[2:]:
    assert out.name.startswith("D2-formal-s1-route-")
    record.pop("model")
    record.update(scenario="S1", ability="PlanRoute", box_in_chain=None)
work=Path(__file__).resolve().parent
worker=out.name.startswith('D2-formal-s1-workers-v221d-')
assert worker or out.name.startswith('D2-formal-s1-route-v221d-')
plan=json.loads((work/('serial-v221d-workers.json' if worker else 'serial-v221d-route.json')).read_text())
row,=[r for r in plan['blocks' if worker else 'runs'] if r['directory']==out.name]
assert row['group']=='Opt1+Opt2' and row['attempt']==1
if not worker:assert row['formal'] and '--s1-route'in sys.argv
state=json.loads((work/'postcompare/state.json').read_text())
assert state['current_trial']==state['ability221']['running']==out.name and state['ability221']['phase']=='running'
assert record['kernel']==state['core212a']['kernel'] and record['load']=='idle' and record['gate']=='kernel'
record.update(formal=True,scenario='S1',experiment='A/S1',registration=row['directory'])
with (out/"formal-start.json").open("x") as f:json.dump(record,f,indent=2)
