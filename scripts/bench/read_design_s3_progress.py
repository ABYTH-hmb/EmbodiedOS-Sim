"""Count only trials recorded with the verbatim D2 S3 design sentence."""
import argparse
import json
from pathlib import Path


def read(p):
    return json.loads(p.read_text()) if p.is_file() else {}


def measure(work):
    bench=work.parent
    prompt=read(work/"s3-prompt-provenance.json")["design"]
    result=[]
    for cell in read(work/"formal-matrix.json")["formal_cells"]:
        if cell["case"] not in ("DeepSeek Flash 单箱","同客机连续两箱"):
            continue
        measured=[]
        continuous=cell["case"]=="同客机连续两箱"
        for row in cell["trials"]:
            root=bench/row["directory"]
            files=sorted(root.glob("box-*/transport/round-01/result.json")) if continuous or (root/"box-01").is_dir() else [root/"transport/round-01/result.json"]
            observed=[read(f).get("s3_live_ai",{}) for f in files]
            prompts=[r.get("prompt") for r in observed]
            exact=bool(prompts and all(p==prompt for p in prompts))
            attested=bool(observed and all(r.get("initial_user_message",{}).get("verified") is True or
                                       read(f.parent/"studio-user-input.json").get("verified") is True
                                       for r,f in zip(observed,files)))
            recorded_pass=row.get("passed",row.get("status")=="completed" and row.get("physical") and row.get("mechanism_verified")) is True
            complete_inputs=len(prompts)==(2 if continuous else 1)
            measured.append(dict(directory=root.name,recorded_inputs=len([p for p in prompts if p]),
                                 exact=exact,passed=recorded_pass and attested and complete_inputs,
                                 source_trial_passed=recorded_pass,server_attested=attested,complete_input_count=complete_inputs,
                                 missing_input=not prompts or any(p is None for p in prompts)))
        if cell["load"]=="idle":
            mode="chain" if continuous else "single"
            registered=read(work/"design-native-idle-series-order.json").get("runs",[])
            for spec in registered:
                if (spec["mode"]!=mode or spec["group"]!=cell["group"] or not spec.get("formal")
                        or spec["pair"]>cell["target"] or any(t["directory"]==spec["directory"] for t in measured)):
                    continue
                root=bench/spec["directory"]
                verdict=read(root/"design-formal.json")
                if not verdict.get("submitted"):
                    continue
                boxes=sorted(root.glob("box-*/transport/round-01"))
                observed=[read(d/"result.json").get("s3_live_ai",{}) for d in boxes]
                exact=bool(observed and all(r.get("prompt")==prompt for r in observed))
                attested=bool(boxes and all(read(d/"studio-user-input.json").get("verified") for d in boxes))
                complete=len(observed)==spec["boxes"]
                measured.append(dict(directory=root.name,recorded_inputs=sum(bool(r.get("prompt")) for r in observed),
                                     exact=exact,passed=exact and complete and attested and verdict.get("passed") is True,
                                     source_trial_passed=verdict.get("passed") is True,server_attested=attested,
                                     complete_input_count=complete,missing_input=not complete or not exact))
        if cell["load"]=="S4" and not continuous:
            for spec in read(work/"s4-design-supplement-order.json").get("runs",[]):
                if spec["group"]!=cell["group"]:
                    continue
                root=bench/spec["directory"]
                record=read(root/"s4-formal-terminal.json")
                if not record.get("submitted"):
                    continue
                raw=read(root/"transport/round-01/result.json").get("s3_live_ai",{})
                exact=raw.get("prompt")==prompt
                attested=bool(raw.get("initial_user_message",{}).get("verified"))
                measured.append(dict(directory=root.name,recorded_inputs=int(bool(raw.get("prompt"))),
                                     exact=exact,passed=exact and attested and record["passed"],
                                     source_trial_passed=record["passed"],server_attested=attested,
                                     complete_input_count=bool(raw.get("prompt")),missing_input=not raw.get("prompt")))
        matched=[r for r in measured if r["exact"]]
        result.append(dict(group=cell["group"],load=cell["load"],case=cell["case"],target=cell["target"],
                           exact_attempted=len(matched),exact_passed=sum(r["passed"] for r in matched),
                           exact_failed=sum(not r["passed"] for r in matched),exact_missing=cell["target"]-len(matched),
                           other_or_unknown=len(measured)-len(matched),trials=measured))
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    result=measure(args.work)
    if args.save:
        dest=args.work/"design-s3-coverage.json"
        tmp=dest.with_suffix(".read.tmp")
        tmp.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
        tmp.replace(dest)
    for row in result:
        print(row["group"],row["load"],row["case"],row["exact_passed"],row["exact_attempted"],row["target"])
