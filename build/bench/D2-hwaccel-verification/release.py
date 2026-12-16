"""Release the current scene of the private benchmark project, including a verified benchmark replacement after an interrupt."""
import argparse,json,os,re,sys,subprocess,time,datetime
from pathlib import Path
sys.path.insert(0,"scripts/bench")
import common
p=argparse.ArgumentParser();p.add_argument("guest",type=Path);p.add_argument("--fault-only",action="store_true");a=p.parse_args()
g=a.guest.resolve();cfg=json.loads((g/"continue-run.json").read_text());out=Path("build/bench")/cfg["stage"]/"exp_a"
boot=json.loads((out/"boot-evidence.json").read_text());pid=boot["guest_pid"]
assert int((g/"run/pid").read_text())==pid and os.fsencode(g/"run/qmp.sock") in (Path("/proc")/str(pid)/"cmdline").read_bytes()
c=common.SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:"+str(cfg.get("physics_port",8036)),"admin",(g/"admin-password").read_text().strip(),target="starry",timeout=25)
if g.name=="eos-kw-opt1-3-r4":
    check=Path("build/bench/D2-opt1-3s-guest-load-check/result.json")
    rerun=Path("build/bench/D2-opt1-3s-guest-load-check-r2")
    if check.is_file() and json.loads(check.read_text()).get("error") and not rerun.exists():
        print("Verifying guest interference with continuous serial draining",flush=True)
        subprocess.run([sys.executable,"-Bu",str(Path(__file__).with_name("with_load.py")),"--guest",str(g),"--out",str(rerun),"--",sys.executable,"-c","import time;time.sleep(8)"])
if not a.fault_only and (g/"queued-reconciliation-pair.json").is_file():
    from queued_reconciliation import complete
    complete(g, cfg, pid)
cohort = {"eos-kw-fair-3-r2":"fair", "eos-kw-opt1-3-r1":"opt1"}.get(g.name)
if cohort and not a.fault_only and (Path("build/bench")/f"D2-{cohort}-formal-pairs-idle/result.json").exists():
    # Read completed plan records after the physical experiments, while this guest is still available.
    plan_trials = sorted(Path("build/bench").glob(f"D2-{cohort}-formal-pairs-*/pair-*/round-*/result.json"))
    expected = [f for f in plan_trials if json.loads(f.read_text())["s3_live_ai"].get("conversation_id")]
    for attempt in range(3):
        read_plans=subprocess.run([sys.executable,"-Bu",str(Path(__file__).with_name("first_plan.py")),cohort,"--guest",str(g)])
        missing=[str(f) for f in expected if not f.with_name("first-plan-validity.json").is_file()]
        if not missing:
            break
        time.sleep(2)
    (out/"plan-audit-coverage.json").write_text(json.dumps(dict(submitted=len(expected),archived=len(expected)-len(missing),
                                                           missing=missing,attempts=attempt+1),indent=2))
    if missing:
        print("Plan event history unavailable in",len(missing),"submitted trials; see plan-audit-coverage.json",flush=True)
    subprocess.run([sys.executable,str(Path(__file__).with_name("formal_report.py"))],check=False)
c.login();pr=c.resolve_project();evidence=json.loads((out/("fault-ready.json" if a.fault_only else "workflow-terminal.json")).read_text())
assert pid==evidence["pid"]
valid_projects={evidence["project_id"]};retired=set()
recovery_file=g/"owned-recoveries.jsonl"
if recovery_file.is_file():
    for line in recovery_file.read_text().splitlines():
        row=json.loads(line);assert row["guest_pid"]==pid and row["original_project"] in valid_projects
        if row["activation_succeeded"]:valid_projects.add(row["new_project"])
        if row.get("retired_scene") and row.get("layout")=="layout_smoke":retired.add(row["retired_scene"])
assert pr in valid_projects
base="/api/v1/projects/"+pr
active=c.runtime("GET","/api/v1/runtime").get("active_instance_id")
d=c.get_device() if active else {"status":"idle"}
assert d["status"] in {"ready","idle","interrupted"}
last_id=d.get("current_execution_id")
if last_id:
    # The device snapshot can retain a stopped execution in an idle robot.
    fin=c.get_robot_execution(last_id)["execution"]
    assert fin["id"]==last_id and fin["status"] in {"completed","interrupted","stopped","failed","canceled","cancelled"}
    assert fin.get("project_id",pr)==pr and fin.get("robot_id",c.robot_id)==c.robot_id
instance=(c.api("GET",base+"/simulation/snapshot").get("simulation") or {}).get("instance") or {}
c.api("DELETE","/api/v1/settings/keys/deepseek",expected=(200,204,404))
receipt=dict(guest_pid=pid,project=pr,original_scene=evidence["scene_id"],retired_scene=active,request_id=instance.get("request_id"))
if active:
    assert active==instance.get("instance_id")
    assert active==evidence["scene_id"] or (instance.get("layout")=="layout_smoke" and re.fullmatch(r"bench-\d+",str(instance.get("request_id"))))
    (out/"final-scene-intent.json").write_text(json.dumps(receipt,indent=2))
    c.api("POST",base+f"/simulation/instances/{active}/stop",{},timeout=90)
else:
    assert retired, "no owned recovery record for an already-retired scene"
    receipt["previously_retired"]=sorted(retired)
for _ in range(90):
    rr=c.runtime("GET","/api/v1/runtime")
    if not rr.get("active_instance_id") and rr["state"] in {"idle","ready"}:break
    assert rr.get("active_instance_id")==active
    time.sleep(2)
else:raise RuntimeError("scene stop incomplete")
shutdown_env=dict(os.environ, EMBODIED_GUEST_DIR=str(g))
stop = subprocess.run(["bash","scripts/democtl.sh","stop"], env=shutdown_env)
if stop.returncode:
    # A busy or continued guest shell can prevent a clean poweroff. Only a
    # disposable benchmark snapshot with verified scene release may fall back.
    argv=(Path("/proc")/str(pid)/"cmdline").read_bytes().split(b"\0")
    assert (g/"run/session").read_text().split()[0]=="test"
    assert int((g/"run/pid").read_text())==pid and any(os.fsencode(g/"run/qmp.sock") in arg for arg in argv)
    assert any(b"snapshot=on" in arg and os.fsencode(g/"seed.img") in arg for arg in argv)
    idle=c.runtime("GET","/api/v1/runtime")
    assert idle["state"] in {"ready","idle"} and not idle.get("active_instance_id")
    subprocess.run(["bash","scripts/democtl.sh","stop","--force"],env=shutdown_env,check=True)
    receipt["shutdown_fallback"]="owned disposable snapshot after graceful timeout"

for _ in range(30):
    if not(Path("/proc")/str(pid)).exists():break
    time.sleep(1)
else:raise RuntimeError("guest still present")
receipt.update(scene_released=True,guest_released=True,ended=datetime.datetime.now().astimezone().isoformat())
(out/"scene-release.json").write_text(json.dumps(receipt,indent=2))
print("Released verified private project",pr,flush=True)
