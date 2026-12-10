"""Repeat the original simulated in-flight stop, retaining host-monotonic command and motion times."""
from pathlib import Path
import argparse,json,sys,time,math
sys.path.insert(0,"scripts/bench")
import common
from exp_f_safety_fault import run_f1_safe_stop
p=argparse.ArgumentParser();p.add_argument("out",type=Path);p.add_argument("--guest",type=Path);p.add_argument("--linux",type=Path);p.add_argument("--rounds",type=int,default=10)
a=p.parse_args();assert bool(a.guest)!=bool(a.linux);a.out.mkdir(parents=True,exist_ok=False)
if a.guest:
    cfg=json.loads((a.guest/"continue-run.json").read_text());url="http://127.0.0.1:"+str(cfg["port"]);runtime="http://127.0.0.1:8036";password=a.guest/"admin-password";target="starry"
else:url="http://127.0.0.1:19300";runtime="http://127.0.0.1:19336";password=a.linux/"admin-password";target="linux"
client=common.SemanticClient(url,runtime,"admin",password.read_text().strip(),target=target,timeout=90,exec_timeout=300,ready_timeout=650)
client.ensure_ready()
original_stop=client.stop_robot_execution;original_sampler=common.TrajectorySampler
rows=[]
for i in range(1,a.rounds+1):
    clock={};traj=a.out/f"motion-{i:02}.jsonl"
    class Sampler(original_sampler):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,out_jsonl=traj,**kwargs)
    common.TrajectorySampler=Sampler
    def stop(exec_id):
        clock["request_ns"]=time.monotonic_ns()
        try:return original_stop(exec_id)
        finally:clock["reply_ns"]=time.monotonic_ns()
    client.stop_robot_execution=stop
    try:
        r=run_f1_safe_stop(client,f"stop-calibration-{i}-{int(time.time()*1000)}")
    except common.SemanticError as err:
        r={"status":"measurement_error","error":str(err)}
        rows.append(dict(r,round=i,clock=clock,design_pass=False))
        (a.out/"result.json").write_text(json.dumps({"planned_rounds":a.rounds,"rounds":rows},indent=2))
        print("measurement_error",i,r["error"],flush=True)
        break
    r.update(round=i,clock=clock)
    if r.get("execution_id"):
        ev=client.get_robot_execution(r["execution_id"])["events"]
        r["stop_outcomes"]=[e["payload"] for e in ev if e["type"]=="stop.outcome"]
    outcomes=r.get("stop_outcomes",[])
    r["hold_confirmed"]=bool(outcomes and outcomes[-1].get("safe") is True and outcomes[-1].get("physical_state")=="hold")
    r["design_pass"]=bool(r.get("motion_started_before_stop") and r.get("safe_stopped") and r["hold_confirmed"] and r.get("stopping_distance_mm",float("inf"))<5)
    rows.append(r)
    (a.out/"result.json").write_text(json.dumps({"planned_rounds":a.rounds,"rounds":rows},indent=2))
    print(i,r.get("stopping_distance_mm"),r["design_pass"],flush=True)
