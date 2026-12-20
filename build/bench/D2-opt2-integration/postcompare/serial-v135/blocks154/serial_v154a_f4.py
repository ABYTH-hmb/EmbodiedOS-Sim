"""Execute paired ambiguous and invalid-input trials after an independent S4 block drains."""
from datetime import datetime
import os
from pathlib import Path
import json
import traceback

from common import SemanticClient
from native_f4_invalid import read, save, run_trial as invalid
from native_f4_ambiguous import run_trial as ambiguous


def stamp():
    return datetime.now().astimezone().isoformat()


def register(work, result):
    if not result["submitted"]:
        return
    path = work.parent/result['parent']/'f4-ledger.json'
    if not path.exists():
        save(path,dict(formal_cells=[dict(group='Opt1+Opt2',experiment='F',case='F4 含糊指令',target=10,trials=[])]))
    matrix = read(path)
    cell, = [c for c in matrix["formal_cells"] if c["group"]==result["group"] and c["experiment"]=="F"
             and c["case"].startswith("F4 ")]
    existing = [r for r in cell["trials"] if r["group_round"]==result["group_round"]]
    if existing:
        if existing != [result]:
            raise ValueError("Different original F4 round already registered")
        return
    cell["trials"].append(result)
    cell["attempted"] = len(cell["trials"])
    cell["passed"] = sum(r["passed"] for r in cell["trials"])
    cell["failed"] = cell["attempted"] - cell["passed"]
    cell["missing"] = cell["target"] - cell["attempted"]
    assert cell["missing"] >= 0
    matrix["updated"] = stamp()
    tmp = path.with_suffix(".f4.tmp")
    tmp.write_text(json.dumps(matrix,ensure_ascii=False,indent=2)+"\n")
    os.replace(tmp,path)


def run_if_registered(work, guest, parent, spec, block):
    plan = work / "serial-v154a-f4-order.json"
    if not plan.exists():
        return
    config = read(plan)
    entries = [r for r in config["runs"] if r["parent"]==parent.name]
    if not entries:
        return
    assert spec["ability"] in ("CaptureRGBD","GenerateCandidates") and block["host_motion"]==0 and block["passed"] and block["drained"] and block["browser_closed"]
    for name in config["required_qualifications"]:
        path = work.parent / name / "result.json"
        if not path.exists() or not read(path)["passed"]:
            save(parent/"f4-series-deferred.json",dict(required=name,observed=stamp()))
            return
    cfg = read(guest/"continue-run.json")
    client = SemanticClient("http://127.0.0.1:"+str(cfg["port"]), "http://127.0.0.1:"+str(cfg["physics_port"]),
                            "admin", (guest/"admin-password").read_text().strip(), target="starry")
    client.login()
    client.instance_id = block["scene"]
    started = read(parent/"formal-start.json")
    recovery_plan=work/"f4-readonly-recovery-order.json"
    diagnostic=next((r for r in read(recovery_plan)["runs"] if r["parent"]==parent.name),None) if recovery_plan.exists() else None
    if diagnostic:
        previous=read(work.parent/diagnostic["original"]/"ambiguous/original-failure-review.json")
        assert previous["original"]==diagnostic["original"] and previous["events"][0]["cause"]==diagnostic["cause"]
        root=work.parent/diagnostic["directory"]
        if root.exists():
            if not (root/"result.json").exists() or not read(root/"result.json")["passed"]:
                return
        else:
            root.mkdir()
            save(root/"registration.json",diagnostic)
            results={}
            for condition in diagnostic["order"]:
                sub=dict(diagnostic,directory=diagnostic["directory"]+"/"+condition,
                         request_key=diagnostic["directory"]+"-"+condition)
                {"invalid":invalid,"ambiguous":ambiguous}[condition](work,guest,parent,spec,block,sub)
                result=read(root/condition/"result.json")
                results[condition]=dict(passed=result["passed"],submitted=result["submitted"],recovered=result.get("recovery_submitted",False),
                                        native_failures=result.get("native_failures",[]),generation=result["generation"])
                if not result["passed"]:
                    break
            passed=len(results)==2 and all(r["passed"] and r["submitted"] and r["generation"]==block["generation"] for r in results.values())
            save(root/"result.json",dict(passed=passed,formal=False,group=diagnostic["group"],conditions=results,original=diagnostic["original"]))
            if not passed:
                return
    previous_generation = block["generation"]
    for entry in entries:
        directory = work.parent/entry["directory"]
        assert entry["formal"] and entry["group"]==spec["group"]
        if directory.exists():
            terminal = directory/"f4-formal-terminal.json"
            if not terminal.exists():
                return
            row = read(terminal)
            register(work,row)
            if not row["passed"]:
                return
            previous_generation = row["generation"]
            continue
        directory.mkdir()
        save(directory/"registration.json",entry)
        row = dict(entry, started=stamp(), submitted=False, passed=False, scene=block["scene"],
                   kernel=started["kernel"],seed=started["seed"],resources=started["resources"],conditions={})
        try:
            generation = client.reset_scene()
            row["generation"] = generation
            assert generation == previous_generation+1
            snapshot = client.runtime("GET","/api/v1/scene-instances/"+block["scene"]+"/snapshot")
            assert snapshot["generation"]==generation
            current = dict(block,generation=generation)
            for condition in entry["order"]:
                sub = dict(entry,directory=entry["directory"]+"/"+condition,
                           request_key=entry["directory"]+"-"+condition)
                handler = {"invalid":invalid, "ambiguous":ambiguous}[condition]
                handler(work,guest,parent,spec,current,sub)
                r = read(directory/condition/"result.json")
                row["conditions"][condition] = dict(passed=r["passed"], submitted=r["submitted"],
                        directory=sub["directory"], generation=r["generation"], new_execution_ids=r.get("new_execution_ids"),
                        calls=sum(x["calls"] for x in r.get("metering",[])),validation=r.get("validation"),
                        host_commands=r.get("host_commands"),conversation=r.get("conversation_id"),
                        elapsed_s=r.get("elapsed_s",r.get("request_elapsed_s")))
                if not (r["passed"] and r["submitted"] and r["generation"]==generation):
                    break
            row["passed"] = len(row["conditions"])==2 and all(r["passed"] for r in row["conditions"].values())
            previous_generation = generation
        except Exception as exc:
            row.update(error=type(exc).__name__,source=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)])
        finally:
            row["submitted"] = any((directory/k/"submission.json").exists() for k in entry["order"])
            row["ended"] = stamp()
            save(directory/"f4-formal-terminal.json",row)
            register(work,row)
        if not row["passed"]:
            return
