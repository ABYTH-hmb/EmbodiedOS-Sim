"""Verify the paired S1 planning and manipulator-worker ledger against native, API and trajectory evidence."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median

def read(path):return json.loads(path.read_text())
def summarize(work):
    plan=read(work/"s1-workers-order.json")
    expected={(b["group"],r):b for b in plan["blocks"] for r in b["rounds"]}
    extension=work/"s1-workers-continuations.json"
    extras=[]
    if extension.is_file():
        manifest=read(extension)
        assert manifest["order_sha256"]==hashlib.sha256((work/"s1-workers-order.json").read_bytes()).hexdigest()
        extras=manifest["runs"]
    matrix=read(work/"formal-matrix.json")
    seen=set()
    groups=[]
    for cell in matrix["formal_cells"]:
        if cell["load"]!="idle" or cell["case"] not in plan["abilities"]: continue
        rows=[]
        for saved in cell["trials"]:
            directory=work.parent/saved["directory"]
            registered=expected[saved["group"],saved["group_round"]]
            if directory.parent.name!=registered["directory"]:
                continuation,=[c for c in extras if c["original"]==registered["directory"] and c["directory"]==directory.parent.name]
                assert saved["guest_attempt"]==continuation["attempt"]
                if "launch_failure" in continuation:
                    report=read(work/continuation["launch_failure"])
                    assert report["verified"] and not (report["submitted"] or report["guest_started"] or report["scene_allocated"])
                    assert report["failed_directory"]==registered["directory"] and not (work.parent/registered["directory"]).exists()
                    assert hashlib.sha256((work/report["log"]).read_bytes()).hexdigest()==report["sha256"]
                    assert continuation["rounds"]==registered["rounds"] and saved["ability"] in plan["abilities"]
                else:
                    assert saved["ability"] in continuation["measurements_by_round"][str(saved["group_round"])]
                registered=continuation
            assert directory.parent.name==registered["directory"] and saved["order_in_pair"]==registered["order_in_pair"]
            summary,api,raw=[read(directory/(n+".json")) for n in ("result","api","native")]
            assert saved==summary and summary["invocation"]==api["debug"]["invocation_id"]
            assert api["debug"]["framework_task_id"]==summary["framework_task"] and api["status"]==summary["status"]
            inv=summary["invocation"]
            assert inv not in seen
            seen.add(inv)
            with (directory/"trajectory.jsonl").open() as f: count=sum(1 for line in f if line.strip())
            assert count==summary["physical_samples"] and len(raw["host"])==summary["host_commands"]
            if summary["passed"]:
                job,=raw["jobs"]
                assert job["job"]==summary["worker_job"] and job["invocation"]==inv and job["terminal"]==3 and job["reaped"]
                assert job["callback_cpu_ns"]==summary["callback_cpu_ns"] and raw["after"]["accel_terminal"]-raw["before"]["accel_terminal"]==1
                if summary["ability"]=="GenerateCandidates":
                    assert raw["issued"] and not raw["host"] and raw["gates"][0]["buffer_released"]
                    assert {x["candidate"] for x in raw["issued"]}==set(summary["candidate_ids"])
                else:
                    assert raw["host"][0]["command"]==job["command_id"]==inv+":command" and summary["end_joint_rms_rad"]<summary["start_joint_rms_rad"]
            rows.append(summary)
        positive=[r for r in rows if r["passed"]]
        assert (len(rows),len(positive),len(rows)-len(positive),cell["target"]-len(rows))==(cell["attempted"],cell["passed"],cell["failed"],cell["missing"])
        groups.append(dict(group=cell["group"],ability=cell["case"],target=cell["target"],attempted=len(rows),passed=len(positive),
                           failed=cell["failed"],missing=cell["missing"],guest_blocks=len({r["block"] for r in rows}),actual_guest_boots=len({Path(r["directory"]).parent for r in rows}),
                           median_api_ms=median(r["elapsed_s"]*1000 for r in positive) if positive else None,
                           median_client_ms=median(r["wall_s"]*1000 for r in positive) if positive else None,
                           median_callback_cpu_ms=median(r["callback_cpu_ns"]/1e6 for r in positive) if positive else None,
                           trials=rows))
    return dict(cells=groups)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    result=summarize(args.work)
    if args.save:
        target=args.work/"s1-workers-summary.json"
        tmp=target.with_suffix(".tmp")
        tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n");tmp.replace(target)
    print(json.dumps([{k:v for k,v in cell.items() if k!="trials"} for cell in result["cells"]]))
