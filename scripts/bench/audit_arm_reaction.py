"""Audit prelift feedback with real passive samples from contact-steps-v2."""
import argparse
import hashlib
from itertools import islice
from math import isfinite
from pathlib import Path
from statistics import mean, pstdev

from audit_carry_windows import persist
from audit_contact_steps import read, records, correlation, window, summary

JOINTS = ("left_arm_joint2","left_arm_joint4","right_arm_joint2","right_arm_joint4",
          "torso_joint2","torso_joint4")


def first_steps(folder, count):
    meta = read(folder/"meta.json")
    keys = ["i", "mono_ns", "observer_ns"] + meta["columns"]
    return [dict(zip(keys, row)) for row in islice(records(folder/"step.bin",meta["step_struct"]), count)]


def explore(data, policy, dt):
    assert data and all(b["i"] == a["i"]+1 and abs(b["sim_s"]-a["sim_s"]-dt)<1e-8
                        for a,b in zip(data, data[1:]))
    def values(name):
        res = [row[name] for row in data]
        if not all(isfinite(x) for x in res):
            raise ValueError("Missing joint signal " + name)
        return res
    f = window(data, policy, dt)
    base = dict(first=f["first"],last=f["last"],steps=f["n"],valid_force_steps=f["both_force_steps"],
                longest_ms=f["longest_both_span_ms"],pair_corr=f["hook_crosscorrelation"],
                support_latch_off=f["support_latch_off"], holding_steps=sum(values("holding")),
                signed_y_drift_mm=(data[-1]["tote_y"]-data[0]["tote_y"])*1e3,
                first_z=data[0]["tote_z"], last_z=data[-1]["tote_z"])
    base["both_hooks_zero"] = sum(a==0 and b==0 for a,b in zip(values("left_hook_n"),values("right_hook_n")))
    base["contact"] = {}
    for side in ("left","right"):
        z = values(side+"_hook_body_z")
        base["contact"][side] = dict(
            no_hook=f["sides"][side]["no_hook"],low_clamp=f["sides"][side]["clamp_low"],
            max_hook_loss_ms=f["sides"][side]["max_hook_loss_ms"],
            z_span_mm=(max(z)-min(z))*1e3,
            z_rms_deviation_mm=pstdev(z)*1e3, z_hook_corr=correlation(z,values(side+"_hook_n")),
            clamp_min_n=min(values(side+"_clamp_n")))
    base["joints"] = {}
    for name in JOINTS:
        reaction, comp, velocity, error, actuator, enabled = (
            values(name+"_"+k) for k in ("reaction","compensated","velocity","error","actuator","enabled"))
        changed = [i for i in range(1,len(comp)) if enabled[i]!=enabled[i-1]]
        jumps = [abs(a-b) for a,b in zip(comp,comp[1:])]
        def peak(x):
            return max(abs(v) for v in x)
        def rms(x):
            return mean(y*y for y in x)**.5
        base["joints"][name] = dict(enabled_steps=sum(enabled),switches=len(changed),
            raw_applied_same_steps=sum(a==b for a,b in zip(reaction,comp)),
            nonzero_when_off=sum(not on and x!=0 for x,on in zip(comp,enabled)),
            peak_direct_nm=peak(reaction),peak_applied_nm=peak(comp),
            peak_actuator_nm=peak(actuator),peak_jump_nm=max(jumps),rms_jump_nm=rms(jumps),
            peak_after_switch_nm=max([jumps[i-1] for i in changed],default=None),
            peak_abs_error_mrad=1e3*peak(error),velocity_rms_rad_s=rms(velocity),
            velocity_peak_rad_s=peak(velocity),
            velocity_sign_changes=sum(a*b<0 for a,b in zip(velocity,velocity[1:])),
            correlation_to_left_hook=correlation(comp,values("left_hook_n")),
            correlation_to_right_hook=correlation(comp,values("right_hook_n")),
            mean_power_w=mean(-x*v for x,v in zip(comp,velocity)))
    return base


def audit(root, close, policy, folder):
    dt = read(folder/"meta.json")["step_s"]
    first = first_steps(folder,1)[0]["sim_s"]
    i0 = round((close - first)/dt)+1
    assert i0>=0
    data = first_steps(folder,i0+round(14/dt))
    assert abs(data[i0]["sim_s"]-close-dt)<1e-8
    result = {}
    for a,b in ((1,4),(4,8),(8,10),(10,14)):
        section = data[i0+round(a/dt):i0+round(b/dt)]
        if len(section)<round((b-a)/dt) or max(row["tote_z"] for row in section)>data[i0]["tote_z"]+.005:
            continue
        result[f"{a}-{b}"] = explore(section,policy,dt)
    if not result:
        raise ValueError("No complete supported window")
    return dict(trial=root.name,formal=False,diagnostic_only=True,close_s=close,
                windows_s=result,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    args = parser.parse_args()
    root = args.trial
    assert read(root/"exp_a/scene-release.json")["guest_released"]
    step = read(root/"fixed-window/step-audit.json")
    assert step["raw_vs_published_mismatch_count"]==0
    folder = root/step["capture"]
    assert hashlib.sha256((folder/"step.bin").read_bytes()).hexdigest()==step["sha256"]["step.bin"]
    report = audit(root,step['first_activation_s'],step["blocks"][0]["policy"],folder)
    persist(root/"fixed-window/arm-reaction.json",report)
    print(report["trial"],[(k,v["valid_force_steps"],v["longest_ms"])for k,v in report["windows_s"].items()])
