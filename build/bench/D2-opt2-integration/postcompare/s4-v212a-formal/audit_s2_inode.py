import sys
sys.path.insert(0,"scripts/bench")
"""Bind each S2 guest to the same sealed image and the preemption-safe inode reader kernel."""
import argparse
import json
from pathlib import Path
from measurement_kernel import inode_reader_kernel

REVISION = "fixed-inode-reader-v1"
CONTROL = "grasp-stream-v9"

def read(path):
    return json.loads(path.read_text())

def verify_pair(work, spec, seed):
    group = "joint" if spec["group"] == "Opt1+Opt2" else "independent"
    assert spec["group"] in ("Opt2", "Opt1+Opt2") and spec["scenario"] == "S2"
    assert spec["revision"] == spec["fixed_kernel"] == REVISION
    assert spec["locate_seed"] == spec["software_cohort"] == seed["revision"] == CONTROL
    assert seed["verified"] and spec["seed_image"] == seed["top_sha256"]
    assert seed == read(work / (CONTROL+"-repair") / group / "seal.json")
    prior = read(work / "ce-validation" / "inode-reader-v1" / group / "seal.json")
    assert prior["measurement_revision"] == "inode-reader-v1"
    assert spec["control_kernel"] == seed["kernel"] == prior["control_kernel"]
    assert prior["kernel"] == spec["kernel"] != seed["kernel"]
    assert "audit_s2_inode" in spec["audits"] and "audit_grasp_stream" in spec["audits"]
    assert prior["original_solver_sha256"] == seed["original_solver_sha256"]
    return inode_reader_kernel(work.resolve(),group,prior,seed["kernel"])

def audit(trial):
    work = trial.parent/"D2-opt2-integration"
    spec, = [r for r in read(work/"postcompare-fixed-v212a-formal.json")["runs"] if r["directory"] == trial.name]
    assert spec in read(work/"postcompare/s4-v212a-formal/registration.json")["runs"]
    group = "joint" if spec["group"] == "Opt1+Opt2" else "independent"
    from bind_fixed_v212a import validate
    seed,kernel=validate(work,spec)
    image = read(trial/"seed-storage.json")
    assert spec["kernel"]==seed["kernel"] and seed["fixed_reference"]==spec["reference_v9"]
    assert all(image[k] == v for k,v in seed.items())
    receipt = read(trial/"kernel-transition.json")
    assert receipt == dict(control=seed["control_kernel"],observed=spec["kernel"],image_unchanged=True,revision=REVISION)
    start = read(trial/"formal-start.json")
    result = read(trial/"fixed-result.json")
    assert start["kernel"] == spec["kernel"] == result["kernel"]
    assert spec["kernel"] == read(trial/"seed-reuse.json")["kernel"] == read(trial/"private-runtime.json")["kernel"]
    assert start["formal"] == result["formal"] == spec["formal"]
    assert start["load"] == spec["load"] and start["ablation"] == 0 and start["seed"] == 7
    assert start["resources"] == dict(vcpu=2,mib=4096,acceleration="kvm",solver_wall_s=3)
    active=set(start["mechanisms"])
    assert ("ability-scheduler" in active) == ("periodic-control-accounting" in active) == (group=="joint")
    if spec["load"] == "S4":
        idle=read(work.parent/spec["baseline"]/"formal-start.json")
        assert not idle["formal"] and idle["load"]=="idle"
        assert all(idle[k]==start[k] for k in ("kernel","mechanisms","seed","resources","ablation"))
    return dict(directory=trial.name,verified=True,revision=REVISION,observed=start["kernel"],
                parent=seed["control_kernel"],user_image=image["top_sha256"],group=group,load=spec["load"],
                formal=spec["formal"],kernel_artifact=kernel.name)

if __name__=="__main__":
    from audit_carry_windows import persist
    parser=argparse.ArgumentParser()
    parser.add_argument("trial",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    result=audit(args.trial.resolve())
    if args.save:
        persist(args.trial/"s2-inode-audit.json",result)
    print(json.dumps(result))
