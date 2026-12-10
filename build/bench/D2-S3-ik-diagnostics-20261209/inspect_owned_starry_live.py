import argparse
import datetime
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, "scripts/bench")
from common import SemanticClient

parser = argparse.ArgumentParser(description="Inspect workflow and robot for an owned StarryOS S3 trial")
parser.add_argument("guest", type=Path)
parser.add_argument("run_dir", type=Path)
parser.add_argument("--preheat-log", type=Path)
parser.add_argument("--save", type=Path)
parser.add_argument("--journals", action="store_true")
args = parser.parse_args()
guest = args.guest.resolve()
cfg = json.loads((guest / "continue-run.json").read_text())
boot = json.loads((args.run_dir / "boot-evidence.json").read_text())
qemu = int((guest / "run/pid").read_text())
assert qemu == boot["guest_pid"] and cfg["port"] == boot["port"]
assert str(guest / "run/qmp.sock").encode() in (Path("/proc") / str(qemu) / "cmdline").read_bytes()
log = (args.run_dir / "runner.log").read_text()
scene_log = args.preheat_log.read_text() if args.preheat_log else log
scene_ids = re.findall(r"PREHEAT_OK instance_id=([-a-f0-9]+)", scene_log)
assert len(scene_ids) == 1
proposal_ids = re.findall(r"proposal ([-a-z0-9]+) ready in", log)
assert len(proposal_ids) <= 1
c = SemanticClient(f"http://127.0.0.1:{cfg['port']}", "http://127.0.0.1:8036",
                   "admin", (guest / "admin-password").read_text().strip(), timeout=25, target="starry")
c.login()
scene = c.runtime("GET", "/api/v1/runtime")["active_instance_id"]
assert scene == scene_ids[0]
project = c.resolve_project()
d = c.get_device()
robot = {key: d.get(key) for key in ("robot_id", "robot_model", "status", "current_execution_id")}
audit = {"time": datetime.datetime.now().astimezone().isoformat(), "pid": qemu, "scene_id": scene,
         "robot": robot, "project_id": project}
if proposal_ids:
    proposal_id = proposal_ids[0]
    prefix = f"/api/v1/projects/{project}"
    proposal = c.api("GET", f"{prefix}/plan-proposals/{proposal_id}")["plan_proposal"]
    scope_id = proposal.get("workflow_id") or proposal.get("approved_workflow_id")
    audit["proposal"] = {k: proposal.get(k) for k in ("id", "status", "workflow_id", "approved_workflow_id")}
    if not scope_id and proposal.get("status") == "approved":
        workflows = c.api("GET", f"{prefix}/workflows?include_ended=true").get("workflows") or []
        matches = [w for w in workflows if w.get("conversation_id") == proposal.get("conversation_id")]
        assert len(matches) <= 1
        if matches:
            scope_id = matches[0]["id"]
    if scope_id:
        view = c.api("GET", f"{prefix}/workflows/{scope_id}/view")["workflow_view"]
        wf = view["workflow"]
        assert (wf["id"] == scope_id and wf["project_id"] == project
                and wf["conversation_id"] == proposal["conversation_id"])
        audit["workflow"] = {k: wf.get(k) for k in ("id", "status", "revision", "approved_scope")}
        audit["tasks"] = [{k: t.get(k) for k in ("id", "status", "reason", "required_capabilities", "resource_requirements")}
                          for t in view.get("tasks") or []]
        audit["subtasks"] = []
        for state in view.get("subtasks") or []:
            spec = state.get("spec") or {}
            row = {k: state.get(k) for k in ("id", "status", "reason", "execution_ref")}
            row["skill_name"] = spec.get("skill_name")
            audit["subtasks"].append(row)
            if args.journals and row["execution_ref"] and row["skill_name"] in ("grasp-object", "place-object"):
                journal = c.get_robot_execution(row["execution_ref"])
                row["execution_status"] = journal["execution"].get("status")
                row["journal"] = []
                for event in journal["events"]:
                    data = event.get("data") or event.get("payload") or {}
                    if not isinstance(data, dict):
                        data = {}
                    err = data.get("error") or {}
                    result = data.get("result") or {}
                    if not isinstance(result, dict):
                        result = {}
                    msg = str(data.get("message") or (err.get("message") if isinstance(err, dict) else err) or "")
                    action = data.get("action_type") or data.get("action_key")
                    entry = {"seq": event.get("sequence"), "kind": event.get("type"),
                             "time": event.get("created_at"), "occurred_at": data.get("occurred_at"),
                             "stage": data.get("stage"), "action": action, "status": data.get("status"),
                             "code": err.get("code") if isinstance(err, dict) else data.get("code"),
                             "message": msg[:300] if "sk-" not in msg else "[REDACTED]"}
                    for key in ("candidates", "rejected_candidates"):
                        if isinstance(result.get(key), list):
                            entry[key + "_count"] = len(result[key])
                    row["journal"].append(entry)
if args.save:
    with args.save.open("x", encoding="utf-8") as f:
        json.dump(audit, f, indent=2, ensure_ascii=False)
        f.write("\n")
print(json.dumps(audit, indent=2, ensure_ascii=True))
