"""Cross-check normalized Exp-B box evidence, continuous platform identity and formal denominators."""
import argparse
import json
import math
from pathlib import Path
from statistics import mean
from read_chain_box import box_result

def read(path):
    return json.loads(path.read_text())

def summarize(work):
    order=read(work/"chain-idle-order.json")["runs"]
    cells=[c for c in read(work/"formal-matrix.json")["formal_cells"] if c["case"]=="同客机连续两箱" and c["load"]=="idle"]
    reports=[]
    for cell in cells:
        group=cell["group"]
        registered={r["pair"]:r for r in order if r["group"]==group}
        assert len(registered)==cell["target"] and cell["attempted"]==len(cell["trials"])
        measured=[]
        for entry in cell["trials"]:
            trial=work.parent/entry["directory"]
            result=read(trial/"chain-result.json")
            assert entry==result and registered[entry["pair"]]["directory"]==trial.name
            rows=[]
            platforms=[]
            missing_boundary=False
            for saved in result["rounds"]:
                box=work.parent/saved["box_directory"]
                extracted=box_result(box)
                comparable=extracted.copy()
                # The robot-only completion and auxiliary statuses were introduced together.
                # Older receipts still carry the strict workflow and physics result.
                if "robot_transport_complete" not in saved and "auxiliary_steps" not in saved:
                    comparable.pop("robot_transport_complete")
                    comparable.pop("auxiliary_steps")
                if "terminal_distance_to_slot_mm" not in saved:
                    # First-generation receipts stored the last distance even for an unmoved tote.
                    comparable["final_xy_mm"]=comparable.pop("terminal_distance_to_slot_mm")
                    comparable.pop("application_elapsed_s")
                assert all(saved[k]==v for k,v in comparable.items()), f"Box mismatch: {box}"
                for boundary in ["identity-before","identity-after"]:
                    if not (box/(boundary+".json")).is_file():
                        missing_boundary=True
                        continue
                    ident=read(box/(boundary+".json"))
                    plat=ident["platform"]
                    platforms.append((ident["host_boot_id"],ident["guest_pid"],ident["guest_start_ticks"],ident["physics_pid"],
                                      ident["physics_start_ticks"],ident["kernel"],ident["seed_inode"],plat["project"],plat["scene_id"],
                                      plat["pilot_id"],tuple(tuple(r) for r in plat["pilot_processes"])))
                rows.append(extracted)
            same=bool(platforms and not missing_boundary and len(set(platforms))==1)
            physical=(len(rows)==2 and same and rows[0]["scene_ids"]==rows[1]["scene_ids"] and len(rows[0]["generations"])==1
                      and rows[1]["generations"]==[rows[0]["generations"][0]+1] and all(r["physical_success"] for r in rows)
                      and len({r["workflow"] for r in rows})==2 and len({r["conversation"] for r in rows})==2
                      and len({x for r in rows for x in r["execution_ids"] if x})==8)
            gc=sum(r["achieved_subgoals"] for r in rows)/8
            assert math.isclose(result["goal_completion"],gc) and physical==result["physical_chain_success"]
            measured.append(dict(pair=entry["pair"],directory=trial.name,verified=entry["passed"],physical_success=physical,
                                 same_platform=same,boxes=len(rows),goal_completion=gc,prefix=entry["completed_prefix"],spl=entry["spl"]))
        successes=sum(r["verified"] for r in measured)
        assert (successes,len(measured)-successes,cell["target"]-len(measured))==(cell["passed"],cell["failed"],cell["missing"])
        scores=[r["spl"] for r in measured if r["spl"] is not None]
        reports.append(dict(group=group,target=cell["target"],attempted=len(measured),passed=successes,failed=cell["failed"],
                            missing=cell["missing"],physical_sr=mean(r["physical_success"] for r in measured) if measured else None,
                            gc=mean(r["goal_completion"] for r in measured) if measured else None,
                            avg_len_of_eight=mean(r["prefix"] for r in measured) if measured else None,
                            spl=mean(scores) if measured and len(scores)==len(measured) else None,spl_available=len(scores),trials=measured))
    return dict(load="idle",groups=reports)
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    summary=summarize(args.work)
    if args.save:
        dest=args.work/"chain-idle-summary.json"
        tmp=dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n");tmp.replace(dest)
    print(json.dumps([{k:v for k,v in g.items() if k!="trials"} for g in summary["groups"]],ensure_ascii=False))
