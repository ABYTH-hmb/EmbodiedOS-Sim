"""Measure the three official S1 abilities omitted from the original four-case timing sweep."""
import argparse
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path.cwd() / "scripts/bench"))
import common
from exp_a_latency import default_ability_cases

def observations(obj):
    if isinstance(obj, dict):
        if isinstance(obj.get("pose"), dict) and obj.get("object_ref")=="tote-large-smoke" and obj.get("extent_m"):
            yield obj
        for value in obj.values():
            yield from observations(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from observations(value)

def measure(client, dest, load, iters):
    client.reset_scene()
    step = common.fixed_skill_steps(client.skill_versions)[0]
    code, body = client.start_skill_execution(step["skill_name"], step["skill_version"], step["input"], f"s1-stage-{time.time_ns()}")
    eid = common.extract_execution_id(body)
    assert code in {200,201,202} and eid, body
    terminal = client.wait_robot_execution(eid, timeout=client.exec_timeout)["execution"]
    assert terminal["status"]=="completed", terminal.get("error_message")
    locate = default_ability_cases()[-1]
    grippers={"tools":[{"tool_ref":"component://tool/"+side,"target_position_m":0.03,"maximum_force_n":60.0,"hold":False} for side in ["left","right"]]}
    rows = []
    def submit(role, task, args):
        return client.run_ability_debug(role,task,args,timeout=client.ability_timeout)
    for i in range(1, iters+1):
        for role, task, payload in [("manipulator_motion","MoveToPosture",{"posture":"travel"}),
                ("end_effector","SetOpening",grippers),("grasp_planning","GenerateCandidates",{})]:
            row={"load":load,"round":i,"task":task,"navigation_execution":eid}
            try:
                if task=="GenerateCandidates":
                    loc=submit(locate["role"],locate["task_name"],locate["input"])
                    assert loc["status"] in {"succeeded","completed"}, loc["status"]
                    row["locate_debug_id"]=loc["debug_id"]
                    found=next(observations(loc["debug"]),None)
                    if found is None:
                        raise ValueError("LocateObject result did not include a live object pose and extent; keys "+str(list(loc["debug"])))
                    pose=found["pose"]
                    payload={"object_ref":found["object_ref"],"target_pose":pose,"object_extent_m":found["extent_m"],
                             "target_revision":pose["revision"],"preferred_strategy":"auto","maximum_candidates":4}
                row["input"]=payload
                result=submit(role,task,payload)
                row.update(status=result["status"],debug_id=result["debug_id"],elapsed_s=result["elapsed_s"],terminal=result["debug"].get("result"),
                           error=result["debug"].get("error"))
            except Exception as exc:
                row.update(status="error",error=str(exc)[:1600])
            rows.append(row)
            with (dest/"trials.jsonl").open("a") as receipt:
                receipt.write(json.dumps(row,ensure_ascii=False)+"\n")
            print(load,i,task,row["status"],row.get("elapsed_s"),flush=True)
            if i==1 and row["status"] not in {"completed","succeeded"}:
                print("First trial needs diagnosis",row.get("error"),flush=True)
                return rows
    return rows

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path);p.add_argument("--guest",type=Path);p.add_argument("--linux",type=Path)
    p.add_argument("--iters",type=int,default=30);p.add_argument("--load", choices=["both","idle","s4"],default="both")
    a=p.parse_args()
    assert bool(a.guest)!=bool(a.linux)
    a.out.mkdir(parents=True,exist_ok=False)
    if a.guest:
        cfg=json.loads((a.guest/"continue-run.json").read_text())
        url="http://127.0.0.1:"+str(cfg["port"]);rt="http://127.0.0.1:8036";target="starry";root=a.guest
    else:
        url="http://127.0.0.1:19300";rt="http://127.0.0.1:19336";target="linux";root=a.linux
    client=common.SemanticClient(url,rt,"admin",(root/"admin-password").read_text().strip(),target=target,timeout=40,exec_timeout=600,ability_timeout=180,ready_timeout=650)
    client.ensure_ready()
    by_load={}
    for condition in (["idle","s4"] if a.load=="both" else [a.load]):
        bg=None
        if condition=="s4":
            bg=common.InterferenceManager(4,256,2,url,client.token,client.resolve_project())
            bg.start()
        try: by_load[condition]=measure(client,a.out,condition,a.iters)
        finally:
            if bg: bg.stop()
        (a.out/"result.json").write_text(json.dumps({"rounds_planned":a.iters,"loads":by_load},indent=2,ensure_ascii=False))
