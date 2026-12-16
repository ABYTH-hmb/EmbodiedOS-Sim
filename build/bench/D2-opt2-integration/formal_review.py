import json
from pathlib import Path


def failure_reviewed(bench, row):
    if row["mechanism_verified"] and row["physical"]:
        return True
    path = bench / row["directory"] / "failure-review.json"
    if not path.exists():
        return False
    review = json.loads(path.read_text())
    return (review["workflow"] == row["workflow"] and review["trial"] == row["directory"]
            and review["disposition"] == "retain_formal_failure_and_continue"
            and review["status"] == row["status"]
            and (row["status"]=="failed" or (row["status"]=="error" and row.get("model_run")
                 and row["model_run"]==review.get("model_run") and not row["workflow"])))
