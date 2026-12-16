"""Export completed, traceable FollowRoute feedback jobs in the repository's controller CSV v1."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

HEADER = "release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag".split(",")


def read(path):
    return json.loads(path.read_text())


def extract(trial):
    fixed=read(trial/"fixed-result.json")
    assert fixed["directory"]==trial.name and fixed["kind"]=="navigation"
    motion=read(trial/"motion-terminals.json")
    kernels=read(trial/"scheduler-during-transport.json")
    scheduled=fixed["group"]=="Opt1+Opt2"
    assert scheduled or (fixed["group"]=="Opt2" and not kernels)
    for trace in read(trial/"feedback-during-transport.json"):
        if trace["loop"]!="navigation_feedback":
            continue
        data=trace["samples"]
        assert data
        key=trace["invocation"]
        action,=[a for a in motion["actions"] if a.get("task")=="FollowRoute" and a["invocation"]==key]
        command,=[c for c in motion["host_commands"] if c["command"]==trace["command"]]
        assert trace["command"]==key+":command" and command["type"]=="base_trajectory"
        leg=3 if trace["carried"] else 1
        assert fixed["executions"][leg-1]==action["execution"]
        native=[r for r in kernels if r["tid"]==trace["tid"] and r["pid"]==trace["pid"] and r["invocation"]==key]
        period=trace["interval_ns"]
        jobs=[j for j in native if j["scope"]=="control_period"]
        if scheduled:
            registry,=[j for j in native if j["scope"]=="reservation"]
            assert registry["registered"] and registry["unregistered"] and registry["task_class"]==0
            assert len(jobs)==len(data)
        late=skipped=0
        records=[]
        for i,r in enumerate(data):
            release,start,stop,cpu=(r[x] for x in ("release_ns","start_ns","finish_ns","thread_cpu_ns"))
            seq=i+skipped
            assert release==data[0]["release_ns"]+period*seq and 0<release<=start<=stop and cpu>=0
            if scheduled:
                job=jobs[i]
                assert job["begun"] and job["ended"] and job["release_ns"]==release and job["period_ns"]==period
                assert job["task_class"]==0 and registry["start_ns"]<=job["start_ns"]<=start<=stop<=job["end_ns"]<=registry["end_ns"]
            records.append([release,start,stop,cpu,seq,"HC" if scheduled else "unmanaged","NA","NA"])
            late+=int(stop>release+period)
            skipped+=r.get("skipped",0)
        planned=len(records)+skipped
        yield records,dict(schema_version=1,run_id=trial.name+"-leg-"+str(leg),group=fixed["group"],
                     reference_trial=trial.name,whole_workflow_passed=fixed["passed"],leg=leg,
                     execution=action["execution"],invocation=key,command=trace["command"],status=command["status"],
                     pid=trace["pid"],tid=trace["tid"],period_ns=period,epoch_ns=data[0]["release_ns"],
                     matched_native_jobs=len(jobs),planned=planned,executed=len(records),skipped=skipped,
                     late=late,miss_ratio=(skipped+late)/planned,scope="guest feedback, not the host physics servo")


def export(trial):
    dest=trial.parent/"D2-opt2-integration"/"ce-validation"/"controller-v1"/trial.name
    blocks=list(extract(trial))
    if not blocks:
        raise ValueError("No real navigation feedback")
    dest.mkdir(exist_ok=False,parents=True)
    for rows,info in blocks:
        csv_file=dest/(info["run_id"]+".csv")
        with csv_file.open("x",encoding="utf-8",newline="") as out:
            writer=csv.writer(out,lineterminator="\n")
            writer.writerow(HEADER)
            writer.writerows(rows)
        with csv_file.open(encoding="utf-8",newline="") as src:
            reader=csv.reader(src)
            assert next(reader)==HEADER and list(reader)==[[str(col) for col in row] for row in rows]
        info.update(csv=csv_file.name,sha256=hashlib.sha256(csv_file.read_bytes()).hexdigest())
        with csv_file.with_suffix(".manifest.json").open("x",encoding="utf-8") as out:
            json.dump(info,out,indent=2)
        print(info["run_id"],info["executed"],info["skipped"],info["late"],info["matched_native_jobs"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("trial",type=Path)
    export(parser.parse_args().trial)
