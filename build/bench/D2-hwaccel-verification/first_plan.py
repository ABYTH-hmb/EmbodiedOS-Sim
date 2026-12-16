"""Audit the first plan submitted by a single NL prompt using stored plan-call and acceptance events."""
import argparse
import json
import re
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0,"scripts/bench")
import common
from visible_token import moment

IDENTITIES = ("r1_pro_tote_gripper-1","tote-large-smoke","pallet-b-slot-r1-c1")
BENCH = Path("build/bench")


def structured_values(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for member in value:
            yield from structured_values(member)
    elif isinstance(value, dict):
        for member in value.values():
            yield from structured_values(member)


def parse(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return {}
    return value or {}


def first_plan(sample, n_user, events, actual_robot):
    calls = sorted((e for e in events if e["type"]=="tool.call" and e["payload"].get("name") in ("plan_suggest","plan.suggest")), key=lambda e:e["sequence"])
    row = {"conversation_id":sample.get("conversation_id"), "approved_proposal_id":sample.get("proposal_id"),
           "user_message_count":n_user, "plan_calls_observed":len(calls), "first_plan_valid":False}
    if not calls:
        return dict(row, reason="first_conversation_produced_no_plan")
    first = calls[0]
    payload = first["payload"]
    arguments = parse(payload.get("arguments"))
    refs = set()
    for field in ("approved_scope","tasks","map_binding","structured_plan","plan"):
        refs.update(structured_values(arguments.get(field)))
    structured = {i:i in refs for i in IDENTITIES}
    prose = " ".join(structured_values(arguments))
    flags = {i:re.search(r"(?<![A-Za-z0-9_.-])"+re.escape(i)+r"(?![A-Za-z0-9_-])",prose) is not None for i in IDENTITIES}
    cid = payload.get("call_id")
    receipt = next((e for e in events if e["type"]=="tool.result" and cid and e["payload"].get("call_id")==cid),None)
    result = parse(receipt["payload"].get("result")) if receipt else {}
    data = result.get("data") or {}
    accepted = bool(result.get("ok") and data.get("status")=="ready" and data.get("revision")==1
                    and data.get("plan_proposal_id") and data["plan_proposal_id"]==sample.get("proposal_id"))
    matched = str(sample.get("workflow_id") or "") != ""
    row.update(run_id=payload.get("run_id"), first_plan_call_id=cid, first_plan_sequence=first["sequence"],
               result_sequence=receipt["sequence"] if receipt else None, reference_matches=flags,
               structured_references=structured, observed_workflow_robot=actual_robot,
               proposed_id=data.get("plan_proposal_id"), first_revision=data.get("revision"),
               accepted_and_matched=accepted, workflow_created=matched,
               first_plan_valid=bool(n_user==1 and all(flags.values()) and accepted and matched and actual_robot==IDENTITIES[0]))
    return row


def local_evidence(db, sample):
    sid = sample["conversation_id"]
    users, total = db.execute("SELECT coalesce(sum(json_extract(message_json,'$.role')='user'),0),count(*) FROM chat_messages WHERE session_id=?",(sid,)).fetchone()
    if not total:
        return None
    query = "SELECT type,sequence,payload FROM events WHERE session_id=? AND type IN ('tool.call','tool.result') ORDER BY sequence"
    events = [dict(type=kind,sequence=seq,payload=json.loads(payload)) for kind,seq,payload in db.execute(query,(sid,))]
    robots=[r[0] for r in db.execute("SELECT DISTINCT robot_id FROM robot_executions WHERE json_extract(body,'$.workflow_id')=?",(sample.get("workflow_id"),))]
    return first_plan(sample,users,events,robots[0] if len(robots)==1 else None)


def guest_evidence(client, sample):
    sid = sample["conversation_id"]
    page = client.api("GET",f"/api/v1/chat/sessions/{sid}/messages?page_size=100")
    msgs = page.get("messages") or []
    if not msgs or len(msgs)>=100 or page.get("has_more"):
        return None
    users = sum(m.get("role")=="user" for m in msgs)
    assistant = sorted((m for m in msgs if m.get("role")=="assistant" and m.get("run_id") and m.get("model")==sample["model"]),
                       key=lambda m:moment(m["created_at"]))
    if not assistant:
        return None
    rid = assistant[0]["run_id"]
    events=[]
    after=0
    while True:
        batch=client.api("GET",f"/api/v1/runs/{rid}/events?after_sequence={after}&limit=500")
        events.extend(e for e in batch.get("events",[]) if e.get("session_id")==sid and e["type"] in ("tool.call","tool.result"))
        if not batch.get("has_more"):
            break
        cursor=batch["next_sequence"]
        if cursor<=after:
            raise RuntimeError("Event cursor did not advance")
        after=cursor
    first_exec=next((s["execution_id"] for t in sample.get("tasks",[]) for s in t.get("subtasks",[]) if s.get("execution_id")),None)
    ex=client.get_robot_execution(first_exec,after_sequence=2147483647)["execution"] if first_exec else {}
    robot=ex.get("robot_id") if ex.get("workflow_id")==sample.get("workflow_id") else None
    return first_plan(sample,users,events,robot)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("group", choices=["linux","fair","opt1"])
    src=parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--db",type=Path)
    src.add_argument("--guest",type=Path)
    args=parser.parse_args()
    if args.group=="linux":
        patterns=["L0-design-short/round-*/result.json","L0-S3-pairs-*/pair-*/round-*/result.json"]
    else:
        patterns=[f"D2-{args.group}-formal-pairs-*/pair-*/round-*/result.json"]
    paths=sorted(p for pattern in patterns for p in BENCH.glob(pattern))
    client=db=None
    if args.db:
        db=sqlite3.connect(args.db.resolve(strict=True).as_uri()+"?mode=ro",uri=True)
    else:
        cfg=json.loads((args.guest/"continue-run.json").read_text())
        client=common.SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:8036","admin",
                                     (args.guest/"admin-password").read_text().strip(),target="starry",timeout=40)
        client.login()
    measured=0
    try:
        for path in paths:
            save=path.with_name("first-plan-validity.json")
            if save.exists() and json.loads(save.read_text()).get("schema")==2:
                continue
            sample=json.loads(path.read_text())["s3_live_ai"]
            if not sample.get("conversation_id"):
                continue
            try:
                row=local_evidence(db,sample) if db else guest_evidence(client,sample)
            except common.SemanticError as err:
                print(path,"could not read plan events:",str(err)[:200],flush=True)
                continue
            if row is None:
                continue
            row["schema"]=2
            row["source"]="read-only service database" if db else "authenticated session and run event history"
            pending=save.with_suffix(".tmp")
            pending.write_text(json.dumps(row,indent=2))
            pending.replace(save)
            measured+=1
    finally:
        if db:
            db.close()
    print("new plan evidence",measured,flush=True)


if __name__=="__main__":
    main()
