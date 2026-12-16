"""Correlate a proposal timeout to the guest agent and to the untouched physical scene."""
import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit


def read(p):
    return json.loads(p.read_text())


def review(trial):
    chain=read(trial/"chain-result.json")
    box=trial/f"box-{chain['rounds'][-1]['box_in_chain']:02}"
    rd=box/"transport/round-01"
    raw=read(rd/"result.json")["s3_live_ai"]
    started=read(rd/"s3-submitted.json")
    assert raw["conversation_id"]==started["conversation"] and raw["model"]==started["model"]=="deepseek-flash"
    serial=Path("/tmp")/("eos-"+trial.name[3:])/"run/serial.log"
    stages=[]
    for number,line in enumerate(serial.open(errors="replace"),1):
        if started["conversation"] not in line: continue
        try:
            item=json.loads(line[line.index("{"):])
        except (ValueError,TypeError):
            continue
        if item.get("session_id")!=started["conversation"]:continue
        if item.get("msg") not in ("run 开始","run 失败"):continue
        entry={k:item[k] for k in ("time","msg","run_id","turns") if k in item}
        entry["serial_line"]=number
        entry["line_sha256"]=hashlib.sha256(line.encode()).hexdigest()
        if "error" in item:
            error=item["error"]
            match=re.search(r'Post "(https?://[^"]+)"',error)
            parsed=urlsplit(match.group(1)) if match else None
            entry["upstream_host"]=parsed.hostname if parsed and parsed.hostname=="api.deepseek.com" else None
            entry["header_timeout"]="Client.Timeout exceeded while awaiting headers" in error
            entry["in_chat_model"]="ChatModel" in error
        stages.append(entry)
    data=[json.loads(l) for l in (rd/"s3-trajectory.jsonl").open()]
    observed=[p for p in data if p.get("tote_observed") and p.get("tote_pos")]
    max_lift=max(p["tote_pos"][2] for p in observed)-observed[0]["tote_pos"][2] if observed else None
    dual=sum(bool(p.get("left_contact") and p.get("right_contact")) for p in data)
    commands=sum(bool(s.strip()) for s in (box/"host-command-receipts.jsonl").open())
    b=read(box/"box-result.json")
    ran=next((e for e in stages if e["msg"]=="run 开始"),{})
    failed=next((e for e in stages if e["msg"]=="run 失败" and e.get("run_id")==ran.get("run_id")),{})
    duration=None
    if failed and ran:
        def timestamp(e):return datetime.fromisoformat(e["time"][:26]+"+00:00")
        duration=(timestamp(failed)-timestamp(ran)).total_seconds()
    verified=bool(
        chain["submitted"] and not chain["passed"] and not raw["proposal_id"] and not raw["workflow_id"]
        and "Timed out waiting for Plan Proposal (300.0s)"==raw["error"]
        and failed.get("in_chat_model") and failed.get("header_timeout") and failed.get("turns")==0
        and failed.get("upstream_host")=="api.deepseek.com" and not b["execution_ids"] and not commands
        and dual==0 and observed and max_lift<.08 and read(trial/"exp_a/scene-release.json")["guest_released"])
    return dict(verified=verified,classification="provider_response_header_timeout" if verified else "needs_review",
                trial=trial.name,box=b["box_in_chain"],session=started["conversation"],model=raw["model"],
                stages=stages,guest_agent_duration_s=duration,application_wait_s=raw["elapsed_s"],
                no_proposal=not raw["proposal_id"],no_workflow=not raw["workflow_id"],
                execution_ids=b["execution_ids"],host_commands=commands,trajectory_frames=len(data),
                dual_contact_frames=dual,max_lift_mm=max_lift*1000 if max_lift is not None else None,
                end_distance_to_slot_mm=b.get("terminal_distance_to_slot_mm",b.get("final_xy_mm")),
                successful_placement_error_mm=None,raw_result=str(rd/"result.json"),serial_path=str(serial),serial_sha256=hashlib.sha256(serial.read_bytes()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    data=review(args.trial)
    if args.save:
        p=args.trial/"proposal-timeout-reviewed.json"
        temp=p.with_suffix(".tmp")
        temp.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n")
        temp.replace(p)
    print(json.dumps(data,ensure_ascii=False))
