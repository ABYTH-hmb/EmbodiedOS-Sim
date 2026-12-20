"""Run a fresh design S3 prompt on a warm private instance and retain each trial separately."""
import argparse
from pathlib import Path
import json
import os
import subprocess
import sys
import time
p=argparse.ArgumentParser()
p.add_argument("--guest",type=Path)
p.add_argument("--linux",type=Path)
p.add_argument("--tag",required=True)
p.add_argument("--prompt",required=True)
p.add_argument("--rounds",type=int,default=1)
p.add_argument("--credential-file",type=Path,required=True)
p.add_argument("--verify-robot-model",action="store_true")
p.add_argument("--start-round",type=int,default=1)
p.add_argument("--prepared-generation",type=int)
args=p.parse_args()
assert bool(args.guest) != bool(args.linux)
root=Path("build/bench")/args.tag
if args.start_round>1:
    assert root.is_dir() and all((root/f"round-{i:02}/result.json").is_file() for i in range(1,args.start_round))
else:root.mkdir(exist_ok=False,parents=True,mode=0o700)
if args.guest:
    cfg=json.loads((args.guest/"continue-run.json").read_text())
    group="starry";studio="http://127.0.0.1:"+str(cfg["port"]);runtime="http://127.0.0.1:"+str(cfg.get("physics_port",8036));ps=args.guest/"admin-password"
else:
    group="linux";studio="http://127.0.0.1:19300";runtime="http://127.0.0.1:19336";ps=args.linux/"admin-password"
sys.path.insert(0,"scripts/bench")
import common
c=common.SemanticClient(studio,runtime,"admin",ps.read_text().strip(),target=group)
c.login()
key=args.credential_file.read_text().strip()
for i in range(args.start_round,args.start_round+args.rounds):
    prefix=root/f"round-{i:02}"
    prefix.mkdir(exist_ok=False)
    cmd=[sys.executable,"-Bu",'build/bench/D2-opt2-integration/postcompare/serial-v135/nl200/src/scripts/bench/exp_a_latency.py',"--target",group,
         "--stage-tag",args.tag,"--studio-url",studio,"--runtime-url",runtime,"--password-file",str(ps),
         "--out-dir",str(prefix),"--mode","live-ai","--save-s3-trajectory","--s3-prompt",args.prompt,
         "--llm-model","deepseek-flash","--llm-base-url","https://api.deepseek.com/v1"]
    if args.prepared_generation is not None:
        assert args.guest and args.rounds==1
        cmd.extend(["--prepared-generation",str(args.prepared_generation),"--load","s4"])
    if args.verify_robot_model:
        cmd.append("--verify-robot-model")
    with (prefix/"runner.log").open("x") as f, subprocess.Popen(cmd,env=dict(os.environ,DEEPSEEK_API_KEY=key),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace") as child:
        for line in child.stdout:
            f.write(line.replace(key,"[REDACTED]"));f.flush()
        rc=child.wait()
    if rc or not (prefix/"result.json").is_file():
        print("child failed",i,rc,flush=True)
        raise SystemExit(rc or 1)
    r=json.loads((prefix/"result.json").read_text())["s3_live_ai"];w=r.get("workflow_id")
    if root.name.startswith("pair-"):
        from pair_identity import identity
        platform=identity(args.guest,args.guest or args.linux)
        (prefix/"platform-at-terminal.json").write_text(json.dumps(platform,indent=2))
    from visible_token import save
    save(c,prefix/"result.json")
    from exp_a_latency import DEFAULT_S3_PROMPT
    if args.prompt == DEFAULT_S3_PROMPT:
        from plan_scope_evidence import save_terminal
        try:
            save_terminal(c,prefix/"result.json")
        except (common.SemanticError,KeyError,ValueError,OSError) as error:
            with (prefix/"plan-scope-unavailable.json").open("x") as file:
                json.dump(dict(status="unavailable",error_type=type(error).__name__),file)
    steps=[s["status"] for t in r.get("tasks",[]) for s in t.get("subtasks",[])]
    print(i,r["status"],steps,r.get("e2e_wct_s"),(r.get("physical") or {}).get("end_place_err_xy_mm"),flush=True)
    if w and r["status"]!="completed":
        view=c.api("GET",f"/api/v1/projects/{c.resolve_project()}/workflows/{w}/view")["workflow_view"]["workflow"]
        if view["status"] not in {"stopped","failed","completed","cancelled","interrupted"}:
            try:
                c.api("POST",f"/api/v1/projects/{c.resolve_project()}/workflows/{w}/stop",{"expected_revision":view["revision"]})
            except common.SemanticError as error:
                if "OPERATOR_CONFIRMATION_REQUIRED" not in str(error):raise
                from sim_recovery import isolate
                recovery=prefix/"scene-recovery.json"
                try:
                    isolate(c,w,recovery)
                except common.SemanticError as rejected:
                    if not args.linux or "PROJECT_HAS_ACTIVE_WORK" not in str(rejected) or not recovery.exists():
                        raise
                    from stock_boundary import schedule
                    schedule(args.linux,recovery)
                    print("Protected stock workflow preserved; next independent trial needs a fresh database",flush=True)
                    raise SystemExit(3)
                print("Preserved failed workflow and isolated its simulation project",i,flush=True)
                continue
            for _ in range(90):
                view=c.api("GET",f"/api/v1/projects/{c.resolve_project()}/workflows/{w}/view")["workflow_view"]["workflow"]
                if view["status"] in {"stopped","failed","completed","cancelled","interrupted"}:break
                time.sleep(2)
            else:raise RuntimeError("prior workflow still active")
    if r["status"]!="completed":
        print("Recorded unsuccessful trial after checking for an active workflow",i,flush=True)
