"""Save physical skill failures and service timestamps while an owned snapshot is live."""
import json
from pathlib import Path
import sys
sys.path.insert(0,"scripts/bench")
import common

def collect(c,wf,destination):
    pr=c.resolve_project();view=c.api("GET",f"/api/v1/projects/{pr}/workflows/{wf}/view")["workflow_view"]
    rows=[]
    for st in view["subtasks"]:
        eid=st.get("execution_ref") or st.get("execution_id")
        if not eid:continue
        reply=c.get_robot_execution(eid);ex=reply["execution"]
        rows.append(dict(skill=st.get("skill_name"),execution_id=eid,status=ex["status"],created_at=ex.get("created_at"),updated_at=ex.get("updated_at"),errors=[
            {"time":e.get("created_at"),"event":e["type"],"stage":p.get("stage"),"ability_task":p.get("ability_task"),
             "code":(p.get("error") or {}).get("code"),"message":(p.get("error") or {}).get("message"),
             "reasons":(p.get("result") or {}).get("reasons") if isinstance(p.get("result"),dict) else None}
            for e in reply["events"] for p in [e.get("payload") or {}] if isinstance(p.get("error"),dict)]))
    destination.write_text(json.dumps(dict(project=pr,workflow=wf,status=view["workflow"]["status"],executions=rows),ensure_ascii=False,indent=2))
    return rows
if __name__=="__main__":
    d=Path(sys.argv[1]);port=sys.argv[2];pw=Path("/tmp/eos-stock014-board/admin-password").read_text().strip()
    c=common.SemanticClient("http://127.0.0.1:"+port,"http://127.0.0.1:8036","admin",pw,target="linux");c.login()
    pr=c.resolve_project()
    result=d/"exp_a/result.json"
    if result.exists():wf=json.loads(result.read_text())["s3_live_ai"]["workflow_id"]
    else:wf=c.api("GET",f"/api/v1/projects/{pr}/workflows")["workflows"][0]["id"]
    rows=collect(c,wf,d/"executions.json");print([(row["skill"],row["status"],[e["code"] for e in row["errors"]]) for row in rows])
