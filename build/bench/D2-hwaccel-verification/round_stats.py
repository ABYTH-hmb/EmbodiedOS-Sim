"""Bootstrap complete rounds to preserve correlation among the three simultaneous calls."""
import json, math, random, sys
from pathlib import Path
def quantile(a,p):
    a=sorted(a);x=(len(a)-1)*p;i=int(x);return a[i]+(x-i)*(a[min(i+1,len(a)-1)]-a[i])
def report(path):
    result=json.loads(path.read_text());rng=random.Random(7);out={}
    for condition, group in result["platform"].items():
        if "samples" not in group:out[condition]=group;continue
        rounds={}
        for row in group["samples"]:rounds.setdefault(row["round"],[]).append(row)
        blocks=list(rounds.values());cis={.5:[],.99:[]}
        for _ in range(2000):
            dataset=[r["elapsed_ms"] for b in rng.choices(blocks,k=len(blocks)) for r in b if r["ok"]]
            if dataset:
                for p in cis:cis[p].append(quantile(dataset,p))
        out[condition]={"rounds":len(blocks),"calls":len(group["samples"]),"on_time":sum(r["ok"] and not r["deadline_miss"] for r in group["samples"]),
            "median_ms":group["t_ability_ms"].get("p50"),"p99_ms":group["t_ability_ms"].get("p99"),
            "median_ci95_ms":[quantile(cis[.5],q) for q in [.025,.975]] if cis[.5] else None,
            "p99_ci95_ms":[quantile(cis[.99],q) for q in [.025,.975]] if cis[.99] else None}
    (path.parent/"round-bootstrap.json").write_text(json.dumps(out,indent=2))
    print(path.parent.name,out)
for arg in sys.argv[1:]:report(Path(arg))
