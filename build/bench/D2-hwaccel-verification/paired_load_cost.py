"""Decompose extra wall time by pairing completed idle and loaded runs with the same repetition number."""
import json
from pathlib import Path
from statistics import mean, median


def collect(directory):
    paired = []
    keys = ("source-navigation","grasp","carry-navigation","place")
    for n in range(1,11):
        blocks = []
        sources = []
        for load in ("idle","s4"):
            trial = directory/"exp_b"/f"{load}-{n:02}"
            proof = trial/"physical-outcome.json"
            if not proof.is_file() or not json.loads(proof.read_text()).get("strict_pass"):
                break
            if load=="s4" and not any(
                    (h:=json.loads(f.read_text())).get("parallel_activity_observed")
                    and h.get("last_heartbeat_age_s",1000)<30 and h.get("returncode")==0
                    for f in trial.parent.glob(trial.name+"-background*/result.json")):
                break
            result = trial/"result.json"
            run = json.loads(result.read_text())["loads"]["idle"]["rounds"][0]
            durations = {step["id"]:step["elapsed_s"] for step in run["steps"] if step["status"]=="completed"}
            if any(key not in durations for key in keys):
                break
            components = [durations[key] for key in keys]
            blocks.append([run["wct_s"], *components, run["wct_s"]-sum(components), run["place_error_mm"]])
            sources.append(str(result.relative_to(directory)))
        if len(blocks)==2:
            paired.append(dict(repetition=n, sources=sources, delta=[b-a for a,b in zip(*blocks)],
                               time_ratio=blocks[1][0]/blocks[0][0]))
    if not paired:
        return None
    fields = ["total_s",*(key+"_s" for key in keys),"between_steps_s","xy_mm"]
    averages = dict(zip(fields,map(mean,zip(*(r["delta"] for r in paired)))))
    result = dict(n=len(paired),fields=fields,rows=paired,mean_delta=averages,
                  median_time_ratio=median(r["time_ratio"] for r in paired))
    path = directory/"paired-load-cost.json"
    path.write_text(json.dumps(result,indent=2))
    return result
