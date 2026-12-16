"""Summarize registered formal cells without mixing calls, boxes, chains or diagnostic retries."""
import argparse
from collections import defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import tempfile


def read(p):
    return json.loads(p.read_text())


def missing_reason(cell):
    if not cell["missing"]:
        return None
    if cell["attempted"]:
        return "本格已有正式回执，剩余轮次按登记顺序接续。"
    if cell["load"]=="S4":
        return "正式四类并发负载条件尚无本格回执，单因素诊断单列。"
    if cell["experiment"]=="C":
        return "尚无本格指定 CPU 与内存负载下对应视觉门控对照的正式配对。"
    if cell["experiment"]=="F":
        return "尚无本格按设计注入故障并逐轮归档的正式回执。"
    return "台账尚无本格其余正式试次。"


def summarize(work):
    src=work/"formal-matrix.json"
    content=src.read_bytes()
    matrix=json.loads(content)
    groups=defaultdict(dict)
    matched = matrix.get("profile") == "matched-cohort-v1"
    if matched:
        from match_cohort_rounds import checks
        checks(work, matrix)
    natural_records={} if matched else read(work/"formal-live-idle-summary.json")["groups"]
    known={}
    for c in matrix["formal_cells"]:
        key=(c["experiment"],c["scenario"],c["case"],c["load"],c["variant"])
        if key in groups[c["group"]]:
            raise ValueError("Repeated formal cell")
        records=c["trials"]
        passed=0
        failures=[]
        seen=set()
        for row in records:
            trial=work.parent/row["directory"]
            index=row.get("group_round", row.get("pair"))
            if index in seen or not isinstance(index,int) or not 1<=index<=c["target"]:
                raise ValueError("Repeated or invalid formal round in "+str(key))
            seen.add(index)
            if row.get("formal") is False or not trial.is_dir():
                raise ValueError("Nonformal or missing trial "+str(trial))
            if matched and c["scenario"]=="S3":
                source="design-formal.json" if c["load"]=="idle" else "design-s4-chain.json"
                proof=read(trial/source)
                if not (proof.get("formal") and proof.get("submitted") and proof.get("group")==c["group"]
                        and proof.get("pair")==index and proof.get("passed")==row.get("passed")
                        and proof.get("input_condition")=="design-verbatim"):
                    raise ValueError("Unmatched original prompt trial "+str(trial))
                measured=proof["passed"]
            elif c["case"]=="DeepSeek Flash 单箱" and c["load"]=="idle":
                archived,=[r for r in natural_records[c["group"]]["rows"] if r["directory"]==row["directory"]]
                measured=bool(row["physical"] and row["mechanism_verified"])
                if archived["passed"]!=measured or archived["pair"]!=index:
                    raise ValueError("Natural-language summary mismatch "+str(trial))
            else:
                names=["s4-formal-terminal.json","s1-result.json","fixed-result.json","chain-result.json","result.json",
                       "f4-formal-terminal.json"]
                if c["experiment"]=="A/S1" and c["load"]=="S4" and (trial/"formal-original-calls.json").is_file():
                    calls=read(trial/"formal-original-calls.json")
                    if calls.count(row)!=1 or row["case"]!=c["case"] or row["group"]!=c["group"]:
                        raise ValueError("Unmatched S4 call "+str(trial))
                elif not any((trial/name).is_file() and read(trial/name)==row for name in names):
                    raise ValueError("Archived terminal differs from formal entry "+str(trial))
                measured=row["passed"]
            passed+=int(measured)
            if not measured:failures.append(row["directory"])
        if (len(records),passed,len(failures),c["target"]-len(records))!=tuple(c[k] for k in ("attempted","passed","failed","missing")):
            raise ValueError("Counter mismatch "+str(key))
        if key in known and known[key]!=(c["unit"],c["target"]):
            raise ValueError("Pair target or unit mismatch")
        known[key]=(c["unit"],c["target"])
        groups[c["group"]][key]={**{k:c[k] for k in ("experiment","scenario","case","load","variant","unit","target","attempted","passed","failed","missing")},
                                 "registered_unmeasured_rounds":sorted(set(range(1,c["target"]+1))-seen),
                                 "formal_failures":failures,"missing_reason":missing_reason(c)}
    if set(groups)!={"Opt2","Opt1+Opt2"} or set(groups["Opt2"])!=set(groups["Opt1+Opt2"]):
        raise ValueError("Formal groups or coverage differ")
    result={}
    for group,entries in groups.items():
        cells=list(entries.values())
        result[group]=dict(cells=len(cells),complete=sum(c["missing"]==0 for c in cells),
                           partial=sum(0<c["attempted"]<c["target"] for c in cells),
                           unmeasured=sum(c["attempted"]==0 for c in cells),entries=cells)
    return dict(profile=matrix.get("profile","legacy"),observed=datetime.now().astimezone().isoformat(),matrix_sha256=hashlib.sha256(content).hexdigest(),
                scope="Registered formal matrix only; history, separate retries and comparison_requirements are excluded.",
                comparisons_outside_matrix=matrix["comparison_requirements"],groups=result)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    doc=summarize(args.work)
    if args.save:
        with tempfile.NamedTemporaryFile("w",dir=args.work,delete=False) as out:
            json.dump(doc,out,ensure_ascii=False,indent=2)
            out.write("\n")
        Path(out.name).replace(args.work/"formal-coverage-audit.json")
    print(json.dumps({g:{k:v for k,v in data.items() if k!="entries"} for g,data in doc["groups"].items()}))
