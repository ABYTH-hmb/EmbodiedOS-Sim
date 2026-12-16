"""Summarize the model planning and metering evidence from the enrolled idle S3 pairs."""
import argparse
import json
from pathlib import Path

from summarize_formal_live import summary

USAGE = ("calls","prompt_tokens","completion_tokens","total_tokens")


def read(path):
    return json.loads(path.read_text())


def collect(work):
    groups={}
    matrix=read(work/"formal-matrix.json")
    for cell in matrix["formal_cells"]:
        if (cell["experiment"],cell["scenario"],cell["load"])!=("A","S3","idle"):
            continue
        rows=[]
        for entry in cell["trials"]:
            directory=work.parent/entry["directory"]/"transport/round-01"
            raw=read(directory/"result.json")["s3_live_ai"]
            timing=read(directory/"visible-text-time.json")
            if not raw.get("prompt_submitted") or timing.get("conversation_id")!=raw.get("conversation_id") or entry["workflow"]!=(raw.get("workflow_id") or None):
                raise ValueError(f"Submitted model request identity differs in {directory}")
            plan=raw.get("proposal_id") or None
            meter=raw.get("metering")
            visible=timing.get("server_visible_text_latency_s")
            if timing.get("status")!="measured" or timing.get("model")!=raw["model"]:
                visible=None
            elif visible is None or visible<0:
                raise ValueError("Invalid first message latency")
            leader=None
            if meter is not None:
                runs=meter["per_run"]
                if len({r["run_id"] for r in runs})!=len(runs) or any(sum(r[k] for r in runs)!=meter[k] for k in USAGE):
                    raise ValueError("Meter aggregates disagree with trace receipts")
                leader=next((r for r in runs if r["run_id"]==timing.get("run_id")),None)
                if not leader or leader["kind"]!="conversation":
                    raise ValueError("Missing the measured conversation run in metering")
            # Provider diagnostic text for a request with no proposal is not a successful plan token.
            scope=directory/"approved-plan-scope.json"
            if scope.exists():
                proof=read(scope)
                if proof["workflow"]!=entry["workflow"] or proof["references"]["proposal"]!=plan:
                    raise ValueError("Unexpected approval evidence")
                valid=proof["classification"]
            elif not plan:
                valid="no_plan"
            else:
                valid="missing_first_ready_and_scope"
            rows.append(dict(pair=entry["pair"],directory=entry["directory"],workflow=entry["workflow"],
                             conversation=raw["conversation_id"],model_run=timing.get("run_id"),proposal=plan,
                             terminal=raw["status"],plan_s=raw.get("ttfp_s"),first_visible_plan_s=visible if plan else None,
                             first_visible_no_plan_s=visible if not plan else None,validity=valid,
                             plan_meter={k:leader[k] for k in USAGE} if leader else None,
                             all_meter={k:meter[k] for k in USAGE} if meter else None))
        def totals(key):
            present=[r[key] for r in rows if r[key] is not None]
            return dict(measured=len(present),**{k:sum(r[k] for r in present) for k in USAGE})
        def measured(key):
            return summary([r[key] for r in rows if r[key] is not None])
        groups[cell["group"]]=dict(submissions=len(rows),plans=sum(r["proposal"] is not None for r in rows),
                                   plan_s=measured("plan_s"),first_visible_plan_s=measured("first_visible_plan_s"),
                                   plan_meter=totals("plan_meter"),all_meter=totals("all_meter"),
                                   scope_counts={v:sum(r["validity"]==v for r in rows) for v in sorted({r["validity"] for r in rows})},
                                   rows=rows)
    return groups


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    print(json.dumps(collect(parser.parse_args().work),indent=2,allow_nan=False))
