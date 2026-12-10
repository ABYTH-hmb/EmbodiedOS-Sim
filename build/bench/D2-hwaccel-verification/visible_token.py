"""Measure first visible assistant text at the server from the same conversation and run."""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0, "scripts/bench")
import common

def moment(stamp):
    normalized=re.sub(r"\.(\d+)",lambda m:"."+m.group(1)[:6].ljust(6,"0"),stamp)
    return datetime.fromisoformat(normalized.replace("Z", "+00:00"))

def measure(client, result):
    sample=json.loads(result.read_text())["s3_live_ai"]
    session=sample["conversation_id"]
    messages=client.api("GET", f"/api/v1/chat/sessions/{session}/messages?page_size=100")["messages"]
    submitted=min((r for r in messages if r.get("role")=="user"),key=lambda r:moment(r["created_at"]))
    replies=[r for r in messages if r.get("role")=="assistant" and r.get("run_id") and r.get("model")==sample["model"]]
    if not replies:return {"status":"no_model_message","session":session}
    first=min(replies,key=lambda r:moment(r["created_at"]))
    run=first["run_id"];after=0
    while True:
        page=client.api("GET", f"/api/v1/runs/{run}/events?after_sequence={after}&limit=100")
        for event in page["events"]:
            if event.get("session_id")==session and event["type"]=="message.delta" and (event.get("payload") or {}).get("text"):
                elapsed=(moment(event["ts"])-moment(submitted["created_at"])).total_seconds()
                assert elapsed>=0
                return dict(status="measured",conversation_id=session,run_id=run,model=first["model"],
                            message_created=submitted["created_at"],first_visible_delta=event["ts"],event_sequence=event["sequence"],
                            server_visible_text_latency_s=elapsed)
        if not page.get("has_more"):return {"status":"no_visible_delta","session":session,"run_id":run}
        nxt=page["next_sequence"];assert nxt>after;after=nxt

def save(client, result):
    target=result.with_name("visible-text-time.json")
    if target.is_file():return
    try:row=measure(client,result)
    except (common.SemanticError,KeyError,ValueError) as error:row=dict(status="unavailable",error=str(error)[:300])
    target.write_text(json.dumps(row,indent=2))
    print(result.parent.name,row.get("status"),row.get("server_visible_text_latency_s"),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("paths",type=Path,nargs="+");a.add_argument("--linux",type=Path);a.add_argument("--guest", type=Path);args=a.parse_args()
    assert bool(args.linux)!=bool(args.guest)
    root=args.linux or args.guest;port=19300 if args.linux else json.loads((root/"continue-run.json").read_text())["port"]
    c=common.SemanticClient(f"http://127.0.0.1:{port}","http://127.0.0.1:"+("19336" if args.linux else "8036"),"admin",(root/"admin-password").read_text().strip(),target="linux" if args.linux else "starry")
    c.login()
    for path in args.paths:save(c,path)
