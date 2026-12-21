"""Read-only audit of the v236 source package. Optionally export an isolated build tree."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = ROOT / "source/tgoskits"
W = ROOT / "build/bench/D2-opt2-integration"


def require(test, subject):
    if not test:
        raise ValueError("v236 check failed: " + str(subject))


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(export):
    meta = read(HERE / "version.json")
    lock = read(HERE / "已锁版.json")
    seal = read(HERE / "kernel236/build/seal.json")
    require(lock["kernel"] == seal["kernel"] == meta["kernel"], "kernel identity")
    require(lock["resources"] == dict(vcpu=2, mib=4096, solver_wall_s=3, acceleration="kvm"), "resources")
    require(seal["cores"] == 2 and seal["arg"][-2:] == ["--smp", "2"], "build arguments")
    checked = set()
    for row in (HERE / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        expected, name = row.split("  ", 1)
        p = ROOT / name
        require(ROOT in p.resolve().parents and name not in checked and p.is_file() and not p.is_symlink(), name)
        require(digest(p) == expected, name)
        checked.add(name)
    overlay = HERE / "kernel236/src"
    require(len(meta["overlay"]) == 8, "kernel source count")
    for name, entry in meta["overlay"].items():
        target = BASE / name
        require(BASE in target.resolve().parents and (overlay / name).is_file(), name)
        require(digest(target) == entry["baseline_sha256"], name + " reference")
        require(digest(overlay / name) == entry["source_sha256"], name)
    for name, expected in seal["change"]["after"].items():
        require(meta["overlay"][name]["source_sha256"] == expected, name)
    require(digest(HERE / "kernel236/starry236.patch") == seal["change"]["patch"], "incremental patch")
    formal = HERE / "formal-241"
    matrix = read(formal / "matrix.json")
    require(matrix["kernel"] == lock["kernel"] and matrix["resources"] == lock["resources"], "matrix")
    require(len(matrix["slots"]) == 267 and len(matrix["cells"]) == 38, "matrix coverage")
    require(sum(len(r["refs"]) for r in matrix["slots"]) == 705, "decision count")
    for p in sorted((formal / "ready").glob("*.json")):
        stage = read(p)
        require(stage["kernel"] == lock["kernel"] and stage["matrix"] == lock["matrix"], p)
        require(digest(formal / stage["runner"]) == stage["sha"], p.name + " runner")
    ids = set()
    for load in meta["completed_fixed_loads"]:
        records = read(formal / ("固定四步-" + load + "-10轮逐项核验.json"))
        require(records["n"] == 10 and records["formal_only"] and records["kernel"] == lock["kernel"], load)
        require([r["round"] for r in records["rows"]] == list(range(1, 11)), load + " rounds")
        for r in records["rows"]:
            new = set(r["ids"])
            require(len(new) == 4 and ids.isdisjoint(new), "execution IDs")
            require(r["jobs_completed"] == r["jobs_cpu_caliber"] and r["jobs_wall_fallback"] == 0, "CPU accounting")
            require(r["lift_mm"] >= 80 and r["held_s"] >= 1 and r["settled_s"] >= 1 and r["final_xy_mm"] <= 5, "physics")
            ids.update(new)
        with (formal / ("固定四步-" + load + "-10轮五组对照.csv")).open(encoding="utf-8-sig") as fp:
            rows = list(csv.DictReader(fp))
        require(len(rows) == 35 and all(r["本版轮数"] == "10" for r in rows), load + " comparison")
    print("v236", lock["kernel"], "files", len(checked), "stages", len(list((formal / "ready").glob("*.json"))), "fixed execution IDs", len(ids))
    if export is None:
        return
    dest = Path(export).expanduser().resolve()
    require(not dest.exists() and ROOT not in dest.parents and not dest.is_symlink(), "choose a new directory outside the checkout")
    tracked = subprocess.check_output(["git", "-C", str(ROOT), "ls-files", "-z", "source/tgoskits"])
    names = [Path(k.decode("utf-8")).relative_to("source/tgoskits") for k in tracked.split(b"\0") if k]
    require(len(names) == meta["base_paths"], "tracked base tree")
    dest.mkdir(parents=True, exist_ok=False)
    for name in names:
        path = overlay / name if str(name) in meta["overlay"] else BASE / name
        out = dest / name
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, out, follow_symlinks=False)
    for key, item in meta["overlay"].items():
        require(digest(dest / key) == item["source_sha256"], key)
    print("exported", len(names), "paths to", dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export-kernel", metavar="NEW_PATH")
    main(parser.parse_args().export_kernel)
